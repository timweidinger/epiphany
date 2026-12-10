"""
Shared helpers for the Act 1 garage world builders (garage_shell.py, garage_car.py, garage_bench.py).

Coordinates: every public helper takes glTF Y-up meters (x right, y up, z toward the garage door)
and converts to Blender Z-up with g2b(). Room interior: x in [-3.4, 3.4], y in [0, 3.0],
back wall face z = -3.15, garage door z = +3.15.

Source scans are CC0 from Poly Haven (no login). They are cached outside the repo in
~/.cache/epiphany_cc0 (override with EPIPHANY_CC0_CACHE) and downloaded on first use.
"""

import json
import math
import os
import urllib.request

import bmesh
import bpy
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CACHE = os.environ.get("EPIPHANY_CC0_CACHE", os.path.expanduser("~/.cache/epiphany_cc0"))
_UA = {"User-Agent": "asset-fetch/1.0"}


def g2b(x, y, z):
    return (x, -z, y)


# ---------------------------------------------------------------------------
# Poly Haven cache
# ---------------------------------------------------------------------------
def _http(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=180).read()


def _save(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = _http(url)
    with open(path + ".part", "wb") as f:
        f.write(data)
    os.replace(path + ".part", path)
    print(f"[gw] fetched {path} ({len(data)} bytes)")
    return path


_TEX_KEYS = {"diff": "Diffuse", "nor_gl": "nor_gl", "arm": "arm", "disp": "Displacement", "rough": "Rough"}


def ph_tex(asset, kind, res="4k"):
    """Path of one Poly Haven texture map (kind: diff, nor_gl, arm, disp, rough)."""
    path = os.path.join(CACHE, "tex", asset, f"{asset}_{kind}_{res}.jpg")
    if os.path.exists(path):
        return path
    info = json.loads(_http("https://api.polyhaven.com/files/" + asset))
    entry = info[_TEX_KEYS[kind]][res]
    return _save(entry["jpg"]["url"], path)


def ph_model(asset, res="2k"):
    """Path of a Poly Haven model's .gltf (with its textures beside it)."""
    path = os.path.join(CACHE, "models", f"{asset}_{res}", f"{asset}.gltf")
    if os.path.exists(path):
        return path
    info = json.loads(_http("https://api.polyhaven.com/files/" + asset))
    g = info["gltf"][res]["gltf"]
    for rel, inc in g.get("include", {}).items():
        _save(inc["url"], os.path.join(os.path.dirname(path), rel))
    return _save(g["url"], path)


# ---------------------------------------------------------------------------
# Images (numpy arrays are float32, rows bottom-up like Blender, shape H x W x C)
# ---------------------------------------------------------------------------
def load_np(path, size=None, colorspace="sRGB"):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = colorspace
    if size and (img.size[0] != size or img.size[1] != size):
        img.scale(size, size)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)[:, :, :3].copy()


def np_image(name, arr, colorspace="sRGB"):
    h, w = arr.shape[:2]
    has_alpha = arr.shape[2] == 4
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, : arr.shape[2]] = np.clip(arr, 0.0, 1.0)
    img = bpy.data.images.new(name, width=w, height=h, alpha=has_alpha, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def value_noise(shape, cells, seed, periodic=False):
    """Smooth value noise in [0, 1], bicubic-ish (smoothstep) interpolation of a random lattice."""
    h, w = shape
    rng = np.random.default_rng(seed)
    gh, gw = max(2, int(cells * h / max(h, w)) + 1), max(2, int(cells * w / max(h, w)) + 1)
    lat = rng.random((gh + 1, gw + 1)).astype(np.float32)
    if periodic:
        lat[-1, :] = lat[0, :]
        lat[:, -1] = lat[:, 0]
    ys = np.linspace(0, gh, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, gw, w, endpoint=False, dtype=np.float32)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = ys - y0, xs - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = lat[y0][:, x0]
    b = lat[y0][:, x0 + 1]
    c = lat[y0 + 1][:, x0]
    d = lat[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy)[:, None] + (c * (1 - fx) + d * fx) * fy[:, None]


def fbm(shape, cells, seed, octaves=4, periodic=False):
    out = np.zeros(shape, dtype=np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * value_noise(shape, cells * (2 ** o), seed + 17 * o, periodic)
        tot += amp
        amp *= 0.5
    return out / tot


def bilinear(arr, u, v):
    """Sample a 2D array (rows bottom-up) at normalized coords u, v in [0, 1] (clamped)."""
    h, w = arr.shape[:2]
    x = np.clip(u, 0, 1) * (w - 1)
    y = np.clip(v, 0, 1) * (h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = x - x0, y - y0
    return (arr[y0, x0] * (1 - fx) + arr[y0, x1] * fx) * (1 - fy) + (arr[y1, x0] * (1 - fx) + arr[y1, x1] * fx) * fy


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def _gltf_output_group():
    name = "glTF Material Output"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    grp = bpy.data.node_groups.new(name, "ShaderNodeTree")
    grp.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return grp


def pbr_material(name, color=None, normal=None, orm=None, base=(0.8, 0.8, 0.8), roughness=0.6, metallic=0.0,
                 vertex_color=False, normal_strength=1.0, alpha=False, emission=None, emission_strength=0.0,
                 transmission=0.0, ior=1.5, coat=0.0, double_sided=False):
    """
    glTF-exportable Principled material. color/normal/orm are bpy images (orm: R occlusion, G roughness,
    B metalness). vertex_color multiplies the base color by the "Col" attribute (glTF COLOR_0).
    """
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["IOR"].default_value = ior
    if transmission > 0.0:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if coat > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    col_socket = None
    if color is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = color
        col_socket = t.outputs["Color"]
        if alpha:
            nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if vertex_color:
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        if col_socket is None:
            col_socket = vc.outputs["Color"]
        else:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            nt.links.new(col_socket, mix.inputs[6])  # color A
            nt.links.new(vc.outputs["Color"], mix.inputs[7])  # color B
            col_socket = mix.outputs[2]
    if col_socket is not None:
        nt.links.new(col_socket, bsdf.inputs["Base Color"])

    if orm is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = orm
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        g = nt.nodes.new("ShaderNodeGroup")
        g.node_tree = _gltf_output_group()
        nt.links.new(sep.outputs["Red"], g.inputs["Occlusion"])
    if normal is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = normal
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    mat.use_backface_culling = not double_sided
    if alpha:
        mat.surface_render_method = "BLENDED"
    return mat


def ph_material(name, asset, size, tile_m=None, vertex_color=False, normal_strength=1.0, tint=None, color_fn=None):
    """Material from a Poly Haven texture set, resampled to size x size. Returns (material, disp array or None)."""
    col = load_np(ph_tex(asset, "diff"), size, "sRGB")
    if color_fn is not None:
        col = color_fn(col)
    if tint is not None:
        col = col * np.asarray(tint, dtype=np.float32)
    nrm = load_np(ph_tex(asset, "nor_gl"), size, "Non-Color")
    arm = load_np(ph_tex(asset, "arm"), max(512, size // 2), "Non-Color")
    return pbr_material(
        name,
        color=np_image(name + "_color", col, "sRGB"),
        normal=np_image(name + "_normal", nrm, "Non-Color"),
        orm=np_image(name + "_orm", arm, "Non-Color"),
        vertex_color=vertex_color,
        normal_strength=normal_strength,
    )


def variant(mat, name, vertex_color=False, normal_strength=1.0):
    """A second material on the same images as 'mat' (for meshes with no vertex colors, for example)."""
    imgs = {}
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE":
            for key in ("color", "normal", "orm"):
                if n.image.name.endswith("_" + key):
                    imgs[key] = n.image
    return pbr_material(name, color=imgs.get("color"), normal=imgs.get("normal"), orm=imgs.get("orm"),
                        vertex_color=vertex_color, normal_strength=normal_strength)


def height_to_normal(height, strength=1.0):
    """Tangent-space normal map (OpenGL convention) from a periodic height array."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * height.shape[1] * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * height.shape[0] * strength
    n = np.stack([-dx, -dy, np.ones_like(height)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return (n * 0.5 + 0.5).astype(np.float32)


def worn_paint_material(name, base_srgb, size=1024, seed=1, dirt=0.3, roughness=0.42, vertex_color=False):
    """Painted surface with handling grime, faint runs and orange peel. Tile it at about 1 m."""
    n_lo = fbm((size, size), 5, seed, 5, periodic=True)
    n_mid = fbm((size, size), 36, seed + 3, 4, periodic=True)
    n_hi = fbm((size, size), 150, seed + 7, 2, periodic=True)
    runs = np.repeat(fbm((8, size), 90, seed + 11, 3, periodic=True)[:1], size, axis=0) * fbm((size, size), 3, seed + 13, 2, periodic=True)
    mask = np.clip((n_lo - 0.50) * 1.6, 0, 1) * 0.45 + np.clip((runs - 0.45) * 2.0, 0, 1) * 0.14 + (n_mid - 0.5) * 0.25
    mask = np.clip(mask * dirt * 2.0, 0.0, 0.8)[:, :, None]
    col = np.asarray(base_srgb, dtype=np.float32) * (1.0 - mask * np.array([0.45, 0.52, 0.66], dtype=np.float32))
    col = col * (0.95 + 0.05 * n_mid[:, :, None])
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(roughness + 0.30 * mask[:, :, 0] + 0.10 * (n_hi - 0.5), 0.05, 1.0)
    orm[:, :, 2] = 0.0
    nrm = height_to_normal(n_hi * 0.00035 + n_mid * 0.0004, 1.0)
    return pbr_material(name, color=np_image(name + "_color", col), normal=np_image(name + "_normal", nrm, "Non-Color"),
                        orm=np_image(name + "_orm", orm[::2, ::2], "Non-Color"), vertex_color=vertex_color)


def galvanized_material(name, size=1024, seed=5, cells=56, base=0.60, rust=0.0):
    """Zinc-coated steel with spangle (crystal flakes), white rust and optional red rust. Tile at 0.25 m."""
    rng = np.random.default_rng(seed)
    px = rng.random((cells, cells, 2)).astype(np.float32)
    val = rng.random((cells, cells)).astype(np.float32)
    ys, xs = np.meshgrid(np.arange(size, dtype=np.float32) * cells / size, np.arange(size, dtype=np.float32) * cells / size, indexing="ij")
    cy, cx = ys.astype(int), xs.astype(int)
    best = np.full((size, size), 1e9, dtype=np.float32)
    out = np.zeros((size, size), dtype=np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ny, nx = (cy + oy) % cells, (cx + ox) % cells
            d = (cy + oy + px[ny, nx, 1] - ys) ** 2 + (cx + ox + px[ny, nx, 0] - xs) ** 2
            hit = d < best
            best = np.where(hit, d, best)
            out = np.where(hit, val[ny, nx], out)
    n_lo = fbm((size, size), 5, seed + 1, 4, periodic=True)
    n_hi = fbm((size, size), 90, seed + 2, 3, periodic=True)
    white = np.clip((n_lo - 0.50) * 3.0, 0, 1)
    red = np.clip((fbm((size, size), 9, seed + 4, 4, periodic=True) - (1.0 - rust)) * 6.0, 0, 1)[:, :, None]
    g = (base + 0.16 * (out - 0.5) + 0.05 * (n_hi - 0.5) + 0.10 * white)[:, :, None]
    col = g * np.array([0.97, 0.99, 1.0], dtype=np.float32) * (1 - red) + np.array([0.33, 0.17, 0.09], dtype=np.float32) * red
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.34 + 0.22 * out + 0.25 * white + 0.4 * red[:, :, 0], 0, 1)
    orm[:, :, 2] = 1.0 - 0.9 * red[:, :, 0] - 0.25 * white
    nrm = height_to_normal(n_hi * 0.0003, 1.0)
    return pbr_material(name, color=np_image(name + "_color", col), normal=np_image(name + "_normal", nrm, "Non-Color"),
                        orm=np_image(name + "_orm", orm, "Non-Color"), double_sided=True)


# ---------------------------------------------------------------------------
# Scene and objects
# ---------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    return scene


def link(obj, parent=None):
    bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def empty(name, loc_gltf=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None)
    e.location = g2b(*loc_gltf)
    return link(e, parent)


def mesh_from_arrays(name, verts, tris, uvs=None, colors=None, mat_idx=None, smooth=True):
    """verts (V,3) Blender coords, tris (F,3) int, uvs (V,2), colors (V,3) linear, mat_idx (F,)."""
    me = bpy.data.meshes.new(name)
    nv, nf = len(verts), len(tris)
    me.vertices.add(nv)
    me.vertices.foreach_set("co", np.asarray(verts, dtype=np.float32).ravel())
    me.loops.add(nf * 3)
    me.loops.foreach_set("vertex_index", np.asarray(tris, dtype=np.int32).ravel())
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(nf, 3, dtype=np.int32))
    if mat_idx is not None:
        me.polygons.foreach_set("material_index", np.asarray(mat_idx, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.full(nf, smooth, dtype=bool))
    me.update(calc_edges=True)
    flat = np.asarray(tris, dtype=np.int32).ravel()
    if uvs is not None:
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32)[flat].ravel())
    if colors is not None:
        set_vertex_colors(me, colors)
    return me


def set_vertex_colors(me, colors):
    """Per-vertex linear RGB (V,3) into the 'Col' corner color attribute (exports as COLOR_0)."""
    attr = me.color_attributes.get("Col") or me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    idx = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", idx)
    rgba = np.ones((len(idx), 4), dtype=np.float32)
    rgba[:, :3] = np.clip(np.asarray(colors, dtype=np.float32)[idx], 0.0, 1.0)
    attr.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = list(me.color_attributes).index(attr)


def mesh_arrays(me):
    """Triangulated (verts, tris) of a mesh as numpy arrays."""
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v)
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3), t.reshape(-1, 3)


def new_bm():
    """A bmesh with its UV and keep_winding layers made up front (adding a layer later invalidates references)."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    bm.faces.layers.int.new("keep_winding")
    return bm


def keep_winding(bm, faces):
    """Open sheets have no inside or outside: keep the winding they were built with. Needs a new_bm() bmesh."""
    layer = bm.faces.layers.int["keep_winding"]
    for f in faces:
        f[layer] = 1


def obj_from_bm(name, bm, mats, parent=None, loc_gltf=(0, 0, 0), smooth_angle=40.0, recalc=True):
    """Finish a bmesh built in Blender coords relative to loc_gltf. Faces marked by keep_winding stay as built,
    and so does every face when recalc is False."""
    keep = bm.faces.layers.int.get("keep_winding")
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if keep is None or not f[keep]])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth_angle is not None:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
        me.set_sharp_from_angle(angle=math.radians(smooth_angle))
    obj = bpy.data.objects.new(name, me)
    obj.location = g2b(*loc_gltf)
    return link(obj, parent)


# ---------------------------------------------------------------------------
# bmesh primitives (glTF coords in, relative to the object origin)
# ---------------------------------------------------------------------------
def bm_box(bm, center, size, mat=0, bevel=0.0, segs=2, rot=None, uv_scale=1.0):
    """Axis-aligned box (glTF center and size x, y, z), optional bevel, box-projected UVs in meters * uv_scale."""
    geom = bmesh.ops.create_cube(bm, size=1.0)
    verts = geom["verts"]
    sx, sy, sz = size
    bmesh.ops.scale(bm, vec=(sx, sz, sy), verts=verts)
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        res = bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect="EDGES", profile=0.5)
        verts = list({v for f in res["faces"] for v in f.verts} | set(v for v in verts if v.is_valid))
    if rot is not None:
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=rot, verts=verts)
    bmesh.ops.translate(bm, vec=g2b(*center), verts=verts)
    faces = list({f for v in verts for f in v.link_faces})
    uv = bm.loops.layers.uv.verify()
    for f in faces:
        f.material_index = mat
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            if ax == 0:
                lp[uv].uv = (co.y * uv_scale, co.z * uv_scale)
            elif ax == 1:
                lp[uv].uv = (co.x * uv_scale, co.z * uv_scale)
            else:
                lp[uv].uv = (co.x * uv_scale, co.y * uv_scale)
    return faces


def bm_cyl(bm, p0, p1, radius, mat=0, segs=16, cap=True, radius2=None, uv_scale=1.0):
    """Cylinder between two glTF points."""
    from mathutils import Vector

    a, b = Vector(g2b(*p0)), Vector(g2b(*p1))
    d = b - a
    length = d.length
    geom = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=radius,
                                 radius2=radius if radius2 is None else radius2, depth=length)
    verts = geom["verts"]
    quat = Vector((0, 0, 1)).rotation_difference(d.normalized())
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=quat.to_matrix(), verts=verts)
    bmesh.ops.translate(bm, vec=(a + b) * 0.5, verts=verts)
    uv = bm.loops.layers.uv.verify()
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat
        f.smooth = True
        for lp in f.loops:
            rel = lp.vert.co - a
            t = rel.dot(d) / max(length, 1e-9)
            side = rel - d.normalized() * t
            ang = math.atan2(side.dot(quat @ Vector((0, 1, 0))), side.dot(quat @ Vector((1, 0, 0))))
            lp[uv].uv = ((ang / (2 * math.pi) + 0.5) * 2 * math.pi * radius * uv_scale, t * uv_scale)
    return faces


def bm_tube(bm, pts, radius, mat=0, segs=10, uv_scale=1.0):
    """Swept tube through glTF points (already smooth: pass a resampled curve)."""
    from mathutils import Vector

    p = [Vector(g2b(*q)) for q in pts]
    uv = bm.loops.layers.uv.verify()
    rings = []
    up = Vector((0, 0, 1))
    dist = 0.0
    prev_n = None
    for i, c in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
        n = (prev_n - t * prev_n.dot(t)) if prev_n is not None else t.cross(up if abs(t.dot(up)) < 0.95 else Vector((1, 0, 0)))
        n.normalize()
        prev_n = n
        b = t.cross(n)
        if i > 0:
            dist += (c - p[i - 1]).length
        rings.append(([bm.verts.new(c + (n * math.cos(a) + b * math.sin(a)) * radius)
                       for a in (2 * math.pi * k / segs for k in range(segs))], dist))
    faces = []
    for (r0, d0), (r1, d1) in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            k1 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.material_index = mat
            f.smooth = True
            us = (k / segs, (k + 1) / segs)
            circ = 2 * math.pi * radius * uv_scale
            for lp, (uu, vv) in zip(f.loops, ((us[0], d0), (us[1], d0), (us[1], d1), (us[0], d1))):
                lp[uv].uv = (uu * circ, vv * uv_scale)
            faces.append(f)
    for ring, flip in ((rings[0][0], True), (rings[-1][0], False)):
        f = bm.faces.new(ring[::-1] if flip else ring)
        f.material_index = mat
        faces.append(f)
    return faces


def sag_curve(p0, p1, sag, n=24):
    """Hanging cable between two glTF points: a parabola approximating a catenary, sag in meters at mid-span."""
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t - sag * 4 * t * (1 - t),
                    p0[2] + (p1[2] - p0[2]) * t))
    return pts




def arc_pts(center, radius, a0, a1, axis_u, axis_v, n=12):
    """Arc points: center + radius * (cos a * axis_u + sin a * axis_v), angles in radians."""
    out = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        out.append(tuple(center[k] + radius * (math.cos(a) * axis_u[k] + math.sin(a) * axis_v[k]) for k in range(3)))
    return out


def bm_sweep(bm, pts, profile, side, mat=0, closed_profile=False, uv_scale=1.0):
    """
    Sweep a 2D profile [(a, b), ...] along glTF points. 'side' is a fixed glTF unit vector: profile b runs
    along it, profile a runs along (tangent x side). Use it for channels, rails and trims on planar paths.
    """
    from mathutils import Vector

    p = [Vector(g2b(*q)) for q in pts]
    s = Vector(g2b(*side)).normalized()
    uv = bm.loops.layers.uv.verify()
    rings, dist = [], 0.0
    for i, c in enumerate(p):
        t = (p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)]).normalized()
        n = t.cross(s).normalized()
        if i > 0:
            dist += (c - p[i - 1]).length
        rings.append(([bm.verts.new(c + n * a + s * b) for a, b in profile], dist))
    plen = [0.0]
    for (a0, b0), (a1, b1) in zip(profile[:-1], profile[1:]):
        plen.append(plen[-1] + math.hypot(a1 - a0, b1 - b0))
    np_ = len(profile)
    count = np_ if closed_profile else np_ - 1
    faces = []
    for (r0, d0), (r1, d1) in zip(rings[:-1], rings[1:]):
        for k in range(count):
            k1 = (k + 1) % np_
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.material_index = mat
            f.smooth = True
            pk1 = plen[k1] if k1 else plen[-1] + 0.01
            for lp, (uu, vv) in zip(f.loops, ((plen[k], d0), (pk1, d0), (pk1, d1), (plen[k], d1))):
                lp[uv].uv = (uu * uv_scale, vv * uv_scale)
            faces.append(f)
    if closed_profile:
        for ring, flip in ((rings[0][0], True), (rings[-1][0], False)):
            f = bm.faces.new(ring[::-1] if flip else ring)
            f.material_index = mat
            faces.append(f)
    return faces


def bm_lathe(bm, base, axis, profile, mat=0, segs=24, uv_scale=1.0):
    """Revolve profile [(radius, t), ...] around the glTF axis direction starting at glTF point base."""
    from mathutils import Vector

    o = Vector(g2b(*base))
    ax = Vector(g2b(*axis)).normalized()
    ref = ax.cross(Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))).normalized()
    ref2 = ax.cross(ref)
    uv = bm.loops.layers.uv.verify()
    rings = []
    for r, t in profile:
        if r <= 1e-7:
            rings.append([bm.verts.new(o + ax * t)])
        else:
            rings.append([bm.verts.new(o + ax * t + (ref * math.cos(a) + ref2 * math.sin(a)) * r)
                          for a in (2 * math.pi * k / segs for k in range(segs))])
    faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(segs):
            k1 = (k + 1) % segs
            if len(r0) == 1 and len(r1) == 1:
                continue
            if len(r0) == 1:
                vs = (r0[0], r1[k1], r1[k])
            elif len(r1) == 1:
                vs = (r0[k], r0[k1], r1[0])
            else:
                vs = (r0[k], r0[k1], r1[k1], r1[k])
            f = bm.faces.new(vs)
            f.material_index = mat
            f.smooth = True
            for lp in f.loops:
                rel = lp.vert.co - o
                tt = rel.dot(ax)
                ang = math.atan2(rel.dot(ref2), rel.dot(ref))
                lp[uv].uv = ((ang / (2 * math.pi) + 0.5) * uv_scale * 0.2, tt * uv_scale)
            faces.append(f)
    return faces


def bm_sheet(bm, origin, u_dir, v_dir, us, vs, height_fn, mat=0, uv_scale=1.0, flip=False):
    """
    Heightfield sheet: grid lines us x vs (meters) from glTF origin along glTF unit vectors u_dir, v_dir;
    height_fn(u, v) is the offset along u_dir x v_dir. Use it for stamped panels.
    """
    from mathutils import Vector

    o = Vector(g2b(*origin))
    ud, vd = Vector(g2b(*u_dir)), Vector(g2b(*v_dir))
    nd = ud.cross(vd).normalized()
    uv = bm.loops.layers.uv.verify()
    grid = [[bm.verts.new(o + ud * u + vd * v + nd * height_fn(u, v)) for u in us] for v in vs]
    faces = []
    for j in range(len(vs) - 1):
        for i in range(len(us) - 1):
            quad = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
            f = bm.faces.new(quad[::-1] if flip else quad)
            f.material_index = mat
            f.smooth = True
            for lp in f.loops:
                rel = lp.vert.co - o
                lp[uv].uv = (rel.dot(ud) * uv_scale, rel.dot(vd) * uv_scale)
            faces.append(f)
    keep_winding(bm, faces)
    return faces


def panel_lines(lo, hi, panels, slope):
    """Grid lines for bm_sheet covering [lo, hi] with slope lines around each (p0, p1) panel span."""
    xs = {lo, hi}
    for p0, p1 in panels:
        xs.update((p0, p0 + slope, p1 - slope, p1))
    return sorted(xs)


def panel_height(panels_u, panels_v, slope, depth):
    """height_fn for bm_sheet: 'depth' inside every (u span) x (v span) panel, sloped over 'slope' meters."""

    def ramp(x, spans):
        best = 0.0
        for p0, p1 in spans:
            best = max(best, min(1.0, max(0.0, (x - p0) / slope), max(0.0, (p1 - x) / slope)))
        return best

    return lambda u, v: depth * min(ramp(u, panels_u), ramp(v, panels_v))


# ---------------------------------------------------------------------------
# Poly Haven models
# ---------------------------------------------------------------------------
def import_ph_model(asset, name, res="2k", tex_size=1024, parent=None, loc=(0, 0, 0), yaw_deg=0.0, scale=1.0,
                    ground=True, mat_prefix="gw_ph_", only=None, rot=None):
    """
    Import a Poly Haven model as one mesh object. Textures are resampled to tex_size. The object's origin is
    at loc (glTF); with ground=True the model's lowest point sits on loc's y.
    """
    from mathutils import Matrix

    before_o, before_i, before_m = set(bpy.data.objects), set(bpy.data.images), set(bpy.data.materials)
    bpy.ops.import_scene.gltf(filepath=ph_model(asset, res))
    objs = [o for o in bpy.data.objects if o not in before_o]
    for im in [i for i in bpy.data.images if i not in before_i]:
        if max(im.size) > tex_size:
            f = tex_size / max(im.size)
            im.scale(max(4, int(im.size[0] * f)), max(4, int(im.size[1] * f)))
            im.pack()
    for m in [m for m in bpy.data.materials if m not in before_m]:
        if not m.name.startswith(mat_prefix):
            m.name = mat_prefix + m.name
    meshes = [o for o in objs if o.type == "MESH"]
    extras = [o.name for o in objs if o.type != "MESH"]
    if only is not None:
        drop = [o for o in meshes if o.name not in only]
        meshes = [o for o in meshes if o.name in only]
        for o in drop:
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for n in extras:
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n])
    me = obj.data
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) * scale
    cx, cy = (co[:, 0].min() + co[:, 0].max()) / 2, (co[:, 1].min() + co[:, 1].max()) / 2
    co -= np.array([cx, cy, co[:, 2].min() if ground else (co[:, 2].min() + co[:, 2].max()) / 2], dtype=np.float32)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    obj.name = name
    me.name = name
    obj.matrix_world = Matrix.Translation(g2b(*loc)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    if rot is not None:
        obj.matrix_world = obj.matrix_world @ rot
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def export_glb(path, quality=88):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_vertex_color="MATERIAL",
        export_image_format="WEBP",
        export_image_quality=quality,
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=7,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_draco_color_quantization=8,
    )
    size = os.path.getsize(path)
    print(f"[gw] exported {path} ({size} bytes, {size / 1048576:.2f} MiB)")
    return size


def preview_render(path, cam_gltf, look_gltf, lights, lens=22.0, size=(1280, 854), samples=48, engine="CYCLES"):
    """Quick still for self-review. lights: [(pos_gltf, watts, (r, g, b), radius_m), ...]."""
    from mathutils import Vector

    scene = bpy.context.scene
    cam = bpy.data.objects.new("_cam", bpy.data.cameras.new("_cam"))
    scene.collection.objects.link(cam)
    cam.location = g2b(*cam_gltf)
    cam.rotation_euler = (Vector(g2b(*look_gltf)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.data.clip_start = 0.02
    scene.camera = cam
    made = [cam]
    for pos, watts, col, rad in lights:
        ld = bpy.data.lights.new("_l", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = watts, col, rad
        lo = bpy.data.objects.new("_l", ld)
        lo.location = g2b(*pos)
        scene.collection.objects.link(lo)
        made.append(lo)
    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    scene.view_settings.view_transform = "AgX"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_w")
    scene.world.use_nodes = True
    sky = float(os.environ.get("EPIPHANY_PREVIEW_SKY", "0"))  # > 0: an overcast daylight sky of that strength
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (
        (0.55 * sky, 0.62 * sky, 0.72 * sky, 1.0) if sky > 0 else (0.01, 0.012, 0.02, 1.0))
    bpy.ops.render.render(write_still=True)
    for o in made:
        bpy.data.objects.remove(o)
