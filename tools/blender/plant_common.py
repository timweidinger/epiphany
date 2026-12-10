"""
Shared helpers for the prologue plant builders (plant_lot.py, plant_interior.py), on top of gw_common.py.

Coordinates are glTF Y-up meters, converted with gw.g2b(). Each space has its own origin; see the builder.
Lettering is real geometry from Liberation Sans (SIL Open Font License 1.1), so signs stay sharp at any distance
and need no texture.
"""

import glob
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import gw_common as gw

_FONTS = {}


def font(bold=True, condensed=False):
    """Liberation Sans (Arial metrics, the usual face on US industrial signs); DejaVu Sans as a fallback."""
    key = (bold, condensed)
    if key in _FONTS:
        return _FONTS[key]
    want = "LiberationSansNarrow" if condensed else "LiberationSans"
    want += "-Bold.ttf" if bold else "-Regular.ttf"
    hits = glob.glob("/nix/store/*liberation-fonts*/share/fonts/truetype/" + want)
    if not hits:
        hits = glob.glob("/nix/store/*dejavu-fonts*/share/fonts/truetype/" + ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"))
    _FONTS[key] = bpy.data.fonts.load(sorted(hits)[0], check_existing=True)
    return _FONTS[key]


def text_object(name, text, size, mat, origin, u_dir, v_dir, depth=0.0, align="CENTER", bold=True, condensed=False,
                parent=None, line_gap=1.25, max_width=None):
    """
    Lettering as a mesh object lying in the plane spanned by glTF unit vectors u_dir (reading direction) and
    v_dir (up). origin is the anchor (glTF): the baseline of the first line, at its left, center or right per
    align. depth extrudes toward u_dir x v_dir (the reader's side). max_width squeezes the line to fit.
    """
    cu = bpy.data.curves.new(name + "_curve", "FONT")
    cu.body = text
    cu.font = font(bold, condensed)
    cu.size = size
    cu.align_x = align
    cu.space_line = line_gap
    cu.extrude = depth * 0.5
    cu.offset = 0.0
    tmp = bpy.data.objects.new(name + "_tmp", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    if max_width and len(co):
        w = co[:, 0].max() - co[:, 0].min()
        if w > max_width:
            co[:, 0] *= max_width / w
    # Text space: x reading, y up, z toward the reader (extrude centered on z = 0; push it in front of the plane).
    co[:, 2] += depth * 0.5
    u, v = Vector(gw.g2b(*u_dir)).normalized(), Vector(gw.g2b(*v_dir)).normalized()
    n = u.cross(v).normalized()
    basis = np.array([u, v, n], dtype=np.float32)
    co = co @ basis + np.array(gw.g2b(*origin), dtype=np.float32)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    me.materials.clear()
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    return gw.link(obj, parent)


# ---------------------------------------------------------------------------
# Vertex colors
# ---------------------------------------------------------------------------
def lin(srgb):
    return tuple(float(x) for x in gw.srgb_to_lin(np.asarray(srgb, dtype=np.float32)))


def hexc(h):
    h = h.lstrip("#")
    return lin([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def world_verts(obj):
    """Vertex positions of a mesh object in glTF world coordinates (V,3)."""
    bpy.context.view_layer.update()
    me = obj.data
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    m = np.array(obj.matrix_world, dtype=np.float32)
    w = co @ m[:3, :3].T + m[:3, 3]
    return np.stack([w[:, 0], w[:, 2], -w[:, 1]], axis=1)


def tint(obj, color, grime=None, seed=0, jitter=0.0):
    """
    Per-vertex color: a linear RGB color (or an (V,3) array), times grime(pos_gltf (V,3)) -> (V,) or (V,3),
    times a small random per-object value jitter. Paint and concrete materials multiply their texture by it.
    """
    p = world_verts(obj)
    c = np.broadcast_to(np.asarray(color, dtype=np.float32), (len(p), 3)).copy()
    if grime is not None:
        g = np.asarray(grime(p), dtype=np.float32)
        c *= g[:, None] if g.ndim == 1 else g
    if jitter:
        c *= 1.0 + jitter * (np.random.default_rng(seed).random() * 2.0 - 1.0)
    gw.set_vertex_colors(obj.data, np.clip(c, 0.0, 1.0))
    return obj


def ground_dirt(p, height=0.6, strength=0.35, seed=3, scale=0.35):
    """Splash and dirt that fade up from the ground, broken up along the wall. Returns a multiplier (V,)."""
    n = np.sin(p[:, 0] * 1.7 + seed) * 0.5 + np.sin(p[:, 0] * 0.43 + p[:, 2] * 0.31 + seed * 2.1) * 0.5
    h = np.clip(1.0 - p[:, 1] / (height * (1.0 + scale * n)), 0.0, 1.0)
    return 1.0 - strength * h ** 1.5


# ---------------------------------------------------------------------------
# Mesh building
# ---------------------------------------------------------------------------
def bm_obj(name, build, mats, parent=None, smooth_angle=35.0):
    """Run build(bm) on a fresh new_bm() bmesh and return the finished object (glTF world coordinates)."""
    bm = gw.new_bm()
    build(bm)
    return gw.obj_from_bm(name, bm, mats, parent=parent, smooth_angle=smooth_angle)


def center_origins(names):
    """Move each named object's origin to its bounding-box center, keeping the mesh and its children where they are.
    bm_obj bakes vertices in world coordinates, so without this an interaction node reports the space origin."""
    for name in names:
        obj = bpy.data.objects[name]
        assert obj.data.users == 1, f"{name} shares mesh data"
        c = sum((Vector(p) for p in obj.bound_box), Vector()) / 8.0
        kids = [(k, k.matrix_world.copy()) for k in obj.children]
        obj.data.transform(Matrix.Translation(-c))
        obj.matrix_world = obj.matrix_world @ Matrix.Translation(c)
        bpy.context.view_layer.update()
        for k, mw in kids:
            k.matrix_world = mw


def bm_quad(bm, a, b, c, d, mat=0, uv_scale=1.0, keep=True):
    """One quad from four glTF points (counterclockwise seen from its front). UVs are planar, in meters."""
    vs = [bm.verts.new(gw.g2b(*p)) for p in (a, b, c, d)]
    f = bm.faces.new(vs)
    f.material_index = mat
    uv = bm.loops.layers.uv.verify()
    o = Vector(gw.g2b(*a))
    eu = (Vector(gw.g2b(*b)) - o).normalized()
    ev = (Vector(gw.g2b(*d)) - o)
    ev = (ev - eu * ev.dot(eu)).normalized()
    for lp in f.loops:
        r = lp.vert.co - o
        lp[uv].uv = (r.dot(eu) * uv_scale, r.dot(ev) * uv_scale)
    if keep:
        gw.keep_winding(bm, [f])
    return f


def bm_strip_on_ground(bm, p0, p1, width, y, mat=0, uv_len=1.0):
    """Flat painted strip on the ground from p0 to p1 (glTF x, z), width meters, at height y. UV u runs 0..1
    across the width, v along the length in units of uv_len meters."""
    d = np.array([p1[0] - p0[0], p1[1] - p0[1]], dtype=np.float64)
    L = float(np.hypot(*d))
    t = d / L
    nrm = np.array([-t[1], t[0]]) * width * 0.5
    a = (p0[0] - nrm[0], y, p0[1] - nrm[1])
    b = (p0[0] + nrm[0], y, p0[1] + nrm[1])
    c = (p1[0] + nrm[0], y, p1[1] + nrm[1])
    e = (p1[0] - nrm[0], y, p1[1] - nrm[1])
    vs = [bm.verts.new(gw.g2b(*q)) for q in (a, b, c, e)]
    f = bm.faces.new(vs)
    # Face up (glTF +y): flip if the winding came out facing down.
    f.normal_update()
    if f.normal.z < 0:
        f.normal_flip()
    f.material_index = mat
    uv = bm.loops.layers.uv.verify()
    for lp in f.loops:
        q = lp.vert.co
        rel = np.array([q.x - p0[0], -q.y - p0[1]])
        lp[uv].uv = (float(np.dot(rel, nrm) / (width * width * 0.5) * 0.5 + 0.5), float(np.dot(rel, t) / uv_len))
    gw.keep_winding(bm, [f])
    return f


def yaw_matrix(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Z")


def place_copy(src, name, loc, yaw_deg=0.0, parent=None, linked=True):
    """A copy of src at glTF loc turned by yaw_deg about +y (glTF). Linked copies share mesh data (one GLB mesh)."""
    o = src.copy()
    if not linked:
        o.data = src.data.copy()
    o.name = name
    o.matrix_world = Matrix.Translation(gw.g2b(*loc)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    return gw.link(o, parent)


def marker(name, loc, yaw_deg=0.0, parent=None, extras=None):
    """An Empty the game looks up by name: position (glTF) and facing (yaw about +y; 0 faces glTF -z)."""
    e = gw.empty(name, loc, parent)
    e.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    for k, v in (extras or {}).items():
        e[k] = v
    return e


# ---------------------------------------------------------------------------
# Procedural images
# ---------------------------------------------------------------------------
def chipped_mask(size, seed, coverage=0.82, cells=22):
    """Worn paint mask (H, W) in [0, 1]: mostly 1, with chips and rubbed-through areas at 0. Tiles."""
    a = gw.fbm((size, size), cells, seed, 5, periodic=True)
    b = gw.fbm((size, size), cells * 6, seed + 5, 3, periodic=True)
    v = a * 0.7 + b * 0.3
    thr = np.quantile(v, 1.0 - coverage)
    return np.clip((v - thr) * 14.0 + 0.5, 0.0, 1.0)


def cmu_images(size, block_w=0.4064, block_h=0.2032, tile_m=1.6256, seed=11):
    """
    Painted concrete masonry: (color, orm, normal) for one tile of tile_m meters square, running bond,
    10 mm tooled concave joints. Colors are a neutral light gray for vertex colors to tint.
    """
    px = size / tile_m
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / px
    row = np.floor(yy / block_h)
    xo = xx + (row % 2) * block_w * 0.5
    fx = np.mod(xo, block_w)
    fy = np.mod(yy, block_h)
    jw = 0.0095
    dj = np.minimum(np.minimum(fx, block_w - fx), np.minimum(fy, block_h - fy))
    joint = np.clip(1.0 - dj / jw, 0.0, 1.0)
    height = -0.004 * np.sin(np.clip(joint, 0, 1) * math.pi * 0.5) ** 2
    pores = gw.fbm((size, size), 160, seed, 3, periodic=True)
    height += (pores - 0.5) * 0.0011
    blockid = (np.floor(xo / block_w) * 7.3 + row * 3.1) % 1.0
    tone = 0.93 + 0.05 * np.sin(blockid * 40.0)
    n_lo = gw.fbm((size, size), 6, seed + 2, 4, periodic=True)
    col = np.stack([tone] * 3, -1) * (0.92 + 0.08 * n_lo[:, :, None])
    col *= 1.0 - 0.18 * joint[:, :, None]
    col = col * np.array([0.82, 0.82, 0.80], dtype=np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0 - 0.35 * joint
    orm[:, :, 1] = np.clip(0.80 + 0.12 * (pores - 0.5) + 0.08 * joint, 0, 1)
    orm[:, :, 2] = 0.0
    nrm = gw.height_to_normal(height / tile_m, 1.0)
    return col.astype(np.float32), orm, nrm


def rpanel_profile(pitch=0.3048, rib_h=0.032, top=0.032, base=0.090):
    """One pitch of trapezoidal R-panel siding as (a along the wall, b out of the wall) points."""
    a0 = (pitch - base) * 0.5
    return [(0.0, 0.0), (a0, 0.0), (a0 + (base - top) * 0.5, rib_h), (a0 + (base + top) * 0.5, rib_h),
            (a0 + base, 0.0), (pitch, 0.0)]
