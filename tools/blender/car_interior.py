#!/usr/bin/env python3
"""
Cabin of the Act 1 sedan (Blender 5.2): dashboard and gauges, steering wheel, column and ignition with the key,
console and shifter, pedals, seats and belts, carpet and mats, headliner, pillar trims, parcel shelf, and the
inner trim panel of each door.

garage_car.py calls build_interior(parent) once and build_door_trim(pivot, side, door) for each door, both while
the doors are closed. Standalone run (preview only, nothing is exported):

    blender --background --python tools/blender/car_interior.py

Coordinates are car-local glTF meters from car_frame.py (driver at -x, nose at -z).
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_body  # noqa: E402
import car_frame as cf  # noqa: E402
import gw_common as gw  # noqa: E402

INTERIOR_NODES = [
    "car_interior", "car_dashboard", "car_instrument_cluster", "car_cluster_lens", "car_center_stack", "car_glove_box",
    "car_steering_column", "steering_wheel", "car_ignition", "car_key", "car_pedals", "car_console", "car_shifter",
    "car_parking_brake", "car_seat_driver", "car_seat_passenger", "car_seat_rear", "car_seat_belts", "car_carpet",
    "car_floor_mats", "car_headliner", "car_sun_visors", "car_rearview_mirror", "car_pillar_trims", "car_parcel_shelf",
    "car_gauge_tach_needle", "car_gauge_speed_needle", "car_gauge_fuel_needle", "car_gauge_temp_needle",
    "car_door_handle_inner_fl", "car_door_handle_inner_fr", "car_door_handle_inner_rl", "car_door_handle_inner_rr",
]

# The steering column rises toward the driver; the wheel's top leans toward the windshield (column at this angle
# above horizontal).
COLUMN_DIR = (0.0, math.sin(math.radians(cf.STEERING_TILT_DEG)), math.cos(math.radians(cf.STEERING_TILT_DEG)))
# Axis of the lock cylinder, pointing out of the lock toward the key head (the lock faces the driver's right knee).
KEY_DIR = tuple(Vector((0.55, 0.12, 0.83)).normalized())

_MATS = {}


# ---------------------------------------------------------------------------
# Geometry helpers (glTF coords in)
# ---------------------------------------------------------------------------
def V(p):
    return Vector(gw.g2b(*p))


def frame_from(z_dir, up_hint=(0.0, 1.0, 0.0)):
    """3x3 glTF rotation whose columns are (x, y, z) with z along z_dir and y as close to up_hint as possible."""
    z = Vector(z_dir).normalized()
    u = Vector(up_hint)
    y = (u - z * u.dot(z))
    if y.length < 1e-6:
        y = Vector((1.0, 0.0, 0.0)) - z * z.x
    y.normalize()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def rot_x(deg):
    return Matrix.Rotation(math.radians(deg), 3, "X")


def rot_y(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Y")


def rot_z(deg):
    return Matrix.Rotation(math.radians(deg), 3, "Z")


def _axis_samples(h, r, m, band):
    inner = max(h - r, 0.0)
    band_pts = [inner + r * math.tan(math.radians(45.0 * k / band)) for k in range(band + 1)]
    flat = [-inner + 2 * inner * i / m for i in range(m + 1)] if inner > 1e-6 else [0.0]
    neg = [-p for p in reversed(band_pts)]
    return neg[:-1] + flat + band_pts[1:]


def rbox(bm, center, half, r, mat=0, rot=None, flat=(1, 1, 1), band=2, disp=None, uv_scale=1.0):
    """
    Rounded box (quads), glTF center and half extents, edge radius r. flat: subdivisions of the flat part per axis.
    disp(p, n) returns an offset in meters along the surface normal n for local point p (crowns, seams).
    """
    half = [max(h, 1e-4) for h in half]
    r = min(r, *half)
    samples = [_axis_samples(half[k], r, flat[k], band) for k in range(3)]
    rot = rot or Matrix.Identity(3)
    c = Vector(center)
    uv = bm.loops.layers.uv.verify()
    made = []
    faces = []
    for a in range(3):
        b, cc = (a + 1) % 3, (a + 2) % 3
        for s in (1.0, -1.0):
            grid = []
            for vj in samples[cc]:
                row = []
                for vi in samples[b]:
                    sv = [0.0, 0.0, 0.0]
                    sv[a], sv[b], sv[cc] = s * half[a], vi, vj
                    sv = Vector(sv)
                    inner = Vector([max(-(half[k] - r), min(half[k] - r, sv[k])) for k in range(3)])
                    d = sv - inner
                    n = d.normalized() if d.length > 1e-9 else Vector([1.0 if k == a else 0.0 for k in range(3)]) * s
                    p = inner + n * r
                    if disp is not None:
                        p = p + n * disp(tuple(p), tuple(n))
                    w = c + rot @ p
                    vert = bm.verts.new(V(tuple(w)))
                    row.append((vert, p, n))
                grid.append(row)
            for j in range(len(grid) - 1):
                for i in range(len(grid[0]) - 1):
                    q = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
                    if s < 0:
                        q = q[::-1]
                    try:
                        f = bm.faces.new([e[0] for e in q])
                    except ValueError:
                        continue
                    f.material_index = mat
                    f.smooth = True
                    ax = max(range(3), key=lambda k: abs(sum(e[2][k] for e in q)))
                    o1, o2 = [k for k in range(3) if k != ax]
                    for lp, e in zip(f.loops, q):
                        lp[uv].uv = (e[1][o1] * uv_scale, e[1][o2] * uv_scale)
                    faces.append(f)
            made.extend(e[0] for row in grid for e in row)
    bmesh.ops.remove_doubles(bm, verts=[v for v in made if v.is_valid], dist=1e-6)
    return faces


def beam(bm, p0, p1, half_w, half_t, r, mat=0, up_hint=(0.0, 1.0, 0.0), flat=(1, 1, 2), uv_scale=1.0):
    """Rounded bar from p0 to p1; half_w across (local x), half_t along up_hint (local y)."""
    a, b = Vector(p0), Vector(p1)
    rot = frame_from(b - a, up_hint)
    return rbox(bm, tuple((a + b) * 0.5), (half_w, half_t, (b - a).length / 2), r, mat, rot, flat=flat, uv_scale=uv_scale)


def loft(bm, sections, mat=0, closed=True, cap=True, uv_scale=1.0):
    """Quads between consecutive glTF point loops (all the same length); closed loops capped at both ends."""
    uv = bm.loops.layers.uv.verify()
    rings = [[bm.verts.new(V(p)) for p in sec] for sec in sections]
    n = len(sections[0])
    along = [0.0]
    for s0, s1 in zip(sections[:-1], sections[1:]):
        along.append(along[-1] + (Vector(s1[0]) - Vector(s0[0])).length)
    faces = []
    for k in range(len(rings) - 1):
        around = [0.0]
        for i in range(n if closed else n - 1):
            around.append(around[-1] + (Vector(sections[k][(i + 1) % n]) - Vector(sections[k][i])).length)
        for i in range(n if closed else n - 1):
            i1 = (i + 1) % n
            f = bm.faces.new((rings[k][i], rings[k][i1], rings[k + 1][i1], rings[k + 1][i]))
            f.material_index = mat
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, ((around[i], along[k]), (around[i + 1], along[k]), (around[i + 1], along[k + 1]), (around[i], along[k + 1]))):
                lp[uv].uv = (uu * uv_scale, vv * uv_scale)
            faces.append(f)
    if closed and cap:
        for ring, flip in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(ring[::-1] if flip else ring)
            f.material_index = mat
            faces.append(f)
    return faces


def sheet(bm, fn, nu, nv, mat=0, uv_scale=1.0, toward=None):
    """Open grid surface fn(u, v) -> glTF point, u and v in [0, 1]; faces oriented to look at the glTF point 'toward'."""
    uv = bm.loops.layers.uv.verify()
    pts = [[fn(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
    verts = [[bm.verts.new(V(p)) for p in row] for row in pts]
    du = [[0.0] + list(np.cumsum([(Vector(row[i + 1]) - Vector(row[i])).length for i in range(nu)])) for row in pts]
    dv = [[0.0] + list(np.cumsum([(Vector(pts[j + 1][i]) - Vector(pts[j][i])).length for j in range(nv)])) for i in range(nu + 1)]
    faces = []
    for j in range(nv):
        for i in range(nu):
            idx = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            f = bm.faces.new([verts[jj][ii] for ii, jj in idx])
            f.material_index = mat
            f.smooth = True
            for lp, (ii, jj) in zip(f.loops, idx):
                lp[uv].uv = (du[jj][ii] * uv_scale, dv[ii][jj] * uv_scale)
            faces.append(f)
    if toward is not None:
        orient(bm, faces, toward)
    gw.keep_winding(bm, faces)
    return faces


def orient(bm, faces, toward):
    t = V(toward)
    for f in faces:
        f.normal_update()
        if f.normal.dot(t - f.calc_center_median()) < 0:
            f.normal_flip()


def xform(bm, rot, trans=(0.0, 0.0, 0.0)):
    """Apply a glTF-space rotation and translation to every vertex of bm."""
    C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
    Mb = C @ rot @ C.transposed()
    t = V(trans)
    for v in bm.verts:
        v.co = Mb @ v.co + t


def text_mesh(bm, s, size, origin, u_dir, v_dir, mat, align="CENTER", lift=0.0004):
    """Flat lettering from Blender's built-in font, laid on the plane (u_dir, v_dir) at origin (glTF)."""
    cu = bpy.data.curves.new("_txt", type="FONT")
    cu.body = s
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.resolution_u = 3
    ob = bpy.data.objects.new("_txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    oe = ob.evaluated_get(dg)
    me = oe.to_mesh()
    o, u, v = Vector(origin), Vector(u_dir).normalized(), Vector(v_dir).normalized()
    n = u.cross(v).normalized()
    vs = [bm.verts.new(V(tuple(o + u * p.co.x + v * p.co.y + n * lift))) for p in me.vertices]
    faces = []
    for poly in me.polygons:
        try:
            f = bm.faces.new([vs[i] for i in poly.vertices])
        except ValueError:
            continue
        f.material_index = mat
        faces.append(f)
    oe.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    gw.keep_winding(bm, faces)
    return faces


def flat_poly(bm, pts, mat, toward=None):
    f = bm.faces.new([bm.verts.new(V(p)) for p in pts])
    f.material_index = mat
    if toward is not None:
        orient(bm, [f], toward)
    gw.keep_winding(bm, [f])
    return f


# ---------------------------------------------------------------------------
# Objects: parenting in car-local coordinates
# ---------------------------------------------------------------------------
def _car_root(obj):
    while obj.parent is not None:
        obj = obj.parent
    return obj


def _local_offset(parent):
    """Position of 'parent' in car-local glTF coords (the car frame is its topmost ancestor)."""
    bpy.context.view_layer.update()
    root = _car_root(parent)
    m = root.matrix_world.inverted() @ parent.matrix_world
    t = m.translation
    return (t.x, t.z, -t.y)


def finish(name, bm, mats, parent, origin=(0.0, 0.0, 0.0), smooth_angle=50.0, colors=None):
    """bm holds car-local glTF geometry; the object's origin sits at car-local 'origin', parented to 'parent'."""
    off = _local_offset(parent)
    shift = V(tuple(-(origin[k]) for k in range(3)))
    for v in bm.verts:
        v.co = v.co + shift
    obj = gw.obj_from_bm(name, bm, mats, parent=parent, loc_gltf=tuple(origin[k] - off[k] for k in range(3)),
                         smooth_angle=smooth_angle)
    if colors is not None:
        co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        g = np.stack([co[:, 0] + origin[0], co[:, 2] + origin[1], -co[:, 1] + origin[2]], axis=1)
        gw.set_vertex_colors(obj.data, colors(g))
    return obj


def group(name, parent, origin=(0.0, 0.0, 0.0)):
    off = _local_offset(parent)
    return gw.empty(name, tuple(origin[k] - off[k] for k in range(3)), parent)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def _ph_maps(asset, size):
    col = gw.load_np(gw.ph_tex(asset, "diff", "2k"), size, "sRGB")
    nrm = gw.load_np(gw.ph_tex(asset, "nor_gl", "2k"), size, "Non-Color")
    arm = gw.load_np(gw.ph_tex(asset, "arm", "2k"), max(512, size // 2), "Non-Color")
    return col, nrm, arm


def _gray_tint(col, tint, gain=1.0):
    lum = (col[:, :, 0] * 0.3 + col[:, :, 1] * 0.59 + col[:, :, 2] * 0.11)
    lum = lum / max(float(lum.mean()), 1e-3)
    return np.clip(lum[:, :, None] * np.asarray(tint, dtype=np.float32) * gain, 0, 1)


def _grain_maps(size, seed, base, rough, cells=260, depth=0.00025):
    """Molded plastic: fine leather-like stipple grain with a faint mottle."""
    hi = gw.fbm((size, size), cells, seed, 2, periodic=True)
    mid = gw.fbm((size, size), 40, seed + 5, 3, periodic=True)
    col = np.asarray(base, dtype=np.float32) * (0.96 + 0.06 * mid[:, :, None])
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(rough + 0.10 * (hi - 0.5) + 0.05 * (mid - 0.5), 0.05, 1)
    orm[:, :, 2] = 0.0
    nrm = gw.height_to_normal(hi * depth, 1.0)
    return col, nrm, orm


def _mat_from(name, col, nrm, orm, vertex_color=False, normal_strength=1.0, **kw):
    return gw.pbr_material(name, color=gw.np_image(name + "_color", col), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm, "Non-Color"), vertex_color=vertex_color,
                           normal_strength=normal_strength, **kw)


def materials():
    if _MATS and all(m.name in bpy.data.materials for m in _MATS.values()):
        return _MATS
    _MATS.clear()
    m = _MATS
    # Seat and door insert cloth: Poly Haven woven wool scan, re-toned to the gray-blue of 1990s sedan cloth
    col, nrm, arm = _ph_maps("poly_wool_herringbone", 1024)
    m["fabric"] = _mat_from("gw_int_fabric", _gray_tint(col, gw.srgb_to_lin((0.47, 0.48, 0.51))), nrm, arm,
                            vertex_color=True, normal_strength=0.9)
    # Carpet and mats: Poly Haven dirty carpet scan, charcoal
    col, nrm, arm = _ph_maps("dirty_carpet", 1024)
    m["carpet"] = _mat_from("gw_int_carpet", _gray_tint(col, gw.srgb_to_lin((0.20, 0.20, 0.21))), nrm, arm)
    m["mat"] = _mat_from("gw_int_floor_mat", _gray_tint(col, gw.srgb_to_lin((0.17, 0.165, 0.16)), 1.0), nrm, arm,
                         normal_strength=1.3)
    # Molded plastics
    c, n, o = _grain_maps(512, 31, gw.srgb_to_lin((0.30, 0.305, 0.315)), 0.66)
    m["plastic"] = _mat_from("gw_int_plastic", c, n, o)
    c2, n2, o2 = _grain_maps(512, 33, gw.srgb_to_lin((0.40, 0.40, 0.41)), 0.66)  # the lower fascia, a light gray
    m["plastic_dash"] = _mat_from("gw_int_plastic_dash", c2, n2, o2, vertex_color=True)
    # The upper dash pad is a darker, coarser, matte skin so it does not mirror in the windshield
    c, n, o = _grain_maps(512, 43, gw.srgb_to_lin((0.085, 0.085, 0.09)), 0.82, cells=200, depth=0.00035)
    m["plastic_pad"] = _mat_from("gw_int_dash_pad", c, n, o, vertex_color=True)
    c, n, o = _grain_maps(512, 37, gw.srgb_to_lin((0.62, 0.61, 0.58)), 0.62)
    m["plastic_light"] = _mat_from("gw_int_plastic_light", c, n, o)
    # Matte-vinyl A-pillar interior trim: fine leather-pebble matte charcoal-slate matching upper cabin dash pad
    c, n, o = _grain_maps(512, 39, gw.srgb_to_lin((0.155, 0.155, 0.160)), 0.80, cells=220, depth=0.00032)
    m["pillar_vinyl"] = _mat_from("gw_int_pillar_vinyl", c, n, o, normal_strength=0.95)
    c, n, o = _grain_maps(512, 41, gw.srgb_to_lin((0.07, 0.07, 0.075)), 0.55, cells=300)
    m["plastic_black"] = _mat_from("gw_int_plastic_black", c, n, o)
    # Wheel rim where the hands rest at 10 and 2: the grain polished flat, a little lighter and glossier
    c, n, o = _grain_maps(256, 47, gw.srgb_to_lin((0.075, 0.074, 0.076)), 0.34, cells=300, depth=0.0001)
    m["rim_worn"] = _mat_from("gw_int_wheel_rim_worn", c, n, o)
    # Headliner: foam-backed knit, warm light gray
    hi = gw.fbm((512, 512), 220, 51, 2, periodic=True)
    lo = gw.fbm((512, 512), 6, 52, 3, periodic=True)
    col = gw.srgb_to_lin(np.array([0.70, 0.68, 0.64], dtype=np.float32)) * (0.93 + 0.06 * hi[:, :, None] + 0.04 * lo[:, :, None])
    orm = np.ones((512, 512, 3), dtype=np.float32)
    orm[:, :, 1] = 0.92
    orm[:, :, 2] = 0.0
    m["headliner"] = _mat_from("gw_int_headliner", col, gw.height_to_normal(hi * 0.0004, 1.0), orm)
    # Sun visors: a vinyl-faced board a shade darker and smoother than the headliner around it
    m["visor"] = _mat_from("gw_int_visor", col * 0.78, gw.height_to_normal(hi * 0.00015, 1.0), orm * np.array([1.0, 0.75, 1.0], dtype=np.float32))
    # Rubber
    c, n, o = _grain_maps(256, 61, gw.srgb_to_lin((0.045, 0.045, 0.045)), 0.85, cells=120)
    m["rubber"] = _mat_from("gw_int_rubber", c, n, o)
    # Seat belt webbing: tight twill, fine stripes along the belt
    yy = np.arange(256, dtype=np.float32)[:, None] * np.ones((1, 256), dtype=np.float32)
    xx = yy.T
    tw = 0.5 + 0.5 * np.sin((xx * 0.7 + yy * 0.7) * 2 * math.pi / 6.0)
    col = np.ones((256, 256, 3), dtype=np.float32) * gw.srgb_to_lin(np.array([0.13, 0.13, 0.135]))[None, None, :] * (0.85 + 0.25 * tw[:, :, None])
    orm = np.ones((256, 256, 3), dtype=np.float32)
    orm[:, :, 1] = 0.62 + 0.15 * tw
    orm[:, :, 2] = 0.0
    m["webbing"] = _mat_from("gw_int_webbing", col, gw.height_to_normal(tw * 0.00012, 1.0), orm)
    # Metals and printed parts
    m["chrome"] = gw.pbr_material("gw_int_chrome", base=(0.86, 0.86, 0.87), roughness=0.16, metallic=1.0)
    m["steel"] = gw.pbr_material("gw_int_steel", base=(0.62, 0.62, 0.63), roughness=0.32, metallic=1.0)
    m["brass"] = gw.pbr_material("gw_int_brass", base=(0.80, 0.62, 0.32), roughness=0.30, metallic=1.0)
    m["mirror"] = gw.pbr_material("gw_int_mirror", base=(0.92, 0.92, 0.92), roughness=0.02, metallic=1.0)
    m["gauge_face"] = gw.pbr_material("gw_int_gauge_face", base=(0.012, 0.012, 0.014), roughness=0.55)
    # Gauge print and needles are backlit; CLUSTER_LIGHT names them so a scene can switch the light (the garage
    # turns it off: the ignition is off there)
    m["print"] = gw.pbr_material("gw_int_gauge_print", base=(0.82, 0.82, 0.80), roughness=0.5, emission=(1.0, 0.45, 0.10),
                                 emission_strength=0.8)
    m["print_red"] = gw.pbr_material("gw_int_gauge_print_red", base=(0.62, 0.05, 0.03), roughness=0.5)
    m["needle"] = gw.pbr_material("gw_int_gauge_needle", base=(0.80, 0.18, 0.04), roughness=0.4, emission=(1.0, 0.22, 0.04),
                                  emission_strength=1.2)
    for key, col in (("green", (0.012, 0.035, 0.016)), ("red", (0.05, 0.010, 0.008)), ("amber", (0.05, 0.028, 0.006))):
        m["telltale_" + key] = gw.pbr_material("gw_int_telltale_" + key, base=col, roughness=0.3)  # unlit, behind smoked film
    m["lens"] = gw.pbr_material("gw_int_cluster_lens", base=(1.0, 1.0, 1.0), roughness=0.03, transmission=1.0, ior=1.49)
    m["lcd"] = gw.pbr_material("gw_int_radio_display", base=(0.02, 0.025, 0.02), roughness=0.08)
    m["red"] = gw.pbr_material("gw_int_button_red", base=(0.55, 0.04, 0.03), roughness=0.4)
    m["blue"] = gw.pbr_material("gw_int_print_blue", base=(0.05, 0.16, 0.55), roughness=0.5)
    m["dome"] = gw.pbr_material("gw_int_dome_lens", base=(0.85, 0.84, 0.80), roughness=0.35, transmission=0.6)
    return m


def mat_list(*keys):
    ms = materials()
    return [ms[k] for k in keys]


# ---------------------------------------------------------------------------
# Wear colors
# ---------------------------------------------------------------------------
def _hash_noise(g, freq, seed):
    return 0.5 + 0.25 * (np.sin(g[:, 0] * freq * 1.7 + seed) * np.sin(g[:, 2] * freq * 2.3 + seed * 1.3)
                         + np.sin(g[:, 1] * freq * 3.1 + seed * 0.7) * np.sin((g[:, 0] + g[:, 2]) * freq * 1.1))


def seat_colors(driver_x=None):
    def fn(g):
        base = 0.96 + 0.08 * _hash_noise(g, 9.0, 1.0)
        c = np.repeat(base[:, None], 3, axis=1)
        if driver_x is not None:
            # Fifteen years of sliding in: the outboard bolster of the driver's cushion and back is rubbed lighter
            w = np.clip((-(g[:, 0] - driver_x) - 0.15) / 0.07, 0, 1) * np.clip((g[:, 1] - 0.42) / 0.08, 0, 1)
            w *= 0.7 + 0.6 * _hash_noise(g, 30.0, 3.0)
            c = c * (1 + 0.30 * w[:, None]) + np.array([0.02, 0.02, 0.01]) * w[:, None]
        return np.clip(c, 0, 1)
    return fn


def dash_colors(g):
    # Sun-faded top pad: lighter and blotchy where it faces the windshield
    top = np.clip((g[:, 1] - 0.93) / 0.04, 0, 1)
    n = _hash_noise(g, 14.0, 5.0)
    f = 1.0 + top * (0.18 + 0.16 * n)
    return np.clip(np.stack([f * 1.0, f * 0.995, f * 0.98], axis=1), 0, 1)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
DASH_HALF = 0.70


def _dash_profile(x):
    """Closed (z, y) profile of the dash at x; the driver's side has a knee bolster, the center meets the stack."""
    d = abs(x - cf.DRIVER_X)
    knee = 0.04 if d < 0.24 else 0.0
    edge = max(0.0, (abs(x) - 0.60) / 0.10)  # the ends taper into the door gap
    f = 0.06 * edge
    pts = [
        (-0.945, 0.925), (-0.86, 0.944), (-0.74, 0.962), (-0.64, cf.DASH_TOP_Y), (-0.585, 0.972),
        (-0.552 - f, 0.958), (-0.536 - f, 0.935), (-0.528 - f, 0.90), (-0.524 - f, 0.80), (-0.522 - f, 0.70),
        (-0.528 - f + knee * 0.2, 0.60), (-0.545 - f + knee, 0.54 - knee * 0.5), (-0.60 - f, 0.505),
        (-0.72, 0.49), (-0.84, 0.50), (-0.935, 0.55), (-0.955, 0.75),
    ]
    # In front of the driver the face is recessed: a pocket for the gauges and a lower face set back so the
    # column and its shroud stand out from the dash
    rec = max(0.0, min(1.0, (0.26 - d) / 0.10)) ** 2 * (3 - 2 * max(0.0, min(1.0, (0.26 - d) / 0.10)))
    push = {6: 0.17, 7: 0.17, 8: 0.11, 9: 0.11, 10: 0.11, 11: 0.08, 12: 0.04}
    pts = [(z - push.get(i, 0.0) * rec, y) for i, (z, y) in enumerate(pts)]
    # The ends shrink toward the top pad, clearing the door hinge pillars and kick panels
    shrink = 1.0 - 0.5 * min(1.0, edge)
    return [(x, cf.DASH_TOP_Y - (cf.DASH_TOP_Y - y) * shrink, z) for z, y in pts]


def build_dashboard(parent):
    mats = mat_list("plastic_dash", "plastic", "plastic_black", "chrome", "plastic_pad")
    bm = gw.new_bm()
    xs = sorted(set(list(np.linspace(-DASH_HALF, DASH_HALF, 29)) + [cf.DRIVER_X + s * d for s in (-1, 1) for d in (0.16, 0.19, 0.22, 0.25)]))
    loft(bm, [_dash_profile(x) for x in xs], mat=0, uv_scale=1.0)
    for f in bm.faces:  # two-tone: the top pad above the fascia's upper edge is the dark matte skin
        if f.calc_center_median().z > 0.935:
            f.material_index = 4
    # Defroster outlet across the top pad: a recessed black duct mouth with fore-aft vanes
    rbox(bm, (0.0, 0.947, -0.83), (0.52, 0.003, 0.016), 0.003, mat=2, rot=rot_x(-8))
    for k in range(53):
        x = -0.505 + k * (1.01 / 52)
        if abs(x) > 0.012:
            rbox(bm, (x, 0.9495, -0.83), (0.0012, 0.0022, 0.0145), 0.0006, mat=4, rot=rot_x(-8))
    # Speaker grilles at the dash ends: a black plate with slots
    for sx in (-1, 1):
        rbox(bm, (sx * 0.56, 0.968, -0.70), (0.055, 0.003, 0.038), 0.004, mat=2, rot=rot_x(-6))
        for k in range(9):
            rbox(bm, (sx * 0.56, 0.9702, -0.70 - 0.028 + k * 0.007), (0.046, 0.0012, 0.0014), 0.0005, mat=4, rot=rot_x(-6))
    # Side vents at the dash ends, facing the windows' occupants
    for sx in (-1, 1):
        c = (sx * 0.615, 0.86, -0.528)
        rbox(bm, c, (0.05, 0.035, 0.012), 0.008, mat=1)
        for k in range(4):
            rbox(bm, (c[0], c[1] - 0.022 + k * 0.0145, c[2] + 0.008), (0.042, 0.0018, 0.008), 0.0015, mat=2, rot=rot_x(12))
    obj = finish("car_dashboard", bm, mats, parent, colors=dash_colors)

    # Cluster hood (visor over the gauges)
    bm = gw.new_bm()
    secs = []
    for x in np.linspace(cf.DRIVER_X - 0.215, cf.DRIVER_X + 0.215, 41):
        t = (x - cf.DRIVER_X) / 0.215
        k = max(0.04, math.sqrt(max(0.0, 1 - t ** 6)))
        prof = [(-0.70, -0.004), (-0.69, 0.043), (-0.64, 0.055), (-0.585, 0.049), (-0.56, 0.025), (-0.575, 0.021),
                (-0.62, 0.043), (-0.66, -0.01)]
        secs.append([(x, cf.DASH_TOP_Y + k * dy, z) for z, dy in prof])
    loft(bm, secs, mat=0)
    finish("car_cluster_hood", bm, [materials()["plastic_pad"]] + mats[1:4], obj, colors=dash_colors)
    build_cluster(obj)
    build_center_stack(obj)
    build_glove_box(obj)
    return obj


CLUSTER_C = (cf.DRIVER_X, 0.885, -0.635)
CLUSTER_N = tuple(Vector((0.0, 0.30, 0.95)).normalized())


def _cluster_axes():
    n = Vector(CLUSTER_N)
    u = Vector((1.0, 0.0, 0.0))
    v = n.cross(u).normalized()
    return u, v, n


CLUSTER_LIGHT = ["gw_int_gauge_print", "gw_int_gauge_needle"]
INNER_HANDLES = {}  # door tag: inside release lever node, its axis and how far it pulls
GAUGES = {}  # gauge key: needle node, sweep and resting reading, written to garage_car.json


def _needle_node(key, c, radius, start_deg, sweep_deg, rest_t, mat, parent):
    """A gauge's needle as its own node. Its parent empty car_gauge_<key> sits at the dial center with local +z out of
    the dial face, so a reading t (0 to 1 across the scale) is needle.rotation.z = -radians(sweep) * t."""
    u, v, n = _cluster_axes()
    off = _local_offset(parent)
    frame = gw.empty(f"car_gauge_{key}", tuple(c[k] - off[k] for k in range(3)), parent)
    cols = [Vector(gw.g2b(*u)), -Vector(gw.g2b(*n)), Vector(gw.g2b(*v))]
    frame.rotation_euler = Matrix([[cols[j][i] for j in range(3)] for i in range(3)]).to_euler()
    a = math.radians(start_deg)
    d, sd = Vector((math.cos(a), math.sin(a), 0.0)), Vector((-math.sin(a), math.cos(a), 0.0))
    lift = Vector((0.0, 0.0, 0.004))
    tip, tail = d * radius * 0.92 + lift, -d * radius * 0.16 + lift
    bm = gw.new_bm()
    flat_poly(bm, [tuple(tail - sd * radius * 0.02), tuple(sd * radius * 0.03 + lift), tuple(tip), tuple(-sd * radius * 0.03 + lift)],
              0, toward=(0.0, 0.0, 1.0))
    needle = gw.obj_from_bm(f"car_gauge_{key}_needle", bm, [mat], parent=frame)
    needle.rotation_euler.y = math.radians(sweep_deg) * rest_t  # glTF local +z is Blender local -y
    GAUGES[key] = {"needle": needle.name, "sweepDeg": sweep_deg, "restT": rest_t}


def _gauge(bm, center, radius, labels, ticks_major, ticks_minor, start_deg, sweep_deg, needle_t, red_from=None,
           mats=None, label_size=None, title=None, title_dy=-0.4, needle=None):
    u, v, n = _cluster_axes()
    c = Vector(center)
    face_mat, print_mat, red_mat, needle_mat, chrome_mat = mats

    def at(rr, ang):
        a = math.radians(ang)
        return c + u * (rr * math.cos(a)) + v * (rr * math.sin(a))

    # Face disc slightly recessed, with a thin chrome ring
    ring = [tuple(at(radius * 1.06, 360 * k / 48)) for k in range(48)]
    flat_poly(bm, ring, face_mat, toward=tuple(c + n))
    loft(bm, [[tuple(at(radius * 1.06, 360 * k / 48) + n * 0.0002) for k in range(48)],
              [tuple(at(radius * 1.10, 360 * k / 48) + n * 0.004) for k in range(48)]], mat=chrome_mat, cap=False)
    total = (ticks_major - 1) * ticks_minor
    for i in range(total + 1):
        t = i / total
        ang = start_deg - sweep_deg * t
        major = i % ticks_minor == 0
        r0 = radius * (0.80 if major else 0.87)
        r1 = radius * 0.97
        w = radius * (0.022 if major else 0.011)
        mat = red_mat if red_from is not None and t >= red_from else print_mat
        d = (at(r1, ang) - at(r0, ang)).normalized()
        s = n.cross(d) * w
        p0, p1 = at(r0, ang) + n * 0.0003, at(r1, ang) + n * 0.0003
        flat_poly(bm, [tuple(p0 - s), tuple(p0 + s), tuple(p1 + s), tuple(p1 - s)], mat, toward=tuple(c + n))
    if red_from is not None:
        for k in range(24):
            t0 = red_from + (1 - red_from) * k / 24
            t1 = red_from + (1 - red_from) * (k + 1) / 24
            a0, a1 = start_deg - sweep_deg * t0, start_deg - sweep_deg * t1
            flat_poly(bm, [tuple(at(radius * 0.97, a0) + n * 0.0002), tuple(at(radius * 0.91, a0) + n * 0.0002),
                           tuple(at(radius * 0.91, a1) + n * 0.0002), tuple(at(radius * 0.97, a1) + n * 0.0002)], red_mat,
                      toward=tuple(c + n))
    ls = label_size or radius * 0.17
    for i, lab in enumerate(labels):
        if not lab:
            continue
        t = i / (len(labels) - 1)
        p = at(radius * 0.62, start_deg - sweep_deg * t)
        text_mesh(bm, lab, ls, tuple(p), tuple(u), tuple(v), print_mat)
    if title:
        text_mesh(bm, title, ls * 0.62, tuple(c + v * (radius * title_dy)), tuple(u), tuple(v), print_mat)
    # Needle (its own node, at its resting reading) and the hub cap over it
    key, parent, mat = needle
    _needle_node(key, tuple(c), radius, start_deg, sweep_deg, needle_t, mat, parent)
    gw.bm_cyl(bm, tuple(c), tuple(c + n * 0.007), radius * 0.075, mat=face_mat, segs=16)


def build_cluster(parent):
    ms = materials()
    nd = lambda key: (key, parent, ms["needle"])  # noqa: E731
    mats = [ms["gauge_face"], ms["print"], ms["print_red"], ms["needle"], ms["chrome"], ms["plastic_black"]]
    bm = gw.new_bm()
    u, v, n = _cluster_axes()
    c = Vector(CLUSTER_C)
    # Backing panel and the surround (a deep black cup the gauges sit in)
    w, h = 0.20, 0.072
    flat_poly(bm, [tuple(c - u * w - v * h - n * 0.002), tuple(c + u * w - v * h - n * 0.002), tuple(c + u * w + v * h - n * 0.002),
                   tuple(c - u * w + v * h - n * 0.002)], 0, toward=tuple(c + n))
    surround = []
    for depth in (0.0, 0.045):
        loop = []
        for k in range(40):
            a = 2 * math.pi * k / 40
            px, py = math.cos(a), math.sin(a)
            e = 6.0
            sx = math.copysign(abs(px) ** (2 / e), px) * (w + depth * 0.25)
            sy = math.copysign(abs(py) ** (2 / e), py) * (h + depth * 0.35)
            loop.append(tuple(c + u * sx + v * sy + n * (depth - 0.002)))
        surround.append(loop)
    faces = loft(bm, surround, mat=5, cap=False)
    orient(bm, faces, tuple(c + n * 0.02))
    gw.keep_winding(bm, faces)
    gm = [0, 1, 2, 3, 4]
    # Tachometer (left), speedometer (center right), fuel and temperature (far right)
    _gauge(bm, tuple(c - u * 0.105), 0.050, ["0", "1", "2", "3", "4", "5", "6", "7", "8"], 9, 2, 225, 270, 0.0,
           red_from=6.5 / 8, mats=gm, title="x1000 r/min", needle=nd("tach"))
    _gauge(bm, tuple(c + u * 0.018), 0.060, ["0", "", "20", "", "40", "", "60", "", "80", "", "100", "", "120"], 13, 2, 225, 270, 0.0,
           mats=gm, title="MPH", label_size=0.0085, needle=nd("speed"))
    _gauge(bm, tuple(c + u * 0.138 + v * 0.028), 0.026, ["E", "", "F"], 3, 2, 150, 120, 0.22, mats=gm, label_size=0.0062, needle=nd("fuel"))
    _gauge(bm, tuple(c + u * 0.138 - v * 0.034), 0.026, ["C", "", "H"], 3, 2, 150, 120, 0.0, mats=gm, label_size=0.0062, needle=nd("temp"))
    # Odometer window under the speedometer: 168204 miles
    oc = c + u * 0.018 - v * 0.040 + n * 0.0005
    flat_poly(bm, [tuple(oc - u * 0.024 - v * 0.0055), tuple(oc + u * 0.024 - v * 0.0055), tuple(oc + u * 0.024 + v * 0.0055),
                   tuple(oc - u * 0.024 + v * 0.0055)], 5, toward=tuple(oc + n))
    text_mesh(bm, "168204", 0.0075, tuple(oc + n * 0.0003), tuple(u), tuple(v), 1)
    # Unlit telltales: turn arrows between the dials, and a column of smoked windows (oil, charge, check engine,
    # brake) right of the small gauges, each showing a dim tint of its color
    lift = n * 0.0004
    for k, (du, dv) in enumerate(((-0.043, 0.046), (0.085, 0.052))):
        sgn = -1 if k == 0 else 1
        a = c + u * du + v * dv + lift
        flat_poly(bm, [tuple(a + u * sgn * 0.007), tuple(a - u * sgn * 0.003 + v * 0.0055), tuple(a - u * sgn * 0.003 - v * 0.0055)],
                  6, toward=tuple(a + n))
        flat_poly(bm, [tuple(a - u * sgn * 0.003 + v * 0.002), tuple(a - u * sgn * 0.009 + v * 0.002), tuple(a - u * sgn * 0.009 - v * 0.002),
                       tuple(a - u * sgn * 0.003 - v * 0.002)], 6, toward=tuple(a + n))
    for k, mat in enumerate((7, 7, 8, 7)):
        a = c + u * 0.183 + v * (0.045 - 0.030 * k) + lift
        flat_poly(bm, [tuple(a - u * 0.0085 - v * 0.0075), tuple(a + u * 0.0085 - v * 0.0075), tuple(a + u * 0.0085 + v * 0.0075),
                       tuple(a - u * 0.0085 + v * 0.0075)], 5, toward=tuple(a + n))
        flat_poly(bm, [tuple(a - u * 0.0045 - v * 0.0035 + lift), tuple(a + u * 0.0045 - v * 0.0035 + lift), tuple(a + u * 0.0045 + v * 0.0035 + lift),
                       tuple(a - u * 0.0045 + v * 0.0035 + lift)], mat, toward=tuple(a + n))
    finish("car_instrument_cluster", bm, [ms["gauge_face"], ms["print"], ms["print_red"], ms["needle"], ms["chrome"],
                                          ms["plastic_black"], ms["telltale_green"], ms["telltale_red"], ms["telltale_amber"]],
           parent, smooth_angle=30.0)
    # Clear lens: a shallow cylinder over the gauges, 2 mm thick
    bm = gw.new_bm()
    secs = []
    for t in np.linspace(-1, 1, 21):
        x = t * (w + 0.008)
        loop = []
        for s in np.linspace(-1, 1, 9):
            y = s * (h + 0.012)
            bulge = 0.018 * (1 - s * s * 0.6) * (1 - t ** 6)
            loop.append(tuple(c + u * x + v * y + n * (0.040 + bulge)))
        loop_in = [tuple(Vector(p) - n * 0.002) for p in reversed(loop)]
        secs.append(loop + loop_in)
    loft(bm, secs, mat=0)
    finish("car_cluster_lens", bm, [ms["lens"]], parent, smooth_angle=60.0)


def build_center_stack(parent):
    ms = materials()
    mats = [ms["plastic"], ms["plastic_black"], ms["chrome"], ms["lcd"], ms["print"], ms["red"], ms["blue"]]
    bm = gw.new_bm()
    # The stack: from the dash face down to the console, sloping back
    secs = []
    for y in np.linspace(0.47, 0.93, 12):
        zf = -0.525 + (0.90 - y) * 0.10
        hw = 0.125 + 0.01 * (y - 0.47)
        secs.append([(-hw, y, zf - 0.20), (hw, y, zf - 0.20), (hw, y, zf - 0.006), (hw - 0.006, y, zf), (-hw + 0.006, y, zf),
                     (-hw, y, zf - 0.006)])
    loft(bm, secs, mat=0)

    def face_at(y):
        return -0.525 + (0.90 - y) * 0.10

    tilt = -math.degrees(math.atan(0.10))
    # Center vents
    for sx in (-1, 1):
        cy = 0.865
        cz = face_at(cy)
        rbox(bm, (sx * 0.058, cy, cz + 0.004), (0.050, 0.032, 0.008), 0.006, mat=1, rot=rot_x(tilt))
        for k in range(4):
            rbox(bm, (sx * 0.058, cy - 0.021 + k * 0.014, cz + 0.010), (0.044, 0.0016, 0.007), 0.0012, mat=1, rot=rot_x(tilt + 14))
    # Radio (single DIN, invented brand) with cassette slot, display, buttons and knobs
    cy = 0.775
    cz = face_at(cy)
    rbox(bm, (0, cy, cz + 0.004), (0.090, 0.027, 0.008), 0.003, mat=1, rot=rot_x(tilt))
    rbox(bm, (0.005, cy + 0.008, cz + 0.0118), (0.032, 0.008, 0.0015), 0.0008, mat=3, rot=rot_x(tilt))
    rbox(bm, (0.005, cy - 0.012, cz + 0.0118), (0.040, 0.0025, 0.0012), 0.0005, mat=1, rot=rot_x(tilt))
    for k in range(6):
        rbox(bm, (-0.030 + k * 0.012 + 0.005, cy - 0.021, cz + 0.0125), (0.0048, 0.0032, 0.0022), 0.001, mat=0, rot=rot_x(tilt))
    for sx in (-1, 1):
        p0 = (sx * 0.070, cy, cz + 0.012)
        gw.bm_cyl(bm, p0, (sx * 0.070, cy + 0.0012, cz + 0.024), 0.010, mat=1, segs=20)
    nrm = Vector((0, math.sin(math.radians(-tilt)), math.cos(math.radians(-tilt))))
    text_mesh(bm, "MERIDIAN", 0.0055, (0.005, cy + 0.020, cz + 0.0123), (1, 0, 0), tuple(Vector((0, 1, 0)) - nrm * nrm.y), 4)
    # Heater and fan controls: three rotary knobs on a panel, a blue to red temperature arc
    cy = 0.655
    cz = face_at(cy)
    rbox(bm, (0, cy, cz + 0.003), (0.095, 0.034, 0.006), 0.004, mat=1, rot=rot_x(tilt))
    for i, x in enumerate((-0.060, 0.0, 0.060)):
        base = Vector((x, cy, cz + 0.009))
        gw.bm_cyl(bm, tuple(base), tuple(base + nrm * 0.016), 0.0145, mat=0, segs=24)
        gw.bm_box(bm, tuple(base + nrm * 0.0165 + Vector((0, 0.007, 0))), (0.002, 0.009, 0.001), mat=4)
        if i == 1:
            for k in range(10):
                a0 = math.radians(225 - 27 * k)
                a1 = math.radians(225 - 27 * (k + 1))
                mk = 6 if k < 5 else 5
                r0, r1 = 0.019, 0.022
                pts = [base + Vector((r * math.cos(a), r * math.sin(a), 0)) + nrm * 0.0006 for a, r in ((a0, r0), (a0, r1), (a1, r1), (a1, r0))]
                flat_poly(bm, [tuple(p) for p in pts], mk, toward=tuple(base + nrm))
    finish("car_center_stack", bm, mats, parent, smooth_angle=40.0)


def build_glove_box(parent):
    ms = materials()
    bm = gw.new_bm()
    c = (0.36, 0.70, -0.522)
    rbox(bm, c, (0.175, 0.075, 0.012), 0.010, mat=0, rot=rot_x(-4), flat=(3, 2, 1))
    rbox(bm, (0.36, 0.755, -0.508), (0.035, 0.008, 0.006), 0.004, mat=1, rot=rot_x(-4))
    finish("car_glove_box", bm, [ms["plastic"], ms["plastic_black"]], parent, smooth_angle=40.0)


# ---------------------------------------------------------------------------
# Steering, column, ignition and key
# ---------------------------------------------------------------------------
def _column_point(d):
    c, u = Vector(cf.STEERING_CENTER), Vector(COLUMN_DIR)
    return tuple(c - u * d)


def build_steering(parent):
    ms = materials()
    # Column shroud (two halves with a split line) and stalks
    bm = gw.new_bm()
    u = Vector(COLUMN_DIR)
    rot = frame_from(u, (0.0, 1.0, 0.0))
    mid = Vector(_column_point(0.195))
    rbox(bm, tuple(mid + Vector((0, 0.012, 0))), (0.072, 0.032, 0.125), 0.028, mat=0, rot=rot, flat=(2, 1, 4))
    rbox(bm, tuple(mid - Vector((0, 0.034, 0))), (0.070, 0.034, 0.120), 0.030, mat=0, rot=rot, flat=(2, 1, 4))
    gw.bm_cyl(bm, _column_point(0.06), _column_point(0.075), 0.034, mat=1, segs=24)
    gw.bm_cyl(bm, _column_point(0.32), _column_point(0.56), 0.022, mat=2, segs=14)
    # Turn signal / headlight stalk (left) and wiper / washer stalk (right, above the ignition)
    # Angled slightly upward and extending cleanly past the spokes behind the rim so both read clearly from the driver's seat
    for side, dy, up_rise, reach in ((-1, 0.004, 0.036, 0.165), (1, 0.022, 0.042, 0.165)):
        p0 = Vector(_column_point(0.092)) + Vector((side * 0.062, dy, 0.0))
        p_elbow = p0 + Vector((side * 0.048, up_rise * 0.25, 0.014))
        p_mid = p0 + Vector((side * (reach * 0.68), up_rise * 0.72, 0.020))
        p_tip = p0 + Vector((side * reach, up_rise, 0.022))
        d_shaft = (p_tip - p_mid).normalized()
        # Rubber dust boot at shroud exit
        gw.bm_cyl(bm, tuple(p0 - Vector((side * 0.006, 0, 0))), tuple(p0 + Vector((side * 0.016, 0.002, 0.003))),
                  0.0115, mat=1, segs=14, radius2=0.0085)
        # Tapered matte-black stalk arm
        gw.bm_cyl(bm, tuple(p0 + Vector((side * 0.012, 0.001, 0.002))), tuple(p_elbow), 0.0062, mat=1, segs=12, radius2=0.0068)
        gw.bm_cyl(bm, tuple(p_elbow), tuple(p_mid), 0.0068, mat=1, segs=12, radius2=0.0092)
        # Fluted rotary switch barrel (headlight twist switch on left, intermittent wiper speed ring on right)
        p_b0 = p_mid
        p_b1 = p_mid + d_shaft * 0.026
        gw.bm_cyl(bm, tuple(p_b0), tuple(p_b1), 0.0108, mat=1, segs=16, radius2=0.0112)
        # Crisp light-gray indicator collar ring & detents so the stalk reads with real switchgear detail
        gw.bm_cyl(bm, tuple(p_b0 + d_shaft * 0.002), tuple(p_b0 + d_shaft * 0.0055), 0.0115, mat=3, segs=16)
        gw.bm_cyl(bm, tuple(p_b1 - d_shaft * 0.004), tuple(p_b1), 0.0115, mat=3, segs=16)
        # Stepped ergonomic end grip & rounded end cap button
        p_end0 = p_b1 + d_shaft * 0.002
        p_end1 = p_tip
        gw.bm_cyl(bm, tuple(p_end0), tuple(p_end1), 0.0104, mat=1, segs=16, radius2=0.0092)
        gw.bm_cyl(bm, tuple(p_end1), tuple(p_end1 + d_shaft * 0.005), 0.0092, mat=1, segs=14, radius2=0.0062)
        # Raised light-gray tactile pip / legend band on the driver-facing side of the barrel
        pip_c = p_b0 + d_shaft * 0.014 + Vector((0.0, 0.002, 0.0108))
        gw.bm_box(bm, tuple(pip_c), (0.012, 0.0022, 0.0024), mat=3)
    # Lock housing boss on the right of the shroud
    ign = Vector(cf.IGNITION)
    k = Vector(KEY_DIR)
    gw.bm_cyl(bm, tuple(ign - k * 0.045), tuple(ign - k * 0.006), 0.019, mat=0, segs=24)
    finish("car_steering_column", bm, [ms["plastic"], ms["plastic_black"], ms["steel"], ms["plastic_light"]], parent, smooth_angle=45.0)

    # Ignition: chrome bezel and the lock cylinder face with its keyway
    bm = gw.new_bm()
    gw.bm_lathe(bm, (0, 0, 0), (0, 0, 1), [(0.0115, -0.008), (0.0165, -0.006), (0.0168, -0.002), (0.0150, 0.0015),
                                          (0.0115, 0.002), (0.0110, -0.001)], mat=0, segs=32)
    gw.bm_cyl(bm, (0, 0, -0.012), (0, 0, -0.0005), 0.0108, mat=1, segs=28)
    gw.bm_box(bm, (0, 0, 0.0), (0.0022, 0.0125, 0.0008), mat=2)
    for i, lab in enumerate(("LOCK", "ACC", "ON", "START")):
        a = math.radians(90 - 38 * i)
        text_mesh(bm, lab, 0.0024, (0.0142 * math.cos(a), 0.0142 * math.sin(a), 0.0016), (math.cos(a - math.pi / 2), math.sin(a - math.pi / 2), 0),
                  (math.cos(a), math.sin(a), 0), 3)
    xform(bm, frame_from(k, (0.0, 1.0, 0.0)), tuple(ign))
    finish("car_ignition", bm, [ms["chrome"], ms["steel"], ms["plastic_black"], ms["plastic_black"]], parent,
           origin=cf.IGNITION, smooth_angle=35.0)

    # Steering wheel: rim with 10-and-2 wear + thumb bolsters, contoured 4 spokes, sculpted 1990s airbag/horn pad,
    # proud chrome Meridian oval emblem, and flanking recessed horn-icon press pads
    bm = gw.new_bm()
    R, tube = 0.188, 0.0155
    ring = []
    for i in range(65):
        a = 2 * math.pi * i / 64
        ring.append((R * math.cos(a), R * math.sin(a), 0.0))
    before = set(bm.faces)
    _oval_tube(bm, ring, tube, tube * 1.15, 0, closed=True)
    for f in set(bm.faces) - before:  # hands at 10 and 2 (the rim's top is +90 degrees here)
        c = f.calc_center_median()
        a = math.degrees(math.atan2(c.z, c.x))
        if min(abs(a - 30.0), abs(a - 150.0)) < 13.0:
            f.material_index = 3
    # Sculpted molded grip thumb-rest bolsters at 9 and 3 o'clock where the upper spokes join the rim
    for sx in (-1.0, 1.0):
        ang_b = math.radians(176.0 if sx < 0 else 4.0)
        bx, by = (R - 0.014) * math.cos(ang_b), (R - 0.014) * math.sin(ang_b)
        rbox(bm, (bx, by, 0.004), (0.018, 0.015, 0.013), 0.009, mat=0, flat=(2, 2, 1))
    # Contoured 4-spoke armature: wider horizontal upper spokes + tapered dual lower spokes with molded flank ribs
    spokes = [(-10, 0.001, 0.022, 0.015), (190, 0.001, 0.022, 0.015), (-62, -0.010, 0.017, 0.013), (242, -0.010, 0.017, 0.013)]
    for deg, dz, w_in, w_out in spokes:
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        p0 = (0.056 * ca, 0.056 * sa, -0.026)
        pm = (0.122 * ca, 0.122 * sa, 0.5 * (-0.026 + dz) - 0.003)
        p1 = ((R - 0.010) * ca, (R - 0.010) * sa, dz)
        beam(bm, p0, pm, w_in, 0.0085, 0.006, mat=0, up_hint=(0, 0, 1))
        beam(bm, pm, p1, w_out, 0.0075, 0.0055, mat=0, up_hint=(0, 0, 1))
        # Subtle recessed silver-gray accent rib along each upper horizontal spoke
        if abs(dz) < 0.005:
            beam(bm, (0.088 * ca, 0.088 * sa, -0.011), (0.148 * ca, 0.148 * sa, -0.002), 0.005, 0.0025, 0.002, mat=2, up_hint=(0, 0, 1))

    # Sculpted 1990s molded horn/airbag center pad: contoured upper wings, subtle trapezoid taper, dome crown,
    # and a recessed perimeter airbag tear-seam groove
    def pad_disp(p, n):
        # Gentle dome crown on the front face (+z) plus a recessed perimeter tear-seam oval groove
        if n[2] <= 0.2:
            return 0.0
        nx_ = p[0] / 0.076
        ny_ = (p[1] + 0.004) / 0.058
        r2 = nx_ * nx_ + ny_ * ny_
        dome = 0.0065 * max(0.0, 1.0 - 0.65 * r2)
        # Subtle trapezoidal sculpt: slightly raised upper brow across the top of the airbag module
        brow = 0.0018 * max(0.0, ny_) * max(0.0, 1.0 - nx_ * nx_)
        # Crisp recessed oval tear-seam channel around the center airbag face
        r_ell = math.sqrt((p[0] / 0.058) ** 2 + ((p[1] + 0.002) / 0.041) ** 2)
        seam = -0.0018 * math.exp(-((r_ell - 1.0) / 0.065) ** 2)
        return (dome + brow + seam) * max(0.0, n[2])

    rbox(bm, (0.0, -0.004, -0.026), (0.076, 0.056, 0.024), 0.020, mat=0, flat=(6, 5, 1), disp=pad_disp)
    # Molded lower chin bolster below the airbag seam blending smoothly into the two lower spokes
    rbox(bm, (0.0, -0.044, -0.027), (0.056, 0.020, 0.020), 0.012, mat=0, flat=(3, 2, 1))

    # Proud embossed silver/chrome Meridian emblem seated cleanly ON TOP of the horn pad dome (pad peak z = +0.0045)
    em_z = 0.0046
    # Dark recessed oval escutcheon plaque behind the chrome emblem
    rbox(bm, (0.0, 0.002, em_z - 0.0005), (0.025, 0.0155, 0.0016), 0.009, mat=2, flat=(3, 2, 1))
    # Chrome oval perimeter ring framing the Meridian M crest
    em_pts = [(0.022 * math.cos(2 * math.pi * i / 32), 0.002 + 0.0135 * math.sin(2 * math.pi * i / 32), em_z + 0.0014)
              for i in range(33)]
    gw.bm_tube(bm, em_pts, 0.0016, mat=1, segs=8)
    # Horizontal chrome wing bars inside the oval flanking the M
    for sx in (-1.0, 1.0):
        gw.bm_box(bm, (sx * 0.0145, 0.002, em_z + 0.0013), (0.0085, 0.0018, 0.0018), mat=1)
    # Embossed 3D silver/chrome "M" Meridian crest built as proud solid bars inside the oval (zero backface culling)
    m_z = em_z + 0.0018
    m_pts = [
        ((-0.0085, -0.0050, m_z), (-0.0075, 0.0090, m_z)),
        ((-0.0075, 0.0090, m_z), (0.0000, -0.0015, m_z)),
        ((0.0000, -0.0015, m_z), (0.0075, 0.0090, m_z)),
        ((0.0075, 0.0090, m_z), (0.0085, -0.0050, m_z)),
    ]
    for p_a, p_b in m_pts:
        beam(bm, p_a, p_b, 0.0015, 0.0012, 0.0004, mat=1, up_hint=(0, 0, 1))
    # Crisp subtle "SRS AIRBAG" molded text along lower pad brow
    text_mesh(bm, "SRS AIRBAG", 0.0050, (0.0, -0.026, em_z - 0.0008), (1, 0, 0), (0, 1, 0), 4, lift=0.0005)

    # Flanking recessed horn-icon press pads on the left and right wings of the horn pad (clearly visible thumb buttons)
    for sx in (-1.0, 1.0):
        hx = sx * 0.053
        hy = 0.001
        hz = 0.0012
        # Dark recessed press-pad bezel + matte thumb pad with tactile ridge
        rbox(bm, (hx, hy, hz - 0.0008), (0.0145, 0.0145, 0.0022), 0.005, mat=2, flat=(2, 2, 1))
        rbox(bm, (hx, hy, hz + 0.0008), (0.0120, 0.0120, 0.0016), 0.004, mat=0, flat=(2, 2, 1))
        # Crisp embossed silver-gray horn-bugle icon on each press pad (bell + tube + mouthpiece)
        gw.bm_cyl(bm, (hx - sx * 0.0045, hy, hz + 0.0027), (hx + sx * 0.0045, hy, hz + 0.0027),
                  0.0010, mat=4, segs=8, radius2=0.0030)
        gw.bm_box(bm, (hx - sx * 0.001, hy - 0.0025, hz + 0.0026), (0.0048, 0.0014, 0.0012), mat=4)
        # Tactile raised grip ridges flanking the horn icon
        for dy_r in (-0.0072, 0.0072):
            gw.bm_box(bm, (hx, hy + dy_r, hz + 0.0025), (0.0095, 0.0012, 0.0010), mat=4)

    gw.bm_cyl(bm, (0, 0, -0.072), (0, 0, -0.040), 0.032, mat=0, segs=20)
    xform(bm, frame_from(COLUMN_DIR, (0.0, 1.0, 0.0)), cf.STEERING_CENTER)
    finish("steering_wheel", bm, [ms["plastic_black"], ms["chrome"], ms["plastic"], ms["rim_worn"], ms["plastic_light"]],
           parent, origin=cf.STEERING_CENTER, smooth_angle=50.0)

    build_key(parent)


def _oval_tube(bm, pts, ra, rb, mat, closed=False, segs=14):
    """Tube with an elliptical section (ra across the ring plane, rb along its normal) through glTF points."""
    rings = []
    n = len(pts) - 1 if closed else len(pts)
    for i in range(n):
        p = Vector(pts[i])
        t = (Vector(pts[(i + 1) % len(pts)]) - Vector(pts[i - 1])).normalized()
        radial = Vector((p.x, p.y, 0)).normalized() if closed else t.orthogonal().normalized()
        nz = t.cross(radial).normalized()
        rings.append([bm.verts.new(V(tuple(p + radial * ra * math.cos(a) + nz * rb * math.sin(a))))
                      for a in (2 * math.pi * k / segs for k in range(segs))])
    uv = bm.loops.layers.uv.verify()
    for i in range(n if closed else n - 1):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for k in range(segs):
            k1 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.material_index = mat
            f.smooth = True
            for lp in f.loops:
                lp[uv].uv = (k / segs, i / n)


def build_key(parent):
    """Brass ignition key in the lock cylinder, steel split ring, brass house key, and 2-button remote fob hanging down."""
    ms = materials()
    k = Vector(KEY_DIR)
    R = frame_from(k, (0.0, 1.0, 0.0))
    Rinv = R.transposed()
    down = Rinv @ Vector((0.0, -1.0, 0.0))
    bm = gw.new_bm()
    # Brass ignition key blade (mostly inside the lock) with visible brass shoulder collar and molded rubber head
    gw.bm_box(bm, (0, 0, -0.010), (0.0026, 0.0095, 0.030), mat=2)
    gw.bm_box(bm, (0, 0, 0.006), (0.0040, 0.0125, 0.0055), mat=2)
    rbox(bm, (0, 0.002, 0.022), (0.0046, 0.017, 0.015), 0.0040, mat=1, flat=(1, 2, 2))
    # Brass Meridian key-head rivet eyelet
    gw.bm_cyl(bm, (-0.0050, -0.0095, 0.031), (0.0050, -0.0095, 0.031), 0.0036, mat=2, segs=12)
    hole = Vector((0.0, -0.0095, 0.031))
    # Polished steel split ring hanging from the key head, carrying a bright brass house key and compact remote fob
    ring_c = hole + down * 0.012
    side = Vector((1.0, 0.0, 0.0))
    ring_pts = [tuple(ring_c + (down * math.cos(a) + side * math.sin(a)) * 0.012) for a in np.linspace(0, 2 * math.pi, 33)]
    gw.bm_tube(bm, ring_pts, 0.0012, mat=0, segs=6)
    bottom = ring_c + down * 0.012
    # Brass house key angled slightly toward the driver so it catches cockpit light cleanly beside the lower-right spoke
    yaw = Matrix.Rotation(math.radians(32), 3, down)
    house = frame_from(down, yaw @ side)
    hk = gw.new_bm()
    rbox(hk, (0, 0, 0.013), (0.0135, 0.0014, 0.0125), 0.004, mat=2, flat=(2, 1, 2))
    rbox(hk, (0, 0, 0.002), (0.0085, 0.0014, 0.0032), 0.0015, mat=2)
    for i in range(5):
        gw.bm_box(hk, (0.0055 - i * 0.0018, 0, 0.044 - (i % 2) * 0.0025), (0.0045, 0.0018, 0.0032), mat=2)
    gw.bm_box(hk, (-0.001, 0, 0.036), (0.0095, 0.0020, 0.025), mat=2)
    xform(hk, house, tuple(bottom + down * 0.002))
    # Compact 1990s 2-button remote fob with raised gray lock/unlock buttons and red panic button
    fob_rot = frame_from(down, Matrix.Rotation(math.radians(-28), 3, down) @ side)
    fb = gw.new_bm()
    rbox(fb, (0, 0, 0.031), (0.018, 0.0068, 0.029), 0.0065, mat=1, flat=(2, 1, 2))
    rbox(fb, (0, 0.0066, 0.020), (0.0070, 0.0014, 0.0060), 0.0025, mat=4)
    rbox(fb, (0, 0.0066, 0.034), (0.0070, 0.0014, 0.0060), 0.0025, mat=4)
    rbox(fb, (0, 0.0066, 0.047), (0.0055, 0.0014, 0.0038), 0.0018, mat=3)
    gw.bm_cyl(fb, (-0.0035, 0, 0.002), (0.0035, 0, 0.002), 0.0030, mat=0, segs=10)
    xform(fb, fob_rot, tuple(bottom + down * 0.001))
    for sub in (hk, fb):
        me = bpy.data.meshes.new("_t")
        sub.to_mesh(me)
        sub.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    xform(bm, R, cf.IGNITION)
    finish("car_key", bm, [ms["steel"], ms["plastic_black"], ms["brass"], ms["red"], ms["plastic_light"]], parent, origin=cf.IGNITION,
           smooth_angle=40.0)


# ---------------------------------------------------------------------------
# Pedals, console, shifter, parking brake
# ---------------------------------------------------------------------------
def build_pedals(parent):
    ms = materials()
    bm = gw.new_bm()
    x = cf.DRIVER_X
    # Brake: arm hanging from the pedal box, a wide rubber pad
    beam(bm, (x - 0.03, 0.72, -0.76), (x - 0.03, 0.45, -0.76), 0.008, 0.004, 0.003, mat=0, up_hint=(0, 0, 1))
    rbox(bm, (x - 0.03, 0.43, -0.752), (0.042, 0.032, 0.008), 0.006, mat=1, rot=rot_x(-25), flat=(2, 2, 1))
    for i in range(5):
        rbox(bm, (x - 0.03, 0.408 + i * 0.011, -0.744 + i * 0.005), (0.036, 0.0018, 0.0035), 0.0015, mat=1, rot=rot_x(-25))
    # Accelerator: hanging arm and a tall narrow pad
    beam(bm, (x + 0.15, 0.66, -0.80), (x + 0.15, 0.38, -0.81), 0.005, 0.003, 0.002, mat=0, up_hint=(0, 0, 1))
    rbox(bm, (x + 0.15, 0.38, -0.80), (0.022, 0.055, 0.007), 0.005, mat=1, rot=rot_x(-35), flat=(1, 3, 1))
    # Dead pedal footrest left of the brake
    rbox(bm, (x - 0.20, 0.36, -0.78), (0.035, 0.06, 0.012), 0.008, mat=1, rot=rot_x(-40))
    finish("car_pedals", bm, [ms["steel"], ms["rubber"]], parent, smooth_angle=40.0)


def build_console(parent):
    ms = materials()
    mats = [ms["plastic"], ms["plastic_black"], ms["print"], ms["chrome"], ms["rubber"], ms["red"]]
    bm = gw.new_bm()
    secs = []
    for z in np.linspace(-0.50, 0.30, 17):
        top = 0.48 if z < 0.12 else 0.48 - (z - 0.12) * 0.25
        hw = 0.105
        secs.append([(-hw, 0.30, z), (hw, 0.30, z), (hw, top - 0.012, z), (hw - 0.012, top, z), (-hw + 0.012, top, z), (-hw, top - 0.012, z)])
    loft(bm, secs, mat=0)
    # Shifter bezel with the gate slot and the PRND21 letters
    rbox(bm, (0, 0.483, -0.24), (0.050, 0.004, 0.090), 0.003, mat=1, flat=(1, 1, 2))
    rbox(bm, (0.0, 0.4865, -0.24), (0.0045, 0.0012, 0.070), 0.0012, mat=1)
    for i, ch in enumerate("PRND21"):
        text_mesh(bm, ch, 0.010, (0.026, 0.4875, -0.30 + i * 0.024), (0, 0, -1), (-1, 0, 0), 2)
    # Cup holder and a coin tray
    rbox(bm, (0, 0.478, -0.08), (0.075, 0.003, 0.04), 0.002, mat=1)
    for sx in (-1, 1):
        gw.bm_cyl(bm, (sx * 0.038, 0.42, -0.08), (sx * 0.038, 0.4815, -0.08), 0.034, mat=1, segs=24, cap=True)
    finish("car_console", bm, mats, parent, smooth_angle=40.0)

    # Shift lever in P: shaft leaning back, knob with a thumb button
    bm = gw.new_bm()
    base = Vector((0.0, 0.486, -0.30))
    top = base + Vector((0.0, 0.17, 0.035))
    gw.bm_cyl(bm, tuple(base), tuple(top), 0.0075, mat=3, segs=14)
    gw.bm_lathe(bm, tuple(base), (0, 1, 0), [(0.022, 0.0), (0.020, 0.012), (0.012, 0.025), (0.009, 0.035)], mat=4, segs=20)
    rbox(bm, tuple(top + Vector((0, 0.025, 0.004))), (0.020, 0.038, 0.024), 0.017, mat=1, flat=(1, 2, 1))
    rbox(bm, tuple(top + Vector((0, 0.045, -0.018))), (0.007, 0.006, 0.004), 0.003, mat=0)
    finish("car_shifter", bm, mats, parent, origin=tuple(base), smooth_angle=45.0)

    # Parking brake lever, down, with its boot and release button
    bm = gw.new_bm()
    piv = Vector((0.0, 0.47, 0.20))
    end = piv + Vector((0.0, 0.045, -0.26))
    beam(bm, tuple(piv), tuple(end), 0.018, 0.016, 0.013, mat=1, up_hint=(0, 1, 0), flat=(1, 1, 3))
    gw.bm_cyl(bm, tuple(end), tuple(end + (end - piv).normalized() * 0.008), 0.008, mat=1, segs=16)
    gw.bm_cyl(bm, tuple(end + (end - piv).normalized() * 0.008), tuple(end + (end - piv).normalized() * 0.014), 0.006, mat=3, segs=16)
    rbox(bm, (0.0, 0.478, 0.13), (0.032, 0.012, 0.09), 0.010, mat=4, flat=(1, 1, 3))
    finish("car_parking_brake", bm, mats, parent, origin=tuple(piv), smooth_angle=45.0)


# ---------------------------------------------------------------------------
# Seats and belts
# ---------------------------------------------------------------------------
def _pleats(spacing, depth, axis, crown=0.0, ext=(0.2, 0.2)):
    """Crowned top with sewn pleat grooves across 'axis' (local index), every 'spacing' meters."""
    def fn(p, n):
        if n[1] < 0.6:
            return 0.0
        a = p[axis]
        d = abs(((a / spacing) + 0.5) % 1.0 - 0.5) * spacing
        g = -depth * math.exp(-(d / 0.004) ** 2)
        c = crown * max(0.0, 1 - (p[0] / ext[0]) ** 2) * max(0.0, 1 - (p[2] / ext[1]) ** 2)
        return g + c
    return fn


FAB_UV = 4.0  # the wool scan covers about 0.25 m


def _seat(bm, hx, recline_deg=21.0, cushion_tilt_deg=11.0):
    """One front bucket seat around the hip point (hx, H-point y, z); returns the headrest post tops."""
    hy, hz = cf.SEAT_H_POINT[1], cf.SEAT_H_POINT[2]
    # Cushion: center insert with pleats, two bolsters, a front roll
    cz = hz - 0.20
    ctilt = rot_x(cushion_tilt_deg)
    cc = Vector((hx, hy - 0.035, cz))
    rbox(bm, tuple(cc), (0.165, 0.055, 0.235), 0.04, mat=0, rot=ctilt, flat=(6, 1, 12), band=3, uv_scale=FAB_UV,
         disp=_pleats(0.11, 0.009, 2, 0.016, (0.165, 0.235)))
    for sx in (-1, 1):
        rbox(bm, tuple(cc + ctilt @ Vector((sx * 0.200, 0.012, 0.0))), (0.042, 0.070, 0.240), 0.035, mat=0, rot=ctilt, flat=(1, 1, 5),
             band=3, uv_scale=FAB_UV)
    rbox(bm, tuple(cc + ctilt @ Vector((0.0, -0.005, -0.235))), (0.245, 0.06, 0.03), 0.028, mat=0, rot=ctilt, flat=(5, 1, 1),
         band=3, uv_scale=FAB_UV)
    # Back: insert with lumbar crown, bolsters and a rounded top
    rec = rot_x(recline_deg)
    bp = Vector((hx, hy + 0.06, hz + 0.065))
    bc = bp + rec @ Vector((0.0, 0.28, 0.0))
    rbox(bm, tuple(bc), (0.165, 0.27, 0.050), 0.04, mat=0, rot=rec, flat=(6, 16, 1), band=3, uv_scale=FAB_UV,
         disp=lambda p, n: max(0.0, -n[2]) * (0.014 * math.exp(-((p[1] + 0.12) / 0.10) ** 2)
                                             + 0.010 * (1 - (p[0] / 0.165) ** 2)
                                             - 0.009 * math.exp(-((abs(((p[1] / 0.12) + 0.5) % 1.0 - 0.5) * 0.12) / 0.0045) ** 2)))
    for sx in (-1, 1):
        rbox(bm, tuple(bc + rec @ Vector((sx * 0.205, -0.02, -0.022))), (0.045, 0.26, 0.068), 0.035, mat=0, rot=rec, flat=(1, 5, 1),
             band=3, uv_scale=FAB_UV)
    rbox(bm, tuple(bc + rec @ Vector((0.0, 0.27, 0.0))), (0.25, 0.04, 0.07), 0.038, mat=0, rot=rec, flat=(5, 1, 1), band=3,
         uv_scale=FAB_UV)
    # Headrest on two chrome posts
    top = bc + rec @ Vector((0.0, 0.30, 0.0))
    head = top + rec @ Vector((0.0, 0.075, -0.005))
    for sx in (-1, 1):
        gw.bm_cyl(bm, tuple(top + rec @ Vector((sx * 0.06, -0.02, 0))), tuple(head + rec @ Vector((sx * 0.06, -0.03, 0))), 0.0055, mat=2, segs=12)
        gw.bm_cyl(bm, tuple(top + rec @ Vector((sx * 0.06, 0.0, 0))), tuple(top + rec @ Vector((sx * 0.06, 0.012, 0))), 0.010, mat=1, segs=12)
    rbox(bm, tuple(head), (0.125, 0.085, 0.055), 0.045, mat=0, rot=rec, flat=(3, 2, 1), band=3, uv_scale=FAB_UV)
    # Base: side shields, recliner knob, recessed black E-coated tracks and the slide bar
    for sx in (-1, 1):
        rbox(bm, (hx + sx * 0.235, 0.385, hz - 0.13), (0.012, 0.055, 0.22), 0.008, mat=1, flat=(1, 1, 3))
        gw.bm_box(bm, (hx + sx * 0.18, 0.281, hz - 0.15), (0.026, 0.018, 0.38), mat=1, bevel=0.002, segs=1)
        gw.bm_box(bm, (hx + sx * 0.18, 0.326, hz - 0.15), (0.018, 0.068, 0.32), mat=1, bevel=0.002, segs=1)
    out = -1 if hx < 0 else 1
    gw.bm_cyl(bm, (hx + out * 0.247, 0.43, hz + 0.05), (hx + out * 0.262, 0.43, hz + 0.05), 0.028, mat=1, segs=20)
    gw.bm_tube(bm, [(hx - 0.12, 0.34, hz - 0.42), (hx - 0.12, 0.33, hz - 0.46), (hx + 0.12, 0.33, hz - 0.46), (hx + 0.12, 0.34, hz - 0.42)],
               0.006, mat=1, segs=8)


def build_seats(parent):
    ms = materials()
    mats = [ms["fabric"], ms["plastic_black"], ms["chrome"], ms["steel"]]
    for name, hx in (("car_seat_driver", cf.DRIVER_X), ("car_seat_passenger", -cf.DRIVER_X)):
        bm = gw.new_bm()
        _seat(bm, hx)
        finish(name, bm, mats, parent, smooth_angle=55.0,
               colors=seat_colors(cf.DRIVER_X if hx < 0 else None))
    # Rear bench: two contoured places on a wide cushion, a reclined back
    bm = gw.new_bm()
    tilt = rot_x(9)
    rbox(bm, (0.0, 0.445, 0.93), (0.62, 0.07, 0.235), 0.05, mat=0, rot=tilt, flat=(12, 1, 5), band=3, uv_scale=FAB_UV,
         disp=lambda p, n: max(0.0, n[1]) * (0.010 * math.cos(p[0] / 0.36 * math.pi) - 0.006 * math.exp(-((abs(p[2]) - 0.0) / 0.004) ** 2)))
    rec = rot_x(26)
    rbox(bm, tuple(Vector((0.0, 0.53, 1.10)) + rec @ Vector((0, 0.24, 0))), (0.63, 0.25, 0.065), 0.045, mat=0, rot=rec, flat=(12, 5, 1),
         band=3, uv_scale=FAB_UV,
         disp=lambda p, n: max(0.0, -n[2]) * 0.010 * math.cos(p[0] / 0.36 * math.pi))
    finish("car_seat_rear", bm, mats, parent, smooth_angle=55.0, colors=seat_colors(None))


B_Z = 0.215


def build_belts(parent):
    ms = materials()
    bm = gw.new_bm()
    for sx in (-1, 1):
        x = sx * (car_body.x_sh(B_Z) - 0.095)
        # Upper anchor with its cover, webbing down the pillar to the retractor, latch plate resting on it
        gw.bm_cyl(bm, (x, 1.13, B_Z), (x - sx * 0.012, 1.13, B_Z), 0.016, mat=1, segs=16)
        beam(bm, (x - sx * 0.016, 1.12, B_Z + 0.005), (x - sx * 0.010, 0.36, B_Z + 0.025), 0.024, 0.0012, 0.001, mat=0,
             up_hint=(sx, 0, 0), flat=(1, 1, 6))
        rbox(bm, (x - sx * 0.019, 0.80, B_Z + 0.015), (0.020, 0.003, 0.030), 0.003, mat=2, rot=frame_from((0, -1, 0.03), (sx, 0, 0)))
        rbox(bm, (x - sx * 0.005, 0.33, B_Z + 0.03), (0.030, 0.05, 0.035), 0.01, mat=1)
        # Lap belt from the floor anchor up to the seat side
        beam(bm, (x - sx * 0.02, 0.31, B_Z - 0.02), (x - sx * 0.07, 0.42, B_Z - 0.06), 0.022, 0.0012, 0.001, mat=0, up_hint=(sx, 0.3, 0))
        # Buckle on its stalk at the inboard side of the seat
        bx = sx * (abs(cf.DRIVER_X) - 0.255)
        beam(bm, (bx, 0.30, cf.SEAT_H_POINT[2] + 0.02), (bx, 0.49, cf.SEAT_H_POINT[2] - 0.01), 0.012, 0.006, 0.004, mat=1, up_hint=(1, 0, 0))
        rbox(bm, (bx, 0.53, cf.SEAT_H_POINT[2] - 0.015), (0.014, 0.035, 0.010), 0.006, mat=1, rot=rot_x(-8))
        rbox(bm, (bx, 0.562, cf.SEAT_H_POINT[2] - 0.018), (0.010, 0.004, 0.006), 0.002, mat=3)
        # Rear outboard belts from the parcel shelf
        beam(bm, (sx * 0.52, 0.99, 1.30), (sx * 0.56, 0.52, 1.20), 0.023, 0.0012, 0.001, mat=0, up_hint=(0, 0.3, -1), flat=(1, 1, 5))
    finish("car_seat_belts", bm, [ms["webbing"], ms["plastic_black"], ms["steel"], ms["red"]], parent, smooth_angle=40.0)


# ---------------------------------------------------------------------------
# Floor, headliner, trims, shelf, visors, mirror
# ---------------------------------------------------------------------------
def floor_y(x, z):
    y = cf.FLOOR_Y
    if z < -0.70:
        y += min(0.27, (-0.70 - z) / 0.27 * 0.27)
    tunnel = 0.11 if z < -0.2 else 0.11 - (z + 0.2) * 0.06
    y += max(0.0, tunnel) * max(0.0, 1 - (abs(x) / 0.16) ** 2) ** 0.7
    if z > 0.72:
        y += min(0.07, (z - 0.72) / 0.10 * 0.07)
    side = (abs(x) - 0.62) / 0.08
    if side > 0:
        y += 0.07 * min(1.0, side) ** 1.5
    return y


def build_floor(parent):
    ms = materials()
    bm = gw.new_bm()
    sheet(bm, lambda u, v: ((u - 0.5) * 1.40, floor_y((u - 0.5) * 1.40, -0.96 + v * 2.18) + 0.002, -0.96 + v * 2.18), 56, 72,
          mat=0, uv_scale=2.0, toward=(0.0, 3.0, 0.1))
    # Sill scuff plates along the door openings
    for sx in (-1, 1):
        beam(bm, (sx * 0.69, 0.345, -0.86), (sx * 0.69, 0.345, 1.06), 0.03, 0.012, 0.008, mat=1, up_hint=(0, 1, 0), flat=(1, 1, 8))
    finish("car_carpet", bm, [ms["carpet"], ms["plastic_black"]], parent, smooth_angle=60.0)

    # Mats: driver's front mat wrinkled and worn at the heel point, passenger front and two rear
    bm = gw.new_bm()

    def mat_fn(x0, x1, z0, z1, wr):
        def f(u, v):
            x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * v
            w = wr * math.sin(x * 40.0 + z * 9.0) * math.exp(-((z - (z0 + 0.15)) / 0.12) ** 2)
            return (x, floor_y(x, z) + 0.009 + w, z)
        return f

    for x0, x1, z0, z1, wr in ((-0.62, -0.15, -0.84, -0.12, 0.003), (0.15, 0.62, -0.84, -0.12, 0.001),
                               (-0.60, -0.17, 0.30, 0.68, 0.001), (0.17, 0.60, 0.30, 0.68, 0.0)):
        faces = sheet(bm, mat_fn(x0, x1, z0, z1, wr), 14, 18, mat=0, uv_scale=2.0, toward=(0.0, 3.0, 0.0))
        edge = [mat_fn(x0, x1, z0, z1, wr)(u, v) for u, v in
                [(t, 0) for t in np.linspace(0, 1, 15)] + [(1, t) for t in np.linspace(0, 1, 19)][1:] +
                [(t, 1) for t in np.linspace(1, 0, 15)][1:] + [(0, t) for t in np.linspace(1, 0, 19)][1:]]
        gw.bm_tube(bm, edge, 0.004, mat=1, segs=6)
    finish("car_floor_mats", bm, [ms["mat"], ms["rubber"]], parent, smooth_angle=60.0)


def roof_inner_y(z):
    """Underside of the roof on the car's center line, from the body skin."""
    return car_body.inner_top_y(0.0, z)


def rail_inner(z, inset=0.035):
    """(x, y) of the roof side rail's inner face at z (the Ei line pulled into the cabin), right side."""
    x_eo, y_eo, x_ei, y_ei = car_body.edges(z)
    return x_ei - inset, y_ei - inset - 0.012


def build_headliner(parent):
    ms = materials()
    bm = gw.new_bm()
    def f(u, v):
        z = cf.WINDSHIELD_TOP[0] + 0.03 + v * (cf.REAR_WINDOW_TOP[0] - cf.WINDSHIELD_TOP[0] - 0.05)
        hw = rail_inner(z)[0] + 0.01
        x = (u - 0.5) * 2 * hw
        y = car_body.inner_top_y(x, z) - 0.04 * max(0.0, (abs(x) / hw - 0.86) / 0.14) ** 2
        return (x, y, z)

    sheet(bm, f, 40, 30, mat=0, uv_scale=2.0, toward=(0.0, 0.0, 0.3))
    # Dome light
    rbox(bm, (0.0, roof_inner_y(0.34) - 0.012, 0.34), (0.075, 0.012, 0.045), 0.010, mat=1)
    rbox(bm, (0.0, roof_inner_y(0.34) - 0.0235, 0.34), (0.060, 0.002, 0.032), 0.002, mat=2)
    finish("car_headliner", bm, [ms["headliner"], ms["plastic_light"], ms["dome"]], parent, smooth_angle=60.0)

    # Sun visors folded up against the headliner, on their pivot rods and clips
    bm = gw.new_bm()
    zv = cf.WINDSHIELD_TOP[0] + 0.10
    yv = roof_inner_y(zv) - 0.005  # the folded visor rests up against the headliner
    for sx in (-1, 1):
        rbox(bm, (sx * 0.31, yv - 0.012, zv), (0.175, 0.013, 0.078), 0.012, mat=0, flat=(3, 1, 2), rot=rot_x(-4))
        piping = [(sx * (0.31 + 0.172 * math.cos(a)), yv - 0.012 - 0.075 * math.sin(a) * math.sin(math.radians(4)), zv + 0.075 * math.sin(a))
                  for a in np.linspace(0, 2 * math.pi, 49)]
        gw.bm_tube(bm, piping, 0.0028, mat=2, segs=6)
        gw.bm_cyl(bm, (sx * 0.50, yv + 0.012, zv - 0.07), (sx * 0.14, yv + 0.012, zv - 0.07), 0.0045, mat=1, segs=10)
        rbox(bm, (sx * 0.12, yv + 0.012, zv - 0.07), (0.012, 0.012, 0.012), 0.004, mat=1)
    finish("car_sun_visors", bm, [ms["visor"], ms["plastic_light"], ms["plastic"]], parent, smooth_angle=50.0)

    # Rear-view mirror on a single authentic 1995 windshield-button ball-joint gooseneck stalk
    bm = gw.new_bm()
    mz = cf.WINDSHIELD_TOP[0] - 0.03
    z_btn = cf.WINDSHIELD_TOP[0] - 0.015
    y_btn = car_body.top_y_at(0.0, z_btn) - 0.005  # flush against the inner upper windshield frit patch
    body = (0.0, roof_inner_y(cf.WINDSHIELD_TOP[0] + 0.02) - 0.092, mz + 0.036)
    # Molded wedge button shoe glued flush onto the upper windshield header glass
    rbox(bm, (0.0, y_btn - 0.003, z_btn), (0.013, 0.008, 0.017), 0.003, mat=0, rot=rot_x(22))
    # Single slender S-curved gooseneck stalk sweeping cleanly from windshield button down to the rear ball joint
    stalk_pts = [
        (0.0, y_btn - 0.003, z_btn),
        (0.0, y_btn - 0.022, z_btn + 0.002),
        (0.0, body[1] + 0.034, body[2] - 0.024),
        (0.0, body[1] + 0.008, body[2] - 0.021),
        (0.0, body[1] + 0.002, body[2] - 0.010),
    ]
    gw.bm_tube(bm, stalk_pts, 0.0040, mat=0, segs=12)
    # Ball-joint swivel boss & collar seated cleanly at the rear center of the mirror housing
    gw.bm_cyl(bm, (0.0, body[1] + 0.002, body[2] - 0.022), (0.0, body[1] + 0.001, body[2] - 0.008), 0.0072, mat=0, segs=14)
    rbox(bm, body, (0.118, 0.032, 0.019), 0.016, mat=0, rot=rot_x(-6), flat=(3, 1, 1))
    rbox(bm, (0.0, body[1], body[2] + 0.0185), (0.108, 0.024, 0.0018), 0.012, mat=1, rot=rot_x(-6))
    rbox(bm, (0.0, body[1] - 0.034, body[2] - 0.004), (0.012, 0.004, 0.006), 0.002, mat=0)
    finish("car_rearview_mirror", bm, [ms["plastic_black"], ms["mirror"]], parent, smooth_angle=45.0)


def build_trims(parent):
    ms = materials()
    bm = gw.new_bm()
    for sx in (-1, 1):
        # Continuous smooth beveled matte-vinyl A-pillar interior trim from dash corner (-0.89) into roof rail (-0.05).
        # Note: side=(sx, 0.4, 0.0) points outboard/up, so b < 0 faces INBOARD toward the cabin and driver's eyes.
        # Flip a by (-sx) so a > 0 consistently runs toward the side door opening and a < 0 toward the windshield.
        pts = []
        for z in np.linspace(-0.89, -0.05, 44):
            x, y = rail_inner(z, 0.028)
            pts.append((sx * x, y, z))
        # 18-point rounded D-crown cross-section (inboard convex matte-vinyl face with smooth ~7 mm shoulder bevels)
        ap_base = [
            (-0.042,  0.012),  # windshield backing edge (hidden inside body)
            (-0.043,  0.004),
            (-0.042, -0.003),
            (-0.039, -0.0085),
            (-0.033, -0.0125),
            (-0.024, -0.0148),
            (-0.012, -0.0160),
            ( 0.000, -0.0164),  # smooth convex inboard center crown
            ( 0.012, -0.0160),
            ( 0.024, -0.0146),
            ( 0.033, -0.0120),
            ( 0.0385, -0.0080),
            ( 0.0415, -0.0025),
            ( 0.0425,  0.0045),
            ( 0.041,  0.012),  # door-opening backing edge
            ( 0.020,  0.014),
            ( 0.000,  0.0145),
            (-0.020,  0.014),
        ]
        ap_prof = [(-sx * a, b) for a, b in ap_base]
        if sx > 0:
            ap_prof = list(reversed(ap_prof))
        gw.bm_sweep(bm, pts, ap_prof, (sx, 0.4, 0.0), mat=3, closed_profile=True, uv_scale=3.2)

        # Subtle continuous black EPDM rubber door weatherstrip molding (12-point smooth rounded bulb tucked neatly
        # along the door opening edge of the A-pillar, never protruding inboard as a faceted fin)
        door_bulb = []
        for k in range(12):
            th = 2.0 * math.pi * k / 12.0
            a = 0.0485 + 0.0075 * math.cos(th)
            b = -0.0055 + 0.0075 * math.sin(th)
            door_bulb.append((-sx * a, b))
        if sx > 0:
            door_bulb = list(reversed(door_bulb))
        gw.bm_sweep(bm, pts, door_bulb, (sx, 0.4, 0.0), mat=2, closed_profile=True, uv_scale=4.0)

        # Slim flush recessed black rubber windshield edge seal tucked cleanly behind the vinyl trim
        ws_seal = []
        for k in range(10):
            th = 2.0 * math.pi * k / 10.0
            a = -0.0460 + 0.0052 * math.cos(th)
            b = -0.0020 + 0.0052 * math.sin(th)
            ws_seal.append((-sx * a, b))
        if sx > 0:
            ws_seal = list(reversed(ws_seal))
        gw.bm_sweep(bm, pts, ws_seal, (sx, 0.4, 0.0), mat=2, closed_profile=True, uv_scale=4.0)

        # B-pillar upper and lower trims, inside the pillar band between the door glasses
        xb, yb = rail_inner(B_Z, 0.030)
        xs = car_body.x_sh(B_Z) - 0.075
        beam(bm, (sx * xs, 0.99, B_Z), (sx * xb, yb - 0.01, B_Z), 0.045, 0.016, 0.012, mat=0,
             up_hint=(-sx, 0, 0), flat=(1, 1, 4))
        beam(bm, (sx * (xs + 0.005), 0.30, B_Z), (sx * xs, 0.99, B_Z), 0.060, 0.018, 0.012, mat=1, up_hint=(-sx, 0, 0), flat=(1, 1, 5))
        # C-pillar trim from the shelf to the roof rail, inside the rear quarter
        xc0, yc0 = rail_inner(1.24, 0.040)
        xc, yc = rail_inner(0.80, 0.030)
        beam(bm, (sx * xc0, yc0 - 0.02, 1.24), (sx * xc, yc - 0.04, 0.80), 0.060, 0.016, 0.012, mat=0,
             up_hint=(-sx, 0, 0), flat=(2, 1, 5))
        # Grab handle on the roof side rail above each door but the driver's
        for z in ((0.65,) if sx < 0 else (-0.35, 0.65)):
            x, y = rail_inner(z, 0.045)
            y -= 0.02
            gw.bm_tube(bm, [(sx * x, y + 0.02, z - 0.09), (sx * (x - 0.02), y - 0.005, z - 0.07), (sx * (x - 0.025), y - 0.012, z),
                            (sx * (x - 0.02), y - 0.005, z + 0.07), (sx * x, y + 0.02, z + 0.09)], 0.009, mat=1, segs=10)
    finish("car_pillar_trims", bm, [ms["plastic_light"], ms["plastic"], ms["rubber"], ms["pillar_vinyl"]], parent, smooth_angle=72.0)

    # Parcel shelf with two speaker grilles
    bm = gw.new_bm()
    zs0, zs1 = 1.30, cf.REAR_DECK[0] + 0.02
    rbox(bm, (0.0, cf.REAR_DECK[1] - 0.012, (zs0 + zs1) / 2), (0.62, 0.010, (zs1 - zs0) / 2), 0.006, mat=0, flat=(8, 1, 2))
    for sx in (-1, 1):
        rbox(bm, (sx * 0.40, cf.REAR_DECK[1] - 0.0005, (zs0 + zs1) / 2), (0.085, 0.003, 0.045), 0.004, mat=1)
    finish("car_parcel_shelf", bm, [ms["carpet"], ms["plastic_black"]], parent, smooth_angle=45.0)


# ---------------------------------------------------------------------------
# Door trims
# ---------------------------------------------------------------------------
def _trim_face_x(y, armrest):
    """Inboard face of the trim (|x|) at height y."""
    if y > 0.955:
        return 0.735 + (y - 0.955) * 0.9
    if armrest and 0.60 < y < 0.70:
        return 0.735
    return 0.742 if y > 0.62 else 0.748


def build_door_trim(parent, side, door):
    """Inner trim panel of one door, parented to the door's hinge pivot (call it with the door closed)."""
    ms = materials()
    mats = [ms["plastic"], ms["fabric"], ms["plastic_black"], ms["chrome"], ms["carpet"]]
    sx = -1 if side == "left" else 1
    z0, z1 = cf.FRONT_DOOR_Z if door == "front" else cf.REAR_DOOR_Z
    z0, z1 = z0 + 0.02, z1 - 0.02
    y0, y1 = cf.SILL_Y + 0.10, cf.BELT_Y_FRONT + 0.008
    arch_c = (cf.REAR_AXLE_Z, cf.WHEEL_Y)
    arch_r = cf.ARCH_RADIUS + 0.04

    def rear_edge(y):
        if door == "rear":
            dy = y - arch_c[1]
            if abs(dy) < arch_r:
                return min(z1, arch_c[0] - math.sqrt(arch_r ** 2 - dy ** 2))
        return z1

    bm = gw.new_bm()
    ny, nz = 26, 22
    ys = list(np.linspace(y0, y1, ny))
    front, back = [], []
    for y in ys:
        ze = rear_edge(y)
        row_f, row_b = [], []
        for i in range(nz):
            z = z0 + (ze - z0) * i / (nz - 1)
            fx = _trim_face_x(y, False)
            # Soften the edges: the panel curls outboard to meet the door frame
            ez = min(z - z0, ze - z) / 0.03
            ey = min(y - y0, y1 - y) / 0.03
            curl = 0.018 * max(0.0, 1 - min(1.0, ez)) ** 2 + 0.018 * max(0.0, 1 - min(1.0, ey)) ** 2
            row_f.append((sx * (fx + curl), y, z))
            row_b.append((sx * (fx + 0.045), y, z))
        front.append(row_f)
        back.append(row_b)
    uvl = bm.loops.layers.uv.verify()
    vf = [[bm.verts.new(V(p)) for p in row] for row in front]
    vb = [[bm.verts.new(V(p)) for p in row] for row in back]
    for j in range(ny - 1):
        for i in range(nz - 1):
            for grid, flip in ((vf, False), (vb, True)):
                q = (grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i])
                f = bm.faces.new(q[::-1] if flip else q)
                f.smooth = True
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uvl].uv = (-co.y * 2.0, co.z * 2.0)
    for j in range(ny - 1):
        for i in (0, nz - 1):
            q = (vf[j][i], vf[j + 1][i], vb[j + 1][i], vb[j][i])
            bm.faces.new(q if i == 0 else q[::-1])
    for j in (0, ny - 1):
        for i in range(nz - 1):
            q = (vf[j][i], vb[j][i], vb[j][i + 1], vf[j][i + 1])
            bm.faces.new(q if j == 0 else q[::-1])

    zl = z1 - z0
    fxm = 0.742
    # Cloth insert across the upper panel
    rbox(bm, (sx * (fxm - 0.004), 0.83, z0 + zl * 0.52), (0.008, 0.085, zl * 0.40), 0.007, mat=1, flat=(1, 2, 4))
    # Armrest with the pull cup, and the window crank below its front
    arm_z = z0 + zl * (0.55 if door == "front" else 0.45)
    rbox(bm, (sx * 0.700, 0.665, arm_z), (0.040, 0.030, zl * 0.24), 0.022, mat=0, flat=(1, 1, 3))
    rbox(bm, (sx * 0.668, 0.693, arm_z - zl * 0.05), (0.014, 0.004, 0.05), 0.003, mat=2)
    crank_base = (sx * 0.735, 0.74, z0 + zl * 0.30)
    gw.bm_cyl(bm, crank_base, (sx * 0.715, 0.74, z0 + zl * 0.30), 0.022, mat=2, segs=20)
    arm_end = (sx * 0.712, 0.74 - 0.055, z0 + zl * 0.30 + 0.035)
    beam(bm, (sx * 0.713, 0.74, z0 + zl * 0.30), arm_end, 0.006, 0.004, 0.003, mat=3, up_hint=(sx, 0, 0))
    gw.bm_cyl(bm, arm_end, (sx * 0.682, arm_end[1], arm_end[2]), 0.009, mat=2, segs=14)
    # Inside handle in a recessed chrome bezel near the front, the lock knob at the rear of the sill
    hz = z0 + 0.13
    rbox(bm, (sx * 0.737, 0.865, hz), (0.006, 0.022, 0.055), 0.005, mat=2)
    rbox(bm, (sx * 0.7415, 0.865, hz + 0.004), (0.003, 0.015, 0.038), 0.003, mat=2)  # finger pocket behind the lever
    gw.bm_cyl(bm, (sx * 0.745, y1 - 0.01, z1 - 0.08), (sx * 0.745, y1 + 0.022, z1 - 0.08), 0.0045, mat=2, segs=10)
    # Speaker grille (front doors) or ashtray (rear), and the carpeted lower kick strip with a map pocket
    if door == "front":
        gc = (sx * 0.742, 0.42, z0 + zl * 0.25)
        gw.bm_cyl(bm, gc, (sx * 0.733, 0.42, gc[2]), 0.068, mat=2, segs=32)
        for r in (0.020, 0.036, 0.052):
            gw.bm_lathe(bm, (sx * 0.733, 0.42, gc[2]), (-sx, 0, 0), [(r, -0.0004), (r + 0.003, 0.0006), (r + 0.006, -0.0004)], mat=0, segs=32)
        rbox(bm, (sx * 0.728, 0.40, z0 + zl * 0.66), (0.016, 0.06, zl * 0.25), 0.008, mat=0, flat=(1, 1, 3))
    else:
        rbox(bm, (sx * 0.738, 0.80, z0 + zl * 0.75), (0.008, 0.02, 0.045), 0.006, mat=2)
    beam(bm, (sx * 0.746, 0.31, z0 + 0.03), (sx * 0.746, 0.31, rear_edge(0.31) - 0.03), 0.06, 0.008, 0.006, mat=4, up_hint=(sx, 0, 0), flat=(1, 1, 4))

    tag = 'fl' if (side, door) == ('left', 'front') else 'fr' if door == 'front' else 'rl' if side == 'left' else 'rr'
    # Inside release lever, its own node pivoting about local y at its front end; it pulls toward the cabin
    pivot = (sx * 0.731, 0.865, hz - 0.048)
    lb = gw.new_bm()
    rbox(lb, (sx * 0.731, 0.865, hz - 0.008), (0.0045, 0.0095, 0.040), 0.003, mat=0)
    rbox(lb, (sx * 0.7265, 0.865, hz + 0.028), (0.0035, 0.0085, 0.006), 0.0025, mat=0)  # the lip the fingers hook
    finish(f"car_door_handle_inner_{tag}", lb, [ms["chrome"]], parent, origin=pivot, smooth_angle=40.0)
    INNER_HANDLES[tag] = {"node": f"car_door_handle_inner_{tag}", "axis": "y", "pullDeg": round(-sx * 28.0, 1)}
    name = f"car_door_trim_{tag}"
    return finish(name, bm, mats, parent, smooth_angle=40.0,
                  colors=lambda g: np.clip(np.ones((len(g), 3)) * (0.97 + 0.06 * _hash_noise(g, 11.0, 2.0)[:, None]), 0, 1))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def build_interior(parent):
    materials()
    root = group("car_interior", parent)
    build_dashboard(root)
    build_steering(root)
    build_pedals(root)
    build_console(root)
    build_seats(root)
    build_belts(root)
    build_floor(root)
    build_headliner(root)
    build_trims(root)
    missing = [n for n in INTERIOR_NODES if n not in bpy.data.objects]
    assert not missing, f"missing interior nodes: {missing}"
    return root


def _stand_in_shell(parent):
    """Gray body stand-in for the preview only: roof, firewall, sides with the openings, windshield frame."""
    m = gw.pbr_material("_shell", base=(0.45, 0.46, 0.48), roughness=0.5)
    bm = gw.new_bm()
    gw.bm_box(bm, (0, 1.37, 0.35), (1.62, 0.03, 0.95), mat=0)
    gw.bm_box(bm, (0, 0.62, -0.99), (1.6, 0.75, 0.05), mat=0)
    gw.bm_box(bm, (0, 0.22, 0.25), (1.62, 0.04, 2.5), mat=0)
    for sx in (-1, 1):
        if sx > 0:
            gw.bm_box(bm, (0.80, 0.60, 0.25), (0.04, 0.75, 2.3), mat=0)
        else:
            gw.bm_box(bm, (-0.80, 0.60, 0.80), (0.04, 0.75, 1.2), mat=0)
        gw.bm_box(bm, (sx * 0.62, 1.32, 0.35), (0.05, 0.08, 0.95), mat=0)
    gw.bm_box(bm, (0, 0.98, 1.47), (1.6, 0.05, 0.12), mat=0)
    gw.obj_from_bm("_shell", bm, [m], parent=parent)


def main():
    gw.reset_scene()
    root = gw.empty("_car")
    build_interior(root)
    # Door pivots: all four closed except the driver's, swung 62 degrees for the preview
    for side, door in (("left", "front"), ("right", "front"), ("left", "rear"), ("right", "rear")):
        sx = -1 if side == "left" else 1
        hz = cf.DOOR_HINGE_Z if door == "front" else cf.REAR_DOOR_Z[0] - 0.01
        piv = gw.empty(f"_pivot_{side}_{door}", (sx * cf.DOOR_HINGE_HALF_X, 0.6, hz), root)
        build_door_trim(piv, side, door)
        if (side, door) == ("left", "front"):
            piv.rotation_euler = (0, 0, math.radians(-62))
    _stand_in_shell(root)
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("_") for p in o.data.polygons)
    print(f"[interior] triangles {tris}")
    for o in bpy.data.objects:
        if o.type == "MESH":
            print(f"[interior] {o.name}: {sum(len(p.vertices) - 2 for p in o.data.polygons)}")
    imgs = sorted({(im.name, tuple(im.size)) for im in bpy.data.images})
    print("[interior] images", imgs)
    out = os.environ.get("EPIPHANY_INTERIOR_PREVIEW", "/tmp/claude-1000/car_interior")
    views = {
        "door": ((-1.45, 1.45, -0.15), (-0.3, 0.8, -0.45), 22),
        "ignition": ((cf.IGNITION[0] + 0.25, cf.IGNITION[1] + 0.10, cf.IGNITION[2] + 0.22), cf.IGNITION, 40),
        "driver": ((cf.DRIVER_X + 0.02, 1.13, -0.03), (cf.DRIVER_X, 0.86, -0.63), 32),
        "rear": ((0.0, 1.20, 1.35), (0.0, 0.75, -0.6), 20),
        "trim": ((-1.55, 1.25, 0.45), (-1.30, 0.68, -0.45), 26),
    }
    only = os.environ.get("EPIPHANY_VIEWS")
    lights = [((-1.6, 1.8, -0.4), 260, (1.0, 0.95, 0.88), 0.4), ((0.2, 1.25, 0.3), 30, (1.0, 0.97, 0.92), 0.1), ((0.25, 0.95, -0.15), 12, (1.0, 0.97, 0.92), 0.05),
              ((-0.3, 2.2, -1.6), 200, (0.9, 0.95, 1.0), 0.6)]
    for name, (cam, look, lens) in views.items():
        if only and name not in only.split(","):
            continue
        gw.preview_render(f"{out}_{name}.png", cam, look, lights, lens=lens, size=(960, 640), samples=28)


if __name__ == "__main__":
    main()
