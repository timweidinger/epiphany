"""
Bakes the garage room's lightmaps (night and dawn) for garage_shell.glb in Cycles.

What a lightmap texel holds: the irradiance (three.js units) that the raster renderer cannot compute itself,
so raster plus lightmap matches the path tracer:
  - all bounce light, from every source;
  - direct light from emissive meshes (shop tubes, lamp bulb) and from the environment through the window
    and door openings.
Direct light from the punctual lights (spots, points, suns) is left out, because raster computes it in real time.
Per state this is two Cycles DIFFUSE bakes subtracted: (everything) - (direct light of the punctual lights only).

Unit conversion, calibrated in Cycles: a DIFFUSE light bake (color pass off) returns irradiance / pi; a three.js
point or spot light of intensity I is a Blender light of 4 * pi * I watts; a three.js directional light of
intensity I is a sun of strength I; environmentIntensity is the world strength on the same HDR.

The scene is the game's: garage.glb with garage_world.js LAYOUT applied (moves and removals, and the nodes the
world GLBs replace deleted), garage_shell.glb and garage_car.glb. The lights come from the running page
(tools/proofs/dump_lights.mjs), so they sit exactly where the game has them.

Inputs (environment variables):
  LAYOUT_JSON  from: node tools/blender/shell_lightmap_layout.mjs <file>
  FIXTURES_JSON  from: node tools/blender/shell_lightmap_fixtures.mjs <file> (the canonical light list in
               garage_lighting.js; preferred). Tubes become area lights of flux lumens * K, the sun a sun of
               strength lux * K, the environment the world; entries with baked: false (the desk lamp) are skipped,
               and every mesh's emission is off so a visible tube is not counted as a second light.
  LIGHTS_JSON  instead of FIXTURES_JSON: from node tools/proofs/dump_lights.mjs <dist> <file> (the running
               page's lights, before the canonical list existed)
  STATES       comma list, default "night,dawn"
  LM_RES       atlas size, default 1024
  SAMPLES      Cycles samples per bake, default 256
  LOCAL_UV=1   when garage_shell.glb has no second UV set yet, smart-project one across the lightmapped meshes
               (local testing only: the runtime reads the second UV set from garage_shell.glb itself)
  TARGET=props bake garage.glb's static props (on garage.py's UVMap_GI) instead of the shell
Outputs: assets/garage_shell_lightmap_<state>.webp and assets/garage_shell_lightmap.json
         (TARGET=props: assets/garage_props_lightmap_<state>.webp and assets/garage_props_lightmap.json).

Usage:
  node tools/blender/shell_lightmap_layout.mjs /tmp/layout.json
  node tools/proofs/dump_lights.mjs dist /tmp/lights.json
  LAYOUT_JSON=/tmp/layout.json LIGHTS_JSON=/tmp/lights.json blender --background --python tools/blender/shell_lightmap.py
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS = os.path.join(ROOT, "assets")
HDR = os.path.join(ASSETS, "ibl", "ibl_garage_night.hdr")
LM_RES = int(os.environ.get("LM_RES", "1024"))
SAMPLES = int(os.environ.get("SAMPLES", "256"))
STATES = os.environ.get("STATES", "night,dawn").split(",")

# Shell meshes that get a lightmap. Emitters, glass, the outdoor backdrop and driveway, the exterior wall
# backings, thin hardware and the stain decal do not.
LIGHTMAPPED = [
    "garage_floor", "garage_wall_back", "garage_wall_front", "garage_wall_left", "garage_wall_right",
    "garage_ceiling_sheathing", "garage_ceiling_joists", "garage_ceiling_paint_runs", "garage_door_panel_0", "garage_door_panel_1",
    "garage_door_panel_2", "garage_door_panel_3", "garage_door_tracks", "garage_breaker_panel",
    "garage_window", "prop_house_door",
]
# Hidden during the bake so light passes through, as transmission does in the path tracer
SEE_THROUGH = ("glass", "lens", "coolant")

# Alpha decals mapped onto the surface under them by its own lightmap UVs: hidden in the bake, lightmapped at runtime
DECALS = ("garage_floor_stains", "garage_ceiling_water_stain")
# TARGET=props bakes garage.glb's static props instead, on the second UV set garage.py packs for them (its old
# Cycles GI atlas), in the same scene and from the same canonical lights, so props and room agree
TARGET = os.environ.get("TARGET", "shell")
PROPS = ["workbench", "prop_dyno_rig", "prop_dyno_gauge", "bench_vise", "bench_calipers", "assembly_mat", "bench_tools",
         "red_tool_chest", "metal_shelving_bay", "metal_shelving", "pegboard_panel", "pegboard_tools", "prop_ship_box"]
OUT_STEM = "garage_props_lightmap" if TARGET == "props" else "garage_shell_lightmap"
GLTF_TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def g2b(p):
    return Vector((p[0], -p[2], p[1]))


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


def delete_tree(obj):
    for o in [obj] + list(obj.children_recursive):
        bpy.data.objects.remove(o, do_unlink=True)


def build_scene(layout):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # garage.glb first, so its node names keep no ".001" suffix when the world GLBs bring the same names
    garage = import_glb(os.path.join(ASSETS, "garage.glb"))
    by_name = {o.name: o for o in garage}
    for name in layout["supersedes"] + layout["removed"]:
        if name in by_name and by_name[name].name in bpy.data.objects:
            delete_tree(by_name[name])
    for move in layout["moves"]:
        m = Matrix([layout_row(move["matrix"], r) for r in range(4)])
        m_b = GLTF_TO_BLENDER @ m @ GLTF_TO_BLENDER.inverted()
        for name in move["nodes"]:
            o = bpy.data.objects.get(name)
            if o is not None:
                o.matrix_world = m_b @ o.matrix_world
    shell = import_glb(os.path.join(ASSETS, "garage_shell.glb"))
    import_glb(os.path.join(ASSETS, "garage_car.glb"))
    for o in bpy.data.objects:
        if o.type == "MESH" and any(k in " ".join(s.material.name.lower() for s in o.material_slots if s.material) for k in SEE_THROUGH):
            o.hide_render = True
    for o in shell:
        if o.name.split(".")[0] in DECALS:
            o.hide_render = True  # a decal a millimeter off its surface would shade the texels it shares
    if TARGET == "props":
        props = [o for o in bpy.data.objects if o.type == "MESH" and o.name in PROPS and len(o.data.uv_layers) >= 2]
        # garage.py's AO passes leave some live props render-disabled in the source scene; they ship visible
        for o in props: o.hide_render = False
        return props
    targets = [o for o in shell if o.type == "MESH" and o.name.split(".")[0] in LIGHTMAPPED]
    return targets


def layout_row(col_major, r):
    return [col_major[c * 4 + r] for c in range(4)]


def ensure_gi_uv(targets):
    missing = [o for o in targets if len(o.data.uv_layers) < 2]
    if missing and os.environ.get("LOCAL_UV") != "1":
        raise SystemExit("[shell_lm] no second UV set on: " + ", ".join(o.name for o in missing) + " (set LOCAL_UV=1 for a local test)")
    for o in targets:
        if len(o.data.uv_layers) < 2:
            o.data.uv_layers.new(name="UVMap_GI")
        o.data.uv_layers[0].name = "UVMap"
        o.data.uv_layers[1].name = "UVMap_GI"
        o.data.uv_layers.active = o.data.uv_layers[1]
    if missing:
        local_gi_uv(targets)


def local_gi_uv(targets):
    """Local-test stand-in for the export's second UV set. Planar surfaces (walls, floor, ceiling, door panels)
    are projected along their thin axis at true scale, with faces turned away from the room collapsed to a corner;
    everything else is smart-projected into its own square sized by its surface area. Each object is then one rigid
    rectangle, shelf-packed into the atlas at one texel density, so no surface is split into scattered pieces."""
    # Straight on the mesh arrays (no bmesh round trip, which drops the imported custom split normals)
    room_center = np.array([0.0, 0.0, 1.4])
    rects = []  # (object, width_m, height_m, kind)
    smart = []
    planar_axes = {}
    for o in targets:
        me = o.data
        mw = np.array(o.matrix_world)
        co = np.empty(len(me.vertices) * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        lo, hi = co.min(0), co.max(0)
        size = hi - lo
        thin = int(np.argmin(size))
        if size[thin] > 0.025 * size.max():
            area = sum(p.area for p in me.polygons) * float(np.abs(np.linalg.det(mw[:3, :3]))) ** (2.0 / 3.0)
            side = math.sqrt(area * 1.7)
            rects.append((o, side, side, "smart"))
            smart.append(o)
            continue
        a, b = [i for i in range(3) if i != thin]
        pn = np.empty(len(me.polygons) * 3, dtype=np.float64)
        me.polygons.foreach_get("normal", pn)
        pc = np.empty(len(me.polygons) * 3, dtype=np.float64)
        me.polygons.foreach_get("center", pc)
        pn = pn.reshape(-1, 3) @ np.linalg.inv(mw[:3, :3])
        pn /= np.maximum(np.linalg.norm(pn, axis=1, keepdims=True), 1e-12)
        pc = pc.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        to_c = room_center - pc
        to_c /= np.maximum(np.linalg.norm(to_c, axis=1, keepdims=True), 1e-12)
        inward = (pn * to_c).sum(1) > 0.2
        lv = np.empty(len(me.loops), dtype=np.int64)
        me.loops.foreach_get("vertex_index", lv)
        lp = np.empty(len(me.polygons), dtype=np.int64)
        me.polygons.foreach_get("loop_start", lp)
        ln = np.empty(len(me.polygons), dtype=np.int64)
        me.polygons.foreach_get("loop_total", ln)
        loop_inward = np.repeat(inward, ln)
        uv = np.stack([co[lv, a] - lo[a], co[lv, b] - lo[b]], axis=1)
        uv[~loop_inward] = 0.0
        me.uv_layers["UVMap_GI"].data.foreach_set("uv", uv.astype(np.float32).ravel())
        rects.append((o, float(size[a]), float(size[b]), "planar"))
        planar_axes[o.name] = (a, b, float(lo[a]), float(lo[b]))
    if smart:
        bpy.ops.object.select_all(action="DESELECT")
        for o in smart:
            o.select_set(True)
        bpy.context.view_layer.objects.active = smart[0]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.006, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
    # Shelf packing: tallest first, rows left to right; find the largest scale that fits in the unit square
    pad = 0.004
    order = sorted(rects, key=lambda r: -r[2])

    def place(scale):
        x = y = row_h = 0.0
        spots = []
        for o, w, h, kind in order:
            ws, hs = w * scale, h * scale
            if x + ws > 1.0:
                x, y, row_h = 0.0, y + row_h + pad, 0.0
            spots.append((o, x, y, ws, hs, kind, w, h))
            x += ws + pad
            row_h = max(row_h, hs)
        return spots if y + row_h <= 1.0 else None

    lo_s, hi_s = 0.001, 1.0
    for _ in range(40):
        mid = 0.5 * (lo_s + hi_s)
        if place(mid):
            lo_s = mid
        else:
            hi_s = mid
    local = []
    for o, x, y, ws, hs, kind, w, h in place(lo_s):
        if kind == "planar":
            a, b, la, lb = planar_axes[o.name]
            local.append({"mesh": o.name.split(".")[0], "axes": [a, b], "lo": [la, lb], "origin": [x, y], "scale": lo_s})
        print(f"[shell_lm]   {o.name:28s} {kind:6s} u {x:.3f}-{x + ws:.3f} v {y:.3f}-{y + hs:.3f} ({w:.2f} x {h:.2f} m)")
        layer = o.data.uv_layers["UVMap_GI"].data
        uvs = np.empty(len(layer) * 2, dtype=np.float32)
        layer.foreach_get("uv", uvs)
        uvs = uvs.reshape(-1, 2)
        if kind == "planar":
            uvs[:, 0] = x + uvs[:, 0] * lo_s
            uvs[:, 1] = y + uvs[:, 1] * lo_s
        else:
            uvs[:, 0] = x + uvs[:, 0] * ws
            uvs[:, 1] = y + uvs[:, 1] * hs
        layer.foreach_set("uv", uvs.ravel())
    if os.environ.get("LOCAL_UV_JSON"):
        # For the local runtime test only: the planar projections, in Blender axes (x, y, z up), so a proof harness
        # can rebuild the same second UV set on the shell meshes in the page
        with open(os.environ["LOCAL_UV_JSON"], "w") as f:
            json.dump({"roomCenter": [0.0, 0.0, 1.4], "inwardDot": 0.2, "planar": local}, f, indent=1)
    print(f"[shell_lm] LOCAL_UV: {len(rects) - len(smart)} planar and {len(smart)} smart-projected rectangles, "
          f"{1.0 / lo_s * LM_RES ** -1 * 100:.1f} cm per texel")


def bake_setup(targets):
    """One shared atlas image; every material on the lightmapped meshes gets a copy whose active node is that
    image, so a single bake of all the selected meshes fills the atlas (no joined proxy: joining the shell's
    meshes left the floor and walls unbaked)."""
    img = bpy.data.images.new("_shell_lm", LM_RES, LM_RES, alpha=False, float_buffer=True)
    copies = {}
    for o in targets:
        o.data.uv_layers.active = o.data.uv_layers["UVMap_GI"]
        for slot in o.material_slots:
            mat = slot.material
            if mat is None:
                continue
            if mat.name not in copies:
                m = mat.copy()
                m.use_nodes = True
                tn = m.node_tree.nodes.new("ShaderNodeTexImage")
                tn.image = img
                m.node_tree.nodes.active = tn
                copies[mat.name] = m
            slot.material = copies[mat.name]
    return img


def set_world(strength):
    w = bpy.data.worlds.new("_shell_lm_world")
    w.use_nodes = True
    nt = w.node_tree
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(HDR)
    nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    nt.nodes["Background"].inputs["Strength"].default_value = strength
    bpy.context.scene.world = w


def add_lights(state):
    made = []
    for L in state["lights"]:
        t = L["type"]
        if t not in ("PointLight", "SpotLight", "DirectionalLight"):
            continue  # the hemisphere light is a raster stand-in for exactly what this bake adds
        color = L["color"]
        if t == "DirectionalLight":
            data = bpy.data.lights.new(L["name"], "SUN")
            data.energy = L["intensity"]
            data.angle = math.radians(0.53)
        else:
            data = bpy.data.lights.new(L["name"], "SPOT" if t == "SpotLight" else "POINT")
            data.energy = 4.0 * math.pi * L["intensity"]
            data.shadow_soft_size = 0.03
            if t == "SpotLight":
                data.spot_size = min(math.pi, 2.0 * L["angle"])
                data.spot_blend = L.get("penumbra", 0.0)
        data.color = color
        o = bpy.data.objects.new("_lm_" + L["name"], data)
        bpy.context.scene.collection.objects.link(o)
        o.location = g2b(L["pos"])
        if "target" in L:
            d = g2b(L["target"]) - g2b(L["pos"])
            if d.length > 1e-6:
                o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        made.append(o)
    return made


def fixture_state(fixtures, st):
    """The canonical list's entries for one state, the state's settings, and K (scene units per lumen)."""
    entries = fixtures.get("list") or fixtures.get("fixtures") or fixtures.get(st) or []
    entries = [f for f in entries if st in f.get("states", [st]) and f.get("baked", True)]
    settings = dict((fixtures.get("states") or {}).get(st, {}))
    env = fixtures.get("environmentIntensity")
    if isinstance(env, dict) and st in env:
        settings["environmentIntensity"] = env[st]
    return entries, settings, float(fixtures["K"])


def _blackbody_color(data, kelvin):
    data.use_nodes = True
    nt = data.node_tree
    bb = nt.nodes.new("ShaderNodeBlackbody")
    bb.inputs["Temperature"].default_value = kelvin
    nt.links.new(bb.outputs["Color"], nt.nodes["Emission"].inputs["Color"])


def add_fixture_lights(entries, K):
    made = []
    for f in entries:
        kind = f["kind"]
        if kind == "env":
            continue
        if kind == "sun":
            data = bpy.data.lights.new(f["id"], "SUN")
            data.energy = f["lux"] * K
            data.angle = math.radians(0.53)
        elif kind == "tube":
            data = bpy.data.lights.new(f["id"], "AREA")
            data.shape = "RECTANGLE"
            data.size, data.size_y = f["size"][0], f["size"][1]
            # Cycles light power is its total flux, the same unit as 4 * pi * I; upFraction (if the list sets it)
            # is the share a bare tube sends up past its strip, as a second, upward-facing light
            data.energy = f["lumens"] * K * (1.0 - f.get("upFraction", 0.0))
        elif kind == "bulb" and "halfAngleDeg" in f:
            # A shaded bulb: the shade sends shadeEfficiency of the flux into the cone, as raster's spot has it
            # (on-axis intensity I = eff * lumens * K / (2 pi (1 - cos a)); a Cycles spot's power is 4 pi I)
            a_half = math.radians(f["halfAngleDeg"])
            inten = f.get("shadeEfficiency", 1.0) * f["lumens"] * K / (2.0 * math.pi * (1.0 - math.cos(a_half)))
            data = bpy.data.lights.new(f["id"], "SPOT")
            data.energy = 4.0 * math.pi * inten
            data.spot_size = 2.0 * a_half
            data.spot_blend = 0.15
            data.shadow_soft_size = f.get("radius", 0.03)
        elif kind == "bulb":
            data = bpy.data.lights.new(f["id"], "POINT")
            data.energy = f["lumens"] * K
            data.shadow_soft_size = f.get("radius", 0.03)
        else:
            raise ValueError(f"unknown fixture kind {kind}")
        if "color" in f:
            data.color = f["color"]
        elif "kelvin" in f:
            _blackbody_color(data, f["kelvin"])
        o = bpy.data.objects.new("_lm_" + f["id"], data)
        bpy.context.scene.collection.objects.link(o)
        if "position" in f:
            o.location = g2b(f["position"])
        aim = g2b(f.get("aim", [0, -1, 0]))
        if kind == "tube":
            z = (-aim).normalized()  # an area light emits along its local -Z
            x = g2b(f.get("axis", [1, 0, 0]))
            x = (x - z * x.dot(z)).normalized()
            y = z.cross(x)
            o.matrix_world = Matrix.Translation(o.location) @ Matrix((x, y, z)).transposed().to_4x4()
        elif aim.length > 1e-6:
            o.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()
        made.append(o)
        if kind == "tube" and f.get("upFraction", 0.0) > 0.0:
            up = bpy.data.lights.new(f["id"] + "_up", "AREA")
            up.shape, up.size, up.size_y = "RECTANGLE", data.size, data.size_y
            up.energy = f["lumens"] * K * f["upFraction"]
            up.color = data.color
            ou = bpy.data.objects.new("_lm_" + f["id"] + "_up", up)
            bpy.context.scene.collection.objects.link(ou)
            # 5 cm above the strip, facing up, as the path tracer has it
            ou.matrix_world = Matrix.Translation(Vector((0.0, 0.0, 0.05))) @ o.matrix_world @ Matrix.Rotation(math.pi, 4, "X")
            ou["lightmap_only"] = True  # raster has no upward light, so its direct term stays in the lightmap
            made.append(ou)
    return made


_GLB_EMISSION = {}


def set_emission(state, on):
    # On: emissive meshes as the game shows them (the strength can be set at run time, not in the GLB); other
    # materials keep their GLB emission. Off: every material's emission is zero, for the punctual-only bake.
    wanted = {e["material"]: e for e in state["emissive"] if e["material"]}
    for mat in bpy.data.materials:
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.use_nodes else None
        if bsdf is None:
            continue
        strength = bsdf.inputs["Emission Strength"]
        _GLB_EMISSION.setdefault(mat.name, strength.default_value)
        e = wanted.get(mat.name)
        if not on:
            strength.default_value = 0.0
        elif e:
            strength.default_value = e["emissiveIntensity"]
            if not bsdf.inputs["Emission Color"].is_linked:
                bsdf.inputs["Emission Color"].default_value = (*e["emissive"], 1.0)
        else:
            strength.default_value = _GLB_EMISSION[mat.name]


def run_bake(targets, img, direct, indirect):
    sc = bpy.context.scene
    sc.render.bake.use_pass_direct = direct
    sc.render.bake.use_pass_indirect = indirect
    sc.render.bake.use_pass_color = False
    sc.render.bake.target = "IMAGE_TEXTURES"
    sc.render.bake.use_clear = True
    sc.render.bake.margin = 8
    bpy.ops.object.select_all(action="DESELECT")
    for o in targets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = targets[0]
    bpy.ops.object.bake(type="DIFFUSE")
    a = np.empty(LM_RES * LM_RES * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape((LM_RES, LM_RES, 4))[:, :, :3].copy()


def denoise(rgb, mask, sigma=1.6):
    """Cycles denoises renders, not bakes. Bounce light is smooth, so a Gaussian blur that only averages texels
    inside the baked islands (normalized by the coverage mask) removes the sample noise without bleeding the
    empty atlas space into the edges."""
    r = int(math.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2).astype(np.float32)
    k /= k.sum()

    def blur(a):
        a = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, a)
        return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, a)
    # 3x3 median inside the islands first, so isolated hot texels do not blur into blotches
    padded = np.pad(rgb, ((1, 1), (1, 1), (0, 0)), mode="edge")
    stack = np.stack([padded[1 + dy:1 + dy + rgb.shape[0], 1 + dx:1 + dx + rgb.shape[1]] for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    rgb = np.where(mask[:, :, None] > 0, np.median(stack, axis=0), rgb)
    w = blur(mask)
    out = np.stack([blur(rgb[:, :, c] * mask) for c in range(3)], axis=-1) / np.maximum(w, 1e-6)[:, :, None]
    return out * mask[:, :, None]


def save_webp(rgb_lin, scale, path):
    enc = np.clip(rgb_lin / scale, 0.0, 1.0)
    srgb = np.where(enc <= 0.0031308, enc * 12.92, 1.055 * np.power(enc, 1.0 / 2.4) - 0.055)
    out = bpy.data.images.new("_shell_lm_out", LM_RES, LM_RES, alpha=False)
    out.colorspace_settings.name = "Non-Color"
    px = np.ones((LM_RES, LM_RES, 4), dtype=np.float32)
    px[:, :, :3] = srgb
    out.pixels.foreach_set(px.ravel())
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "WEBP"
    sc.render.image_settings.quality = 90
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    out.save_render(path, scene=sc)
    bpy.data.images.remove(out)


def main():
    layout = json.load(open(os.environ["LAYOUT_JSON"]))
    fixtures = json.load(open(os.environ["FIXTURES_JSON"])) if os.environ.get("FIXTURES_JSON") else None
    lights = None if fixtures else json.load(open(os.environ["LIGHTS_JSON"]))
    targets = build_scene(layout)
    ensure_gi_uv(targets)
    names = sorted({o.name.split(".")[0] for o in targets})
    img = bake_setup(targets)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 2
    # Caustic paths off the metal props only add fireflies; diffuse bounce light does not need them
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 1.0
    # The stain decal reads the floor's texels through its own copy of the floor's second UV set
    manifest = {"uvSet": 1, "encoding": "sRGB of irradiance / intensity", "meshes": names + ([] if TARGET == "props" else list(DECALS)), "states": {}}
    for st in STATES:
        if fixtures:
            entries, settings, K = fixture_state(fixtures, st)
            state = {"emissive": []}
            set_world(settings.get("environmentIntensity", 0.0))
            lamps = add_fixture_lights(entries, K)
            set_emission(state, False)
        else:
            state = lights[st]
            set_world(state["environmentIntensity"])
            lamps = add_lights(state)
            set_emission(state, True)
        # Lightmap = everything raster does not draw = indirect light from every source + direct light from the
        # world, emission and the lightmap-only (upward) lights. Baked as two passes and added; subtracting a
        # raster-direct bake from a full bake gives the same number but carries both bakes' noise into the small
        # difference, which read as grain on directly lit surfaces like the bench top
        print(f"[shell_lm] {st}: indirect bake ({len(lamps)} lights, {SAMPLES} spp, {LM_RES}px)")
        indirect = run_bake(targets, img, False, True)
        for o in lamps:
            if not o.get("lightmap_only"):
                o.hide_render = True
        print(f"[shell_lm] {st}: direct bake of non-raster sources")
        direct_rest = run_bake(targets, img, True, False)
        covered = ((indirect + direct_rest).sum(-1) > 0.0).astype(np.float32)
        irr = denoise((indirect + direct_rest) * math.pi, covered)
        scale = float(max(np.percentile(irr, 99.7), 1e-4))
        path = os.path.join(ASSETS, f"{OUT_STEM}_{st}.webp")
        save_webp(irr, scale, path)
        manifest["states"][st] = {"file": f"assets/{OUT_STEM}_{st}.webp", "intensity": round(scale, 5),
                                  "meanIrradiance": round(float(irr.mean()), 5)}
        print(f"[shell_lm] {st}: wrote {path} ({os.path.getsize(path) / 1024:.0f} KB, scale {scale:.4f}, mean {irr.mean():.4f})")
        for o in lamps:
            bpy.data.objects.remove(o, do_unlink=True)
    with open(os.path.join(ASSETS, f"{OUT_STEM}.json"), "w") as f:
        json.dump(manifest, f, indent=1)


if __name__ == "__main__":
    main()
