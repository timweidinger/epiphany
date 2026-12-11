#!/usr/bin/env python3
"""
Epiphany Act 1 sedan builder (Blender 5.2): the Meridian Alder, a late-1990s compact family sedan.

Run:   blender --background --python tools/blender/garage_car.py
Writes assets/garage_car.glb and assets/garage_car.json (node contract).
Env:   EPIPHANY_PREVIEW=/path/prefix renders previews; EPIPHANY_VIEWS=a,b limits them; EPIPHANY_NO_EXPORT=1 skips
       export; EPIPHANY_CAR_SUBD sets the body's subdivision level (3 for export).

The body skin comes from car_body.py, the engine bay from car_engine.py and the cabin from car_interior.py,
all against the numbers in car_frame.py. Every brand on the car is invented (Meridian, Alder).
"""

import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_body  # noqa: E402
import car_engine  # noqa: E402
import car_frame as cf  # noqa: E402
import car_interior  # noqa: E402
import car_paint  # noqa: E402
import gw_common as gw  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "garage_car.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "garage_car.json")

# Where the car stands in the garage (root position, glTF). Nose toward the back wall, square to the room: 0.90 m
# of floor ahead of the nose, 0.90 m beside the driver's side (0.66 m at the mirror), 0.84 m behind it, and 0.56 m
# from the passenger front corner to the bench's vise end once garage_world.js moves the bench group.
CAR_POS = (-1.65, 0.0, -0.04)

ARCH_PANELS = {"fender_l", "fender_r", "bumper_f", "bumper_r", "body", "door_rl", "door_rr", "strip_f", "strip_r",
               "molding_rl", "molding_rr"}
GLASS = {"glass_windshield": (0.004, 0.004, True), "glass_rear": (0.004, 0.004, True),
         "glass_fl": (0.014, 0.006, False), "glass_fr": (0.014, 0.006, False),
         "glass_rl": (0.014, 0.006, False), "glass_rr": (0.014, 0.006, False)}
TRIM_PANELS = {"pillar_b_l", "pillar_b_r", "cowl", "grille_surround"}


def b2g(co):
    return (co.x, co.z, -co.y)


def V(p):
    return Vector(gw.g2b(*p))


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def _grain_normal(size, cells, seed, depth):
    return gw.np_image(f"_grain_{seed}", gw.height_to_normal(gw.fbm((size, size), cells, seed, 3, periodic=True) * depth, 1.0), "Non-Color")


def _tread_maps(size=512):
    """Tire tread: lateral sipes and blocks between four circumferential grooves (u around, v across)."""
    v = np.linspace(0, 1, size, endpoint=False)[:, None]
    u = np.linspace(0, 1, size * 2, endpoint=False)[None, :]
    blocks = (np.sin(u * 2 * math.pi * 72 + 2.2 * np.abs(v - 0.5) * 2 * math.pi * 0.25) > -0.6).astype(np.float32)
    sipes = 1.0 - 0.6 * (np.abs(np.sin(u * 2 * math.pi * 216 + 3 * v)) < 0.08)
    crown = ((v > 0.20) & (v < 0.80)).astype(np.float32)
    h = 1.0 - crown * (1.0 - blocks * sipes)
    h = h * (0.94 + 0.06 * gw.fbm((size, size * 2), 40, 7, 3))
    nrm = gw.height_to_normal(h * 0.0012, 1.0)
    col = np.repeat((0.035 + 0.02 * h)[:, :, None], 3, axis=2)
    return gw.np_image("gw_car_tire_color", col), gw.np_image("gw_car_tire_normal", nrm, "Non-Color")


def _rib_normal(name, size, ribs, amp, vertical):
    """Tiling normal map of parallel prism ribs: vertical flutes (slope along u) or horizontal ribs (along v)."""
    t = (np.arange(size) + 0.5) / size
    slope = amp * np.sin(2 * np.pi * ribs * t)
    nrm = np.zeros((size, size, 3), np.float32)
    if vertical:
        nrm[..., 0] = slope[None, :]
    else:
        nrm[..., 1] = slope[:, None]
    nrm[..., 2] = 1.0
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return gw.np_image(name, nrm * 0.5 + 0.5, "Non-Color")


def _front_uv(bm, tile):
    """UVs projected on the car's front or rear plane (Blender x and z), one texture tile per 'tile' meters."""
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x / tile, lp.vert.co.z / tile)


def build_materials():
    m = {}
    m["paint"] = gw.pbr_material("_car_paint_placeholder", base=(0.020, 0.072, 0.050))  # replaced by car_paint's bake
    m["paint_inner"] = gw.pbr_material("gw_car_paint_inner", base=(0.022, 0.070, 0.050), roughness=0.5, metallic=0.4)
    m["paint_inner_vc"] = gw.pbr_material("gw_car_paint_inner_dirty", base=(1, 1, 1), roughness=0.55, metallic=0.35,
                                          vertex_color=True)
    m["paint_inner_vc_2s"] = gw.pbr_material("gw_car_paint_inner_dirty_2s", base=(1, 1, 1), roughness=0.55, metallic=0.35,
                                              vertex_color=True, double_sided=True)
    m["gap"] = gw.pbr_material("gw_car_gap", base=(0.018, 0.020, 0.022), roughness=0.75, double_sided=True)
    m["glass"] = gw.pbr_material("gw_car_glass", base=(0.68, 0.80, 0.75), roughness=0.03, metallic=1.0, coat=1.0,
                                 transmission=1.0, ior=1.52, double_sided=True)
    m["frit"] = gw.pbr_material("gw_car_glass_frit", base=(0.012, 0.012, 0.014), roughness=0.10, double_sided=True)
    m["trim"] = gw.pbr_material("gw_car_trim_black", normal=_grain_normal(256, 60, 3, 0.0004), base=(0.030, 0.030, 0.032),
                                roughness=0.62)
    m["trim_skin"] = gw.pbr_material("gw_car_trim_black_skin", base=(0.020, 0.020, 0.022), roughness=0.30)
    m["jamb"] = gw.pbr_material("gw_car_door_jamb", base=(0.022, 0.070, 0.050), roughness=0.5, metallic=0.4, double_sided=True)
    m["rubber_2s"] = gw.pbr_material("gw_car_weatherstrip", base=(0.013, 0.013, 0.015), roughness=0.78, double_sided=True)
    m["rubber"] = gw.pbr_material("gw_car_rubber_seal", base=(0.014, 0.014, 0.016), roughness=0.82)
    # Fluted clear automotive headlamp lens and beveled SAE amber corner marker lens
    m["lens"] = gw.pbr_material("gw_car_headlamp_lens", normal=_rib_normal("gw_car_lens_flutes", 256, 18, 0.34, True),
                                base=(0.88, 0.92, 0.90), roughness=0.04, metallic=0.18, coat=1.0, transmission=1.0, ior=1.49,
                                double_sided=True)
    m["amber_lens"] = gw.pbr_material("gw_car_corner_lens", normal=_rib_normal("gw_car_corner_flutes", 256, 22, 0.36, True),
                                      base=(0.58, 0.16, 0.008), roughness=0.04, metallic=0.25, coat=1.0, transmission=0.9, ior=1.49,
                                      double_sided=True)
    m["condenser"] = gw.pbr_material("gw_car_condenser", normal=_rib_normal("gw_car_condenser_fins", 128, 32, 0.9, False),
                                     base=(0.05, 0.05, 0.05), roughness=0.55, metallic=0.6)
    m["reflector"] = gw.pbr_material("gw_car_chrome_reflector", base=(0.95, 0.96, 0.97), roughness=0.06, metallic=1.0)
    m["amber"] = gw.pbr_material("gw_car_lamp_amber", base=(0.76, 0.26, 0.018), roughness=0.14, metallic=0.85)
    m["housing"] = gw.pbr_material("gw_car_lamp_housing", base=(0.010, 0.011, 0.013), roughness=0.52, double_sided=True)
    m["tail_red"] = gw.pbr_material("gw_car_taillamp_lens", normal=_rib_normal("gw_car_tail_prisms", 128, 8, 0.6, False),
                                    base=(0.62, 0.015, 0.02), roughness=0.04, transmission=0.85, ior=1.49, double_sided=True)
    m["tail_back"] = gw.pbr_material("gw_car_taillamp_reflector", base=(0.55, 0.05, 0.05), roughness=0.15, metallic=0.85)
    m["bulb"] = gw.pbr_material("gw_car_bulb_glass", base=(0.95, 0.95, 0.9), roughness=0.05, transmission=0.9)
    m["chrome"] = gw.pbr_material("gw_car_chrome", base=(0.90, 0.90, 0.92), roughness=0.10, metallic=1.0)
    m["mirror"] = gw.pbr_material("gw_car_mirror_glass", base=(0.85, 0.86, 0.88), roughness=0.02, metallic=1.0)
    tc, tn = _tread_maps()
    m["tire"] = gw.pbr_material("gw_car_tire", color=tc, normal=tn, base=(0.04, 0.04, 0.04), roughness=0.88)
    m["hubcap"] = gw.pbr_material("gw_car_wheel_cover", base=(0.40, 0.41, 0.42), roughness=0.38, metallic=0.5)
    m["steel"] = gw.pbr_material("gw_car_steel_dark", base=(0.16, 0.13, 0.11), roughness=0.7, metallic=0.6)
    m["rod"] = gw.pbr_material("gw_car_prop_rod", base=(0.018, 0.018, 0.019), roughness=0.42)
    m["under"] = gw.pbr_material("gw_car_underbody", base=(0.06, 0.055, 0.05), roughness=0.85, double_sided=True)
    m["liner"] = gw.pbr_material("gw_car_wheelhouse_liner", normal=_grain_normal(256, 30, 11, 0.0008),
                                 base=(0.035, 0.033, 0.031), roughness=0.8, double_sided=True)
    m["felt"] = gw.pbr_material("gw_car_hood_insulation", normal=_grain_normal(512, 140, 13, 0.0015),
                                base=(1, 1, 1), roughness=0.95, vertex_color=True)
    m["plate"] = gw.pbr_material("gw_car_plate", base=(0.86, 0.86, 0.84), roughness=0.4)
    m["plate_ink"] = gw.pbr_material("gw_car_plate_ink", base=(0.03, 0.06, 0.22), roughness=0.4)
    return m


PANEL_MAT = {"pillar_b_l": "trim_skin", "pillar_b_r": "trim_skin", "cowl": "trim_skin", "strip_f": "trim_skin",
             "strip_r": "trim_skin", "molding_fl": "trim_skin", "molding_fr": "trim_skin", "molding_rl": "trim_skin", "molding_rr": "trim_skin",
             "intake": "gap"}


# ---------------------------------------------------------------------------
# Panel finishing
# ---------------------------------------------------------------------------
def _boundary_inward(bm):
    bm.normal_update()
    out = {}
    for v in bm.verts:
        if not v.is_boundary:
            continue
        inward = Vector((0, 0, 0))
        for f in v.link_faces:
            inward += f.calc_center_median() - v.co
        inward -= v.normal * inward.dot(v.normal)
        if inward.length > 1e-9:
            inward.normalize()
        out[v] = inward
    return out


def inset_sheet(bm, push, shrink):
    """Pull the boundary in by 'shrink' and move the whole sheet in along its normals by 'push'."""
    inward = _boundary_inward(bm)
    normals = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        v.co += inward.get(v, Vector()) * shrink - normals[v] * push


def finish_glass(bm, push, shrink, frit):
    inset_sheet(bm, push, shrink)
    if frit:
        ring0 = {v for v in bm.verts if v.is_boundary}
        ring1 = {e.other_vert(v) for v in ring0 for e in v.link_edges}
        frit_verts = ring0 | ring1
        for f in bm.faces:
            if any(v in frit_verts for v in f.verts):
                f.material_index = 1


def build_window_weatherstrip(bm_src, name, mat_rubber, root, push, width=0.013, depth=0.016):
    """Crisp black EPDM rubber perimeter weatherstrip channel framing a window opening."""
    bm = bm_src.copy()
    inward = _boundary_inward(bm)
    ring = set(inward)
    normals = {v: v.normal.copy() for v in ring}
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in ring], context="VERTS")
    bmesh.ops.delete(bm, geom=list(bm.faces), context="FACES_ONLY")
    # Save original aperture positions before offsetting the starting ring
    origin_pos = {v: v.co.copy() for v in ring}
    root_of = {v: v for v in ring}
    for v in ring:
        v.co = origin_pos[v] - inward[v] * 0.002 - normals[v] * 0.001
    cur = list(bm.edges)
    # Profile steps: outer reveal bead -> inner lip down to glass -> recessed glass channel
    steps = [
        (width * 0.45, -0.0018),
        (width, push - 0.0012),
        (width * 0.40, push + depth),
        (-0.002, push + depth * 0.65),
    ]
    for in_off, out_push in steps:
        res = car_body._extrude_ring(bm, cur)
        for v, src in res.items():
            r = root_of[src]
            root_of[v] = r
            # Thicken the bottom beltline wiper strip slightly on side windows
            w_mult = 1.35 if ("glass_f" in name or "glass_r" in name) and origin_pos[r].z < 1.02 else 1.0
            v.co = origin_pos[r] + inward[r] * (in_off * w_mult) - normals[r] * out_push
        cur = [e for e in bm.edges if all(v in res for v in e.verts)]
    return gw.obj_from_bm("car_seal_" + name, bm, [mat_rubber], parent=root, smooth_angle=45.0)


def _windshield_st(x, y):
    """(across, up the glass) coordinates on the windshield from glTF x and height: the glass rises about 2.17 m
    along its slope per meter of height."""
    return x, (y - cf.COWL[1]) * 2.17


WIPERS = ((-0.33, 0.50, 98.0), (0.12, 0.46, 88.0))  # pivot x, blade reach, sweep in degrees


def _windshield_grime_image(size=512):
    """RGBA film on the outside of the windshield: road dust thickest at the base and the edges, the two cleaner
    fans the blades sweep with a streak along each fan's rim, and dried water spots."""
    u = (np.arange(size) + 0.5) / size
    x, sv = np.meshgrid(u * 1.6 - 0.8, u * 1.0)
    a = 0.045 + 0.05 * car_paint.fbm3(np.stack([x * 3, sv * 3, np.zeros_like(x)], -1).reshape(-1, 3), 0.5, 7, 3).reshape(x.shape)
    a += 0.10 * np.clip(1 - sv / 0.10, 0, 1) + 0.07 * np.clip((np.abs(x) - 0.60) / 0.12, 0, 1)
    for px, reach, sweep in WIPERS:
        dx, ds = x - px, sv + 0.01
        r, ang = np.hypot(dx, ds), np.degrees(np.arctan2(ds, dx))
        inside = (r > 0.07) & (r < 0.07 + reach) & (ang > 1.0) & (ang < sweep)
        a = np.where(inside, a * 0.25, a)
        rim = np.exp(-((r - 0.07 - reach) / 0.006) ** 2) * ((ang > 1.0) & (ang < sweep))
        a += 0.10 * rim
    rng = np.random.default_rng(17)
    for _ in range(320):
        cx, cy, rr = rng.uniform(0, size, 2).tolist() + [rng.uniform(1.0, 3.2)]
        yy, xx = np.ogrid[:size, :size]
        a += 0.10 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (rr * rr))
    img = np.empty((size, size, 4), dtype=np.float32)
    img[:, :, :3] = gw.srgb_to_lin(np.array([0.60, 0.56, 0.48]))
    img[:, :, 3] = np.clip(a, 0, 0.5)
    return img


def build_windshield_grime(bm, push, shrink, root):
    inset_sheet(bm, push - 0.0012, shrink)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.material_index = 0
        for lp in f.loops:
            g = b2g(lp.vert.co)
            x, sv = _windshield_st(g[0], g[1])
            lp[uv].uv = ((x + 0.8) / 1.6, sv)
    mat = gw.pbr_material("gw_car_windshield_grime", color=gw.np_image("gw_car_windshield_grime", _windshield_grime_image()),
                          alpha=True, roughness=0.85)
    gw.obj_from_bm("car_glass_windshield_grime", bm, [mat], parent=root, smooth_angle=60.0, recalc=False)


PAINT_BASE = np.array([0.020, 0.072, 0.050])  # linear; dark green metallic
PRIMER = np.array([0.105, 0.105, 0.100])  # linear; gray primer


def build_jamb(bm, mats, root):
    """The driver's door opening in the body: painted jamb walls with a rubber weatherstrip band, 4 mm outside the
    door's outline, so the opening reads as a real aperture when the door swings."""
    inward = _boundary_inward(bm)
    ring = set(inward)
    normals = {v: v.normal.copy() for v in ring}
    for v in ring:
        v.co -= inward[v] * 0.004
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in ring], context="VERTS")
    bmesh.ops.delete(bm, geom=list(bm.faces), context="FACES_ONLY")
    root_of = {v: v for v in ring}
    cur = list(bm.edges)
    for depth, mat in ((0.016, 0), (0.042, 1), (0.105, 0)):
        res = car_body._extrude_ring(bm, cur)
        for v, src in res.items():
            r = root_of[src]
            root_of[v] = r
            v.co = r.co - normals[r] * depth - inward[r] * (0.012 if depth > 0.05 else 0.0)
        for f in {f for v in res for f in v.link_faces}:
            f.material_index = mat
        cur = [e for e in bm.edges if all(v in res for v in e.verts)]
    gw.obj_from_bm("car_door_opening_fl", bm, [mats["jamb"], mats["rubber_2s"]], parent=root, smooth_angle=50.0)


def build_skin(mats, root):
    skin = car_body.subdivided_skin(levels=int(os.environ.get("EPIPHANY_CAR_SUBD", "3")))
    panels = car_body.split_panels(skin, unions={"opening_fl": ["door_fl", "glass_fl", "molding_fl"]})
    build_jamb(panels.pop("opening_fl"), mats, root)
    objs, raw = {}, {}
    for name, bm in panels.items():
        if name in ARCH_PANELS:
            car_body.cut_arches(bm)
        if name in GLASS:
            push, shrink, frit = GLASS[name]
            objs["seal_" + name] = build_window_weatherstrip(
                bm, name, mats["rubber_2s"], root, push,
                width=0.015 if name.startswith("glass_f") or name.startswith("glass_r") else 0.012,
                depth=0.018 if name.startswith("glass_f") or name.startswith("glass_r") else 0.014,
            )
            if name == "glass_windshield":
                build_windshield_grime(bm.copy(), push, shrink, root)
            finish_glass(bm, push, shrink, frit)
            objs[name] = gw.obj_from_bm("car_" + name, bm, [mats["glass"], mats["frit"]], parent=root, smooth_angle=60.0, recalc=False)
            continue
        if name.startswith(("headlamp", "taillamp", "grille")) and name != "grille_surround":
            raw[name] = bm
            continue
        if name == "hood":
            raw["hood_skin_src"] = bm.copy()
        depth = 0.055 if name.startswith("door") else 0.022
        car_body.roll_edges(bm, depth=depth, gap=0.0016 if name.startswith(("strip", "molding")) else 0.0022)
        mat = mats[PANEL_MAT.get(name, "paint")]
        oname = "car_hood_skin" if name == "hood" else ("car_door_skin_" + name[5:] if name.startswith("door_") else "car_" + name)
        # Keep exterior sheet-metal smooth across <= 35 deg curvature while splitting cleanly at 90-deg rolled flanges
        # and wheel-arch returns so return faces never pull outer-skin vertex normals into dark shading creases.
        obj = gw.obj_from_bm(oname, bm, [mat, mats["gap"]], parent=root, smooth_angle=35.0, recalc=False)
        wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        wn.weight = 50
        wn.keep_sharp = True
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=wn.name)
        obj.select_set(False)
        objs[name] = obj
    painted = [o for o in objs.values() if mats["paint"] in list(o.data.materials)]
    mats["paint"] = car_paint.bake_paint(painted, mats["paint"])
    return objs, raw


# ---------------------------------------------------------------------------
# Lamps and grille
# ---------------------------------------------------------------------------
def _avg_normal(bm):
    bm.normal_update()
    n = Vector()
    for f in bm.faces:
        n += f.normal * f.calc_area()
    return n.normalized()


def _build_parabolic_bowl(bm, center_g, aim_g, r_outer, depth, mat_refl, mat_bezel, segs=20):
    """Recessed multi-reflector parabolic chrome bowl with stepped optical facets and a dark outer collar."""
    # Stepped multi-reflector profile: back apex -> 4 parabolic steps -> outer chrome lip -> dark collar
    prof = [(0.0, -depth), (r_outer * 0.24, -depth * 0.94), (r_outer * 0.25, -depth * 0.90),
            (r_outer * 0.50, -depth * 0.72), (r_outer * 0.52, -depth * 0.66),
            (r_outer * 0.76, -depth * 0.38), (r_outer * 0.78, -depth * 0.31),
            (r_outer * 0.96, -depth * 0.06), (r_outer, 0.0)]
    gw.bm_lathe(bm, center_g, aim_g, prof, mat=mat_refl, segs=segs)
    collar = [(r_outer * 0.98, 0.001), (r_outer * 1.14, 0.002), (r_outer * 1.14, -depth * 0.30), (r_outer * 0.98, -depth * 0.30)]
    gw.bm_lathe(bm, center_g, aim_g, collar, mat=mat_bezel, segs=segs)


def build_lamp(bm, name, mats, root, kind):
    """Recessed automotive lamp assembly: dark bezel housing, parabolic multi-reflector bowls, bulb cap, and fluted lens."""
    n = _avg_normal(bm)
    if kind == "head":
        sx = -1.0 if name.endswith("_l") else 1.0
        depth = 0.095
        split_x = 0.605
        # Deep dark molded housing tub with side walls and dark perimeter bezel lip
        housing = bm.copy()
        for v in housing.verts:
            v.co -= n * depth
        edges = [e for e in housing.edges if e.is_boundary]
        res = bmesh.ops.extrude_edge_only(housing, edges=edges)
        for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
            v.co += n * (depth - 0.003)
        for f in housing.faces:
            f.material_index = 2  # dark satin ABS housing interior

        # Compute actual centers of main headlamp (|x| <= split_x) and corner turn signal (|x| > split_x)
        main_vs = [v.co for v in bm.verts if abs(v.co.x) <= split_x]
        turn_vs = [v.co for v in bm.verts if abs(v.co.x) > split_x]
        main_c = sum(main_vs, Vector()) / max(1, len(main_vs))
        turn_c = sum(turn_vs, Vector()) / max(1, len(turn_vs))
        main_xs = [v.x for v in main_vs]
        main_zs = [v.z for v in main_vs]
        main_w = max(main_xs) - min(main_xs)
        main_h = max(main_zs) - min(main_zs)

        # Forward aim direction in glTF coords (facing -z front, slightly outboard on corner)
        aim_main = (sx * 0.08, -0.02, -0.996)
        aim_turn = (sx * 0.58, -0.02, -0.814)

        # Primary low/high-beam parabolic multi-reflector chrome bowl (seated cleanly inside the main headlamp cavity)
        bowl_y_gl = main_c.z - 0.010
        bowl_main_b = Vector((sx * 0.512, main_c.y, bowl_y_gl)) - n * 0.032
        r_main = min(0.050, main_h * 0.31)
        _build_parabolic_bowl(housing, b2g(bowl_main_b), aim_main, r_main, 0.050, mat_refl=0, mat_bezel=2, segs=22)

        # Secondary inboard high-beam / parking reflector cup beside the main bowl
        bowl_in_b = Vector((sx * 0.432, main_c.y, bowl_y_gl)) - n * 0.034
        r_in = min(0.032, main_h * 0.23)
        _build_parabolic_bowl(housing, b2g(bowl_in_b), aim_main, r_in, 0.034, mat_refl=0, mat_bezel=2, segs=16)

        # Internal dark vertical divider wall tucked strictly inside the housing cavity (never poking above the fender)
        div_y_b = main_c.y - n.y * 0.052
        gw.bm_box(housing, (sx * split_x, bowl_y_gl - 0.004, -div_y_b), (0.008, main_h * 0.58, 0.052), mat=2, bevel=0.0015, segs=1)

        # Corner turn-signal recessed reflector cup and amber bulb inside dark bezel housing
        turn_cup_b = Vector((turn_c.x, turn_c.y, bowl_y_gl)) - n * 0.032
        _build_parabolic_bowl(housing, b2g(turn_cup_b), aim_turn, 0.030, 0.030, mat_refl=0, mat_bezel=2, segs=16)
        # Amber corner bulb inside the mini reflector cup
        t_bulb_g = b2g(turn_cup_b - Vector((sx * 0.010, 0.014, 0.0)))
        gw.bm_lathe(housing, t_bulb_g, aim_turn,
                    [(0.0, -0.008), (0.008, -0.004), (0.010, 0.008), (0.006, 0.016), (0.0, 0.018)], mat=1, segs=14)

        hmats = [mats["reflector"], mats["amber"], mats["housing"], mats["reflector"]]
        gw.obj_from_bm(name + "_housing", housing, hmats, parent=root, smooth_angle=42.0, recalc=False)

        # Single-layer curved outer lens with dark perimeter bezel gasket and dark divider line
        inset_sheet(bm, 0.004, 0.004)
        boundary_vs = {v for v in bm.verts if v.is_boundary}
        for f in bm.faces:
            c = f.calc_center_median()
            ax = abs(c.x)
            if any(v in boundary_vs for v in f.verts) or abs(ax - split_x) < 0.009:
                f.material_index = 2  # dark molded bezel frame around lens perimeter and chamber divider
            elif ax > split_x:
                f.material_index = 1  # beveled translucent amber corner marker lens
            else:
                f.material_index = 0  # fluted clear headlamp lens glass
        # Recess the amber corner section slightly inside its dark housing bezel for crisp beveled depth
        for v in bm.verts:
            if abs(v.co.x) > split_x + 0.005:
                v.co -= n * 0.0035
        _front_uv(bm, 0.055)
        lmats = [mats["lens"], mats["amber_lens"], mats["housing"]]
        gw.obj_from_bm(name + "_lens", bm, lmats, parent=root, smooth_angle=50.0, recalc=False)

        # H4 halogen bulb and chrome glare-shield cap centered at the main parabolic focal point
        bulb_base_g = b2g(bowl_main_b)
        aim_v = Vector(aim_main).normalized()
        bbm = gw.new_bm()
        # Dark metallic bulb socket collar at back of bowl
        gw.bm_lathe(bbm, tuple(Vector(bulb_base_g) - aim_v * 0.056), aim_main,
                    [(0.0, 0.0), (0.014, 0.0), (0.014, 0.008), (0.010, 0.012), (0.0, 0.012)], mat=2, segs=16)
        # Clear glass H4 halogen envelope
        gw.bm_lathe(bbm, tuple(Vector(bulb_base_g) - aim_v * 0.044), aim_main,
                    [(0.0, 0.0), (0.0085, 0.002), (0.0090, 0.020), (0.0055, 0.030), (0.0, 0.032)], mat=0, segs=16)
        # Chrome glare-shield bulb cap suspended in front of the bulb tip on 3 thin support legs
        cap_origin = Vector(bulb_base_g) - aim_v * 0.008
        gw.bm_lathe(bbm, tuple(cap_origin), aim_main,
                    [(0.0, 0.010), (0.011, 0.009), (0.0145, 0.004), (0.0145, -0.007), (0.013, -0.007), (0.013, 0.003), (0.0, 0.008)],
                    mat=1, segs=18)
        u_leg = aim_v.orthogonal().normalized()
        w_leg = aim_v.cross(u_leg).normalized()
        for k in range(3):
            ang = k * 2.0 * math.pi / 3.0 + 0.5
            rad_dir = u_leg * math.cos(ang) + w_leg * math.sin(ang)
            p_cap = cap_origin + rad_dir * 0.0135 - aim_v * 0.006
            p_back = Vector(bulb_base_g) - aim_v * 0.052 + rad_dir * 0.015
            gw.bm_cyl(bbm, tuple(p_back), tuple(p_cap), 0.0014, mat=1, segs=6)
        gw.obj_from_bm(name + "_bulb", bbm, [mats["bulb"], mats["reflector"], mats["housing"]], parent=root, smooth_angle=40.0)
        return

    # Tail lamp
    depth = 0.06
    housing = bm.copy()
    for v in housing.verts:
        v.co -= n * depth
    edges = [e for e in housing.edges if e.is_boundary]
    res = bmesh.ops.extrude_edge_only(housing, edges=edges)
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co += n * (depth - 0.006)
    wall = set(g for g in res["geom"] if isinstance(g, bmesh.types.BMFace))
    for f in housing.faces:
        if f in wall:
            f.material_index = 2
        else:
            c = f.calc_center_median()
            f.material_index = 3 if abs(c.x) < 0.50 else 0
    hmats = [mats["tail_back"], mats["amber"], mats["housing"], mats["reflector"]]
    gw.obj_from_bm(name + "_housing", housing, hmats, parent=root, smooth_angle=50.0, recalc=False)

    inset_sheet(bm, 0.003, 0.003)
    for f in bm.faces:
        ax = abs(f.calc_center_median().x)
        if ax < 0.50:
            f.material_index = 1
    _front_uv(bm, 0.06)
    lmats = [mats["tail_red"], mats["lens"]]
    gw.obj_from_bm(name + "_lens", bm, lmats, parent=root, smooth_angle=50.0, recalc=False)


def build_grille(bm, mats, root):
    n = _avg_normal(bm)
    xs = [v.co.x for v in bm.verts]
    zs = [v.co.z for v in bm.verts]  # Blender Z = glTF Y (height)
    ys = [v.co.y for v in bm.verts]  # Blender Y = -glTF Z (front is max y)
    back = bm.copy()
    for v in back.verts:
        v.co -= n * 0.09
    for f in back.faces:
        f.material_index = 1  # the A/C condenser's fins, deep behind the bars
    res = bmesh.ops.extrude_edge_only(back, edges=[e for e in back.edges if e.is_boundary])
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co += n * 0.09
    for f in [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]:
        f.material_index = 0
    _front_uv(back, 0.05)
    gw.obj_from_bm("car_grille_opening", back, [mats["gap"], mats["condenser"]], parent=root, recalc=False)

    # Fit the actual sloped front plane of the grille opening (glTF z as a function of glTF y)
    # so the slats, egg-crate, and upper header sit flush inside the nose and cleanly below the radiator support.
    y_arr = np.array(zs, dtype=np.float64)
    z_arr = np.array([-y for y in ys], dtype=np.float64)
    slope_z, intercept_z = np.polyfit(y_arr, z_arr, 1)

    def front_z_at(y_val):
        return float(slope_z * y_val + intercept_z)

    x0, x1 = min(xs), max(xs)
    y_bot = min(zs) + 0.012
    y_top = min(max(zs) - 0.018, cf.RADIATOR_SUPPORT_TOP_Y - 0.008)
    y_mid = 0.5 * (y_bot + y_top)
    y_span = max(0.06, y_top - y_bot)
    tilt_rad = math.atan(slope_z)  # nose leans backward (+z glTF = -y Blender) as height (+y glTF = +z Blender) rises
    tilt_rot = Matrix.Rotation(tilt_rad, 3, "X")

    sl = gw.new_bm()
    for k in range(5):
        yy = y_bot + y_span * (0.12 + 0.19 * k)
        gw.bm_box(sl, (0.0, yy, front_z_at(yy) + 0.016), (x1 - x0 - 0.022, 0.0085, 0.018), bevel=0.0038, segs=3)
    # Egg-crate dividers seated behind the bars, tilted to match the sloped fascia so nothing sticks out above
    nd = int((x1 - x0) / 0.045)
    for k in range(1, nd):
        xx = x0 + (x1 - x0) * k / nd
        gw.bm_box(sl, (xx, y_mid, front_z_at(y_mid) + 0.032), (0.004, y_span * 0.84, 0.026), rot=tilt_rot)
    gw.bm_box(sl, (0.0, y_mid, front_z_at(y_mid) + 0.032), (x1 - x0 - 0.04, 0.004, 0.026), rot=tilt_rot)
    # Molded black upper radiator sight-shield / header cap seated flush below the radiator core support tie bar
    z_cap_front = front_z_at(y_top) + 0.014
    z_cap_back = cf.BAY_Z[0] + 0.010
    z_cap_len = max(0.05, z_cap_back - z_cap_front)
    gw.bm_box(sl, (0.0, y_top + 0.002, 0.5 * (z_cap_front + z_cap_back)), (x1 - x0 - 0.018, 0.005, z_cap_len), bevel=0.0015, segs=1)
    # Subtle chrome trim strip along the top bar
    y_bar_top = y_bot + y_span * 0.88
    gw.bm_box(sl, (0.0, y_bar_top + 0.0045, front_z_at(y_bar_top) + 0.011), (x1 - x0 - 0.032, 0.0016, 0.009), mat=1)
    gw.obj_from_bm("car_grille_slats", sl, [mats["trim"], mats["chrome"]], parent=root)

    # Center emblem: a chrome ring with an M (Meridian, invented), seated flush on the sloped grille center
    em_z = front_z_at(y_mid) + 0.002
    em = gw.new_bm()
    gw.bm_lathe(em, (0.0, y_mid, em_z), (0, 0, -1),
                [(0.034, 0.0), (0.036, 0.004), (0.032, 0.009), (0.026, 0.009), (0.024, 0.004), (0.0, 0.004)], segs=32)
    raised_text(em, "M", 0.040, (0.0, y_mid - 0.001, em_z - 0.0045), (-1, 0, 0), (0, 1, 0), height=0.002)
    gw.obj_from_bm("car_grille_emblem", em, [mats["chrome"]], parent=root)


# ---------------------------------------------------------------------------
# Small exterior parts
# ---------------------------------------------------------------------------
def build_mirror(mats, parent, side):
    """Door mirror: a rounded housing on a short neck from a triangular sail at the front corner of the door glass."""
    sx = -1 if side == "l" else 1
    door = bpy.data.objects["car_door_skin_f" + side]
    xs = surface_hit([door], (sx * 2.0, 0.945, -0.76), (-sx, 0, 0))[0]
    bm = gw.new_bm()
    # The housing's back is flat enough to frame the glass: a large edge radius would let the glass's ends show past it
    car_interior.rbox(bm, (xs + sx * 0.140, 1.050, -0.735), (0.090, 0.056, 0.040), 0.018, mat=0, flat=(4, 3, 2))
    car_interior.rbox(bm, (xs + sx * 0.040, 1.022, -0.748), (0.032, 0.020, 0.018), 0.012, mat=0, flat=(2, 1, 1))
    sail = [(xs + sx * 0.004, 0.982, -0.835), (xs + sx * 0.004, 0.982, -0.690), (xs - sx * 0.010, 1.085, -0.805)]
    car_interior.flat_poly(bm, sail, 0, toward=(sx, 0.2, 0.0))
    gl = gw.new_bm()
    car_interior.rbox(gl, (xs + sx * 0.140, 1.050, -0.6947), (0.066, 0.034, 0.0006), 0.008, mat=0)
    o1 = gw.obj_from_bm("car_mirror_" + side, bm, [mats["trim"]], parent=parent)
    o2 = gw.obj_from_bm("car_mirror_glass_" + side, gl, [mats["mirror"]], parent=parent)
    return [o1, o2]


def build_handle(mats, parent, name, z, door, lock=False):
    sx = -1 if "l" in name[-1] else 1
    xs = surface_hit([door], (sx * 2.0, 0.872, z), (-sx, 0, 0))[0]
    bm = gw.new_bm()
    car_interior.rbox(bm, (xs + sx * 0.006, 0.872, z), (0.012, 0.018, 0.062), 0.008, mat=0, flat=(1, 1, 4))
    rec = gw.new_bm()
    car_interior.rbox(rec, (xs - sx * 0.002, 0.872, z), (0.006, 0.026, 0.068), 0.006, mat=0)
    objs = [gw.obj_from_bm(name, bm, [mats["trim"]], parent=parent),
            gw.obj_from_bm(name + "_recess", rec, [mats["gap"]], parent=parent)]
    if lock:
        lk = gw.new_bm()
        gw.bm_cyl(lk, (xs, 0.872, z + 0.075), (xs + sx * 0.008, 0.872, z + 0.075), 0.009, segs=16)
        objs.append(gw.obj_from_bm(name + "_lock", lk, [mats["chrome"]], parent=parent))
    return objs


def build_wipers(mats, root):
    bm = gw.new_bm()
    for px, length in ((-0.33, 0.50), (0.12, 0.46)):
        p0 = (px, 0.938, -0.915)
        tip = (px + length, 0.958, -0.875)
        gw.bm_cyl(bm, (px, 0.925, -0.915), p0, 0.014, segs=14)
        gw.bm_box(bm, ((p0[0] + tip[0]) / 2, (p0[1] + tip[1]) / 2 + 0.008, (p0[2] + tip[2]) / 2), (length, 0.010, 0.014),
                  bevel=0.003, segs=1, rot=Matrix.Rotation(math.atan2(tip[2] - p0[2], tip[0] - p0[0]), 3, "Z"))
        bl0 = (px + 0.06, 0.968, -0.862)
        gw.bm_box(bm, (bl0[0] + length * 0.48, bl0[1], bl0[2]), (length * 0.98, 0.016, 0.010), bevel=0.002, segs=1)
    gw.obj_from_bm("car_wipers", bm, [mats["trim"]], parent=root)


def raised_text(bm, s, size, origin, u, v, height=0.002):
    faces = car_interior.text_mesh(bm, s, size, origin, u, v, 0, lift=0.0)
    n = Vector(gw.g2b(*Vector(u).cross(Vector(v)).normalized()))
    res = bmesh.ops.extrude_face_region(bm, geom=faces)
    bmesh.ops.translate(bm, vec=n * height, verts=[g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)])


def surface_hit(objs, origin, direction):
    """First hit (glTF point) of a ray against the given objects, all in car-local space."""
    from mathutils.bvhtree import BVHTree

    best = None
    o, d = V(origin), V(direction).normalized()
    for ob in objs:
        me = ob.data
        mw = ob.matrix_world
        tree = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        hit = tree.ray_cast(o, d)
        if hit[0] is not None and (best is None or hit[3] < best[1]):
            best = (hit[0], hit[3])
    return b2g(best[0]) if best else None


def build_badges(objs, mats, root):
    bm = gw.new_bm()
    lid = [objs["trunk"]]
    for word, x in (("ALDER", 0.25), ("MERIDIAN", -0.22)):
        p = surface_hit(lid, (x, 0.862, 3.0), (0, 0, -1))
        raised_text(bm, word, 0.028, (p[0], p[1], p[2] + 0.0005), (1, 0, 0), (0, 0.95, 0.31))
    gw.obj_from_bm("car_badges", bm, [mats["chrome"]], parent=root)
    # Rear plate on the panel between the lamps (Michigan issues rear plates only)
    p = surface_hit([objs["body"], objs["trunk"]], (0.0, 0.735, 3.0), (0, 0, -1))
    zf = p[2] + 0.004
    pl = gw.new_bm()
    car_interior.rbox(pl, (0.0, 0.735, zf), (0.152, 0.076, 0.0015), 0.004, mat=0)
    car_interior.text_mesh(pl, "BKX 4417", 0.062, (0.0, 0.726, zf + 0.0018), (1, 0, 0), (0, 1, 0), 1, lift=0.0)
    car_interior.text_mesh(pl, "MICHIGAN", 0.020, (0.0, 0.790, zf + 0.0018), (1, 0, 0), (0, 1, 0), 1, lift=0.0)
    gw.obj_from_bm("car_plate", pl, [mats["plate"], mats["plate_ink"]], parent=root)


# ---------------------------------------------------------------------------
# Wheels, wheel houses, underbody
# ---------------------------------------------------------------------------
def build_wheels(mats, root):
    out = []
    for i, (x, y, z) in enumerate(cf.axle_points()):
        sx = -1 if x < 0 else 1
        tag = ["fl", "fr", "rl", "rr"][i]
        grp = gw.empty("car_wheel_" + tag, (x, y, z), root)
        hw = cf.TIRE_WIDTH / 2
        R, rim = cf.TIRE_RADIUS + 0.002, cf.RIM_RADIUS + 0.012
        prof = [(rim, -hw + 0.012), (rim + 0.010, -hw - 0.002), (R - 0.060, -hw - 0.008), (R - 0.022, -hw + 0.004),
                (R - 0.004, -hw + 0.018)]
        for gx in (-0.060, -0.020, 0.020, 0.060):  # tread with four grooves
            prof += [(R, gx - 0.012), (R - 0.008, gx - 0.006), (R - 0.008, gx + 0.006), (R, gx + 0.012)]
        prof += [(R - 0.004, hw - 0.018), (R - 0.022, hw - 0.004), (R - 0.060, hw + 0.008), (rim + 0.010, hw + 0.002), (rim, hw - 0.012)]
        prof = [(r, t * sx) for r, t in prof]
        if sx < 0:
            prof = prof[::-1]
        tb = gw.new_bm()
        gw.bm_lathe(tb, (0, 0, 0), (1, 0, 0), prof, segs=64, uv_scale=1.0)
        for v in tb.verts:  # loaded tire: a flat contact patch
            if v.co.z < -y + 0.002:
                v.co.z = -y + 0.002
        uvl = tb.loops.layers.uv.verify()
        for f in tb.faces:
            angs = [math.atan2(lp.vert.co.z, -lp.vert.co.y) for lp in f.loops]
            ref = angs[0]
            for lp, an in zip(f.loops, angs):
                an += 2 * math.pi * round((ref - an) / (2 * math.pi))
                lp[uvl].uv = (an / (2 * math.pi), min(1.0, max(0.0, (lp.vert.co.x * sx + hw) / (2 * hw))))
        out.append(gw.obj_from_bm("car_tire_" + tag, tb, [mats["tire"]], parent=grp, smooth_angle=50.0))
        # steel wheel behind a slotted plastic cover
        cb = gw.new_bm()
        face = sx * (hw - 0.040)
        gw.bm_lathe(cb, (0, 0, 0), (sx, 0, 0), [(rim + 0.004, -0.005), (rim - 0.004, 0.004), (0.150, 0.010), (0.118, 0.022),
                                                (0.070, 0.026), (0.040, 0.034), (0.0, 0.036)], segs=48)
        for v in cb.verts:
            v.co.x += face
        cover = [(rim + 0.004, -0.005), (rim - 0.004, 0.004), (0.150, 0.010), (0.118, 0.022), (0.070, 0.026),
                 (0.040, 0.034), (0.0, 0.036)]

        def cover_t(r):
            for (r0, t0), (r1, t1) in zip(cover[:-1], cover[1:]):
                if r1 <= r <= r0:
                    return t0 + (t1 - t0) * (r0 - r) / max(1e-9, r0 - r1)
            return cover[-1][1]

        def cover_pt(r, a, lift):
            return (face + sx * (cover_t(r) + lift), r * math.sin(a), r * math.cos(a))

        sb = gw.new_bm()
        for k in range(14):  # trapezoid slots between the raised rim ring and the hub
            a0 = 2 * math.pi * k / 14
            quad = [cover_pt(0.072, a0 - 0.07, 0.0009), cover_pt(0.112, a0 - 0.115, 0.0009),
                    cover_pt(0.112, a0 + 0.115, 0.0009), cover_pt(0.072, a0 + 0.07, 0.0009)]
            pa, pb, pd = (Vector(q) for q in (quad[0], quad[1], quad[3]))
            if (pb - pa).cross(pd - pa).x * sx < 0:
                quad = quad[::-1]
            fc = sb.faces.new([sb.verts.new(gw.g2b(*q)) for q in quad])
            gw.keep_winding(sb, [fc])
        for k in range(4):  # molded lug-nut caps
            a0 = 2 * math.pi * (k + 0.5) / 4
            c0 = cover_pt(0.050, a0, 0.0)
            gw.bm_cyl(cb, c0, (c0[0] + sx * 0.010, c0[1], c0[2]), 0.011, segs=6)
        raised_text(cb, "M", 0.026, (face + sx * 0.0362, 0.0, 0.0), (0, 0, -sx), (0, 1, 0), height=0.0012)
        out.append(gw.obj_from_bm("car_wheel_cover_" + tag, cb, [mats["hubcap"]], parent=grp))
        out.append(gw.obj_from_bm("car_wheel_slots_" + tag, sb, [mats["gap"]], parent=grp))
        rb = gw.new_bm()
        gw.bm_cyl(rb, (-sx * 0.060, 0, 0), (-sx * 0.035, 0, 0), 0.128, segs=32)
        gw.bm_cyl(rb, (-sx * 0.030, 0, 0), (sx * 0.0, 0, 0), 0.150, segs=32)
        out.append(gw.obj_from_bm("car_brake_" + tag, rb, [mats["steel"]], parent=grp))
    return out


def build_wheelhouses(mats, root):
    bm = gw.new_bm()
    for x, y, z in cf.axle_points():
        sx = -1 if x < 0 else 1
        R = cf.ARCH_RADIUS + 0.025
        n = 28
        rings = []
        for k in range(n + 1):
            a = math.radians(-8 + 196 * k / n)
            cz, cy = z - R * math.cos(a), y + R * math.sin(a)
            rings.append([bm.verts.new(gw.g2b(sx * xx, cy, cz)) for xx in (0.52, 0.66, 0.80)])
        for k in range(n):
            for j in range(2):
                bm.faces.new((rings[k][j], rings[k][j + 1], rings[k + 1][j + 1], rings[k + 1][j]))
        # inner wall
        wall = [bm.verts.new(gw.g2b(sx * 0.52, y + 0.02, z))]
        for k in range(n):
            bm.faces.new((rings[k][0], rings[k + 1][0], wall[0]))
    gw.obj_from_bm("car_wheelhouses", bm, [mats["liner"]], parent=root)


def build_underbody(mats, root):
    bm = gw.new_bm()
    gw.bm_box(bm, (0, 0.195, 0.10), (1.42, 0.018, 3.70))
    gw.bm_box(bm, (0, 0.21, cf.REAR_AXLE_Z), (1.10, 0.09, 0.10), bevel=0.01)
    gw.obj_from_bm("car_underbody", bm, [mats["under"]], parent=root)
    ex = gw.new_bm()
    gw.bm_tube(ex, [(-0.05, 0.19, -0.8), (-0.10, 0.185, 0.6), (-0.30, 0.20, 1.55)], 0.025, segs=14)
    gw.bm_box(ex, (-0.33, 0.22, 1.82), (0.42, 0.16, 0.36), bevel=0.04, segs=3)
    gw.bm_tube(ex, [(-0.45, 0.22, 1.98), (-0.47, 0.235, 2.10), (-0.47, 0.240, cf.TAIL_Z - 0.03)], 0.024, segs=14)
    gw.obj_from_bm("car_exhaust", ex, [mats["steel"]], parent=root)
    # Seen from a crouch: the front subframe crossmember with its lower control arms, the fuel tank and its strap
    sf = gw.new_bm()
    fz = cf.FRONT_AXLE_Z
    gw.bm_box(sf, (0, 0.215, fz + 0.12), (1.06, 0.07, 0.11), bevel=0.012)
    for s in (-1, 1):
        gw.bm_box(sf, (s * 0.42, 0.22, fz - 0.10), (0.08, 0.06, 0.55), bevel=0.01)
        gw.bm_tube(sf, [(s * 0.50, 0.215, fz + 0.12), (s * 0.66, 0.245, fz + 0.02), (s * 0.70, 0.25, fz)], 0.018, segs=10)
        gw.bm_tube(sf, [(s * 0.50, 0.215, fz - 0.14), (s * 0.66, 0.245, fz - 0.03), (s * 0.70, 0.25, fz)], 0.016, segs=10)
    # Keep fuel tank cleanly recessed beneath the rear seat pan (below cabin FLOOR_Y = 0.27) so nothing pokes through carpet
    gw.bm_box(sf, (0.05, 0.205, cf.REAR_AXLE_Z - 0.30), (0.86, 0.092, 0.42), bevel=0.025, segs=2)
    gw.bm_box(sf, (0.05, 0.156, cf.REAR_AXLE_Z - 0.30), (0.90, 0.004, 0.04))
    gw.obj_from_bm("car_subframe", sf, [mats["steel"]], parent=root, smooth_angle=50.0)

    # Contact shadow on the floor: soft under the body, dark where the tires meet the floor
    w, h = 128, 304
    xs = (np.arange(w) + 0.5) / w * 2.0 - 1.0
    zs = (np.arange(h) + 0.5) / h * 4.8 - 2.4
    X, Z = np.meshgrid(xs, zs)
    qx, qz = np.abs(X) - (0.80 - 0.35), np.abs(Z) - (2.12 - 0.35)
    sd = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - 0.35
    body = 0.55 * np.clip((0.18 - sd) / 0.50, 0, 1) ** 1.5
    tire = np.zeros_like(X)
    for az in (cf.FRONT_AXLE_Z, cf.REAR_AXLE_Z):
        for s in (-1, 1):
            tire = np.maximum(tire, 0.9 * np.exp(-(((X - s * cf.TRACK / 2) / 0.11) ** 2 + ((Z - az) / 0.17) ** 2)))
    a = 1 - (1 - body) * (1 - tire)
    rgba = np.zeros((h, w, 4), np.float32)
    rgba[..., 3] = a
    img = gw.np_image("gw_car_contact_shadow", rgba, "Non-Color")
    mat = gw.pbr_material("gw_car_contact_shadow", color=img, base=(0, 0, 0), roughness=1.0, alpha=True)
    cs = gw.new_bm()
    uv = cs.loops.layers.uv.verify()
    corners = [(-1.0, -2.4), (1.0, -2.4), (1.0, 2.4), (-1.0, 2.4)]
    vs = [cs.verts.new(gw.g2b(x, 0.003, z)) for x, z in corners]
    f = cs.faces.new(vs[::-1])
    for lp in f.loops:
        g = b2g(lp.vert.co)
        lp[uv].uv = ((g[0] + 1.0) / 2.0, (g[2] + 2.4) / 4.8)
    cs.normal_update()
    if f.normal.z < 0:
        f.normal_flip()
    gw.obj_from_bm("car_contact_shadow", cs, [mat], parent=root, recalc=False)


# ---------------------------------------------------------------------------
# Hood: skin, stamped inner panel, insulation, grommet and prop rod
# ---------------------------------------------------------------------------
def _hood_rotate(p):
    """glTF point of the hood (closed) to where it is when propped open."""
    a = math.radians(cf.HOOD_OPEN_DEG)
    hz, hy = cf.HOOD_HINGE
    dz, dy = p[2] - hz, p[1] - hy
    return (p[0], hy + dy * math.cos(a) - dz * math.sin(a), hz + dz * math.cos(a) + dy * math.sin(a))


def build_hood(objs, src, mats, root):
    pivot = gw.empty("car_hood", (0.0, cf.HOOD_HINGE[1], cf.HOOD_HINGE[0]), root)
    piv_b = V((0.0, cf.HOOD_HINGE[1], cf.HOOD_HINGE[0]))
    skin = objs["hood"]
    skin.parent = pivot
    skin.location = -piv_b
    # Inner structure from the skin's own surface: a perimeter frame, two ribs, a cross rib and the prop-rod rib
    bm = src
    bm.normal_update()
    bverts = np.array([(v.co.x, v.co.y) for v in bm.verts if v.is_boundary])
    hx, hz = cf.PROP_ROD_HOOD_HOLE

    def dist_b(co):
        return float(np.min(np.hypot(bverts[:, 0] - co.x, bverts[:, 1] - co.y)))

    def in_rib(co):
        g = b2g(co)
        return (abs(abs(g[0]) - 0.32) < 0.034 or abs(g[2] + 1.46) < 0.030
                or (abs(g[0] - hx) < 0.034 and g[2] < hz + 0.05))

    inner, pad = bm.copy(), bm.copy()
    keep = set()
    for f in inner.faces:
        c = f.calc_center_median()
        if dist_b(c) < 0.085 or in_rib(c):
            keep.add(f)
    bmesh.ops.delete(inner, geom=[f for f in inner.faces if f not in keep], context="FACES")
    bmesh.ops.delete(inner, geom=[v for v in inner.verts if not v.link_faces], context="VERTS")
    inner.normal_update()
    nrm = {v: v.normal.copy() for v in inner.verts}
    for v in inner.verts:
        v.co -= nrm[v] * 0.034
    # Lightening holes stamped through the ribs; their walls come from the edge extrusion below, a rim covers them
    holes = [(s * 0.32, z, "z") for s in (-1, 1) for z in (-1.86, -1.70, -1.30, -1.14)]
    holes += [(x, -1.46, "x") for x in (-0.18, 0.0, 0.18)]
    hole_frames = []
    for hx_, hz_, axis in holes:
        near = min(src.verts, key=lambda v: (v.co.x - hx_) ** 2 + (v.co.y + hz_) ** 2)
        n = near.normal.normalized()
        t = (Vector((0, 1, 0)) if axis == "z" else Vector((1, 0, 0)))
        t = (t - n * t.dot(n)).normalized()
        hole_frames.append((near.co - n * 0.034, n, t, n.cross(t).normalized()))
    cut = []
    for f in inner.faces:
        c = f.calc_center_median()
        for p, n, t, b in hole_frames:
            d = c - p
            if (d.dot(t) / 0.047) ** 2 + (d.dot(b) / 0.024) ** 2 < 1.0:
                cut.append(f)
                break
    bmesh.ops.delete(inner, geom=cut, context="FACES")
    bmesh.ops.delete(inner, geom=[v for v in inner.verts if not v.link_faces], context="VERTS")
    res = bmesh.ops.extrude_edge_only(inner, edges=[e for e in inner.edges if e.is_boundary])
    # walls: lift the extruded ring back toward the skin
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        best = min((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in nrm), key=lambda o: (o.co - v.co).length, default=None)
        if best is not None:
            v.co += nrm[best] * 0.028
    for v in inner.verts:
        v.co -= piv_b
    io = gw.obj_from_bm("car_hood_inner", inner, [mats["paint_inner_vc"]], parent=pivot, smooth_angle=35.0)
    # Oil mist and dust darken the inner panel over the engine and along its front edge
    ico = np.array([b2g(v.co + piv_b) for v in io.data.vertices])
    over_engine = np.exp(-((ico[:, 0] - 0.0) / 0.45) ** 2 - ((ico[:, 2] + 1.45) / 0.35) ** 2)
    front = np.clip((-1.80 - ico[:, 2]) / 0.2, 0, 1)
    g = np.clip(0.45 * over_engine + 0.35 * front, 0, 0.7)[:, None]
    # The inner frame got a thin coat: gray primer shows through in patches away from the edges
    thin = np.clip((car_paint.fbm3(ico, 0.08, 31) - 0.55) / 0.10, 0, 1) * 0.45
    base = PAINT_BASE * 0.8 * (1 - thin[:, None]) + PRIMER * thin[:, None]
    gw.set_vertex_colors(io.data, base * (1 - g) + np.array([0.03, 0.026, 0.02]) * g)

    # Stamped rims around the lightening holes, with a short turned-up lip
    rb_ = gw.new_bm()
    k = 28
    for p, n, t, b in hole_frames:
        ring = []
        for a_, b_, lift in ((0.040, 0.017, 0.010), (0.040, 0.017, -0.0008), (0.051, 0.028, -0.0008), (0.054, 0.031, 0.0)):
            ring.append([rb_.verts.new(p + t * a_ * math.cos(2 * math.pi * i / k) + b * b_ * math.sin(2 * math.pi * i / k)
                                       + n * lift) for i in range(k)])
        for r0, r1 in zip(ring, ring[1:]):
            for i in range(k):
                rb_.faces.new((r0[i], r0[(i + 1) % k], r1[(i + 1) % k], r1[i]))
    for v in rb_.verts:
        v.co -= piv_b
    ro = gw.obj_from_bm("car_hood_inner_rims", rb_, [mats["paint_inner_vc_2s"]], parent=pivot, smooth_angle=40.0)
    rco = np.array([b2g(v.co + piv_b) for v in ro.data.vertices])
    rg = np.clip(0.45 * np.exp(-(rco[:, 0] / 0.45) ** 2 - ((rco[:, 2] + 1.45) / 0.35) ** 2), 0, 0.7)[:, None]
    gw.set_vertex_colors(ro.data, PAINT_BASE * 0.8 * (1 - rg) + np.array([0.03, 0.026, 0.02]) * rg)

    # The underside of the outer skin, seen through the holes and between the frame and the pad: primer with green
    # overspray reaching in from the edges
    back = src.copy()
    back.normal_update()
    bn = {v: v.normal.copy() for v in back.verts}
    for v in back.verts:
        v.co -= bn[v] * 0.0025
    bmesh.ops.reverse_faces(back, faces=list(back.faces))
    for v in back.verts:
        v.co -= piv_b
    bo = gw.obj_from_bm("car_hood_skin_back", back, [mats["paint_inner_vc"]], parent=pivot, smooth_angle=60.0, recalc=False)
    bco = np.array([b2g(v.co + piv_b) for v in bo.data.vertices])
    edge = np.array([dist_b(V(c)) for c in bco])
    over = np.clip(1.0 - (edge - 0.03) / 0.12, 0, 1)[:, None]
    gw.set_vertex_colors(bo.data, PRIMER * (1 - over) + PAINT_BASE * 0.85 * over)

    # Latch striker (a bent wire loop) and two rubber bump stops at the front of the frame
    zf = -max(v.co.y for v in src.verts)
    hw = gw.new_bm()
    sp = min(src.verts, key=lambda v: v.co.x ** 2 + (v.co.y + zf + 0.05) ** 2)
    sy = sp.co.z - 0.034
    loop = [(-0.022, sy, zf + 0.05), (-0.022, sy - 0.035, zf + 0.05), (-0.012, sy - 0.048, zf + 0.05),
            (0.012, sy - 0.048, zf + 0.05), (0.022, sy - 0.035, zf + 0.05), (0.022, sy, zf + 0.05)]
    for a_, b_ in zip(loop, loop[1:]):
        gw.bm_cyl(hw, a_, b_, 0.0035, segs=10)
    gw.bm_box(hw, (0.0, sy - 0.002, zf + 0.05), (0.07, 0.004, 0.03))
    for sx in (-0.55, 0.55):
        q = min(src.verts, key=lambda v: (v.co.x - sx) ** 2 + (v.co.y + zf + 0.06) ** 2)
        y0 = q.co.z - 0.034
        gw.bm_cyl(hw, (sx, y0, zf + 0.06), (sx, y0 - 0.016, zf + 0.06), 0.011, mat=1, segs=16)
    for v in hw.verts:
        v.co -= piv_b
    gw.obj_from_bm("car_hood_latch", hw, [mats["rod"], mats["rubber"]], parent=pivot, smooth_angle=40.0)

    keep = set()
    for f in pad.faces:
        c = f.calc_center_median()
        if dist_b(c) > 0.10 and not in_rib(c):
            keep.add(f)
    bmesh.ops.delete(pad, geom=[f for f in pad.faces if f not in keep], context="FACES")
    bmesh.ops.delete(pad, geom=[v for v in pad.verts if not v.link_faces], context="VERTS")
    # Age: a corner torn away near the rear passenger side, and the felt sagging between its clips
    torn = [f for f in pad.faces if (lambda c: math.hypot(c.x - 0.44, c.y - 1.08) < 0.055 + 0.02 * math.sin(7 * math.atan2(c.y - 1.08, c.x - 0.44)))(f.calc_center_median())]
    bmesh.ops.delete(pad, geom=torn, context="FACES")
    bmesh.ops.delete(pad, geom=[v for v in pad.verts if not v.link_faces], context="VERTS")
    inset_sheet(pad, 0.014, 0.012)
    clips_at = [(cx, cz) for cx in (-0.46, -0.16, 0.16, 0.46) for cz in (-1.78, -1.50, -1.18)]
    pad.normal_update()
    for v in pad.verts:
        d = min(math.hypot(v.co.x - cx, v.co.y + cz) for cx, cz in clips_at)
        v.co -= v.normal * (0.007 * (1 - math.exp(-(d / 0.09) ** 2)) * (0.7 + 0.6 * float(car_paint.fbm3(np.array(b2g(v.co)), 0.12, 43, 2))))
    # Uniform normal-offset thickness (avoids bmesh.ops.solidify miter spikes at torn acute corners)
    pad.normal_update()
    b_edges = [e for e in pad.edges if e.is_boundary]
    orig_verts = list(pad.verts)
    orig_faces = list(pad.faces)
    vmap = {v: pad.verts.new(v.co - v.normal * 0.010) for v in orig_verts}
    for f in orig_faces:
        pad.faces.new([vmap[v] for v in reversed(f.verts)])
    for e in b_edges:
        v0, v1 = e.verts
        f0 = e.link_faces[0]
        i0 = list(f0.verts).index(v0)
        if f0.verts[(i0 + 1) % len(f0.verts)] == v1:
            pad.faces.new((v1, v0, vmap[v0], vmap[v1]))
        else:
            pad.faces.new((v0, v1, vmap[v1], vmap[v0]))
    # Push clips: the round black fasteners that hold the pad up
    cb = gw.new_bm()
    pv = [(v.co.x, -v.co.y, v.co.z) for v in pad.verts]
    for cx in (-0.46, -0.16, 0.16, 0.46):
        for cz in (-1.78, -1.50, -1.18):
            near = [p for p in pv if abs(p[0] - cx) < 0.02 and abs(p[1] - cz) < 0.02]
            if not near:
                continue
            low = min(q[2] for q in near)
            gw.bm_cyl(cb, (cx, low, cz), (cx, low - 0.004, cz), 0.012, segs=14)
            gw.bm_cyl(cb, (cx, low - 0.004, cz), (cx, low - 0.006, cz), 0.005, segs=10)
    for v in cb.verts:
        v.co -= piv_b
    gw.obj_from_bm("car_hood_clips", cb, [mats["trim"]], parent=pivot)
    for v in pad.verts:
        v.co -= piv_b
    po = gw.obj_from_bm("car_hood_insulation", pad, [mats["felt"]], parent=pivot, smooth_angle=60.0)
    # Stains: heat and oil darken it over the exhaust side, dust grays its front edge, the torn edge is lighter fiber
    pco = np.array([b2g(v.co + piv_b) for v in po.data.vertices])
    heat = np.exp(-((pco[:, 0] - 0.10) / 0.30) ** 2 - ((pco[:, 2] + 1.50) / 0.22) ** 2)
    dusty = np.clip((-1.80 - pco[:, 2]) / 0.12, 0, 1)
    fiber = np.exp(-((np.hypot(pco[:, 0] - 0.44, pco[:, 2] + 1.08) - 0.06) / 0.015) ** 2)
    mott = car_paint.fbm3(pco, 0.06, 41)
    felt = np.array([0.040, 0.038, 0.036]) * (0.8 + 0.4 * mott[:, None])
    col = felt * (1 - 0.55 * heat[:, None]) + np.array([0.012, 0.010, 0.008]) * 0.55 * heat[:, None]
    col = col * (1 - 0.6 * dusty[:, None]) + np.array([0.085, 0.080, 0.072]) * 0.6 * dusty[:, None]
    col = col * (1 - fiber[:, None]) + np.array([0.11, 0.105, 0.095]) * fiber[:, None]
    gw.set_vertex_colors(po.data, col)

    # The prop rod's seat: a rubber grommet in a hole of the prop-rod rib
    near = min(src.verts, key=lambda v: (v.co.x - hx) ** 2 + (-v.co.y - hz) ** 2)
    hole_closed = (hx, near.co.z - 0.036, hz)
    gb = gw.new_bm()
    gw.bm_lathe(gb, (hole_closed[0], hole_closed[1] + 0.003, hole_closed[2]), (0, -1, 0),
                [(0.004, 0.0), (0.009, 0.0), (0.010, 0.003), (0.008, 0.006), (0.004, 0.006)], segs=20)
    for v in gb.verts:
        v.co -= piv_b
    gw.obj_from_bm("car_hood_grommet", gb, [mats["rubber"]], parent=pivot)
    pivot.rotation_euler.x = math.radians(cf.HOOD_OPEN_DEG)

    # Prop rod: from the pivot clip on the radiator support, up into the grommet
    hole = _hood_rotate(hole_closed)
    a = math.radians(cf.HOOD_OPEN_DEG)
    hood_n = (0.0, -math.cos(a), -math.sin(a))  # the inner side faces down and forward once open
    hook = tuple(hole[k] + hood_n[k] * 0.030 for k in range(3))
    base = cf.PROP_ROD_BASE
    elbow = (base[0] - 0.035, base[1], base[2])
    rb = gw.new_bm()
    pts = [elbow, base]
    for k in range(1, 25):
        t = k / 24
        pts.append(tuple(base[i] + (hook[i] - base[i]) * t for i in range(3)))
    pts += [tuple(hook[i] + (hole[i] - hook[i]) * 0.5 for i in range(3)), tuple(hole[i] - hood_n[i] * 0.006 for i in range(3))]
    gw.bm_tube(rb, pts, 0.0042, segs=10)
    gw.obj_from_bm("hood_prop_rod", rb, [mats["rod"]], parent=root, smooth_angle=60.0)
    # The same rod stowed for a closed hood: swung down across the radiator support into a spring clip.
    # garage_world.js hides it in the garage; a scene that closes the hood swaps the two.
    length = sum(math.dist(pts[k], pts[k + 1]) for k in range(1, len(pts) - 1))
    y = base[1] + 0.0045
    sb = gw.new_bm()
    gw.bm_tube(sb, [elbow, base, (base[0] - 0.02, y, base[2]), (base[0] - length, y, base[2])], 0.0042, segs=10)
    gw.obj_from_bm("hood_prop_rod_stowed", sb, [mats["rod"]], parent=root, smooth_angle=60.0)
    cx = base[0] - length + 0.06
    cb = gw.new_bm()
    gw.bm_box(cb, (cx, base[1] + 0.002, base[2]), (0.014, 0.010, 0.016))
    gw.obj_from_bm("hood_prop_rod_clip", cb, [mats["rubber"]], parent=root)
    return pivot


# ---------------------------------------------------------------------------
# Doors
# ---------------------------------------------------------------------------
def build_doors(objs, mats, root):
    pivots = {}
    for tag, z, side, which in (("fl", cf.DOOR_HINGE_Z, "left", "front"), ("fr", cf.DOOR_HINGE_Z, "right", "front"),
                                ("rl", cf.REAR_DOOR_Z[0] + 0.012, "left", "rear"), ("rr", cf.REAR_DOOR_Z[0] + 0.012, "right", "rear")):
        sx = -1 if side == "left" else 1
        piv = gw.empty("car_door_" + tag, (sx * cf.DOOR_HINGE_HALF_X, 0.62, z), root)
        pv_b = V((sx * cf.DOOR_HINGE_HALF_X, 0.62, z))
        parts = [objs["door_" + tag], objs["glass_" + tag], objs["seal_glass_" + tag], objs["molding_" + tag]]
        if which == "front":
            parts += build_mirror(mats, root, tag[1])
        hz = 0.06 if which == "front" else 0.90
        parts += build_handle(mats, root, "car_door_handle_" + tag, hz, objs["door_" + tag], lock=(tag == "fl"))
        for o in parts:
            o.parent = piv
            o.location = o.location - pv_b
        car_interior.build_door_trim(piv, side, which)
        if tag == "fl":
            piv.rotation_euler.z = -math.radians(float(os.environ.get("EPIPHANY_DOOR_OPEN", cf.DOOR_OPEN_DEG)))
        pivots[tag] = piv
    return pivots


# ---------------------------------------------------------------------------
# Contract and main
# ---------------------------------------------------------------------------
CAR_NODES = ["garage_car", "prop_car", "car_hood", "hood_prop_rod", "hood_prop_rod_stowed", "hood_prop_rod_clip", "car_door_fl", "car_door_handle_fl", "car_glass_windshield",
             "car_wheel_fl", "car_wheel_fr", "car_wheel_rl", "car_wheel_rr", "car_bay_core_support", "car_bay_cowl",
             "car_bay_strut_tower_l", "car_bay_strut_tower_r"]

# Engine bay landmarks as empties (car-local glTF), for prompt volumes and story beats that frame the bay
BAY_MARKS = {"car_bay_core_support": (0.0, 0.70, cf.BAY_Z[0]), "car_bay_cowl": (0.0, 0.88, cf.BAY_Z[1] - 0.02),
             "car_bay_strut_tower_l": (-0.565, 0.74, cf.STRUT_TOWER_Z), "car_bay_strut_tower_r": (0.565, 0.74, cf.STRUT_TOWER_Z)}

# Prologue marks (car-local glTF). The seated eye looks down its -z, pitched down a little toward the cluster; the
# standing spot is beside the open driver's door, facing forward (fp_controls sitIn). Steam from a boiling radiator
# leaves through the seam between the hood's front edge and the grille, spread across STEAM_HALF_W either side.
SEAT_EYE = (cf.DRIVER_X, 1.21, 0.22)  # about 0.71 m above and 0.14 m behind the hip point, the torso reclined
SEAT_EYE_PITCH_DEG = -13.0
STAND_SPOT = (-1.20, 0.0, 0.10)
STEAM_EMITTER = (0.10, 0.745, cf.HOOD_FRONT[0] - 0.012)
STEAM_HALF_W = 0.45
PROLOGUE_NODES = ["car_seat_eye_fl", "car_stand_fl", "car_steam_emitter"]


def build_prologue_marks(root):
    gw.empty("car_seat_eye_fl", SEAT_EYE, root).rotation_euler.x = math.radians(SEAT_EYE_PITCH_DEG)
    gw.empty("car_stand_fl", STAND_SPOT, root)
    gw.empty("car_steam_emitter", STEAM_EMITTER, root)


def write_contract(nodes):
    data = {
        "glb": "assets/garage_car.glb",
        "units": "meters_gltf_yup",
        "position": list(CAR_POS),
        "size": {"length": cf.LENGTH, "width": cf.WIDTH, "height": cf.HEIGHT},
        "requiredNodes": nodes,
        "hood": {"hingeY": cf.HOOD_HINGE[1], "hingeZ": cf.HOOD_HINGE[0], "openDeg": cf.HOOD_OPEN_DEG},
        "driverDoor": {"node": "car_door_fl", "axis": "y", "openDegMax": 62.0},
        "insideHandles": car_interior.INNER_HANDLES,
        "propRod": {"raised": "hood_prop_rod", "stowed": "hood_prop_rod_stowed",
                    "note": "show one: raised with the hood propped open, stowed with it closed"},
        "seat": {"eye": "car_seat_eye_fl", "stand": "car_stand_fl"},
        "gauges": {k: dict(v, rotate="needle.rotation.z = -radians(sweepDeg) * t, t from 0 to 1 across the scale")
                   for k, v in car_interior.GAUGES.items()},
        "clusterLight": {"materials": car_interior.CLUSTER_LIGHT,
                         "note": "backlit gauge print and needles: material.emissiveIntensity 1 lit, 0 off (garage_world.js turns them off)"},
        "steam": {"node": "car_steam_emitter", "halfWidthX": STEAM_HALF_W, "direction": [0.0, 1.0, -0.25]},
        "collisionBoxes": [],
        "supersedesInGarageGlb": ["prop_car"],
    }
    with open(OUT_JSON, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main():
    gw.reset_scene()
    mats = build_materials()
    world = gw.empty("garage_car")
    root = gw.empty("prop_car", parent=world)
    objs, raw = build_skin(mats, root)
    for side in ("l", "r"):
        build_lamp(raw["headlamp_" + side], "car_headlamp_" + side, mats, root, "head")
        build_lamp(raw["taillamp_" + side], "car_taillamp_" + side, mats, root, "tail")
    build_grille(raw["grille"], mats, root)
    build_wipers(mats, root)
    build_badges(objs, mats, root)
    build_wheels(mats, root)
    build_wheelhouses(mats, root)
    build_underbody(mats, root)
    build_hood(objs, raw["hood_skin_src"], mats, root)
    build_doors(objs, mats, root)
    for name, p in BAY_MARKS.items():
        gw.empty(name, p, root)
    build_prologue_marks(root)
    if os.environ.get("EPIPHANY_CAR_PARTS", "1") == "1":
        car_engine.build_engine_bay(root)
        car_interior.build_interior(root)
    nodes = CAR_NODES + PROLOGUE_NODES + car_engine.ENGINE_NODES + car_interior.INTERIOR_NODES
    dup = [o.name for o in bpy.data.objects if "." in o.name and not o.name.startswith("_")]
    assert not dup, f"renamed duplicate objects: {dup}"
    assert bpy.data.objects["car_hood"].type == "EMPTY" and bpy.data.objects["car_door_fl"].type == "EMPTY"
    missing = [n for n in nodes if n not in bpy.data.objects]
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[car] total triangles {tris}; missing nodes {missing}")
    prev = os.environ.get("EPIPHANY_PREVIEW")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1" and not missing:
        root.location = gw.g2b(*CAR_POS)
        write_contract(nodes)
        gw.export_glb(OUT_GLB)
        root.location = (0, 0, 0)
    if prev:
        if os.environ.get("EPIPHANY_HOOD_CLOSED") == "1":  # the prologue's state: hood down, prop rod stowed
            bpy.data.objects["car_hood"].rotation_euler.x = 0.0
            bpy.data.objects["hood_prop_rod"].hide_render = True
        else:
            bpy.data.objects["hood_prop_rod_stowed"].hide_render = True
        for o in bpy.data.objects:  # Cycles glass would shade the cabin; the game's glass does not
            if o.type == "MESH" and any(s.material and s.material.node_tree and
                                        s.material.node_tree.nodes.get("Principled BSDF") and
                                        s.material.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value > 0.5
                                        for s in o.material_slots):
                o.visible_shadow = False
        fbm = gw.new_bm()
        gw.bm_box(fbm, (0, -0.01, 0), (12, 0.02, 12))
        gw.obj_from_bm("_preview_floor", fbm, [gw.pbr_material("_floor", base=(0.35, 0.34, 0.32), roughness=0.8)])
        lights = [((0.0, 2.6, 0.0), 1800, (1.0, 0.96, 0.9), 0.6), ((-3.0, 1.8, -3.0), 900, (0.9, 0.95, 1.0), 1.0),
                  ((3.0, 1.2, 2.5), 500, (1.0, 0.9, 0.8), 1.0)]
        if os.environ.get("EPIPHANY_PREVIEW_NIGHT") == "1":  # before dawn in a lot: one distant sodium lamp
            lights = [((-4.0, 6.0, -14.0), 9000, (1.0, 0.72, 0.42), 0.5)]
        views = {
            "front34": ((-3.2, 1.55, -4.3), (0.0, 0.65, -0.3), 32),
            "side": ((-5.6, 1.0, 0.0), (0.0, 0.70, 0.0), 30),
            "rear34": ((3.0, 1.5, 4.4), (0.0, 0.70, 0.3), 32),
            "bay": ((-0.9, 1.6, -2.75), (0.0, 0.6, -1.45), 24),
            "wheel": ((-1.9, 0.75, -2.1), (-0.8, 0.35, -1.31), 30),
            "lamp": ((-1.2, 0.95, -3.0), (-0.5, 0.64, -2.08), 40),
            "nose": ((0.35, 0.85, -3.05), (0.15, 0.45, -2.2), 34),
            "drain_kneel": ((0.30, 0.38, -2.75), (0.48, 0.18, -1.99), 40),
            "hood_under": ((0.55, 1.0, -2.95), (0.0, 1.42, -1.55), 42),
            "cabin": ((-1.55, 1.45, -0.05), (-0.25, 0.85, -0.45), 22),
            "jamb": ((-1.85, 1.35, 0.75), (-0.70, 0.75, -0.30), 24),
            "interior": ((0.0, 1.30, 0.75), (0.0, 0.85, -0.6), 20),
            "seat": (SEAT_EYE, (cf.DRIVER_X, 0.98, -0.80), 30),
            "cluster": (SEAT_EYE, (cf.DRIVER_X, 0.885, -0.635), 60),
            "seat_wide": (SEAT_EYE, (cf.DRIVER_X + 0.15, 1.10, -0.80), 16),
            "seat_night": (SEAT_EYE, (cf.DRIVER_X, 0.98, -0.80), 30),
            "dash_top": ((0.30, 1.30, -0.15), (0.0, 0.93, -0.80), 26),
            "a_pillar": ((-0.20, 1.20, 0.05), (-0.62, 1.10, -0.60), 30),
            "prop_rod": ((1.15, 1.00, -2.30), (0.30, 0.80, -1.75), 30),
            "door_inner": ((-1.75, 1.15, 0.45), (-1.10, 0.85, -0.55), 30),
        }
        only = os.environ.get("EPIPHANY_VIEWS")
        for name, (cam, look, lens) in views.items():
            if only and name not in only.split(","):
                continue
            gw.preview_render(f"{prev}_{name}.png", cam, look, lights, lens=lens, size=(960, 640), samples=16)


if __name__ == "__main__":
    main()
