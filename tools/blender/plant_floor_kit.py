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


def chipped_paint(name, base_srgb, seed, size=1024, under=(0.42, 0.42, 0.40), coverage=0.985, oil=0.45, roughness=0.48, metal_chip=0.3):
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
    orm[:, :, 1] = np.clip(roughness + 0.22 * dirt - 0.12 * (1.0 - paint), 0.12, 0.98)
    orm[:, :, 2] = (1.0 - paint) * metal_chip
    nrm = gw.height_to_normal(paint * 0.0007 + mid * 0.0003, 1.0)
    return gw.pbr_material(name, color=gw.np_image(name + "_color", col), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm[::2, ::2], "Non-Color"), vertex_color=True)


# ---------------------------------------------------------------------------
# A 400-ton straight-side press (Kramer-Voss): frame, slide, die set. Front (operator side) faces +z; the strip
# runs along x through the windows in the uprights. Frame material indices: 0 press enamel, 1 bare steel,
# 2 dark machinery, 3 guard yellow, 4 status LED green, 5 HMI screen, 6 lens plastic, 7 matte crown enamel,
# 8 E-stop red, 9 status LED amber.
# ---------------------------------------------------------------------------
FRAME_TINT = [
    (1.0, 1.0, 1.0), (0.64, 0.66, 0.68), (0.18, 0.19, 0.21), (1.0, 1.0, 1.0),
    (1.0, 1.0, 1.0), (1.0, 1.0, 1.0), (0.32, 0.04, 0.03), (1.0, 1.0, 1.0),
    pc.hexc("#d6241b"), (1.0, 1.0, 1.0),
]
CROWN_TOP = 7.1


def press_frame(bm, px, z, crown_mat=7, discharge_notch=False):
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
        # Worn machined steel corner bevel strips on the operator-facing upright edges so press silhouettes read cleanly.
        for cx_e in (x0, x1):
            B(bm, cx_e - 0.012, cx_e + 0.012, 1.06, 5.56, z + 1.138, z + 1.162, 1)
        if discharge_notch and dx > 0:
            # Recessed discharge chute notch through the +x window sill so the chute clears the blue sill cleanly.
            B(bm, x0, x1, 1.0, 1.1, z - 0.5, z - 0.34, 0)
            B(bm, x0, x1, 1.0, 1.1, z + 0.34, z + 0.5, 0)
            B(bm, x0, x1, 1.0, 1.02, z - 0.34, z + 0.34, 0)
        else:
            B(bm, x0, x1, 1.0, 1.1, z - 0.5, z + 0.5, 0)
        B(bm, x0, x1, 2.05, 5.6, z - 0.5, z + 0.5, 0)
        # Gibs on the inner faces that guide the slide.
        s = 1 if dx < 0 else -1
        B(bm, px + dx + s * 0.3, px + dx + s * 0.34, 2.1, 5.5, z - 0.45, z + 0.45, 1)
        for yb in np.arange(2.3, 5.4, 0.5):
            C(bm, (px + dx + s * 0.34, yb, z - 0.35), (px + dx + s * 0.36, yb, z - 0.35), 0.018, 1, segs=6)
            C(bm, (px + dx + s * 0.34, yb, z + 0.35), (px + dx + s * 0.36, yb, z + 0.35), 0.018, 1, segs=6)
    # Crown, its lower band, tie-rod nuts on top (uses high-roughness matte crown enamel to avoid highbay glare).
    B(bm, px - 1.65, px + 1.65, 5.6, 5.76, z - 1.35, z + 1.35, crown_mat)
    B(bm, px - 1.6, px + 1.6, 5.76, CROWN_TOP, z - 1.3, z + 1.3, crown_mat, bevel=0.06, segs=2)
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
    B(bm, px + 1.25, px + 1.45, CROWN_TOP, CROWN_TOP + 0.12, fz - 0.3, fz + 0.3, crown_mat)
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
                [(0.0, 0.0), (0.14, 0.03), (0.22, 0.12), (0.25, 0.25), (0.25, 1.35), (0.22, 1.48), (0.14, 1.57), (0.0, 1.6)], mat=crown_mat, segs=24)
    for t in (0.2, 1.4):
        B(bm, px - 1.35 + t - 0.06, px - 1.35 + t + 0.06, CROWN_TOP, CROWN_TOP + 0.2, z + 0.6, z + 0.96, crown_mat)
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
    # Operator's HMI pendant on a swing arm off the +x upright: dark bezel, UV-mapped PLC screen, status LEDs, E-stop.
    B(bm, px + 1.42, px + 1.48, 2.25, 2.3, z + 1.15, z + 1.66, 1)
    C(bm, (px + 1.45, 2.25, z + 1.64), (px + 1.45, 1.97, z + 1.64), 0.02, 1, segs=8)
    B(bm, px + 1.20, px + 1.66, 1.46, 1.98, z + 1.60, z + 1.72, 0, bevel=0.01)
    # Recessed dark bezel frame around the PLC screen.
    B(bm, px + 1.23, px + 1.63, 1.61, 1.94, z + 1.718, z + 1.726, 2)
    # Front-facing (+z) PLC readout quad with exact 0..1 UVs.
    uv = bm.loops.layers.uv.verify()
    sx0, sx1, sy0, sy1, szf = px + 1.248, px + 1.612, 1.628, 1.922, z + 1.728
    sf = pc.bm_quad(bm, (sx0, sy0, szf), (sx1, sy0, szf), (sx1, sy1, szf), (sx0, sy1, szf), mat=5)
    for lp, (uu, vv) in zip(sf.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv].uv = (uu, vv)
    # Status indicator LEDs (green RUN, amber WARN, dark FAULT) on the lower-left bezel.
    C(bm, (px + 1.255, 1.565, z + 1.72), (px + 1.255, 1.565, z + 1.734), 0.011, 4, segs=10)
    C(bm, (px + 1.292, 1.565, z + 1.72), (px + 1.292, 1.565, z + 1.734), 0.011, 9, segs=10)
    C(bm, (px + 1.329, 1.565, z + 1.72), (px + 1.329, 1.565, z + 1.732), 0.011, 6, segs=10)
    # Tactile membrane softkeys below the LEDs.
    for k in range(4):
        B(bm, px + 1.242 + k * 0.056, px + 1.288 + k * 0.056, 1.492, 1.532, z + 1.72, z + 1.730, 2)
    # Yellow legend plate + red mushroom E-stop button on the lower-right of the HMI housing.
    B(bm, px + 1.515, px + 1.625, 1.485, 1.595, z + 1.720, z + 1.727, 3)
    C(bm, (px + 1.57, 1.54, z + 1.727), (px + 1.57, 1.54, z + 1.745), 0.014, 2, segs=10)
    C(bm, (px + 1.57, 1.54, z + 1.745), (px + 1.57, 1.54, z + 1.768), 0.028, 8, segs=14)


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
    """Authentic NEMA 12 industrial press control enclosure behind each press, fully detailed on the +x (station-facing),
    +z (press/aisle-facing), and -z faces: beveled hinged doors, seams, barrel hinges, chrome latches, padlockable rotary
    disconnect switch, DANGER 480 VOLTS placard, red E-stop mushroom button, green/amber pilot lights, cooling louvers,
    and top galvanized EMT conduit drops.
    Indices: 0 NEMA gray enamel, 1 brushed/galv steel, 2 dark rubber/plastic, 3 safety red, 4 safety yellow,
    5 DANGER 480 VOLTS placard, 6 green RUN pilot LED, 7 amber pilot LED."""
    x0, x1, z0, z1 = px + 0.35, px + 1.35, z - 2.3, z - 1.9
    xm = (x0 + x1) * 0.5
    zm = (z0 + z1) * 0.5
    uv = bm.loops.layers.uv.verify()

    def _uv_face(a, b, c, d, mat):
        f = pc.bm_quad(bm, a, b, c, d, mat=mat)
        for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    # Recessed matte-black steel floor plinth with bolted anchor base flange.
    B(bm, x0 - 0.015, x1 + 0.015, 0.0, 0.022, z0 - 0.012, z1 + 0.012, 2)
    B(bm, x0 + 0.015, x1 - 0.015, 0.022, 0.20, z0 + 0.025, z1 - 0.025, 2)
    # Main beveled NEMA 12 sheet-steel cabinet shell + drip-shield top overhang lip.
    B(bm, x0, x1, 0.20, 2.05, z0, z1, 0, bevel=0.012)
    B(bm, x0 - 0.012, x1 + 0.014, 2.035, 2.062, z0 - 0.014, z1 + 0.014, 0, bevel=0.005)

    # --- EAST (+x) STATION-FACING CONTROL DOOR (stares directly at Press 4 operator station!) ---
    # Recessed dark gasket frame & beveled hinged side access/control door panel.
    B(bm, x1 - 0.002, x1 + 0.006, 0.25, 2.00, z0 + 0.025, z1 - 0.025, 2)
    B(bm, x1 + 0.002, x1 + 0.016, 0.265, 1.985, z0 + 0.036, z1 - 0.036, 0, bevel=0.004)
    # Three vertical stainless barrel hinges along north stile (z0 + 0.036) & two quarter-turn chrome latches on south stile.
    for yh in (0.48, 1.12, 1.76):
        C(bm, (x1 + 0.016, yh - 0.028, z0 + 0.036), (x1 + 0.016, yh + 0.028, z0 + 0.036), 0.009, 1, segs=10)
    for yl in (0.82, 1.56):
        B(bm, x1 + 0.014, x1 + 0.030, yl - 0.020, yl + 0.020, z1 - 0.068, z1 - 0.044, 1, bevel=0.002)
        B(bm, x1 + 0.026, x1 + 0.038, yl - 0.006, yl + 0.006, z1 - 0.072, z1 - 0.042, 2)
    # Crisp UV-mapped DANGER 480 VOLTS placard centered on upper door (+x normal: looking -x, left=+z, right=-z).
    _uv_face((x1 + 0.0185, 1.68, z1 - 0.065), (x1 + 0.0185, 1.68, z0 + 0.065),
             (x1 + 0.0185, 1.88, z0 + 0.065), (x1 + 0.0185, 1.88, z1 - 0.065), 5)
    # Padlockable rotary main disconnect switch (yellow flange plate, dark rotary collar, red pistol handle, steel padlock hasp).
    dy_sw, dz_sw = 1.44, zm - 0.045
    B(bm, x1 + 0.015, x1 + 0.024, dy_sw - 0.056, dy_sw + 0.056, dz_sw - 0.056, dz_sw + 0.056, 4, bevel=0.003)
    C(bm, (x1 + 0.024, dy_sw, dz_sw), (x1 + 0.042, dy_sw, dz_sw), 0.030, 2, segs=16)
    B(bm, x1 + 0.040, x1 + 0.066, dy_sw - 0.058, dy_sw + 0.058, dz_sw - 0.015, dz_sw + 0.015, 3, bevel=0.004)
    B(bm, x1 + 0.032, x1 + 0.054, dy_sw - 0.048, dy_sw - 0.024, dz_sw + 0.016, dz_sw + 0.044, 1, bevel=0.002)  # lockout hasp
    # Red mushroom E-stop button on yellow safety legend plate at operator hand height.
    ey_sw, ez_sw = 1.18, zm + 0.065
    B(bm, x1 + 0.015, x1 + 0.023, ey_sw - 0.038, ey_sw + 0.038, ez_sw - 0.038, ez_sw + 0.038, 4, bevel=0.003)
    C(bm, (x1 + 0.023, ey_sw, ez_sw), (x1 + 0.042, ey_sw, ez_sw), 0.016, 2, segs=12)
    C(bm, (x1 + 0.042, ey_sw, ez_sw), (x1 + 0.064, ey_sw, ez_sw), 0.028, 3, segs=16)
    # Green RUN and amber FAULT pilot indicator lights in chrome bezels beside the E-stop.
    for pz_l, lmat in ((zm - 0.075, 6), (zm - 0.015, 7)):
        C(bm, (x1 + 0.015, 1.21, pz_l), (x1 + 0.028, 1.21, pz_l), 0.018, 1, segs=14)
        C(bm, (x1 + 0.028, 1.21, pz_l), (x1 + 0.040, 1.21, pz_l), 0.013, lmat, segs=14)
    # Lower stamped cooling vent louvers on the +x door.
    B(bm, x1 + 0.015, x1 + 0.020, 0.36, 0.64, z0 + 0.075, z1 - 0.075, 2)
    for lv in range(7):
        ylv = 0.385 + lv * 0.036
        B(bm, x1 + 0.018, x1 + 0.026, ylv, ylv + 0.014, z0 + 0.082, z1 - 0.082, 0)

    # --- SOUTH (+z, aisle/chute-facing) & NORTH (-z) DOUBLE NEMA DOORS ---
    for z_face, sgn_z in ((z1, 1.0), (z0, -1.0)):
        # Dark perimeter gasket reveal + vertical center door split seam + two beveled door leaves.
        B(bm, x0 + 0.028, x1 - 0.028, 0.25, 2.00, z_face - 0.002 if sgn_z > 0 else z_face - 0.006,
          z_face + 0.006 if sgn_z > 0 else z_face + 0.002, 2)
        for (xa, xb) in ((x0 + 0.038, xm - 0.006), (xm + 0.006, x1 - 0.038)):
            za_d = z_face + (0.002 if sgn_z > 0 else -0.016)
            zb_d = z_face + (0.016 if sgn_z > 0 else -0.002)
            B(bm, xa, xb, 0.265, 1.985, za_d, zb_d, 0, bevel=0.004)
        # Three barrel hinges on each outer door edge.
        for xh in (x0 + 0.034, x1 - 0.034):
            for yh in (0.48, 1.12, 1.76):
                C(bm, (xh, yh - 0.028, z_face + sgn_z * 0.016), (xh, yh + 0.028, z_face + sgn_z * 0.016), 0.009, 1, segs=10)
        # Dual chrome 3-point vault latch handles flanking center door seam.
        for xl in (xm - 0.055, xm + 0.055):
            B(bm, xl - 0.014, xl + 0.014, 1.04, 1.24, z_face + sgn_z * 0.014, z_face + sgn_z * 0.036, 1, bevel=0.003)
            B(bm, xl - 0.012, xl + 0.012, 1.09, 1.19, z_face + sgn_z * 0.034, z_face + sgn_z * 0.052, 2, bevel=0.002)
        # Padlockable rotary disconnect switch on the upper-right / upper-left flange.
        x_dis = x1 - 0.22 if sgn_z > 0 else x0 + 0.22
        B(bm, x_dis - 0.062, x_dis + 0.062, 1.38, 1.50, z_face + sgn_z * 0.015, z_face + sgn_z * 0.026, 4, bevel=0.003)
        C(bm, (x_dis, 1.44, z_face + sgn_z * 0.026), (x_dis, 1.44, z_face + sgn_z * 0.044), 0.028, 2, segs=16)
        B(bm, x_dis - 0.015, x_dis + 0.015, 1.385, 1.495, z_face + sgn_z * 0.042, z_face + sgn_z * 0.066, 3, bevel=0.004)
        # DANGER 480 VOLTS placard on upper door leaf.
        zf_p = z_face + sgn_z * 0.0185
        xp0, xp1 = (x0 + 0.11, xm - 0.07) if sgn_z > 0 else (xm + 0.07, x1 - 0.11)
        if sgn_z > 0:
            _uv_face((xp0, 1.64, zf_p), (xp1, 1.64, zf_p), (xp1, 1.86, zf_p), (xp0, 1.86, zf_p), 5)
        else:
            _uv_face((xp1, 1.64, zf_p), (xp0, 1.64, zf_p), (xp0, 1.86, zf_p), (xp1, 1.86, zf_p), 5)
        # Green + amber pilot lights and E-stop on the operator-visible +z front face as well.
        if sgn_z > 0:
            for xpl, lmat in ((x0 + 0.16, 6), (x0 + 0.24, 7)):
                C(bm, (xpl, 1.46, z_face + 0.015), (xpl, 1.46, z_face + 0.028), 0.018, 1, segs=12)
                C(bm, (xpl, 1.46, z_face + 0.028), (xpl, 1.46, z_face + 0.040), 0.013, lmat, segs=12)
            B(bm, x0 + 0.30, x0 + 0.38, 1.42, 1.50, z_face + 0.015, z_face + 0.024, 4, bevel=0.003)
            C(bm, (x0 + 0.34, 1.46, z_face + 0.024), (x0 + 0.34, 1.46, z_face + 0.042), 0.015, 2, segs=12)
            C(bm, (x0 + 0.34, 1.46, z_face + 0.042), (x0 + 0.34, 1.46, z_face + 0.064), 0.026, 3, segs=16)

    # --- TOP GALVANIZED EMT CONDUIT DROPS + BOLTED MYERS HUBS + UNISTRUT CLAMP BAR ---
    conduit_specs = [
        (x1 - 0.14, zm, 0.028, 5.85, True),    # main 480V feeder riser to crown
        (x1 - 0.28, zm, 0.022, 5.85, True),    # control wiring EMT conduit to crown
        (x0 + 0.22, zm, 0.020, 4.40, False),   # auxiliary sensor/PLC conduit drop
    ]
    for (cx_c, cz_c, cr_c, top_y, bend_crown) in conduit_specs:
        # Bolted hexagonal Myers hub flange on cabinet top.
        C(bm, (cx_c, 2.055, cz_c), (cx_c, 2.095, cz_c), cr_c * 1.45, 1, segs=6)
        C(bm, (cx_c, 2.095, cz_c), (cx_c, top_y, cz_c), cr_c, 1, segs=10)
        if bend_crown:
            C(bm, (cx_c, top_y, cz_c), (cx_c, top_y, z - 1.3), cr_c, 1, segs=10)
    # Horizontal Unistrut conduit support channel clamping the risers cleanly at y = 3.2 m.
    B(bm, x0 + 0.14, x1 - 0.06, 3.16, 3.22, zm - 0.042, zm + 0.042, 1, bevel=0.003)


def press_osha_pedestal(bm, px, z):
    """Authentic 1995 OSHA 1910.217 anti-tie-down two-hand press control pedestal at (px - 0.55, z + 2.05):
    bolted circular steel floor flange with 4 hex anchor bolts, gusseted steel column, rear EMT conduit drop,
    chamfered NEMA 12 industrial steel console, recessed dark anodized faceplate, safety-yellow C-shroud
    palm-button guard rings around left/right dual-hand wells, safety-yellow E-stop collar with locknut,
    3-position mode selector switch, amber pilot lamp, and crisp RUN / E-STOP legend plates.
    Indices: 0 industrial blue-gray steel enclosure, 1 safety yellow guard/collar, 2 dark anodized plate/conduit,
    3 galvanized/chrome steel bolts & fasteners, 4 UV-mapped RUN/E-STOP legend plate, 5 amber pilot lens."""
    cx, cz = px - 0.55, z + 2.05
    uv = bm.loops.layers.uv.verify()

    def _uv_quad(a, b, c, d, mat, u0=0.0, v0=0.0, u1=1.0, v1=1.0):
        f = pc.bm_quad(bm, a, b, c, d, mat=mat)
        for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv].uv = (uu, vv)

    # 1. Heavy beveled circular steel floor flange + 4 galvanized hex anchor bolts with washers + base gussets.
    C(bm, (cx, 0.0, cz), (cx, 0.022, cz), 0.215, 0, segs=20)
    C(bm, (cx, 0.022, cz), (cx, 0.028, cz), 0.198, 0, segs=20)
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        a = math.radians(ang_deg)
        bx, bz = cx + math.cos(a) * 0.162, cz + math.sin(a) * 0.162
        C(bm, (bx, 0.022, bz), (bx, 0.028, bz), 0.017, 3, segs=12)
        C(bm, (bx, 0.028, bz), (bx, 0.042, bz), 0.012, 3, segs=6)
        C(bm, (bx, 0.042, bz), (bx, 0.050, bz), 0.007, 3, segs=8)
    for sx, sz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        B(bm, cx + sx * 0.068 - (0.032 if sx else 0.006), cx + sx * 0.068 + (0.032 if sx else 0.006),
          0.024, 0.125, cz + sz * 0.068 - (0.032 if sz else 0.006), cz + sz * 0.068 + (0.032 if sz else 0.006), 0, bevel=0.002)

    # 2. Heavy-wall tubular pedestal column + welded upper console flange + rear galvanized EMT conduit drop.
    C(bm, (cx, 0.024, cz), (cx, 0.942, cz), 0.044, 0, segs=14)
    B(bm, cx - 0.095, cx + 0.095, 0.922, 0.946, cz - 0.085, cz + 0.085, 0, bevel=0.004)
    C(bm, (cx + 0.072, 0.0, cz - 0.052), (cx + 0.072, 0.035, cz - 0.052), 0.020, 3, segs=10)
    C(bm, (cx + 0.072, 0.030, cz - 0.052), (cx + 0.072, 0.942, cz - 0.052), 0.013, 2, segs=10)
    for yc in (0.28, 0.62):
        B(bm, cx + 0.032, cx + 0.090, yc - 0.012, yc + 0.012, cz - 0.068, cz - 0.036, 3)

    # 3. Chamfered NEMA 12 industrial steel two-hand control console enclosure (y = 0.945..1.120).
    x0, x1 = px - 0.96, px - 0.14
    z0, z1 = z + 1.895, z + 2.205
    B(bm, x0, x1, 0.945, 1.118, z0, z1, 0, bevel=0.015, segs=2)
    B(bm, x0 + 0.028, x1 - 0.028, 1.115, 1.124, z0 + 0.024, z1 - 0.024, 2, bevel=0.003)
    for sx_b in (x0 + 0.044, x1 - 0.044):
        for sz_b in (z0 + 0.040, z1 - 0.040):
            C(bm, (sx_b, 1.124, sz_b), (sx_b, 1.130, sz_b), 0.006, 3, segs=6)

    # 4. Two safety-yellow OSHA 1910.217 anti-tie-down palm-button shroud rings (open toward operator +z).
    for dx in (-0.77, -0.33):
        bx, bz = px + dx, z + 2.045
        C(bm, (bx, 1.123, bz), (bx, 1.129, bz), 0.068, 1, segs=20)
        C(bm, (bx, 1.128, bz), (bx, 1.136, bz), 0.047, 2, segs=18)
        n_seg = 12
        a0_arc, a1_arc = math.radians(128.0), math.radians(412.0)
        r_in, r_out = 0.052, 0.066
        y_bot, y_top = 1.128, 1.182
        for k in range(n_seg):
            t0 = a0_arc + (a1_arc - a0_arc) * (k / n_seg)
            t1 = a0_arc + (a1_arc - a0_arc) * ((k + 1) / n_seg)
            tm = 0.5 * (t0 + t1)
            seg_len = max((t1 - t0) * 0.5 * (r_in + r_out), 0.012) + 0.004
            rm = 0.5 * (r_in + r_out)
            wx = bx + math.cos(tm) * rm
            wz = bz + math.sin(tm) * rm
            F_sh = Frame(wx, wz, -tm)
            F_sh.box(bm, -0.007, 0.007, y_bot, y_top, -seg_len * 0.5, seg_len * 0.5, 1, bevel=0.002)
        for k in range(n_seg):
            t0 = a0_arc + (a1_arc - a0_arc) * (k / n_seg)
            t1 = a0_arc + (a1_arc - a0_arc) * ((k + 1) / n_seg)
            tm = 0.5 * (t0 + t1)
            seg_len = max((t1 - t0) * 0.061, 0.012) + 0.004
            F_sh = Frame(bx + math.cos(tm) * 0.061, bz + math.sin(tm) * 0.061, -tm)
            F_sh.box(bm, -0.011, 0.011, y_top - 0.004, y_top + 0.006, -seg_len * 0.5, seg_len * 0.5, 1, bevel=0.002)

    # 5. Center Emergency Stop yellow legend collar plate + knurled chrome nut + mode selector switch + amber pilot lens.
    ex, ez = px - 0.55, z + 2.095
    C(bm, (ex, 1.123, ez), (ex, 1.130, ez), 0.048, 1, segs=18)
    C(bm, (ex, 1.130, ez), (ex, 1.139, ez), 0.022, 3, segs=14)
    sx_r, sz_r = px - 0.615, z + 1.985
    C(bm, (sx_r, 1.123, sz_r), (sx_r, 1.134, sz_r), 0.017, 3, segs=12)
    B(bm, sx_r - 0.005, sx_r + 0.005, 1.134, 1.154, sz_r - 0.014, sz_r + 0.014, 2, bevel=0.002)
    ax_p, az_p = px - 0.485, z + 1.985
    C(bm, (ax_p, 1.123, az_p), (ax_p, 1.133, az_p), 0.015, 3, segs=12)
    C(bm, (ax_p, 1.133, az_p), (ax_p, 1.144, az_p), 0.011, 5, segs=12)

    # 6. Crisp engraved phenolic RUN / E-STOP legend plates on top deck (+y) and BOTH front (+z) and rear (-z) console faces!
    _uv_quad((x0 + 0.06, 1.1255, z + 2.168), (x1 - 0.06, 1.1255, z + 2.168),
             (x1 - 0.06, 1.1255, z + 2.128), (x0 + 0.06, 1.1255, z + 2.128),
             4, 0.0, 0.50, 1.0, 1.0)
    _uv_quad((x1 - 0.06, 1.1255, z + 1.930), (x0 + 0.06, 1.1255, z + 1.930),
             (x0 + 0.06, 1.1255, z + 1.968), (x1 - 0.06, 1.1255, z + 1.968),
             4, 0.0, 0.50, 1.0, 1.0)
    _uv_quad((x0 + 0.08, 0.995, z1 + 0.002), (x1 - 0.08, 0.995, z1 + 0.002),
             (x1 - 0.08, 1.078, z1 + 0.002), (x0 + 0.08, 1.078, z1 + 0.002),
             4, 0.0, 0.0, 1.0, 0.50)
    _uv_quad((x1 - 0.08, 0.995, z0 - 0.002), (x0 + 0.08, 0.995, z0 - 0.002),
             (x0 + 0.08, 1.078, z0 - 0.002), (x1 - 0.08, 1.078, z0 - 0.002),
             4, 0.0, 0.0, 1.0, 0.50)


def coil(bm, cx, cy, cz, r_in, r_out, width, axis="z", mat_body=0, mat_band=1, mat_end=None):
    """A steel coil, eye horizontal, with smooth beveled wrap walls, non-faceted planar-UV annular end faces,
    and three steel bands through the eye."""
    from mathutils import Vector

    if mat_end is None:
        mat_end = mat_body
    ax_g = (0, 0, 1) if axis == "z" else (1, 0, 0)
    h = width / 2
    bev = min(0.014, width * 0.05, (r_out - r_in) * 0.08)
    segs = 48
    o = Vector(gw.g2b(cx, cy, cz))
    ax = Vector(gw.g2b(*ax_g)).normalized()

    # Smooth outer wrap cylinder with rounded 2-step shoulder bevels (separate from flat end faces so normals never bleed).
    outer_prof = [
        (r_out - bev, h),
        (r_out - bev * 0.3, h - bev * 0.3),
        (r_out, h - bev),
        (r_out, -h + bev),
        (r_out - bev * 0.3, -h + bev * 0.3),
        (r_out - bev, -h),
    ]
    outer_faces = gw.bm_lathe(bm, (cx, cy, cz), ax_g, outer_prof, mat=mat_body, segs=segs)
    for f in outer_faces:
        f.normal_update()
        fc = f.calc_center_median() - o
        radial_out = fc - ax * fc.dot(ax)
        if radial_out.length_squared > 1e-8 and f.normal.dot(radial_out) < 0:
            f.normal_flip()

    # Smooth inner eye bore cylinder (normals guaranteed to point INWARD toward the coil axis).
    inner_prof = [
        (r_in + bev * 0.45, -h),
        (r_in, -h + bev * 0.45),
        (r_in, h - bev * 0.45),
        (r_in + bev * 0.45, h),
    ]
    inner_faces = gw.bm_lathe(bm, (cx, cy, cz), ax_g, inner_prof, mat=mat_body, segs=segs)
    for f in inner_faces:
        f.normal_update()
        fc = f.calc_center_median() - o
        radial_out = fc - ax * fc.dot(ax)
        if radial_out.length_squared > 1e-8 and f.normal.dot(radial_out) > 0:
            f.normal_flip()

    all_coil_faces = list(outer_faces) + list(inner_faces)
    # Flat annular end faces built as dedicated rings with planar circular UVs (0.5 +/- 0.48 * r/r_out)
    # and guaranteed outward axial normals (+sgn_end * ax), eliminating radial pie-slice faceting.
    ref = ax.cross(Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))).normalized()
    ref2 = ax.cross(ref)
    uv = bm.loops.layers.uv.verify()
    r_inner_cap = r_in + bev * 0.45
    r_outer_cap = r_out - bev
    for sgn_end in (-1.0, 1.0):
        t_pos = sgn_end * h
        want_n = ax * sgn_end
        ring_in = []
        ring_out = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ca, sa = math.cos(a), math.sin(a)
            radial = ref * ca + ref2 * sa
            ring_in.append((bm.verts.new(o + ax * t_pos + radial * r_inner_cap), ca, sa))
            ring_out.append((bm.verts.new(o + ax * t_pos + radial * r_outer_cap), ca, sa))
        for k in range(segs):
            k1 = (k + 1) % segs
            v_i0, ci0, si0 = ring_in[k]
            v_i1, ci1, si1 = ring_in[k1]
            v_o0, co0, so0 = ring_out[k]
            v_o1, co1, so1 = ring_out[k1]
            vs = (v_i0, v_i1, v_o1, v_o0)
            uvs = (
                (0.5 + 0.48 * ci0 * (r_inner_cap / r_out), 0.5 + 0.48 * si0 * (r_inner_cap / r_out)),
                (0.5 + 0.48 * ci1 * (r_inner_cap / r_out), 0.5 + 0.48 * si1 * (r_inner_cap / r_out)),
                (0.5 + 0.48 * co1 * (r_outer_cap / r_out), 0.5 + 0.48 * so1 * (r_outer_cap / r_out)),
                (0.5 + 0.48 * co0 * (r_outer_cap / r_out), 0.5 + 0.48 * so0 * (r_outer_cap / r_out)),
            )
            f = bm.faces.new(vs)
            f.material_index = mat_end
            f.smooth = False
            for lp, uv_pt in zip(f.loops, uvs):
                lp[uv].uv = uv_pt
            f.normal_update()
            if f.normal.dot(want_n) < 0:
                f.normal_flip()
            all_coil_faces.append(f)
    # Mark all coil shell faces keep_winding so obj_from_bm's recalc_face_normals never flips open shells inside-out.
    gw.keep_winding(bm, all_coil_faces)

    # Bands: thin straps around the wall of the coil at three angles.
    for a in (0.3, 2.4, 4.5):
        ca, sa = math.cos(a), math.sin(a)
        for mid in (r_out + 0.002, r_in - 0.002):
            gw.bm_box(bm, (cx + ca * mid, cy + sa * mid, cz) if axis == "z" else (cx, cy + sa * mid, cz + ca * mid),
                      (0.004, 0.032, width + 0.008) if axis == "z" else (width + 0.008, 0.032, 0.004), mat=mat_band,
                      rot=_rot_about(axis, a), uv_scale=1.0)
        for s in (-1, 1):
            mid = (r_in + r_out) / 2
            L = r_out - r_in + 0.008
            if axis == "z":
                gw.bm_box(bm, (cx + ca * mid, cy + sa * mid, cz + s * (h + 0.002)), (L, 0.032, 0.004), mat=mat_band, rot=_rot_about(axis, a), uv_scale=1.0)
            else:
                gw.bm_box(bm, (cx + s * (h + 0.002), cy + sa * mid, cz + ca * mid), (0.004, 0.032, L), mat=mat_band, rot=_rot_about(axis, a), uv_scale=1.0)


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


# ---------------------------------------------------------------------------
# Placed equipment: a local frame (x forward, y up, z to the right) at (x, z) turned by yaw (radians; positive
# turns +x toward -z, the same as a marker's yaw).
# ---------------------------------------------------------------------------
class Frame:
    def __init__(self, x, z, yaw=0.0):
        from mathutils import Matrix
        self.x, self.z = x, z
        self.c, self.s = math.cos(yaw), math.sin(yaw)
        self.rot = Matrix.Rotation(yaw, 3, "Z")

    def p(self, dx, y, dz):
        return (self.x + self.c * dx + self.s * dz, y, self.z - self.s * dx + self.c * dz)

    def d(self, dx, dy, dz):
        return (self.c * dx + self.s * dz, dy, -self.s * dx + self.c * dz)

    def box(self, bm, x0, x1, y0, y1, z0, z1, mat=0, bevel=0.0, segs=1):
        c = self.p((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        gw.bm_box(bm, c, (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mat=mat, bevel=bevel, segs=segs, rot=self.rot, uv_scale=1.0)

    def cyl(self, bm, a, b, r, mat=0, segs=16, r2=None):
        gw.bm_cyl(bm, self.p(*a), self.p(*b), r, mat=mat, segs=segs, radius2=r2)

    def lathe(self, bm, base, axis, profile, mat=0, segs=24):
        gw.bm_lathe(bm, self.p(*base), self.d(*axis), profile, mat=mat, segs=segs)


# Forklift (3,000 lb LP cushion-tire sit-down truck, the invented TORVIK), forks carrying a strapped pallet load.
# Indices: 0 body enamel, 1 dark paint (counterweight, mast, forks), 2 black (tires, seat, guard, straps, pedals),
# 3 bright steel (rims, valve stem, pedal arms), 4 amber strobe, 5 lens, 6 pallet wood, 7 corrugated carton,
# 8 satin painted steel LP propane cylinder.
FORKLIFT_TINT = [
    (1.0, 0.72, 0.5),
    (0.07, 0.075, 0.08),
    (0.025, 0.025, 0.025),
    (0.62, 0.63, 0.64),
    (1.0, 1.0, 1.0),
    (0.9, 0.9, 0.85),
    pc.hexc("#967247"),
    pc.hexc("#b59164"),
    (1.0, 1.0, 1.0),
]


def forklift(bm, x, z, yaw):
    F = Frame(x, z, yaw)
    # Lower frame chassis (low profile under operator footwell so legs/shins have full recessed clearance).
    F.box(bm, -0.95, 0.78, 0.12, 0.36, -0.49, 0.49, 0, bevel=0.018)
    # Counterweight (rounded at the back).
    F.box(bm, -1.18, -0.60, 0.10, 1.08, -0.535, 0.535, 1, bevel=0.07, segs=3)
    # Engine hood pedestal strictly under the seat (-0.62..-0.08), leaving x in (-0.08, +0.44) completely open as a footwell!
    F.box(bm, -0.62, -0.08, 0.36, 0.94, -0.47, 0.47, 0, bevel=0.03, segs=2)
    # Recessed operator footwell: non-slip black rubber floorboard, low yellow side sill lips, and open step-through entry.
    F.box(bm, -0.08, 0.45, 0.36, 0.40, -0.43, 0.43, 2, bevel=0.004)
    for s in (-1, 1):
        F.box(bm, -0.08, 0.44, 0.36, 0.43, s * 0.43, s * 0.49, 0, bevel=0.008)
    # Compact front cowl / dashboard bulkhead forward of the driver's shins (x = 0.44..0.68) + front wheel fenders.
    F.box(bm, 0.44, 0.68, 0.36, 1.04, -0.46, 0.46, 0, bevel=0.025, segs=2)
    F.box(bm, 0.42, 0.50, 0.88, 1.02, -0.34, 0.34, 2, bevel=0.008)  # dark dash gauge panel facing operator
    for s in (-1, 1):
        F.box(bm, 0.32, 0.82, 0.54, 0.62, s * 0.33, s * 0.54, 0, bevel=0.01)
    # Footwell operator pedals: left-center brake/inching pedal and right throttle treadle on steel arms.
    F.cyl(bm, (0.44, 0.47, -0.10), (0.34, 0.51, -0.10), 0.010, 3, segs=8)
    F.box(bm, 0.28, 0.37, 0.48, 0.54, -0.16, -0.04, 2, bevel=0.005)
    F.cyl(bm, (0.44, 0.43, 0.12), (0.33, 0.47, 0.12), 0.009, 3, segs=8)
    F.box(bm, 0.29, 0.41, 0.41, 0.48, 0.08, 0.17, 2, bevel=0.005)
    # Contoured suspension seat cushion with ergonomic waterfall front edge, lumbar backrest, and wide-set low hip bolsters.
    # Cushion top sits cleanly at y = 1.025 (dropping to 1.005 at the front knee waterfall) so seated denim thighs rest
    # flush ON TOP of the cushion with zero cushion-through-thigh or bolster-through-thigh clipping.
    F.box(bm, -0.54, -0.14, 0.94, 0.968, -0.23, 0.23, 1, bevel=0.008, segs=1)
    F.box(bm, -0.54, -0.16, 0.962, 1.025, -0.268, 0.268, 2, bevel=0.024, segs=3)
    F.box(bm, -0.20, -0.105, 0.955, 1.005, -0.254, 0.254, 2, bevel=0.020, segs=2)
    F.box(bm, -0.57, -0.45, 1.015, 1.445, -0.260, 0.260, 2, bevel=0.032, segs=3)
    F.box(bm, -0.465, -0.425, 1.085, 1.315, -0.22, 0.22, 2, bevel=0.018, segs=2)
    for s in (-1, 1):
        # Pushed outward ~4 cm and lowered ~4 cm so both seated denim thighs clear the hip bolsters with zero clipping.
        F.box(bm, -0.50, -0.27, 0.985, 1.090, s * 0.276, s * 0.312, 2, bevel=0.014, segs=2)
    # Steering column boot, angled column shaft, center hub, 3-spoke wheel rim, spinner knob, and outboard hydraulic levers.
    F.cyl(bm, (0.49, 1.00, 0.0), (0.42, 1.10, 0.0), 0.048, 2, segs=12)
    F.cyl(bm, (0.47, 1.03, 0.0), (0.21, 1.37, 0.0), 0.026, 2, segs=12)
    ax = (-0.607, 0.794, 0.0)
    F.cyl(bm, (0.228, 1.346, 0.0), (0.186, 1.402, 0.0), 0.052, 2, segs=14)
    F.cyl(bm, (0.186, 1.402, 0.0), (0.178, 1.412, 0.0), 0.032, 1, segs=12)
    F.lathe(bm, (0.195, 1.390, 0.0), ax, [
        (0.146, -0.016), (0.162, -0.019), (0.178, -0.012), (0.180, 0.0),
        (0.178, 0.012), (0.162, 0.019), (0.146, 0.016), (0.142, 0.0), (0.146, -0.016)
    ], mat=2, segs=28)
    # Three structural spokes linking center steering hub cleanly to the wheel rim.
    for s in (-1, 1):
        F.cyl(bm, (0.205, 1.378, s * 0.035), (0.196, 1.390, s * 0.156), 0.013, 2, segs=8)
    F.cyl(bm, (0.205, 1.378, 0.0), (0.078, 1.293, 0.0), 0.014, 2, segs=8)
    # Ergonomic hydraulic control levers tucked outboard of the wheel rim on the cowl right side.
    for k in range(3):
        lz = 0.23 + k * 0.048
        F.cyl(bm, (0.48, 1.00, lz), (0.29, 1.25, lz), 0.0085, 3, segs=8)
        F.cyl(bm, (0.29, 1.25, lz), (0.275, 1.29, lz), 0.020, 2, segs=10)
    # Wheels: cushion tires on steel rims.
    for (wx, r, w, tz) in ((0.55, 0.265, 0.18, 0.42), (-0.82, 0.205, 0.13, 0.38)):
        for s in (-1, 1):
            F.cyl(bm, (wx, r, s * (tz - w / 2)), (wx, r, s * (tz + w / 2)), r, 2, segs=28)
            F.cyl(bm, (wx, r, s * (tz + w / 2)), (wx, r, s * (tz + w / 2 + 0.006)), r * 0.62, 3, segs=20)
            for k in range(6):
                a = k * math.pi / 3
                F.cyl(bm, (wx + math.cos(a) * r * 0.42, r + math.sin(a) * r * 0.42, s * (tz + w / 2 + 0.006)),
                      (wx + math.cos(a) * r * 0.42, r + math.sin(a) * r * 0.42, s * (tz + w / 2 + 0.016)), 0.014, 3, segs=6)
    # Overhead guard: raked posts, side rails and cross slats.
    for s in (-1, 1):
        F.cyl(bm, (0.54, 0.95, s * 0.45), (0.58, 2.1, s * 0.45), 0.03, 2, segs=8)
        F.cyl(bm, (-0.88, 1.0, s * 0.45), (-0.78, 2.1, s * 0.45), 0.03, 2, segs=8)
        F.box(bm, -0.84, 0.64, 2.06, 2.13, s * 0.42, s * 0.48, 2)
    for k in range(9):
        xx = -0.78 + k * 0.165
        F.box(bm, xx - 0.025, xx + 0.025, 2.1, 2.14, -0.47, 0.47, 2)
    # Cast-aluminum strobe base collar + translucent ribbed amber dome + dark wire brush guard.
    F.cyl(bm, (-0.72, 2.13, 0.36), (-0.72, 2.175, 0.36), 0.062, 2, segs=16)
    F.lathe(bm, (-0.72, 2.175, 0.36), (0, 1, 0), [
        (0.052, 0.0), (0.054, 0.015), (0.051, 0.082), (0.044, 0.104), (0.026, 0.118), (0.0, 0.122)
    ], mat=4, segs=18)
    for ang_g in (0.0, 2.094, 4.189):
        gx_b = -0.72 + math.cos(ang_g) * 0.060
        gz_b = 0.36 + math.sin(ang_g) * 0.060
        F.cyl(bm, (gx_b, 2.17, gz_b), (gx_b, 2.30, gz_b), 0.0045, 2, segs=6)
    F.lathe(bm, (-0.72, 2.30, 0.36), (0, 1, 0), [
        (0.055, -0.004), (0.063, -0.004), (0.063, 0.004), (0.055, 0.004), (0.055, -0.004)
    ], mat=2, segs=18)
    # Work headlights mounted outboard on the front ROPS pillars with bolted steel clamp brackets, U-yokes,
    # tapered cast housings, and deep recessed bezel hoods shrouding the lenses (well clear of the center mast).
    for s in (-1, 1):
        # Heavy bolted steel clamp collar wrapping the front ROPS pillar at y = 1.61..1.70.
        F.box(bm, 0.528, 0.602, 1.608, 1.702, s * 0.414, s * 0.486, 1, bevel=0.006, segs=1)
        for yb_c in (1.628, 1.682):
            F.cyl(bm, (0.520, yb_c, s * 0.450), (0.610, yb_c, s * 0.450), 0.0065, 3, segs=6)
        # Welded steel L-bracket shelf + lower gusset + vertical U-yoke cradle arms + stainless pivot bolts.
        F.box(bm, 0.545, 0.628, 1.612, 1.634, s * 0.450, s * 0.562, 1, bevel=0.003, segs=1)
        F.box(bm, 0.558, 0.612, 1.578, 1.614, s * 0.450, s * 0.506, 1, bevel=0.003, segs=1)
        for dy_s in (-0.056, 0.056):
            F.box(bm, 0.584, 0.616, 1.630, 1.698, s * 0.545 + dy_s - 0.006, s * 0.545 + dy_s + 0.006, 1, bevel=0.002, segs=1)
        F.cyl(bm, (0.600, 1.690, s * 0.545 - 0.068), (0.600, 1.690, s * 0.545 + 0.068), 0.0085, 3, segs=8)
        # Tapered cast-metal work-lamp bucket housing with overhanging protective bezel shroud.
        F.lathe(bm, (0.556, 1.690, s * 0.545), (1, 0, 0), [
            (0.0, 0.0), (0.030, 0.002), (0.048, 0.024), (0.056, 0.066), (0.058, 0.094),
            (0.058, 0.114), (0.047, 0.114), (0.045, 0.092), (0.0, 0.090)
        ], mat=2, segs=18)
        # Recessed forward glass lens nested inside the bezel hood (never protrudes past the dark bezel!).
        F.cyl(bm, (0.644, 1.690, s * 0.545), (0.656, 1.690, s * 0.545), 0.044, 5, segs=16)
        # Rubber power conduit lead from lamp rear cap back into the ROPS pillar.
        gw.bm_tube(bm, [F.p(0.558, 1.682, s * 0.545), F.p(0.542, 1.662, s * 0.515), F.p(0.548, 1.622, s * 0.468)],
                   0.0055, mat=2, segs=6)
    # Mast: outer and inner channels, crossheads, lift cylinder and chains, tilt cylinders.
    for s in (-1, 1):
        F.box(bm, 0.84, 0.95, 0.08, 2.08, s * 0.28, s * 0.4, 1)
        F.box(bm, 0.95, 1.03, 0.14, 2.02, s * 0.22, s * 0.3, 1)
        F.cyl(bm, (0.52, 0.55, s * 0.36), (0.84, 0.95, s * 0.36), 0.045, 1, segs=10)
        F.cyl(bm, (0.98, 0.5, s * 0.12), (0.98, 2.0, s * 0.12), 0.012, 3, segs=6)
    for y in (0.1, 1.15, 2.0):
        F.box(bm, 0.84, 0.95, y, y + 0.09, -0.4, 0.4, 1)
    F.cyl(bm, (0.92, 0.12, 0.0), (0.92, 1.95, 0.0), 0.05, 3, segs=12)
    # Carriage, load backrest, forks lifted slightly off floor (y = 0.08) carrying a strapped pallet load.
    F.box(bm, 1.03, 1.08, 0.12, 0.52, -0.5, 0.5, 1)
    for zz in np.arange(-0.48, 0.49, 0.16):
        F.box(bm, 1.04, 1.07, 0.52, 1.30, zz - 0.012, zz + 0.012, 1)
    F.box(bm, 1.03, 1.08, 1.27, 1.33, -0.5, 0.5, 1)
    for s in (-1, 1):
        F.box(bm, 1.08, 1.13, 0.08, 0.50, s * 0.3 - 0.05, s * 0.3 + 0.05, 1)
        F.box(bm, 1.08, 2.15, 0.06, 0.105, s * 0.3 - 0.05, s * 0.3 + 0.05, 1)
    # Strapped wooden pallet + industrial corrugated shipping carton carried cleanly on the forks!
    py0 = 0.105
    for dz_s in (-0.43, 0.0, 0.43):
        F.box(bm, 1.16, 2.08, py0, py0 + 0.095, dz_s - 0.042, dz_s + 0.042, 6)
    for j_sl in range(5):
        xs_p = 1.22 + j_sl * 0.20
        F.box(bm, xs_p - 0.055, xs_p + 0.055, py0 + 0.095, py0 + 0.120, -0.47, 0.47, 6)
    cy0, cy1 = py0 + 0.120, py0 + 0.80
    F.box(bm, 1.20, 2.04, cy0, cy1, -0.43, 0.43, 7, bevel=0.012)
    F.box(bm, 1.22, 2.02, cy1 - 0.025, cy1 + 0.018, -0.41, 0.41, 2)  # dark poly lid lip
    # Twin black steel banding straps + chrome crimp seals securing carton to the wooden pallet.
    for z_st in (-0.21, 0.21):
        F.box(bm, 1.192, 2.048, py0 + 0.08, cy1 + 0.024, z_st - 0.012, z_st + 0.012, 2)
        F.box(bm, 1.59, 1.65, cy1 + 0.020, cy1 + 0.032, z_st - 0.018, z_st + 0.018, 3)
    for x_st in (1.42, 1.82):
        F.box(bm, x_st - 0.012, x_st + 0.012, py0 + 0.08, cy1 + 0.024, -0.438, 0.438, 2)
    # LP propane tank across the counterweight on its cradle: high-segment smooth ellipsoidal dome profile
    # in satin painted battleship-gray steel (mat=8), with steel valve stem (mat=3) and hose to regulator.
    lp_r = 0.155
    lp_dome = 0.115
    lp_body = 0.57
    lp_prof = []
    # Smooth 7-step lower dome (adjacent angles < 14 deg so normals stay silky smooth with zero faceting).
    for k in range(8):
        th = (k / 7.0) * (math.pi * 0.5)
        lp_prof.append((lp_r * math.sin(th), lp_dome * (1.0 - math.cos(th))))
    # Straight cylindrical tank barrel with subtle center weld ring break.
    lp_prof.append((lp_r, lp_dome + lp_body * 0.5))
    # Smooth 7-step upper dome.
    for k in range(8):
        th = (k / 7.0) * (math.pi * 0.5)
        lp_prof.append((lp_r * math.cos(th), lp_dome + lp_body + lp_dome * math.sin(th)))
    F.lathe(bm, (-0.86, 1.33, -0.4), (0, 0, 1), lp_prof, mat=8, segs=40)
    # Protective welded valve guard collar at the valve end (+z) + steel valve fitting.
    F.lathe(bm, (-0.86, 1.33, 0.34), (0, 0, 1),
            [(0.072, 0.0), (0.082, 0.0), (0.082, 0.095), (0.072, 0.095), (0.072, 0.0)], mat=8, segs=28)
    F.cyl(bm, (-0.86, 1.33, 0.39), (-0.86, 1.33, 0.48), 0.026, 3, segs=14)
    for zz in (-0.25, 0.25):
        F.box(bm, -0.9, -0.82, 1.08, 1.2, zz - 0.03, zz + 0.03, 1)
        F.lathe(bm, (-0.86, 1.33, zz - 0.02), (0, 0, 1), [(0.158, 0.0), (0.168, 0.0), (0.168, 0.04), (0.158, 0.04), (0.158, 0.0)], mat=1, segs=36)
    gw.bm_tube(bm, [F.p(-0.86, 1.33, 0.48), F.p(-0.75, 1.2, 0.48), F.p(-0.6, 1.0, 0.4)], 0.01, mat=2, segs=8)
    return F


def forklift_lettering(m, name_prefix, F, parent):
    """TORVIK on the counterweight's back and the hood's sides, the capacity on the cowl."""
    objs = []
    o = pc.text_object(name_prefix + "_brand_back", "TORVIK", 0.11, m["plastic"], F.p(-1.181, 0.78, 0.0), F.d(0, 0, 1), (0, 1, 0), depth=0.003,
                       parent=parent)
    objs.append(o)
    for s in (-1, 1):
        o = pc.text_object(f"{name_prefix}_brand_{'l' if s < 0 else 'r'}", "TORVIK", 0.07, m["plastic"], F.p(-0.35, 0.72, s * 0.471),
                           F.d(s * 1, 0, 0), (0, 1, 0), depth=0.002, parent=parent)
        objs.append(o)
    o = pc.text_object(name_prefix + "_capacity", "3000 LB", 0.035, m["plastic"], F.p(0.438, 0.98, 0.0), F.d(0, 0, 1), (0, 1, 0), depth=0.001,
                       parent=parent)
    objs.append(o)
    return objs


def pallet_rack(bm, x_front, x_back, z0, nbays, bay, levels, height):
    """Selective pallet rack against a wall: upright frames (0) with bracing, step beams (1) at each level, wire
    decks handled by the caller. Bays run toward -z from z0."""
    zs = [z0 - k * (bay + 0.08) for k in range(nbays + 1)]
    for zf in zs:
        for xx in (x_front, x_back):
            B(bm, xx - 0.038, xx + 0.038, 0.0, height, zf - 0.04, zf + 0.04, 0)
            B(bm, xx - 0.09, xx + 0.09, 0.0, 0.008, zf - 0.07, zf + 0.07, 0)
        y = 0.25
        up = True
        while y < height - 0.6:
            a = (x_front, y) if up else (x_back, y)
            b = (x_back, y + 0.6) if up else (x_front, y + 0.6)
            gw.bm_cyl(bm, (a[0], a[1], zf), (b[0], b[1], zf), 0.016, mat=0, segs=6)
            y += 0.6
            up = not up
    for k in range(nbays):
        za, zb = zs[k] - 0.04, zs[k + 1] + 0.04
        for yl in levels:
            for xx in (x_front, x_back):
                B(bm, xx - 0.025, xx + 0.025, yl - 0.11, yl, zb, za, 1)
    return zs


def wire_partition(bm, pts, height, post_mat=0):
    """Posts (0) along a polyline of (x, z); the mesh panels are added by the caller as quads."""
    for (x, zz) in pts:
        B(bm, x - 0.025, x + 0.025, 0.0, height, zz - 0.025, zz + 0.025, post_mat)
        B(bm, x - 0.07, x + 0.07, 0.0, 0.008, zz - 0.07, zz + 0.07, post_mat)


def water_cooler(bm, x, z_wall, facing=-1):
    """Wall-hung electric water cooler: stainless basin (1), beige cabinet (0), bubbler, push bar, drain."""
    F = Frame(x, z_wall, 0.0)
    d = facing
    F.box(bm, -0.24, 0.24, 0.48, 0.84, 0.0, d * 0.42, 0, bevel=0.02)
    F.box(bm, -0.25, 0.25, 0.84, 0.97, 0.0, d * 0.46, 1, bevel=0.015)
    F.box(bm, -0.2, 0.2, 0.9, 0.975, d * 0.05, d * 0.4, 2)
    F.cyl(bm, (0.0, 0.94, d * 0.18), (0.0, 1.02, d * 0.18), 0.018, 1, segs=10)
    F.box(bm, -0.16, 0.16, 0.86, 0.9, d * 0.46, d * 0.48, 1)
    F.box(bm, -0.18, 0.18, 0.97, 1.05, 0.0, d * 0.03, 1)
    F.cyl(bm, (0.0, 0.48, d * 0.1), (0.0, 0.2, d * 0.1), 0.02, 1, segs=8)
    F.cyl(bm, (0.0, 0.2, d * 0.1), (0.0, 0.2, 0.0), 0.02, 1, segs=8)


def drum(bm, x, z, liner=True):
    """A 55-gallon drum used as a trash barrel (0 paint, 1 liner): rolling hoops, the liner folded over the rim."""
    gw.bm_lathe(bm, (x, 0.0, z), (0, 1, 0), [(0.0, 0.01), (0.27, 0.0), (0.285, 0.015), (0.285, 0.29), (0.293, 0.3), (0.293, 0.32), (0.285, 0.33),
                                              (0.285, 0.58), (0.293, 0.59), (0.293, 0.61), (0.285, 0.62), (0.285, 0.86), (0.29, 0.875), (0.29, 0.885),
                                              (0.275, 0.885), (0.275, 0.12), (0.0, 0.12)], mat=0, segs=32)
    if liner:
        gw.bm_lathe(bm, (x, 0.0, z), (0, 1, 0), [(0.27, 0.5), (0.272, 0.88), (0.3, 0.9), (0.302, 0.8), (0.3, 0.78)], mat=1, segs=32)
        gw.bm_lathe(bm, (x, 0.0, z), (0, 1, 0), [(0.0, 0.52), (0.27, 0.5)], mat=1, segs=32)


def drum_fan(bm, x, z, yaw):
    """Pedestal drum fan: wheeled base (0), yoke, drum; the grilles are added separately. 0 gray paint, 1 dark."""
    F = Frame(x, z, yaw)
    for a in (0.0, math.pi / 2):
        F.box(bm, -0.4 * math.cos(a) - 0.03, 0.4 * math.cos(a) + 0.03, 0.04, 0.1, -0.4 * math.sin(a) - 0.03, 0.4 * math.sin(a) + 0.03, 0)
    for (dx, dz) in ((0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4)):
        F.cyl(bm, (dx, 0.04, dz - 0.03), (dx, 0.04, dz + 0.03), 0.04, 1, segs=10)
    F.cyl(bm, (0.0, 0.1, 0.0), (0.0, 1.05, 0.0), 0.03, 0, segs=10)
    for s in (-1, 1):
        F.box(bm, -0.03, 0.03, 1.05, 1.45, s * 0.5, s * 0.53, 0)
    F.box(bm, -0.03, 0.03, 1.02, 1.06, -0.53, 0.53, 0)
    # Drum (axis along +x), motor at the back, three blades.
    F.lathe(bm, (-0.18, 1.45, 0.0), (1, 0, 0), [(0.47, 0.0), (0.5, 0.0), (0.5, 0.34), (0.47, 0.34), (0.47, 0.0)], mat=0, segs=36)
    F.cyl(bm, (-0.35, 1.45, 0.0), (-0.12, 1.45, 0.0), 0.12, 1, segs=16)
    for k in range(3):
        a = k * 2 * math.pi / 3
        F.box(bm, 0.0, 0.02, 1.45 + math.sin(a) * 0.24 - 0.09, 1.45 + math.sin(a) * 0.24 + 0.09, math.cos(a) * 0.24 - 0.2, math.cos(a) * 0.24 + 0.2, 1)
    return F


def wire_basket(bm, x, y0, z, w=1.2, d=1.0, h=0.85):
    """Collapsible wire container frame (0) on its feet; the mesh sides are added by the caller."""
    for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        B(bm, x + dx * w / 2 - 0.032, x + dx * w / 2 + 0.032, y0, y0 + h + 0.1, z + dz * d / 2 - 0.032, z + dz * d / 2 + 0.032, 0)
        B(bm, x + dx * w / 2 - 0.055, x + dx * w / 2 + 0.055, y0, y0 + 0.025, z + dz * d / 2 - 0.055, z + dz * d / 2 + 0.055, 0)
    for yy in (y0 + 0.1, y0 + 0.1 + h * 0.5, y0 + h + 0.07):
        for s in (-1, 1):
            B(bm, x - w / 2, x + w / 2, yy - 0.016, yy + 0.016, z + s * d / 2 - 0.014, z + s * d / 2 + 0.014, 0)
            B(bm, x + s * w / 2 - 0.014, x + s * w / 2 + 0.014, yy - 0.016, yy + 0.016, z - d / 2, z + d / 2, 0)
    B(bm, x - w / 2, x + w / 2, y0 + 0.1, y0 + 0.12, z - d / 2, z + d / 2, 0)


def corrugated_tub(bm, x, z, w=0.9, d=1.2, h=0.82, y_floor=0.14, wall_mat=0, foot_mat=1):
    """Open-top heavy corrugated steel industrial parts tub on corner feet and forklift runners."""
    hw, hd = w * 0.5, d * 0.5
    t = 0.028
    # Four corner legs with stacking pads, connected by forklift channel skids with open clearance underneath.
    for sx in (-1, 1):
        for sz in (-1, 1):
            lx = x + sx * (hw - 0.055)
            lz = z + sz * (hd - 0.055)
            B(bm, lx - 0.048, lx + 0.048, 0.0, y_floor, lz - 0.048, lz + 0.048, foot_mat)
            B(bm, lx - 0.062, lx + 0.062, 0.0, 0.016, lz - 0.062, lz + 0.062, foot_mat)
            # Top corner stacking lugs.
            B(bm, x + sx * (hw - 0.03), x + sx * (hw + 0.03), h, h + 0.032, z + sz * (hd - 0.03), z + sz * (hd + 0.03), foot_mat)
    for sx in (-1, 1):
        rx = x + sx * (hw - 0.055)
        B(bm, rx - 0.042, rx + 0.042, 0.0, 0.022, z - hd + 0.01, z + hd - 0.01, foot_mat)
        B(bm, rx - 0.042, rx + 0.042, y_floor - 0.025, y_floor, z - hd + 0.01, z + hd - 0.01, foot_mat)
    # Recessed steel bottom pan.
    B(bm, x - hw, x + hw, y_floor, y_floor + 0.036, z - hd, z + hd, wall_mat)
    # Four hollow side walls (open top!).
    B(bm, x - hw, x + hw, y_floor, h, z - hd, z - hd + t, wall_mat)
    B(bm, x - hw, x + hw, y_floor, h, z + hd - t, z + hd, wall_mat)
    B(bm, x - hw, x - hw + t, y_floor, h, z - hd + t, z + hd - t, wall_mat)
    B(bm, x + hw - t, x + hw, y_floor, h, z - hd + t, z + hd - t, wall_mat)
    # Heavy rolled box-channel top rim flange around all four top edges.
    rim = 0.048
    B(bm, x - hw - 0.02, x + hw + 0.02, h - 0.042, h + 0.008, z - hd - 0.02, z - hd + rim, wall_mat, bevel=0.004)
    B(bm, x - hw - 0.02, x + hw + 0.02, h - 0.042, h + 0.008, z + hd - rim, z + hd + 0.02, wall_mat, bevel=0.004)
    B(bm, x - hw - 0.02, x - hw + rim, h - 0.042, h + 0.008, z - hd + rim, z + hd - rim, wall_mat, bevel=0.004)
    B(bm, x + hw - rim, x + hw + 0.02, h - 0.042, h + 0.008, z - hd + rim, z + hd - rim, wall_mat, bevel=0.004)
    # Lower perimeter base rail flange.
    B(bm, x - hw - 0.015, x + hw + 0.015, y_floor, y_floor + 0.045, z - hd - 0.015, z - hd, wall_mat)
    B(bm, x - hw - 0.015, x + hw + 0.015, y_floor, y_floor + 0.045, z + hd, z + hd + 0.015, wall_mat)
    B(bm, x - hw - 0.015, x - hw, y_floor, y_floor + 0.045, z - hd, z + hd, wall_mat)
    B(bm, x + hw, x + hw + 0.015, y_floor, y_floor + 0.045, z - hd, z + hd, wall_mat)
    # Vertical stamped corrugation ribs along all four exterior walls.
    rib_y0, rib_y1 = y_floor + 0.055, h - 0.055
    nx = max(3, int(round(w / 0.145)))
    for i in range(nx):
        rx = x - hw + (i + 0.5) * (w / nx)
        B(bm, rx - 0.028, rx + 0.028, rib_y0, rib_y1, z - hd - 0.022, z - hd, wall_mat)
        B(bm, rx - 0.028, rx + 0.028, rib_y0, rib_y1, z + hd, z + hd + 0.022, wall_mat)
    nz = max(3, int(round(d / 0.145)))
    for i in range(nz):
        rz = z - hd + (i + 0.5) * (d / nz)
        B(bm, x - hw - 0.022, x - hw, rib_y0, rib_y1, rz - 0.028, rz + 0.028, wall_mat)
        B(bm, x + hw, x + hw + 0.022, rib_y0, rib_y1, rz - 0.028, rz + 0.028, wall_mat)
    # Horizontal mid-height stiffening rib belt.
    ym = (y_floor + h) * 0.5
    B(bm, x - hw - 0.025, x + hw + 0.025, ym - 0.022, ym + 0.022, z - hd - 0.025, z - hd, wall_mat)
    B(bm, x - hw - 0.025, x + hw + 0.025, ym - 0.022, ym + 0.022, z + hd, z + hd + 0.025, wall_mat)
    B(bm, x - hw - 0.025, x - hw, ym - 0.022, ym + 0.022, z - hd, z + hd, wall_mat)
    B(bm, x + hw, x + hw + 0.025, ym - 0.022, ym + 0.022, z - hd, z + hd, wall_mat)
