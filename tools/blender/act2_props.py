#!/usr/bin/env python3
"""
Build assets/act2_props.glb from CC0 Poly Haven laser-scanned photogrammetry assets
for Epiphany Act 2 (Detroit 18th-Floor Boardroom & Home Depot Dawn Parking Lot).

Run with Blender 5.2 LTS:
  /run/current-system/sw/bin/blender --background --factory-startup --python tools/blender/act2_props.py
"""

import math
import os
import sys
import tempfile
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
SOURCE_DIR = "/home/tim/projects/epiphany/assets/cc0_polyhaven"
OUT_GLB = os.path.join(REPO_ROOT, "assets", "act2_props.glb")

MAX_GLB_BYTES = int(1.2 * 1024 * 1024)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_mesh_tri_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def ensure_single_uv_name(obj, uv_name="UVMap"):
    if obj.type != "MESH" or not obj.data.uv_layers:
        return
    if len(obj.data.uv_layers) == 1:
        obj.data.uv_layers[0].name = uv_name
    else:
        active = obj.data.uv_layers.active
        if active:
            active.name = uv_name


def bake_world_transform_into_mesh(obj):
    mat = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)
    obj.data.transform(mat)
    obj.data.update()


def world_bounds_of_objs(objs):
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    for obj in objs:
        if obj.type != "MESH":
            continue
        for v in obj.data.vertices:
            co = obj.matrix_world @ v.co
            for i in range(3):
                if co[i] < mn[i]:
                    mn[i] = co[i]
                if co[i] > mx[i]:
                    mx[i] = co[i]
    return Vector(mn), Vector(mx)


def join_meshes_to_prop(mesh_objs, prop_name):
    valid = [o for o in mesh_objs if o.type == "MESH" and len(o.data.vertices) > 0]
    if not valid:
        raise RuntimeError(f"No valid mesh objects to join for {prop_name}")

    for obj in valid:
        ensure_single_uv_name(obj, "UVMap")
        bake_world_transform_into_mesh(obj)

    bpy.ops.object.select_all(action="DESELECT")
    for obj in valid:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]

    if len(valid) > 1:
        bpy.ops.object.join()

    merged = bpy.context.view_layer.objects.active
    merged.name = prop_name
    merged.data.name = prop_name + "_Mesh"
    return merged


def normalize_origin_bottom_center(obj, target_scale=1.0, extra_rot_z=0.0):
    if abs(extra_rot_z) > 1e-6:
        rot_m = Euler((0.0, 0.0, extra_rot_z), "XYZ").to_matrix().to_4x4()
        obj.data.transform(rot_m)

    if abs(target_scale - 1.0) > 1e-6:
        obj.data.transform(Matrix.Scale(target_scale, 4))

    mn, mx = world_bounds_of_objs([obj])
    cx = (mn.x + mx.x) * 0.5
    cy = (mn.y + mx.y) * 0.5
    mz = mn.z
    obj.data.transform(Matrix.Translation(Vector((-cx, -cy, -mz))))
    obj.location = (0.0, 0.0, 0.0)
    obj.rotation_euler = (0.0, 0.0, 0.0)
    obj.scale = (1.0, 1.0, 1.0)
    obj.data.update()


def decimate_to_budget(obj, max_tris):
    cur_tris = get_mesh_tri_count(obj)
    if cur_tris <= max_tris:
        return cur_tris

    ratio = max(0.02, min(0.95, (max_tris * 0.94) / float(cur_tris)))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    mod = obj.modifiers.new(name="DecimateBudget", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Re-seat exact bottom at Z=0 after decimation in case boundary vertices shifted by a sub-millimeter
    mn, mx = world_bounds_of_objs([obj])
    if abs(mn.z) > 1e-5:
        obj.data.transform(Matrix.Translation(Vector((0.0, 0.0, -mn.z))))
    obj.data.update()
    return get_mesh_tri_count(obj)


def cleanup_non_mesh_orphans(keep_objs):
    keep_set = set(keep_objs)
    for obj in list(bpy.context.scene.objects):
        if obj not in keep_set:
            bpy.data.objects.remove(obj, do_unlink=True)


def import_gltf_meshes(rel_path):
    full_path = os.path.join(SOURCE_DIR, rel_path)
    if not os.path.exists(full_path):
        raise FileNotFoundError(f"Missing Poly Haven glTF asset: {full_path}")
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=full_path)
    bpy.context.view_layer.update()
    added = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in added if o.type == "MESH"]
    empties = [o for o in added if o.type != "MESH"]
    return meshes, empties


def place_mesh_bottom_at(obj, x, y, z, rot_z=0.0, rot_x=0.0, rot_y=0.0):
    bake_world_transform_into_mesh(obj)
    mn, mx = world_bounds_of_objs([obj])
    cx = (mn.x + mx.x) * 0.5
    cy = (mn.y + mx.y) * 0.5
    obj.data.transform(Matrix.Translation(Vector((-cx, -cy, -mn.z))))
    rot_m = Euler((rot_x, rot_y, rot_z), "XYZ").to_matrix().to_4x4()
    obj.data.transform(rot_m)
    mn2, mx2 = world_bounds_of_objs([obj])
    obj.data.transform(Matrix.Translation(Vector((x, y, z - mn2.z))))
    obj.data.update()


def build_office_notepads(kept):
    """Compact executive legal notepad + A4 sheet + sticky notes cluster (~0.32m x 0.31m)."""
    meshes, empties = import_gltf_meshes("office_notepads/office_notepads.gltf")
    by_name = {m.name: m for m in meshes}

    selected = []
    # Base yellow legal pad centered cleanly
    if "office_notepads_yellow_pad" in by_name:
        m = by_name["office_notepads_yellow_pad"]
        place_mesh_bottom_at(m, 0.0, 0.0, 0.0, rot_z=0.03)
        selected.append(m)
    # Slightly fanned top sheet resting directly on the yellow pad
    if "office_notepads_yellow_sheet" in by_name:
        m = by_name["office_notepads_yellow_sheet"]
        place_mesh_bottom_at(m, 0.004, -0.003, 0.0105, rot_z=-0.025)
        selected.append(m)
    # Crisp A4 briefing sheet tucked neatly underneath/offset left
    if "office_notepads_a4_stack" in by_name:
        m = by_name["office_notepads_a4_stack"]
        place_mesh_bottom_at(m, -0.048, 0.008, 0.0, rot_z=0.14)
        selected.append(m)
    # Sticky note cube neatly tucked to upper-right of pad
    if "office_notepads_sticky_stack" in by_name:
        m = by_name["office_notepads_sticky_stack"]
        place_mesh_bottom_at(m, 0.145, 0.088, 0.0, rot_z=-0.16)
        selected.append(m)

    for m in meshes:
        if m not in selected:
            bpy.data.objects.remove(m, do_unlink=True)
    for e in empties:
        if e.name in bpy.data.objects:
            bpy.data.objects.remove(e, do_unlink=True)

    prop = join_meshes_to_prop(selected, "Prop_OfficeNotepads")
    normalize_origin_bottom_center(prop, target_scale=0.92)
    tris = decimate_to_budget(prop, 2000)
    kept.append(prop)
    return prop, tris


def build_stationery_and_pen(kept):
    """Build Prop_Stationery (desk pencil cup + angled pens) and Prop_ExecPen (single fancy pen)."""
    meshes, empties = import_gltf_meshes("stationery_supplies/stationery_supplies.gltf")
    by_name = {m.name: m for m in meshes}

    # First clone fancy pen into its own lightweight Prop_ExecPen sharing the exact same material
    pen_prop = None
    pen_tris = 0
    if "stationery_supplies_pen_fancy" in by_name:
        src_pen = by_name["stationery_supplies_pen_fancy"]
        pen_copy = src_pen.copy()
        pen_copy.data = src_pen.data.copy()
        bpy.context.collection.objects.link(pen_copy)
        place_mesh_bottom_at(pen_copy, 0.0, 0.0, 0.0, rot_z=0.0)
        pen_copy.name = "Prop_ExecPen"
        pen_copy.data.name = "Prop_ExecPen_Mesh"
        normalize_origin_bottom_center(pen_copy, target_scale=1.08)
        pen_tris = decimate_to_budget(pen_copy, 650)
        kept.append(pen_copy)
        pen_prop = pen_copy

    selected = []
    # Brushed steel pencil cup seated flush at origin
    if "stationery_supplies_pencilcup" in by_name:
        cup = by_name["stationery_supplies_pencilcup"]
        place_mesh_bottom_at(cup, 0.0, 0.0, 0.0)
        selected.append(cup)
    # Stand pens & pencils upright angled neatly inside the pencil cup
    cup_inserts = [
        ("stationery_supplies_pen_fancy", 0.012, 0.010, 0.010, 0.0, 1.38, 0.35),
        ("stationery_supplies_pen_blue", -0.014, 0.008, 0.010, 0.0, 1.42, 2.20),
        ("stationery_supplies_pencil_new_a", 0.006, -0.014, 0.010, 0.0, 1.36, -1.25),
        ("stationery_supplies_pen_red", -0.008, -0.012, 0.010, 0.0, 1.40, 4.10),
    ]
    for nm, px, py, pz, rx, ry, rz in cup_inserts:
        if nm in by_name:
            obj = by_name[nm]
            place_mesh_bottom_at(obj, px, py, pz, rot_z=rz, rot_x=rx, rot_y=ry)
            selected.append(obj)
    # One spare pencil resting flat on the table right next to the cup
    if "stationery_supplies_pencil_new_b" in by_name:
        p = by_name["stationery_supplies_pencil_new_b"]
        place_mesh_bottom_at(p, -0.065, -0.052, 0.0, rot_z=0.38)
        selected.append(p)

    for m in meshes:
        if m not in selected:
            bpy.data.objects.remove(m, do_unlink=True)
    for e in empties:
        if e.name in bpy.data.objects:
            bpy.data.objects.remove(e, do_unlink=True)

    prop = join_meshes_to_prop(selected, "Prop_Stationery")
    normalize_origin_bottom_center(prop, target_scale=1.0)
    tris = decimate_to_budget(prop, 2400)
    kept.append(prop)
    return (prop, tris), (pen_prop, pen_tris)


def build_standard_prop(kept, rel_path, prop_name, target_scale=1.0, max_tris=3200, extra_rot_z=0.0):
    meshes, empties = import_gltf_meshes(rel_path)
    prop = join_meshes_to_prop(meshes, prop_name)
    for e in empties:
        if e.name in bpy.data.objects:
            bpy.data.objects.remove(e, do_unlink=True)
    normalize_origin_bottom_center(prop, target_scale=target_scale, extra_rot_z=extra_rot_z)
    tris = decimate_to_budget(prop, max_tris)
    kept.append(prop)
    return prop, tris


def process_images_and_materials():
    """
    Downscale textures cleanly inside Blender (512x512 albedo, 256x256 normal/ORM),
    apply calibrated executive/industrial material refinements, and pack images so
    glTF WEBP export writes the exact downscaled pixel buffers.
    """
    # 1. Refine material parameters before packing
    for mat in bpy.data.materials:
        if not mat.use_nodes or not mat.node_tree:
            continue
        bsdf = None
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                bsdf = node
                break
        if not bsdf:
            continue

        nm = mat.name.lower()
        if "classic_laptop_screen" in nm:
            # Sleek anti-glare dark obsidian-navy executive laptop display
            bsdf.inputs["Base Color"].default_value = (0.012, 0.018, 0.028, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.09
            bsdf.inputs["Metallic"].default_value = 0.14
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (0.018, 0.042, 0.078, 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = 0.22
        elif "modern_arm_chair_01_pillow" in nm:
            # Ensure rich espresso leather sheen rather than chalky flat fabric
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.55

    # 2. Downscale and color-grade pixel buffers in-place, then re-pack from resized temp PNGs
    #    so Blender's glTF exporter encodes the EXACT resized 512/256 textures into WEBP!
    with tempfile.TemporaryDirectory(prefix="act2_props_tex_") as tmp_dir:
        for idx, img in enumerate(list(bpy.data.images)):
            if img.users == 0:
                bpy.data.images.remove(img)
                continue

            # Force pixel load before unpacking/resizing
            w, h = img.size[0], img.size[1]
            if w == 0 or h == 0:
                continue

            nm = img.name.lower()
            is_albedo = (
                "diff" in nm
                or "albedo" in nm
                or "basecolor" in nm
                or img.colorspace_settings.name == "sRGB"
            )
            # Hero albedos at 512x512, normal & ORM/roughness maps at 256x256 -> crisp PBR well under 1.2 MB!
            target_sz = 512 if is_albedo else 256

            if img.packed_file is not None:
                img.unpack(method="REMOVE")

            if w > target_sz or h > target_sz:
                img.scale(target_sz, target_sz)
                w, h = img.size[0], img.size[1]

            # Targeted photoreal color calibration on specific assets
            if is_albedo and "modern_arm_chair_01_pillow" in nm:
                # Lift dark-void charcoal fabric into warm dark-espresso executive leather
                px = list(img.pixels[:])
                for i in range(0, len(px), 4):
                    r, g, b = px[i], px[i + 1], px[i + 2]
                    px[i] = min(1.0, r * 1.35 + 0.032)
                    px[i + 1] = min(1.0, g * 1.05 + 0.018)
                    px[i + 2] = min(1.0, b * 0.86 + 0.011)
                img.pixels.foreach_set(px)
                img.update()
            elif is_albedo and "classic_laptop_diff" in nm:
                # Modernize vintage cream/beige plastic into sleek brushed space-gray anodized aluminum
                px = list(img.pixels[:])
                for i in range(0, len(px), 4):
                    r, g, b = px[i], px[i + 1], px[i + 2]
                    px[i] = min(1.0, r * 0.48)
                    px[i + 1] = min(1.0, g * 0.51)
                    px[i + 2] = min(1.0, b * 0.56)
                img.pixels.foreach_set(px)
                img.update()
            elif is_albedo and "barrel_01" in nm:
                # Replace bright yellow explosive warning triangles with authentic weathered oxide-red steel drum paint
                px = list(img.pixels[:])
                for i in range(0, len(px), 4):
                    r, g, b = px[i], px[i + 1], px[i + 2]
                    if r > 0.42 and g > 0.34 and b < 0.22 and (g / max(r, 1e-4)) > 0.62:
                        px[i] = min(1.0, r * 0.52)
                        px[i + 1] = min(1.0, g * 0.14)
                        px[i + 2] = min(1.0, b * 0.18 + 0.03)
                img.pixels.foreach_set(px)
                img.update()

            # Write resized in-memory pixels to temp PNG and pack so glTF reads exact resized dimensions
            tmp_png = os.path.join(tmp_dir, f"tex_{idx:03d}.png")
            img.filepath_raw = tmp_png
            img.file_format = "PNG"
            img.save()
            img.reload()
            img.pack()
            img.filepath = ""


def export_glb():
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_unused_images=False,
        export_unused_textures=False,
        export_image_format="WEBP",
        export_image_webp_fallback=False,
        export_image_quality=76,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=11,
    )
    sz = os.path.getsize(OUT_GLB)
    print(f"[act2_props] Exported {OUT_GLB} ({sz:,} bytes / {sz / (1024 * 1024):.3f} MB)")
    if sz > MAX_GLB_BYTES:
        raise RuntimeError(
            f"act2_props.glb exceeded 1.2 MB budget: {sz:,} bytes ({sz / (1024 * 1024):.3f} MB)"
        )
    return sz


def main():
    clear_scene()
    kept = []
    report = []

    # Boardroom props
    p, t = build_office_notepads(kept)
    report.append((p.name, t, p.dimensions))

    (p_stat, t_stat), (p_pen, t_pen) = build_stationery_and_pen(kept)
    report.append((p_stat.name, t_stat, p_stat.dimensions))
    if p_pen:
        report.append((p_pen.name, t_pen, p_pen.dimensions))

    # 15-inch modern executive laptop (~0.36m wide; source is 0.652m)
    p, t = build_standard_prop(
        kept, "classic_laptop/classic_laptop.gltf", "Prop_Laptop",
        target_scale=0.552, max_tris=3200
    )
    report.append((p.name, t, p.dimensions))

    # Executive armchair with walnut legs & rich dark-espresso leather cushion (~0.94m tall)
    p, t = build_standard_prop(
        kept, "modern_arm_chair_01/modern_arm_chair_01.gltf", "Prop_ExecChair",
        target_scale=0.92, max_tris=3200
    )
    report.append((p.name, t, p.dimensions))

    # Real scanned clipboard (0.23m x 0.34m)
    p, t = build_standard_prop(
        kept, "clipboard/clipboard.gltf", "Prop_Clipboard",
        target_scale=1.0, max_tris=2200
    )
    report.append((p.name, t, p.dimensions))

    # Home Depot Lot props
    # Concrete jersey/parking barrier (1.55m x 0.64m x 0.83m)
    p, t = build_standard_prop(
        kept, "concrete_road_barrier/concrete_road_barrier.gltf", "Prop_ConcreteBarrier",
        target_scale=1.0, max_tris=2800
    )
    report.append((p.name, t, p.dimensions))

    # 55-gallon weathered steel drum (0.56m x 0.56m x 0.88m)
    p, t = build_standard_prop(
        kept, "Barrel_01/Barrel_01.gltf", "Prop_SteelBarrel",
        target_scale=1.0, max_tris=2800
    )
    report.append((p.name, t, p.dimensions))

    # Heavy contractor plastic crate (0.36m x 0.50m x 0.32m)
    p, t = build_standard_prop(
        kept, "plastic_crate_01/plastic_crate_01.gltf", "Prop_PlasticCrate",
        target_scale=1.22, max_tris=2800
    )
    report.append((p.name, t, p.dimensions))

    # Warehouse hand truck (0.59m x 0.69m x 1.40m)
    p, t = build_standard_prop(
        kept, "hand_truck/hand_truck.gltf", "Prop_HandTruck",
        target_scale=1.0, max_tris=3200
    )
    report.append((p.name, t, p.dimensions))

    # Worn contractor cardboard shipping box (0.39m x 0.52m x 0.34m)
    p, t = build_standard_prop(
        kept, "cardboard_box_01/cardboard_box_01.gltf", "Prop_CardboardBox",
        target_scale=1.0, max_tris=2000
    )
    report.append((p.name, t, p.dimensions))

    # Industrial contractor bin with hinged lids (0.48m x 0.63m x 0.42m)
    p, t = build_standard_prop(
        kept, "industrial_pastic_container/industrial_pastic_container.gltf", "Prop_IndustrialBin",
        target_scale=1.0, max_tris=2400
    )
    report.append((p.name, t, p.dimensions))

    cleanup_non_mesh_orphans(kept)
    process_images_and_materials()

    print("[act2_props] Normalized prop summary (Blender Z-up meters):")
    total_tris = 0
    for name, tris, dims in report:
        total_tris += tris
        print(f"  - {name:22s}: {tris:5d} tris | dims=({dims.x:.3f}, {dims.y:.3f}, {dims.z:.3f})")
    print(f"[act2_props] Total triangles: {total_tris:,} | Images: {len(bpy.data.images)}")

    export_glb()


if __name__ == "__main__":
    main()
