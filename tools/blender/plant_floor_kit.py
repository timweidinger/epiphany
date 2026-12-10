"""
Builders for the press floor's machines and equipment (Blender 5.2), used by plant_floor.py. Coordinates are glTF
(y up, the building toward -z). Each builder adds geometry to a bmesh; material indices refer to the object's list.
"""
import math

import numpy as np

import gw_common as gw
import plant_common as pc


def B(bm, x0, x1, y0, y1, z0, z1, mat=0, bevel=0.0, segs=1):
    """Axis-aligned box between two corners, material index mat."""
    c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    size = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    gw.bm_box(bm, c, size, mat=mat, bevel=bevel, segs=segs, uv_scale=1.0)


def C(bm, p0, p1, r, mat=0, segs=16, r2=None):
    gw.bm_cyl(bm, p0, p1, r, mat=mat, segs=segs, radius2=r2)


def tint_mats(obj, cols, grime=None):
    """Vertex colors by material index (cols[i] linear RGB), times an optional grime(pos) factor."""
    me = obj.data
    c = np.ones((len(me.vertices), 3), dtype=np.float32)
    for p in me.polygons:
        c[list(p.vertices)] = cols[min(p.material_index, len(cols) - 1)]
    if grime is not None:
        g = np.asarray(grime(pc.world_verts(obj)), dtype=np.float32)
        c *= g[:, None] if g.ndim == 1 else g
    gw.set_vertex_colors(me, np.clip(c, 0.0, 1.0))
    return obj


def chipped_paint(name, base_srgb, seed, size=1024, under=(0.42, 0.42, 0.40), coverage=0.985, oil=0.45):
    """Machine enamel worn through to primer and bare steel at chips, with oil runs and handling grime. 1 m tile."""
    paint = pc.chipped_mask(size, seed, coverage=coverage, cells=26)
    lo = gw.fbm((size, size), 5, seed + 1, 5, periodic=True)
    mid = gw.fbm((size, size), 40, seed + 2, 4, periodic=True)
    runs = np.repeat(gw.fbm((8, size), 110, seed + 3, 3, periodic=True)[:1], size, axis=0) * gw.fbm((size, size), 3, seed + 4, 2, periodic=True)
    dirt = np.clip((lo - 0.48) * 1.8, 0, 1) * 0.35 + np.clip((runs - 0.42) * 3.0, 0, 1) * oil
    col = np.asarray(base_srgb, dtype=np.float32) * (0.92 + 0.08 * mid[:, :, None])
    col = col * (1.0 - np.clip(dirt, 0, 0.75)[:, :, None] * np.array([0.55, 0.58, 0.62], dtype=np.float32))
    bare = np.asarray(under, dtype=np.float32) * (0.8 + 0.4 * mid[:, :, None])
    p = paint[:, :, None]
    col = col * p + bare * (1.0 - p)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.48 + 0.25 * dirt - 0.15 * (1.0 - paint), 0.08, 1.0)
    orm[:, :, 2] = (1.0 - paint) * 0.3
    nrm = gw.height_to_normal(paint * 0.0007 + mid * 0.0003, 1.0)
    return gw.pbr_material(name, color=gw.np_image(name + "_color", col), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm[::2, ::2], "Non-Color"), vertex_color=True)


# ---------------------------------------------------------------------------
# A 400-ton straight-side press (Kramer-Voss): frame, slide, die set. Front (operator side) faces +z; the strip
# runs along x through the windows in the uprights. Frame material indices: 0 press enamel, 1 bare steel,
# 2 dark machinery, 3 guard yellow, 4 status LED, 5 HMI screen, 6 lens plastic.
# ---------------------------------------------------------------------------
FRAME_TINT = [(1.0, 1.0, 1.0), (0.55, 0.56, 0.57), (0.13, 0.14, 0.15), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0), (0.32, 0.04, 0.03)]
CROWN_TOP = 7.1


def press_frame(bm, px, z):
    # Bed on its plinth, stiffening ribs down the front, the bolster with T-slots.
    B(bm, px - 1.65, px + 1.65, 0.0, 0.2, z - 1.35, z + 1.35, 0)
    B(bm, px - 1.55, px + 1.55, 0.2, 1.0, z - 1.25, z + 1.25, 0, bevel=0.02)
    for dx in (-1.0, 0.0, 1.0):
        for s in (-1, 1):
            B(bm, px + dx - 0.05, px + dx + 0.05, 0.2, 0.97, z + s * 1.25, z + s * 1.31, 0)
    B(bm, px - 1.2, px + 1.2, 1.0, 1.12, z - 1.0, z + 1.0, 1)
    for s in (-0.8, -0.4, 0.4, 0.8):
        B(bm, px - 1.2, px + 1.2, 1.119, 1.123, z + s - 0.022, z + s + 0.022, 2)
    # Uprights: a front and a rear column each side with the feed window between them at die height.
    for dx in (-1.25, 1.25):
        x0, x1 = px + dx - 0.3, px + dx + 0.3
        B(bm, x0, x1, 1.0, 5.6, z + 0.5, z + 1.15, 0, bevel=0.015)
        B(bm, x0, x1, 1.0, 5.6, z - 1.15, z - 0.5, 0, bevel=0.015)
        B(bm, x0, x1, 1.0, 1.1, z - 0.5, z + 0.5, 0)
        B(bm, x0, x1, 2.05, 5.6, z - 0.5, z + 0.5, 0)
        # Gibs on the inner faces that guide the slide.
        s = 1 if dx < 0 else -1
        B(bm, px + dx + s * 0.3, px + dx + s * 0.34, 2.1, 5.5, z - 0.45, z + 0.45, 1)
        for yb in np.arange(2.3, 5.4, 0.5):
            C(bm, (px + dx + s * 0.34, yb, z - 0.35), (px + dx + s * 0.36, yb, z - 0.35), 0.018, 1, segs=6)
            C(bm, (px + dx + s * 0.34, yb, z + 0.35), (px + dx + s * 0.36, yb, z + 0.35), 0.018, 1, segs=6)
    # Crown, its lower band, tie-rod nuts on top.
    B(bm, px - 1.65, px + 1.65, 5.6, 5.76, z - 1.35, z + 1.35, 0)
    B(bm, px - 1.6, px + 1.6, 5.76, CROWN_TOP, z - 1.3, z + 1.3, 0, bevel=0.06, segs=2)
    for sx in (-1.25, 1.25):
        for sz in (-0.85, 0.85):
            C(bm, (px + sx, CROWN_TOP, z + sz), (px + sx, CROWN_TOP + 0.04, z + sz), 0.21, 1, segs=20)
            C(bm, (px + sx, CROWN_TOP + 0.04, z + sz), (px + sx, CROWN_TOP + 0.24, z + sz), 0.15, 1, segs=6)
            C(bm, (px + sx, CROWN_TOP + 0.24, z + sz), (px + sx, CROWN_TOP + 0.34, z + sz), 0.1, 1, segs=12)
    # Main drive motor on the crown (TEFC, cooling fins, fan cowl, conduit box), belted to the flywheel.
    my, mz, mx0, mx1 = CROWN_TOP + 0.42, z - 0.55, px + 0.1, px + 1.05
    B(bm, mx0 + 0.05, mx1 - 0.05, CROWN_TOP, CROWN_TOP + 0.14, mz - 0.3, mz + 0.3, 2)
    gw.bm_lathe(bm, (mx0, my, mz), (1, 0, 0), [(0.0, 0.0), (0.26, 0.0), (0.3, 0.05), (0.3, mx1 - mx0 - 0.05), (0.26, mx1 - mx0), (0.0, mx1 - mx0)],
                mat=2, segs=24)
    for t in np.arange(0.12, mx1 - mx0 - 0.08, 0.07):
        C(bm, (mx0 + t, my, mz), (mx0 + t + 0.015, my, mz), 0.325, 2, segs=24)
    C(bm, (mx0 - 0.2, my, mz), (mx0, my, mz), 0.27, 2, segs=24)
    B(bm, mx0 + 0.35, mx0 + 0.6, my + 0.28, my + 0.42, mz - 0.1, mz + 0.1, 2)
    C(bm, (mx1, my, mz), (px + 1.24, my, mz), 0.05, 1, segs=10)
    # Flywheel guard (round housing) and belt guard, safety yellow, on brackets.
    fy, fz = CROWN_TOP + 0.85, z + 0.45
    C(bm, (px + 1.18, fy, fz), (px + 1.52, fy, fz), 0.8, 3, segs=40)
    B(bm, px + 1.22, px + 1.48, my - 0.29, my + 0.29, mz, fz, 3)
    C(bm, (px + 1.22, my, mz), (px + 1.48, my, mz), 0.29, 3, segs=20)
    B(bm, px + 1.25, px + 1.45, CROWN_TOP, CROWN_TOP + 0.12, fz - 0.3, fz + 0.3, 0)
    # Clutch and brake on the far end of the crankshaft, its rotary air union and supply.
    C(bm, (px - 1.6, 6.45, z + 0.1), (px - 1.98, 6.45, z + 0.1), 0.5, 2, segs=32)
    C(bm, (px - 1.98, 6.45, z + 0.1), (px - 2.02, 6.45, z + 0.1), 0.3, 2, segs=24)
    C(bm, (px - 2.02, 6.45, z + 0.1), (px - 2.14, 6.45, z + 0.1), 0.07, 1, segs=10)
    gw.bm_tube(bm, gw.sag_curve((px - 2.14, 6.45, z + 0.1), (px - 1.62, 5.8, z - 1.0), 0.25, n=10), 0.018, mat=2, segs=6)
    # Slide counterbalance cylinders on the outside of each upright, with their air lines.
    for s in (-1, 1):
        cx = px + s * 1.72
        C(bm, (cx, 3.4, z + 0.25), (cx, 5.45, z + 0.25), 0.15, 0, segs=20)
        C(bm, (cx, 3.32, z + 0.25), (cx, 3.42, z + 0.25), 0.18, 0, segs=20)
        C(bm, (cx, 5.43, z + 0.25), (cx, 5.53, z + 0.25), 0.18, 0, segs=20)
        B(bm, px + s * 1.55, cx + s * 0.02, 5.53, 5.63, z + 0.1, z + 0.4, 0)
        C(bm, (cx, 3.1, z + 0.25), (cx, 3.32, z + 0.25), 0.04, 1, segs=10)
        gw.bm_tube(bm, gw.sag_curve((cx + s * 0.12, 5.5, z + 0.25), (px + s * 1.6, 6.2, z - 0.9), 0.15, n=10), 0.016, mat=2, segs=6)
    # Surge tank for the counterbalance on saddles along the crown's front edge.
    gw.bm_lathe(bm, (px - 1.35, CROWN_TOP + 0.36, z + 0.78), (1, 0, 0),
                [(0.0, 0.0), (0.14, 0.03), (0.22, 0.12), (0.25, 0.25), (0.25, 1.35), (0.22, 1.48), (0.14, 1.57), (0.0, 1.6)], mat=0, segs=24)
    for t in (0.2, 1.4):
        B(bm, px - 1.35 + t - 0.06, px - 1.35 + t + 0.06, CROWN_TOP, CROWN_TOP + 0.2, z + 0.6, z + 0.96, 0)
    # Walkway rail around the crown (the ladder comes up at the +x front corner), safety yellow.
    rails = [((-1.55, -1.25), (1.55, -1.25)), ((-1.55, -1.25), (-1.55, 1.25)), ((-1.55, 1.25), (1.25, 1.25)), ((1.58, -1.25), (1.58, 0.9))]
    for (a, b) in rails:
        for y in (CROWN_TOP + 0.55, CROWN_TOP + 1.07):
            C(bm, (px + a[0], y, z + a[1]), (px + b[0], y, z + b[1]), 0.021, 3, segs=8)
    for (x, zz) in ((-1.55, -1.25), (1.55, -1.25), (-1.55, 1.25), (1.25, 1.25), (1.58, 0.9), (0.0, -1.25), (0.0, 1.25), (-1.55, 0.0)):
        C(bm, (px + x, CROWN_TOP, z + zz), (px + x, CROWN_TOP + 1.07, z + zz), 0.021, 3, segs=8)
    # Ladder up the +x front corner.
    for dz in (-0.2, 0.2):
        C(bm, (px + 1.66, 0.0, z + 1.2 + dz), (px + 1.66, CROWN_TOP + 1.07, z + 1.2 + dz), 0.021, 3, segs=8)
    for y in np.arange(0.3, CROWN_TOP, 0.3):
        C(bm, (px + 1.66, y, z + 1.0), (px + 1.66, y, z + 1.4), 0.016, 3, segs=6)
    for y in (1.5, 4.5):
        B(bm, px + 1.55, px + 1.66, y - 0.03, y + 0.03, z + 1.0, z + 1.04, 1)
    # Lube: the pump and reservoir on the rear column, copper lines up the front of each upright to the gibs.
    B(bm, px - 1.62, px - 1.55, 1.3, 1.75, z - 1.05, z - 0.6, 2)
    B(bm, px - 1.72, px - 1.62, 1.35, 1.7, z - 1.0, z - 0.65, 0)
    for s in (-1, 1):
        x = px + s * 1.0
        C(bm, (x, 1.12, z + 1.17), (x, 5.4, z + 1.17), 0.006, 1, segs=5)
        B(bm, x - 0.05, x + 0.05, 3.0, 3.14, z + 1.15, z + 1.19, 1)
    # Light curtains across the die opening: yellow housings, red lens strips, a status LED on top.
    for s in (-1, 1):
        x = px + s * 1.0
        B(bm, x - 0.025, x + 0.025, 1.0, 2.05, z + 1.42, z + 1.47, 3)
        B(bm, x - s * 0.026, x - s * 0.03, 1.05, 2.0, z + 1.425, z + 1.465, 6)
        C(bm, (x, 2.05, z + 1.445), (x, 2.07, z + 1.445), 0.012, 4, segs=8)
        for y in (1.25, 1.85):
            B(bm, x - 0.015, x + 0.015, y - 0.02, y + 0.02, z + 1.15, z + 1.42, 1)
    # Operator's HMI pendant on a swing arm off the +x upright.
    B(bm, px + 1.42, px + 1.48, 2.25, 2.3, z + 1.15, z + 1.66, 1)
    C(bm, (px + 1.45, 2.25, z + 1.64), (px + 1.45, 1.95, z + 1.64), 0.02, 1, segs=8)
    B(bm, px + 1.22, px + 1.62, 1.5, 1.95, z + 1.6, z + 1.72, 0, bevel=0.01)
    B(bm, px + 1.27, px + 1.57, 1.62, 1.88, z + 1.72, z + 1.725, 5)
    for k in range(4):
        B(bm, px + 1.28 + k * 0.08, px + 1.34 + k * 0.08, 1.53, 1.58, z + 1.72, z + 1.73, 2)


def press_ram(bm, px, z):
    """The slide (press enamel); steel and die parts are separate children so the slide stays one mesh."""
    B(bm, px - 0.9, px + 0.9, 3.0, 4.05, z - 0.85, z + 0.85, 0, bevel=0.015)
    for dx in (-0.6, 0.6):
        B(bm, px + dx - 0.06, px + dx + 0.06, 3.7, 3.82, z + 0.85, z + 0.93, 0)
    # Slide adjust motor and its gearbox on the slide's front.
    B(bm, px - 0.25, px + 0.25, 3.55, 3.95, z + 0.85, z + 1.0, 0)


def press_ram_steel(bm, px, z):
    B(bm, px - 0.85, px + 0.85, 2.88, 3.0, z - 0.72, z + 0.72, 0)
    for sx in (-0.75, 0.75):
        for sz in (-0.6, 0.6):
            C(bm, (px + sx, 2.74, z + sz), (px + sx, 2.88, z + sz), 0.075, 0, segs=14)
    for s in (-1, 1):
        B(bm, px + s * 0.9, px + s * 0.93, 3.05, 4.0, z - 0.4, z + 0.4, 0)


def press_ram_die(bm, px, z):
    B(bm, px - 0.65, px + 0.65, 2.5, 2.88, z - 0.55, z + 0.55, 0, bevel=0.01)
    B(bm, px - 0.3, px + 0.3, 2.42, 2.5, z - 0.25, z + 0.25, 0)


def press_die(bm, px, z):
    """The lower die (die paint): its body and the forming block."""
    B(bm, px - 0.65, px + 0.65, 1.24, 1.5, z - 0.55, z + 0.55, 0, bevel=0.01)
    B(bm, px - 0.32, px + 0.32, 1.5, 1.56, z - 0.27, z + 0.27, 0)


def press_die_steel(bm, px, z):
    """Lower die shoe, four guide posts, hydraulic die clamps (index 1)."""
    B(bm, px - 0.85, px + 0.85, 1.12, 1.24, z - 0.72, z + 0.72, 0)
    for sx in (-0.75, 0.75):
        for sz in (-0.6, 0.6):
            C(bm, (px + sx, 1.24, z + sz), (px + sx, 2.3, z + sz), 0.045, 0, segs=12)
    for sx in (-1, 1):
        for sz in (-0.4, 0.4):
            B(bm, px + sx * 0.86, px + sx * 1.04, 1.12, 1.25, z + sz - 0.09, z + sz + 0.09, 1, bevel=0.01)


def press_cabinet(bm, px, z):
    """The press's control cabinet behind it (NEMA 12, two doors, a rotary disconnect), conduit to the crown.
    Indices: 0 cabinet gray, 1 steel, 2 dark, 3 disconnect red, 4 disconnect yellow plate."""
    x0, x1, z0, z1 = px + 0.35, px + 1.35, z - 2.3, z - 1.9
    B(bm, x0, x1, 0.0, 0.2, z0 + 0.03, z1 - 0.03, 2)
    B(bm, x0, x1, 0.2, 2.05, z0, z1, 0, bevel=0.012)
    B(bm, (x0 + x1) / 2 - 0.004, (x0 + x1) / 2 + 0.004, 0.25, 2.0, z0 - 0.003, z0, 2)
    for x in (x0 + 0.42, x1 - 0.42):
        B(bm, x - 0.015, x + 0.015, 1.05, 1.3, z0 - 0.04, z0, 1)
    C(bm, (x0 + 0.2, 1.4, z0), (x0 + 0.2, 1.4, z0 - 0.03), 0.07, 4, segs=16)
    B(bm, x0 + 0.17, x0 + 0.23, 1.32, 1.48, z0 - 0.05, z0 - 0.03, 3)
    C(bm, (x1 - 0.15, 2.05, z0 + 0.2), (x1 - 0.15, 5.8, z0 + 0.2), 0.026, 1, segs=8)
    C(bm, (x1 - 0.15, 5.8, z0 + 0.2), (x1 - 0.15, 5.8, z - 1.3), 0.026, 1, segs=8)
    C(bm, (x0 + 0.2, 2.05, z0 + 0.2), (x0 + 0.2, 2.6, z0 + 0.2), 0.02, 1, segs=8)


def coil(bm, cx, cy, cz, r_in, r_out, width, axis="z"):
    """A steel coil, eye horizontal, with three steel bands through the eye. 0 coil steel, 1 bands."""
    ax = (0, 0, 1) if axis == "z" else (1, 0, 0)
    h = width / 2
    prof = [(r_in, -h), (r_out - 0.01, -h), (r_out, -h + 0.01), (r_out, h - 0.01), (r_out - 0.01, h), (r_in, h), (r_in, -h)]
    gw.bm_lathe(bm, (cx, cy, cz), ax, prof, mat=0, segs=48)
    # Bands: thin straps around the wall of the coil at three angles.
    for a in (0.3, 2.4, 4.5):
        ca, sa = math.cos(a), math.sin(a)
        for mid in (r_out + 0.002, r_in - 0.002):
            gw.bm_box(bm, (cx + ca * mid, cy + sa * mid, cz) if axis == "z" else (cx, cy + sa * mid, cz + ca * mid),
                      (0.004, 0.032, width + 0.008) if axis == "z" else (width + 0.008, 0.032, 0.004), mat=1,
                      rot=_rot_about(axis, a), uv_scale=1.0)
        for s in (-1, 1):
            mid = (r_in + r_out) / 2
            L = r_out - r_in + 0.008
            if axis == "z":
                gw.bm_box(bm, (cx + ca * mid, cy + sa * mid, cz + s * (h + 0.002)), (L, 0.032, 0.004), mat=1, rot=_rot_about(axis, a), uv_scale=1.0)
            else:
                gw.bm_box(bm, (cx + s * (h + 0.002), cy + sa * mid, cz + ca * mid), (0.004, 0.032, L), mat=1, rot=_rot_about(axis, a), uv_scale=1.0)


def _rot_about(axis, a):
    """Blender rotation matrix turning the +x direction (glTF) by angle a toward +y, about the coil axis."""
    from mathutils import Matrix
    if axis == "z":
        # glTF z is Blender -y: turning glTF +x toward +y (Blender +z) is a rotation about Blender -y.
        return Matrix.Rotation(-a, 3, "Y")
    # Axis x: the band's long side is along glTF z (Blender -y); turn it toward +y (Blender +z) about Blender x.
    return Matrix.Rotation(-a, 3, "X")


def blank_stack(bm, x, z, n, w=0.9, d=0.55, t=0.0015, y0=0.14, yaw=0.0):
    """Two stacks of sheared steel blanks on a pallet, each banded twice each way. 0 steel, 1 band, 2 pallet wood."""
    from mathutils import Matrix
    rot = Matrix.Rotation(yaw, 3, "Z")
    c, s = math.cos(yaw), math.sin(yaw)

    def P(dx, dz):
        return (x + c * dx + s * dz, z - s * dx + c * dz)

    # Pallet (1.0 x 1.2 m): deck boards and three stringers.
    for k in range(7):
        a = P(-0.5 + k * (1.0 / 6), 0.0)
        gw.bm_box(bm, (a[0], y0 - 0.01, a[1]), (0.09, 0.02, 1.2), mat=2, rot=rot, uv_scale=1.0)
    for dz in (-0.55, 0.0, 0.55):
        a = P(0.0, dz)
        gw.bm_box(bm, (a[0], (y0 - 0.02) / 2, a[1]), (1.0, y0 - 0.02, 0.1), mat=2, rot=rot, uv_scale=1.0)
    hgt = n * t
    top = y0 + hgt
    for dz in (-0.29, 0.29):
        a = P(0.0, dz)
        gw.bm_box(bm, (a[0], y0 + hgt / 2, a[1]), (w, hgt, d), mat=0, rot=rot, uv_scale=1.0)
        # Bands over the top and down both sides.
        for bz in (-0.15, 0.15):
            b = P(0.0, dz + bz)
            gw.bm_box(bm, (b[0], top + 0.001, b[1]), (w + 0.006, 0.002, 0.03), mat=1, rot=rot, uv_scale=1.0)
            for sx in (-1, 1):
                e = P(sx * (w / 2 + 0.002), dz + bz)
                gw.bm_box(bm, (e[0], y0 + hgt / 2, e[1]), (0.002, hgt, 0.03), mat=1, rot=rot, uv_scale=1.0)
        for bx in (-0.25, 0.25):
            b = P(bx, dz)
            gw.bm_box(bm, (b[0], top + 0.001, b[1]), (0.03, 0.002, d + 0.006), mat=1, rot=rot, uv_scale=1.0)
