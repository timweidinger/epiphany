"""Aged paint for the garage sedan, baked per texel.

All painted skins share one UV atlas. Cycles bakes each texel's world position and normal (closed car, at the
origin), then numpy paints the finish from them: the base color, sun fade on the tops, road film low on the body
and behind the wheels, garage dust on whatever faces up (with wipe marks and dried water spots), and stone chips on
the nose and ahead of the rear wheels. A second, tiling UV set carries fine buffing swirls in the clear coat.

Outputs one material, gw_car_paint: base color atlas; an atlas whose R is the clear-coat weight (dust kills the
coat), G the roughness and B the metalness; and a tiling clear-coat normal map on the second UV set.
"""
import math
import os

import bpy
import numpy as np

import gw_common as gw

SIZE = 2048
SWIRL_SIZE = 1024
SWIRL_TILE_M = 0.30
PAINT_BASE = np.array([0.012, 0.048, 0.029])  # linear; deep dark forest-emerald metallic
# Texel density weights: the nose carries the stone chips, so it gets more of the atlas
DENSITY = {"car_bumper_f": 2.2, "car_grille_surround": 1.6, "car_hood_skin": 1.4, "car_fender_l": 1.3,
           "car_fender_r": 1.3, "car_bumper_r": 0.9}


# ---------------------------------------------------------------------------
# Atlas UVs and the position and normal bake
# ---------------------------------------------------------------------------
def _unwrap(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0.002, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objs:
        w = DENSITY.get(o.name, 1.0)
        uv = o.data.uv_layers[0].data
        a = np.empty(len(uv) * 2, dtype=np.float32)
        uv.foreach_get("uv", a)
        uv.foreach_set("uv", a * w)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.004, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")


def _texel_size(o):
    """World meters per texel for this object's islands."""
    me = o.data
    a3 = sum(p.area for p in me.polygons)
    uv = me.uv_layers[0].data
    a2 = 0.0
    for p in me.polygons:
        pts = [uv[i].uv for i in p.loop_indices]
        for k in range(1, len(pts) - 1):
            a2 += abs((pts[k].x - pts[0].x) * (pts[k + 1].y - pts[0].y) - (pts[k + 1].x - pts[0].x) * (pts[k].y - pts[0].y)) / 2
    return math.sqrt(a3 / max(a2 * SIZE * SIZE, 1e-12))


def _bake(objs, what):
    """Bake an emission of the world position, normal or object index into a float image."""
    img = bpy.data.images.new("_bake_" + what, SIZE, SIZE, alpha=True, float_buffer=True)
    mat = bpy.data.materials.new("_bake_" + what)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    if what == "index":
        src = nt.nodes.new("ShaderNodeObjectInfo")
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(src.outputs["Object Index"], comb.inputs["X"])
        nt.links.new(comb.outputs[0], em.inputs["Color"])
    else:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Position" if what == "pos" else "Normal"], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex
    saved = {o.name: list(o.data.materials) for o in objs}
    for o in objs:
        for i in range(len(o.data.materials)):
            o.data.materials[i] = mat
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.device = "CPU"
    scene.render.bake.margin = 6
    scene.render.bake.margin_type = "EXTEND"
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.bake(type="EMIT", use_clear=True)
    for o in objs:
        for i, m in enumerate(saved[o.name]):
            o.data.materials[i] = m
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(SIZE, SIZE, 4)
    bpy.data.images.remove(img)
    bpy.data.materials.remove(mat)
    return arr


# ---------------------------------------------------------------------------
# Noise
# ---------------------------------------------------------------------------
def _hash(ix, iy, iz, seed):
    n = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761)
    n &= 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def vnoise3(p, seed):
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    u = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        wx = u[..., 0] if dx else 1 - u[..., 0]
        for dy in (0, 1):
            wy = u[..., 1] if dy else 1 - u[..., 1]
            for dz in (0, 1):
                wz = u[..., 2] if dz else 1 - u[..., 2]
                out = out + wx * wy * wz * _hash(i[..., 0] + dx, i[..., 1] + dy, i[..., 2] + dz, seed)
    return out


def fbm3(p, cell, seed, octaves=4):
    tot, amp, out = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * vnoise3(p / (cell / 2 ** o), seed + o)
        tot += amp
        amp *= 0.5
    return out / tot


# ---------------------------------------------------------------------------
# Stamps (chips, water spots, wipes) in texel space
# ---------------------------------------------------------------------------
def _stamp(field, cy, cx, r_tex, rng, wobble=0.25, R=None):
    """Coverage (0..1) of an irregular disc of radius r_tex texels, max-blended into field; returns the window."""
    R = R or int(math.ceil(r_tex * (1 + wobble))) + 2
    y0, y1 = max(cy - R, 0), min(cy + R + 1, field.shape[0])
    x0, x1 = max(cx - R, 0), min(cx + R + 1, field.shape[1])
    yy, xx = np.mgrid[y0:y1, x0:x1]
    dy, dx = yy - cy, xx - cx
    ang = np.arctan2(dy, dx)
    ph = rng.random(3) * 6.283
    rr = r_tex * (1 + wobble * (0.5 * np.sin(3 * ang + ph[0]) + 0.3 * np.sin(5 * ang + ph[1]) + 0.2 * np.sin(8 * ang + ph[2])))
    cov = np.clip(rr - np.hypot(dy, dx) + 0.5, 0, 1)
    field[y0:y1, x0:x1] = np.maximum(field[y0:y1, x0:x1], cov)
    return (slice(y0, y1), slice(x0, x1)), cov


def _pick(weight, n, rng):
    flat = weight.ravel()
    tot = flat.sum()
    if tot <= 0:
        return []
    idx = rng.choice(flat.size, size=n, p=flat / tot)
    return [divmod(int(i), weight.shape[1]) for i in idx]


# ---------------------------------------------------------------------------
# The finish
# ---------------------------------------------------------------------------
def paint_texels(P, N, cov, ts, rng):
    """P, N: (H, W, 3) glTF-frame positions and normals; cov: baked mask; ts: meters per texel (H, W)."""
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    up = N[..., 1]
    col = np.broadcast_to(PAINT_BASE, P.shape).astype(np.float32).copy()
    col *= (1 + 0.05 * (fbm3(P, 0.6, 3) - 0.5))[..., None]
    # Sun fade on the tops: keep deep metallic forest-emerald rich without chalking out on the open hood or roof
    fade = np.clip((up - 0.4) / 0.5, 0, 1) * 0.025
    gray = col.mean(axis=-1, keepdims=True) * 1.02
    col = col * (1 - fade[..., None]) + gray * fade[..., None]
    rough = np.full(x.shape, 0.21, np.float32)
    metal = np.full(x.shape, 0.78, np.float32)
    coat = np.where(up > 0.45, 0.90, 0.96).astype(np.float32)

    # Road film: low on the body, heaviest behind each wheel, streaked by the spray
    import car_frame as cf
    low = np.clip((0.50 - y) / 0.32, 0, 1) ** 1.4
    arch = np.zeros_like(x)
    for az in (cf.FRONT_AXLE_Z, cf.REAR_AXLE_Z):
        d = np.hypot(z - az, y - cf.WHEEL_Y)
        behind = 1 + 0.6 * np.clip((z - az) / 0.5, 0, 1)
        arch = np.maximum(arch, np.clip((cf.ARCH_RADIUS + 0.16 - d) / 0.16, 0, 1) * (np.abs(x) > 0.6) * behind)
    streak = vnoise3(np.stack([x * 4, y * 0.6, z * 40], -1), 11)
    g = np.clip(low * (0.30 + 0.25 * streak) + arch * 0.32 + 0.08 * low * fbm3(P, 0.03, 12), 0, 0.75)
    film = np.array([0.060, 0.052, 0.042], np.float32)
    col = col * (1 - g[..., None]) + film * g[..., None]
    rough = rough + 0.30 * g
    coat = coat * (1 - 0.6 * g)

    # Subtle garage dust on the tops, preserving deep metallic forest-emerald value and glossy clearcoat on hood/roof
    dusty = np.clip((up - 0.55) / 0.40, 0, 1)
    d = dusty * (0.030 + 0.040 * fbm3(P, 0.25, 17) + 0.022 * fbm3(P, 0.02, 18, 3))
    wipes = np.zeros_like(x)
    for (wx, wz, rx, rz, k) in ((0.05, -1.92, 0.16, 0.035, 0.85), (-0.78, -1.45, 0.05, 0.20, 0.6)):
        e = ((x - wx) / rx) ** 2 + ((z - wz) / rz) ** 2
        wipes = np.maximum(wipes, np.clip(1.6 - e, 0, 1) * k * (0.7 + 0.3 * vnoise3(P * 300, 19)))
    d = d * (1 - wipes)
    dust_col = np.array([0.036, 0.038, 0.034], np.float32)
    col = col * (1 - d[..., None]) + dust_col * d[..., None]
    rough = rough + 0.22 * d
    metal = metal * (1 - 0.30 * d)
    coat = coat * (1 - 0.35 * d)

    # Dried water spots on the tops: faint mineral rings
    spots = np.zeros_like(x)
    scratch = np.zeros_like(x)
    for cy, cx in _pick(dusty * cov, 260, rng):
        r = rng.uniform(0.003, 0.009) / ts[cy, cx]
        R = int(math.ceil(r * 1.15)) + 2
        win, c = _stamp(scratch, cy, cx, r, rng, 0.15, R)
        _, inner = _stamp(scratch, cy, cx, max(r - 1.0, 0.3), rng, 0.15, R)
        ring = np.clip(c - 0.8 * inner, 0, 1)
        spots[win] = np.maximum(spots[win], ring * rng.uniform(0.35, 0.8))
    col = col * (1 - 0.28 * spots[..., None]) + np.array([0.10, 0.098, 0.092], np.float32) * 0.28 * spots[..., None]
    rough = rough + 0.15 * spots

    # Stone chips: the nose, the hood's leading edge, the mirror faces and the rockers ahead of the rear wheels
    front = np.clip((-N[..., 2] - 0.25) / 0.5, 0, 1) * np.clip((-1.55 - z) / 0.5, 0, 1)
    lip = np.clip((-1.70 - z) / 0.2, 0, 1) * (up > 0.3)
    rocker = np.clip((0.40 - y) / 0.2, 0, 1) * (np.abs(N[..., 0]) > 0.5) * (z < cf.REAR_AXLE_Z - 0.4) * 0.15
    chip_w = (front * np.clip((1.0 - y) / 0.6, 0.2, 1) + 0.5 * lip + rocker) * cov
    chips = np.zeros_like(x)
    primer = np.zeros_like(x)
    for cy, cx in _pick(chip_w, 220, rng):
        r_m = float(np.clip(rng.lognormal(math.log(0.0008), 0.5), 0.0003, 0.004))
        win, c = _stamp(chips, cy, cx, r_m / ts[cy, cx], rng, 0.35)
        if r_m > 0.0018:
            _stamp(primer, cy, cx, 0.55 * r_m / ts[cy, cx], rng, 0.4)
    chip_col = np.array([0.13, 0.13, 0.125], np.float32)  # gray primer
    metal_col = np.array([0.22, 0.22, 0.22], np.float32)  # bare steel in the bigger ones
    col = col * (1 - chips[..., None]) + chip_col * chips[..., None]
    col = col * (1 - primer[..., None]) + metal_col * primer[..., None]
    rough = rough * (1 - chips) + 0.62 * chips
    metal = metal * (1 - chips) + primer * 0.9
    coat = coat * (1 - chips)

    rough = np.clip(rough, 0.05, 0.95)
    metal = np.clip(metal, 0, 1)
    coat = np.clip(coat, 0, 1)
    return col, np.stack([coat, rough, metal], -1)


def swirl_normal(rng):
    """Tiling buffing swirls: shallow circular scratches, as a clear-coat normal map."""
    n = SWIRL_SIZE
    h = np.zeros((n, n), np.float32)
    for _ in range(1400):
        cx, cy = rng.random(2) * n
        r = rng.uniform(0.02, 0.14) / SWIRL_TILE_M * n
        a0 = rng.random() * 6.283
        span = rng.uniform(0.3, 1.8)
        steps = int(r * span * 2) + 2
        a = a0 + np.linspace(0, span, steps)
        px = np.mod(np.round(cx + r * np.cos(a)).astype(int), n)
        py = np.mod(np.round(cy + r * np.sin(a)).astype(int), n)
        depth = rng.uniform(0.3, 1.0) * np.sin(np.linspace(0, math.pi, steps))
        np.subtract.at(h, (py, px), depth)
    h = np.clip(h, -1.5, 0.0)
    gy, gx = np.gradient(h)
    k = 0.06
    nrm = np.stack([-gx * k, -gy * k, np.ones_like(h)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return nrm * 0.5 + 0.5


def _box_uv(o):
    """Second UV set: world box projection at SWIRL_TILE_M meters per tile."""
    me = o.data
    layer = me.uv_layers.new(name="UVSwirl")
    w = o.matrix_world
    for p in me.polygons:
        nz = (w.to_3x3() @ p.normal)
        ax = max(range(3), key=lambda i: abs(nz[i]))
        for li in p.loop_indices:
            co = w @ me.vertices[me.loops[li].vertex_index].co
            u, v = [(co.y, co.z), (co.x, co.z), (co.x, co.y)][ax]
            layer.data[li].uv = (u / SWIRL_TILE_M, v / SWIRL_TILE_M)


def build_material(col_img, mr_img, swirl_img):
    mat = bpy.data.materials.new("gw_car_paint")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    def tex(img, uvname):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = uvname
        nt.links.new(uvn.outputs["UV"], t.inputs["Vector"])
        return t

    c = tex(col_img, "UVMap")
    nt.links.new(c.outputs["Color"], bsdf.inputs["Base Color"])
    m = tex(mr_img, "UVMap")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(m.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Red"], bsdf.inputs["Coat Weight"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    s = tex(swirl_img, "UVSwirl")
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.uv_map = "UVSwirl"
    nm.inputs["Strength"].default_value = 0.6
    nt.links.new(s.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Coat Normal"])
    bsdf.inputs["Coat Roughness"].default_value = 0.06
    bsdf.inputs["Coat IOR"].default_value = 1.5
    return mat


def bake_paint(objs, placeholder):
    """objs: the painted skin objects (closed car at the origin). Replaces the placeholder material on them."""
    for o in objs:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
        o.data.uv_layers[0].name = "UVMap"
    _unwrap(objs)
    for i, o in enumerate(objs):
        o.pass_index = i + 1
    pos = _bake(objs, "pos")
    nrm = _bake(objs, "nrm")
    idx = _bake(objs, "index")
    sizes = np.array([1.0] + [_texel_size(o) for o in objs], np.float32)
    oid = np.clip(np.round(idx[..., 0]).astype(int), 0, len(objs))
    ts = sizes[oid]
    covered = (np.linalg.norm(nrm[..., :3], axis=-1) > 0.5).astype(np.float32)
    # Blender (x, y, z) to glTF (x, z, -y)
    P = np.stack([pos[..., 0], pos[..., 2], -pos[..., 1]], -1)
    N = np.stack([nrm[..., 0], nrm[..., 2], -nrm[..., 1]], -1)
    rng = np.random.default_rng(4417)
    col, mr = paint_texels(P, N, covered, ts, rng)
    col = np.where(covered[..., None] > 0, col, PAINT_BASE.astype(np.float32))
    if os.environ.get("EPIPHANY_PAINT_DUMP"):
        np.savez_compressed(os.environ["EPIPHANY_PAINT_DUMP"], col=col, mr=mr, cov=covered, P=P, N=N, ts=ts)
    col_srgb = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.power(np.clip(col, 0, 1), 1 / 2.4) - 0.055)
    col_img = gw.np_image("gw_car_paint_color", col_srgb.astype(np.float32))
    mr_img = gw.np_image("gw_car_paint_coat_rough_metal", mr.astype(np.float32), "Non-Color")
    swirl_img = gw.np_image("gw_car_paint_swirl_normal", swirl_normal(rng).astype(np.float32), "Non-Color")
    for o in objs:
        _box_uv(o)
    mat = build_material(col_img, mr_img, swirl_img)
    for o in objs:
        for i, m in enumerate(o.data.materials):
            if m is placeholder:
                o.data.materials[i] = mat
    print(f"[paint] atlas texel size {', '.join(f'{o.name} {s * 1000:.2f} mm' for o, s in zip(objs, sizes[1:]))}")
    return mat
