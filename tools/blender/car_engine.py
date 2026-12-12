#!/usr/bin/env python3
"""
Engine bay of the Act 1 sedan (Blender 5.2): a transverse 1.8 L inline-4, front-wheel drive, late 1990s.

build_engine_bay(parent) adds every bay object under 'parent' (an empty at the car origin, car-local glTF
meters, see car_frame.py). garage_car.py calls it; the body, hood and wheels are built there.

Layout, seen from the driver's side front corner: radiator across the front with the battery behind its left
tank; the engine's accessory drive faces the right fender; the stock plastic thermostat valve sits on a strap
bracket off the left end of the cylinder head, in the 19 mm bypass circuit, with three hoses: one to the head,
one to the radiator's left tank and one back along the front of the engine to the water pump's bypass pipe.

Standalone: blender --background --python tools/blender/car_engine.py
renders previews of the bay (with gray stand-ins for the fenders, cowl and open hood) to /tmp/claude-1000.
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_frame as F  # noqa: E402
import gw_common as gw  # noqa: E402

ENGINE_NODES = [
    "car_engine_bay", "splash_shield", "car_oil_pan", "radiator", "radiator_cap", "radiator_drain_cock", "upper_radiator_hose",
    "lower_radiator_hose", "stock_valve", "stock_valve_hose_inlet", "stock_valve_hose_bypass", "stock_valve_hose_radiator",
    "stock_valve_clamp_0", "stock_valve_clamp_1", "stock_valve_clamp_2",
    "stock_valve_clamp_screw_0", "stock_valve_clamp_screw_1", "stock_valve_clamp_screw_2",
    "stock_valve_bolt_0", "stock_valve_bolt_1", "coolant_reservoir", "coolant_reservoir_level", "coolant_reservoir_cap",
    "battery", "engine_belt", "engine_pulley_crank", "engine_pulley_alternator", "engine_pulley_water_pump",
    "engine_pulley_power_steering", "hood_prop_rod_pivot",
    "stock_valve_half_top", "stock_valve_half_bottom", "stock_valve_seal", "stock_valve_spool", "stock_valve_spring",
    "stock_valve_core", "stock_valve_core_pin",
]

# Key positions (car-local glTF meters)
VALVE_C = (-0.43, 0.730, -1.58)          # center of the stock valve body
BELT_X = 0.372                            # plane of the accessory drive
PULLEYS = {                               # name: (z, y, groove radius)
    "crank": (-1.42, 0.355, 0.070),
    "alternator": (-1.615, 0.620, 0.031),
    "water_pump": (-1.425, 0.622, 0.056),
    "power_steering": (-1.205, 0.618, 0.060),
}
RES_BOX = (0.452, 0.600, 0.480, 0.700, -1.838, -1.678)   # coolant reservoir x0, x1, y0, y1, z0, z1
RES_MIN_Y, RES_MAX_Y, RES_LEVEL_Y = 0.540, 0.620, 0.518


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
# Linear headroom per material: the albedo is raised by this factor and the baked vertex colors bring it back
# down by 1 / headroom, so dust (a lighter vertex color) can show on black plastic and rubber.
HEADROOM = {}


def _grimy(name, base_srgb, rough, metal=0.0, size=512, seed=1, grime=0.3, grain=0.0004, grain_cells=120,
           grime_srgb=(0.10, 0.085, 0.07), height_extra=None, headroom=1.0, post=None, **kw):
    n_lo = gw.fbm((size, size), 4, seed, 4, periodic=True)
    n_mid = gw.fbm((size, size), 22, seed + 5, 3, periodic=True)
    n_hi = gw.fbm((size, size), grain_cells, seed + 9, 2, periodic=True)
    mask = np.clip((n_lo - 0.45) * 2.4, 0, 1) * grime + np.clip((n_mid - 0.55) * 2.0, 0, 1) * grime * 0.5
    mask = np.clip(mask, 0, 0.9)[:, :, None]
    lift = headroom ** (1 / 2.2)
    col = np.asarray(base_srgb, np.float32) * lift * (0.94 + 0.12 * n_mid[:, :, None])
    col = col * (1 - mask) + np.asarray(grime_srgb, np.float32) * lift * mask
    orm = np.ones((size, size, 3), np.float32)
    orm[:, :, 1] = np.clip(rough + 0.22 * mask[:, :, 0] + 0.10 * (n_hi - 0.5), 0.04, 1.0)
    orm[:, :, 2] = metal * (1.0 - 0.7 * mask[:, :, 0])
    h = n_hi * grain
    if height_extra is not None:
        h = h + height_extra
    nrm = gw.height_to_normal(h, 1.0)
    if post is not None:
        col, orm = post(col, orm)
    HEADROOM[name] = headroom
    kw.setdefault("vertex_color", True)
    return gw.pbr_material(name, color=gw.np_image(name + "_color", np.clip(col, 0, 1)), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm, "Non-Color"), **kw)


def _radiator_core(name, size=1024):
    """Crossflow core, one tile = 50 mm: flat tubes run across (x), louvered fins stand between them."""
    yy, xx = np.meshgrid(np.arange(size, dtype=np.float32) / size, np.arange(size, dtype=np.float32) / size, indexing="ij")
    tube_pitch = 1 / 5.0       # 10 mm
    fin_pitch = 1 / 34.0       # about 1.5 mm
    ty = (yy % tube_pitch) / tube_pitch
    tube = (ty < 0.20).astype(np.float32)
    fx = (xx % fin_pitch) / fin_pitch
    fin = np.clip(1.0 - np.abs(fx - 0.5) * 7.0, 0, 1)
    louver = 0.5 + 0.5 * np.sin(ty * math.pi * 12)
    dirt = gw.fbm((size, size), 3, 41, 4, periodic=True)
    height = tube * 0.0012 + (1 - tube) * (fin * 0.0009 - 0.0012 + louver * 0.00012)
    gap = (1 - tube) * (1 - fin)
    v = 0.55 * tube + 0.48 * fin * (1 - tube) + 0.04 * gap
    v = v * (0.75 + 0.35 * dirt)
    col = np.stack([v * 0.97, v * 0.96, v * 0.93], -1) * (1 - 0.35 * np.clip(dirt - 0.4, 0, 1)[:, :, None])
    orm = np.ones((size, size, 3), np.float32)
    orm[:, :, 0] = 1.0 - 0.85 * gap
    orm[:, :, 1] = 0.45 + 0.2 * dirt
    orm[:, :, 2] = 0.85 * (1 - gap)
    nrm = gw.height_to_normal(height, 1.0)
    return gw.pbr_material(name, color=gw.np_image(name + "_color", col), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm, "Non-Color"), vertex_color=True)


_FONT5x7 = {
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"], "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"], "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"], "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"], "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"], "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"], "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"], "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"], "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"], "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"], " ": ["00000"] * 7,
}


def _hose_print(col, orm):
    """A molded hose's printed line of faded white letters along the hose (u is around, v along; at the hose UV
    scale one tile is 0.25 m long). 5 x 7 bitmap letters, 2 texels per font pixel on a 1024 texture."""
    size = col.shape[0]
    text = "MERIDIAN 19505-P2A-A01  SAE J20R4 CLASS D1  EPDM      "
    px = max(1, size // 512)
    line = np.zeros((size, 7 * px), bool)        # rows along the hose, columns across the letter height
    v = 8
    while v + 6 * px < size:
        for ch in text:
            g = _FONT5x7.get(ch, _FONT5x7[" "])
            for gy in range(7):
                for gx in range(5):
                    if g[gy][gx] == "1":
                        r0 = v + gx * px
                        if r0 + px <= size:
                            line[r0:r0 + px, (6 - gy) * px:(7 - gy) * px] = True
            v += 6 * px
            if v + 6 * px >= size:
                break
    u0 = int(size * 0.020)
    ink = np.zeros((size, size), np.float32)
    ink[:, u0:u0 + 7 * px] = line
    ink *= (np.random.default_rng(3).random((size, size)) > 0.22)   # worn print
    ink *= 0.55
    col = col * (1 - ink[:, :, None]) + np.array([0.62, 0.60, 0.55], np.float32) * ink[:, :, None]
    return col, orm


def _solid(name, srgb, rough, metal=0.0):
    """A flat color whose base color is a tiny texture, so the baked vertex colors multiply it (a material with
    vertex colors and no texture would take the vertex color alone as its base color)."""
    img = gw.np_image(name + "_color", np.full((4, 4, 3), srgb, np.float32))
    return gw.pbr_material(name, color=img, roughness=rough, metallic=metal, vertex_color=True)


def _stripes_h(size, cells, depth, axis=0):
    """Periodic ridges (a corrugation or rib) as a height array; axis 0 runs the ridges across v."""
    t = np.arange(size, dtype=np.float32) / size
    prof = (0.5 + 0.5 * np.cos(t * 2 * math.pi * cells)) * depth
    return np.tile(prof[:, None], (1, size)) if axis == 0 else np.tile(prof[None, :], (size, 1))


def build_materials():
    m = {}
    # Bay sheet metal matches the deep dark forest-emerald exterior clearcoat (car_paint PAINT_BASE linear 0.012, 0.048, 0.029)
    m["paint"] = _grimy("gw_eng_body_paint", (0.112, 0.218, 0.166), 0.46, seed=3, grime=0.38, grain=0.0002, grain_cells=200,
                        grime_srgb=(0.078, 0.088, 0.066))
    m["black_paint"] = _grimy("gw_eng_black_paint", (0.035, 0.035, 0.038), 0.42, seed=4, grime=0.3, grain=0.0003, headroom=4.0)
    m["black_pp"] = _grimy("gw_eng_black_plastic", (0.045, 0.045, 0.048), 0.62, seed=5, grime=0.25, grain=0.0006, grain_cells=260,
                           grime_srgb=(0.16, 0.14, 0.12), headroom=4.0)
    m["valve_pa"] = _grimy("gw_eng_valve_plastic", (0.075, 0.072, 0.068), 0.46, seed=7, grime=0.45, grain=0.0003, grain_cells=180,
                           grime_srgb=(0.30, 0.29, 0.24), headroom=3.0)
    m["alu"] = _grimy("gw_eng_cast_aluminum", (0.56, 0.56, 0.54), 0.58, metal=1.0, seed=11, grime=0.30, grain=0.0019,
                      grain_cells=340, grime_srgb=(0.16, 0.14, 0.11))
    # Dedicated multi-scale sand-cast aluminum valve cover material: fine un-aliased sand-grain micro-pitting,
    # medium mold-flow roughness breakup, and subtle warm oxidized heat-patina haze.
    s_vc = 1024
    vc_lo = gw.fbm((s_vc, s_vc), 5, 111, 4, periodic=True)
    vc_mid = gw.fbm((s_vc, s_vc), 42, 117, 3, periodic=True)
    vc_sand = gw.fbm((s_vc, s_vc), 155, 123, 2, periodic=True)
    vc_pit = np.clip((gw.fbm((s_vc, s_vc), 92, 131, 2, periodic=True) - 0.62) * 3.2, 0.0, 1.0)
    vc_oil = np.clip((vc_lo - 0.48) * 2.1, 0.0, 1.0) * 0.28 + np.clip((vc_mid - 0.58) * 1.9, 0.0, 1.0) * 0.16
    vc_oil = np.clip(vc_oil, 0.0, 0.58)
    vc_col = np.asarray((0.55, 0.545, 0.525), np.float32) * (0.90 + 0.14 * vc_mid[:, :, None] + 0.07 * (vc_sand[:, :, None] - 0.5))
    vc_col = vc_col * (1.0 - vc_oil[:, :, None]) + np.asarray((0.20, 0.17, 0.13), np.float32) * vc_oil[:, :, None]
    vc_col *= (1.0 - 0.10 * vc_pit[:, :, None])
    vc_orm = np.ones((s_vc, s_vc, 3), np.float32)
    vc_orm[:, :, 0] = np.clip(1.0 - 0.14 * vc_pit - 0.08 * (1.0 - vc_sand), 0.72, 1.0)
    vc_orm[:, :, 1] = np.clip(0.56 + 0.16 * (vc_mid - 0.5) + 0.14 * (vc_sand - 0.5) + 0.14 * vc_oil + 0.12 * vc_pit, 0.34, 0.88)
    vc_orm[:, :, 2] = np.clip(0.96 - 0.34 * vc_oil - 0.10 * vc_pit, 0.50, 0.98)
    vc_h = vc_sand * 0.0024 + vc_mid * 0.0014 - vc_pit * 0.0018
    vc_nrm = gw.height_to_normal(vc_h, 1.0)
    HEADROOM["gw_eng_valve_cover_alu"] = 1.0
    m["alu_vc"] = gw.pbr_material(
        "gw_eng_valve_cover_alu",
        color=gw.np_image("gw_eng_valve_cover_alu_color", np.clip(vc_col, 0.0, 1.0)),
        normal=gw.np_image("gw_eng_valve_cover_alu_normal", vc_nrm, "Non-Color"),
        orm=gw.np_image("gw_eng_valve_cover_alu_orm", vc_orm, "Non-Color"),
        vertex_color=True,
        normal_strength=1.35,
    )
    # Bright brushed machined top faces for raised cast MERIDIAN 16V rib lettering and framing ribs
    m["alu_machined"] = _grimy(
        "gw_eng_alu_machined", (0.76, 0.77, 0.75), 0.28, metal=1.0, seed=137, grime=0.14,
        grain=0.00025, grain_cells=220, height_extra=_stripes_h(512, 96, 0.00028, axis=0),
        grime_srgb=(0.30, 0.28, 0.24), normal_strength=0.65,
    )
    m["iron"] = _grimy("gw_eng_cast_iron", (0.17, 0.165, 0.16), 0.70, metal=0.6, seed=13, grime=0.4, grain=0.0016, grain_cells=320,
                       grime_srgb=(0.20, 0.11, 0.06), headroom=2.5)
    m["steel"] = gw.variant(gw.galvanized_material("gw_eng_zinc_steel_src", size=512, seed=17, cells=24, base=0.62), "gw_eng_zinc_steel",
                            vertex_color=True)
    m["stainless"] = _grimy("gw_eng_stainless", (0.72, 0.72, 0.71), 0.24, metal=1.0, seed=19, grime=0.12, grain=0.00015, grain_cells=400)
    m["rubber"] = _grimy("gw_eng_hose_rubber", (0.050, 0.050, 0.052), 0.78, seed=23, grime=0.25, grain=0.0005, grain_cells=220,
                         grime_srgb=(0.20, 0.19, 0.17), headroom=4.0)
    m["hose"] = _grimy("gw_eng_hose_molded", (0.050, 0.050, 0.052), 0.74, seed=24, grime=0.25, grain=0.0005, grain_cells=220,
                       grime_srgb=(0.20, 0.19, 0.17), headroom=4.0, post=_hose_print, size=1024)
    m["belt"] = _grimy("gw_eng_belt", (0.035, 0.035, 0.037), 0.72, seed=29, grime=0.2, grain=0.0003, grain_cells=260, headroom=4.0)
    m["core"] = _radiator_core("gw_eng_radiator_core")
    m["loom"] = _grimy("gw_eng_loom", (0.035, 0.035, 0.038), 0.50, seed=31, grime=0.25, grain=0.0002,
                       height_extra=_stripes_h(512, 32, 0.0018), headroom=4.0)
    m["felt"] = _grimy("gw_eng_firewall_pad", (0.06, 0.06, 0.06), 0.95, seed=37, grime=0.15, grain=0.0025, grain_cells=400, headroom=3.0)
    m["shield"] = _grimy("gw_eng_heat_shield", (0.62, 0.60, 0.57), 0.40, metal=1.0, seed=41, grime=0.22, grain=0.0003,
                         grime_srgb=(0.42, 0.33, 0.24))
    m["lead"] = _grimy("gw_eng_battery_lead", (0.42, 0.42, 0.44), 0.55, metal=0.8, seed=43, grime=0.5, grime_srgb=(0.55, 0.58, 0.50))
    m["batt"] = _grimy("gw_eng_battery_case", (0.06, 0.06, 0.065), 0.50, seed=47, grime=0.3, grain=0.0003, grime_srgb=(0.22, 0.21, 0.18),
                       headroom=3.5)
    m["batt_top"] = _grimy("gw_eng_battery_top", (0.30, 0.31, 0.32), 0.55, seed=53, grime=0.4, grain=0.0003)
    m["red"] = _grimy("gw_eng_red_rubber", (0.48, 0.05, 0.04), 0.55, seed=59, grime=0.3)
    m["yellow"] = _grimy("gw_eng_yellow_plastic", (0.85, 0.62, 0.05), 0.45, seed=61, grime=0.35)
    m["blue"] = _grimy("gw_eng_blue_plastic", (0.08, 0.20, 0.55), 0.45, seed=67, grime=0.3)
    m["crust"] = _grimy("gw_eng_coolant_crust", (0.58, 0.62, 0.47), 0.92, seed=71, grime=0.55, grain=0.0015, grain_cells=380,
                        grime_srgb=(0.48, 0.66, 0.30))
    m["crack"] = gw.pbr_material("gw_eng_crack", base=(0.01, 0.012, 0.01), roughness=0.3)
    m["res"] = gw.pbr_material("gw_eng_reservoir_plastic", base=(0.78, 0.74, 0.60), roughness=0.42, transmission=0.48, ior=1.49)
    m["coolant"] = gw.pbr_material("gw_eng_coolant", base=(0.24, 0.27, 0.06), roughness=0.08, transmission=0.72, ior=1.38)
    m["copper"] = _grimy("gw_eng_copper", (0.70, 0.42, 0.28), 0.35, metal=1.0, seed=73, grime=0.4)
    m["braid"] = _grimy("gw_eng_braided_cable", (0.58, 0.54, 0.46), 0.42, metal=0.92, seed=75, grime=0.25, size=256,
                        height_extra=_stripes_h(256, 28, 0.0014, axis=0) + _stripes_h(256, 28, 0.0014, axis=1))
    m["brass"] = _grimy("gw_eng_brass", (0.70, 0.55, 0.28), 0.40, metal=1.0, seed=79, grime=0.45, size=256)
    m["tape"] = _grimy("gw_eng_harness_tape", (0.03, 0.03, 0.03), 0.30, seed=83, grime=0.2, size=256, headroom=4.0,
                       height_extra=_stripes_h(256, 2, 0.0009))
    m["label_white"] = _grimy("gw_eng_label_white", (0.84, 0.83, 0.78), 0.48, seed=89, grime=0.5, size=256, grain=0.0001,
                              grime_srgb=(0.42, 0.38, 0.30))
    m["label_yellow"] = _grimy("gw_eng_label_yellow", (0.90, 0.72, 0.10), 0.45, seed=97, grime=0.5, size=256, grain=0.0001,
                               grime_srgb=(0.42, 0.33, 0.10))
    m["orange"] = _grimy("gw_eng_orange_plastic", (0.86, 0.38, 0.06), 0.45, seed=103, grime=0.25, size=256)
    m["washer_fluid"] = gw.pbr_material("gw_eng_washer_fluid", base=(0.08, 0.30, 0.85), roughness=0.05, transmission=0.7, ior=1.36)
    m["brake_fluid"] = gw.pbr_material("gw_eng_brake_fluid", base=(0.62, 0.44, 0.12), roughness=0.05, transmission=0.7, ior=1.45)
    m["valve_spring"] = _grimy("gw_eng_valve_spring", (0.40, 0.30, 0.22), 0.55, metal=0.8, seed=107, grime=0.65, size=256,
                               grime_srgb=(0.36, 0.16, 0.06))
    m["valve_core"] = _grimy("gw_eng_valve_core", (0.66, 0.50, 0.24), 0.50, metal=1.0, seed=109, grime=0.6, size=256,
                             grime_srgb=(0.58, 0.60, 0.46))
    m["label_silver"] = _grimy("gw_eng_label_silver", (0.74, 0.74, 0.72), 0.30, metal=1.0, seed=101, grime=0.3, size=256, grain=0.0001)
    m["ink"] = _solid("gw_eng_label_ink", (0.03, 0.03, 0.033), 0.4)
    for key, c in (("wire_green", (0.08, 0.32, 0.10)), ("wire_white", (0.75, 0.74, 0.70)), ("wire_red", (0.55, 0.06, 0.05)),
                   ("wire_yellow", (0.80, 0.62, 0.06)), ("wire_blue", (0.08, 0.18, 0.52)), ("wire_brown", (0.28, 0.16, 0.08)),
                   ("wire_gray", (0.35, 0.36, 0.37))):
        m[key] = _solid("gw_eng_" + key, c, 0.42)
    return m


class Group:
    """One bmesh with a growing material list; becomes one object."""

    def __init__(self, mats):
        self.bm = gw.new_bm()
        self.mats = mats
        self.list = []

    def i(self, key):
        mat = self.mats[key]
        if mat not in self.list:
            self.list.append(mat)
        return self.list.index(mat)

    def done(self, name, parent, loc=(0, 0, 0), smooth_angle=35.0):
        return gw.obj_from_bm(name, self.bm, self.list, parent=parent, loc_gltf=loc, smooth_angle=smooth_angle)

    def done_rel(self, name, parent, origin, loc=(0, 0, 0), smooth_angle=35.0):
        """Geometry was built in car-local coords: move 'origin' (car-local) to the object origin, placed at
        'loc' in the parent's space."""
        bmesh.ops.translate(self.bm, vec=-Vector(gw.g2b(*origin)), verts=self.bm.verts)
        return self.done(name, parent, loc=loc, smooth_angle=smooth_angle)


# ---------------------------------------------------------------------------
# Geometry helpers (glTF coords)
# ---------------------------------------------------------------------------
def v3(p):
    return Vector(p)


def spline(ctrl, per_m=160, min_n=6):
    """Catmull-Rom through glTF points, resampled."""
    c = [Vector(p) for p in ctrl]
    out = []
    for i in range(len(c) - 1):
        p0, p1, p2, p3 = c[max(i - 1, 0)], c[i], c[i + 1], c[min(i + 2, len(c) - 1)]
        n = max(min_n, int((p2 - p1).length * per_m))
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(tuple(q))
    out.append(tuple(c[-1]))
    return out


def rel(pts, o):
    return [(p[0] - o[0], p[1] - o[1], p[2] - o[2]) for p in pts]


def basis_rot(ex, ey, ez):
    """Blender 3x3 rotation taking a bm_box's local axes (glTF x, z, y sizes) to glTF directions ex, ey, ez.
    bm_box scales Blender (x, y, z) by (sx, sz, sy): Blender x -> ex, Blender y -> ez, Blender z -> ey."""
    cx, cy, cz = Vector(gw.g2b(*ex)), Vector(gw.g2b(*ez)), Vector(gw.g2b(*ey))
    return Matrix((cx, cy, cz)).transposed()


def box(g, key, center, size, bevel=0.0, segs=2, rot=None, uv=4.0):
    return gw.bm_box(g.bm, center, size, mat=g.i(key), bevel=bevel, segs=segs, rot=rot, uv_scale=uv)


def cyl(g, key, p0, p1, r, segs=16, r2=None, uv=4.0, cap=True):
    return gw.bm_cyl(g.bm, p0, p1, r, mat=g.i(key), segs=segs, radius2=r2, uv_scale=uv, cap=cap)


def tube(g, key, pts, r, segs=12, uv=4.0):
    return gw.bm_tube(g.bm, pts, r, mat=g.i(key), segs=segs, uv_scale=uv)


def lathe(g, key, base, axis, profile, segs=24, uv=4.0):
    return gw.bm_lathe(g.bm, base, axis, profile, mat=g.i(key), segs=segs, uv_scale=uv)


def hexbolt(g, key, top, axis, af=0.012, h=0.006, washer=True):
    """Hex flange bolt head whose top face center is 'top', axis pointing out of the part."""
    a = Vector(axis).normalized()
    t = Vector(top)
    r = af / math.sqrt(3)
    if washer:
        cyl(g, key, tuple(t - a * h), tuple(t - a * (h - 0.0012)), r * 1.25, segs=20)
    cyl(g, key, tuple(t - a * (h - 0.0012)), tuple(t), r, segs=6)


def frame_at(p, t):
    """Orthonormal (t, u, w) around a direction t."""
    t = Vector(t).normalized()
    up = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
    u = t.cross(up).normalized()
    w = t.cross(u).normalized()
    return t, u, w


def ring_pts(c, t, r, n=28, a0=0.0, a1=2 * math.pi):
    t, u, w = frame_at(c, t)
    c = Vector(c)
    return [tuple(c + (u * math.cos(a0 + (a1 - a0) * k / n) + w * math.sin(a0 + (a1 - a0) * k / n)) * r) for k in range(n + 1)]


def band(g, key, c, t, r, width, thick, n=32):
    """Flat clamp band around a hose: center c, hose axis t, inner radius r."""
    pts = ring_pts(c, t, r, n)
    prof = [(0, -width / 2), (thick, -width / 2), (thick, width / 2), (0, width / 2)]
    return gw.bm_sweep(g.bm, pts, prof, tuple(Vector(t).normalized()), mat=g.i(key), closed_profile=True, uv_scale=40)


def bite(g, key, c, t, r, width):
    """The hose bulging out on both sides of a clamp band that squeezes it."""
    tt = Vector(t).normalized()
    for s in (-1, 1):
        cc = Vector(c) + tt * s * (width / 2 + 0.0016)
        tube(g, key, ring_pts(tuple(cc), t, r - 0.0002, n=28), 0.0016, segs=6)


def spring_clamp(g, key, c, t, r, hose_key="hose"):
    """Factory constant-tension clamp: a 12 mm spring-steel band with two tangs, sunk into the hose it squeezes."""
    band(g, key, c, t, r - 0.0011, 0.012, 0.0014)
    bite(g, hose_key, c, t, r - 0.0005, 0.012)
    tt, u, w = frame_at(c, t)
    c = Vector(c)
    for k, a in enumerate((0.35, 0.80)):
        d = u * math.cos(a) + w * math.sin(a)
        p0 = c + d * (r + 0.001)
        p1 = c + d * (r + 0.014) + tt * (0.003 if k else -0.003)
        tube(g, key, [tuple(p0), tuple(p1)], 0.0016, segs=6)
        cyl(g, key, tuple(p1 - tt * 0.005), tuple(p1 + tt * 0.005), 0.0022, segs=8)


def sag(pts, depth):
    """Let a hose sag between its two ends: a sine drop along the arc length, zero at the ends."""
    if depth <= 0:
        return pts
    d = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        d.append(d[-1] + math.dist(a, b))
    return [(p[0], p[1] - depth * math.sin(math.pi * d[k] / d[-1]), p[2]) for k, p in enumerate(pts)]


def hose(g, key, pts, r, flare=True, droop=0.0):
    """A molded hose with its printed line; slightly swollen where it slides over a nipple at each end."""
    key = "hose" if key == "rubber" else key
    pts = sag(pts, droop)
    tube(g, key, pts, r, segs=14)
    if flare:
        for a, b in ((pts[0], pts[min(3, len(pts) - 1)]), (pts[-1], pts[max(-4, -len(pts))])):
            d = (Vector(b) - Vector(a)).normalized()
            cyl(g, key, a, tuple(Vector(a) + d * 0.022), r * 1.07, segs=14)


def nipple(g, key, base, axis, r=0.0095, length=0.032, boss=0.013):
    """Barbed hose nipple from 'base' along 'axis'."""
    prof = [(0.0, -0.004), (boss, -0.004), (boss, 0.006), (r, 0.006), (r, length * 0.45), (r * 1.13, length * 0.55),
            (r, length * 0.56), (r, length * 0.82), (r * 1.13, length * 0.92), (r * 0.9, length), (0.0, length)]
    lathe(g, key, base, axis, prof, segs=20)


# ---------------------------------------------------------------------------
# Bay structure
# ---------------------------------------------------------------------------
def build_structure(mats, parent):
    g = Group(mats)
    z0, z1 = F.BAY_Z
    hw = F.BAY_HALF_W
    top = F.RADIATOR_SUPPORT_TOP_Y
    # Radiator core support: upper tie bar (a hat section), side posts, lower crossmember
    box(g, "paint", (0, top - 0.018, z0 + 0.035), (2 * hw - 0.04, 0.036, 0.07), bevel=0.004)
    box(g, "paint", (0, top - 0.002, z0 + 0.035), (2 * hw - 0.08, 0.004, 0.05), bevel=0.0015)
    for x in np.linspace(-0.48, 0.48, 7):
        if abs(x) > 0.05:
            cyl(g, "black_pp", (x, top + 0.0002, z0 + 0.035), (x, top - 0.003, z0 + 0.035), 0.011, segs=16)
    for s in (-1, 1):
        box(g, "paint", (s * (hw - 0.04), 0.46, z0 + 0.03), (0.07, 0.46, 0.06), bevel=0.004)
        # headlamp connector behind the housing (the housings are garage_car.py's)
        cyl(g, "black_pp", (s * 0.50, 0.62, z0 + 0.0), (s * 0.50, 0.62, z0 + 0.04), 0.022, segs=20)
    box(g, "paint", (0, 0.25, z0 + 0.04), (2 * hw - 0.04, 0.05, 0.08), bevel=0.004)
    # Stamped dark-steel lower radiator core support U-channel crossmember and flanged petcock access bracket
    # framing the radiator drain petcock at (rx = 0.482, y = 0.183, z = -1.99) so the under-bumper view is grounded.
    rx_drain = RAD_X[1] + 0.032  # 0.482 m (right radiator end tank drain axis)
    z_drain = -1.99
    box(g, "iron", (0.0, 0.220, z0 + 0.020), (2 * hw - 0.08, 0.034, 0.095), bevel=0.004)
    # Forward stamped stiffening flange lip running beneath the radiator tanks
    box(g, "iron", (0.0, 0.202, z0 - 0.020), (1.16, 0.010, 0.036), bevel=0.002)
    # Lower rubber radiator isolator saddle pads resting on the stamped crossmember
    for sx_pad in (RAD_X[0] - 0.032, rx_drain):
        box(g, "iron", (sx_pad, 0.256, RAD_Z), (0.082, 0.022, 0.072), bevel=0.003)
        cyl(g, "rubber", (sx_pad, 0.265, RAD_Z), (sx_pad, 0.286, RAD_Z), 0.022, segs=16)
    # Dedicated stamped dark-steel lower radiator drain-port framing bracket (clear opening around petcock wings & stream)
    for sx_ear in (-0.046, 0.046):
        # Twin vertical stamped side gussets flanking the petcock (leaving a 74 mm wide clear service bay)
        box(g, "iron", (rx_drain + sx_ear, 0.214, z_drain + 0.014), (0.010, 0.042, 0.074), bevel=0.002)
        # Flanged mounting ears with bright zinc M6 hex bolts facing down/forward
        box(g, "steel", (rx_drain + sx_ear * 1.48, 0.197, z_drain + 0.012), (0.034, 0.008, 0.058), bevel=0.002)
        hexbolt(g, "steel", (rx_drain + sx_ear * 1.55, 0.191, z_drain + 0.008), (0, -1, 0), af=0.013, h=0.006)
    # Front and rear stamped galvanized-steel bridge bars of the drain-access collar (leaving z in [-2.018, -1.960] clear)
    box(g, "steel", (rx_drain, 0.198, z_drain - 0.032), (0.122, 0.014, 0.013), bevel=0.0025)
    box(g, "steel", (rx_drain, 0.198, z_drain + 0.044), (0.122, 0.014, 0.016), bevel=0.0025)
    # Flanged steel splash-shield mounting fasteners along the lower radiator support valence
    for bx in (-0.42, -0.14, 0.14, 0.36):
        hexbolt(g, "steel", (bx, 0.193, z0 - 0.024), (0, -1, 0), af=0.012, h=0.005)
    # Hood latch on the tie bar's center
    box(g, "steel", (0, top + 0.012, z0 + 0.03), (0.07, 0.02, 0.04), bevel=0.002)
    box(g, "steel", (0, top + 0.03, z0 + 0.02), (0.012, 0.02, 0.014), bevel=0.001)
    for s in (-1, 1):
        hexbolt(g, "steel", (s * 0.026, top + 0.0225, z0 + 0.045), (0, 1, 0))
    # Inner fender aprons: a sloped sheet from the bay floor up to the fender rail, with stamped ribs
    for s in (-1, 1):
        x_rail = s * (hw + 0.01)
        box(g, "paint", (x_rail, 0.705, (z0 + z1) / 2), (0.05, 0.03, z1 - z0), bevel=0.006)
        us = list(np.linspace(z0 + 0.04, z1, 40))
        vs = list(np.linspace(0.30, 0.69, 18))
        org = (s * hw, 0, 0)
        hfn = lambda u, v: 0.006 * math.sin((u + 2.0) * 22.0) * max(0.0, math.sin((v - 0.30) / 0.39 * math.pi)) * 0.3
        faces = gw.bm_sheet(g.bm, org, (0, 0, 1), (0, 1, 0), us, vs, hfn, mat=g.i("paint"), uv_scale=3.0, flip=(s > 0))
        # Strut tower: a stamped dome with the top mount, three studs and the center nut under a dust cap
        tz = F.STRUT_TOWER_Z
        tx = s * 0.565
        lathe(g, "paint", (tx, 0.36, tz), (0, 1, 0), [(0.105, 0.0), (0.104, 0.30), (0.092, 0.345), (0.060, 0.357), (0.0, 0.357)], segs=40)
        lathe(g, "rubber", (tx, 0.716, tz), (0, 1, 0), [(0.0, 0.0), (0.040, 0.0), (0.038, 0.010), (0.024, 0.016), (0.0, 0.017)], segs=28)
        for k in range(3):
            a = math.pi / 2 + k * 2 * math.pi / 3
            px, pz = tx + 0.07 * math.cos(a), tz + 0.07 * math.sin(a)
            hexbolt(g, "steel", (px, 0.7245, pz), (0, 1, 0), af=0.014, h=0.008)
            cyl(g, "steel", (px, 0.7245, pz), (px, 0.738, pz), 0.004, segs=8)
        cyl(g, "black_pp", (tx, 0.733, tz), (tx, 0.752, tz), 0.018, segs=20)
    # Firewall with its sound pad, the cowl panel above it, and the brake lines crossing it
    box(g, "paint", (0, 0.52, z1 + 0.01), (2 * hw, 0.62, 0.02))
    box(g, "felt", (0, 0.62, z1 - 0.008), (2 * hw - 0.18, 0.30, 0.018), bevel=0.006)
    us = list(np.linspace(-hw, hw, 50))
    vs = list(np.linspace(0.0, 0.07, 6))
    gw.bm_sheet(g.bm, (0, 0.848, -0.995), (1, 0, 0), (0, 0.45, 0.89), us, vs,
                lambda u, v: -0.004 if (0.02 < v < 0.05 and (u * 40) % 1.0 < 0.55 and abs(u) < 0.55) else 0.0,
                mat=g.i("black_pp"), uv_scale=4.0, flip=True)
    box(g, "black_pp", (0, 0.85, z1 + 0.03), (2 * hw, 0.012, 0.03), bevel=0.003)
    # Subframe crossmember, steering rack, drive shafts with CV boots
    box(g, "iron", (0, 0.205, -1.17), (1.0, 0.06, 0.09), bevel=0.01)
    cyl(g, "alu", (-0.42, 0.30, -1.13), (0.42, 0.30, -1.13), 0.026, segs=18)
    for s in (-1, 1):
        lathe(g, "rubber", (s * 0.42, 0.30, -1.13), (s, 0, 0), [(0.026, 0.0)] + [(0.034 if k % 2 else 0.026, 0.008 * k) for k in range(1, 9)] + [(0.010, 0.07)], segs=20)
        cyl(g, "iron", (s * 0.28, F.WHEEL_Y, F.FRONT_AXLE_Z), (s * 0.70, F.WHEEL_Y, F.FRONT_AXLE_Z), 0.013, segs=14)
        for x0 in (0.30, 0.62):
            lathe(g, "rubber", (s * x0, F.WHEEL_Y, F.FRONT_AXLE_Z), (s, 0, 0),
                  [(0.02, 0.0)] + [(0.045 - 0.0025 * k - (0.005 if k % 2 else 0.0), 0.009 * k) for k in range(1, 9)] + [(0.015, 0.085)], segs=22)
    # Brake lines from the master cylinder along the left apron
    pts = spline([(-0.37, 0.60, -1.21), (-0.45, 0.60, -1.25), (-0.60, 0.64, -1.40), (-0.62, 0.60, -1.60), (-0.63, 0.40, -1.62)])
    for k in range(2):
        tube(g, "steel", [(p[0], p[1] - 0.008 * k, p[2] + 0.006 * k) for p in pts], 0.0024, segs=6)
    obj = g.done("car_bay_structure", parent)
    # Front under-bumper splash apron under the radiator core support: molded black polypropylene pan with stamped ribs
    # and a factory service cutout framing the radiator drain petcock at (rx = 0.482, z = -1.99). Stops at z = -1.66
    # like a real 1995 compact sedan so the ribbed aluminum oil pan, drain plug, exhaust downpipe, and lower suspension
    # remain exposed and serviceable from underneath.
    s = Group(mats)
    us = list(np.linspace(-0.60, 0.60, 56))
    vs = list(np.linspace(-2.015, -1.66, 22))
    faces_sh = gw.bm_sheet(
        s.bm, (0, 0.196, 0), (1, 0, 0), (0, 0, 1), us, vs,
        lambda u, v: 0.006 * (1 if (abs((u * 6) % 1 - 0.5) < 0.06) else 0) + 0.02 * max(0.0, abs(u) - 0.5) * 8,
        mat=s.i("black_pp"), uv_scale=3.0,
    )
    # Cut a clean rectangular/U service access notch around the radiator drain petcock so the petcock sits inside it
    cut_sh = []
    for f in faces_sh:
        c = f.calc_center_median()
        gx, gz = c.x, -c.y
        if 0.440 <= gx <= 0.524 and gz <= -1.948:
            cut_sh.append(f)
    if cut_sh:
        bmesh.ops.delete(s.bm, geom=cut_sh, context="FACES")
        bmesh.ops.delete(s.bm, geom=[v for v in s.bm.verts if not v.link_faces], context="VERTS")
    # Molded raised stiffening bead framing the splash-shield drain cutout + zinc retainer clips
    box(s, "black_pp", (0.436, 0.194, -1.982), (0.010, 0.010, 0.072), bevel=0.002)
    box(s, "black_pp", (0.528, 0.194, -1.982), (0.010, 0.010, 0.072), bevel=0.002)
    box(s, "black_pp", (0.482, 0.194, -1.946), (0.102, 0.010, 0.010), bevel=0.002)
    for cx_clip in (0.430, 0.534):
        box(s, "steel", (cx_clip, 0.192, -1.958), (0.014, 0.005, 0.018), bevel=0.001)
    s.done("splash_shield", parent)
    return obj


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
def build_engine(mats, parent):
    g = Group(mats)
    # Block (iron), head (aluminum), oil pan; the transaxle bolts to the left end
    # Block: a cast section swept along the crank, the skirt flaring out below the deck, rounded rails
    blk = [(-0.130, 0.600), (-0.133, 0.555), (-0.141, 0.420), (-0.150, 0.335), (-0.152, 0.262), (-0.146, 0.236), (-0.134, 0.222),
           (0.134, 0.222), (0.146, 0.236), (0.152, 0.262), (0.150, 0.335), (0.141, 0.420), (0.133, 0.555), (0.130, 0.600)]
    gw.bm_sweep(g.bm, [(-0.29, 0.0, -1.405), (0.27, 0.0, -1.405)], blk, (0, 1, 0), mat=g.i("iron"), closed_profile=True, uv_scale=4.0)
    for x in np.linspace(-0.25, 0.23, 7):  # ribs on the skirt's rear face
        lathe(g, "iron", (x, 0.24, -1.262), (0, 1, 0), [(0.0, 0.0), (0.008, 0.0), (0.006, 0.05), (0.005, 0.28), (0.009, 0.33), (0.0, 0.335)], segs=6)
    for x in np.linspace(-0.25, 0.23, 9):  # ribs cast on the block's front face, tapering into the deck
        lathe(g, "iron", (x, 0.25, -1.548), (0, 1, 0), [(0.0, 0.0), (0.009, 0.0), (0.007, 0.06), (0.006, 0.30), (0.010, 0.34), (0.0, 0.345)], segs=6)
    for x in (-0.20, -0.02, 0.16):  # freeze plugs pressed into the block's front
        lathe(g, "steel", (x, 0.31, -1.553), (0, 0, -1), [(0.0, 0.003), (0.016, 0.003), (0.018, 0.0), (0.019, -0.001)], segs=24)
    for x, y, z in ((-0.26, 0.28, -1.555), (0.24, 0.28, -1.555), (-0.26, 0.52, -1.538), (0.24, 0.52, -1.538)):  # blended corner bosses
        lathe(g, "iron", (x, y, z), (0, 0, -1), [(0.022, 0.0), (0.016, 0.004), (0.013, 0.012), (0.0, 0.012)], segs=20)
    box(g, "iron", (-0.01, 0.40, -1.5475), (0.54, 0.0018, 0.002), bevel=0.0006, segs=1)   # parting line
    # Oil filter on the block's front (invented brand, blue can) and the oil pressure sender
    lathe(g, "blue", (0.10, 0.30, -1.553), (0.0, -0.30, -0.954), [(0.0, 0.0), (0.036, 0.0), (0.038, 0.006), (0.038, 0.080)]
          + [(0.0395 if k % 2 else 0.037, 0.080 + 0.002 * k) for k in range(1, 7)] + [(0.030, 0.096), (0.0, 0.097)], segs=36)
    lathe(g, "brass", (-0.12, 0.27, -1.553), (0, 0, -1), [(0.0, 0.0), (0.011, 0.0), (0.011, 0.012), (0.008, 0.014), (0.008, 0.030), (0.0, 0.030)], segs=6)
    hd = [(-0.135, 0.598), (-0.137, 0.655), (-0.133, 0.690), (-0.124, 0.706), (-0.114, 0.712),
          (0.114, 0.712), (0.124, 0.706), (0.133, 0.690), (0.137, 0.655), (0.135, 0.598)]
    gw.bm_sweep(g.bm, [(-0.29, 0.0, -1.405), (0.27, 0.0, -1.405)], hd, (0, 1, 0), mat=g.i("alu"), closed_profile=True, uv_scale=4.0)
    box(g, "alu", (-0.01, 0.601, -1.405), (0.565, 0.006, 0.272), bevel=0.002, segs=1)   # head gasket line
    for x in (-0.205, -0.075, 0.055, 0.185):  # exhaust stud bosses on the head's front, blended
        lathe(g, "alu", (x, 0.632, -1.540), (0, 0, -1), [(0.016, 0.0), (0.012, 0.003), (0.010, 0.006), (0.0, 0.006)], segs=20)
        cyl(g, "steel", (x, 0.632, -1.546), (x, 0.632, -1.556), 0.0045, segs=6)
    box(g, "alu", (-0.01, 0.612, -1.5405), (0.54, 0.0016, 0.002), bevel=0.0006, segs=1)  # head parting line
    # Ribbed cast-aluminum oil pan & lower transaxle sump built as dedicated under-car mechanical hero node (car_oil_pan)
    pan = Group(mats)
    # Bolted upper perimeter oil-pan mounting flange meeting the iron block skirt at y = 0.218
    box(pan, "alu", (-0.01, 0.214, -1.405), (0.555, 0.014, 0.285), bevel=0.003, segs=2)
    for bx in np.linspace(-0.26, 0.24, 6):
        hexbolt(pan, "steel", (bx, 0.205, -1.540), (0, -1, 0), af=0.010, h=0.006)
        hexbolt(pan, "steel", (bx, 0.205, -1.270), (0, -1, 0), af=0.010, h=0.006)
    # Stepped cast-aluminum main sump body tapering down cleanly below front valance for under-car readability
    box(pan, "alu", (-0.01, 0.184, -1.408), (0.505, 0.052, 0.256), bevel=0.014, segs=3)
    box(pan, "alu", (-0.02, 0.151, -1.418), (0.455, 0.030, 0.228), bevel=0.010, segs=3)
    # 8 crisp longitudinal cast-aluminum cooling fins under the oil pan sump floor (catching floor-bounce light!)
    for rx in np.linspace(-0.215, 0.175, 8):
        box(pan, "alu", (rx, 0.133, -1.418), (0.010, 0.013, 0.218), bevel=0.0025, segs=2)
    # Transverse structural stiffening boss webs tying the sump side walls to the mounting flange
    for rx in (-0.21, -0.07, 0.07, 0.20):
        box(pan, "alu", (rx, 0.178, -1.535), (0.011, 0.058, 0.012), bevel=0.002, segs=1)
    # Cast angled drain-plug boss on front-left lower corner + copper crush washer + 17 mm machined zinc hex drain plug
    dp_c = (-0.155, 0.147, -1.532)
    dp_ax = (0.0, -0.26, -0.966)
    lathe(pan, "alu", dp_c, dp_ax, [(0.0, 0.0), (0.022, 0.0), (0.019, 0.014), (0.016, 0.018), (0.0, 0.018)], segs=24)
    # Copper crush washer seated flush against the machined boss face
    lathe(pan, "copper", tuple(Vector(dp_c) + Vector(dp_ax) * 0.018), dp_ax,
          [(0.010, 0.0), (0.0155, 0.0), (0.0155, 0.0024), (0.010, 0.0024)], segs=24)
    # 17 mm hex flange drain plug protruding forward-downward toward the under-car camera
    hexbolt(pan, "steel", tuple(Vector(dp_c) + Vector(dp_ax) * 0.030), dp_ax, af=0.018, h=0.010, washer=True)
    # Lower cast-aluminum transaxle bellhousing sump & diagonal cooling ribs on driver side above coolant drip
    box(pan, "alu", (-0.42, 0.178, -1.385), (0.255, 0.068, 0.235), bevel=0.018, segs=3)
    for rx in (-0.50, -0.44, -0.38, -0.32):
        box(pan, "alu", (rx, 0.142, -1.390), (0.009, 0.011, 0.195), bevel=0.002, segs=1)
    for bx in (-0.50, -0.35):
        hexbolt(pan, "steel", (bx, 0.140, -1.495), (0, -0.35, -0.937), af=0.012, h=0.007)
    pan.done("car_oil_pan", parent, smooth_angle=38.0)

    box(g, "alu", (-0.47, 0.37, -1.34), (0.34, 0.33, 0.30), bevel=0.06, segs=3)
    lathe(g, "alu", (-0.62, 0.30, -1.31), (1, 0, 0), [(0.0, 0.0), (0.09, 0.0), (0.11, 0.05), (0.10, 0.12), (0.0, 0.12)], segs=32)
    # Valve cover: sand-cast ribbed aluminum casting with center coil channel, perimeter bolt bosses,
    # twin machined longitudinal framing ribs, raised/stamped MERIDIAN 16V rib lettering, filler cap, and PCV valve
    vc_y0, vc_y1 = 0.710, 0.785
    box(g, "alu_vc", (-0.01, vc_y0 + 0.006, -1.405), (0.54, 0.012, 0.25), bevel=0.004, uv=5.5)
    box(g, "alu_vc", (-0.01, (vc_y0 + vc_y1) / 2 + 0.004, -1.405), (0.52, vc_y1 - vc_y0 - 0.008, 0.23), bevel=0.022, segs=4, uv=5.5)
    # Rear bank transverse stiffening ribs + trimmed front shoulder ribs framing the top MERIDIAN 16V badge deck
    for x in np.linspace(-0.24, 0.20, 10):
        box(g, "alu_vc", (x + 0.022, vc_y1 - 0.004, -1.31), (0.008, 0.012, 0.045), bevel=0.003, uv=5.5)
        box(g, "alu_vc", (x + 0.022, vc_y1 - 0.004, -1.504), (0.008, 0.011, 0.024), bevel=0.0025, uv=5.5)
    # Recessed cast plaque trough + twin crisp longitudinal machined framing ribs on the prominent front-top deck
    box(g, "alu_vc", (-0.01, vc_y1 + 0.0004, -1.464), (0.435, 0.0020, 0.048), bevel=0.0008, segs=1, uv=5.5)
    for z_rib in (-1.486, -1.442):
        box(g, "alu_vc", (-0.01, vc_y1 + 0.0018, z_rib), (0.435, 0.0036, 0.0056), bevel=0.0010, segs=1, uv=5.5)
        box(g, "alu_machined", (-0.01, vc_y1 + 0.0037, z_rib), (0.432, 0.0008, 0.0040), bevel=0.0003, segs=1, uv=5.0)
    # Crisp raised/stamped MERIDIAN 16V cast rib lettering centered on the top front deck, readable from the open hood
    _add_text(g, "alu_vc", "MERIDIAN  16V", (-0.01, vc_y1 + 0.0011, -1.464), 0.025, ex=(-1, 0, 0), ey=(0, 0, 1),
              depth=0.0010, bevel=0.0003)
    _add_text(g, "alu_machined", "MERIDIAN  16V", (-0.01, vc_y1 + 0.0029, -1.464), 0.025, ex=(-1, 0, 0), ey=(0, 0, 1),
              depth=0.00045, bevel=0.00015)
    box(g, "alu_vc", (-0.01, vc_y1 - 0.018, -1.405), (0.48, 0.006, 0.07), bevel=0.002, uv=5.5)
    cyl_x = [-0.20, -0.07, 0.06, 0.19]
    bolt_pts = [(x, -1.523) for x in (-0.24, -0.08, 0.08, 0.23)] + [(x, -1.287) for x in (-0.24, -0.08, 0.08, 0.23)] + [(-0.27, -1.405), (0.25, -1.405)]
    flange_top = vc_y0 + 0.012
    for x, z in bolt_pts:  # each bolt sits in a counterbored cast boss with dark rubber grommet washer
        lathe(g, "alu_vc", (x, flange_top - 0.001, z), (0, 1, 0),
              [(0.0075, 0.0035), (0.0075, 0.010), (0.0105, 0.010), (0.0135, 0.006), (0.0155, 0.002), (0.0165, 0.0)], segs=24, uv=5.5)
        lathe(g, "rubber", (x, flange_top + 0.0088, z), (0, 1, 0),
              [(0.0052, 0.0), (0.0086, 0.0), (0.0086, 0.0024), (0.0052, 0.0024)], segs=18)
        hexbolt(g, "steel", (x, flange_top + 0.0035 + 0.0075, z), (0, 1, 0), af=0.010, h=0.007)
    # Crisp cast lettering on the front vertical wall as well
    _add_text(g, "alu_machined", "MERIDIAN  1.8  DOHC  16V", (-0.01, (vc_y0 + vc_y1) / 2 + 0.006, -1.5202), 0.0112, ex=(-1, 0, 0), ey=(0, 1, 0),
              depth=0.00075)
    for x in cyl_x:  # coil-on-plug units with molded rubber boots and connectors, low enough to clear the closed hood's cross rib
        cyl(g, "black_pp", (x, vc_y1 - 0.025, -1.405), (x, vc_y1 + 0.002, -1.405), 0.016, segs=18)
        box(g, "black_pp", (x, vc_y1 + 0.012, -1.400), (0.046, 0.022, 0.034), bevel=0.004)
        box(g, "black_pp", (x - 0.015, vc_y1 + 0.012, -1.378), (0.018, 0.016, 0.016), bevel=0.002)
        # Molded black rubber weatherproof strain-relief boot sealing each coil plug into the loom
        lathe(g, "rubber", (x - 0.015, vc_y1 + 0.012, -1.370), (0, 0, 1),
              [(0.0, 0.0), (0.0082, 0.0), (0.0082, 0.004), (0.0058, 0.010), (0.0048, 0.014), (0.0, 0.014)], segs=12)
        hexbolt(g, "steel", (x + 0.018, vc_y1 + 0.0235, -1.413), (0, 1, 0), af=0.008, h=0.004, washer=False)
    # Coil harness loom runs along the 4 coil boots and terminates directly inside the orange 4-pin waterproof connector
    harness = spline([(0.175, vc_y1 + 0.012, -1.362), (0.045, vc_y1 + 0.014, -1.362), (-0.085, vc_y1 + 0.014, -1.362),
                      (-0.215, vc_y1 + 0.012, -1.362), (-0.256, vc_y1 - 0.008, -1.340), (-0.262, 0.752, -1.318),
                      (-0.262, 0.750, -1.300)])
    tube(g, "loom", harness, 0.0068, segs=10, uv=100.0)
    # Molded rubber boot sealing where the coil loom enters the front of the orange 4-pin connector
    lathe(g, "rubber", (-0.262, 0.750, -1.308), (0, 0.15, -0.99),
          [(0.0, 0.0), (0.0098, 0.0), (0.0098, 0.006), (0.0076, 0.015), (0.0, 0.015)], segs=12)
    lathe(g, "yellow", (0.13, vc_y1 - 0.004, -1.315), (0, 1, 0),
          [(0.0, 0.0), (0.024, 0.0), (0.024, 0.004)] + [(0.031 if k % 2 else 0.029, 0.004 + 0.0025 * k) for k in range(1, 9)] + [(0.024, 0.026), (0.0, 0.027)], segs=36)
    cyl(g, "black_pp", (-0.16, vc_y1 - 0.01, -1.300), (-0.16, vc_y1 + 0.012, -1.290), 0.009, segs=12)
    tube(g, "rubber", spline([(-0.16, vc_y1 + 0.012, -1.29), (-0.16, vc_y1 + 0.02, -1.25), (-0.12, 0.74, -1.17), (-0.10, 0.70, -1.11)]), 0.008, segs=10)
    # Timing belt cover on the right end (ribbed plastic), dipstick tube with its yellow loop
    box(g, "black_pp", (0.305, 0.53, -1.405), (0.05, 0.47, 0.30), bevel=0.02, segs=3)
    for y in np.linspace(0.36, 0.72, 8):
        box(g, "black_pp", (0.332, y, -1.405), (0.006, 0.008, 0.26), bevel=0.002)
    dip = spline([(-0.05, 0.42, -1.600), (-0.055, 0.62, -1.605), (-0.06, 0.73, -1.61), (-0.06, 0.752, -1.612)])
    tube(g, "steel", dip, 0.0045, segs=8)
    # the loop leans back so it clears the hood's insulation pad when the hood is closed
    loop = ring_pts((-0.06, 0.766, -1.606), (0, 0.92, 0.39), 0.019, n=24)
    tube(g, "yellow", loop, 0.0035, segs=8)
    cyl(g, "yellow", (-0.06, 0.752, -1.612), (-0.06, 0.764, -1.612), 0.007, segs=12)
    # Exhaust heat shield (embossed aluminized steel), 3-bolt collector flange, curved aluminized downpipe,
    # braided stainless flex coupling, and curved lower under-car downpipe heat shield
    us = list(np.linspace(-0.24, 0.10, 70))
    vs = list(np.linspace(0.40, 0.64, 48))
    hs = lambda u, v: 0.0012 * (math.sin(u * 420) * math.sin(v * 420)) + 0.01 * math.sin((v - 0.40) / 0.24 * math.pi)
    gw.bm_sheet(g.bm, (0, 0, -1.585), (1, 0, 0), (0, 1, 0), us, vs, hs, mat=g.i("shield"), uv_scale=4.0, flip=True)
    for x, y in ((-0.22, 0.62), (0.08, 0.62), (-0.08, 0.42)):
        hexbolt(g, "steel", (x, y, -1.60), (0, 0, -1), af=0.010, h=0.006)
    # Curved aluminized-steel exhaust downpipe sweeping from the manifold under the front oil pan to the center tunnel
    dp_pts = spline([
        (-0.08, 0.40, -1.595),
        (-0.07, 0.28, -1.628),
        (-0.04, 0.172, -1.622),
        (0.01, 0.140, -1.560),
        (0.055, 0.138, -1.390),
        (0.060, 0.148, -1.160),
        (0.052, 0.184, -0.820),
    ], per_m=120, min_n=6)
    tube(g, "shield", dp_pts, 0.0255, segs=18)
    # Cast collector flange & twin spring-loaded flange bolts at the upper downpipe joint
    lathe(g, "iron", (-0.072, 0.32, -1.616), (0.0, 0.96, 0.28),
          [(0.026, 0.0), (0.048, 0.0), (0.048, 0.011), (0.026, 0.011)], segs=18)
    # Braided stainless steel exhaust flex-pipe section visible beneath the oil pan with welded end collars
    flex_pts = spline([(0.048, 0.138, -1.455), (0.058, 0.138, -1.370), (0.060, 0.141, -1.285)], per_m=100, min_n=6)
    tube(g, "braid", flex_pts, 0.0325, segs=18, uv=12.0)
    for fz in (-1.458, -1.282):
        cyl(g, "stainless", (0.054, 0.139, fz - 0.012), (0.054, 0.139, fz + 0.012), 0.0335, segs=18)
    # Curved embossed aluminized-steel lower exhaust heat shield tucked snugly around the downpipe bend (no hanging lip)
    hs_pts = spline([
        (-0.068, 0.255, -1.628),
        (-0.044, 0.175, -1.622),
        (0.005, 0.145, -1.568),
        (0.042, 0.142, -1.495),
    ], per_m=120, min_n=6)
    tube(g, "shield", hs_pts, 0.0305, segs=18)
    # Dual stainless band clamps securing the lower heat shield sleeve to the downpipe bend
    for cf_p, cf_t in (((-0.056, 0.214, -1.626), (0.28, -0.95, 0.10)), ((0.022, 0.143, -1.535), (0.48, -0.08, 0.87))):
        band(g, "stainless", cf_p, cf_t, 0.0310, 0.011, 0.0018, n=20)
    # Intake: four runners from the head's rear to a plenum, throttle body on its right end
    for x in cyl_x:
        tube(g, "alu", spline([(x, 0.64, -1.27), (x, 0.70, -1.22), (x, 0.70, -1.16), (x, 0.66, -1.12)]), 0.021, segs=14)
    lathe(g, "alu", (-0.25, 0.655, -1.075), (1, 0, 0), [(0.0, 0.0), (0.048, 0.0), (0.052, 0.02), (0.052, 0.43), (0.048, 0.45), (0.0, 0.45)], segs=28)
    lathe(g, "alu", (0.20, 0.660, -1.080), (1, 0, 0), [(0.0, 0.0), (0.038, 0.0), (0.038, 0.035), (0.042, 0.04), (0.042, 0.05), (0.0, 0.05)], segs=28)
    box(g, "alu", (0.225, 0.715, -1.08), (0.03, 0.03, 0.05), bevel=0.004)
    cyl(g, "steel", (0.24, 0.72, -1.08), (0.24, 0.72, -1.03), 0.009, segs=14)
    # Engine mounts: right mount over the timing cover to the apron, rear torque rod
    box(g, "iron", (0.47, 0.745, -1.47), (0.34, 0.03, 0.06), bevel=0.006)
    box(g, "rubber", (0.58, 0.725, -1.47), (0.08, 0.05, 0.07), bevel=0.008)
    for x in (0.38, 0.45, 0.56):
        hexbolt(g, "steel", (x, 0.7625, -1.47), (0, 1, 0), af=0.014, h=0.008)
    # Alternator (front top, behind its pulley) and power steering pump (rear top)
    lathe(g, "alu", (0.200, 0.620, -1.615), (1, 0, 0),
          [(0.0, 0.0), (0.050, 0.0), (0.064, 0.015), (0.066, 0.06), (0.062, 0.11), (0.040, 0.125), (0.0, 0.13)], segs=32)
    for k in range(10):
        a = k * 2 * math.pi / 10
        c = Vector((0.0, 0.62, -1.615)) + Vector((0, math.cos(a), math.sin(a))) * 0.050
        box(g, "iron", (0.318, c.y, c.z), (0.004, 0.006, 0.020), bevel=0.001)
    lathe(g, "iron", (0.24, 0.618, -1.205), (1, 0, 0), [(0.0, 0.0), (0.046, 0.0), (0.050, 0.02), (0.050, 0.10), (0.03, 0.12), (0.0, 0.12)], segs=28)
    # Power steering pressure line from pump banjo fitting cleanly down to the steering rack valve body
    cyl(g, "steel", (0.27, 0.658, -1.205), (0.27, 0.674, -1.205), 0.011, segs=12)
    tube(g, "rubber", spline([(0.27, 0.668, -1.205), (0.31, 0.675, -1.16), (0.35, 0.56, -1.13), (0.36, 0.42, -1.13), (0.36, 0.31, -1.13)]), 0.0085, segs=10)
    cyl(g, "steel", (0.36, 0.302, -1.13), (0.36, 0.320, -1.13), 0.011, segs=12)
    # Brake booster and master cylinder on the left of the firewall, fluid reservoir on top
    lathe(g, "black_paint", (-0.40, 0.58, F.BAY_Z[1] - 0.002), (0, 0, -1), [(0.0, 0.0), (0.115, 0.0), (0.118, 0.04), (0.112, 0.085), (0.05, 0.10), (0.0, 0.10)], segs=40)
    lathe(g, "black_paint", (-0.40, 0.58, F.BAY_Z[1] - 0.002), (0, 0, -1), [(0.121, 0.038), (0.121, 0.046), (0.0, 0.046)], segs=40)  # crimp seam
    box(g, "brake_fluid", (-0.40, 0.663, -1.15), (0.07, 0.024, 0.06), bevel=0.006, segs=2)
    for y, label in ((0.666, "MIN"), (0.684, "MAX")):
        box(g, "res", (-0.4406, y, -1.15), (0.0012, 0.0012, 0.03), segs=1)
        _add_text(g, "res", label, (-0.4408, y + 0.0035, -1.125), 0.0058)
    # Throttle cable: bracket on the plenum, exposed inner cable to the throttle lever, housing to the firewall
    box(g, "steel", (0.235, 0.728, -1.045), (0.04, 0.004, 0.03), bevel=0.001)
    lathe(g, "steel", (0.252, 0.66, -1.08), (1, 0, 0), [(0.0, 0.0), (0.03, 0.0), (0.03, 0.003), (0.0, 0.003)], segs=6)
    tube(g, "stainless", [(0.255, 0.69, -1.08), (0.252, 0.722, -1.05)], 0.0009, segs=5)
    tube(g, "tape", spline([(0.24, 0.732, -1.04), (0.26, 0.75, -1.01), (0.18, 0.765, -0.99), (0.02, 0.76, -0.985), (-0.08, 0.74, F.BAY_Z[1] - 0.008)]), 0.0034, segs=8)
    # Vacuum: the booster's big hose with its check valve, and two thin lines with colored tags
    lathe(g, "alu", (-0.252, 0.678, -1.075), (-1, 0, 0), [(0.0, 0.0), (0.006, 0.0), (0.006, 0.018), (0.0, 0.018)], segs=10)
    tube(g, "rubber", spline([(-0.268, 0.678, -1.075), (-0.29, 0.712, -1.085), (-0.325, 0.705, -1.075), (-0.34, 0.668, -1.07)]), 0.0075, segs=12)
    box(g, "black_pp", (-0.34, 0.660, -1.068), (0.018, 0.014, 0.014), bevel=0.002)
    # Molded brass/rubber 90-degree vacuum ports on the intake plenum so vacuum lines terminate into real fittings
    for vx, vz in ((0.02, -1.07), (-0.10, -1.06)):
        cyl(g, "brass", (vx, 0.701, vz), (vx, 0.713, vz), 0.0042, segs=10)
        box(g, "rubber", (vx, 0.713, vz), (0.010, 0.010, 0.010), bevel=0.0025, segs=1)
    vl = [(("tape", [(0.02, 0.713, -1.07), (0.10, 0.736, -1.12), (0.22, 0.736, -1.20), (0.272, 0.715, -1.232)]), "label_yellow"),
          (("wire_gray", [(-0.10, 0.713, -1.06), (-0.20, 0.735, -1.02), (-0.45, 0.736, -0.985), (-0.585, 0.710, -0.985)]), "label_white")]
    for (key, ctrl), tag in vl:
        pts = spline(ctrl)
        tube(g, key, pts, 0.0029, segs=8)
        for k in (4, len(pts) - 5):
            a, b = Vector(pts[k]), Vector(pts[k + 1])
            d = (b - a).normalized()
            cyl(g, tag, tuple(a - d * 0.004), tuple(a + d * 0.004), 0.0036, segs=10)
    # Rubber elbow boot on fuel pressure regulator and purge solenoid ports
    box(g, "rubber", (0.272, 0.714, -1.232), (0.010, 0.010, 0.010), bevel=0.0025, segs=1)
    box(g, "rubber", (-0.585, 0.710, -0.985), (0.010, 0.010, 0.010), bevel=0.0025, segs=1)
    lathe(g, "steel", (0.272, 0.708, -1.232), (1, 0, 0), [(0.0, 0.0), (0.014, 0.0), (0.014, 0.022), (0.004, 0.026), (0.0, 0.026)], segs=16)
    box(g, "black_pp", (-0.598, 0.70, -0.985), (0.03, 0.03, 0.022), bevel=0.004)
    cyl(g, "alu", (-0.40, 0.60, -1.06), (-0.40, 0.60, -1.21), 0.034, segs=22)
    box(g, "res", (-0.40, 0.672, -1.15), (0.08, 0.05, 0.07), bevel=0.01, segs=3)
    cyl(g, "yellow", (-0.40, 0.697, -1.15), (-0.40, 0.716, -1.15), 0.022, segs=22)
    # Heater hoses from the head's rear to firewall rubber bulkhead grommets
    for k, x in enumerate((-0.12, -0.04)):
        tube(g, "rubber", spline([(-0.27 + 0.03 * k, 0.60, -1.27), (-0.24, 0.55, -1.15), (x, 0.52, -1.05), (x, 0.52, F.BAY_Z[1] - 0.005)]), 0.0115, segs=12)
        cyl(g, "rubber", (x, 0.52, F.BAY_Z[1] - 0.014), (x, 0.52, F.BAY_Z[1]), 0.016, segs=14)
    # Steel bypass pipe from the hose nipple into the block's front, behind the alternator
    pipe = spline([(0.126, 0.56, -1.645), (0.16, 0.56, -1.645), (0.19, 0.555, -1.62), (0.20, 0.55, -1.56)])
    tube(g, "steel", pipe, 0.008, segs=12)
    nipple(g, "steel", (0.126, 0.56, -1.645), (-1, 0, 0), r=0.0092, length=0.028, boss=0.010)
    # Cast aluminum lower coolant inlet neck on the block front for the lower radiator hose
    lathe(g, "alu", (0.20, 0.30, -1.545), (0, 0, -1), [(0.0, 0.0), (0.028, 0.0), (0.028, 0.008), (0.019, 0.010), (0.019, 0.036),
                                                       (0.0215, 0.042), (0.019, 0.046), (0.0, 0.046)], segs=22)
    # Engine coolant outlet neck on the head's left end (upper radiator hose) and the inlet nipple for the valve hose
    lathe(g, "alu", (-0.29, 0.625, -1.505), (-1, 0, 0), [(0.0, 0.0), (0.030, 0.0), (0.030, 0.008), (0.020, 0.010), (0.020, 0.040),
                                                       (0.0225, 0.046), (0.020, 0.050), (0.0, 0.050)], segs=24)
    for dz in (-0.024, 0.024):
        hexbolt(g, "steel", (-0.300, 0.625, -1.505 + dz), (-1, 0, 0), af=0.010, h=0.006)
    nipple(g, "alu", (-0.29, 0.68, -1.57), (-1, 0, 0), r=0.0092, length=0.030, boss=0.012)
    # Transaxle top details: shift cables entering molded firewall bulkhead grommets
    tube(g, "black_pp", spline([(-0.40, 0.56, -1.20), (-0.30, 0.58, -1.10), (-0.20, 0.50, F.BAY_Z[1] - 0.004)]), 0.006, segs=8)
    tube(g, "black_pp", spline([(-0.46, 0.55, -1.22), (-0.36, 0.585, -1.10), (-0.26, 0.50, F.BAY_Z[1] - 0.004)]), 0.006, segs=8)
    for sx_c in (-0.20, -0.26):
        cyl(g, "rubber", (sx_c, 0.50, F.BAY_Z[1] - 0.012), (sx_c, 0.50, F.BAY_Z[1]), 0.011, segs=12)
    return g.done("car_engine", parent)


# ---------------------------------------------------------------------------
# Accessory drive
# ---------------------------------------------------------------------------
def _pulley(mats, parent, name, z, y, r, ribbed=True, back_flange=True):
    g = Group(mats)
    prof = [(0.0, -0.016), (r + 0.004, -0.016), (r + 0.004, -0.0125)]
    if ribbed:
        n = 6
        for k in range(n * 2 + 1):
            t = -0.0105 + 0.021 * k / (n * 2)
            prof.append((r if k % 2 == 0 else r - 0.0019, t))
    else:
        prof += [(r, -0.0105), (r, 0.0105)]
    prof += [(r + 0.004, 0.0125), (r + 0.004, 0.016), (max(0.016, r * 0.55), 0.016), (max(0.016, r * 0.55), 0.010), (0.012, 0.012), (0.0, 0.012)]
    lathe(g, "steel" if name != "crank" else "iron", (0, 0, 0), (1, 0, 0), prof, segs=48)
    # Bolt and, on the bigger pulleys, lightening holes that show the pulley turning
    hexbolt(g, "steel", (0.018, 0, 0), (1, 0, 0), af=0.014 if r > 0.05 else 0.010, h=0.008)
    if r > 0.05:
        for k in range(4 if name != "crank" else 6):
            a = k * 2 * math.pi / (4 if name != "crank" else 6)
            c = (0.0165, math.cos(a) * r * 0.62, math.sin(a) * r * 0.62)
            cyl(g, "iron", c, (0.0172, c[1], c[2]), r * 0.13, segs=12)
    if name == "alternator":  # the fan behind the pulley
        for k in range(12):
            a = k * 2 * math.pi / 12
            d = Vector((0, math.cos(a), math.sin(a)))
            box(g, "steel", tuple(Vector((-0.024, 0, 0)) + d * 0.042), (0.008, 0.002, 0.030),
                rot=basis_rot((1, 0, 0), tuple(d), tuple(Vector((1, 0, 0)).cross(d))), bevel=0.0004, segs=1)
    return g.done(f"engine_pulley_{name}", parent, loc=(BELT_X, y, z))


def _hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _belt_path():
    """(z, y) points around the belt's inside, evenly spaced and slightly smoothed."""
    samples = []
    for z, y, r in PULLEYS.values():
        for k in range(360):
            a = 2 * math.pi * k / 360
            samples.append((round(z + r * math.cos(a), 6), round(y + r * math.sin(a), 6)))
    hull = _hull(samples)
    # resample evenly
    seg = [math.dist(hull[i], hull[(i + 1) % len(hull)]) for i in range(len(hull))]
    total = sum(seg)
    n = int(total / 0.003)
    pts, acc, i = [], 0.0, 0
    for k in range(n):
        d = total * k / n
        while acc + seg[i] < d:
            acc += seg[i]
            i += 1
        t = (d - acc) / seg[i]
        a, b = hull[i], hull[(i + 1) % len(hull)]
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    # smooth a little to round the hull's corners
    for _ in range(3):
        pts = [((pts[k - 1][0] + 2 * pts[k][0] + pts[(k + 1) % n][0]) / 4, (pts[k - 1][1] + 2 * pts[k][1] + pts[(k + 1) % n][1]) / 4) for k in range(n)]
    return pts


def build_belt(mats, parent):
    """Serpentine belt: the convex hull around the four pulleys, ribs on the inside, flat back."""
    pts = _belt_path()
    n = len(pts)
    cz = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    # profile across the belt: (outward offset, x offset); ribs (2 mm) on the inside, 4.5 mm overall
    w, ribs = 0.0214, 6
    prof = [(0.0045, -w / 2), (0.0045, w / 2), (0.0020, w / 2)]
    for k in range(ribs * 2, -1, -1):
        x = -w / 2 + w * k / (ribs * 2)
        prof.append((0.0 if k % 2 else 0.0020, x))
    prof.append((0.0020, -w / 2))
    g = Group(mats)
    bm = g.bm
    uvl = bm.loops.layers.uv.verify()
    rings = []
    for k, (z, y) in enumerate(pts):
        zn, yn = pts[(k + 1) % n]
        zp, yp = pts[k - 1]
        tz, ty = zn - zp, yn - yp
        ln = math.hypot(tz, ty)
        nz, ny = ty / ln, -tz / ln
        if (z - cz) * nz + (y - cy) * ny < 0:
            nz, ny = -nz, -ny
        rings.append([bm.verts.new(gw.g2b(BELT_X + xo, y + ny * o, z + nz * o)) for o, xo in prof])
    mi = g.i("belt")
    for k in range(n):
        r0, r1 = rings[k], rings[(k + 1) % n]
        for j in range(len(prof)):
            j1 = (j + 1) % len(prof)
            f = bm.faces.new((r0[j], r0[j1], r1[j1], r1[j]))
            f.material_index = mi
            for lp, (u, v) in zip(f.loops, ((j, k), (j1, k), (j1, k + 1), (j, k + 1))):
                lp[uvl].uv = (u * 0.05, v * 0.003 * 4)
    return g.done("engine_belt", parent, smooth_angle=60.0)


# ---------------------------------------------------------------------------
# Cooling system
# ---------------------------------------------------------------------------
RAD_Z = -1.862          # core center plane
RAD_X = (-0.52, 0.45)   # core
RAD_Y = (0.30, 0.64)


def build_radiator(mats, parent):
    g = Group(mats)
    x0, x1 = RAD_X
    y0, y1 = RAD_Y
    box(g, "core", ((x0 + x1) / 2, (y0 + y1) / 2, RAD_Z), (x1 - x0, y1 - y0, 0.026), uv=20.0)
    for y in (y0 - 0.006, y1 + 0.006):  # side plates
        box(g, "alu", ((x0 + x1) / 2, y, RAD_Z), (x1 - x0, 0.012, 0.03), bevel=0.002)
    for s, xa in ((-1, x0), (1, x1)):  # molded black nylon end tanks with crimped header tabs
        xc = xa + s * 0.032
        box(g, "black_pp", (xc, (y0 + y1) / 2 + 0.005, RAD_Z), (0.058, y1 - y0 + 0.05, 0.045), bevel=0.012, segs=3)
        for y in np.linspace(y0 + 0.01, y1 - 0.01, 14):
            box(g, "alu", (xa + s * 0.003, y, RAD_Z), (0.006, 0.010, 0.050), bevel=0.001)
        for zz in (-0.012, 0.012):  # molded ribs
            box(g, "black_pp", (xc, (y0 + y1) / 2, RAD_Z + zz), (0.060, y1 - y0, 0.004), bevel=0.001)
        box(g, "black_pp", (xc, y1 + 0.03, RAD_Z), (0.03, 0.02, 0.012), bevel=0.003)  # mounting pin pad
        cyl(g, "rubber", (xc, y1 + 0.04, RAD_Z), (xc, y1 + 0.058, RAD_Z), 0.008, segs=12)
    # Left tank: upper hose inlet (pointing back) and the 19 mm nipple on top for the valve's radiator hose
    lx = x0 - 0.032
    nipple(g, "black_pp", (lx, 0.600, RAD_Z + 0.022), (0, 0, 1), r=0.0165, length=0.045, boss=0.021)
    nipple(g, "black_pp", (lx, y1 + 0.025, RAD_Z), (0, 1, 0), r=0.0092, length=0.028, boss=0.012)
    # Right tank: filler neck (cap is its own node), overflow nipple, lower hose outlet
    rx = x1 + 0.032
    cyl(g, "black_pp", (rx, y1 + 0.02, RAD_Z + 0.01), (rx, y1 + 0.045, RAD_Z + 0.01), 0.019, segs=24)
    nipple(g, "black_pp", (rx + 0.015, y1 + 0.035, RAD_Z + 0.01), (1, 0, 0), r=0.0035, length=0.014, boss=0.005)
    nipple(g, "black_pp", (rx, 0.345, RAD_Z + 0.022), (0, 0, 1), r=0.0165, length=0.04, boss=0.021)
    # Fan shroud and electric fan behind the core
    sz = RAD_Z + 0.045
    fx, fy, fr = 0.07, 0.47, 0.165
    box(g, "black_pp", (0.07, 0.47, sz), (0.76, 0.33, 0.012), bevel=0.004)
    lathe(g, "black_pp", (fx, fy, sz), (0, 0, 1), [(fr + 0.01, 0.0), (fr + 0.01, 0.035), (fr + 0.004, 0.04), (fr, 0.0)], segs=48)
    lathe(g, "iron", (fx, fy, sz + 0.03), (0, 0, 1), [(0.0, 0.0), (0.045, 0.0), (0.048, 0.01), (0.048, 0.07), (0.0, 0.075)], segs=32)
    for k in range(4):  # motor struts
        a = math.pi / 4 + k * math.pi / 2
        p1 = (fx + math.cos(a) * fr, fy + math.sin(a) * fr, sz + 0.035)
        box(g, "black_pp", ((fx + p1[0]) / 2, (fy + p1[1]) / 2, sz + 0.04), (0.012, 0.008, 0.008),
            rot=basis_rot((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1)))
        tube(g, "black_pp", [(fx + math.cos(a) * 0.045, fy + math.sin(a) * 0.045, sz + 0.045), p1], 0.005, segs=6)
    for k in range(7):  # swept blades
        a0 = k * 2 * math.pi / 7
        for j in range(6):
            rr = 0.05 + 0.105 * j / 5
            a = a0 + 0.35 * j / 5
            box(g, "black_pp", (fx + math.cos(a) * rr, fy + math.sin(a) * rr, sz + 0.018), (0.02, 0.05 - 0.004 * j, 0.0025),
                rot=basis_rot((math.cos(a), math.sin(a), 0), (-math.sin(a) * 0.9, math.cos(a) * 0.9, 0.42), (0, -0.42, 0.9)))
    # Fan motor loom routed into a molded 2-pin shroud connector on the left radiator frame
    tube(g, "loom", spline([(fx - 0.04, fy - 0.05, sz + 0.08), (fx - 0.2, fy - 0.08, sz + 0.09), (-0.42, 0.52, sz + 0.09), (-0.54, 0.62, -1.78)]), 0.0055, segs=8, uv=100.0)
    box(g, "black_pp", (-0.548, 0.625, -1.78), (0.020, 0.024, 0.018), bevel=0.003)
    cyl(g, "rubber", (-0.548, 0.635, -1.78), (-0.558, 0.648, -1.78), 0.007, segs=10)
    # Drain: a short pipe out of the right tank's front, then down past the splash shield's front edge, so the
    # petcock hangs below the bumper line where a kneeling player can see and turn it
    dz = -1.99
    cyl(g, "black_pp", (rx, 0.285, RAD_Z - 0.020), (rx, 0.285, dz - 0.004), 0.0075, segs=14)
    cyl(g, "black_pp", (rx, 0.2895, dz), (rx, 0.185, dz), 0.0075, segs=14)
    cyl(g, "black_pp", (rx, 0.192, dz), (rx, 0.183, dz), 0.0105, segs=18)  # the petcock's fixed seat
    rad = g.done("radiator", parent)
    # Cap and drain cock are their own nodes
    c = Group(mats)
    lathe(c, "steel", (0, 0, 0), (0, 1, 0), [(0.0, 0.0), (0.024, 0.0), (0.026, 0.004)] + [(0.0275 if k % 2 else 0.026, 0.004 + 0.0018 * k) for k in range(1, 7)]
          + [(0.022, 0.016), (0.0, 0.018)], segs=40)
    box(c, "steel", (0, 0.02, 0), (0.036, 0.006, 0.008), bevel=0.002)
    c.done("radiator_cap", parent, loc=(rx, y1 + 0.045, RAD_Z + 0.01))
    # The petcock that turns (about its own vertical y axis): a barrel with a wing handle and the spout under it
    d = Group(mats)
    lathe(d, "black_pp", (0, 0, 0), (0, -1, 0), [(0.0, 0.0), (0.0095, 0.0), (0.0095, 0.012), (0.006, 0.014), (0.0045, 0.016),
                                                  (0.0045, 0.034), (0.0058, 0.036), (0.0058, 0.039), (0.0, 0.039)], segs=18)
    box(d, "black_pp", (0, -0.006, 0), (0.034, 0.010, 0.006), bevel=0.002)
    d.done("radiator_drain_cock", parent, loc=(rx, 0.183, -1.99))
    return rad


def build_cooling_hoses(mats, parent):
    """Upper and lower radiator hoses (32 mm, molded), seated continuously over their ports with factory spring clamps."""
    up_pts = spline([(-0.552, 0.600, -1.825), (-0.552, 0.603, -1.76), (-0.535, 0.622, -1.70), (-0.49, 0.636, -1.63),
                     (-0.42, 0.636, -1.565), (-0.37, 0.628, -1.515), (-0.312, 0.625, -1.505)])
    g = Group(mats)
    hose(g, "rubber", rel(up_pts, up_pts[-1]), 0.021, droop=0.004)
    o = Vector(up_pts[-1])
    spring_clamp(g, "steel", tuple(Vector(up_pts[-1]) - o + Vector((-0.014, 0, 0))), (1, 0, 0), 0.0215)
    spring_clamp(g, "steel", tuple(Vector(up_pts[0]) - o + Vector((0, 0, 0.018))), (0, 0, 1), 0.0215)
    g.done("upper_radiator_hose", parent, loc=up_pts[-1])
    lo_pts = spline([(0.482, 0.345, -1.825), (0.48, 0.34, -1.76), (0.40, 0.30, -1.70), (0.28, 0.295, -1.62), (0.20, 0.30, -1.565)])
    g = Group(mats)
    hose(g, "rubber", rel(lo_pts, lo_pts[0]), 0.021, droop=0.003)
    spring_clamp(g, "steel", (0, 0, 0.018), (0, 0, 1), 0.0215)
    spring_clamp(g, "steel", tuple(Vector(lo_pts[-1]) - Vector(lo_pts[0]) + Vector((0, 0, -0.016))), (0, 0, 1), 0.0215)
    g.done("lower_radiator_hose", parent, loc=lo_pts[0])
    # Overflow line from the radiator neck to the reservoir, seated onto both barbed nipples
    s = Group(mats)
    tube(s, "rubber", spline([(RAD_X[1] + 0.056, RAD_Y[1] + 0.035, RAD_Z + 0.01), (0.52, 0.69, -1.86), (0.50, 0.725, -1.81), (0.50, 0.706, -1.778)]), 0.0045, segs=8)
    return s.done("car_cooling_small_hoses", parent)


def build_reservoir(mats, parent):
    x0, x1, y0, y1, z0, z1 = RES_BOX
    g = Group(mats)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    w, h_tot, d = x1 - x0, y1 - y0, z1 - z0
    # Blow-molded translucent expansion tank: contoured rounded body, tapered lower sump, pinched waist seam
    box(g, "res", (cx, y0 + h_tot * 0.56, cz), (w, h_tot * 0.88, d), bevel=0.024, segs=5)
    box(g, "res", (cx, y0 + h_tot * 0.14, cz), (w - 0.014, h_tot * 0.28, d - 0.014), bevel=0.018, segs=4)
    box(g, "res", (cx, (y0 + y1) / 2, cz), (w + 0.005, 0.0045, d + 0.005), bevel=0.0018, segs=1)  # blow-mold waist flange
    # Molded vertical corner stiffening ribs on outer wall
    for sz in (-0.04, 0.04):
        box(g, "res", (x0 - 0.001, (y0 + y1) / 2, cz + sz), (0.003, h_tot * 0.68, 0.006), bevel=0.001, segs=1)
    for x in (x0 + 0.03, x1 - 0.03):  # mounting ears with bolt bosses
        box(g, "res", (x, y0 + 0.028, z1 + 0.010), (0.022, 0.034, 0.020), bevel=0.003)
        hexbolt(g, "steel", (x, y0 + 0.028, z1 + 0.021), (0, 0, 1), af=0.010, h=0.005)
    cyl(g, "res", (0.53, y1 - 0.012, -1.778), (0.53, y1 + 0.014, -1.778), 0.022, segs=28)
    nipple(g, "res", (0.50, y1 - 0.010, -1.778), (0, 1, 0), r=0.0035, length=0.014, boss=0.0055)
    # MIN and MAX: molded ridges and letters on the side facing the driver's side
    for y, label in ((RES_MIN_Y, "MIN"), (RES_MAX_Y, "MAX")):
        box(g, "res", (x0 - 0.0006, y, cz + 0.02), (0.0016, 0.0016, 0.05), bevel=0.0005, segs=1)
        _add_text(g, "res", label, (x0 - 0.0008, y + 0.004, cz - 0.03), 0.011)
    tank = g.done("coolant_reservoir", parent, smooth_angle=55.0)
    # Liquid smoothly contoured inside the blow-molded tank walls (origin at inside bottom so y-scale works cleanly)
    lv = Group(mats)
    ib = y0 + 0.007
    h = max(0.024, RES_LEVEL_Y - ib)
    w_in = w - 0.022
    d_in = d - 0.022
    # Lofted rounded-rectangle liquid volume matching the tank's contoured inner wall and subtle meniscus top
    sections = []
    n_seg = 36
    levels_spec = [
        (0.000, 0.88, 0.020),
        (h * 0.25, 0.96, 0.022),
        (h * 0.86, 1.00, 0.022),
        (h * 0.98, 1.00, 0.022),
        (h * 1.00, 0.98, 0.021),
    ]
    for ly, sc, cr in levels_spec:
        hw_l = 0.5 * w_in * sc
        hd_l = 0.5 * d_in * sc
        rc = min(cr, hw_l * 0.85, hd_l * 0.85)
        ring = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            ca, sa = math.cos(a), math.sin(a)
            px = math.copysign(max(0.0, hw_l - rc), ca) + rc * ca
            pz = math.copysign(max(0.0, hd_l - rc), sa) + rc * sa
            ring.append((px, ly, pz))
        sections.append(ring)
    mi_c = lv.i("coolant")
    rings = [[lv.bm.verts.new(gw.g2b(*p)) for p in sec] for sec in sections]
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for k in range(n_seg):
            k1 = (k + 1) % n_seg
            f = lv.bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.material_index = mi_c
            f.smooth = True
    # Cap bottom and slightly recessed concave top surface (natural liquid meniscus)
    b_cen = lv.bm.verts.new(gw.g2b(0.0, 0.0, 0.0))
    t_cen = lv.bm.verts.new(gw.g2b(0.0, h - 0.0022, 0.0))
    for k in range(n_seg):
        k1 = (k + 1) % n_seg
        fb = lv.bm.faces.new((rings[0][k1], rings[0][k], b_cen))
        fb.material_index = mi_c
        ft = lv.bm.faces.new((rings[-1][k], rings[-1][k1], t_cen))
        ft.material_index = mi_c
        ft.smooth = True
    lv.done("coolant_reservoir_level", parent, loc=(cx, ib, cz), smooth_angle=60.0)
    c = Group(mats)
    lathe(c, "yellow", (0, 0, 0), (0, 1, 0), [(0.0, 0.0), (0.026, 0.0)] + [(0.028 if k % 2 else 0.026, 0.002 * k) for k in range(1, 9)] + [(0.024, 0.019), (0.0, 0.020)], segs=36)
    c.done("coolant_reservoir_cap", parent, loc=(0.53, y1 + 0.014, -1.778))
    return tank


def _add_text(g, key, text, pos, size, ex=(0, 0, 1), ey=(0, 1, 0), depth=0.0003, bevel=0.0):
    """Letters centered at pos, reading along ex with ey up, raised 2 x depth off the surface they sit on
    (its outward normal is ex x ey). The default puts molded letters on a part's -x face, reading toward +z."""
    cu = bpy.data.curves.new("_txt", "FONT")
    cu.body = text
    cu.size = size
    cu.extrude = depth
    if bevel > 0.0:
        cu.bevel_depth = bevel
        cu.bevel_resolution = 1
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 3
    ob = bpy.data.objects.new("_txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    n = Vector(ex).cross(Vector(ey))
    rot = Matrix((Vector(gw.g2b(*ex)), Vector(gw.g2b(*ey)), Vector(gw.g2b(*n)))).transposed()
    m = Matrix.Translation(gw.g2b(*pos)) @ rot.to_4x4() @ Matrix.Translation((0, 0, depth))
    me.transform(m)
    n0 = len(g.bm.faces)
    g.bm.from_mesh(me)
    g.bm.faces.ensure_lookup_table()
    uvl = g.bm.loops.layers.uv.verify()
    mi = g.i(key)
    for f in g.bm.faces[n0:]:
        f.material_index = mi
        for lp in f.loops:
            co = lp.vert.co
            lp[uvl].uv = (co.x * 5.0, co.y * 5.0)
    bpy.data.meshes.remove(me)


# ---------------------------------------------------------------------------
# The stock thermostat valve and its hoses, clamps and bolts
# ---------------------------------------------------------------------------
def _worm_clamp(mats, parent, k, c, t, r, screw_angle):
    """Worm-drive clamp around a hose at c (axis t). The screw is its own child node on its axis."""
    g = Group(mats)
    o = Vector(c)
    band(g, "stainless", (0, 0, 0), t, r - 0.0009, 0.012, 0.0007)
    tt, u, w = frame_at(c, t)
    d = u * math.cos(screw_angle) + w * math.sin(screw_angle)        # radial, toward the housing
    e = tt.cross(d).normalized()                                       # screw axis, tangent to the band
    hc = d * (r + 0.0045)
    box(g, "stainless", tuple(hc), (0.014, 0.007, 0.0125), rot=basis_rot(tuple(e), tuple(d), tuple(tt)), bevel=0.0012, segs=1)
    # The band's perforations, as a slotted strip over the outside
    for j in range(10):
        a = screw_angle + 0.5 + j * 0.42
        p = (u * math.cos(a) + w * math.sin(a)) * (r + 0.0011)
        box(g, "crack", tuple(p), (0.0012, 0.0002, 0.005), rot=basis_rot(tuple((u * -math.sin(a) + w * math.cos(a))), tuple(u * math.cos(a) + w * math.sin(a)), tuple(tt)), segs=1)
    clamp = g.done(f"stock_valve_clamp_{k}", parent, loc=tuple(o))
    s = Group(mats)
    cyl(s, "stainless", tuple(-e * 0.006), tuple(e * 0.007), 0.0026, segs=10)
    lathe(s, "stainless", tuple(e * 0.007), tuple(e), [(0.0, 0.0), (0.0055, 0.0), (0.0055, 0.0012), (0.0042, 0.0014), (0.0042, 0.0050), (0.0, 0.0050)], segs=6)
    box(s, "crack", tuple(e * 0.0121), (0.0012, 0.0084, 0.0008), rot=basis_rot(tuple(d), tuple(e), tuple(tt)), segs=1)
    screw = s.done(f"stock_valve_clamp_screw_{k}", clamp, loc=tuple(hc))
    return clamp


def build_stock_valve(mats, parent):
    cx, cy, cz = VALVE_C
    C = Vector(VALVE_C)
    valve = gw.empty("stock_valve", VALVE_C, parent)
    seam = cy + 0.0005
    # Upper half: ribbed molded PA66-GF30 glass-filled nylon thermal bypass chamber, radial ribs, port gussets, crack + crust
    t = Group(mats)
    # Contoured cylindrical-oval molded upper housing shell with stepped upper dome
    lathe(t, "valve_pa", (cx, seam, cz), (0, 1, 0),
          [(0.043, 0.0), (0.043, 0.0035), (0.0375, 0.0045), (0.0365, 0.022), (0.032, 0.0285),
           (0.024, 0.033), (0.021, 0.039), (0.017, 0.042), (0.0, 0.0425)], segs=32)
    # Stepped mating flange with 4 molded corner clamp bosses
    box(t, "valve_pa", (cx, seam + 0.0018, cz), (0.088, 0.0036, 0.078), bevel=0.004, segs=2)
    for sx_b in (-1, 1):
        for sz_b in (-1, 1):
            cyl(t, "valve_pa", (cx + sx_b * 0.036, seam, cz + sz_b * 0.031),
                (cx + sx_b * 0.036, seam + 0.012, cz + sz_b * 0.031), 0.0068, segs=12)
            hexbolt(t, "steel", (cx + sx_b * 0.036, seam + 0.0165, cz + sz_b * 0.031), (0, 1, 0), af=0.007, h=0.0045, washer=False)
    # Radial molded structural stiffening ribs across the upper dome
    for k in range(6):
        ang = k * math.pi / 3.0 + 0.25
        ca, sa = math.cos(ang), math.sin(ang)
        box(t, "valve_pa", (cx + ca * 0.022, seam + 0.019, cz + sa * 0.022), (0.026, 0.022, 0.0032),
            rot=basis_rot((ca, 0, sa), (0, 1, 0), (-sa, 0, ca)), bevel=0.0008, segs=1)
    # Reinforced barbed ports with molded triangular gusset webs
    nipple(t, "valve_pa", (cx + 0.035, cy + 0.004, cz), (1, 0, 0), r=0.0096, length=0.034, boss=0.0145)
    box(t, "valve_pa", (cx + 0.039, cy + 0.015, cz), (0.016, 0.014, 0.004), bevel=0.001, segs=1)
    nipple(t, "valve_pa", (cx, cy + 0.004, cz - 0.034), (0, 0, -1), r=0.0096, length=0.034, boss=0.0145)
    box(t, "valve_pa", (cx, cy + 0.015, cz - 0.038), (0.004, 0.014, 0.016), bevel=0.001, segs=1)
    # Raised molded part-number pad on the front-top shoulder
    box(t, "valve_pa", (cx + 0.014, cy + 0.022, cz - 0.031), (0.024, 0.010, 0.0022), bevel=0.0006, segs=1)
    crack = [(cx - 0.0435, cy + 0.0038, cz - 0.010), (cx - 0.0420, cy + 0.0044, cz - 0.026), (cx - 0.032, cy + 0.0042, cz - 0.0385),
             (cx - 0.012, cy + 0.0039, cz - 0.0396)]
    tube(t, "crack", spline(crack, per_m=600), 0.00075, segs=5)
    rng = np.random.default_rng(5)
    for k, q in enumerate(spline(crack, per_m=500)):
        if k % 2:
            continue
        p = Vector(q) + Vector((rng.normal(0, 0.0012), -0.001 + rng.normal(0, 0.0008), rng.normal(0, 0.0012)))
        geom = bmesh.ops.create_icosphere(t.bm, subdivisions=1, radius=0.0008 + rng.random() * 0.0014)
        bmesh.ops.scale(t.bm, vec=(1.0, 1.0, 0.45), verts=geom["verts"])
        bmesh.ops.translate(t.bm, vec=gw.g2b(*p), verts=geom["verts"])
        mi = t.i("crust")
        for f in {f for v in geom["verts"] for f in v.link_faces}:
            f.material_index = mi
    t.done_rel("stock_valve_half_top", valve, C, smooth_angle=42.0)
    # Lower half: contoured ribbed PA66-GF30 lower chamber, vertical stiffening ribs, molded mounting ears with steel sleeves
    u = Group(mats)
    lathe(u, "valve_pa", (cx, seam, cz), (0, -1, 0),
          [(0.043, 0.0), (0.043, 0.0035), (0.0385, 0.0045), (0.037, 0.026), (0.033, 0.034), (0.024, 0.036), (0.0, 0.036)], segs=32)
    box(u, "valve_pa", (cx, seam - 0.0018, cz), (0.088, 0.0036, 0.078), bevel=0.004, segs=2)
    # Molded vertical stiffening ribs around the lower housing wall
    for k in range(8):
        ang = k * math.pi / 4.0 + 0.35
        ca, sa = math.cos(ang), math.sin(ang)
        box(u, "valve_pa", (cx + ca * 0.036, cy - 0.015, cz + sa * 0.036), (0.006, 0.026, 0.0036),
            rot=basis_rot((ca, 0, sa), (0, 1, 0), (-sa, 0, ca)), bevel=0.0008, segs=1)
    # Chunky molded mounting ears with gusset webs and pressed-in steel compression sleeves
    for sx in (-1, 1):
        box(u, "valve_pa", (cx + sx * 0.030, cy - 0.030, cz + 0.044), (0.024, 0.009, 0.028), bevel=0.0035, segs=2)
        box(u, "valve_pa", (cx + sx * 0.030, cy - 0.018, cz + 0.036), (0.0045, 0.022, 0.016), bevel=0.001, segs=1)
        cyl(u, "steel", (cx + sx * 0.030, cy - 0.035, cz + 0.050), (cx + sx * 0.030, cy - 0.0255, cz + 0.050), 0.0062, segs=16)
    nipple(u, "valve_pa", (cx - 0.035, cy - 0.004, cz), (-1, 0, 0), r=0.0096, length=0.034, boss=0.0145)
    box(u, "valve_pa", (cx - 0.039, cy - 0.015, cz), (0.016, 0.014, 0.004), bevel=0.001, segs=1)
    run = spline([(cx - 0.036, cy + 0.001, cz - 0.0362), (cx - 0.0365, cy - 0.012, cz - 0.0366), (cx - 0.0375, cy - 0.028, cz - 0.0362)], per_m=600)
    for k in range(len(run) - 1):
        box(u, "crust", tuple((Vector(run[k]) + Vector(run[k + 1])) / 2), (0.006 - 0.0002 * k, abs(run[k + 1][1] - run[k][1]) + 0.001, 0.0008), segs=1)
    u.done_rel("stock_valve_half_bottom", valve, C, smooth_angle=42.0)
    # Internals along the flow axis (x): flat seam seal, wax element (brass cup) with its pin, return spring, spool
    sl = Group(mats)
    for dz in (-0.0325, 0.0325):
        box(sl, "rubber", (cx, seam, cz + dz), (0.078, 0.0012, 0.006), segs=1)
    for dx in (-0.0365, 0.0365):
        box(sl, "rubber", (cx + dx, seam, cz), (0.005, 0.0012, 0.059), segs=1)
    sl.done_rel("stock_valve_seal", valve, C)
    co = Group(mats)
    lathe(co, "valve_core", (cx - 0.030, cy - 0.006, cz), (1, 0, 0),
          [(0.0, 0.0), (0.0095, 0.0), (0.0110, 0.002), (0.0110, 0.019), (0.0140, 0.020), (0.0140, 0.0235), (0.0055, 0.0245),
           (0.0040, 0.028), (0.0, 0.028)], segs=28)
    co.done_rel("stock_valve_core", valve, C)
    pin_base = (cx - 0.002, cy - 0.006, cz)
    pn = Group(mats)
    cyl(pn, "stainless", pin_base, (pin_base[0] + 0.017, pin_base[1], pin_base[2]), 0.0019, segs=12)
    pn.done_rel("stock_valve_core_pin", valve, Vector(pin_base), loc=tuple(Vector(pin_base) - C))
    sp = Group(mats)
    turns, r_coil, x0, x1 = 5.5, 0.0105, cx + 0.000, cx + 0.022
    helix = [(x0 + (x1 - x0) * k / 160, cy - 0.006 + r_coil * math.cos(turns * 2 * math.pi * k / 160),
              cz + r_coil * math.sin(turns * 2 * math.pi * k / 160)) for k in range(161)]
    tube(sp, "valve_spring", helix, 0.0011, segs=6)
    sp.done_rel("stock_valve_spring", valve, C)
    so = Group(mats)
    lathe(so, "valve_pa", (cx + 0.016, cy - 0.006, cz), (1, 0, 0), [(0.0026, 0.0), (0.0135, 0.0), (0.0135, 0.009), (0.0026, 0.009)], segs=24)
    so.done_rel("stock_valve_spool", valve, C)
    # Stamped E-coated black steel mounting bracket: compact saddle under the ears, flanged arm, gusseted head leg
    b = Group(mats)
    y = cy - 0.0375
    # Compact contoured saddle pad directly beneath the valve's mounting ears
    box(b, "black_paint", (cx, y, cz + 0.044), (0.084, 0.004, 0.034), bevel=0.0018, segs=2)
    for sz_f in (-0.016, 0.016):
        box(b, "black_paint", (cx, y - 0.005, cz + 0.044 + sz_f), (0.082, 0.008, 0.003), bevel=0.001, segs=1)
    # Angled ribbed support arm running cleanly back to the cylinder head's left boss
    arm_x0, arm_x1 = cx + 0.012, -0.296
    arm_cx = 0.5 * (arm_x0 + arm_x1)
    arm_w = abs(arm_x1 - arm_x0) + 0.014
    box(b, "black_paint", (cx + 0.014, y, -1.500), (0.028, 0.004, 0.072), bevel=0.0015, segs=1)
    box(b, "black_paint", (arm_cx, y, -1.468), (arm_w, 0.004, 0.028), bevel=0.0015, segs=1)
    # Turned-down stiffening flanges along the front and rear edges of the cross arm
    for dz_f in (-0.013, 0.013):
        box(b, "black_paint", (arm_cx, y - 0.006, -1.468 + dz_f), (arm_w - 0.006, 0.010, 0.003), bevel=0.001, segs=1)
    # Vertical mounting leg bolted flush to the cylinder head left face with corner gussets
    box(b, "black_paint", (-0.295, y - 0.032, -1.468), (0.0045, 0.068, 0.032), bevel=0.0018, segs=1)
    for dz_g in (-0.013, 0.013):
        box(b, "black_paint", (-0.305, y - 0.012, -1.468 + dz_g), (0.018, 0.018, 0.003), bevel=0.001, segs=1)
    for s in (-1, 1):  # captive weld nuts under the saddle for the valve's bolts
        cyl(b, "steel", (cx + s * 0.030, y - 0.002, cz + 0.050), (cx + s * 0.030, y - 0.009, cz + 0.050), 0.0068, segs=6)
    for yy in (y - 0.014, y - 0.052):
        hexbolt(b, "steel", (-0.301, yy, -1.468), (-1, 0, 0), af=0.010, h=0.006)
    b.done("stock_valve_bracket", parent, smooth_angle=40.0)
    # Bolts: origin on the axis at the head's top face
    for k, s in enumerate((-1, 1)):
        bb = Group(mats)
        hexbolt(bb, "steel", (0, 0, 0), (0, 1, 0), af=0.010, h=0.0065)
        cyl(bb, "steel", (0, -0.0065, 0), (0, -0.026, 0), 0.0029, segs=10)
        bb.done(f"stock_valve_bolt_{k}", parent, loc=(cx + s * 0.030, cy - 0.0255 + 0.0065, cz + 0.050))
    # Hoses (19 mm ID), routed continuously from the valve barbs straight onto their real engine/radiator ports
    r = 0.0145
    hoses = {
        "inlet": (spline([(cx + 0.042, cy + 0.004, cz), (cx + 0.064, cy + 0.004, cz), (cx + 0.088, cy - 0.010, cz + 0.004),
                          (cx + 0.095, cy - 0.038, cz + 0.008), (-0.325, 0.68, -1.57), (-0.295, 0.68, -1.57)], per_m=220),
                  (1, 0, 0), (-0.304, 0.68, -1.57), (-1, 0, 0)),
        "radiator": (spline([(cx, cy + 0.004, cz - 0.040), (cx, cy + 0.004, cz - 0.062), (cx - 0.028, cy + 0.002, cz - 0.12),
                             (-0.51, 0.718, -1.78), (-0.542, 0.702, -1.832), (-0.551, 0.686, -1.854), (-0.552, 0.665, -1.862)], per_m=200),
                     (0, 0, -1), (-0.552, 0.672, RAD_Z), (0, -1, 0)),
        "bypass": (spline([(cx - 0.042, cy - 0.004, cz), (cx - 0.062, cy - 0.004, cz), (cx - 0.080, cy - 0.025, cz - 0.012),
                           (-0.51, 0.66, -1.615), (-0.49, 0.60, -1.640), (-0.42, 0.572, -1.645), (-0.30, 0.563, -1.645), (-0.10, 0.56, -1.645),
                           (0.122, 0.56, -1.645)], per_m=200),
                   (-1, 0, 0), (0.104, 0.56, -1.645), (1, 0, 0)),
    }
    for k, (name, (pts, port_dir, far, far_dir)) in enumerate(hoses.items()):
        h = Group(mats)
        o = Vector(pts[0])
        hose(h, "rubber", rel(pts, pts[0]), r, droop=(0.0, 0.003, 0.006)[k])
        spring_clamp(h, "steel", tuple(Vector(far) - o), far_dir, r + 0.0005)
        bite(h, "hose", tuple(Vector(port_dir) * 0.012), port_dir, r, 0.012)
        ho = h.done(f"stock_valve_hose_{name}", parent, loc=pts[0])
        cpos = tuple(Vector(pts[0]) + Vector(port_dir) * 0.012)
        _worm_clamp(mats, parent, k, cpos, port_dir, r + 0.0004, (1.2, 0.6, 2.4)[k])
    return valve


# ---------------------------------------------------------------------------
# Electrical and the rest
# ---------------------------------------------------------------------------
BATT = (-0.600, -0.380, 0.345, 0.565, -1.835, -1.660)


def build_battery(mats, parent):
    x0, x1, y0, y1, z0, z1 = BATT
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    g = Group(mats)
    box(g, "batt", (0, (y1 - y0) / 2 - 0.008, 0), (x1 - x0, y1 - y0 - 0.016, z1 - z0), bevel=0.004)
    box(g, "batt_top", (0, y1 - y0 - 0.008, 0), (x1 - x0 + 0.002, 0.016, z1 - z0 + 0.002), bevel=0.003)
    for k in range(6):  # vent cap strip and cell caps
        box(g, "batt_top", (-0.08 + 0.032 * k, y1 - y0 + 0.001, 0.01), (0.024, 0.003, 0.05), bevel=0.001, segs=1)
    for y in np.linspace(0.03, 0.18, 4):  # molded ribs on the case
        box(g, "batt", (0, y, -(z1 - z0) / 2 - 0.0012), (x1 - x0 - 0.02, 0.004, 0.003), bevel=0.001, segs=1)
    top = y1 - y0
    posts = {"pos": (x1 - cx - 0.03, -(z1 - z0) / 2 + 0.03), "neg": (x0 - cx + 0.03, -(z1 - z0) / 2 + 0.03)}
    for key, (px, pz) in posts.items():
        cyl(g, "lead", (px, top, pz), (px, top + 0.020, pz), 0.0090, r2=0.0078, segs=16)
        # Cast-lead split terminal clamp collar with pinch ears and zinc clamping bolt
        box(g, "lead", (px, top + 0.012, pz), (0.034, 0.015, 0.024), bevel=0.003)
        box(g, "lead", (px + 0.015, top + 0.012, pz), (0.012, 0.014, 0.018), bevel=0.002)
        hexbolt(g, "steel", (px + 0.016, top + 0.012, pz + 0.012), (0, 0, 1), af=0.010, h=0.005)
        # Anti-corrosion felt washer under each post
        cyl(g, "red" if key == "pos" else "wire_green", (px, top + 0.0005, pz), (px, top + 0.0030, pz), 0.015, segs=16)

    # Positive red EPDM rubber flip-top terminal boot with embossed "+" boss, strain-relief collar, and dual red leads
    pos = posts["pos"]
    # Contoured hinged positive rubber cover hood (slightly lifted on front/side so brass/lead collar peeks underneath)
    box(g, "red", (pos[0] + 0.002, top + 0.020, pos[1] + 0.002), (0.044, 0.026, 0.036), bevel=0.008, segs=2)
    box(g, "red", (pos[0] + 0.002, top + 0.011, pos[1] + 0.014), (0.028, 0.018, 0.022), bevel=0.005)
    # Embossed "+" polarity cross molded onto the top of the red rubber boot
    box(g, "red", (pos[0] + 0.002, top + 0.0335, pos[1] + 0.002), (0.014, 0.0022, 0.0035), bevel=0.0006, segs=1)
    box(g, "red", (pos[0] + 0.002, top + 0.0335, pos[1] + 0.002), (0.0035, 0.0022, 0.014), bevel=0.0006, segs=1)
    # Ribbed red strain-relief sleeve exiting the boot toward the fuse box and starter harness
    cyl(g, "red", (pos[0] + 0.002, top + 0.020, pos[1] + 0.018), (pos[0] + 0.004, top + 0.022, pos[1] + 0.038), 0.0125, r2=0.0095, segs=14)
    # Primary positive cable to fuse box power stud
    tube(g, "red", spline([(pos[0] + 0.002, top + 0.020, pos[1] + 0.004), (pos[0] + 0.004, top + 0.024, pos[1] + 0.036),
                           (0.0, top + 0.014, 0.095), (-0.068, top + 0.022, 0.155), (-0.592 - cx, 0.618 - y0, -1.552 - cz)]),
         0.0085, segs=10)
    box(g, "red", (-0.592 - cx, 0.618 - y0, -1.554 - cz), (0.024, 0.022, 0.018), bevel=0.004)
    # Secondary heavy-gauge red starter/alternator feed lead branching down along the battery side
    tube(g, "red", spline([(pos[0] + 0.006, top + 0.019, pos[1] + 0.026), (pos[0] + 0.024, top + 0.010, pos[1] + 0.065),
                           (pos[0] + 0.038, top - 0.045, 0.085), (pos[0] + 0.042, top - 0.110, 0.125)]),
         0.0068, segs=8)

    # Braided metallic negative ground cable with crimped copper ring lug bolted firmly to the inner fender apron
    neg = posts["neg"]
    # Crimped heavy copper lug collar emerging from the negative clamp
    box(g, "copper", (neg[0] - 0.016, top + 0.013, neg[1] + 0.006), (0.016, 0.012, 0.014), bevel=0.002)
    gnd_pt = (-F.BAY_HALF_W + 0.008 - cx, top - 0.115, 0.055)
    neg_pts = spline([
        (neg[0] - 0.018, top + 0.014, neg[1] + 0.010),
        (neg[0] - 0.036, top + 0.024, neg[1] + 0.038),
        (x0 - cx - 0.026, top - 0.022, 0.032),
        (x0 - cx - 0.032, top - 0.085, 0.046),
        gnd_pt,
    ], per_m=220)
    # Flat woven braided ground strap core + metallic weave bands so it unmistakably reads as braided copper-steel
    tube(g, "braid", neg_pts, 0.0082, segs=12, uv=28.0)
    for bi in range(2, len(neg_pts) - 2, 3):
        p_a, p_b = Vector(neg_pts[bi - 1]), Vector(neg_pts[bi + 1])
        t_dir = (p_b - p_a).normalized()
        band(g, "steel" if (bi % 2 == 0) else "copper", neg_pts[bi], tuple(t_dir), 0.0083, 0.0045, 0.0012, n=12)
    # Crimped copper ring lug, toothed lock washer, and zinc hex bolt at the fender apron ground point
    cyl(g, "copper", (gnd_pt[0] - 0.007, gnd_pt[1], gnd_pt[2]), (gnd_pt[0] + 0.004, gnd_pt[1], gnd_pt[2]), 0.013, segs=14)
    hexbolt(g, "steel", (gnd_pt[0] + 0.011, gnd_pt[1], gnd_pt[2]), (1, 0, 0), af=0.012, h=0.006)
    # Secondary braided negative jumper strap from the negative post rearward toward the firewall/strut ground boss
    neg_jump = spline([
        (neg[0] - 0.006, top + 0.015, neg[1] + 0.014),
        (neg[0] - 0.014, top + 0.018, 0.025),
        (neg[0] - 0.010, top + 0.008, 0.095),
        (-F.BAY_HALF_W + 0.014 - cx, top - 0.035, 0.145),
    ], per_m=180)
    tube(g, "braid", neg_jump, 0.0058, segs=10, uv=30.0)
    cyl(g, "copper", (neg_jump[-1][0] - 0.005, neg_jump[-1][1], neg_jump[-1][2]),
        (neg_jump[-1][0] + 0.004, neg_jump[-1][1], neg_jump[-1][2]), 0.010, segs=12)
    hexbolt(g, "steel", (neg_jump[-1][0] + 0.009, neg_jump[-1][1], neg_jump[-1][2]), (1, 0, 0), af=0.010, h=0.005)

    # Stamped galvanized-steel battery hold-down J-bolt cross-strap with EPDM rubber cushion pad and twin J-bolts + wing-nuts
    bw = x1 - x0
    bz_strap = 0.016
    # Black rubber isolator cushion strip seated under the metal cross-strap
    box(g, "rubber", (0, top + 0.003, bz_strap), (bw + 0.006, 0.005, 0.026), bevel=0.0015, segs=1)
    # Stamped flanged U-channel galvanized-steel hold-down cross-strap (catches light cleanly across the dark battery top)
    box(g, "steel", (0, top + 0.009, bz_strap), (bw + 0.044, 0.006, 0.024), bevel=0.0018, segs=1)
    for dz_rib in (-0.0105, 0.0105):
        box(g, "steel", (0, top + 0.013, bz_strap + dz_rib), (bw + 0.032, 0.007, 0.0035), bevel=0.001, segs=1)
    # Twin heavy threaded zinc-steel J-bolts hooking into the stamped steel tray flanges, with washers & wing-nuts
    for sx in (-1, 1):
        xj = sx * (bw / 2 + 0.016)
        # Vertical threaded J-bolt shaft
        cyl(g, "steel", (xj, top + 0.024, bz_strap), (xj, -0.020, bz_strap), 0.0040, segs=10)
        # J-hook bend gripping under the battery tray anchor ear
        tube(g, "steel", [(xj, -0.018, bz_strap), (xj, -0.027, bz_strap), (xj - sx * 0.012, -0.027, bz_strap),
                          (xj - sx * 0.014, -0.018, bz_strap)], 0.0038, segs=8)
        # Flat steel fender washer + hex flange nut + raised wing-nut thumb ears on top of the hold-down strap
        cyl(g, "steel", (xj, top + 0.012, bz_strap), (xj, top + 0.0145, bz_strap), 0.011, segs=14)
        hexbolt(g, "steel", (xj, top + 0.019, bz_strap), (0, 1, 0), af=0.011, h=0.006, washer=False)
        box(g, "steel", (xj, top + 0.023, bz_strap), (0.024, 0.0075, 0.0042), bevel=0.0015, segs=1)
        # Side tray anchor ear flange catching the J-bolt
        box(g, "iron", (xj, -0.013, bz_strap), (0.022, 0.007, 0.028), bevel=0.0015, segs=1)

    # Stamped dark-steel battery support tray with raised retaining lips & corner gusset brackets
    bd = z1 - z0
    box(g, "iron", (0, -0.012, 0), (bw + 0.044, 0.016, bd + 0.044), bevel=0.004)
    for dz_lip in (-(bd / 2 + 0.018), bd / 2 + 0.018):
        box(g, "iron", (0, 0.004, dz_lip), (bw + 0.040, 0.022, 0.008), bevel=0.002)
    for sx_lip in (-(bw / 2 + 0.018), bw / 2 + 0.018):
        box(g, "iron", (sx_lip, 0.002, 0), (0.008, 0.018, bd + 0.036), bevel=0.002)
    # Under-tray mounting leg connecting down into the inner apron frame rail (eliminates floating/black void look)
    box(g, "iron", (-0.06, -0.055, 0.0), (0.09, 0.075, 0.14), bevel=0.004)
    sticker(g, "label_yellow", (0, top + 0.0005, -0.050), (-1, 0, 0), (0, 0, 1), 0.105, 0.030,
            [("NORTHLINE", 0.0095, 0.004), ("650 CCA    12 VOLT    GROUP 35", 0.0036, -0.0085)])
    sticker(g, "label_white", (0.0, top + 0.0005, 0.058), (-1, 0, 0), (0, 0, 1), 0.08, 0.028,
            [("DANGER", 0.0060, 0.0075), ("EXPLOSIVE GASES   SHIELD EYES", 0.0027, -0.0005), ("POISON  CAUSES SEVERE BURNS", 0.0027, -0.0075)],
            ink_rule=True)
    return g.done("battery", parent, loc=(cx, y0, cz))


def build_misc(mats, parent):
    g = Group(mats)
    # Fuse and relay box on the left apron, lid clips and the harness leaving it
    box(g, "black_pp", (-0.598, 0.635, -1.475), (0.10, 0.09, 0.15), bevel=0.01, segs=3)
    box(g, "black_pp", (-0.598, 0.684, -1.475), (0.104, 0.012, 0.154), bevel=0.004)
    for z in (-1.53, -1.42):
        box(g, "black_pp", (-0.546, 0.672, z), (0.006, 0.016, 0.02), bevel=0.001)
    # Air box on the right behind the strut tower, its clips, and the accordion duct to the throttle body
    box(g, "black_pp", (0.53, 0.59, -1.07), (0.21, 0.20, 0.18), bevel=0.02, segs=3)
    box(g, "black_pp", (0.53, 0.66, -1.07), (0.216, 0.012, 0.186), bevel=0.004)
    for z in (-1.15, -0.99):
        box(g, "steel", (0.422, 0.65, z), (0.004, 0.03, 0.012), bevel=0.001)
    duct = spline([(0.425, 0.63, -1.08), (0.36, 0.665, -1.08), (0.30, 0.67, -1.08), (0.252, 0.66, -1.08)], per_m=400)
    seg = []
    dist = 0.0
    for k, p in enumerate(duct):
        if k:
            dist += math.dist(p, duct[k - 1])
        seg.append(dist)
    for k in range(len(duct) - 1):
        r0 = 0.040 + 0.004 * math.cos(seg[k] / 0.012 * 2 * math.pi)
        r1 = 0.040 + 0.004 * math.cos(seg[k + 1] / 0.012 * 2 * math.pi)
        cyl(g, "rubber", duct[k], duct[k + 1], r0, r2=r1, segs=24, cap=False)
    band(g, "steel", duct[-3], (-1, 0, 0), 0.041, 0.012, 0.001)
    # Washer fluid bottle (front right, low) with a blue cap on its neck; power steering reservoir
    box(g, "res", (0.585, 0.37, -1.80), (0.14, 0.18, 0.15), bevel=0.02, segs=3)
    cyl(g, "res", (0.625, 0.44, -1.855), (0.625, 0.66, -1.855), 0.016, segs=16)
    cyl(g, "blue", (0.625, 0.66, -1.855), (0.625, 0.68, -1.855), 0.021, segs=20)
    box(g, "washer_fluid", (0.585, 0.335, -1.80), (0.128, 0.11, 0.138), bevel=0.015, segs=2)
    # A/C: condenser in front of the radiator, bare aluminum lines along the right apron to the firewall,
    # a low-side service port with a blue cap and a high-side port with a black cap
    box(g, "core", (-0.02, 0.47, -1.905), (0.98, 0.30, 0.014), uv=24.0)
    for y in (0.315, 0.625):
        box(g, "alu", (-0.02, y, -1.905), (0.98, 0.010, 0.018), bevel=0.002)
    lo = spline([(0.47, 0.55, -1.905), (0.56, 0.55, -1.89), (0.600, 0.58, -1.83), (0.610, 0.66, -1.75), (0.610, 0.680, -1.60),
                 (0.610, 0.680, -1.43), (0.612, 0.752, -1.30), (0.612, 0.752, -1.22), (0.60, 0.705, -1.10), (0.50, 0.708, -1.03),
                 (0.38, 0.705, -0.985), (0.38, 0.70, F.BAY_Z[1] - 0.005)])
    tube(g, "alu", lo, 0.0080, segs=12)
    hi = [(p[0] - 0.004, p[1] - 0.019, p[2] + 0.002) for p in lo]
    tube(g, "alu", hi, 0.0055, segs=10)
    for pts, k, cap in ((lo, int(len(lo) * 0.86), "blue"), (hi, int(len(hi) * 0.40), "black_pp")):
        c = Vector(pts[k])
        cyl(g, "alu", tuple(c), tuple(c + Vector((0, 0.022, 0))), 0.0062, segs=12)
        cyl(g, cap, tuple(c + Vector((0, 0.020, 0))), tuple(c + Vector((0, 0.036, 0))), 0.0085, segs=16)
    for k in (int(len(lo) * 0.3), int(len(lo) * 0.6)):  # rubber-lined clips holding the lines to the apron
        c = Vector(lo[k])
        box(g, "black_pp", (c.x + 0.012, c.y - 0.008, c.z), (0.026, 0.034, 0.012), bevel=0.002)
    cyl(g, "res", (0.56, 0.66, -1.62), (0.56, 0.735, -1.62), 0.032, segs=24)
    cyl(g, "yellow", (0.56, 0.735, -1.62), (0.56, 0.752, -1.62), 0.026, segs=24)
    tube(g, "rubber", spline([(0.56, 0.665, -1.60), (0.48, 0.64, -1.45), (0.36, 0.66, -1.24), (0.30, 0.62, -1.21)]), 0.0085, segs=10)
    # Wiring loom from fuse box rear rubber boot along the left apron and into a firewall bulkhead grommet
    lathe(g, "rubber", (-0.598, 0.652, -1.400), (0, 0, 1),
          [(0.0, 0.0), (0.018, 0.0), (0.018, 0.006), (0.014, 0.016), (0.0, 0.016)], segs=14)
    loom = spline([(-0.598, 0.652, -1.390), (-0.63, 0.705, -1.33), (-0.645, 0.720, -1.25), (-0.645, 0.718, -1.14),
                   (-0.60, 0.705, -1.015), (-0.40, 0.745, -0.995), (-0.20, 0.748, -0.995),
                   (0.02, 0.745, -0.992), (0.18, 0.735, -0.985), (0.18, 0.725, F.BAY_Z[1] - 0.004)])
    tube(g, "loom", loom, 0.0125, segs=12, uv=100.0)
    # Molded rubber firewall bulkhead grommet sealing the main apron loom cleanly through the firewall
    lathe(g, "rubber", (0.18, 0.725, F.BAY_Z[1]), (0, 0, -1),
          [(0.0, 0.0), (0.024, 0.0), (0.024, 0.006), (0.016, 0.018), (0.0135, 0.026), (0.0, 0.026)], segs=18)
    for k in range(1, len(loom) - 1, 28):
        cyl(g, "black_pp", tuple(Vector(loom[k]) - Vector((0, 0.014, 0))), tuple(Vector(loom[k]) + Vector((0, 0.014, 0))), 0.0140, segs=10, cap=False)
    # Engine-to-body ground strap with bolted lugs at both ends
    tube(g, "copper", spline([(-0.30, 0.66, -1.30), (-0.36, 0.69, -1.29), (-0.44, 0.70, -1.30), (-0.50, 0.70, -1.33)]), 0.004, segs=6)
    hexbolt(g, "steel", (-0.505, 0.705, -1.33), (0, 1, 0), af=0.010, h=0.005)
    return g.done("car_bay_parts", parent)


def sticker(g, bg_key, center, ex, ey, w, h, lines, ink_rule=False, thick=0.0004):
    """A printed label: a thin sheet of bg_key on a surface (outward normal ex x ey) with lines of text
    [(text, size, offset along ey)] in ink."""
    ex, ey = Vector(ex), Vector(ey)
    n = ex.cross(ey)
    c = Vector(center) + n * (thick / 2)
    box(g, bg_key, tuple(c), (w, thick, h), rot=basis_rot(tuple(ex), tuple(n), tuple(ey)), segs=1, uv=8.0)
    for text, size, off in lines:
        _add_text(g, "ink", text, tuple(c + n * (thick / 2) + ey * off), size, ex=tuple(ex), ey=tuple(ey), depth=0.00012)
    # one corner peeling up: a 12 mm flap hinged about ey, lifted about 14 degrees, showing its gray adhesive side
    q, ang = min(0.012, w * 0.2, h * 0.35), math.radians(14.0)
    ex2 = ex * math.cos(ang) + n * math.sin(ang)
    n2 = n * math.cos(ang) - ex * math.sin(ang)
    fc = c + ex * (w / 2 - q) + ex2 * (q / 2) + ey * (h / 2 - q / 2) + n * (thick * 0.6)
    box(g, bg_key, tuple(fc), (q, thick, q), rot=basis_rot(tuple(ex2), tuple(n2), tuple(ey)), segs=1, uv=8.0)
    box(g, "batt_top", tuple(fc - n2 * (thick * 0.6)), (q * 0.96, thick * 0.3, q * 0.96), rot=basis_rot(tuple(ex2), tuple(n2), tuple(ey)), segs=1)
    if ink_rule:
        for off in (h / 2 - 0.003, -h / 2 + 0.003):
            box(g, "ink", tuple(c + n * (thick / 2 + 0.0001) + ey * off), (w - 0.006, 0.0002, 0.0012),
                rot=basis_rot(tuple(ex), tuple(n), tuple(ey)), segs=1)


def _flat_line(g, key, pts, c, ex, ey, n, k, r=0.0005):
    """A drawn line on a label: (u, v) diagram points scaled by k about the label center c."""
    q = [tuple(Vector(c) + Vector(ex) * (u * k) + Vector(ey) * (v * k) + Vector(n) * 0.0006) for u, v in pts]
    tube(g, key, q, r, segs=4)


def build_labels(mats, parent):
    """Stickers a real bay carries: radiator caution, emissions label, belt routing diagram, VIN plate, fuse lid text."""
    g = Group(mats)
    top = F.RADIATOR_SUPPORT_TOP_Y
    bar_z = F.BAY_Z[0] + 0.035
    # On the tie bar, read from in front of the car (reading toward -x, up toward the cabin)
    sticker(g, "label_yellow", (0.235, top + 0.0002, bar_z), (-1, 0, 0), (0, 0, 1), 0.10, 0.042,
            [("CAUTION", 0.0085, 0.010), ("NEVER OPEN RADIATOR CAP", 0.0036, -0.002), ("WHEN ENGINE IS HOT", 0.0036, -0.0085),
             ("COOLANT UNDER PRESSURE", 0.0030, -0.015)], ink_rule=True)
    sticker(g, "label_white", (-0.245, top + 0.0002, bar_z), (-1, 0, 0), (0, 0, 1), 0.108, 0.044,
            [("MERIDIAN AUTO", 0.0060, 0.0140), ("VEHICLE EMISSION CONTROL INFORMATION", 0.0037, 0.0070),
             ("ENGINE FAMILY WMRXV01.8ACA   1.8L", 0.0034, 0.0010), ("SFI  OBD II  TWC/HO2S(2)  EGR", 0.0034, -0.0048),
             ("NO ADJUSTMENTS NEEDED", 0.0034, -0.0110)], ink_rule=True)
    # Belt routing diagram on the right apron, seen from inside the bay
    c = (F.BAY_HALF_W - 0.004, 0.615, -1.515)
    ex, ey = (0, 0, 1), (0, 1, 0)
    n = tuple(Vector(ex).cross(Vector(ey)))
    sticker(g, "label_white", c, ex, ey, 0.085, 0.070, [("DRIVE BELT ROUTING", 0.0042, 0.029)])
    cc = Vector(c) + Vector(n) * 0.0004
    zs = [v[0] for v in PULLEYS.values()]
    ys = [v[1] for v in PULLEYS.values()]
    zc, yc = (min(zs) + max(zs)) / 2, (min(ys) + max(ys)) / 2 + 0.03
    path = _belt_path()
    _flat_line(g, "ink", [(-(z - zc), y - yc) for z, y in path[::4]] + [(-(path[0][0] - zc), path[0][1] - yc)], cc, ex, ey, n, 0.085)
    for name, (z, y, r) in PULLEYS.items():
        ring = [(-(z - zc) + r * math.cos(a), y - yc + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)]
        _flat_line(g, "ink", ring, cc, ex, ey, n, 0.085, r=0.0003)
        lab = {"crank": "CRK", "alternator": "ALT", "water_pump": "W/P", "power_steering": "P/S"}[name]
        _add_text(g, "ink", lab, tuple(cc + Vector(ex) * (-(z - zc) * 0.085) + Vector(ey) * ((y - yc) * 0.085 + r * 0.085 + 0.0035)
                                       + Vector(n) * 0.0002), 0.0026, ex=ex, ey=ey, depth=0.0001)
    # VIN plate riveted to the left apron rail near the cowl, read from the driver's side
    rail_top = 0.72
    vc = (-(F.BAY_HALF_W + 0.01), rail_top + 0.0002, -1.06)
    sticker(g, "label_silver", vc, (0, 0, 1), (1, 0, 0), 0.075, 0.030,
            [("MERIDIAN AUTO  DETROIT MI", 0.0026, 0.008), ("VIN 1MRAL18E4WK027715", 0.0034, -0.001), ("MADE IN U.S.A.", 0.0024, -0.009)])
    for dz in (-0.033, 0.033):
        cyl(g, "steel", (vc[0], rail_top, vc[2] + dz), (vc[0], rail_top + 0.0016, vc[2] + dz), 0.0022, segs=10)
    # Fuse box lid: molded letters
    _add_text(g, "black_pp", "FUSE / RELAY", (-0.598, 0.6902, -1.525), 0.009, ex=(-1, 0, 0), ey=(0, 0, 1), depth=0.0004)
    sticker(g, "label_white", (-0.598, 0.6902, -1.445), (-1, 0, 0), (0, 0, 1), 0.080, 0.046,
            [("FUSE / RELAY", 0.0040, 0.016), ("40A  30A  30A  20A  15A", 0.0032, 0.007), ("FAN   A/C   FUEL   HORN", 0.0030, -0.001),
             ("HEAD  10A L  10A R", 0.0030, -0.009), ("USE SPECIFIED FUSES ONLY", 0.0026, -0.017)], ink_rule=True)
    # Reservoir: molded name above MAX
    x0, x1, y0, y1, z0, z1 = RES_BOX
    _add_text(g, "res", "ENGINE COOLANT", (x0 - 0.0008, 0.665, (z0 + z1) / 2), 0.0062, depth=0.0003)
    return g.done("car_bay_labels", parent)


def build_harness(mats, parent):
    """The engine harness: a corrugated trunk along the back of the head with taped breakouts and molded rubber
    weatherproof boots terminating every wire into real connectors (fuse box, injectors, coils, alternator, sensors)."""
    g = Group(mats)
    # Molded rubber side bulkhead boot on the fuse box inboard wall receiving the main engine trunk
    lathe(g, "rubber", (-0.548, 0.652, -1.445), (1, 0, 0),
          [(0.0, 0.0), (0.017, 0.0), (0.017, 0.006), (0.0135, 0.018), (0.0, 0.018)], segs=14)
    trunk = spline([(-0.542, 0.652, -1.445), (-0.49, 0.695, -1.38), (-0.36, 0.735, -1.285), (-0.25, 0.732, -1.255), (0.0, 0.734, -1.255),
                    (0.22, 0.732, -1.255), (0.262, 0.745, -1.29)])
    tube(g, "tape", trunk, 0.0115, segs=12, uv=40.0)
    for k in (24, 66):  # white zip ties with their cut tails
        c, d = Vector(trunk[k]), (Vector(trunk[k + 1]) - Vector(trunk[k])).normalized()
        band(g, "label_white", tuple(c), tuple(d), 0.0115, 0.0045, 0.0012, n=20)
        tt, uu, ww = frame_at(tuple(c), tuple(d))
        hb = c + ww * 0.0125
        box(g, "label_white", tuple(hb), (0.006, 0.004, 0.005), bevel=0.0008, segs=1)
        tube(g, "label_white", [tuple(hb), tuple(hb + ww * 0.012 + uu * 0.004)], 0.0011, segs=4)
    # Fuel rail with its feed line terminating cleanly at a firewall bulkhead grommet, plus four injectors with rubber boots
    cyl(g, "steel", (-0.25, 0.708, -1.232), (0.26, 0.708, -1.232), 0.0085, segs=14)
    for x in (-0.24, 0.25):
        hexbolt(g, "steel", (x, 0.719, -1.232), (0, 1, 0), af=0.010, h=0.006)
    tube(g, "steel", spline([(0.26, 0.708, -1.232), (0.30, 0.70, -1.22), (0.36, 0.66, -1.20), (0.40, 0.58, -1.16),
                             (0.42, 0.48, -1.06), (0.42, 0.46, F.BAY_Z[1] - 0.004)]), 0.004, segs=8)
    cyl(g, "rubber", (0.42, 0.46, F.BAY_Z[1] - 0.012), (0.42, 0.46, F.BAY_Z[1]), 0.010, segs=12)
    wires = ("wire_green", "wire_white", "wire_yellow", "wire_blue", "wire_red", "wire_brown", "wire_gray")
    for i, x in enumerate((-0.20, -0.07, 0.06, 0.19)):
        xi = x + 0.032
        cyl(g, "black_pp", (xi, 0.668, -1.246), (xi, 0.700, -1.236), 0.0075, segs=12)
        box(g, "label_white" if i % 2 else "wire_gray", (xi, 0.701, -1.252), (0.020, 0.015, 0.024), bevel=0.002)
        # Molded black rubber boot on top/rear of each injector connector receiving its twisted pair
        lathe(g, "rubber", (xi, 0.707, -1.256), (0, 1, 0),
              [(0.0, 0.0), (0.0085, 0.0), (0.0085, 0.005), (0.0058, 0.012), (0.0, 0.012)], segs=10)
        cyl(g, "tape", (xi - 0.008, 0.733, -1.255), (xi + 0.008, 0.733, -1.255), 0.0125, segs=10, cap=False)
        for j in range(2):
            a = Vector((xi - 0.003 + 0.006 * j, 0.733, -1.255))
            b = Vector((xi - 0.002 + 0.004 * j, 0.715, -1.256))
            mid = (a + b) / 2 + Vector((0.003 * (1 if j else -1), 0.004, -0.004))
            tube(g, wires[(i + j) % 5], spline([tuple(a), tuple(mid), tuple(b)], per_m=900), 0.0017, segs=6)
    # Breakout to the coil harness orange 4-pin waterproof connector: taped trunk collar -> wires -> molded rubber connector boot
    box(g, "orange", (-0.262, 0.750, -1.300), (0.030, 0.020, 0.024), bevel=0.003)
    lathe(g, "rubber", (-0.262, 0.750, -1.288), (0, 0, 1),
          [(0.0, 0.0), (0.0095, 0.0), (0.0095, 0.006), (0.0068, 0.015), (0.0, 0.015)], segs=12)
    cyl(g, "tape", (-0.256, 0.733, -1.246), (-0.256, 0.733, -1.265), 0.0132, segs=10, cap=False)
    for j, key in enumerate(("wire_white", "wire_red")):
        tube(g, key, spline([(-0.256 + 0.003 * j, 0.733, -1.255), (-0.260 + 0.002 * j, 0.744, -1.268),
                             (-0.262 + 0.002 * j, 0.750, -1.282)], per_m=700), 0.0018, segs=6)
    # Alternator: B+ cable terminated directly inside the red rubber boot, plus 2-wire plug in a molded black boot
    alt = spline([(0.262, 0.745, -1.29), (0.266, 0.785, -1.38), (0.266, 0.770, -1.50), (0.245, 0.712, -1.585), (0.200, 0.665, -1.612)], per_m=500)
    tube(g, "loom", alt, 0.0062, segs=8, uv=100.0)
    box(g, "red", (0.198, 0.662, -1.612), (0.015, 0.024, 0.020), bevel=0.004)
    # Molded black 2-pin alternator sense connector with rubber boot branching cleanly off a taped collar on the loom
    br_pt = alt[-14]
    cyl(g, "tape", (br_pt[0], br_pt[1] + 0.006, br_pt[2] + 0.006), (br_pt[0], br_pt[1] - 0.006, br_pt[2] - 0.006), 0.0085, segs=10, cap=False)
    box(g, "black_pp", (0.204, 0.660, -1.586), (0.016, 0.016, 0.018), bevel=0.0025)
    lathe(g, "rubber", (0.204, 0.668, -1.586), (0, 1, 0),
          [(0.0, 0.0), (0.0075, 0.0), (0.0075, 0.005), (0.0052, 0.011), (0.0, 0.011)], segs=10)
    for j, key in enumerate(("wire_red", "wire_yellow")):
        tube(g, key, spline([br_pt, (0.220 - 0.003 * j, 0.692, -1.586), (0.204 - 0.002 * j, 0.674, -1.586)], per_m=700), 0.0017, segs=6)
    # Throttle body sensor plug with molded rubber strain-relief boot and taped trunk collar
    box(g, "wire_gray", (0.215, 0.700, -1.112), (0.022, 0.018, 0.014), bevel=0.002)
    lathe(g, "rubber", (0.215, 0.703, -1.119), (0, 0, -1),
          [(0.0, 0.0), (0.0085, 0.0), (0.0085, 0.005), (0.0062, 0.013), (0.0, 0.013)], segs=10)
    cyl(g, "tape", (0.220, 0.733, -1.255), (0.236, 0.733, -1.255), 0.0128, segs=10, cap=False)
    tb_loom = spline([(0.228, 0.733, -1.255), (0.230, 0.732, -1.200), (0.218, 0.710, -1.142)], per_m=500)
    tube(g, "loom", tb_loom, 0.0046, segs=8, uv=100.0)
    for j, key in enumerate(("wire_blue", "wire_green", "wire_brown")):
        tube(g, key, spline([(0.216 + 0.002 * j, 0.710, -1.142), (0.215 + 0.0015 * j, 0.705, -1.124)], per_m=800), 0.0015, segs=6)
    # Coolant temperature sensor in the outlet neck: split-loom sleeve from trunk collar cleanly into molded rubber plug boot
    lathe(g, "brass", (-0.312, 0.650, -1.49), (0, 1, 0), [(0.0, 0.0), (0.009, 0.0), (0.009, 0.008), (0.006, 0.010), (0.006, 0.016), (0.0, 0.016)], segs=6)
    box(g, "label_white", (-0.312, 0.673, -1.49), (0.018, 0.015, 0.020), bevel=0.002)
    lathe(g, "rubber", (-0.312, 0.680, -1.49), (0, 1, 0),
          [(0.0, 0.0), (0.0085, 0.0), (0.0085, 0.006), (0.0058, 0.014), (0.0, 0.014)], segs=10)
    cts_loom = spline([(-0.300, 0.733, -1.265), (-0.298, 0.728, -1.390), (-0.306, 0.716, -1.456), (-0.312, 0.692, -1.488)], per_m=500)
    tube(g, "loom", cts_loom, 0.0044, segs=8, uv=100.0)
    cyl(g, "tape", (-0.300, 0.733, -1.258), (-0.300, 0.733, -1.274), 0.0068, segs=10, cap=False)
    for j, key in enumerate(("wire_yellow", "wire_brown")):
        tube(g, key, spline([(-0.311 - 0.002 * j, 0.694, -1.488), (-0.312 - 0.0015 * j, 0.682, -1.490)], per_m=900), 0.0015, segs=6)
    # Ground wire from the head to the firewall, with a ring terminal under a bolt
    tube(g, "batt", spline([(-0.16, 0.70, -1.27), (-0.14, 0.74, -1.12), (-0.12, 0.76, -1.00), (-0.12, 0.74, F.BAY_Z[1] - 0.008)]), 0.0032, segs=6)
    hexbolt(g, "steel", (-0.12, 0.74, F.BAY_Z[1] - 0.008), (0, 0, -1), af=0.010, h=0.006)
    # Front headlamp & horn branch from fuse box: molded rubber exit boot -> corrugated split-loom -> rubber headlamp plug boot
    lathe(g, "rubber", (-0.598, 0.652, -1.550), (0, 0, -1),
          [(0.0, 0.0), (0.015, 0.0), (0.015, 0.006), (0.0095, 0.018), (0.0, 0.018)], segs=12)
    hl_loom = spline([(-0.598, 0.652, -1.564), (-0.618, 0.664, -1.655), (-0.612, 0.666, -1.780),
                      (-0.585, 0.658, -1.890), (-0.530, 0.642, -1.922)], per_m=400)
    tube(g, "loom", hl_loom, 0.0056, segs=8, uv=100.0)
    cyl(g, "tape", (-0.536, 0.644, -1.920), (-0.524, 0.640, -1.924), 0.0072, segs=10, cap=False)
    box(g, "label_white", (-0.494, 0.628, -1.936), (0.024, 0.020, 0.018), bevel=0.0025)
    lathe(g, "rubber", (-0.506, 0.630, -1.934), (-1, 0.25, 0.15),
          [(0.0, 0.0), (0.0095, 0.0), (0.0095, 0.006), (0.0065, 0.016), (0.0, 0.016)], segs=12)
    for j, key in enumerate(("wire_red", "wire_blue", "wire_white")):
        tube(g, key, spline([(-0.530, 0.642 + 0.002 * (j - 1), -1.922), (-0.514, 0.633 + 0.002 * (j - 1), -1.932)], per_m=800), 0.0017, segs=6)
    return g.done("car_engine_harness", parent)


def vc_top():
    return 0.785


# ---------------------------------------------------------------------------
# Baked grime: ambient occlusion plus where dirt really collects, in vertex colors
# ---------------------------------------------------------------------------
def _noise3(p, f):
    x, y, z = p[:, 0] * f, p[:, 1] * f, p[:, 2] * f
    n = (np.sin(x * 1.7 + y * 3.1) * np.sin(z * 2.3 - x * 1.3) + np.sin(y * 2.9 + z * 1.1) * np.sin(x * 3.7 + 0.5)
         + 0.5 * np.sin(x * 6.1 + z * 5.3) * np.sin(y * 7.7))
    return np.clip(0.5 + n * 0.25, 0, 1)


def bake_vertex_colors(root, max_dist=0.14):
    """Ray-traced ambient occlusion against every mesh in the scene (the car body included), then oil, dust and
    road grime by location. Written to each bay mesh's 'Col' corner attribute, which its materials multiply.
    Dark materials carry headroom in their albedo, so a vertex color above 1 / headroom lightens them (dust)."""
    from mathutils.bvhtree import BVHTree

    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, off = [], [], 0
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        me.calc_loop_triangles()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world)
        co = co @ M[:3, :3].T + M[:3, 3]
        t = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", t)
        verts.append(co)
        tris.append(t.reshape(-1, 3) + off)
        off += len(co)
        eo.to_mesh_clear()
    tree = BVHTree.FromPolygons(np.concatenate(verts).tolist(), np.concatenate(tris).tolist(), all_triangles=True)
    # 40 directions on a sphere (Fibonacci), Blender world coords
    k = np.arange(40) + 0.5
    phi = np.arccos(1 - 2 * k / 40)
    th = math.pi * (1 + 5 ** 0.5) * k
    dirs = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], -1)
    dvec = [Vector(d) for d in dirs]
    inv_root = np.array(root.matrix_world.inverted())
    pul = np.array([(BELT_X, y, z, r) for z, y, r in PULLEYS.values()])
    nverts = 0
    for o in [c for c in root.children_recursive if c.type == "MESH"]:
        me = o.data
        n = len(me.vertices)
        nverts += n
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        nr = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("normal", nr)
        M = np.array(o.matrix_world)
        cw = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        nw = nr.reshape(-1, 3) @ np.linalg.inv(M[:3, :3])
        nw /= np.maximum(np.linalg.norm(nw, axis=1, keepdims=True), 1e-9)
        cos = nw @ dirs.T
        ao = np.ones(n, np.float32)
        for i in range(n):
            p = Vector(cw[i]) + Vector(nw[i]) * 0.0012
            acc = tot = 0.0
            row = cos[i]
            for j in range(40):
                c = row[j]
                if c < 0.12:
                    continue
                tot += c
                hit = tree.ray_cast(p, dvec[j], max_dist)
                if hit[0] is not None:
                    acc += c * (1.0 - hit[3] / max_dist) ** 0.7
            if tot > 0:
                ao[i] = 1.0 - acc / tot
        # car-local glTF positions and normals
        loc = cw @ inv_root[:3, :3].T + inv_root[:3, 3]
        P = np.stack([loc[:, 0], loc[:, 2], -loc[:, 1]], -1)
        Nl = nw @ inv_root[:3, :3].T
        N = np.stack([Nl[:, 0], Nl[:, 2], -Nl[:, 1]], -1)
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        n1, n2 = _noise3(P, 18.0), _noise3(P + 3.1, 60.0)
        shade = 0.22 + 0.78 * np.clip(ao, 0, 1) ** 1.5
        # Keep sculpted under-car cast aluminum (oil pan ribs, drain plug, exhaust bend) readable under concrete floor bounce
        if o.name == "car_oil_pan":
            shade = np.maximum(shade, 0.52)
        # oil film: lower block, pan and transaxle; around the filler cap; a gasket seep under the valve cover
        lower = ((x > -0.64) & (x < 0.30) & (y > 0.18) & (y < 0.52) & (z > -1.58) & (z < -1.16)).astype(np.float32)
        oil = lower * (0.35 + 0.45 * n1) * np.clip((0.52 - y) / 0.2, 0.3, 1.0)
        # Localized oil-seep weathering around the oil pan drain plug boss and trailing along rear cooling fin valleys
        if o.name == "car_oil_pan":
            d_plug = np.hypot(x + 0.155, (z + 1.532) * 0.75)
            plug_seep = np.clip(1.0 - (d_plug - 0.024) / 0.095, 0, 1) * (y < 0.195) * (0.55 + 0.35 * n2)
            fin_groove = np.clip((y - 0.134) / 0.012, 0, 1) * (y < 0.155) * (0.20 + 0.25 * n1)
            oil = np.maximum(plug_seep, fin_groove)
        d_cap = np.hypot(x - 0.13, z + 1.315)
        oil = np.maximum(oil, np.clip(1.0 - (d_cap - 0.032) / 0.058, 0, 1) * (y > 0.70) * (0.62 + 0.35 * n2))
        # Darkened oil-film patina rings around each valve cover perimeter fastener boss, PCV grommet, and coil base
        vc_bosses = (
            [(bx, -1.523) for bx in (-0.24, -0.08, 0.08, 0.23)]
            + [(bx, -1.287) for bx in (-0.24, -0.08, 0.08, 0.23)]
            + [(-0.27, -1.405), (0.25, -1.405), (-0.16, -1.300)]
        )
        vc_band = (y > 0.700) & (y < 0.795)
        for bx, bz in vc_bosses:
            db = np.hypot(x - bx, z - bz)
            boss_halo = np.clip(1.0 - (db - 0.011) / 0.026, 0, 1) * vc_band * (0.48 + 0.42 * n2)
            oil = np.maximum(oil, boss_halo)
        # Subtle recessed grime/oil-haze contrast inside the valve cover cast badge pocket (leaving raised letters crisp)
        in_plaque = (x > -0.228) & (x < 0.208) & (z > -1.486) & (z < -1.442) & (y > 0.783) & (y < 0.7875)
        oil = np.maximum(oil, in_plaque.astype(np.float32) * (0.26 + 0.18 * n2))
        seep = (x > -0.29) & (x < 0.27) & (z > -1.545) & (z < -1.265) & (y > 0.69) & (y < 0.735)
        oil = np.maximum(oil, seep * (0.34 + 0.50 * n2) * (n1 > 0.32))
        # belt dust: black rubber dust around the pulleys and on the apron beside them
        bd = np.zeros(n, np.float32)
        for px, py, pz, pr in pul:
            dd = np.hypot(y - py, z - pz)
            bd = np.maximum(bd, np.clip(1.0 - (dd - pr) / 0.07, 0, 1) * np.clip(1.0 - np.abs(x - px) / 0.12, 0, 1))
        bd = np.maximum(bd, (x > 0.50) * np.clip(1.0 - np.hypot(y - 0.50, z + 1.42) / 0.25, 0, 1) * 0.6)
        # road grime low down, and the dark gap between the radiator and the fan
        road = np.clip((0.34 - y) / 0.14, 0, 1) * (0.5 + 0.5 * n1)
        if o.name == "car_oil_pan":
            road *= 0.28
        gap = ((z > -1.88) & (z < -1.74) & (y < 0.66)).astype(np.float32) * 0.5
        # dust on surfaces that face up, more where sheltered from hands (the far corners) and less on the valve
        up = np.clip((N[:, 1] - 0.45) / 0.45, 0, 1)
        dust = up * (0.35 + 0.65 * n1) * (0.55 + 0.45 * n2)
        dust *= np.clip(1.0 - np.hypot(x - VALVE_C[0], z - VALVE_C[2]) / 0.10, 0, 1) * -0.6 + 1.0
        dark = np.clip(1.0 - 0.62 * oil - 0.45 * bd - 0.35 * road - gap, 0.12, 1.0) * shade
        # per corner: material headroom decides how dust shows
        nl = len(me.loops)
        lv = np.empty(nl, np.int32)
        me.loops.foreach_get("vertex_index", lv)
        ls = np.empty(len(me.polygons), np.int32)
        lt = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", ls)
        me.polygons.foreach_get("loop_total", lt)
        pm = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", pm)
        head = np.array([HEADROOM.get(s.material.name if s.material else "", 1.0) for s in o.material_slots] or [1.0], np.float32)
        lh = np.repeat(head[np.clip(pm, 0, len(head) - 1)], lt)
        d = dust[lv]
        base = dark[lv] / lh
        lift = np.where(lh > 1.5, 0.75 * (1.0 - dark[lv] * 0.3), 0.0)          # dust on dark parts
        dim = np.where(lh > 1.5, 1.0, 0.86)                                        # dust on light parts dulls them
        tint = np.array([1.0, 0.93, 0.80], np.float32)
        rgb = (base * (1 - d * (1 - dim)))[:, None] + (d * lift)[:, None] * tint[None, :] * shade[lv][:, None]
        rgb *= (1 - 0.25 * d)[:, None] * 1.0 + (0.25 * d)[:, None] * tint[None, :]
        attr = me.color_attributes.get("Col") or me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        rgba = np.ones((nl, 4), np.float32)
        rgba[:, :3] = np.clip(rgb, 0, 1)
        attr.data.foreach_set("color", rgba.ravel())
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = list(me.color_attributes).index(attr)
    print(f"[engine] baked vertex colors on {nverts} vertices")


def build_prop_pivot(mats, parent):
    """Pivot clip where the hood's prop rod hinges on the radiator support tie bar."""
    g = Group(mats)
    x, y, z = F.PROP_ROD_BASE
    box(g, "black_pp", (0, -0.004, 0), (0.03, 0.008, 0.026), bevel=0.002)
    box(g, "steel", (0, -0.0095, 0.002), (0.040, 0.003, 0.040), bevel=0.001)  # stamped plate bolted to the tie bar
    for s in (-1, 1):
        cyl(g, "steel", (s * 0.014, -0.008, 0.014), (s * 0.014, -0.0045, 0.014), 0.0045, segs=6)
    for s in (-1, 1):
        box(g, "black_pp", (s * 0.009, 0.008, 0), (0.004, 0.018, 0.02), bevel=0.0015)
    cyl(g, "steel", (-0.012, 0.010, 0), (0.012, 0.010, 0), 0.0028, segs=10)
    return g.done("hood_prop_rod_pivot", parent, loc=(x, y, z))


def build_engine_bay(parent):
    mats = build_materials()
    root = gw.empty("car_engine_bay", (0, 0, 0), parent)
    build_structure(mats, root)
    build_engine(mats, root)
    for name, (z, y, r) in PULLEYS.items():
        _pulley(mats, root, name, z, y, r)
    build_belt(mats, root)
    build_radiator(mats, root)
    build_cooling_hoses(mats, root)
    build_reservoir(mats, root)
    build_stock_valve(mats, root)
    build_battery(mats, root)
    build_misc(mats, root)
    build_prop_pivot(mats, root)
    build_harness(mats, root)
    build_labels(mats, root)
    missing = [n for n in ENGINE_NODES if n not in bpy.data.objects]
    assert not missing, f"missing engine nodes: {missing}"
    if os.environ.get("EPIPHANY_ENGINE_BAKE", "1") == "1":
        bake_vertex_colors(root)


# ---------------------------------------------------------------------------
# Standalone preview
# ---------------------------------------------------------------------------
def _stand_ins():
    gray = gw.pbr_material("_standin", base=(0.30, 0.32, 0.35), roughness=0.4, metallic=0.3)
    floor = gw.pbr_material("_floor", base=(0.35, 0.34, 0.32), roughness=0.8)
    bm = gw.new_bm()
    for s in (-1, 1):  # fender tops
        gw.bm_box(bm, (s * 0.76, 0.60, -1.50), (0.20, 0.26, 1.10), mat=0, bevel=0.03)
    gw.bm_box(bm, (0, 0.40, -2.14), (1.66, 0.34, 0.20), mat=0, bevel=0.05)          # bumper and grille
    gw.bm_box(bm, (0, 0.90, -0.80), (1.40, 0.06, 0.30), mat=0)                       # cowl / windshield base
    hz, hy = F.HOOD_HINGE
    a = math.radians(F.HOOD_OPEN_DEG)
    L = hz - F.HOOD_FRONT[0]
    c = (0, hy + math.sin(a) * L / 2, hz - math.cos(a) * L / 2)
    rot = Matrix.Rotation(-a, 3, "X")
    gw.bm_box(bm, c, (1.36, 0.012, L), mat=0, rot=rot)
    gw.bm_box(bm, (0, -0.005, -1.0), (6.0, 0.01, 6.0), mat=1)
    gw.obj_from_bm("_standins", bm, [gray, floor])


if __name__ == "__main__":
    gw.reset_scene()
    _stand_ins()                       # first, so the bake sees the fenders and hood as occluders
    root = gw.empty("_car_root")
    build_engine_bay(root)
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("_") for p in o.data.polygons)
    print(f"[engine] triangles {tris}")
    lights = [((0.4, 2.5, -1.0), 700, (1.0, 0.95, 0.86), 0.4), ((-1.4, 1.8, -2.6), 220, (1.0, 0.96, 0.9), 0.5)]
    views = {
        "bay": ((-0.9, 1.6, -2.7), (0.0, 0.55, -1.45), 24),
        "valve": ((-0.75, 1.05, -2.05), (-0.43, 0.72, -1.60), 40),
        "drive": ((0.95, 1.15, -2.15), (0.37, 0.52, -1.42), 30),
        "labels": ((-0.15, 1.20, -2.30), (-0.25, 0.62, -1.80), 30),
        "battery": ((-0.49, 0.86, -1.98), (-0.49, 0.565, -1.75), 40),
        "tiebar": ((0.0, 0.92, -2.12), (0.0, 0.70, -1.915), 40),
    }
    only = os.environ.get("EPIPHANY_VIEWS")
    for name, (cam, look, lens) in views.items():
        if only and name not in only.split(","):
            continue
        gw.preview_render(f"/tmp/claude-1000/car_engine_{name}.png", cam, look, lights, lens=lens, size=(960, 640), samples=28)
