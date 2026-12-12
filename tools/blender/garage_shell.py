#!/usr/bin/env python3
"""
Epiphany Act 1 garage shell builder (Blender 5.2): walls, floor, ceiling, doors, window, wiring.

Run:   blender --background --python tools/blender/garage_shell.py
Writes assets/garage_shell.glb and assets/garage_shell.json (node list and collision boxes).

All dimensions are glTF Y-up meters; see gw_common.py. The brick is real relief geometry cut from the
scan's own displacement map, so the geometry and the texture always agree.
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gw_common as gw  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "garage_shell.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "garage_shell.json")

# Room interior faces
X0, X1 = -3.40, 3.40
Z_BACK, Z_FRONT = -3.15, 3.15
H_ROOM = 3.00

BRICK_ASSET = "red_brick"
BRICK_TILE_M = 1.40  # the scan covers 1.4 m
BRICK_RELIEF_M = 0.010  # mortar recess below the brick faces


# ---------------------------------------------------------------------------
# Brick relief tile
# ---------------------------------------------------------------------------
def brick_height_grid(n):
    """Periodic (n+1) x (n+1) height grid in meters: 0 at the typical brick face, negative in the mortar."""
    d = gw.load_np(gw.ph_tex(BRICK_ASSET, "disp"), 1024, "Non-Color")[:, :, 0]
    face, mortar = np.percentile(d, 75), np.percentile(d, 8)
    t = np.linspace(0.0, 1.0, n, endpoint=False)
    uu, vv = np.meshgrid(t, t)
    h, w = d.shape
    x, y = uu * w, vv * h
    x0, y0 = np.floor(x).astype(int) % w, np.floor(y).astype(int) % h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    fx, fy = x - np.floor(x), y - np.floor(y)
    g = (d[y0, x0] * (1 - fx) + d[y0, x1] * fx) * (1 - fy) + (d[y1, x0] * (1 - fx) + d[y1, x1] * fx) * fy
    g = np.pad(g, ((0, 1), (0, 1)), mode="wrap")
    return np.clip((g - face) * (BRICK_RELIEF_M / (face - mortar)), -0.018, 0.005).astype(np.float32)


def brick_tile(n=384, target_tris=9000):
    """
    One tile of brick relief as (verts (V,3): u, v, depth in meters; tris (F,3)).
    The border vertices are kept so neighboring tiles weld without cracks.
    """
    hgt = brick_height_grid(n)
    step = BRICK_TILE_M / n
    jj, ii = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
    verts = np.stack([ii * step, jj * step, hgt], axis=-1).reshape(-1, 3)
    a = (jj[:-1, :-1] * (n + 1) + ii[:-1, :-1]).ravel()
    b, c, d = a + 1, a + n + 2, a + n + 1
    tris = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    me = gw.mesh_from_arrays("_brick_tile_src", verts, tris)
    obj = gw.link(bpy.data.objects.new("_brick_tile_src", me))
    border = ((ii == 0) | (ii == n) | (jj == 0) | (jj == n)).ravel()
    vg = obj.vertex_groups.new(name="interior")
    vg.add(np.flatnonzero(~border).tolist(), 1.0, "REPLACE")
    vg.add(np.flatnonzero(border).tolist(), 0.0, "REPLACE")
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio = target_tris / len(tris)
    mod.vertex_group = "interior"
    mod.vertex_group_factor = 1000.0
    mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    v, t = gw.mesh_arrays(out)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(out)
    return v, t


def brick_band_height(n=384, near=1.10):
    """Height of the bed joint nearest to 'near' meters, so the paint line follows a mortar course."""
    rows = brick_height_grid(n)[:-1, :-1].mean(axis=1)
    j = int(round(near / BRICK_TILE_M * n))
    win = rows[j - 14: j + 15]
    return (j - 14 + int(np.argmin(win))) * BRICK_TILE_M / n


def painted_brick_images(size):
    """Paint over the same brick scan: (color, orm) arrays. Paint is chipped off the arrises and in patches."""
    col = gw.load_np(gw.ph_tex(BRICK_ASSET, "diff"), size, "sRGB")
    arm = gw.load_np(gw.ph_tex(BRICK_ASSET, "arm"), size, "Non-Color")
    hgt = gw.load_np(gw.ph_tex(BRICK_ASSET, "disp"), size, "Non-Color")[:, :, 0]
    gy, gx = np.gradient(hgt)
    edge = np.hypot(gx, gy)
    edge = np.clip(edge / np.percentile(edge, 97), 0.0, 1.0)
    n_lo = gw.fbm((size, size), 9, 11, 4, periodic=True)
    n_hi = gw.fbm((size, size), 70, 23, 3, periodic=True)
    chip = np.clip((edge * 0.9 + n_hi * 1.0 + n_lo * 0.75 - 1.47) * 9.0, 0.0, 1.0)[:, :, None]
    ao = arm[:, :, 0:1]
    paint = np.array([0.60, 0.585, 0.52], dtype=np.float32) * (0.80 + 0.20 * n_lo[:, :, None]) * (0.50 + 0.50 * ao)
    out_col = paint * (1 - chip) + col * 0.85 * chip
    out_arm = arm.copy()
    out_arm[:, :, 1] = (0.46 + 0.10 * n_hi) * (1 - chip[:, :, 0]) + arm[:, :, 1] * chip[:, :, 0]
    return out_col, out_arm


def aged_brick(col):
    """Take the showroom saturation out of the scan: dusty, slightly darker brick."""
    lum = col.mean(axis=2, keepdims=True)
    return (lum + (col - lum) * 0.50) * 0.92


def gray_concrete(col):
    """The scan is warm tan; a garage slab is grayer."""
    lum = col.mean(axis=2, keepdims=True)
    return (lum + (col - lum) * 0.45) * np.array([0.90, 0.90, 0.89], dtype=np.float32)


CEILING_WHITE = np.array([0.80, 0.775, 0.69], dtype=np.float32)  # flat ceiling white, yellowed (sRGB)


def paint_over(name, asset, size, seed, normal_strength=0.55):
    """Worn flat ceiling white rolled over a Poly Haven scan: the scan's relief shows through, its color only where
    the coat is thin; a little dust settles in it."""
    col = gw.load_np(gw.ph_tex(asset, "diff"), size, "sRGB")
    lum = col.mean(axis=2, keepdims=True)
    lum = (lum - lum.mean()) / (lum.std() + 1e-6)
    thin = np.clip((gw.fbm((size, size), 6, seed, 4, periodic=True) - 0.62) * 4.0, 0.0, 1.0)[..., None]
    dust = gw.fbm((size, size), 14, seed + 1, 3, periodic=True)[..., None]
    paint = CEILING_WHITE * (1.0 + 0.035 * lum) * (0.93 + 0.08 * dust)
    out = paint * (1.0 - 0.30 * thin) + col * 0.30 * thin
    arm = gw.load_np(gw.ph_tex(asset, "arm"), max(512, size // 2), "Non-Color")
    arm[..., 1] = 0.84 + 0.08 * arm[..., 1]
    arm[..., 2] = 0.0
    return gw.pbr_material(name, color=gw.np_image(name + "_color", out.astype(np.float32), "sRGB"),
                           normal=gw.np_image(name + "_normal", gw.load_np(gw.ph_tex(asset, "nor_gl"), size, "Non-Color"), "Non-Color"),
                           orm=gw.np_image(name + "_orm", arm, "Non-Color"), normal_strength=normal_strength)


def water_stain_image(size=512, seed=17):
    """A dried roof-leak stain: pale tan inside, a darker brown tide line at its ragged edge (RGBA)."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) / size * 2.0 - 1.0
    ang = np.arctan2(y, x)
    wob = gw.fbm((size, size), 5, seed, 4)
    r = np.hypot(x * 1.0, y * 1.25) / (0.78 + 0.16 * np.sin(3 * ang + 1.3) * 0.5 + 0.22 * (wob - 0.5))
    inner = np.clip((1.0 - r) * 6.0, 0.0, 1.0)
    tide = np.exp(-((r - 0.97) / 0.035) ** 2) + 0.6 * np.exp(-((r - 0.80) / 0.03) ** 2)
    a = np.clip(0.30 * inner * (0.6 + 0.6 * wob) + 0.75 * tide * (r < 1.06), 0.0, 0.85)
    c = np.stack([0.55 - 0.15 * tide, 0.44 - 0.14 * tide, 0.28 - 0.10 * tide], axis=-1)
    return np.concatenate([np.clip(c, 0, 1), a[..., None]], axis=-1).astype(np.float32)


def aged_wood(col, value):
    """Old framing lumber: the orange of fresh veneer goes gray-brown."""
    lum = col.mean(axis=2, keepdims=True)
    return (lum + (col - lum) * 0.55) * value * np.array([1.0, 0.95, 0.88], dtype=np.float32)


def wall_grime(u, v, d, u_len, v_len, seed, streaks, u_off=0.0):
    """Unique per-wall dirt plus subtle per-brick kiln variation as a multiplier (V,3)."""
    shape = (max(8, int(v_len * 24)), max(8, int(u_len * 24)))
    lo = gw.bilinear(gw.fbm(shape, u_len / 0.9, seed, 4), u / u_len, v / v_len)
    mid = gw.bilinear(gw.fbm(shape, u_len / 0.22, seed + 5, 3), u / u_len, v / v_len)
    dirt = 0.34 * np.clip(1.25 - 1.5 * lo, 0.0, 1.0)
    dirt += 0.60 * np.exp(-v / (0.07 + 0.30 * mid))
    dirt += 0.22 * np.clip((v - (v_len - 0.55)) / 0.55, 0.0, 1.0) * (0.5 + mid)
    dirt += 0.22 * np.clip(-d / BRICK_RELIEF_M, 0.0, 1.0)
    for su, sv, width, length, strength in streaks:
        fall = np.clip(1.0 - (sv - v) / length, 0.0, 1.0) * (v < sv)
        dirt += strength * np.exp(-((u - su) / width) ** 2) * fall * (0.4 + 0.9 * mid)
    dirt = np.clip(dirt, 0.0, 0.85)[:, None]
    col = (1.0 - dirt) * (1.0 - dirt * np.array([0.0, 0.06, 0.14], dtype=np.float32))

    # Per-brick ID variation aligned to the red_brick scan's exact 20 courses x 6 running-bond bricks per 1.40 m tile.
    # Breaks up tile repetition across the painted dado and raw upper brick while keeping recessed mortar uniform.
    course_h = BRICK_TILE_M / 20.0
    brick_w = BRICK_TILE_M / 6.0
    row = np.floor(v / course_h + 0.04).astype(np.int64)
    u_world = u + u_off + (row & 1) * (0.5 * brick_w)
    bcol = np.floor(u_world / brick_w + 0.14).astype(np.int64)
    h = (row * 73856093) ^ (bcol * 19349663) ^ (seed * 83492791)
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h1 = ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0
    h2 = (((h * 2654435761) >> 16) & 0xFFFF).astype(np.float32) / 65535.0
    h3 = (((h * 2246822519) >> 16) & 0xFFFF).astype(np.float32) / 65535.0
    face_mask = np.clip((d + 0.0035) / 0.0035, 0.0, 1.0)
    clinker = (h3 > 0.91).astype(np.float32) * 0.14
    val_mult = 1.0 + face_mask * ((h1 - 0.5) * 0.22 - clinker)
    warm = (h2 - 0.5) * face_mask
    tint = np.stack([
        val_mult * (1.0 + 0.10 * warm),
        val_mult * (1.0 + 0.02 * warm),
        val_mult * (1.0 - 0.09 * warm),
    ], axis=1).astype(np.float32)
    return np.clip(col * tint, 0.05, 1.0)


def rect_minus_holes(u_len, v_len, holes):
    """Rectangles (u0, u1, v0, v1) covering the wall around at most one hole."""
    if not holes:
        return [(0.0, u_len, 0.0, v_len)]
    hu0, hu1, hv0, hv1 = holes[0]
    out = [(0.0, hu0, 0.0, v_len), (hu1, u_len, 0.0, v_len), (hu0, hu1, hv1, v_len)]
    if hv0 > 0.0:
        out.append((hu0, hu1, 0.0, hv0))
    return [r for r in out if r[1] - r[0] > 1e-4 and r[3] - r[2] > 1e-4]


def brick_wall(name, origin, u_dir, normal, u_len, v_len, holes, tile, mats, u_off, seed, band_v, streaks=(), parent=None):
    """
    A wall of real brick relief. Wall-local u runs along u_dir from origin (glTF), v is up, depth is along
    normal (into the room). holes: [(u0, u1, v0, v1)]. Faces below band_v get the painted material.
    """
    tv, tt = tile
    T = BRICK_TILE_M
    vs, ts, base = [], [], 0
    for j in range(int(math.ceil(v_len / T))):
        for i in range(int(math.floor(u_off / T)), int(math.ceil((u_off + u_len) / T))):
            vs.append(tv + np.array([i * T - u_off, j * T, 0.0], dtype=np.float32))
            ts.append(tt + base)
            base += len(tv)
    V, F = np.concatenate(vs), np.concatenate(ts)
    _, first, inv = np.unique(np.round(V / 2e-4).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    V, F = V[first], inv.ravel()[F]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    me = gw.mesh_from_arrays(name + "_src", V, F)
    bm = gw.new_bm()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)

    def cut(co, no, clear):
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=co, plane_no=no, clear_outer=clear)

    cut((0, 0, 0), (-1, 0, 0), True)
    cut((u_len, 0, 0), (1, 0, 0), True)
    cut((0, 0, 0), (0, -1, 0), True)
    cut((0, v_len, 0), (0, 1, 0), True)
    cut((0, band_v, 0), (0, 1, 0), False)
    for hu0, hu1, hv0, hv1 in holes:
        cut((hu0, 0, 0), (1, 0, 0), False)
        cut((hu1, 0, 0), (1, 0, 0), False)
        if hv0 > 0.0:
            cut((0, hv0, 0), (0, 1, 0), False)
        cut((0, hv1, 0), (0, 1, 0), False)
        dead = [f for f in bm.faces
                if hu0 < (c := f.calc_center_median()).x < hu1 and hv0 < c.y < hv1]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    tmp = bpy.data.meshes.new(name + "_tmp")
    bm.to_mesh(tmp)
    bm.free()
    V, F = gw.mesh_arrays(tmp)
    bpy.data.meshes.remove(tmp)

    u, v, d = V[:, 0], V[:, 1], V[:, 2]
    mat_idx = (V[F][:, :, 1].mean(axis=1) < band_v).astype(np.int32)
    uvs = np.stack([(u + u_off) / T, v / T], axis=1)
    colors = wall_grime(u, v, d, u_len, v_len, seed, streaks, u_off=u_off)
    o, ud, nd = np.array(origin, dtype=np.float32), np.array(u_dir, dtype=np.float32), np.array(normal, dtype=np.float32)
    world = o[None, :] + u[:, None] * ud[None, :] + v[:, None] * np.array([0, 1, 0], dtype=np.float32) + d[:, None] * nd[None, :]
    blender = np.stack([world[:, 0], -world[:, 2], world[:, 1]], axis=1)
    out = gw.mesh_from_arrays(name, blender, F, uvs=uvs, colors=colors, mat_idx=mat_idx)
    out.materials.append(mats["brick"])
    out.materials.append(mats["brick_painted"])
    obj = gw.link(bpy.data.objects.new(name, out), parent)

    # Plain backing behind the relief so no light leaks through the mortar joints
    bb = gw.new_bm()
    for r0, r1, s0, s1 in rect_minus_holes(u_len, v_len, holes):
        uc, vc = (r0 + r1) / 2, (s0 + s1) / 2
        c = o + uc * ud + np.array([0, vc, 0]) - 0.125 * nd
        size = (abs(ud[0]) * (r1 - r0) + abs(nd[0]) * 0.19, s1 - s0, abs(ud[2]) * (r1 - r0) + abs(nd[2]) * 0.19)
        gw.bm_box(bb, tuple(float(x) for x in c), size, mat=0)
    gw.obj_from_bm(name + "_backing", bb, [mats["backing"]], parent=parent, smooth_angle=None)
    return obj


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def build_materials():
    m = {}
    m["brick"] = gw.ph_material("gw_brick_wall", BRICK_ASSET, 2048, vertex_color=True, color_fn=aged_brick)
    pcol, parm = painted_brick_images(2048)
    nrm_img = next(n.image for n in m["brick"].node_tree.nodes if n.type == "TEX_IMAGE" and n.image.name.endswith("_normal"))
    m["brick_painted"] = gw.pbr_material(
        "gw_brick_painted_band",
        color=gw.np_image("gw_brick_painted_band_color", pcol, "sRGB"),
        normal=nrm_img,
        orm=gw.np_image("gw_brick_painted_band_orm", parm[::2, ::2], "Non-Color"),
        vertex_color=True,
        normal_strength=0.75,
    )
    m["backing"] = gw.pbr_material("gw_wall_backing", base=(0.05, 0.045, 0.04), roughness=1.0)
    m["concrete"] = gw.ph_material("gw_concrete_floor", "garage_floor", 2048, vertex_color=True, color_fn=gray_concrete)
    m["concrete_plain"] = gw.variant(m["concrete"], "gw_concrete_step")
    m["exterior_driveway"] = gw.variant(m["concrete"], "gw_exterior_driveway", vertex_color=True)
    m["exterior_curb"] = gw.variant(m["concrete"], "gw_exterior_curb")
    # The ceiling is painted: sheathing and joist bottoms in worn flat white, the joist sides left bare
    m["ceiling_paint"] = paint_over("gw_ceiling_painted_osb", "oriented_strand_board", 1024, 41)
    m["joist_paint"] = paint_over("gw_joist_painted_bottom", "plywood", 512, 43, normal_strength=0.45)
    m["paint_flat"] = gw.pbr_material("gw_ceiling_paint_runs", base=(0.60, 0.56, 0.43), roughness=0.82)
    m["water_stain"] = gw.pbr_material("gw_ceiling_water_stain", color=gw.np_image("gw_ceiling_water_stain_color", water_stain_image()),
                                       roughness=0.9, alpha=True)
    m["lumber"] = gw.ph_material("gw_framing_lumber", "plywood", 1024, color_fn=lambda c: aged_wood(c, 0.92))
    m["header_timber"] = gw.ph_material("gw_header_timber", "plywood", 512, color_fn=lambda c: aged_wood(c, 0.42))
    _ht_bsdf = m["header_timber"].node_tree.nodes["Principled BSDF"]
    _ht_bsdf.inputs["Roughness"].default_value = 0.94
    _ht_bsdf.inputs["Metallic"].default_value = 0.0
    for _lnk in list(_ht_bsdf.inputs["Roughness"].links):
        m["header_timber"].node_tree.links.remove(_lnk)
    m["door_steel"] = gw.worn_paint_material("gw_garage_door_steel", (0.74, 0.73, 0.69), seed=3, dirt=0.26, roughness=0.40)
    m["paint_trim"] = gw.worn_paint_material("gw_house_door_paint", (0.72, 0.70, 0.64), seed=9, dirt=0.16, roughness=0.36)
    m["galv"] = gw.galvanized_material("gw_galvanized_steel", seed=5)
    m["galv_rusty"] = gw.galvanized_material("gw_galvanized_steel_rusty", seed=8, base=0.50, rust=0.42)
    m["spring"] = gw.pbr_material("gw_spring_steel_oiled", base=(0.045, 0.045, 0.05), roughness=0.38, metallic=1.0)
    m["rubber"] = gw.pbr_material("gw_rubber_black", base=(0.02, 0.02, 0.02), roughness=0.85)
    m["nylon"] = gw.pbr_material("gw_nylon_roller", base=(0.75, 0.74, 0.70), roughness=0.5)
    m["brass"] = gw.pbr_material("gw_brass_worn", base=(0.72, 0.53, 0.24), roughness=0.36, metallic=1.0)
    m["aluminum"] = gw.pbr_material("gw_aluminum_mill", base=(0.72, 0.73, 0.74), roughness=0.42, metallic=1.0)
    m["ivory"] = gw.pbr_material("gw_plastic_ivory", base=(0.74, 0.70, 0.58), roughness=0.38)
    m["dark"] = gw.pbr_material("gw_slot_dark", base=(0.012, 0.012, 0.012), roughness=0.9)
    m["glass"] = gw.pbr_material("gw_window_glass", base=(0.03, 0.04, 0.05), roughness=0.06, transmission=1.0, ior=1.52,
                                 double_sided=True)
    m["night"] = gw.pbr_material("gw_night_backdrop", base=(0.004, 0.006, 0.012), roughness=1.0,
                                 emission=(0.004, 0.006, 0.012), emission_strength=1.0)
    m["oil"] = None  # filled by build_floor
    m["cable_white"] = gw.pbr_material("gw_cable_jacket_white", base=(0.70, 0.68, 0.60), roughness=0.55)
    m["cable_yellow"] = gw.pbr_material("gw_cable_jacket_yellow", base=(0.78, 0.60, 0.12), roughness=0.55)
    m["panel_steel"] = gw.worn_paint_material("gw_panel_steel_gray", (0.58, 0.60, 0.59), seed=21, dirt=0.22, roughness=0.45)
    m["label_white"] = gw.pbr_material("gw_label_silver_white", base=(0.78, 0.78, 0.76), roughness=0.35)
    m["label_ink"] = gw.pbr_material("gw_label_ink_black", base=(0.02, 0.02, 0.02), roughness=0.4)
    m["label_yellow"] = gw.pbr_material("gw_label_warning_yellow", base=(0.85, 0.66, 0.05), roughness=0.4)
    m["card_paper"] = gw.pbr_material("gw_index_card", base=(0.80, 0.77, 0.66), roughness=0.85)
    m["ink_blue"] = gw.pbr_material("gw_card_rule_blue", base=(0.30, 0.45, 0.66), roughness=0.85)
    m["tape"] = gw.pbr_material("gw_tape_yellowed", base=(0.72, 0.64, 0.44), roughness=0.3)
    m["dust"] = gw.pbr_material("gw_dust_layer", base=(0.42, 0.40, 0.36), roughness=1.0)
    m["tube"] = gw.pbr_material("gw_shop_tube_emissive", base=(1.0, 1.0, 1.0), roughness=0.3,
                                emission=(1.0, 0.96, 0.88), emission_strength=6.0)
    return m


def build_walls(mats, root):
    tile = brick_tile()
    band = brick_band_height()
    print(f"[shell] brick tile {len(tile[1])} tris, paint line at {band:.3f} m")
    e = 0.02
    walls = [
        # name, origin, u_dir, normal, u_len, holes, u_off, seed, streaks (u, v_top, width, length, strength)
        ("garage_wall_back", (X0 - e, 0, Z_BACK), (1, 0, 0), (0, 0, 1), X1 - X0 + 2 * e, [], 0.31, 101,
         [(1.46, 3.0, 0.05, 1.9, 0.20), (5.2, 3.0, 0.09, 1.4, 0.16)]),
        ("garage_wall_left", (X0, 0, Z_FRONT + e), (0, 0, -1), (1, 0, 0), Z_FRONT - Z_BACK + 2 * e,
         [(Z_FRONT + e - WIN_Z1, Z_FRONT + e - WIN_Z0, WIN_Y0, WIN_Y1)], 0.77, 202,
         [(Z_FRONT + e - WIN_Z1 + 0.06, WIN_Y0, 0.06, 0.9, 0.34), (Z_FRONT + e - WIN_Z0 - 0.06, WIN_Y0, 0.07, 1.1, 0.38),
          (Z_FRONT + e - 0.45, WIN_Y0, 0.30, 0.5, 0.18)]),
        ("garage_wall_right", (X1, 0, Z_BACK - e), (0, 0, 1), (-1, 0, 0), Z_FRONT - Z_BACK + 2 * e,
         [(HD_Z - HD_HALF - Z_BACK + e, HD_Z + HD_HALF - Z_BACK + e, 0.0, HD_TOP)], 1.05, 303, [(1.3, 3.0, 0.07, 1.6, 0.18)]),
        ("garage_wall_front", (X1 + e, 0, Z_FRONT), (-1, 0, 0), (0, 0, -1), X1 - X0 + 2 * e,
         [(X1 + e - GD_W / 2, X1 + e + GD_W / 2, 0.0, GD_H)], 0.52, 404, []),
    ]
    for name, origin, ud, nd, u_len, holes, u_off, seed, streaks in walls:
        o = brick_wall(name, origin, ud, nd, u_len, H_ROOM, holes, tile, mats, u_off, seed, band, streaks, parent=root)
        print(f"[shell] {name}: {len(o.data.polygons)} tris")


# ---------------------------------------------------------------------------
# Floor
# ---------------------------------------------------------------------------
JOINT_X, JOINT_Z = 0.0, -0.35
FLOOR_TILE_M = 1.886


def _grid_lines(lo, hi, step, joints):
    xs = set(np.round(np.arange(lo, hi + 1e-6, step), 5).tolist())
    xs.add(hi)
    for j in joints:
        xs = {x for x in xs if abs(x - j) > 0.02}
        xs.update((j - 0.016, j - 0.006, j, j + 0.006, j + 0.016))
    return np.array(sorted(xs), dtype=np.float32)


def _joint_depth(d):
    """Saw-cut control joint profile: 12 mm wide, 11 mm deep, eased edges."""
    return np.where(d < 0.003, -0.011, np.where(d < 0.0065, -0.004, 0.0))


def oil_stain_image(size=1024):
    """Four different oil stains in a 2 x 2 atlas (RGBA): soaked dark blotches with a darker ring and drips."""
    half = size // 2
    out = np.zeros((size, size, 4), dtype=np.float32)
    yy, xx = np.meshgrid(np.linspace(-1, 1, half), np.linspace(-1, 1, half), indexing="ij")
    for k in range(4):
        rng = np.random.default_rng(900 + k)
        warp = gw.fbm((half, half), 5, 40 + k, 4) - 0.5
        fine = gw.fbm((half, half), 30, 60 + k, 3) - 0.5
        field = np.zeros((half, half), dtype=np.float32)
        for _ in range(5 + 2 * k):
            cx, cy = rng.uniform(-0.45, 0.45, 2)
            r = rng.uniform(0.10, 0.42)
            field = np.maximum(field, 1.0 - np.hypot(xx - cx, yy - cy) / r)
        for _ in range(26):
            cx, cy = rng.uniform(-0.85, 0.85, 2)
            r = rng.uniform(0.012, 0.045)
            field = np.maximum(field, (1.0 - np.hypot(xx - cx, yy - cy) / r) * 0.8)
        field = field + warp * 0.55 + fine * 0.12
        body = np.clip(field * 6.0, 0.0, 1.0)
        ring = np.clip(1.0 - np.abs(field - 0.06) * 14.0, 0.0, 1.0) * body
        alpha = np.clip(body * (0.50 + 0.20 * (warp + 0.5)) + ring * 0.25, 0.0, 0.86)
        alpha *= np.clip((1.0 - np.maximum(np.abs(xx), np.abs(yy))) * 12.0, 0.0, 1.0)
        tile = np.zeros((half, half, 4), dtype=np.float32)
        tile[:, :, 0], tile[:, :, 1], tile[:, :, 2] = 0.070 + 0.03 * ring, 0.058 + 0.025 * ring, 0.045 + 0.02 * ring
        tile[:, :, 3] = alpha
        out[(k // 2) * half:(k // 2 + 1) * half, (k % 2) * half:(k % 2 + 1) * half] = tile
    return out


def build_floor(mats, root):
    xs = _grid_lines(X0 - 0.03, X1 + 0.03, 0.085, [JOINT_X])
    zs = _grid_lines(Z_BACK - 0.03, Z_FRONT + 0.24, 0.085, [JOINT_Z, Z_FRONT + 0.02])
    gx, gz = np.meshgrid(xs, zs)
    dj = np.minimum(np.minimum(np.abs(gx - JOINT_X), np.abs(gz - JOINT_Z)), np.abs(gz - (Z_FRONT + 0.02)))
    y = _joint_depth(dj)
    y = y - np.clip(gz - (Z_FRONT + 0.02), 0.0, 1.0) * 0.05  # apron falls away from the door
    shape = (128, 136)
    u, v = (gx - xs[0]) / (xs[-1] - xs[0]), (gz - zs[0]) / (zs[-1] - zs[0])
    lo = gw.bilinear(gw.fbm(shape, 6, 71, 4), u, v)
    mid = gw.bilinear(gw.fbm(shape, 26, 73, 3), u, v)
    dirt = 0.26 * (1.0 - lo)
    for tx, strength, z_from in ((-2.60, 0.30, -1.9), (-1.10, 0.30, -1.9), (0.95, 0.13, -0.6), (2.45, 0.13, -0.6)):
        band = np.exp(-((gx - tx) / 0.105) ** 2) * np.clip((gz - z_from) / 0.5, 0.0, 1.0)
        dirt += strength * band * (0.45 + 1.0 * mid)
    wall_d = np.minimum(np.minimum(gx - X0, X1 - gx), gz - Z_BACK)
    dirt += 0.30 * np.exp(-np.clip(wall_d, 0.0, None) / 0.05)
    dirt -= 0.10 * np.exp(-np.clip(wall_d - 0.10, 0.0, None) / 0.35)  # dust settles lighter along the walls
    dirt += 0.50 * (y < -0.002)
    dirt += 0.22 * np.exp(-((gx + 1.85) / 0.75) ** 2 - ((gz + 1.25) / 0.9) ** 2) * (0.5 + mid)  # under the engine
    dirt = np.clip(dirt, 0.0, 0.8).ravel()[:, None]
    colors = (1.0 - dirt) * (1.0 - dirt * np.array([0.0, 0.04, 0.10], dtype=np.float32))
    nz, nx = gx.shape
    verts = np.stack([gx.ravel(), -gz.ravel(), y.ravel()], axis=1)
    a = (np.arange(nz - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    tris = np.concatenate([np.stack([a, a + nx, a + nx + 1], 1), np.stack([a, a + nx + 1, a + 1], 1)])
    uvs = np.stack([gx.ravel() / FLOOR_TILE_M, -gz.ravel() / FLOOR_TILE_M], axis=1)
    me = gw.mesh_from_arrays("garage_floor", verts, tris, uvs=uvs, colors=colors)
    me.materials.append(mats["concrete"])
    gw.link(bpy.data.objects.new("garage_floor", me), root)

    # Driveway apron outside the door: seamless continuation from the garage floor apron (z=3.37, y=-0.011),
    # extending to the street curb with expansion joints, subtle tire tracks, and damp concrete curb edges.
    dxs = _grid_lines(-2.85, 2.85, 0.28, [0.0])
    dzs = _grid_lines(Z_FRONT + 0.22, 13.26, 0.45, [6.0, 8.6, 11.22, 12.26])
    dgx, dgz = np.meshgrid(dxs, dzs)
    # Flare smoothly near the street curb (z > 12.26) into a real residential driveway apron cut
    flare = np.clip((dgz - 12.26) / 1.00, 0.0, 1.0) ** 1.4
    dgx = dgx * (1.0 + 0.16 * flare)
    dj = np.minimum(
        np.abs(dgx),
        np.minimum(np.minimum(np.abs(dgz - 6.0), np.abs(dgz - 8.6)), np.minimum(np.abs(dgz - 11.22), np.abs(dgz - 12.26))),
    )
    dy = -0.011 - np.clip(dgz - (Z_FRONT + 0.22), 0.0, 12.0) * 0.0005 + _joint_depth(dj) * 0.8
    dn_lo = gw.bilinear(gw.fbm((64, 64), 6, 91, 4), (dgx + 3.4) / 6.8, (dgz - dzs[0]) / 10.0)
    dn_hi = gw.bilinear(gw.fbm((64, 64), 22, 93, 3), (dgx + 3.4) / 6.8, (dgz - dzs[0]) / 10.0)
    d_dirt = 0.22 * (1.0 - dn_lo) + 0.34 * (dj < 0.03)
    # Subtle tire-track wear aligned with the two bays
    for tx in (-2.05, -0.85, 0.85, 2.05):
        d_dirt += 0.11 * np.exp(-((dgx - tx) / 0.20) ** 2) * (0.55 + 0.65 * dn_hi)
    # Slightly darker soil/moisture edge along the left & right lawn borders
    edge_d = np.clip((np.abs(dgx) - 2.45) / 0.45, 0.0, 1.0)
    d_dirt += 0.22 * edge_d * (0.5 + 0.6 * dn_hi)
    d_val = np.clip(0.76 - d_dirt * 0.55, 0.32, 0.88).ravel()[:, None]
    d_col = d_val * np.array([0.96, 0.95, 0.92], dtype=np.float32)
    nz, nx = dgx.shape
    a = (np.arange(nz - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
    tris = np.concatenate([np.stack([a, a + nx, a + nx + 1], 1), np.stack([a, a + nx + 1, a + 1], 1)])
    me = gw.mesh_from_arrays("garage_driveway", np.stack([dgx.ravel(), -dgz.ravel(), dy.ravel()], axis=1), tris,
                             uvs=np.stack([dgx.ravel() / FLOOR_TILE_M + 0.37, -dgz.ravel() / FLOOR_TILE_M + 0.21], axis=1),
                             colors=d_col)
    me.materials.append(mats["exterior_driveway"])
    gw.link(bpy.data.objects.new("garage_driveway", me), root)

    # Oil stains: thin decals 1.5 mm above the slab
    mats["oil"] = gw.pbr_material("gw_floor_oil_stain", color=gw.np_image("gw_floor_oil_stain_color", oil_stain_image()),
                                  roughness=0.22, alpha=True)
    bm = gw.new_bm()
    uv = bm.loops.layers.uv.verify()
    stains = [(-1.80, -1.30, 1.05, 0.90, 0, 20), (-1.55, -0.55, 0.50, 0.55, 1, 110), (-2.30, 1.55, 0.45, 0.40, 2, 250),
              (1.10, 0.85, 0.70, 0.60, 3, 65), (2.20, 2.30, 0.40, 0.42, 1, 190), (0.35, -1.75, 0.30, 0.28, 2, 300)]
    for cx, cz, sx, sz, tile, yaw in stains:
        ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        quad = []
        for qx, qz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            px, pz = qx * sx / 2, qz * sz / 2
            quad.append(bm.verts.new(gw.g2b(cx + px * ca - pz * sa, 0.0015, cz + px * sa + pz * ca)))
        f = bm.faces.new(quad[::-1])
        gw.keep_winding(bm, [f])
        tu, tv = (tile % 2) * 0.5, (tile // 2) * 0.5
        for lp, (qu, qv) in zip(f.loops, ((0, 1), (1, 1), (1, 0), (0, 0))):
            lp[uv].uv = (tu + qu * 0.5, tv + qv * 0.5)
    gw.obj_from_bm("garage_floor_stains", bm, [mats["oil"]], parent=root, smooth_angle=None)


# ---------------------------------------------------------------------------
# Ceiling: joists, blocking, sheathing
# ---------------------------------------------------------------------------
JOIST_H, JOIST_T, JOIST_PITCH = 0.235, 0.038, 0.4064
JOIST_BOTTOM = H_ROOM - JOIST_H


def joist_positions():
    return [round(Z_BACK + 0.20 + k * JOIST_PITCH, 4) for k in range(16)]


def build_ceiling(mats, root):
    rng = np.random.default_rng(12)
    bm = gw.new_bm()
    uv = bm.loops.layers.uv.verify()
    quad = [bm.verts.new(gw.g2b(x, H_ROOM, z)) for x, z in ((X0 - 0.2, Z_BACK - 0.2), (X1 + 0.2, Z_BACK - 0.2),
                                                           (X1 + 0.2, Z_FRONT + 0.2), (X0 - 0.2, Z_FRONT + 0.2))]
    f = bm.faces.new(quad)
    gw.keep_winding(bm, [f])
    for lp in f.loops:
        lp[uv].uv = (lp.vert.co.x / 2.51, lp.vert.co.y / 2.51)
    gw.obj_from_bm("garage_ceiling_sheathing", bm, [mats["ceiling_paint"]], parent=root, smooth_angle=None)

    # Dried roof-leak stains on the painted sheathing, a hair below it
    bm = gw.new_bm()
    uv = bm.loops.layers.uv.verify()
    for cx, cz, sx, sz, yaw in ((-0.85, -1.95, 0.62, 0.48, 18.0), (2.35, 1.30, 0.34, 0.30, -40.0)):
        ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        quad = [bm.verts.new(gw.g2b(cx + qx * sx / 2 * ca - qz * sz / 2 * sa, H_ROOM - 0.0015, cz + qx * sx / 2 * sa + qz * sz / 2 * ca))
                for qx, qz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f = bm.faces.new(quad)
        gw.keep_winding(bm, [f])
        for lp, uvq in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv].uv = uvq
    gw.obj_from_bm("garage_ceiling_water_stain", bm, [mats["water_stain"]], parent=root, smooth_angle=None)

    bm = gw.new_bm()
    uv = bm.loops.layers.uv.verify()

    def lumber(center, size, long_axis):
        """A board with the grain along its long axis; each board samples a different stretch of the scan."""
        faces = gw.bm_box(bm, center, size, bevel=0.003, segs=1)
        ou, ov = rng.random(2)
        for f in faces:
            if f.normal.z < -0.7:  # the underside took the ceiling paint
                f.material_index = 1
            for lp in f.loops:
                co = lp.vert.co
                along = co.x if long_axis == "x" else co.y
                n = f.normal
                across = co.z if abs(n.z) < 0.7 else (co.y if long_axis == "x" else co.x)
                lp[uv].uv = (ou + along / 2.2, ov + across / 0.5)

    zs = joist_positions()
    placed = []
    for z in zs:
        yc, zc = JOIST_BOTTOM + JOIST_H / 2 + rng.uniform(-0.002, 0.002), z + rng.uniform(-0.003, 0.003)
        lumber((0.0, yc, zc), (X1 - X0 + 0.04, JOIST_H, JOIST_T), "x")
        placed.append((yc, zc))
    for row, bx in enumerate((-1.15, 1.15)):
        for k in range(len(zs) - 1):
            stagger = 0.022 if (k + row) % 2 else -0.022
            lumber((bx + stagger, JOIST_BOTTOM + JOIST_H / 2 + 0.004, (zs[k] + zs[k + 1]) / 2),
                   (JOIST_T, JOIST_H - 0.01, JOIST_PITCH - JOIST_T - 0.002), "z")
    gw.obj_from_bm("garage_ceiling_joists", bm, [mats["lumber"], mats["joist_paint"]], parent=root, smooth_angle=30.0)

    # Paint on the bare joist sides: the cut-in band along the top where the roller met the sheathing, the lap
    # around the bottom edge, and a few runs down from the cut-in
    bm = gw.new_bm()
    prng = np.random.default_rng(29)
    span = X1 - X0 + 0.04
    for yc, zc in placed:
        top, bot = yc + JOIST_H / 2, yc - JOIST_H / 2
        for side in (-1, 1):
            zf = zc + side * (JOIST_T / 2 + 0.0005)
            cut = prng.uniform(0.008, 0.018)
            gw.bm_box(bm, (0.0, top - cut / 2, zf), (span, cut, 0.0008), segs=1)
            lap = prng.uniform(0.003, 0.007)
            gw.bm_box(bm, (0.0, bot + lap / 2, zf), (span, lap, 0.0008), segs=1)
            for _ in range(prng.integers(0, 3)):
                x, ln, w = prng.uniform(X0 + 0.3, X1 - 0.3), prng.uniform(0.02, 0.07), prng.uniform(0.003, 0.006)
                gw.bm_box(bm, (x, top - cut - ln / 2 + 0.002, zf), (w, ln, 0.0008), segs=1)
                gw.bm_box(bm, (x, top - cut - ln + 0.002, zf + side * 0.0005), (w * 1.5, w * 1.6, 0.0016), segs=1)
    gw.obj_from_bm("garage_ceiling_paint_runs", bm, [mats["paint_flat"]], parent=root, smooth_angle=None)

    # Light-tight matte dark-timber north wall double top-plate & joist header beam: seats 2.5 cm into the north
    # brick relief (z = -3.175) and wraps cleanly past the front face of the first ceiling joist (z = -2.922,
    # y = 2.758..3.006) so zero bright painted joist underside or mortar gap can cut a glowing line across the wall.
    hbm = gw.new_bm()
    huv = hbm.loops.layers.uv.verify()
    span_h = X1 - X0 + 0.08
    # Upper rim header course (y = 2.836..3.006) + lower double top-plate ledger course (y = 2.758..2.834)
    # with a subtle 2 mm architectural timber-course reveal between plates.
    for cy_h, hy_h, cz_h, hz_h in (
        (2.921, 0.170, -3.0485, 0.253),
        (2.796, 0.076, -3.0495, 0.251),
    ):
        hfaces = gw.bm_box(hbm, (0.0, cy_h, cz_h), (span_h, hy_h, hz_h), mat=0, bevel=0.002, segs=1)
        for f in hfaces:
            for lp in f.loops:
                co = lp.vert.co
                n = f.normal
                across = co.z if abs(n.z) < 0.7 else co.y
                lp[huv].uv = (co.x / 2.2, across / 0.5)
    gw.obj_from_bm("garage_north_header_beam", hbm, [mats["header_timber"]], parent=root, smooth_angle=30.0)

    # Exterior north-eave matte light-baffle flange behind the wall backing so zero exterior sky rays leak at the header
    ebm = gw.new_bm()
    gw.bm_box(ebm, (0.0, 2.96, -3.225), (X1 - X0 + 0.36, 0.44, 0.11), mat=0)
    gw.obj_from_bm("garage_north_eave_baffle", ebm, [mats["backing"]], parent=root, smooth_angle=None)


# ---------------------------------------------------------------------------
# Sectional garage door (4.88 m x 2.134 m, four sections), seen from inside
# ---------------------------------------------------------------------------
GD_W, GD_H = 4.88, 2.134
GD_PANEL_W = GD_W + 0.05
GD_SEAL = 0.018
GD_SEC_H = (GD_H - GD_SEAL) / 4
GD_Z = Z_FRONT - 0.063  # door mid-plane: its outer skin seals against the 38 mm wood jambs
GD_T = 0.050
TRACK_X = GD_PANEL_W / 2 + 0.046
TRACK_Z = -0.052  # relative to the door mid-plane, toward the room
HORIZ_Y = GD_H + 0.12
TRACK_R = 0.30


def _door_section(mats, idx, parent):
    w, hs, t = GD_PANEL_W, GD_SEC_H, GD_T
    bm = gw.new_bm()
    end_stile, mid_stile, rail = 0.075, 0.055, 0.038
    pw = (w - 2 * end_stile - 3 * mid_stile) / 4
    spans_u = [(end_stile + k * (pw + mid_stile), end_stile + k * (pw + mid_stile) + pw) for k in range(4)]
    spans_v = [(rail + 0.03, hs - rail - 0.03)]
    us, vs = gw.panel_lines(0.0, w, spans_u, 0.012), gw.panel_lines(0.0, hs, spans_v, 0.012)
    # inside skin (faces the room, -z) and outside skin (raised panels)
    gw.bm_sheet(bm, (w / 2, 0, t / 2 - 0.003), (-1, 0, 0), (0, 1, 0), us, vs, gw.panel_height(spans_u, spans_v, 0.012, -0.007), mat=0)
    gw.bm_sheet(bm, (-w / 2, 0, t / 2 - 0.001), (1, 0, 0), (0, 1, 0), us, vs, gw.panel_height(spans_u, spans_v, 0.012, 0.007), mat=0)
    zc, depth = -0.002, t - 0.004
    for y in (rail / 2, hs - rail / 2):
        gw.bm_box(bm, (0, y, zc), (w, rail, depth), mat=0, bevel=0.004, segs=2)
    stile_x = [-w / 2 + end_stile / 2, w / 2 - end_stile / 2] + [-w / 2 + end_stile + k * (pw + mid_stile) - mid_stile / 2 for k in (1, 2, 3)]
    for k, x in enumerate(stile_x):
        gw.bm_box(bm, (x, hs / 2, zc), (end_stile if k < 2 else mid_stile, hs - 2 * rail + 0.002, depth), mat=0, bevel=0.004, segs=2)
    zi = -t / 2  # inside face of the stiles
    for x in stile_x:
        if idx < 3:  # lower leaf and barrel of the hinge to the section above
            gw.bm_box(bm, (x, hs - 0.030, zi - 0.0016), (0.058, 0.052, 0.0032), mat=1, bevel=0.0008, segs=1)
            gw.bm_cyl(bm, (x - 0.031, hs, zi - 0.0085), (x + 0.031, hs, zi - 0.0085), 0.0068, mat=1, segs=12)
            for bx in (-0.016, 0.016):
                gw.bm_cyl(bm, (x + bx, hs - 0.034, zi - 0.0032), (x + bx, hs - 0.034, zi - 0.0075), 0.0052, mat=1, segs=6)
        if idx > 0:  # upper leaf of the hinge to the section below
            gw.bm_box(bm, (x, 0.030, zi - 0.0016), (0.058, 0.052, 0.0032), mat=1, bevel=0.0008, segs=1)
            for bx in (-0.016, 0.016):
                gw.bm_cyl(bm, (x + bx, 0.034, zi - 0.0032), (x + bx, 0.034, zi - 0.0075), 0.0052, mat=1, segs=6)
    # rollers ride in the tracks at each section top (and at the bottom bracket of the lowest section)
    for sx in (-1, 1):
        for ry in ([hs - 0.012] if idx else [hs - 0.012, 0.060]):
            x0, x1 = sx * (w / 2 - 0.05), sx * (TRACK_X - 0.012)
            gw.bm_box(bm, (sx * (w / 2 - 0.030), ry - 0.02, zi - 0.004), (0.06, 0.07, 0.008), mat=1, bevel=0.001, segs=1)
            gw.bm_cyl(bm, (x0, ry, TRACK_Z), (x1, ry, TRACK_Z), 0.0055, mat=1, segs=10)
            gw.bm_cyl(bm, (sx * (TRACK_X - 0.022), ry, TRACK_Z), (sx * (TRACK_X - 0.008), ry, TRACK_Z), 0.0225, mat=3, segs=20)
    mlist = [mats["door_steel"], mats["galv"], mats["rubber"], mats["nylon"]]
    if idx == 0:
        gw.bm_box(bm, (0, -GD_SEAL / 2 + 0.002, 0.0), (w, GD_SEAL + 0.004, t * 0.8), mat=2, bevel=0.006, segs=2)
        for sx in (-1, 1):  # bottom brackets where the lift cables anchor
            gw.bm_box(bm, (sx * (w / 2 - 0.035), 0.075, zi - 0.003), (0.07, 0.15, 0.006), mat=1, bevel=0.001, segs=1)
    if idx == 1:  # slide lock on the left end stile
        x = -w / 2 + 0.06
        gw.bm_box(bm, (x, hs / 2, zi - 0.004), (0.11, 0.05, 0.008), mat=1, bevel=0.001, segs=1)
        gw.bm_cyl(bm, (x - 0.09, hs / 2, zi - 0.011), (x + 0.03, hs / 2, zi - 0.011), 0.0055, mat=1, segs=10)
        gw.bm_cyl(bm, (x + 0.01, hs / 2, zi - 0.011), (x + 0.01, hs / 2, zi - 0.040), 0.0045, mat=1, segs=8)
    y0 = GD_SEAL + idx * hs
    obj = gw.obj_from_bm(f"garage_door_panel_{idx}", bm, mlist, parent=parent, loc_gltf=(0, y0, 0), smooth_angle=35.0)
    obj["sectionHeight"] = hs
    return obj


def _coil(bm, x0, x1, y, z, radius, wire, mat):
    """Torsion spring: a ridged cylinder, one ridge per coil of wire."""
    coils = int(abs(x1 - x0) / (wire * 2))
    profile = []
    for k in range(coils * 2 + 1):
        profile.append((radius + (wire * 0.38 if k % 2 else 0.0), abs(x1 - x0) * k / (coils * 2)))
    gw.bm_lathe(bm, (min(x0, x1), y, z), (1, 0, 0), profile, mat=mat, segs=14)


def _build_garage_door_tracks_bm(horiz_run=2.45, angle_len=2.55, angle_z=-1.45, hanger_off=2.38):
    bm = gw.new_bm()
    lum, galv, spring = 0, 1, 2
    # Wood jambs and header that the tracks and the spring mount to (38 x 140 boards flat on the brick)
    jz = GD_T / 2 + 0.019
    for sx in (-1, 1):
        gw.bm_box(bm, (sx * (GD_W / 2 + 0.07), (GD_H + 0.33) / 2, jz), (0.14, GD_H + 0.33, 0.038), mat=lum, bevel=0.003, segs=1, uv_scale=0.6)
    gw.bm_box(bm, (0, GD_H + 0.0925, jz), (GD_W, 0.185, 0.038), mat=lum, bevel=0.003, segs=1, uv_scale=0.6)
    gw.bm_box(bm, (0, GD_H + 0.33, jz), (0.30, 0.29, 0.038), mat=lum, bevel=0.003, segs=1, uv_scale=0.6)
    # Tracks: vertical run, 0.30 m radius, horizontal run hung from the joists
    prof = [(0.017, 0.030), (0.027, 0.030), (0.027, 0.0), (-0.027, 0.0), (-0.027, 0.030), (-0.017, 0.030)]
    for sx in (-1, 1):
        x = sx * TRACK_X
        path = [(x, 0.01, TRACK_Z), (x, HORIZ_Y - TRACK_R, TRACK_Z)]
        path += gw.arc_pts((x, HORIZ_Y - TRACK_R, TRACK_Z - TRACK_R), TRACK_R, 0.0, math.pi / 2, (0, 0, 1), (0, 1, 0), n=14)[1:]
        path += [(x, HORIZ_Y, TRACK_Z - TRACK_R - horiz_run)]
        gw.bm_sweep(bm, path, prof if sx < 0 else [(-a, b) for a, b in prof], (-sx, 0, 0), mat=galv, uv_scale=4.0)
        for by in (0.35, 1.05, 1.70):  # jamb brackets
            gw.bm_box(bm, (x + sx * 0.004, by, (TRACK_Z + jz - 0.019) / 2 + 0.01), (0.003, 0.05, abs(TRACK_Z) + GD_T / 2 + 0.02), mat=galv)
            gw.bm_box(bm, (x - sx * 0.028, by, GD_T / 2 - 0.0015), (0.07, 0.05, 0.003), mat=galv)
        # flag bracket and the horizontal angle that carries the curve
        gw.bm_box(bm, (x + sx * 0.005, HORIZ_Y - 0.10, -0.10), (0.003, 0.30, 0.30), mat=galv)
        gw.bm_box(bm, (x + sx * 0.022, HORIZ_Y + 0.030, TRACK_Z + angle_z), (0.038, 0.003, angle_len), mat=galv)
        gw.bm_box(bm, (x + sx * 0.040, HORIZ_Y + 0.011, TRACK_Z + angle_z), (0.003, 0.038, angle_len), mat=galv)
        # rear hanger: punched angle up to the joist, with a sway brace
        hz = TRACK_Z - TRACK_R - hanger_off
        gw.bm_box(bm, (x + sx * 0.040, (HORIZ_Y + JOIST_BOTTOM) / 2 + 0.03, hz), (0.003, JOIST_BOTTOM - HORIZ_Y + 0.07, 0.032), mat=galv)
        gw.bm_box(bm, (x + sx * 0.024, JOIST_BOTTOM - 0.0015, hz), (0.032, 0.003, 0.032), mat=galv)
        brace_len = math.hypot(0.42, JOIST_BOTTOM - HORIZ_Y)
        ang = math.atan2(JOIST_BOTTOM - HORIZ_Y, 0.42)
        from mathutils import Matrix
        gw.bm_box(bm, (x - sx * 0.19, (HORIZ_Y + JOIST_BOTTOM) / 2 + 0.02, hz - 0.02), (brace_len, 0.03, 0.003), mat=galv,
                  rot=Matrix.Rotation(-sx * ang if sx < 0 else ang - math.pi, 3, "Y"))
        # end bearing plate, cable drum and lift cable
        gw.bm_box(bm, (x + sx * 0.006, GD_H + 0.30, -0.035), (0.003, 0.16, 0.11), mat=galv)
        drum_x = sx * (GD_PANEL_W / 2 + 0.012)
        gw.bm_lathe(bm, (drum_x - 0.022, GD_H + 0.30, -0.040), (1, 0, 0),
                    [(0.0, 0.0), (0.052, 0.0), (0.052, 0.004), (0.047, 0.006), (0.047, 0.010), (0.050, 0.012), (0.047, 0.014),
                     (0.047, 0.018), (0.050, 0.020), (0.047, 0.022), (0.047, 0.026), (0.050, 0.028), (0.047, 0.030),
                     (0.047, 0.036), (0.056, 0.040), (0.056, 0.044), (0.0, 0.044)], mat=galv, segs=28)
        gw.bm_cyl(bm, (drum_x, GD_H + 0.30, 0.008), (drum_x, GD_SEAL + 0.04, -GD_T / 2 - 0.006), 0.0016, mat=spring, segs=6, cap=False)
    # Torsion shaft, two springs, winding cones and the center bearing plate
    sy, sz = GD_H + 0.30, -0.040
    gw.bm_cyl(bm, (-TRACK_X, sy, sz), (TRACK_X, sy, sz), 0.0127, mat=galv, segs=14)
    gw.bm_box(bm, (0, sy, sz + 0.03), (0.004, 0.15, 0.10), mat=galv)
    gw.bm_cyl(bm, (-0.012, sy, sz), (0.012, sy, sz), 0.028, mat=galv, segs=18)
    for sx in (-1, 1):
        _coil(bm, sx * 0.03, sx * 0.80, sy, sz, 0.0235, 0.0058, spring)
        cone0 = min(sx * 0.80, sx * 0.86)
        gw.bm_lathe(bm, (cone0, sy, sz), (1, 0, 0), [(0.0, 0.0), (0.030, 0.0), (0.034, 0.012), (0.034, 0.048), (0.030, 0.060), (0.0, 0.060)],
                    mat=galv, segs=18)
        for k in range(4):  # winding bar sockets
            a = k * math.pi / 2 + 0.4
            cx = sx * 0.83
            gw.bm_cyl(bm, (cx, sy + 0.030 * math.cos(a), sz + 0.030 * math.sin(a)), (cx, sy + 0.040 * math.cos(a), sz + 0.040 * math.sin(a)),
                      0.007, mat=spring, segs=8)
    return bm


def _trim_garage_door_tracks_post_lightmap(mats):
    """Trim horizontal garage door tracks cleanly to 1.96 m AFTER add_lightmap_uvs() so the pre-baked room lightmap
    UV atlas stays 100% bit-identical for all ceiling joists and walls while removing the stray rear track overhang
    that projected past the left edge of the interior house-door casing."""
    old = bpy.data.objects.get("garage_door_tracks")
    if old is None:
        return
    parent = old.parent
    loc = tuple(old.location)
    old_me = old.data
    bpy.data.objects.remove(old, do_unlink=True)
    if old_me and old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    bm = _build_garage_door_tracks_bm(horiz_run=1.96, angle_len=2.06, angle_z=-1.21, hanger_off=1.90)
    obj = gw.obj_from_bm("garage_door_tracks", bm, [mats["lumber"], mats["galv"], mats["spring"]], parent=parent, smooth_angle=35.0)
    obj.location = loc


def build_garage_door(mats, root):
    door = gw.empty("garage_door", (0.0, 0.0, GD_Z), root)
    door["travel"] = "panels roll up the vertical tracks, around a 0.30 m radius, onto the horizontal tracks"
    door["trackTopY"], door["trackRadius"], door["sectionHeight"] = HORIZ_Y, TRACK_R, GD_SEC_H
    for i in range(4):
        _door_section(mats, i, door)

    # Lift handle on the bottom section (center stile), pivot at its mounting face
    bm = gw.new_bm()
    for dy in (-0.055, 0.055):
        gw.bm_box(bm, (0, dy, -0.002), (0.030, 0.030, 0.004), mat=0, bevel=0.001, segs=1)
        gw.bm_cyl(bm, (0, dy, -0.004), (0, dy, -0.040), 0.006, mat=0, segs=10)
    gw.bm_cyl(bm, (0, -0.062, -0.040), (0, 0.062, -0.040), 0.0075, mat=0, segs=12)
    gw.obj_from_bm("garage_door_handle", bm, [mats["galv"]], parent=door, loc_gltf=(0.0, GD_SEAL + 0.27, -GD_T / 2), smooth_angle=40.0)

    bm = _build_garage_door_tracks_bm(horiz_run=2.45, angle_len=2.55, angle_z=-1.45, hanger_off=2.38)
    gw.obj_from_bm("garage_door_tracks", bm, [mats["lumber"], mats["galv"], mats["spring"]], parent=door, smooth_angle=35.0)
    return door


# ---------------------------------------------------------------------------
# House door (node prop_house_door keeps its origin: the game uses it as the "sleep" target)
# ---------------------------------------------------------------------------
HD_Z, HD_HALF, HD_TOP = 0.80, 0.45, 2.24
HD_STEP = 0.17
SLAB_W, SLAB_H, SLAB_T = 0.813, 2.032, 0.044


def _six_panel_height(panels_u, panels_v, recess=0.010, slope=0.016, field=0.050):
    base = gw.panel_height(panels_u, panels_v, slope, -recess)
    inner_u = [(a + field, b - field) for a, b in panels_u]
    inner_v = [(a + field, b - field) for a, b in panels_v if b - a > 3 * field]
    raised = gw.panel_height(inner_u, inner_v, 0.020, recess - 0.002)
    return lambda u, v: base(u, v) + raised(u, v)


def build_house_door(mats, root):
    ox = 3.35  # node origin x; the brick face is at local x = +0.05
    face = X1 - ox
    bm = gw.new_bm()
    paint, brass, conc, alum, dark = 0, 1, 2, 3, 4
    # Concrete step up into the house
    gw.bm_box(bm, (face - 0.16, HD_STEP / 2, 0), (0.32, HD_STEP, 1.16), mat=conc, bevel=0.012, segs=3, uv_scale=1 / FLOOR_TILE_M)
    # Jamb liner through the wall, stops, casing on the brick
    liner_x = face + 0.11
    for sz in (-1, 1):
        gw.bm_box(bm, (liner_x, (HD_STEP + HD_TOP) / 2, sz * (HD_HALF - 0.010)), (0.24, HD_TOP - HD_STEP, 0.020), mat=paint, bevel=0.002, segs=1)
        gw.bm_box(bm, (face + 0.034, (HD_STEP + HD_TOP) / 2, sz * (HD_HALF - 0.026)), (0.012, HD_TOP - HD_STEP - 0.02, 0.012), mat=paint, bevel=0.002, segs=1)
        gw.bm_box(bm, (face - 0.009, (HD_STEP + HD_TOP) / 2, sz * (HD_HALF + 0.030)), (0.018, HD_TOP - HD_STEP, 0.07), mat=paint, bevel=0.004, segs=2)
    gw.bm_box(bm, (liner_x, HD_TOP - 0.010, 0), (0.24, 0.020, 2 * HD_HALF), mat=paint, bevel=0.002, segs=1)
    gw.bm_box(bm, (face + 0.034, HD_TOP - 0.026, 0), (0.012, 0.012, 2 * HD_HALF - 0.04), mat=paint, bevel=0.002, segs=1)
    gw.bm_box(bm, (face - 0.009, HD_TOP + 0.035, 0), (0.018, 0.07, 2 * HD_HALF + 0.13), mat=paint, bevel=0.004, segs=2)
    # Aluminum threshold
    gw.bm_box(bm, (face + 0.09, HD_STEP + 0.007, 0), (0.20, 0.014, 2 * HD_HALF - 0.04), mat=alum, bevel=0.004, segs=2)
    # Door slab: six stamped panels on the garage side
    y0 = HD_STEP + 0.018
    sx0 = face + 0.040
    gw.bm_box(bm, (sx0 + 0.014 + SLAB_T / 2, y0 + SLAB_H / 2, 0), (SLAB_T - 0.014, SLAB_H, SLAB_W), mat=paint)
    for sz in (-1, 1):  # slab edges out to the stamped face
        gw.bm_box(bm, (sx0 + 0.007, y0 + SLAB_H / 2, sz * (SLAB_W / 2 - 0.0005)), (0.014, SLAB_H, 0.001), mat=paint)
    gw.bm_box(bm, (sx0 + 0.007, y0 + 0.0005, 0), (0.014, 0.001, SLAB_W), mat=paint)
    stile, mull = 0.115, 0.10
    pw = (SLAB_W - 2 * stile - mull) / 2
    pu = [(stile, stile + pw), (stile + pw + mull, SLAB_W - stile)]
    pv = [(0.237, 0.717), (0.877, 1.577), (1.677, 1.917)]
    us, vs = set(gw.panel_lines(0, SLAB_W, pu, 0.016)), set(gw.panel_lines(0, SLAB_H, pv, 0.016))
    for a, b in pu:
        us.update((a + 0.050, a + 0.070, b - 0.070, b - 0.050))
    for a, b in pv:
        vs.update((a + 0.050, a + 0.070, b - 0.070, b - 0.050))
    gw.bm_sheet(bm, (sx0, y0, -SLAB_W / 2), (0, 0, 1), (0, 1, 0), sorted(us), sorted(vs), _six_panel_height(pu, pv), mat=paint)
    # Knob and deadbolt on the latch side
    kz, ky = SLAB_W / 2 - 0.070, y0 + 0.915
    gw.bm_lathe(bm, (sx0, ky, kz), (-1, 0, 0),
                [(0.0, 0.0), (0.033, 0.0), (0.033, 0.004), (0.028, 0.008), (0.012, 0.010), (0.011, 0.030), (0.016, 0.036),
                 (0.024, 0.041), (0.0275, 0.050), (0.0275, 0.058), (0.024, 0.066), (0.016, 0.071), (0.0, 0.072)], mat=brass, segs=28)
    gw.bm_lathe(bm, (sx0, ky + 0.14, kz), (-1, 0, 0),
                [(0.0, 0.0), (0.030, 0.0), (0.030, 0.005), (0.027, 0.011), (0.014, 0.013), (0.013, 0.017), (0.0, 0.017)], mat=brass, segs=28)
    gw.bm_box(bm, (sx0 - 0.0172, ky + 0.14, kz), (0.0008, 0.011, 0.0022), mat=dark)
    return gw.obj_from_bm("prop_house_door", bm, [mats["paint_trim"], mats["brass"], mats["concrete_plain"], mats["aluminum"], mats["dark"]],
                          parent=root, loc_gltf=(ox, 0.0, HD_Z), smooth_angle=35.0)


# ---------------------------------------------------------------------------
# Window in the left wall
# ---------------------------------------------------------------------------
WIN_Z0, WIN_Z1, WIN_Y0, WIN_Y1 = -0.36, 1.26, 1.26, 2.04


def build_window(mats, root):
    zc, w, h = (WIN_Z0 + WIN_Z1) / 2, WIN_Z1 - WIN_Z0, WIN_Y1 - WIN_Y0
    bm = gw.new_bm()
    paint, brass, backing = 0, 1, 2
    lx = -0.12  # liner center, relative to the wall face (x = X0), going outward past the wall backing
    gw.bm_box(bm, (lx, h - 0.010, 0), (0.26, 0.020, w), mat=paint, bevel=0.002, segs=1)
    gw.bm_box(bm, (lx, 0.010, 0), (0.26, 0.020, w), mat=paint, bevel=0.002, segs=1)
    for sz in (-1, 1):
        gw.bm_box(bm, (lx, h / 2, sz * (w / 2 - 0.010)), (0.26, h, 0.020), mat=paint, bevel=0.002, segs=1)
    # Exterior light-baffle flange behind the wall backing (5 cm perimeter overlap) so zero sky rays leak past the jambs
    bx_flange = -0.238
    gw.bm_box(bm, (bx_flange, h + 0.025, 0), (0.024, 0.060, w + 0.12), mat=backing)
    gw.bm_box(bm, (bx_flange, -0.025, 0), (0.024, 0.060, w + 0.12), mat=backing)
    for sz in (-1, 1):
        gw.bm_box(bm, (bx_flange, h / 2, sz * (w / 2 + 0.025)), (0.024, h + 0.10, 0.060), mat=backing)
    # two sashes with a meeting stile; each sash has one horizontal muntin
    sx, st, sw = -0.105, 0.034, 0.045
    for z0, z1 in ((-w / 2 + 0.020, 0.012), (-0.012, w / 2 - 0.020)):
        zc2, ww = (z0 + z1) / 2, z1 - z0
        gw.bm_box(bm, (sx, 0.020 + sw / 2, zc2), (st, sw, ww), mat=paint, bevel=0.003, segs=1)
        gw.bm_box(bm, (sx, h - 0.020 - sw / 2, zc2), (st, sw, ww), mat=paint, bevel=0.003, segs=1)
        for z in (z0 + sw / 2, z1 - sw / 2):
            gw.bm_box(bm, (sx, h / 2, z), (st, h - 0.04 - 2 * sw + 0.002, sw), mat=paint, bevel=0.003, segs=1)
        gw.bm_box(bm, (sx, h / 2, zc2), (st * 0.7, 0.020, ww - 2 * sw + 0.002), mat=paint, bevel=0.002, segs=1)
    gw.bm_cyl(bm, (sx + 0.020, h / 2 - 0.02, 0.0), (sx + 0.034, h / 2 - 0.02, 0.0), 0.011, mat=brass, segs=14)  # sash lock
    win = gw.obj_from_bm("garage_window", bm, [mats["paint_trim"], mats["brass"], mats["backing"]], parent=root, loc_gltf=(X0, WIN_Y0, zc), smooth_angle=35.0)
    # Interior casing trim, stool and apron as a dedicated shadow-receiving child seated deep into the brick relief
    # (x = -0.024, 6 mm behind the deepest -0.018 mortar recess) with tight overlap over the brick opening so zero
    # mortar gap or unshadowed exterior sunlight can ever create a white dashed seam along the header or jamb edges.
    cbm = gw.new_bm()
    gw.bm_box(cbm, (0.012, 0.012, 0), (0.072, 0.024, w + 0.20), mat=0, bevel=0.004, segs=2)
    gw.bm_box(cbm, (-0.004, -0.040, 0), (0.040, 0.075, w + 0.10), mat=0, bevel=0.002, segs=1)
    for sz in (-1, 1):
        gw.bm_box(cbm, (-0.003, h / 2 + 0.016, sz * (w / 2 + 0.029)), (0.042, h + 0.008, 0.078), mat=0, bevel=0.0018, segs=1)
    gw.bm_box(cbm, (-0.003, h + 0.031, 0), (0.042, 0.078, w + 0.144), mat=0, bevel=0.0018, segs=1)
    gw.obj_from_bm("garage_window_casing", cbm, [mats["paint_trim"]], parent=win, smooth_angle=35.0)
    bm = gw.new_bm()
    gw.bm_box(bm, (sx, h / 2, 0), (0.003, h - 0.04 - sw, w - 0.04 - sw), mat=0)
    gw.obj_from_bm("window_glass", bm, [mats["glass"]], parent=win, smooth_angle=None)
    bm = gw.new_bm()
    gw.bm_box(bm, (-0.45, h / 2, 0), (0.01, h + 1.2, w + 1.6), mat=0)
    gw.obj_from_bm("window_backdrop", bm, [mats["night"]], parent=win, smooth_angle=None)
    return win


# ---------------------------------------------------------------------------
# Electrical: conduit, boxes, the breaker panel, lights and their cables
# ---------------------------------------------------------------------------
EMT_R = 0.0089


def _strap(bm, at, wall_n, along, mat):
    """One-hole conduit strap. wall_n points from the wall into the room; 'along' is the conduit direction."""
    side = (wall_n[1] * along[2] - wall_n[2] * along[1], wall_n[2] * along[0] - wall_n[0] * along[2], wall_n[0] * along[1] - wall_n[1] * along[0])
    p0 = tuple(at[k] - along[k] * 0.009 for k in range(3))
    p1 = tuple(at[k] + along[k] * 0.009 for k in range(3))
    gw.bm_cyl(bm, p0, p1, EMT_R + 0.0016, mat=mat, segs=12, cap=False)
    tab = tuple(at[k] + side[k] * 0.020 - wall_n[k] * (EMT_R - 0.001) for k in range(3))
    size = tuple(abs(along[k]) * 0.018 + abs(side[k]) * 0.024 + abs(wall_n[k]) * 0.002 for k in range(3))
    gw.bm_box(bm, tab, size, mat=mat)
    head0 = tuple(tab[k] + wall_n[k] * 0.001 for k in range(3))
    gw.bm_cyl(bm, head0, tuple(head0[k] + wall_n[k] * 0.003 for k in range(3)), 0.0045, mat=mat, segs=8)


def _duplex_box(bm, center, wall_n, mats_idx, switch=False):
    """Surface steel box with a raised cover: duplex receptacle, or a toggle switch. center is on the wall face."""
    galv, ivory, dark = mats_idx
    n = wall_n
    horiz = (abs(n[2]), 0.0, abs(n[0]))  # in-wall horizontal axis
    bw, bh, bd = (0.057, 0.102, 0.048) if switch else (0.102, 0.102, 0.040)

    def box(off_n, off_h, off_y, sn, sh, sy, mat, bevel=0.0):
        c = tuple(center[k] + n[k] * off_n + horiz[k] * off_h + (off_y if k == 1 else 0.0) for k in range(3))
        size = tuple(abs(n[k]) * sn + horiz[k] * sh + (sy if k == 1 else 0.0) for k in range(3))
        gw.bm_box(bm, c, size, mat=mat, bevel=bevel, segs=2)

    box(bd / 2, 0, 0, bd, bw, bh, galv, 0.004)
    box(bd + 0.002, 0, 0, 0.004, bw + 0.004, bh + 0.004, galv, 0.0015)
    if switch:
        box(bd + 0.006, 0, 0, 0.004, 0.024, 0.040, ivory, 0.001)
        box(bd + 0.012, 0, 0.004, 0.012, 0.010, 0.020, ivory, 0.002)
    else:
        box(bd + 0.0055, 0, 0, 0.005, 0.034, 0.072, ivory, 0.002)
        for dy in (-0.019, 0.019):
            for dh in (-0.0065, 0.0065):
                box(bd + 0.0082, dh, dy + 0.003, 0.0005, 0.0018, 0.0080, dark)
            box(bd + 0.0082, 0, dy - 0.0075, 0.0005, 0.0050, 0.0050, dark)
        box(bd + 0.0085, 0, 0, 0.001, 0.005, 0.005, galv)


# The breaker panel (a residential load center) sits in the back-left corner, clear of the walk around the
# sedan's nose, on a plywood backer screwed to the block
BREAKER_X = -3.05
PANEL_Y = 1.45                    # center of the enclosure; its top breaker stays under 1.8 m
BACKER = (0.61, 0.81, 0.019)      # plywood backer board (w, h, thickness)
ENCL = (0.36, 0.50, 0.09)         # surface-mount steel enclosure (w, h, depth)


def build_electrical(mats, root):
    bm = gw.new_bm()
    galv, ivory, dark, white = 0, 1, 2, 3
    idx = (galv, ivory, dark)
    bz = Z_BACK + EMT_R + 0.002
    # Left wall: drop to a duplex outlet between the shelving and the tool chest
    lx = X0 + EMT_R + 0.002
    gw.bm_cyl(bm, (lx, 1.33, -1.74), (lx, H_ROOM - 0.005, -1.74), EMT_R, mat=galv, segs=14, cap=False)
    for y in (1.62, 2.22, 2.80):
        _strap(bm, (lx, y, -1.74), (1, 0, 0), (0, 1, 0), galv)
    _duplex_box(bm, (X0, 1.28, -1.74), (1, 0, 0), idx)
    # Right wall: light switch beside the house door
    rx = X1 - EMT_R - 0.002
    sw_z = HD_Z - HD_HALF - 0.30
    gw.bm_cyl(bm, (rx, 1.30, sw_z), (rx, H_ROOM - 0.005, sw_z), EMT_R, mat=galv, segs=14, cap=False)
    for y in (1.70, 2.30, 2.84):
        _strap(bm, (rx, y, sw_z), (-1, 0, 0), (0, 1, 0), galv)
    _duplex_box(bm, (X1, 1.25, sw_z), (-1, 0, 0), idx, switch=True)
    # Back wall, right of the bench: a second outlet fed from above
    gw.bm_cyl(bm, (2.86, 1.33, bz), (2.86, H_ROOM - 0.005, bz), EMT_R, mat=galv, segs=14, cap=False)
    for y in (1.66, 2.28, 2.84):
        _strap(bm, (2.86, y, bz), (0, 0, 1), (0, 1, 0), galv)
    _duplex_box(bm, (2.86, 1.28, Z_BACK), (0, 0, 1), idx)
    # Cable stapled across the joist bottoms from the switch to the shop light, with slack between staples
    zs = joist_positions()
    run = [z for z in zs if -1.45 < z < sw_z + 0.05]
    pts_all = [(X1 - 0.03, JOIST_BOTTOM - 0.004, run[-1])]
    pts_all.append((0.55, JOIST_BOTTOM - 0.004, run[-1]))
    cable = []
    anchors = [(X1 - 0.012, JOIST_BOTTOM - 0.004, sw_z), (X1 - 0.20, JOIST_BOTTOM - 0.004, run[-1])]
    anchors += [(0.55 + 0.02 * k, JOIST_BOTTOM - 0.004, z) for k, z in enumerate(reversed(run))]
    rng = np.random.default_rng(5)
    for a, b in zip(anchors[:-1], anchors[1:]):
        span = math.dist(a, b)
        seg = gw.sag_curve(a, b, min(0.11, span * (0.035 + 0.05 * rng.random())), n=max(6, int(span / 0.06)))
        cable += seg if not cable else seg[1:]
        gw.bm_box(bm, (b[0], b[1] + 0.003, b[2]), (0.014, 0.003, 0.006), mat=galv)  # staple
    cable += gw.sag_curve(anchors[-1], (0.42, SHOP_LIGHT_Y + 0.045, SHOP_LIGHT_Z), 0.05, n=10)[1:]
    gw.bm_tube(bm, cable, 0.0048, mat=white, segs=8)
    gw.obj_from_bm("garage_conduit", bm, [mats["galv"], mats["ivory"], mats["dark"], mats["cable_white"]], parent=root, smooth_angle=40.0)

    build_breaker_panel(mats, root)


def build_breaker_panel(mats, root):
    """A 100 A residential load center, door shut: enclosure and cover on a plywood backer, an EMT branch run and
    NM cables out of the top, the service conduit down to an LB into the wall, a freezer outlet below, the maker's
    label and a warning sticker on the door, and a hand-written circuit directory taped to the backer."""
    from car_interior import text_mesh
    from mathutils import Matrix

    bx, py = BREAKER_X, PANEL_Y
    zb = Z_BACK + BACKER[2]                       # backer face
    zf = zb + ENCL[2]                             # enclosure front
    top, bot = py + ENCL[1] / 2, py - ENCL[1] / 2
    steel, galv, lumber, dark, label, ink, yellow, paper, blue, tape, dust, cable_w, cable_y, ivory = range(14)
    bm = gw.new_bm()
    # Backer board and its masonry screws
    gw.bm_box(bm, (bx, py - 0.03, Z_BACK + BACKER[2] / 2), BACKER, mat=lumber, bevel=0.002)
    for sx in (-0.27, 0.27):
        for sy in (-0.36, 0.0, 0.36):
            p = (bx + sx, py - 0.03 + sy, zb)
            gw.bm_cyl(bm, p, (p[0], p[1], zb + 0.004), 0.0062, mat=galv, segs=6)
    # Enclosure, the surface cover with its four screws, the door with a piano hinge and a flush latch
    gw.bm_box(bm, (bx, py, zb + ENCL[2] / 2), ENCL, mat=steel, bevel=0.004, segs=2)
    gw.bm_box(bm, (bx, py, zf + 0.002), (ENCL[0] + 0.016, ENCL[1] + 0.016, 0.004), mat=steel, bevel=0.002, segs=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = (bx + sx * (ENCL[0] / 2 - 0.012), py + sy * (ENCL[1] / 2 - 0.012), zf + 0.004)
            gw.bm_cyl(bm, p, (p[0], p[1], p[2] + 0.003), 0.0055, mat=galv, segs=12)
            gw.bm_box(bm, (p[0], p[1], p[2] + 0.0031), (0.008, 0.0012, 0.0004), mat=dark)
    dw, dh, dy = ENCL[0] - 0.05, ENCL[1] - 0.09, py + 0.01
    gw.bm_box(bm, (bx, dy, zf + 0.0042), (dw + 0.004, dh + 0.004, 0.0004), mat=dark)  # the gap around the door
    gw.bm_box(bm, (bx, dy, zf + 0.0055), (dw, dh, 0.003), mat=steel, bevel=0.001, segs=1)
    hx = bx - dw / 2 - 0.001
    gw.bm_cyl(bm, (hx, dy - dh / 2 + 0.01, zf + 0.0055), (hx, dy + dh / 2 - 0.01, zf + 0.0055), 0.0028, mat=steel, segs=10)
    lx = bx + dw / 2 - 0.018
    gw.bm_box(bm, (lx, dy, zf + 0.0071), (0.014, 0.046, 0.0004), mat=dark)
    gw.bm_box(bm, (lx, dy, zf + 0.0074), (0.008, 0.032, 0.0012), mat=steel, bevel=0.0004, segs=1)
    # Stamped knockout rings on the top and bottom faces
    for y, sgn in ((top, 1), (bot, -1)):
        for kx in (-0.13, -0.04, 0.05, 0.13):
            for r in (0.014, 0.0105):
                gw.bm_cyl(bm, (bx + kx, y, zb + 0.06), (bx + kx, y + sgn * 0.0006, zb + 0.06), r, mat=steel, segs=20, cap=r < 0.012)
    # Dust settled on the top face
    gw.bm_box(bm, (bx, top + 0.0006, zb + ENCL[2] / 2 + 0.003), (ENCL[0] - 0.012, 0.0008, ENCL[2] - 0.016), mat=dust)
    # Maker's label and a warning sticker on the door
    lc = (bx + 0.02, dy + dh / 2 - 0.05, zf + 0.0072)
    gw.bm_box(bm, lc, (0.13, 0.058, 0.0003), mat=label)
    u, v = (1, 0, 0), (0, 1, 0)
    text_mesh(bm, "VOLTREX", 0.017, (lc[0], lc[1] + 0.012, lc[2] + 0.0002), u, v, ink)
    text_mesh(bm, "LOAD CENTER   100 A   120/240 V", 0.0058, (lc[0], lc[1] - 0.006, lc[2] + 0.0002), u, v, ink)
    text_mesh(bm, "1 PHASE 3 WIRE   TYPE 1   INDOOR", 0.0046, (lc[0], lc[1] - 0.017, lc[2] + 0.0002), u, v, ink)
    wc = (bx + 0.02, dy - dh / 2 + 0.06, zf + 0.0072)
    gw.bm_box(bm, wc, (0.10, 0.04, 0.0003), mat=yellow)
    gw.bm_box(bm, (wc[0], wc[1] + 0.012, wc[2] + 0.0002), (0.10, 0.012, 0.0002), mat=ink)
    text_mesh(bm, "WARNING", 0.0075, (wc[0], wc[1] + 0.012, wc[2] + 0.0005), u, v, yellow)
    text_mesh(bm, "HAZARD OF ELECTRIC SHOCK", 0.0042, (wc[0], wc[1] - 0.002, wc[2] + 0.0002), u, v, ink)
    text_mesh(bm, "TURN OFF POWER BEFORE SERVICING", 0.0034, (wc[0], wc[1] - 0.011, wc[2] + 0.0002), u, v, ink)

    # EMT branch run out of the top to the joist space, held off the wall by spacer straps
    ez = zb + 0.032
    ex = bx - 0.10
    gw.bm_cyl(bm, (ex, top, ez), (ex, H_ROOM - 0.005, ez), EMT_R, mat=galv, segs=14, cap=False)
    gw.bm_cyl(bm, (ex, top, ez), (ex, top + 0.032, ez), EMT_R + 0.0045, mat=galv, segs=6)  # set-screw connector
    gw.bm_cyl(bm, (ex, top - 0.001, ez), (ex, top + 0.004, ez), EMT_R + 0.008, mat=galv, segs=10)  # locknut
    for y in (2.05, 2.55):
        _strap(bm, (ex, y, ez), (0, 0, 1), (0, 1, 0), galv)
        gw.bm_box(bm, (ex + 0.02, y, (Z_BACK + ez - EMT_R) / 2), (0.022, 0.018, ez - EMT_R - Z_BACK), mat=galv)
    # NM cables out of the top through clamp connectors, then flat up the backer and the block, stapled
    rng = np.random.default_rng(11)
    backer_top, backer_bot = py - 0.03 + BACKER[1] / 2, py - 0.03 - BACKER[1] / 2
    for k, (cx, col) in enumerate(((bx + 0.00, cable_y), (bx + 0.05, cable_w), (bx + 0.10, cable_w))):
        gw.bm_cyl(bm, (cx, top, zb + 0.045), (cx, top + 0.016, zb + 0.045), 0.010, mat=galv, segs=8)
        wx = bx - 0.035 + 0.016 * k
        pts = [(cx, top + 0.016, zb + 0.045), (cx, top + 0.05, zb + 0.040), (cx + (wx - cx) * 0.6, top + 0.10, zb + 0.012),
               (wx, top + 0.16, zb + 0.0055), (wx, backer_top, zb + 0.0055),
               (wx, backer_top + 0.02, Z_BACK + 0.0055), (wx + rng.normal(0, 0.002), H_ROOM - 0.005, Z_BACK + 0.0055)]
        gw.bm_tube(bm, pts, 0.0052, mat=col, segs=8)
        for y in (top + 0.20, backer_top + 0.25, backer_top + 0.70):
            gw.bm_box(bm, (wx, y, (zb if y < backer_top else Z_BACK) + 0.0112), (0.014, 0.003, 0.0012), mat=galv)
    # Service conduit (1-1/4 in) out of the bottom to an LB body that takes it through the block
    sx = bx - 0.07
    gw.bm_cyl(bm, (sx, bot, ez), (sx, 0.62, ez), 0.0185, mat=galv, segs=16, cap=False)
    gw.bm_cyl(bm, (sx, bot - 0.035, ez), (sx, bot, ez), 0.0235, mat=galv, segs=8)
    gw.bm_box(bm, (sx, 0.55, ez - 0.004), (0.052, 0.15, 0.046), mat=steel, bevel=0.008, segs=2)
    gw.bm_box(bm, (sx, 0.55, ez + 0.0205), (0.040, 0.12, 0.003), mat=steel, bevel=0.001, segs=1)
    for yy in (0.50, 0.60):
        gw.bm_cyl(bm, (sx, yy, ez + 0.022), (sx, yy, ez + 0.0245), 0.004, mat=galv, segs=8)
    _strap(bm, (sx, 1.0, ez), (0, 0, 1), (0, 1, 0), galv)
    # NM cable out of the bottom, down to a freezer outlet
    ox = bx + 0.10
    pts = [(ox, bot, zb + 0.045), (ox, bot - 0.05, zb + 0.040), (ox, bot - 0.10, zb + 0.0055), (ox, backer_bot, zb + 0.0055),
           (ox, backer_bot - 0.02, Z_BACK + 0.0055), (ox, 0.52, Z_BACK + 0.0055)]
    gw.bm_tube(bm, pts, 0.0052, mat=cable_w, segs=8)
    gw.bm_cyl(bm, (ox, bot - 0.016, zb + 0.045), (ox, bot, zb + 0.045), 0.010, mat=galv, segs=8)
    for y in (backer_bot + 0.10, 0.80):
        gw.bm_box(bm, (ox, y, (zb if y > backer_bot else Z_BACK) + 0.0112), (0.014, 0.003, 0.0012), mat=galv)
    _duplex_box(bm, (ox, 0.45, Z_BACK), (0, 0, 1), (galv, ivory, dark))
    # Circuit directory: an index card in ballpoint, taped to the backer right of the panel
    cc = (bx + 0.247, py + 0.09, zb + 0.0004)
    cw, ch = 0.094, 0.142
    gw.bm_box(bm, cc, (cw, ch, 0.0004), mat=paper)
    for i in range(11):
        y = cc[1] + ch / 2 - 0.016 - i * 0.0118
        gw.bm_box(bm, (cc[0], y, cc[2] + 0.0003), (cw - 0.008, 0.0005, 0.0002), mat=blue if i else ink)
    gw.bm_box(bm, (cc[0] - cw / 2 + 0.013, cc[1] - 0.006, cc[2] + 0.0003), (0.0005, ch - 0.03, 0.0002), mat=ink)
    entries = ["KITCHEN", "FRIDGE", "GARAGE", "BATH GFI", "FURNACE", "DRYER", "BEDRMS", "LIVING RM", "WASHER", "FREEZER"]
    text_mesh(bm, "CIRCUITS", 0.0068, (cc[0], cc[1] + ch / 2 - 0.009, cc[2] + 0.0005), u, v, ink)
    for i, e in enumerate(entries):
        y = cc[1] + ch / 2 - 0.0215 - i * 0.0118
        a = math.radians(rng.normal(0, 1.8))
        uu, vv = (math.cos(a), math.sin(a), 0.0), (-math.sin(a), math.cos(a), 0.0)
        text_mesh(bm, str(i + 1), 0.0062, (cc[0] - cw / 2 + 0.007, y, cc[2] + 0.0005), uu, vv, ink)
        text_mesh(bm, e, 0.0056 * rng.uniform(0.92, 1.08), (cc[0] - cw / 2 + 0.017 + rng.uniform(0, 0.003), y, cc[2] + 0.0005), uu, vv, ink,
                  align="LEFT")
    for sgn in (-1, 1):  # yellowed tape over the top corners
        a = math.radians(sgn * -35)
        t = (cc[0] + sgn * (cw / 2 - 0.004), cc[1] + ch / 2 - 0.004, cc[2] + 0.0006)
        gw.bm_box(bm, t, (0.042, 0.017, 0.0002), mat=tape, rot=Matrix.Rotation(-a, 3, "Y"))  # about glTF z
    gw.obj_from_bm("garage_breaker_panel", bm, [mats["panel_steel"], mats["galv"], mats["lumber"], mats["dark"], mats["label_white"],
                                                 mats["label_ink"], mats["label_yellow"], mats["card_paper"], mats["ink_blue"],
                                                 mats["tape"], mats["dust"], mats["cable_white"], mats["cable_yellow"], mats["ivory"]],
                   parent=root, smooth_angle=35.0)


SHOP_LIGHT_Y, SHOP_LIGHT_Z = 2.56, -1.35


# Three twin-tube 4 ft shop fixtures on chains from the joists (epi-shaders' canonical light list): over the bench aisle,
# over the car's bay and over the right bay. Each hangs under a joist, so its chains meet wood.
SHOP_LIGHTS = {"garage_shop_light": (0.0, -1.35), "garage_shop_light_car": (-1.65, None), "garage_shop_light_right_bay": (1.75, None)}
SHOP_LIGHT_NEAR = {"garage_shop_light_car": -0.6, "garage_shop_light_right_bay": 0.5}


def shop_light_positions():
    """Fixture centers (x, y, z); the added fixtures snap to the joist nearest the requested z."""
    zs = joist_positions()
    out = {}
    for name, (x, z) in SHOP_LIGHTS.items():
        if z is None:
            z = min(zs, key=lambda j: abs(j - SHOP_LIGHT_NEAR[name]))
        out[name] = (x, SHOP_LIGHT_Y, z)
    return out


def build_lights(mats, root):
    """Twin fluorescent strips on chains (the game's shop lights sit at their tubes)."""
    grps = []
    for name, (x, y, z) in shop_light_positions().items():
        grp = gw.empty(name, (x, y, z), root)
        for k, (part, dz) in enumerate((("mounted_fluorescent_lights_d", -0.045), ("mounted_fluorescent_lights_f", 0.045))):
            o = gw.import_ph_model("mounted_fluorescent_lights", f"{name}_strip_{k}", tex_size=1024, parent=grp,
                                   loc=(x, y, z + dz), ground=False, only=[part], scale=1.32)
            for slot in o.material_slots:
                if "glass" in slot.material.name:
                    slot.material = mats["tube"]
        bm = gw.new_bm()
        for sx in (-0.50, 0.50):  # chains up to the joists, drawn as thin rods with links hinted by the normal
            gw.bm_cyl(bm, (sx, 0.025, 0.0), (sx, JOIST_BOTTOM - y, 0.0), 0.0022, mat=0, segs=6)
            gw.bm_box(bm, (sx, 0.02, 0.0), (0.012, 0.004, 0.12), mat=0)
        if name != "garage_shop_light":  # the added fixtures plug into a receptacle box on the joist
            top = JOIST_BOTTOM - y
            gw.bm_box(bm, (0.82, top - 0.03, 0.0), (0.10, 0.06, 0.05), mat=0)
            gw.bm_tube(bm, gw.sag_curve((0.62, 0.035, 0.0), (0.80, top - 0.06, 0.0), 0.05, n=12), 0.0035, mat=1, segs=8)
        gw.obj_from_bm(f"{name}_chains", bm, [mats["galv"], mats["cable_white"]], parent=grp, smooth_angle=40.0)
        grps.append(grp)
    return grps


# ---------------------------------------------------------------------------
# Open-door suburban exterior (grounded driveway border lawns, curb, asphalt, street backdrop)
# ---------------------------------------------------------------------------
def _exterior_grass_maps(size=512):
    """Muted late-October Midwest lawn: olive-sage blades, straw thatch, soil patches, scattered dry leaves."""
    n_lo = gw.fbm((size, size), 5, 311, 4, periodic=True)
    n_mid = gw.fbm((size, size), 18, 317, 4, periodic=True)
    n_hi = gw.fbm((size, size), 96, 331, 3, periodic=True)
    blades = gw.fbm((size, size), 180, 337, 2, periodic=True)
    soil_m = np.clip((0.40 - n_lo) * 3.0, 0.0, 1.0)
    straw_m = np.clip((n_mid - 0.56) * 2.8, 0.0, 1.0)
    # Muted earthy sRGB palette (no neon green!)
    g_dark = np.array([0.16, 0.21, 0.11], dtype=np.float32)
    g_mid = np.array([0.25, 0.30, 0.16], dtype=np.float32)
    straw = np.array([0.36, 0.32, 0.20], dtype=np.float32)
    soil = np.array([0.21, 0.17, 0.12], dtype=np.float32)
    t_b = np.clip(0.35 + 0.65 * blades + 0.25 * (n_hi - 0.5), 0.0, 1.0)[..., None]
    col = g_dark * (1.0 - t_b) + g_mid * t_b
    col = col * (1.0 - 0.45 * straw_m[..., None]) + straw * (0.45 * straw_m[..., None])
    col = col * (1.0 - 0.55 * soil_m[..., None]) + soil * (0.55 * soil_m[..., None])
    # Scattered dry autumn leaves (muted ochre / russet flecks)
    rng = np.random.default_rng(347)
    yy, xx = np.mgrid[0:size, 0:size]
    for _ in range(160):
        lx, ly = rng.integers(0, size, 2)
        rx, ry = rng.uniform(2.0, 5.5), rng.uniform(1.6, 3.8)
        dx = ((xx - lx + size // 2) % size) - size // 2
        dy = ((yy - ly + size // 2) % size) - size // 2
        m_leaf = ((dx / rx) ** 2 + (dy / ry) ** 2) < 1.0
        lcol = np.array([0.42, 0.26, 0.13], dtype=np.float32) if rng.random() > 0.4 else np.array([0.38, 0.31, 0.14], dtype=np.float32)
        col[m_leaf] = col[m_leaf] * 0.35 + lcol * 0.65
    h = 0.45 * blades + 0.35 * n_hi + 0.20 * n_mid
    nrm = gw.height_to_normal(h * 0.0022, 1.0)
    orm = np.ones((size // 2, size // 2, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.70 + 0.30 * n_hi[::2, ::2], 0.55, 1.0)
    orm[..., 1] = np.clip(0.88 + 0.09 * (1.0 - blades[::2, ::2]), 0.80, 0.98)
    orm[..., 2] = 0.0
    return np.clip(col, 0.0, 1.0).astype(np.float32), nrm, orm


def _exterior_asphalt_maps(size=512):
    """Weathered residential asphalt street: fine crushed stone aggregate, tar seams, worn wheel lanes."""
    n_lo = gw.fbm((size, size), 6, 401, 4, periodic=True)
    n_mid = gw.fbm((size, size), 28, 409, 3, periodic=True)
    agg = gw.fbm((size, size), 170, 419, 2, periodic=True)
    speck = gw.value_noise((size, size), 240, 421, periodic=True)
    base = 0.18 + 0.055 * (n_lo - 0.5) + 0.035 * (agg - 0.5) + 0.045 * np.clip((speck - 0.72) * 3.5, 0.0, 1.0)
    # Subtle sealed hairline tar cracks
    crack_field = np.abs(gw.fbm((size, size), 9, 431, 4, periodic=True) - 0.5)
    crack = np.clip(1.0 - crack_field / 0.012, 0.0, 1.0) * np.clip((n_lo - 0.42) * 3.0, 0.0, 1.0)
    base = base * (1.0 - 0.45 * crack)
    col = np.stack([base * 0.98, base * 0.99, base * 1.02], axis=-1)
    h = 0.55 * agg + 0.25 * n_mid + 0.20 * speck - 0.25 * crack
    nrm = gw.height_to_normal(h * 0.0018, 1.0)
    orm = np.ones((size // 2, size // 2, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.78 + 0.22 * agg[::2, ::2], 0.65, 1.0)
    orm[..., 1] = np.clip(0.84 - 0.14 * crack[::2, ::2] + 0.08 * (agg[::2, ::2] - 0.5), 0.55, 0.96)
    orm[..., 2] = 0.0
    return np.clip(col, 0.0, 1.0).astype(np.float32), nrm, orm


def _exterior_backdrop_image(w=2048, h=640):
    """Crisp, naturally desaturated October morning suburban street panorama (overcast sky, distant Michigan
    bungalows/colonials across the road, muted autumn treeline ridge). Foreground depth is carried by real 3D
    fences, mailbox, and layered 3D autumn trees in build_exterior()."""
    img = np.zeros((h, w, 3), dtype=np.float32)
    vy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    ux = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]

    # 1. Crisp October overcast morning sky (pale pearl mist at horizon, cool slate blue above)
    sky_bot = np.array([0.72, 0.75, 0.76], dtype=np.float32)
    sky_mid = np.array([0.60, 0.67, 0.75], dtype=np.float32)
    sky_top = np.array([0.45, 0.55, 0.68], dtype=np.float32)
    t_sky = np.clip((vy - 0.14) / 0.86, 0.0, 1.0)
    t1 = np.clip(t_sky * 2.0, 0.0, 1.0)[..., None]
    t2 = np.clip((t_sky - 0.5) * 2.0, 0.0, 1.0)[..., None]
    sky = np.where(t_sky[..., None] < 0.5, sky_bot * (1.0 - t1) + sky_mid * t1, sky_mid * (1.0 - t2) + sky_top * t2)
    clouds = gw.fbm((h, w), 8, 503, 5)
    cloud_w = np.clip((clouds - 0.44) * 2.3, 0.0, 1.0) * np.clip((vy - 0.26) / 0.32, 0.0, 1.0) * 0.25
    img[:] = sky * (1.0 - cloud_w[..., None]) + np.array([0.83, 0.84, 0.84], dtype=np.float32) * cloud_w[..., None]

    # Ground strip along bottom rows matching across-the-street muted October lawn
    g_mask = vy < 0.075
    img = np.where(g_mask[..., None], np.array([0.22, 0.25, 0.17], dtype=np.float32), img)

    # 2. Distant hazy autumn treeline ridge behind neighbor rooflines (naturally desaturated)
    ridge_noise = gw.fbm((1, w), 18, 509, 5)[0]
    ridge_h = 0.29 + 0.17 * ridge_noise + 0.035 * np.sin(ux[0] * 19.0)
    ridge_m = vy < ridge_h[None, :]
    fol_n = gw.fbm((h, w), 48, 521, 4)
    ridge_col = (
        np.array([0.26, 0.27, 0.22], dtype=np.float32) * (0.76 + 0.34 * fol_n[..., None])
        + np.array([0.08, 0.05, 0.01], dtype=np.float32) * np.clip((fol_n - 0.54) * 2.6, 0.0, 1.0)[..., None]
    )
    ridge_col = ridge_col * 0.56 + sky_bot * 0.44
    img = np.where(ridge_m[..., None] & (vy >= 0.065)[..., None], ridge_col, img)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    def fill_rect(x0, y0, x1, y1, color, alpha=1.0, tex=None):
        ix0, ix1 = max(0, int(x0)), min(w, int(x1))
        iy0, iy1 = max(0, int(y0)), min(h, int(y1))
        if ix1 <= ix0 or iy1 <= iy0:
            return
        c = np.asarray(color, dtype=np.float32)
        patch = c * tex[iy0:iy1, ix0:ix1, None] if tex is not None else c
        img[iy0:iy1, ix0:ix1] = img[iy0:iy1, ix0:ix1] * (1.0 - alpha) + patch * alpha

    # Crisp horizontal clapboard siding & shingle textures (higher frequency for 2048px sharpness)
    clapboard_tex = 0.92 + 0.08 * np.sin(yy * 1.45) + 0.04 * (gw.fbm((h, w), 64, 541, 2) - 0.5)
    brick_tex = 0.90 + 0.06 * np.sin(yy * 2.1) + 0.05 * np.sin(xx * 0.85) + 0.05 * (gw.fbm((h, w), 96, 543, 2) - 0.5)
    shingle_tex = 0.86 + 0.10 * np.sin(yy * 1.8) + 0.10 * gw.fbm((h, w), 96, 547, 2)

    # Low weathered distant backyard fencing between far houses
    fill_rect(0, int(h * 0.068), w, int(h * 0.145), (0.31, 0.29, 0.26), alpha=0.86, tex=0.90 + 0.12 * np.sin(xx * 0.95))

    # 3. Crisp, naturally desaturated 1960s/70s Midwestern bungalows & colonials across the street
    houses = [
        # (center_u, width_u, wall_h_frac, roof_h_frac, wall_col, roof_col, trim_col, shutter_col, pside, is_brick)
        (0.08, 0.135, 0.17, 0.090, (0.41, 0.32, 0.28), (0.19, 0.19, 0.20), (0.64, 0.63, 0.60), (0.20, 0.23, 0.22), -1, True),
        (0.28, 0.145, 0.22, 0.095, (0.49, 0.48, 0.45), (0.21, 0.21, 0.22), (0.68, 0.67, 0.64), (0.21, 0.24, 0.27), 1, False),
        (0.49, 0.138, 0.18, 0.092, (0.44, 0.39, 0.35), (0.18, 0.19, 0.20), (0.66, 0.65, 0.62), (0.24, 0.21, 0.19), -1, True),
        (0.71, 0.150, 0.22, 0.098, (0.46, 0.49, 0.48), (0.20, 0.20, 0.21), (0.68, 0.67, 0.64), (0.19, 0.23, 0.24), 1, False),
        (0.92, 0.135, 0.17, 0.088, (0.45, 0.41, 0.37), (0.20, 0.20, 0.21), (0.65, 0.64, 0.61), (0.22, 0.21, 0.20), -1, False),
    ]
    base_y = int(h * 0.068)
    for cu, wu, whf, rhf, wcol, rcol, tcol, scol, pside, is_brick in houses:
        hx0, hx1 = int((cu - wu * 0.5) * w), int((cu + wu * 0.5) * w)
        hy1 = base_y + int(whf * h)
        rtop = hy1 + int(rhf * h)
        hw = hx1 - hx0
        wtex = brick_tex if is_brick else clapboard_tex

        # Brick chimney with crisp concrete cap
        chx = hx0 + int(hw * (0.22 if pside > 0 else 0.74))
        chw = max(8, int(hw * 0.075))
        fill_rect(chx, hy1, chx + chw, rtop + int(h * 0.032), (0.35, 0.26, 0.22), tex=brick_tex)
        fill_rect(chx - 2, rtop + int(h * 0.028), chx + chw + 2, rtop + int(h * 0.036), (0.50, 0.49, 0.47))

        # Main facade + concrete foundation plinth + vertical corner trim boards
        fill_rect(hx0, base_y, hx1, hy1, wcol, tex=wtex)
        fill_rect(hx0, base_y, hx1, base_y + int(h * 0.022), (0.39, 0.39, 0.37))
        fill_rect(hx0, base_y, hx0 + 4, hy1, tcol, alpha=0.80)
        fill_rect(hx1 - 4, base_y, hx1, hy1, tcol, alpha=0.80)
        # Sharp eaves shadow directly under roofline
        fill_rect(hx0, hy1 - int(h * 0.024), hx1, hy1, (0.12, 0.12, 0.13), alpha=0.46)

        # Gabled asphalt shingle roof with overhanging eaves & fascia gutter
        ov = int(hw * 0.055)
        rx0, rx1 = max(0, hx0 - ov), min(w, hx1 + ov)
        ry0, ry1 = max(0, hy1 - 3), min(h, rtop + 1)
        sub_x = xx[ry0:ry1, rx0:rx1]
        sub_y = yy[ry0:ry1, rx0:rx1]
        cx_h = 0.5 * (hx0 + hx1)
        half_r = max(1.0, 0.5 * (rx1 - rx0))
        roof_y = hy1 + (rtop - hy1) * np.clip(1.0 - np.abs(sub_x - cx_h) / half_r, 0.0, 1.0)
        rmask = (sub_y >= hy1 - 2) & (sub_y <= roof_y)
        rpatch = np.asarray(rcol, dtype=np.float32) * shingle_tex[ry0:ry1, rx0:rx1, None]
        slope_shade = np.where(sub_x < cx_h, 1.07, 0.89)[..., None]
        img[ry0:ry1, rx0:rx1] = np.where(rmask[..., None], rpatch * slope_shade, img[ry0:ry1, rx0:rx1])
        # Crisp white/gray fascia & gutter strip
        fill_rect(rx0, hy1 - 4, rx1, hy1 + 1, tcol, alpha=0.92)
        fill_rect(rx0, hy1 - 5, rx1, hy1 - 4, (0.22, 0.22, 0.22), alpha=0.65)

        # Attached garage or recessed front porch with crisp columns & door
        px0 = hx0 + int(hw * (0.07 if pside < 0 else 0.55))
        px1 = px0 + int(hw * 0.37)
        py1 = base_y + int((hy1 - base_y) * 0.60)
        fill_rect(px0, base_y, px1, py1, (0.15, 0.16, 0.17), alpha=0.76)
        fill_rect(px0 - 4, py1 - 5, px1 + 4, py1 + 4, rcol)
        fill_rect(px0 - 4, py1 - 6, px1 + 4, py1 - 4, tcol, alpha=0.90)
        fill_rect(px0, base_y, px0 + 4, py1 - 4, tcol)
        fill_rect(px1 - 4, base_y, px1, py1 - 4, tcol)
        # Front door with small upper window lite
        dx0 = px0 + int((px1 - px0) * 0.34)
        dx1 = dx0 + int((px1 - px0) * 0.32)
        fill_rect(dx0, base_y + 3, dx1, py1 - 12, (0.29, 0.22, 0.18))
        fill_rect(dx0 + 3, py1 - 24, dx1 - 3, py1 - 15, (0.42, 0.44, 0.44), alpha=0.70)

        # Crisp multi-pane windows with shutters, trim sills & muted glass reflections
        win_xs = [hx0 + int(hw * f) for f in ((0.55, 0.77) if pside < 0 else (0.13, 0.35))]
        wy0, wy1 = base_y + int((hy1 - base_y) * 0.34), base_y + int((hy1 - base_y) * 0.74)
        ww = int(hw * 0.135)
        sh_w = max(4, int(ww * 0.28))
        for wx in win_xs:
            # Side shutters
            fill_rect(wx - sh_w - 2, wy0, wx - 2, wy1, scol, alpha=0.92)
            fill_rect(wx + ww + 2, wy0, wx + ww + sh_w + 2, wy1, scol, alpha=0.92)
            # Crisp frame & bottom sill
            fill_rect(wx - 2, wy0 - 3, wx + ww + 2, wy1 + 2, tcol, alpha=0.92)
            fill_rect(wx, wy0, wx + ww, wy1, (0.13, 0.16, 0.20))
            fill_rect(wx + 2, wy0 + 2, wx + ww - 2, wy0 + int((wy1 - wy0) * 0.48), (0.34, 0.36, 0.36), alpha=0.28)
            fill_rect(wx, (wy0 + wy1) // 2 - 1, wx + ww, (wy0 + wy1) // 2 + 1, tcol, alpha=0.85)
            fill_rect(wx + ww // 2 - 1, wy0, wx + ww // 2 + 1, wy1, tcol, alpha=0.85)

    # 4. Crisp distant autumn trees tucked behind houses (foreground/midground trees are real 3D geometry!)
    rng = np.random.default_rng(577)
    far_trees = [
        (0.18, 0.42, 0.085, (0.36, 0.25, 0.16)),
        (0.39, 0.40, 0.080, (0.34, 0.29, 0.18)),
        (0.60, 0.44, 0.090, (0.37, 0.23, 0.15)),
        (0.82, 0.39, 0.082, (0.32, 0.28, 0.17)),
    ]
    for tu, thf, trf, base_leaf in far_trees:
        tx = tu * w
        cy_t = base_y + thf * h * 0.72
        rad_x = trf * w * 0.35
        rad_y = trf * h * 0.72
        for _ in range(130):
            ang = rng.uniform(0, 2 * math.pi)
            dist = math.sqrt(rng.uniform(0, 1))
            px = tx + math.cos(ang) * rad_x * dist
            py = cy_t + math.sin(ang) * rad_y * dist
            pr = rng.uniform(4.5, 11.5)
            ix0, ix1 = max(0, int(px - pr)), min(w, int(px + pr) + 1)
            iy0, iy1 = max(0, int(py - pr)), min(h, int(py + pr) + 1)
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            d2 = ((xx[iy0:iy1, ix0:ix1] - px) ** 2 + (yy[iy0:iy1, ix0:ix1] - py) ** 2) / (pr * pr)
            a = np.clip((1.0 - d2) * 2.1, 0.0, 1.0) * rng.uniform(0.40, 0.78)
            shade = 0.68 + 0.44 * np.clip((py - (cy_t - rad_y)) / max(1.0, 2 * rad_y), 0.0, 1.0)
            jitter = rng.uniform(-0.04, 0.04, 3).astype(np.float32)
            lcol = np.clip(np.asarray(base_leaf, dtype=np.float32) * shade + jitter, 0.06, 0.72)
            img[iy0:iy1, ix0:ix1] = img[iy0:iy1, ix0:ix1] * (1.0 - a[..., None]) + lcol * a[..., None]

    # 5. Subtle natural atmospheric perspective haze (restrained so houses stay sharp & legible)
    mist = np.exp(-np.clip((vy - 0.05) / 0.38, 0.0, 4.0) ** 1.5) * 0.18
    img = img * (1.0 - mist[..., None]) + sky_bot * mist[..., None]
    # Gentle natural desaturation for authentic crisp October morning daylight
    luma = (0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2])[..., None]
    img = luma + (img - luma) * 0.84
    return np.clip(img, 0.0, 1.0).astype(np.float32)


def _exterior_wood_texture(size=256):
    """Weathered gray-brown cedar privacy fence & post texture."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    grain = gw.fbm((size, size), 10, 701, 4)
    streak = gw.fbm((size, size), 28, 709, 3)
    fine = np.sin(xx * 0.55 + grain * 6.0) * 0.5 + 0.5
    base = np.array([0.46, 0.41, 0.36], dtype=np.float32)
    img = base * (0.78 + 0.24 * grain[..., None] + 0.10 * fine[..., None] - 0.08 * streak[..., None])
    return np.clip(img, 0.05, 0.92).astype(np.float32)


def _exterior_bark_texture(size=256):
    """Furrowed gray-brown autumn maple/oak bark texture."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    coarse = gw.fbm((size, size), 12, 719, 4)
    ridges = np.sin(xx * 0.65 + coarse * 9.0) * 0.5 + 0.5
    base = np.array([0.34, 0.29, 0.24], dtype=np.float32)
    img = base * (0.62 + 0.34 * ridges[..., None] + 0.16 * coarse[..., None])
    return np.clip(img, 0.04, 0.85).astype(np.float32)


def _exterior_foliage_texture(size=256):
    """Mottled matte autumn foliage leaf-cluster texture (tinted per tree via vertex colors)."""
    n1 = gw.fbm((size, size), 18, 727, 4)
    n2 = gw.fbm((size, size), 48, 733, 3)
    speck = np.clip(0.58 + 0.42 * n1 + 0.22 * (n2 - 0.5), 0.38, 1.0)
    warm = np.stack([
        speck * 1.02,
        speck * (0.94 + 0.08 * n2),
        speck * (0.86 + 0.06 * n1),
    ], axis=-1)
    return np.clip(warm, 0.15, 1.0).astype(np.float32)


def _exterior_galv_texture(size=256):
    """Weathered galvanized steel zinc spangle texture for roadside mailbox."""
    n1 = gw.fbm((size, size), 22, 743, 4)
    n2 = gw.fbm((size, size), 56, 751, 3)
    v = np.clip(0.62 + 0.18 * (n1 - 0.5) + 0.12 * (n2 - 0.5), 0.40, 0.86)
    img = np.stack([v * 0.98, v * 1.00, v * 1.03], axis=-1)
    return np.clip(img, 0.08, 0.92).astype(np.float32)


def _exterior_red_flag_texture(size=64):
    """Slightly weathered red painted steel mailbox signal flag."""
    n = gw.fbm((size, size), 12, 761, 3)
    base = np.array([0.74, 0.18, 0.14], dtype=np.float32)
    return np.clip(base * (0.86 + 0.24 * n[..., None]), 0.05, 0.95).astype(np.float32)


def _apply_ext_sun_vcol(bm, base_rgb=(1.0, 1.0, 1.0), ao_fn=None):
    """Bake directional October morning sunlight, cool sky bounce & contact AO into 'Col' vertex colors."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    col_l = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    sun = Vector((-0.50, 0.56, 0.66)).normalized()
    br, bg, bb = base_rgb
    for f in bm.faces:
        # Convert Blender face normal (bx, by, bz) to glTF Y-up normal (bx, bz, -by)
        nf = Vector((f.normal.x, f.normal.z, -f.normal.y))
        if nf.length > 1e-6:
            nf.normalize()
        ndotl = max(0.0, nf.dot(sun))
        hemi = 0.5 + 0.5 * nf.y
        sr = 0.50 * ndotl * 1.06 + (0.38 + 0.22 * hemi) * 0.88
        sg = 0.50 * ndotl * 0.99 + (0.38 + 0.22 * hemi) * 0.93
        sb = 0.50 * ndotl * 0.88 + (0.38 + 0.22 * hemi) * 1.02
        for lp in f.loops:
            v = lp.vert.co
            gx, gy, gz = v.x, v.z, -v.y
            ao = ao_fn(gx, gy, gz, nf) if ao_fn is not None else 1.0
            lp[col_l] = (
                max(0.02, min(1.0, br * sr * ao)),
                max(0.02, min(1.0, bg * sg * ao)),
                max(0.02, min(1.0, bb * sb * ao)),
                1.0,
            )


def build_exterior(mats, root):
    """Grounded 3D October Midwest suburban exterior outside the open garage door: muted lawns, sidewalk, rolled curbs
    with driveway apron wings, galvanized roadside mailbox on cedar post, weathered wood privacy fences on both sides
    and across the street, layered 3D autumn trees & shrubs at varied depths (matte 3D canopies, zero card spikes),
    asphalt street, and a crisp desaturated far suburban backdrop."""
    g_col, g_nrm, g_orm = _exterior_grass_maps(512)
    m_grass = gw.pbr_material(
        "gw_exterior_grass",
        color=gw.np_image("gw_exterior_grass_color", g_col, "sRGB"),
        normal=gw.np_image("gw_exterior_grass_normal", g_nrm, "Non-Color"),
        orm=gw.np_image("gw_exterior_grass_orm", g_orm, "Non-Color"),
        vertex_color=True,
        normal_strength=0.65,
    )
    a_col, a_nrm, a_orm = _exterior_asphalt_maps(512)
    m_asphalt = gw.pbr_material(
        "gw_exterior_asphalt",
        color=gw.np_image("gw_exterior_asphalt_color", a_col, "sRGB"),
        normal=gw.np_image("gw_exterior_asphalt_normal", a_nrm, "Non-Color"),
        orm=gw.np_image("gw_exterior_asphalt_orm", a_orm, "Non-Color"),
        vertex_color=True,
        normal_strength=0.70,
    )
    m_backdrop = gw.pbr_material(
        "gw_exterior_backdrop",
        color=gw.np_image("gw_exterior_backdrop_color", _exterior_backdrop_image(2048, 640), "sRGB"),
        roughness=1.0,
    )
    m_fence = gw.pbr_material(
        "gw_exterior_fence",
        color=gw.np_image("gw_exterior_fence_color", _exterior_wood_texture(256), "sRGB"),
        roughness=0.92,
        vertex_color=True,
    )
    m_bark = gw.pbr_material(
        "gw_exterior_bark",
        color=gw.np_image("gw_exterior_bark_color", _exterior_bark_texture(256), "sRGB"),
        roughness=0.95,
        vertex_color=True,
    )
    m_foliage = gw.pbr_material(
        "gw_exterior_foliage",
        color=gw.np_image("gw_exterior_foliage_color", _exterior_foliage_texture(256), "sRGB"),
        roughness=0.96,
        vertex_color=True,
    )
    m_mailbox_metal = gw.pbr_material(
        "gw_exterior_mailbox_metal",
        color=gw.np_image("gw_exterior_mailbox_metal_color", _exterior_galv_texture(256), "sRGB"),
        roughness=0.45,
        metallic=0.65,
        vertex_color=True,
    )
    m_mailbox_flag = gw.pbr_material(
        "gw_exterior_mailbox_flag",
        color=gw.np_image("gw_exterior_mailbox_flag_color", _exterior_red_flag_texture(64), "sRGB"),
        roughness=0.55,
        vertex_color=True,
    )

    def _add_ground_strip(name, xs, zs, y_fn, col_fn, uv_tile, mat):
        gx, gz = np.meshgrid(xs, zs)
        gy = y_fn(gx, gz)
        cols = col_fn(gx, gz)
        nz, nx = gx.shape
        a = (np.arange(nz - 1)[:, None] * nx + np.arange(nx - 1)[None, :]).ravel()
        tris = np.concatenate([np.stack([a, a + nx, a + nx + 1], 1), np.stack([a, a + nx + 1, a + 1], 1)])
        me = gw.mesh_from_arrays(
            name,
            np.stack([gx.ravel(), -gz.ravel(), gy.ravel()], axis=1),
            tris,
            uvs=np.stack([gx.ravel() / uv_tile, -gz.ravel() / uv_tile], axis=1),
            colors=cols,
        )
        me.materials.append(mat)
        gw.link(bpy.data.objects.new(name, me), root)

    def _lawn_col(gx, gz):
        n = gw.bilinear(gw.fbm((64, 64), 7, 601, 4), (gx + 28.0) / 56.0, (gz - 3.0) / 27.0)
        # Natural darker soil/moss edge where lawn meets concrete driveway, sidewalk, curbs, fences, or tree bases
        d_drive = np.clip((np.abs(gx) - 2.85) / 0.65, 0.0, 1.0)
        d_walk = np.minimum(np.abs(gz - 11.22), np.abs(gz - 12.26))
        d_curb = np.minimum(np.abs(gz - 13.06), np.abs(gz - 20.15))
        d_fence_side = np.minimum(np.abs(gx + 5.4), np.abs(gx - 5.4))
        fence_shade = 0.16 * np.exp(-d_fence_side / 0.55) * (gz < 10.9)
        edge_dark = 0.22 * (1.0 - d_drive) * (gz < 13.1) + 0.18 * np.exp(-np.minimum(d_walk, d_curb) / 0.22) + fence_shade
        v = np.clip(0.84 + 0.22 * (n - 0.5) - edge_dark, 0.42, 1.0).ravel()[:, None]
        return v * np.array([1.0, 0.98, 0.94], dtype=np.float32)

    # Left & right front lawns flanking the concrete driveway (y = -0.015, cleanly above act1_discovery lawn at -0.03)
    for tag, x_lo, x_hi in (("l", -24.0, -2.83), ("r", 2.83, 24.0)):
        xs = np.linspace(x_lo, x_hi, 24, dtype=np.float32)
        zs = np.linspace(Z_FRONT + 0.10, 11.24, 16, dtype=np.float32)
        _add_ground_strip(f"garage_exterior_lawn_{tag}", xs, zs, lambda gx, gz: np.full_like(gx, -0.015), _lawn_col, 2.4, m_grass)
    # Parkway grass strips between sidewalk (12.26) and street curb (13.08), outside flared driveway apron
    for tag, x_lo, x_hi in (("l", -24.0, -3.28), ("r", 3.28, 24.0)):
        xs = np.linspace(x_lo, x_hi, 20, dtype=np.float32)
        zs = np.linspace(12.24, 13.10, 5, dtype=np.float32)
        _add_ground_strip(f"garage_exterior_parkway_{tag}", xs, zs, lambda gx, gz: np.full_like(gx, -0.014), _lawn_col, 2.4, m_grass)
    # Far lawn across the street (z = 20.1..29.4, cleanly above act1_discovery farLawn at -0.05)
    _add_ground_strip(
        "garage_exterior_far_lawn",
        np.linspace(-30.0, 30.0, 28, dtype=np.float32),
        np.linspace(20.08, 29.4, 12, dtype=np.float32),
        lambda gx, gz: np.full_like(gx, -0.012),
        _lawn_col,
        2.6,
        m_grass,
    )

    # Weathered concrete sidewalk, rolled street curbs & flared apron curb wings
    bm_c = gw.new_bm()
    for x_lo, x_hi in ((-24.0, -2.83), (2.83, 24.0)):
        gw.bm_box(bm_c, ((x_lo + x_hi) * 0.5, -0.018, 11.74), (x_hi - x_lo, 0.018, 1.04), mat=0, uv_scale=1.0 / FLOOR_TILE_M)
    # Raised near street curb outside the driveway apron cut (z = 13.06..13.28, top y = +0.068)
    for x_lo, x_hi in ((-24.0, -3.32), (3.32, 24.0)):
        gw.bm_box(bm_c, ((x_lo + x_hi) * 0.5, 0.022, 13.17), (x_hi - x_lo, 0.092, 0.22), mat=0, bevel=0.018, segs=2, uv_scale=1.0 / FLOOR_TILE_M)
    # Rolled apron curb return wings flaring smoothly into the driveway apron edges
    for sgn in (-1.0, 1.0):
        gw.bm_box(bm_c, (sgn * 3.16, 0.008, 12.78), (0.16, 0.052, 0.86), mat=0, bevel=0.014, segs=2,
                  rot=Matrix.Rotation(math.radians(-sgn * 14.0), 4, "Z"), uv_scale=1.0 / FLOOR_TILE_M)
    # Far street curb and far sidewalk across the road (z = 19.68..21.14)
    gw.bm_box(bm_c, (0.0, 0.018, 19.79), (56.0, 0.084, 0.22), mat=0, bevel=0.016, segs=2, uv_scale=1.0 / FLOOR_TILE_M)
    gw.bm_box(bm_c, (0.0, -0.010, 20.52), (56.0, 0.020, 1.24), mat=0, uv_scale=1.0 / FLOOR_TILE_M)
    gw.obj_from_bm("garage_exterior_curb", bm_c, [mats["exterior_curb"]], parent=root, smooth_angle=45.0)

    # Textured asphalt street (z = 13.24..19.72, y = -0.018, cleanly above act1_discovery road at -0.04)
    def _street_col(gx, gz):
        n = gw.bilinear(gw.fbm((64, 64), 8, 617, 3), (gx + 28.0) / 56.0, (gz - 13.2) / 6.6)
        gutter = np.exp(-np.minimum(np.abs(gz - 13.26), np.abs(gz - 19.70)) / 0.35)
        lane = np.exp(-((gz - 15.0) / 0.55) ** 2) + np.exp(-((gz - 17.9) / 0.55) ** 2)
        v = np.clip(0.82 + 0.16 * (n - 0.5) + 0.08 * lane - 0.24 * gutter, 0.42, 1.0).ravel()[:, None]
        return np.repeat(v, 3, axis=1)

    _add_ground_strip(
        "garage_exterior_street",
        np.linspace(-28.0, 28.0, 28, dtype=np.float32),
        np.linspace(13.24, 19.72, 14, dtype=np.float32),
        lambda gx, gz: np.full_like(gx, -0.018) + 0.012 * np.sin(np.clip((gz - 13.24) / 6.48, 0.0, 1.0) * math.pi),
        _street_col,
        2.2,
        m_asphalt,
    )

    # ------------------------------------------------------------------
    # 3D Roadside Galvanized Mailbox on Weathered Cedar Post (right parkway beside driveway apron)
    # Placed at (3.52, 0.0, 12.78) so it reads clearly through the open garage door without blocking the car.
    # ------------------------------------------------------------------
    mx, mz = 3.52, 12.78
    bm_mb = gw.new_bm()
    # Grounded concrete collar at post base (mat 0 = galvanized/gray concrete tone, mat 1 = wood, mat 2 = red flag)
    gw.bm_box(bm_mb, (mx, 0.010, mz), (0.20, 0.06, 0.20), mat=0, bevel=0.012, segs=1, uv_scale=2.0)
    # 4x4 weathered cedar post + horizontal mounting cleat + 45-degree knee brace
    gw.bm_box(bm_mb, (mx, 0.54, mz), (0.105, 1.12, 0.105), mat=1, bevel=0.006, segs=1, uv_scale=1.5)
    gw.bm_box(bm_mb, (mx, 1.08, mz + 0.06), (0.13, 0.042, 0.46), mat=1, bevel=0.004, segs=1, uv_scale=1.5)
    gw.bm_box(bm_mb, (mx, 0.94, mz + 0.14), (0.065, 0.30, 0.065), mat=1, bevel=0.004, segs=1,
              rot=Matrix.Rotation(math.radians(-42.0), 4, "X"), uv_scale=1.5)
    # Classic arched-roof galvanized rural mailbox facing +Z (street side)
    mb_y0 = 1.102
    mb_w, mb_side_h, mb_len = 0.205, 0.145, 0.50
    mb_cz = mz + 0.08
    gw.bm_box(bm_mb, (mx, mb_y0 + mb_side_h * 0.5, mb_cz), (mb_w, mb_side_h, mb_len), mat=0, bevel=0.005, segs=1, uv_scale=2.2)
    # Half-cylinder arched top vault of the mailbox along Z (Blender Y)
    arch_r = mb_w * 0.5
    arch_y = mb_y0 + mb_side_h
    n_arch = 12
    ring_f = []
    ring_b = []
    for k in range(n_arch + 1):
        ang = math.pi * k / n_arch
        ax = mx + arch_r * math.cos(ang)
        ay = arch_y + arch_r * math.sin(ang)
        ring_f.append(bm_mb.verts.new(gw.g2b(ax, ay, mb_cz + mb_len * 0.5)))
        ring_b.append(bm_mb.verts.new(gw.g2b(ax, ay, mb_cz - mb_len * 0.5)))
    uv_mb = bm_mb.loops.layers.uv.verify()
    for k in range(n_arch):
        f = bm_mb.faces.new((ring_b[k], ring_f[k], ring_f[k + 1], ring_b[k + 1]))
        f.material_index = 0
        for lp in f.loops:
            lp[uv_mb].uv = (lp.vert.co.y * 2.2, lp.vert.co.z * 2.2)
    for ring, rev in ((ring_f, False), (ring_b, True)):
        f = bm_mb.faces.new(tuple(reversed(ring)) if rev else tuple(ring))
        f.material_index = 0
        for lp in f.loops:
            lp[uv_mb].uv = (lp.vert.co.x * 2.2, lp.vert.co.z * 2.2)
    # Front lip rim + door handle tab facing street (+Z) + rear galvanized end lip
    gw.bm_box(bm_mb, (mx, mb_y0 + mb_side_h + 0.04, mb_cz + mb_len * 0.5 + 0.012), (0.042, 0.022, 0.022), mat=0, bevel=0.003, segs=1, uv_scale=2.5)
    # Pivoted red sheet-metal signal flag on the driveway-facing side (-X) angled slightly raised for crisp read
    flag_rot = Matrix.Rotation(math.radians(16.0), 4, "X")
    gw.bm_box(bm_mb, (mx - mb_w * 0.5 - 0.010, mb_y0 + 0.145, mb_cz + 0.055), (0.009, 0.155, 0.020), mat=2, rot=flag_rot, uv_scale=2.0)
    gw.bm_box(bm_mb, (mx - mb_w * 0.5 - 0.010, mb_y0 + 0.210, mb_cz + 0.095), (0.009, 0.048, 0.068), mat=2, rot=flag_rot, uv_scale=2.0)
    _apply_ext_sun_vcol(
        bm_mb,
        base_rgb=(1.0, 1.0, 1.0),
        ao_fn=lambda gx, gy, gz, nf: 0.68 + 0.32 * min(1.0, max(0.0, gy) / 0.35),
    )
    gw.obj_from_bm("garage_exterior_mailbox", bm_mb, [m_mailbox_metal, m_fence, m_mailbox_flag], parent=root, smooth_angle=35.0)

    # ------------------------------------------------------------------
    # 3D Weathered Wood Privacy Fence Sections (flanking left & right yards + across-the-street yards)
    # ------------------------------------------------------------------
    bm_fn = gw.new_bm()
    rng_f = np.random.default_rng(773)
    picket_cols = {}  # map face -> per-picket tonal variation

    def _add_fence_run(p0, p1, height=1.70, picket_w=0.145, gap=0.012):
        x0, z0 = p0
        x1, z1 = p1
        dx, dz = x1 - x0, z1 - z0
        length = math.hypot(dx, dz)
        if length < 0.2:
            return
        ux, uz = dx / length, dz / length
        yaw = math.atan2(-uz, ux)
        rot_z = Matrix.Rotation(yaw, 4, "Z")
        # 4x4 fence posts with beveled post caps spaced ~2.25m apart
        n_spans = max(1, int(round(length / 2.25)))
        for i in range(n_spans + 1):
            t = i / float(n_spans)
            px, pz = x0 + dx * t, z0 + dz * t
            prev_f = len(bm_fn.faces)
            gw.bm_box(bm_fn, (px, height * 0.5 - 0.02, pz), (0.10, height + 0.04, 0.10), mat=0, bevel=0.005, segs=1, rot=rot_z, uv_scale=1.0)
            gw.bm_box(bm_fn, (px, height + 0.032, pz), (0.125, 0.036, 0.125), mat=0, bevel=0.008, segs=1, rot=rot_z, uv_scale=1.0)
            for fi in range(prev_f, len(bm_fn.faces)):
                picket_cols[fi] = 0.84
        # Horizontal 2x4 stringer rails (upper & lower)
        mx_r, mz_r = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        for ry in (0.34, height - 0.28):
            prev_f = len(bm_fn.faces)
            gw.bm_box(bm_fn, (mx_r, ry, mz_r), (length, 0.088, 0.045), mat=0, rot=rot_z, uv_scale=0.8)
            for fi in range(prev_f, len(bm_fn.faces)):
                picket_cols[fi] = 0.80
        # Individual weathered cedar vertical pickets with subtle height & weathering variation
        step = picket_w + gap
        n_pk = int(length / step)
        # Offset pickets slightly to the inward face of the rails
        nx_p, nz_p = -uz * 0.030, ux * 0.030
        for k in range(n_pk):
            s = (k + 0.5) * step
            px = x0 + ux * s + nx_p
            pz = z0 + uz * s + nz_p
            dh = float(rng_f.uniform(-0.018, 0.018))
            ph = height - 0.03 + dh
            tone = float(rng_f.uniform(0.76, 1.08))
            prev_f = len(bm_fn.faces)
            gw.bm_box(bm_fn, (px, ph * 0.5 + 0.01, pz), (picket_w, ph, 0.020), mat=0, bevel=0.003, segs=1, rot=rot_z, uv_scale=1.1)
            for fi in range(prev_f, len(bm_fn.faces)):
                picket_cols[fi] = tone

    # Left & right yard side fences flanking the front lawns + return wings framing the neighbor lots
    _add_fence_run((-5.35, 4.4), (-5.35, 10.65), height=1.72)
    _add_fence_run((-5.35, 10.65), (-14.5, 10.65), height=1.72)
    _add_fence_run((5.35, 4.4), (5.35, 10.65), height=1.72)
    _add_fence_run((5.35, 10.65), (14.5, 10.65), height=1.72)
    # Across-the-street neighbor yard fence sections for deep midground 3D parallax
    _add_fence_run((-19.5, 24.4), (-8.8, 24.4), height=1.62)
    _add_fence_run((-3.2, 24.4), (3.2, 24.4), height=1.62)
    _add_fence_run((8.8, 24.4), (19.5, 24.4), height=1.62)

    bmesh.ops.recalc_face_normals(bm_fn, faces=bm_fn.faces)
    bm_fn.normal_update()
    bm_fn.faces.ensure_lookup_table()
    col_fn = bm_fn.loops.layers.color.get("Col") or bm_fn.loops.layers.color.new("Col")
    sun_ext = Vector((-0.50, 0.56, 0.66)).normalized()
    for fi, f in enumerate(bm_fn.faces):
        tone = picket_cols.get(fi, 0.92)
        nf = Vector((f.normal.x, f.normal.z, -f.normal.y))
        if nf.length > 1e-6:
            nf.normalize()
        ndotl = max(0.0, nf.dot(sun_ext))
        hemi = 0.5 + 0.5 * nf.y
        sr = (0.50 * ndotl * 1.06 + (0.38 + 0.22 * hemi) * 0.88) * tone
        sg = (0.50 * ndotl * 0.99 + (0.38 + 0.22 * hemi) * 0.93) * tone
        sb = (0.50 * ndotl * 0.88 + (0.38 + 0.22 * hemi) * 1.02) * tone
        for lp in f.loops:
            gy = lp.vert.co.z
            ao = 0.58 + 0.42 * min(1.0, max(0.0, gy) / 0.48)
            lp[col_fn] = (
                max(0.02, min(1.0, sr * ao)),
                max(0.02, min(1.0, sg * ao)),
                max(0.02, min(1.0, sb * ao)),
                1.0,
            )
    gw.obj_from_bm("garage_exterior_fences", bm_fn, [m_fence], parent=root, smooth_angle=35.0, recalc=False)

    # ------------------------------------------------------------------
    # Layered 3D Autumn Trees & Yard Shrubs at Varied Depths (matte 3D volumetric canopies, zero flat cards!)
    # ------------------------------------------------------------------
    bm_bark = gw.new_bm()
    bm_leaf = gw.new_bm()
    uv_bark = bm_bark.loops.layers.uv.verify()
    uv_leaf = bm_leaf.loops.layers.uv.verify()
    col_bark = bm_bark.loops.layers.color.get("Col") or bm_bark.loops.layers.color.new("Col")
    col_leaf = bm_leaf.loops.layers.color.get("Col") or bm_leaf.loops.layers.color.new("Col")
    rng_t = np.random.default_rng(811)

    def _add_tapered_limb(bm_target, p0, p1, r0, r1, segs=7):
        v0 = Vector(gw.g2b(*p0))
        v1 = Vector(gw.g2b(*p1))
        d = v1 - v0
        L = d.length
        if L < 1e-4:
            return
        z_ax = d / L
        ref = Vector((1.0, 0.0, 0.0)) if abs(z_ax.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        x_ax = ref.cross(z_ax).normalized()
        y_ax = z_ax.cross(x_ax).normalized()
        ring0, ring1 = [], []
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            cs, sn = math.cos(th), math.sin(th)
            ring0.append(bm_target.verts.new(v0 + (x_ax * cs + y_ax * sn) * r0))
            ring1.append(bm_target.verts.new(v1 + (x_ax * cs + y_ax * sn) * r1))
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm_target.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
            f.material_index = 0
            u0, u1 = k / float(segs), (k + 1) / float(segs)
            for lp, uv in zip(f.loops, ((u0, 0.0), (u1, 0.0), (u1, L * 1.4), (u0, L * 1.4))):
                lp[uv_bark].uv = uv

    def _add_foliage_cluster(center_gltf, rx, ry, rz, base_col, crown_center, crown_rad, subdiv=2):
        cx, cy, cz = center_gltf
        ret = bmesh.ops.create_icosphere(bm_leaf, subdivisions=subdiv, radius=1.0)
        verts = ret["verts"]
        # Organic lumpy leaf-bough silhouette (soft matte volume, zero spiky alpha cards)
        ph1, ph2, ph3 = rng_t.uniform(0.0, 6.28, 3)
        c_bl = Vector(gw.g2b(cx, cy, cz))
        for v in verts:
            ux_v, uy_v, uz_v = v.co.x, v.co.y, v.co.z
            bump = 1.0 + 0.14 * math.sin(ux_v * 3.1 + ph1) * math.cos(uy_v * 2.7 + ph2) + 0.09 * math.sin(uz_v * 4.2 + ph3)
            gx_v = cx + ux_v * rx * bump
            gy_v = cy + uz_v * ry * bump
            gz_v = cz + uy_v * rz * bump
            v.co = Vector(gw.g2b(gx_v, gy_v, gz_v))
        vset = set(verts)
        ccx, ccy, ccz = crown_center
        jitter = rng_t.uniform(-0.045, 0.045, 3)
        c_rgb = np.clip(np.asarray(base_col, dtype=np.float32) + jitter, 0.08, 0.85)
        for f in bm_leaf.faces:
            if not all(v in vset for v in f.verts):
                continue
            f.material_index = 0
            f.normal_update()
            nf = Vector((f.normal.x, f.normal.z, -f.normal.y))
            if nf.length > 1e-6:
                nf.normalize()
            # Blend local lobe normal with overall crown normal so canopy reads as soft cohesive foliage volume
            fc_bl = f.calc_center_median()
            fc_g = Vector((fc_bl.x, fc_bl.z, -fc_bl.y))
            out_dir = (fc_g - Vector((ccx, ccy, ccz)))
            dist_frac = min(1.0, out_dir.length / max(0.3, crown_rad))
            if out_dir.length > 1e-4:
                out_dir.normalize()
            n_soft = (nf * 0.45 + out_dir * 0.55).normalized()
            ndotl = max(0.0, n_soft.dot(sun_ext))
            hemi = 0.5 + 0.5 * n_soft.y
            # Deep under-canopy & inner-crown AO so upper sun-struck leaves pop against shadowed lower boughs
            inner_ao = 0.52 + 0.48 * dist_frac
            vert_grad = 0.72 + 0.36 * min(1.0, max(0.0, (fc_g.y - (ccy - crown_rad)) / max(0.5, 2.0 * crown_rad)))
            ao = inner_ao * vert_grad
            sr = (0.55 * ndotl * 1.08 + (0.34 + 0.24 * hemi) * 0.86) * ao
            sg = (0.55 * ndotl * 1.00 + (0.34 + 0.24 * hemi) * 0.92) * ao
            sb = (0.55 * ndotl * 0.86 + (0.34 + 0.24 * hemi) * 1.00) * ao
            for lp in f.loops:
                p_rel = lp.vert.co - c_bl
                lp[uv_leaf].uv = (p_rel.x * 0.95 + p_rel.y * 0.45, p_rel.z * 0.95)
                lp[col_leaf] = (
                    max(0.03, min(1.0, float(c_rgb[0]) * sr)),
                    max(0.03, min(1.0, float(c_rgb[1]) * sg)),
                    max(0.03, min(1.0, float(c_rgb[2]) * sb)),
                    1.0,
                )

    # 3D Autumn trees at 3 distinct depth planes (near yard flanks + across-the-street curb & lawns).
    # Lower fork heights & overhanging lower boughs bring rich layered autumn canopies right into the open-door sightline.
    # (tx, tz, trunk_h, trunk_r, crown_r, palette_list)
    trees_3d = [
        # Near yard flanking trees peeking naturally around the garage opening
        (-6.8, 9.6, 1.95, 0.21, 2.35, [(0.66, 0.30, 0.14), (0.74, 0.42, 0.16), (0.56, 0.24, 0.12)]),
        (6.8, 10.8, 2.05, 0.22, 2.40, [(0.68, 0.50, 0.18), (0.52, 0.46, 0.19), (0.64, 0.38, 0.15)]),
        # Across-the-street curb & front-yard trees (varied heights, deep midground parallax!)
        (-9.4, 21.8, 2.15, 0.24, 2.75, [(0.72, 0.52, 0.18), (0.64, 0.40, 0.16), (0.50, 0.44, 0.20)]),
        (-3.6, 23.6, 1.95, 0.21, 2.45, [(0.62, 0.24, 0.13), (0.72, 0.34, 0.15), (0.54, 0.20, 0.12)]),
        (3.8, 22.0, 2.25, 0.25, 2.85, [(0.70, 0.35, 0.15), (0.76, 0.48, 0.17), (0.58, 0.28, 0.14)]),
        (10.0, 22.8, 2.05, 0.22, 2.55, [(0.52, 0.46, 0.19), (0.66, 0.48, 0.18), (0.44, 0.40, 0.18)]),
    ]
    for tx, tz, th, tr, cr, pal in trees_3d:
        lean_x = float(rng_t.uniform(-0.22, 0.22))
        lean_z = float(rng_t.uniform(-0.18, 0.18))
        p_root = (tx, -0.06, tz)
        p_low = (tx + lean_x * 0.22, 0.48, tz + lean_z * 0.22)
        p_mid = (tx + lean_x * 0.65, th * 0.62, tz + lean_z * 0.55)
        p_fork = (tx + lean_x, th, tz + lean_z)
        # Flared root collar + curved organic trunk
        _add_tapered_limb(bm_bark, p_root, p_low, tr * 1.42, tr * 1.02, segs=8)
        _add_tapered_limb(bm_bark, p_low, p_mid, tr * 1.02, tr * 0.84, segs=8)
        _add_tapered_limb(bm_bark, p_mid, p_fork, tr * 0.84, tr * 0.58, segs=7)
        # Continuing asymmetric central leader up into upper crown (avoids symmetric Y-slingshot silhouette)
        p_top = (p_fork[0] + float(rng_t.uniform(-0.28, 0.28)), p_fork[1] + cr * 0.72, p_fork[2] + float(rng_t.uniform(-0.22, 0.22)))
        _add_tapered_limb(bm_bark, p_fork, p_top, tr * 0.52, tr * 0.16, segs=6)

        crown_center = (p_fork[0], p_fork[1] + cr * 0.48, p_fork[2])
        # 6 staggered organic primary limbs at varied attachment heights + layered matte foliage boughs
        n_limbs = 6
        az_base = float(rng_t.uniform(0.0, 2.0 * math.pi))
        for li in range(n_limbs):
            az = az_base + 2.0 * math.pi * li / n_limbs + float(rng_t.uniform(-0.34, 0.34))
            # Stagger limb origin between lower trunk shoulder and upper fork
            frac_h = 0.78 + 0.22 * (li % 3) / 2.0
            p_start = (
                p_mid[0] + (p_fork[0] - p_mid[0]) * frac_h,
                p_mid[1] + (p_fork[1] - p_mid[1]) * frac_h,
                p_mid[2] + (p_fork[2] - p_mid[2]) * frac_h,
            )
            reach = cr * float(rng_t.uniform(0.55, 0.88))
            rise = cr * float(rng_t.uniform(0.28, 0.78))
            p_end = (p_start[0] + math.cos(az) * reach, p_start[1] + rise, p_start[2] + math.sin(az) * reach)
            _add_tapered_limb(bm_bark, p_start, p_end, tr * (0.40 if li % 2 == 0 else 0.32), tr * 0.12, segs=6)
            # Crown foliage lobes clustered naturally around each branch tip & hanging lower skirt
            for sub_k in range(3):
                ang2 = az + float(rng_t.uniform(-0.75, 0.75))
                rad2 = cr * float(rng_t.uniform(0.28, 0.48))
                cx_l = p_end[0] + math.cos(ang2) * rad2 * 0.62
                cy_l = p_end[1] + float(rng_t.uniform(-0.32, 0.36)) * cr * 0.46
                cz_l = p_end[2] + math.sin(ang2) * rad2 * 0.62
                col_pick = pal[(li + sub_k) % len(pal)]
                _add_foliage_cluster(
                    (cx_l, cy_l, cz_l),
                    rad2 * float(rng_t.uniform(0.98, 1.28)),
                    rad2 * float(rng_t.uniform(0.76, 1.04)),
                    rad2 * float(rng_t.uniform(0.98, 1.28)),
                    col_pick,
                    crown_center,
                    cr,
                    subdiv=2,
                )
        # Upper crown central cap lobes for cohesive natural maple/oak silhouette
        for cap_k in range(4):
            col_pick = pal[cap_k % len(pal)]
            _add_foliage_cluster(
                (crown_center[0] + float(rng_t.uniform(-0.48, 0.48)) * cr * 0.45,
                 crown_center[1] + float(rng_t.uniform(0.08, 0.56)) * cr,
                 crown_center[2] + float(rng_t.uniform(-0.48, 0.48)) * cr * 0.45),
                cr * 0.58,
                cr * 0.46,
                cr * 0.58,
                col_pick,
                crown_center,
                cr,
                subdiv=2,
            )

    # Low 3D yard shrubs tucked along fence bases & across-the-street lawns
    shrubs = [
        (-6.2, 10.1, 0.68, 0.52, (0.28, 0.34, 0.18)),
        (-8.2, 10.1, 0.76, 0.56, (0.32, 0.36, 0.19)),
        (6.2, 10.1, 0.72, 0.54, (0.30, 0.35, 0.18)),
        (8.1, 10.1, 0.65, 0.48, (0.36, 0.33, 0.17)),
        (-5.6, 23.8, 0.85, 0.62, (0.30, 0.34, 0.19)),
        (0.8, 23.9, 0.82, 0.58, (0.34, 0.33, 0.18)),
        (6.4, 23.8, 0.90, 0.64, (0.29, 0.35, 0.19)),
    ]
    for sx, sz, sr, sh, scol in shrubs:
        for k_s in range(3):
            ox = float(rng_t.uniform(-sr * 0.4, sr * 0.4))
            oz = float(rng_t.uniform(-sr * 0.3, sr * 0.3))
            _add_foliage_cluster(
                (sx + ox, sh * 0.58, sz + oz),
                sr * 0.68,
                sh * 0.66,
                sr * 0.64,
                scol,
                (sx, sh * 0.6, sz),
                sr,
                subdiv=2,
            )

    _apply_ext_sun_vcol(
        bm_bark,
        base_rgb=(1.0, 1.0, 1.0),
        ao_fn=lambda gx, gy, gz, nf: 0.55 + 0.45 * min(1.0, max(0.0, gy) / 0.85),
    )
    gw.obj_from_bm("garage_exterior_tree_trunks", bm_bark, [m_bark], parent=root, smooth_angle=50.0, recalc=False)
    gw.obj_from_bm("garage_exterior_tree_canopies", bm_leaf, [m_foliage], parent=root, smooth_angle=60.0, recalc=False)

    # Across-the-street suburban houses, distant autumn ridge, and overcast morning sky backdrop (z = 28.8)
    bw, bh, bz = 62.0, 16.5, 28.8
    bm_b = gw.new_bm()
    uv_b = bm_b.loops.layers.uv.verify()
    # Quad facing -z (toward the open garage door)
    v0 = bm_b.verts.new(gw.g2b(bw * 0.5, -0.4, bz))
    v1 = bm_b.verts.new(gw.g2b(-bw * 0.5, -0.4, bz))
    v2 = bm_b.verts.new(gw.g2b(-bw * 0.5, -0.4 + bh, bz))
    v3 = bm_b.verts.new(gw.g2b(bw * 0.5, -0.4 + bh, bz))
    f = bm_b.faces.new((v0, v1, v2, v3))
    gw.keep_winding(bm_b, [f])
    for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_b].uv = uv
    gw.obj_from_bm("garage_exterior_backdrop", bm_b, [m_backdrop], parent=root, smooth_angle=None, recalc=False)


# ---------------------------------------------------------------------------
# Collision boxes and the node contract
# ---------------------------------------------------------------------------
REQUIRED_NODES = [
    "garage_shell", "garage_wall_back", "garage_wall_left", "garage_wall_right", "garage_wall_front", "garage_floor",
    "garage_driveway", "garage_floor_stains", "garage_ceiling_sheathing", "garage_ceiling_joists", "garage_door",
    "garage_door_panel_0", "garage_door_panel_1", "garage_door_panel_2", "garage_door_panel_3", "garage_door_handle",
    "garage_door_tracks", "prop_house_door", "garage_window", "window_glass", "window_backdrop", "garage_conduit",
    "garage_breaker_panel", "garage_shop_light", "garage_shop_light_car", "garage_shop_light_right_bay",
]


# Second UV set (TEXCOORD_1) for epi-clarity's room lightmap: one shared atlas, no overlaps, one texel density.
# Flat surfaces get one island each from a straight projection along their thin axis (the displaced brick and floor
# would shatter under Smart UV Project); the rest are smart-projected. The floor stains reuse the floor's mapping.
LIGHTMAP_FLAT = ["garage_floor", "garage_wall_back", "garage_wall_front", "garage_wall_left", "garage_wall_right",
                 "garage_ceiling_sheathing", "garage_door_panel_0", "garage_door_panel_1", "garage_door_panel_2",
                 "garage_door_panel_3"]
LIGHTMAP_SMART = ["garage_ceiling_joists", "garage_ceiling_paint_runs", "garage_door_tracks", "garage_breaker_panel", "garage_window", "prop_house_door"]
LIGHTMAP_UV = "lightmap"


def add_lightmap_uvs():
    objs = [bpy.data.objects[n] for n in LIGHTMAP_FLAT + LIGHTMAP_SMART]
    for o in objs:
        me = o.data
        keep = me.uv_layers.active_index
        lay = me.uv_layers.new(name=LIGHTMAP_UV)
        me.uv_layers.active = lay
        if me.uv_layers[keep].active_render is False:
            me.uv_layers[keep].active_render = True  # materials keep sampling the first set
        if o.name in LIGHTMAP_FLAT:
            co = np.array([o.matrix_world @ v.co for v in me.vertices])
            thin = int(np.argmin(co.max(axis=0) - co.min(axis=0)))
            a, b = [k for k in range(3) if k != thin]
            loops = np.empty(len(me.loops), dtype=np.int64)
            me.loops.foreach_get("vertex_index", loops)
            uv = co[loops][:, [a, b]]
            lay.data.foreach_set("uv", uv.astype(np.float32).ravel())
    for o in objs:  # smart-project the non-flat meshes one at a time
        if o.name not in LIGHTMAP_SMART:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale(scale_uv=False)
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, margin_method="FRACTION", margin=0.002, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    # Decals take their surface's mapping, fitted as an affine map from world (x, z) to that surface's packed UV
    decals = []
    for surface, decal in (("garage_floor", "garage_floor_stains"), ("garage_ceiling_sheathing", "garage_ceiling_water_stain")):
        fl = bpy.data.objects[surface]
        fco = np.array([fl.matrix_world @ v.co for v in fl.data.vertices])
        floops = np.empty(len(fl.data.loops), dtype=np.int64)
        fl.data.loops.foreach_get("vertex_index", floops)
        fuv = np.empty(len(fl.data.loops) * 2, dtype=np.float32)
        fl.data.uv_layers[LIGHTMAP_UV].data.foreach_get("uv", fuv)
        X = np.c_[fco[floops][:, [0, 1]], np.ones(len(floops))]  # Blender x, y is the horizontal plane
        A, *_ = np.linalg.lstsq(X, fuv.reshape(-1, 2), rcond=None)
        st = bpy.data.objects[decal]
        lay = st.data.uv_layers.new(name=LIGHTMAP_UV)
        sco = np.array([st.matrix_world @ v.co for v in st.data.vertices])
        sloops = np.empty(len(st.data.loops), dtype=np.int64)
        st.data.loops.foreach_get("vertex_index", sloops)
        suv = np.c_[sco[sloops][:, [0, 1]], np.ones(len(sloops))] @ A
        lay.data.foreach_set("uv", suv.astype(np.float32).ravel())
        decals.append(st)
    for o in objs + decals:
        o.data.uv_layers.active_index = 0
        o.data.uv_layers[0].active_render = True
    bad = [o.name for o in objs + decals if o.data.uv_layers[1].name != LIGHTMAP_UV]
    assert not bad, f"lightmap UV is not the second set on {bad}"


def write_contract():
    boxes = [
        {"name": "col_wall_back", "center": [0, 1.5, Z_BACK - 0.11], "half": [3.6, 1.5, 0.11]},
        {"name": "col_wall_left", "center": [X0 - 0.11, 1.5, 0], "half": [0.11, 1.5, 3.4]},
        {"name": "col_wall_right", "center": [X1 + 0.11, 1.5, 0], "half": [0.11, 1.5, 3.4]},
        {"name": "col_wall_front_left", "center": [-(GD_W / 2 + X1 + 0.2) / 2, 1.5, Z_FRONT + 0.11], "half": [(X1 + 0.2 - GD_W / 2) / 2, 1.5, 0.11]},
        {"name": "col_wall_front_right", "center": [(GD_W / 2 + X1 + 0.2) / 2, 1.5, Z_FRONT + 0.11], "half": [(X1 + 0.2 - GD_W / 2) / 2, 1.5, 0.11]},
        {"name": "col_garage_door_closed", "center": [0, GD_H / 2, GD_Z], "half": [GD_PANEL_W / 2, GD_H / 2, 0.06], "dynamic": "garage_door"},
        {"name": "col_house_door_step", "center": [X1 - 0.16, HD_STEP / 2, HD_Z], "half": [0.16, HD_STEP / 2, 0.58]},
        {"name": "col_breaker_panel", "center": [BREAKER_X, PANEL_Y - 0.03, Z_BACK + 0.057], "half": [BACKER[0] / 2, BACKER[1] / 2, 0.057]},
        {"name": "col_breaker_lb", "center": [BREAKER_X - 0.07, 0.55, Z_BACK + 0.035], "half": [0.03, 0.08, 0.035]},
    ]
    data = {
        "glb": "assets/garage_shell.glb",
        "units": "meters_gltf_yup",
        "room": {"x": [X0, X1], "y": [0.0, H_ROOM], "z": [Z_BACK, Z_FRONT], "joistBottomY": JOIST_BOTTOM},
        "requiredNodes": REQUIRED_NODES,
        "garageDoor": {"width": GD_W, "height": GD_H, "sections": 4, "sectionHeight": round(GD_SEC_H, 4), "planeZ": round(GD_Z, 4),
                       "trackRadius": TRACK_R, "horizontalTrackY": round(HORIZ_Y, 4)},
        "window": {"z": [WIN_Z0, WIN_Z1], "y": [WIN_Y0, WIN_Y1], "x": X0},
        "collisionBoxes": boxes,
        "supersedesInGarageGlb": ["garage_floor", "garage_cmu_walls", "garage_drywall", "garage_window",
                                  "garage_rafters", "garage_shop_light", "garage_conduit", "garage_door", "prop_house_door",
                                  "floor_oil_stains"],
    }
    import json
    with open(OUT_JSON, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main():
    gw.reset_scene()
    mats = build_materials()
    root = gw.empty("garage_shell")
    build_walls(mats, root)
    build_floor(mats, root)
    build_ceiling(mats, root)
    build_garage_door(mats, root)
    build_house_door(mats, root)
    build_window(mats, root)
    build_electrical(mats, root)
    build_lights(mats, root)
    build_exterior(mats, root)
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[shell] total triangles {tris}")
    add_lightmap_uvs()
    _trim_garage_door_tracks_post_lightmap(mats)
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        write_contract()
        gw.export_glb(OUT_GLB)
    prev = os.environ.get("EPIPHANY_PREVIEW")
    if prev:
        lights = [((0.0, 2.48, -1.35), 1400, (1.0, 0.95, 0.86), 0.3), ((-0.4, 1.45, -2.5), 90, (1.0, 0.8, 0.6), 0.05),
                  ((1.5, 2.4, 1.6), 500, (1.0, 0.9, 0.78), 0.2)]
        views = {
            "wall_bench": ((0.2, 1.45, -1.9), (-0.4, 1.15, -3.15), 24),
            "back_left": ((2.4, 1.6, 2.2), (-2.5, 1.2, -2.5), 18),
            "door": ((-0.5, 1.6, -1.6), (0.3, 1.25, 3.15), 18),
            "house_door": ((0.8, 1.6, 0.2), (3.4, 1.15, 0.85), 24),
            "window": ((-0.8, 1.6, 0.9), (-3.4, 1.6, 0.4), 24),
            "floor": ((1.2, 1.6, 0.6), (-1.2, 0.0, -1.0), 20),
            "ceiling": ((1.5, 1.5, 1.5), (-0.6, 2.9, -1.6), 18),
            "door_hw": ((-1.6, 1.5, 2.2), (-2.5, 2.0, 3.1), 28),
            "breaker": ((-2.40, 1.60, -1.95), (-3.05, 1.35, -3.15), 26),
        }
        only = os.environ.get("EPIPHANY_VIEWS")
        for name, (cam, look, lens) in views.items():
            if only and name not in only.split(","):
                continue
            gw.preview_render(f"{prev}_{name}.png", cam, look, lights, lens=lens, size=(960, 640), samples=24)


if __name__ == "__main__":
    main()
