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

MAX_GLB_BYTES = int(1.35 * 1024 * 1024)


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

    bpy.context.view_layer.update()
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


def make_pbr_mat(name, base_color, metallic=0.0, roughness=0.5, clearcoat=0.0, clearcoat_rough=0.1,
                 transmission=0.0, ior=1.45, emission=None, emission_strength=0.0, specular=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = None
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
            break
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = ior
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = clearcoat
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = clearcoat_rough
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = transmission
        if emission is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        if emission_strength > 0.0 and "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _add_beveled_box(parts, name, size, loc, rot=(0.0, 0.0, 0.0), bevel_w=0.014, bevel_seg=2, mat=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel_w > 0.0:
        max_b = min(size[0], size[1], size[2]) * 0.42
        bw = min(bevel_w, max_b)
        if bw > 1e-4:
            bmesh.ops.bevel(
                bm, geom=list(bm.edges), offset=bw, offset_type="OFFSET",
                segments=bevel_seg, profile=0.5, affect="EDGES", clamp_overlap=True
            )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat is not None:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    parts.append(obj)
    return obj


def _add_cyl(parts, name, radius1, radius2, depth, segs, loc, rot=(0.0, 0.0, 0.0), mat=None, smooth=True, cap=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs,
        radius1=radius1, radius2=radius2, depth=depth
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    if mat is not None:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    parts.append(obj)
    return obj


def _add_loft_surface(parts, name, grid_pts, mat=None, solidify=0.0, closed_u=False, smooth=True, flip=False):
    """Build a smooth quad grid (list of rows, each row list of Vector) with optional solidification."""
    bm = bmesh.new()
    rows = len(grid_pts)
    cols = len(grid_pts[0])
    vgrid = []
    for r in range(rows):
        vrow = [bm.verts.new(Vector(p)) for p in grid_pts[r]]
        vgrid.append(vrow)
    for r in range(rows - 1):
        c_end = cols if closed_u else cols - 1
        for c in range(c_end):
            c2 = (c + 1) % cols
            verts = (vgrid[r][c], vgrid[r][c2], vgrid[r + 1][c2], vgrid[r + 1][c])
            if flip:
                verts = tuple(reversed(verts))
            try:
                bm.faces.new(verts)
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    if solidify > 0.0:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        mod.thickness = solidify
        mod.offset = -1.0
        bpy.ops.object.modifier_apply(modifier=mod.name)
    parts.append(obj)
    return obj


def _add_wheel_arch_flare(parts, name, side_sign, y_center, z_center, r_inner, r_outer, mat_flare, mat_well):
    """Build a sculpted rounded wheel-arch fender flare + deep dark inner wheel-well liner."""
    segs = 20
    # 1. Outer contoured fender flare arch
    grid = []
    prof = [
        (0.00, r_inner - 0.015),
        (0.032, r_inner + 0.004),
        (0.056, (r_inner + r_outer) * 0.50),
        (0.048, r_outer - 0.008),
        (0.005, r_outer + 0.010),
    ]
    for i in range(segs + 1):
        ang = math.pi * (i / float(segs))  # 0 (+Y front) to pi (-Y rear)
        ca = math.cos(ang)
        sa = math.sin(ang)
        row = []
        for x_out, rad in prof:
            py = y_center + ca * rad
            pz = z_center + sa * rad
            # Tumblehome match to body side
            base_x = 0.995 - max(0.0, (pz - 0.80)) * 0.14
            px = side_sign * (base_x + x_out)
            row.append(Vector((px, py, pz)))
        grid.append(row)
    _add_loft_surface(parts, name + "_Flare", grid, mat=mat_flare, solidify=0.012, flip=(side_sign < 0))

    # 2. Deep dark inner wheel-well tub housing behind the arch (prevents horizon light leak)
    well_grid = []
    x_in = side_sign * 0.54
    x_out_w = side_sign * 0.96
    for i in range(segs + 1):
        ang = math.pi * (i / float(segs))
        py = y_center + math.cos(ang) * (r_inner - 0.010)
        pz = z_center + math.sin(ang) * (r_inner - 0.010)
        well_grid.append([Vector((x_in, py, pz)), Vector((x_out_w, py, pz))])
    _add_loft_surface(parts, name + "_Well", well_grid, mat=mat_well, solidify=0.018, flip=(side_sign > 0))


def _build_treaded_wheel(parts, name, x_pos, y_pos, z_center, side_sign, mat_tire, mat_rim, mat_chrome, mat_dark):
    """Build a realistic beveled rubber treaded tire (r=0.41m seated flush at Z=0) on a 6-lug dished steel rim."""
    r_outer = 0.410
    r_rim = 0.238
    half_w = 0.142
    rad_segs = 28

    # 1. Lathe-profiled rubber tire carcass with curved sidewalls & 3 circumferential tread grooves
    # Profile points as (axial_offset_from_center, radius)
    tire_prof = [
        (-half_w * 0.72, r_rim - 0.004),
        (-half_w * 0.94, r_rim + 0.025),
        (-half_w * 1.04, r_rim + 0.088),
        (-half_w * 0.98, r_outer - 0.028),
        (-half_w * 0.86, r_outer),
        (-half_w * 0.56, r_outer),
        (-half_w * 0.48, r_outer - 0.011),
        (-half_w * 0.40, r_outer),
        (-half_w * 0.06, r_outer),
        (0.0, r_outer - 0.012),
        (half_w * 0.06, r_outer),
        (half_w * 0.40, r_outer),
        (half_w * 0.48, r_outer - 0.011),
        (half_w * 0.56, r_outer),
        (half_w * 0.86, r_outer),
        (half_w * 0.98, r_outer - 0.028),
        (half_w * 1.04, r_rim + 0.088),
        (half_w * 0.94, r_rim + 0.025),
        (half_w * 0.72, r_rim - 0.004),
    ]
    grid = []
    for i in range(rad_segs):
        ang = (i / float(rad_segs)) * math.pi * 2.0
        ca = math.cos(ang)
        sa = math.sin(ang)
        row = []
        for ax, rad in tire_prof:
            row.append(Vector((x_pos + ax, y_pos + ca * rad, z_center + sa * rad)))
        grid.append(row)
    grid.append(grid[0])
    _add_loft_surface(parts, name + "_Tire", grid, mat=mat_tire, smooth=True)

    # 2. Sculpted rubber shoulder tread lug blocks around the tire circumference (24 lugs per side)
    bm_lugs = bmesh.new()
    n_lugs = 24
    for i in range(n_lugs):
        ang = (i / float(n_lugs)) * math.pi * 2.0
        ca = math.cos(ang)
        sa = math.sin(ang)
        for s_ax in (-1.0, 1.0):
            m = Matrix.Translation(Vector((
                x_pos + s_ax * (half_w * 0.72),
                y_pos + ca * (r_outer - 0.004),
                z_center + sa * (r_outer - 0.004),
            )))
            rot_x = Matrix.Rotation(ang, 4, "X")
            res = bmesh.ops.create_cube(bm_lugs, size=1.0)
            bmesh.ops.scale(bm_lugs, vec=Vector((0.062, 0.018, 0.044)), verts=res["verts"])
            bmesh.ops.transform(bm_lugs, matrix=m @ rot_x, verts=res["verts"])
    bmesh.ops.recalc_face_normals(bm_lugs, faces=bm_lugs.faces)
    lug_mesh = bpy.data.meshes.new(name + "_Lugs_Mesh")
    bm_lugs.to_mesh(lug_mesh)
    bm_lugs.free()
    lug_obj = bpy.data.objects.new(name + "_Lugs", lug_mesh)
    lug_obj.data.materials.append(mat_tire)
    bpy.context.collection.objects.link(lug_obj)
    parts.append(lug_obj)

    # 3. Dished heavy-duty contractor steel wheel rim (lathed outer lip + recessed dish + brake rotor + hub)
    s = side_sign
    rim_prof = [
        (-s * half_w * 0.72, r_rim - 0.002),
        (s * half_w * 0.68, r_rim - 0.002),
        (s * half_w * 0.84, r_rim + 0.008),
        (s * half_w * 0.88, r_rim - 0.014),
        (s * half_w * 0.60, r_rim - 0.032),
        (s * half_w * 0.44, 0.145),
        (s * half_w * 0.62, 0.112),
        (s * half_w * 0.64, 0.072),
        (s * half_w * 0.56, 0.005),
    ]
    r_grid = []
    for i in range(24):
        ang = (i / 24.0) * math.pi * 2.0
        ca = math.cos(ang)
        sa = math.sin(ang)
        r_grid.append([Vector((x_pos + ax, y_pos + ca * rad, z_center + sa * rad)) for ax, rad in rim_prof])
    r_grid.append(r_grid[0])
    _add_loft_surface(parts, name + "_Rim", r_grid, mat=mat_rim, smooth=True, flip=(s < 0))

    # Recessed dark brake backing & vent relief shadow pockets on rim face
    _add_cyl(parts, name + "_HubCap", 0.068, 0.074, 0.068, 16,
             loc=(x_pos + s * (half_w * 0.66), y_pos, z_center), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_dark)
    _add_cyl(parts, name + "_Rotor", 0.185, 0.185, 0.036, 18,
             loc=(x_pos - s * 0.015, y_pos, z_center), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_dark)

    # 6 dark cooling relief slots + 6 hexagonal chrome lug nuts on the 6-lug bolt circle
    for k in range(6):
        la = (k / 6.0) * math.pi * 2.0
        la_vent = la + math.pi / 6.0
        _add_cyl(parts, f"{name}_Lug_{k}", 0.014, 0.015, 0.042, 6,
                 loc=(x_pos + s * (half_w * 0.66), y_pos + math.cos(la) * 0.102, z_center + math.sin(la) * 0.102),
                 rot=(0.0, math.pi * 0.5, 0.0), mat=mat_chrome, smooth=False)
        _add_cyl(parts, f"{name}_Vent_{k}", 0.028, 0.028, 0.026, 10,
                 loc=(x_pos + s * (half_w * 0.54), y_pos + math.cos(la_vent) * 0.168, z_center + math.sin(la_vent) * 0.168),
                 rot=(0.0, math.pi * 0.5, 0.0), mat=mat_dark, smooth=True)


def build_contractor_pickup(kept):
    """
    Build a smoothly contoured American single-cab contractor work pickup (Prop_ContractorPickup)
    in Blender Z-up meters: Front = +Y (glTF -Z), Rear = -Y (glTF +Z), Up = +Z (glTF +Y, tires flush at Z=0).
    """
    parts = []

    # Calibrated physical automotive PBR materials
    mat_body = make_pbr_mat(
        "Mat_Pickup_Body", (0.032, 0.068, 0.135),
        metallic=0.58, roughness=0.24, clearcoat=0.90, clearcoat_rough=0.08, specular=0.58
    )
    mat_chrome = make_pbr_mat(
        "Mat_Pickup_Chrome", (0.82, 0.85, 0.88),
        metallic=0.96, roughness=0.12, specular=0.65
    )
    mat_trim = make_pbr_mat(
        "Mat_Pickup_TrimDark", (0.036, 0.039, 0.044),
        metallic=0.08, roughness=0.72, specular=0.35
    )
    mat_bedliner = make_pbr_mat(
        "Mat_Pickup_BedLiner", (0.024, 0.026, 0.029),
        metallic=0.04, roughness=0.88, specular=0.28
    )
    mat_rack = make_pbr_mat(
        "Mat_Pickup_RackSteel", (0.055, 0.062, 0.072),
        metallic=0.65, roughness=0.44, specular=0.50
    )
    mat_glass = make_pbr_mat(
        "Mat_Pickup_Glass", (0.045, 0.068, 0.092),
        metallic=0.06, roughness=0.05, clearcoat=1.0, clearcoat_rough=0.04,
        transmission=0.42, ior=1.52, specular=0.65
    )
    mat_interior = make_pbr_mat(
        "Mat_Pickup_Interior", (0.044, 0.046, 0.052),
        metallic=0.02, roughness=0.86, specular=0.25
    )
    mat_hl_glass = make_pbr_mat(
        "Mat_Pickup_HeadlightGlass", (0.94, 0.96, 0.98),
        metallic=0.0, roughness=0.05, clearcoat=1.0, clearcoat_rough=0.03,
        transmission=0.82, ior=1.50, specular=0.65
    )
    mat_hl_optic = make_pbr_mat(
        "Mat_Pickup_HeadlightOptic", (1.0, 0.95, 0.84),
        metallic=0.10, roughness=0.14, emission=(1.0, 0.88, 0.62), emission_strength=1.9
    )
    mat_tail_red = make_pbr_mat(
        "Mat_Pickup_TailRed", (0.58, 0.022, 0.018),
        metallic=0.04, roughness=0.10, clearcoat=0.95, clearcoat_rough=0.06,
        emission=(0.82, 0.055, 0.035), emission_strength=0.55
    )
    mat_tail_amber = make_pbr_mat(
        "Mat_Pickup_TailAmber", (0.78, 0.30, 0.02),
        metallic=0.04, roughness=0.12, clearcoat=0.92, clearcoat_rough=0.08,
        emission=(0.90, 0.40, 0.04), emission_strength=0.32
    )
    mat_tail_rev = make_pbr_mat(
        "Mat_Pickup_TailReverse", (0.78, 0.82, 0.86),
        metallic=0.18, roughness=0.14, clearcoat=0.92, clearcoat_rough=0.06
    )
    mat_tire = make_pbr_mat(
        "Mat_Pickup_TireRubber", (0.026, 0.028, 0.032),
        metallic=0.02, roughness=0.86, specular=0.28
    )
    mat_rim = make_pbr_mat(
        "Mat_Pickup_RimSteel", (0.56, 0.59, 0.63),
        metallic=0.88, roughness=0.28, specular=0.60
    )
    mat_under = make_pbr_mat(
        "Mat_Pickup_Undercarriage", (0.020, 0.022, 0.026),
        metallic=0.28, roughness=0.90, specular=0.22
    )
    mat_plate = make_pbr_mat(
        "Mat_Pickup_Plate", (0.80, 0.82, 0.78),
        metallic=0.10, roughness=0.42
    )
    mat_strap = make_pbr_mat(
        "Mat_Pickup_Strap", (0.030, 0.032, 0.038),
        metallic=0.04, roughness=0.82
    )

    y_front_axle = 1.62
    y_rear_axle = -1.58
    z_axle = 0.410
    arch_r = 0.495

    # ==================== 1. SOLID DARK UNDERCARRIAGE FRAME, AXLES & EXHAUST ====================
    for sx in (-0.44, 0.44):
        _add_beveled_box(parts, f"FrameRail_{sx:+.1f}", (0.12, 4.92, 0.16), (sx, 0.0, 0.44), bevel_w=0.015, mat=mat_under)
    _add_beveled_box(parts, "UnderPan", (1.62, 4.55, 0.13), (0.0, 0.04, 0.50), bevel_w=0.02, mat=mat_under)
    for ay in (y_front_axle, y_rear_axle):
        _add_cyl(parts, f"Axle_{ay:+.1f}", 0.052, 0.052, 1.82, 12,
                 loc=(0.0, ay, z_axle), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_under)
    _add_cyl(parts, "RearDiff", 0.145, 0.135, 0.22, 14,
             loc=(0.06, y_rear_axle, z_axle), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_under)
    _add_cyl(parts, "ExhaustPipe", 0.036, 0.038, 1.45, 10,
             loc=(0.64, -1.78, 0.34), rot=(math.pi * 0.5, 0.0, 0.12), mat=mat_rim)

    # ==================== 2. SCULPTED CONTOURED BODY SIDES WITH WHEEL-ARCH CUTOUTS ====================
    # Station sampling from rear corner (-2.52) to front nose (+2.52), finely spaced across both wheel arches
    y_stations = [
        -2.52, -2.44, -2.30, -2.14,
        -2.06, -1.96, -1.84, -1.72, -1.58, -1.44, -1.32, -1.20, -1.10,
        -0.96, -0.72, -0.52, -0.44, -0.15, 0.20, 0.55, 0.90, 1.12,
        1.14, 1.24, 1.36, 1.48, 1.62, 1.76, 1.88, 2.00, 2.10,
        2.22, 2.36, 2.46, 2.52,
    ]
    for side in (-1.0, 1.0):
        side_grid = []
        for y in y_stations:
            # Smooth front nose & rear corner plan-view taper
            taper = 1.0
            if y > 2.10:
                t = (y - 2.10) / 0.42
                taper = 1.0 - 0.058 * (t * t)
            elif y < -2.26:
                t = (-2.26 - y) / 0.26
                taper = 1.0 - 0.038 * (t * t)

            # Top shoulder gently slopes forward across the hood fenders
            z_top = 1.155
            if y > 1.18:
                t_f = (y - 1.18) / 1.34
                z_top = 1.155 - 0.068 * (t_f ** 1.35)

            # Bottom edge lifts smoothly over semicircular front & rear wheel-arch cutouts
            z_bot = 0.445
            for ay in (y_front_axle, y_rear_axle):
                dy = y - ay
                if abs(dy) < arch_r - 0.008:
                    z_arc = z_axle + math.sqrt(max(0.0, arch_r * arch_r - dy * dy))
                    if z_arc > z_bot:
                        z_bot = z_arc

            # 7-point contoured tumblehome automotive cross-section (rocker tuck -> hip swell -> crease -> rounded top lip)
            z_span = max(0.14, z_top - z_bot)
            z_levels = [
                (z_bot, 0.935 if z_bot < 0.48 else 0.985),
                (z_bot + z_span * 0.18, 0.992),
                (z_bot + z_span * 0.42, 1.015),
                (z_bot + z_span * 0.66, 1.008),
                (z_bot + z_span * 0.84, 0.985),
                (z_top - 0.015, 0.952),
                (z_top, 0.885),
            ]
            row = [Vector((side * x_w * taper, y, z_v)) for z_v, x_w in z_levels]
            side_grid.append(row)
        _add_loft_surface(parts, f"BodySide_{'R' if side > 0 else 'L'}", side_grid,
                          mat=mat_body, solidify=0.055, flip=(side < 0))

        # Contoured matte-black wheel-arch flares + recessed dark inner wheel wells
        _add_wheel_arch_flare(parts, f"FrontArch_{'R' if side > 0 else 'L'}", side, y_front_axle, z_axle, arch_r - 0.008, arch_r + 0.056, mat_trim, mat_under)
        _add_wheel_arch_flare(parts, f"RearArch_{'R' if side > 0 else 'L'}", side, y_rear_axle, z_axle, arch_r - 0.008, arch_r + 0.056, mat_trim, mat_under)

        # Lower matte-black rocker molding & cab-length tubular contractor side step bar
        _add_beveled_box(parts, f"RockerTrim_{'R' if side > 0 else 'L'}", (0.06, 2.18, 0.085),
                         (side * 0.955, 0.02, 0.435), bevel_w=0.018, mat=mat_trim)
        _add_cyl(parts, f"StepBar_{'R' if side > 0 else 'L'}", 0.036, 0.036, 1.66, 12,
                 loc=(side * 1.045, 0.24, 0.385), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_trim)
        for by_s in (-0.34, 0.82):
            _add_beveled_box(parts, f"StepBracket_{side:+.0f}_{by_s:+.1f}", (0.16, 0.05, 0.04),
                             (side * 0.95, by_s, 0.39), bevel_w=0.008, mat=mat_under)

        # Recessed cab-to-bed body seam & contoured door handle pocket
        _add_beveled_box(parts, f"BedSeam_{'R' if side > 0 else 'L'}", (0.036, 0.022, 0.56),
                         (side * 0.968, -0.49, 0.76), bevel_w=0.004, mat=mat_under)
        _add_beveled_box(parts, f"DoorHandlePocket_{'R' if side > 0 else 'L'}", (0.028, 0.16, 0.082),
                         (side * 0.992, -0.18, 0.985), bevel_w=0.012, mat=mat_trim)
        _add_beveled_box(parts, f"DoorHandlePull_{'R' if side > 0 else 'L'}", (0.034, 0.13, 0.026),
                         (side * 1.014, -0.18, 0.992), bevel_w=0.009, mat=mat_trim)

        # Front fender corner brow flowing flush into sloped hood edge above headlamp
        _add_beveled_box(parts, f"FrontBrow_{'R' if side > 0 else 'L'}", (0.28, 0.14, 0.052),
                         (side * 0.77, 2.45, 1.046), bevel_w=0.018, mat=mat_body)

        # Matte-black ribbed bed-rail top cap along the top of the pickup bed sides
        _add_beveled_box(parts, f"BedRailCap_{'R' if side > 0 else 'L'}", (0.105, 1.98, 0.028),
                         (side * 0.915, -1.52, 1.168), bevel_w=0.010, mat=mat_trim)

    # Recessed circular fuel filler door on driver-side (-X) rear quarter panel
    _add_cyl(parts, "FuelDoorBezel", 0.072, 0.072, 0.016, 18,
             loc=(-1.005, -0.98, 0.91), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_under)
    _add_cyl(parts, "FuelDoorLid", 0.064, 0.064, 0.018, 18,
             loc=(-1.008, -0.98, 0.91), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_body)

    # ==================== 3. SCULPTED CROWNED HOOD WITH POWER-DOME CREASE ====================
    hood_y = [1.18, 1.32, 1.50, 1.72, 1.94, 2.16, 2.34, 2.46, 2.53]
    hood_x_frac = [-1.0, -0.88, -0.68, -0.50, -0.40, -0.22, 0.0, 0.22, 0.40, 0.50, 0.68, 0.88, 1.0]
    hood_grid = []
    for y in hood_y:
        t = (y - 1.18) / (2.53 - 1.18)
        half_w = 0.915 * (1.0 - 0.062 * (t * t))
        base_z = 1.158 - 0.072 * (t ** 1.35) - (0.042 if t > 0.92 else 0.0)
        dome_fade = math.sin(max(0.0, min(1.0, (1.0 - t * 0.88))) * math.pi * 0.5)
        row = []
        for xf in hood_x_frac:
            ax = abs(xf)
            px = xf * half_w
            # Gentle outer fender-to-hood arch + crisp raised center power-dome crease
            crown = (1.0 - ax * ax) * 0.048
            if ax <= 0.40:
                dome = 0.046 * (1.0 - (ax / 0.40) * 0.14) * dome_fade
            elif ax <= 0.52:
                u = (ax - 0.40) / 0.12
                dome = 0.046 * 0.86 * (1.0 - u) * dome_fade
            else:
                dome = 0.0
            row.append(Vector((px, y, base_z + crown + dome)))
        hood_grid.append(row)
    _add_loft_surface(parts, "SculptedHood", hood_grid, mat=mat_body, solidify=0.040, flip=True)
    # Dark windshield wiper cowl panel & twin wiper blades at base of windshield
    _add_beveled_box(parts, "WiperCowl", (1.76, 0.16, 0.055), (0.0, 1.16, 1.165), bevel_w=0.016, mat=mat_trim)
    for wx in (-0.36, 0.26):
        _add_beveled_box(parts, f"Wiper_{wx:+.1f}", (0.52, 0.022, 0.018), (wx, 1.12, 1.205),
                         rot=(0.0, 0.0, 0.14), bevel_w=0.006, mat=mat_trim)

    # ==================== 4. FRONT NOSE: CHROME-SURROUND SLAT GRILLE, CLEAR GLASS HEADLAMPS & CHROME BUMPER ====================
    # Body-color lower front valence fascia & radiator core support
    _add_beveled_box(parts, "FrontCoreBacking", (1.76, 0.12, 0.54), (0.0, 2.46, 0.82), bevel_w=0.025, mat=mat_under)
    # Sculpted chrome outer radiator grille surround bezel (4 beveled frame bars around recessed cavity)
    _add_beveled_box(parts, "GrilleFrameTop", (1.28, 0.09, 0.062), (0.0, 2.535, 1.072), bevel_w=0.020, mat=mat_chrome)
    _add_beveled_box(parts, "GrilleFrameBot", (1.26, 0.09, 0.055), (0.0, 2.540, 0.675), bevel_w=0.018, mat=mat_chrome)
    for gx in (-0.61, 0.61):
        _add_beveled_box(parts, f"GrilleFrameSide_{gx:+.1f}", (0.068, 0.095, 0.44),
                         (gx, 2.535, 0.875), bevel_w=0.020, mat=mat_chrome)
    # Recessed dark horizontal-slat radiator grille bars + subtle central chrome accent slats
    for idx_s, gz in enumerate((0.74, 0.81, 0.88, 0.95, 1.015)):
        _add_beveled_box(parts, f"GrilleSlat_{idx_s}", (1.16, 0.055, 0.026),
                         (0.0, 2.515, gz), bevel_w=0.008, mat=mat_trim)
    for gz_c in (0.845, 0.915):
        _add_beveled_box(parts, f"GrilleChromeBar_{gz_c:.2f}", (1.16, 0.036, 0.016),
                         (0.0, 2.542, gz_c), bevel_w=0.006, mat=mat_chrome)
    # Central dark oval badge emblem on front grille
    _add_cyl(parts, "GrilleEmblem", 0.075, 0.070, 0.028, 16,
             loc=(0.0, 2.556, 0.88), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_chrome)

    # Clear glass 3D headlamp assemblies (recessed reflector bowl + chrome parabolic cup + warm projector + amber corner + clear curved lens)
    for side in (-1.0, 1.0):
        hx = side * 0.775
        _add_beveled_box(parts, f"HLHousing_{side:+.0f}", (0.28, 0.14, 0.34), (hx, 2.47, 0.89), bevel_w=0.024, mat=mat_trim)
        _add_cyl(parts, f"HLReflectorHi_{side:+.0f}", 0.075, 0.048, 0.065, 16,
                 loc=(hx - side * 0.035, 2.505, 0.955), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_chrome)
        _add_cyl(parts, f"HLOpticHi_{side:+.0f}", 0.054, 0.042, 0.038, 16,
                 loc=(hx - side * 0.035, 2.532, 0.955), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_hl_optic)
        _add_cyl(parts, f"HLReflectorLo_{side:+.0f}", 0.062, 0.040, 0.055, 16,
                 loc=(hx - side * 0.030, 2.505, 0.815), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_chrome)
        _add_cyl(parts, f"HLOpticLo_{side:+.0f}", 0.044, 0.036, 0.032, 16,
                 loc=(hx - side * 0.030, 2.530, 0.815), rot=(math.pi * 0.5, 0.0, 0.0), mat=mat_hl_optic)
        # Outer amber turn-signal corner inside headlamp housing
        _add_beveled_box(parts, f"HLAmber_{side:+.0f}", (0.075, 0.10, 0.27),
                         (hx + side * 0.088, 2.495, 0.89), bevel_w=0.018, mat=mat_tail_amber)
        # Clear outer curved glass headlamp lens
        _add_beveled_box(parts, f"HLGlass_{side:+.0f}", (0.27, 0.048, 0.32),
                         (hx, 2.548, 0.89), rot=(0.0, 0.0, -side * 0.12), bevel_w=0.020, mat=mat_hl_glass)

    # Contoured wrap-around front chrome bumper + lower matte-black air dam + twin recovery tow hooks
    _add_beveled_box(parts, "FrontChromeBumper", (1.96, 0.22, 0.22), (0.0, 2.61, 0.52), bevel_w=0.045, bevel_seg=3, mat=mat_chrome)
    for side in (-1.0, 1.0):
        _add_beveled_box(parts, f"FrontBumperWrap_{side:+.0f}", (0.14, 0.34, 0.215),
                         (side * 0.945, 2.48, 0.52), bevel_w=0.040, bevel_seg=2, mat=mat_chrome)
        _add_beveled_box(parts, f"TowHook_{side:+.0f}", (0.048, 0.12, 0.058),
                         (side * 0.44, 2.65, 0.43), bevel_w=0.014, mat=mat_trim)
    _add_beveled_box(parts, "FrontAirDam", (1.84, 0.14, 0.11), (0.0, 2.56, 0.38), bevel_w=0.022, mat=mat_trim)
    _add_beveled_box(parts, "FrontBumperPad", (1.88, 0.18, 0.036), (0.0, 2.59, 0.635), bevel_w=0.012, mat=mat_trim)

    # ==================== 5. SCULPTED ROUNDED CAB GREENHOUSE, TINTED GLASS & DARK INTERIOR ====================
    # Cab roof with smooth transverse & longitudinal crown + 3 subtle stiffening ribs + 3 amber cab clearance lamps
    roof_y = [-0.46, -0.22, 0.04, 0.30, 0.54, 0.68]
    roof_x = [-0.82, -0.68, -0.42, -0.18, 0.0, 0.18, 0.42, 0.68, 0.82]
    roof_grid = []
    for y in roof_y:
        t_y = (y - (-0.46)) / (0.68 - (-0.46))
        w_sc = 1.0 - 0.05 * max(0.0, (t_y - 0.55) / 0.45)
        y_arch = math.sin(t_y * math.pi) * 0.028
        row = []
        for x in roof_x:
            xn = x / 0.82
            x_arch = (1.0 - xn * xn) * 0.052
            rib = 0.006 if abs(abs(x) - 0.38) < 0.06 else 0.0
            row.append(Vector((x * w_sc, y, 1.825 + x_arch + y_arch + rib)))
        roof_grid.append(row)
    _add_loft_surface(parts, "CabRoof", roof_grid, mat=mat_body, solidify=0.048, flip=True)
    # 3 classic 3/4-ton amber LED cab clearance marker lamps along front roof brow
    for cx in (-0.28, 0.0, 0.28):
        _add_beveled_box(parts, f"CabMarker_{cx:+.2f}", (0.075, 0.042, 0.022),
                         (cx, 0.61, 1.872 - abs(cx) * 0.035), bevel_w=0.008, mat=mat_tail_amber)

    # Rear cab bulkhead wall (lower + upper pillar surround around recessed rear glass) + front windshield brow header
    _add_beveled_box(parts, "CabBackLower", (1.84, 0.10, 0.72), (0.0, -0.45, 0.82), bevel_w=0.025, mat=mat_body)
    _add_beveled_box(parts, "CabBackHeader", (1.64, 0.10, 0.14), (0.0, -0.44, 1.77), bevel_w=0.022, mat=mat_body)
    _add_beveled_box(parts, "WindshieldHeader", (1.62, 0.11, 0.068), (0.0, 0.65, 1.812), bevel_w=0.022, mat=mat_body)
    for side in (-1.0, 1.0):
        # Contoured raked A-pillars connecting cowl (y=+1.16, z=1.15) flush into roof brow (y=+0.66, z=1.81)
        _add_beveled_box(parts, f"APillar_{side:+.0f}", (0.092, 0.105, 0.78),
                         (side * 0.84, 0.90, 1.48), rot=(0.61, -side * 0.14, 0.0), bevel_w=0.026, mat=mat_body)
        # Rear B/C-pillars framing side door windows and rear cab window
        _add_beveled_box(parts, f"BPillar_{side:+.0f}", (0.14, 0.24, 0.72),
                         (side * 0.845, -0.37, 1.48), rot=(0.04, -side * 0.13, 0.0), bevel_w=0.032, mat=mat_body)
        # Upper roof drip rail header above door window
        _add_beveled_box(parts, f"RoofRail_{side:+.0f}", (0.10, 1.06, 0.072),
                         (side * 0.805, 0.14, 1.805), rot=(0.0, -side * 0.15, 0.0), bevel_w=0.022, mat=mat_body)
        # Dark window trim seal & vertical vent-window divider bar
        _add_beveled_box(parts, f"SideWindowTrim_{side:+.0f}", (0.032, 0.036, 0.64),
                         (side * 0.865, 0.56, 1.47), rot=(0.0, -side * 0.15, 0.0), bevel_w=0.008, mat=mat_trim)
        # Tinted curved side door glass seated flush inside A-pillar and B-pillar
        _add_beveled_box(parts, f"SideGlass_{side:+.0f}", (0.024, 1.12, 0.60),
                         (side * 0.858, 0.26, 1.47), rot=(0.0, -side * 0.15, 0.0), bevel_w=0.006, mat=mat_glass)

        # Twin contractor tow side mirrors (door corner triangle + dual extension arms + beveled dual-pane mirror head)
        _add_beveled_box(parts, f"MirrorMount_{side:+.0f}", (0.05, 0.14, 0.15),
                         (side * 0.92, 0.82, 1.24), bevel_w=0.012, mat=mat_trim)
        for mz in (1.23, 1.33):
            _add_cyl(parts, f"MirrorArm_{side:+.0f}_{mz:.2f}", 0.012, 0.012, 0.24, 8,
                     loc=(side * 1.03, 0.80, mz), rot=(0.0, math.pi * 0.5, -side * 0.14), mat=mat_trim)
        _add_beveled_box(parts, f"MirrorHead_{side:+.0f}", (0.085, 0.11, 0.26),
                         (side * 1.155, 0.78, 1.31), bevel_w=0.022, mat=mat_trim)
        _add_beveled_box(parts, f"MirrorGlass_{side:+.0f}", (0.015, 0.012, 0.21),
                         (side * 1.155, 0.725, 1.31), bevel_w=0.003, mat=mat_chrome)

    # Curved raked tinted front windshield (convex across X for genuine automotive reflections!)
    ws_grid = []
    for r_i in range(6):
        t = r_i / 5.0
        wy = 1.16 - t * 0.50
        wz = 1.16 + t * 0.67
        half_w = 0.83 - t * 0.06
        row = []
        for c_i in range(9):
            u = (c_i / 8.0) * 2.0 - 1.0
            wx = u * half_w
            curve_y = (1.0 - u * u) * 0.055
            row.append(Vector((wx, wy + curve_y, wz)))
        ws_grid.append(row)
    _add_loft_surface(parts, "CurvedWindshield", ws_grid, mat=mat_glass, solidify=0.016, flip=False)

    # Recessed tinted rear cab window + dark gasket frame
    _add_beveled_box(parts, "RearWindowFrame", (1.46, 0.045, 0.54), (0.0, -0.455, 1.47), bevel_w=0.012, mat=mat_trim)
    _add_beveled_box(parts, "RearWindowGlass", (1.38, 0.025, 0.48), (0.0, -0.460, 1.47), bevel_w=0.004, mat=mat_glass)

    # Visible dark cab interior: dashboard cowl, bucket seats with headrests, steering column & wheel, rear-view mirror
    _add_beveled_box(parts, "CabFloor", (1.66, 1.50, 0.08), (0.0, 0.34, 0.64), bevel_w=0.015, mat=mat_interior)
    _add_beveled_box(parts, "Dashboard", (1.64, 0.42, 0.34), (0.0, 0.90, 1.06), bevel_w=0.045, mat=mat_interior)
    _add_beveled_box(parts, "DashBinnacle", (0.52, 0.24, 0.14), (-0.42, 0.84, 1.24), bevel_w=0.035, mat=mat_interior)
    # Steering column & 3-spoke steering wheel on driver side (-X)
    _add_cyl(parts, "SteeringCol", 0.032, 0.036, 0.34, 10,
             loc=(-0.42, 0.68, 1.19), rot=(1.22, 0.0, 0.0), mat=mat_interior)
    bm_sw = bmesh.new()
    n_sw = 18
    sw_r = 0.185
    sw_tube = 0.017
    sw_grid = []
    for i in range(n_sw):
        a = (i / float(n_sw)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        row = []
        for j in range(8):
            b = (j / 8.0) * math.pi * 2.0
            rr = sw_r + math.cos(b) * sw_tube
            zz = math.sin(b) * sw_tube
            row.append(Vector((ca * rr, zz, sa * rr)))
        sw_grid.append(row)
    sw_grid.append(sw_grid[0])
    _add_loft_surface(parts, "SteeringWheelRim", sw_grid, mat=mat_interior, closed_u=True)
    sw_obj = parts[-1]
    sw_obj.location = (-0.42, 0.56, 1.24)
    sw_obj.rotation_euler = (-0.36, 0.0, 0.0)
    # Contoured driver & passenger seats + center console + headrests
    for sx in (-0.44, 0.44):
        _add_beveled_box(parts, f"SeatCushion_{sx:+.1f}", (0.56, 0.54, 0.16), (sx, 0.05, 0.86), bevel_w=0.045, mat=mat_interior)
        _add_beveled_box(parts, f"SeatBack_{sx:+.1f}", (0.54, 0.16, 0.62), (sx, -0.20, 1.22), rot=(-0.16, 0.0, 0.0), bevel_w=0.048, mat=mat_interior)
        _add_beveled_box(parts, f"Headrest_{sx:+.1f}", (0.26, 0.11, 0.18), (sx, -0.25, 1.60), rot=(-0.10, 0.0, 0.0), bevel_w=0.036, mat=mat_interior)
    _add_beveled_box(parts, "CenterConsole", (0.30, 0.62, 0.34), (0.0, 0.08, 0.96), bevel_w=0.035, mat=mat_interior)
    _add_beveled_box(parts, "RearViewMirror", (0.22, 0.035, 0.062), (0.0, 0.72, 1.64), bevel_w=0.012, mat=mat_trim)

    # ==================== 6. HOLLOW RIBBED BED LINER, TAILGATE & MULTI-ELEMENT TAIL-LIGHT HOUSINGS ====================
    # Hollow bed front bulkhead, inner side walls, inner wheel-well humps & ribbed spray-in bed liner floor
    _add_beveled_box(parts, "BedFloorBase", (1.66, 2.02, 0.08), (0.0, -1.51, 0.72), bevel_w=0.015, mat=mat_bedliner)
    for r_i in range(9):
        rx = -0.68 + r_i * 0.17
        _add_beveled_box(parts, f"BedRib_{r_i}", (0.048, 1.94, 0.022), (rx, -1.51, 0.768), bevel_w=0.008, mat=mat_bedliner)
    _add_beveled_box(parts, "BedFrontWall", (1.74, 0.09, 0.48), (0.0, -0.54, 0.95), bevel_w=0.015, mat=mat_bedliner)
    for side in (-1.0, 1.0):
        _add_beveled_box(parts, f"BedInnerWall_{side:+.0f}", (0.06, 1.98, 0.44), (side * 0.82, -1.52, 0.95), bevel_w=0.012, mat=mat_bedliner)
        _add_beveled_box(parts, f"BedWheelHump_{side:+.0f}", (0.24, 0.92, 0.24), (side * 0.70, y_rear_axle, 0.85), bevel_w=0.055, mat=mat_bedliner)

    # Sculpted stamped tailgate with upper aerodynamic lip cap, horizontal body crease, recessed latch & chrome handle
    _add_beveled_box(parts, "TailgateBody", (1.56, 0.10, 0.56), (0.0, -2.50, 0.88), bevel_w=0.024, mat=mat_body)
    _add_beveled_box(parts, "TailgateTopCap", (1.58, 0.12, 0.036), (0.0, -2.50, 1.168), bevel_w=0.012, mat=mat_trim)
    _add_beveled_box(parts, "TailgateCrease", (1.46, 0.024, 0.032), (0.0, -2.548, 0.99), bevel_w=0.008, mat=mat_under)
    _add_beveled_box(parts, "TailgateLatchPocket", (0.24, 0.042, 0.105), (0.0, -2.542, 1.045), bevel_w=0.014, mat=mat_trim)
    _add_beveled_box(parts, "TailgateHandle", (0.17, 0.048, 0.030), (0.0, -2.556, 1.052), bevel_w=0.010, mat=mat_chrome)

    # SCULPTED 3D MULTI-ELEMENT RECESSED TAIL-LIGHT HOUSINGS (wrap-around beveled dark bezel + 3 contoured lenses + horizontal ribs!)
    for side in (-1.0, 1.0):
        tx = side * 0.865
        # Sculpted wrap-around corner bezel housing (smoothly beveled, framing all 4 edges of the recessed 3-chamber optics)
        _add_beveled_box(parts, f"TailHousing_{side:+.0f}", (0.215, 0.165, 0.435),
                         (tx, -2.465, 0.94), rot=(0.0, 0.0, side * 0.06), bevel_w=0.034, bevel_seg=3, mat=mat_trim)
        # Inner dark stepped reflector cavity
        _add_beveled_box(parts, f"TailCavity_{side:+.0f}", (0.168, 0.065, 0.375),
                         (tx, -2.522, 0.94), bevel_w=0.016, mat=mat_under)
        # Chrome inner reflector backing behind the 3 lens chambers
        _add_beveled_box(parts, f"TailReflector_{side:+.0f}", (0.145, 0.025, 0.335),
                         (tx, -2.534, 0.94), bevel_w=0.008, mat=mat_chrome)
        # Element 1 (Upper): Curved wrap-around ruby brake/running lens recessed inside bezel
        _add_beveled_box(parts, f"TailRubyRear_{side:+.0f}", (0.148, 0.052, 0.128),
                         (tx + side * 0.005, -2.534, 1.045), bevel_w=0.022, bevel_seg=3, mat=mat_tail_red)
        _add_beveled_box(parts, f"TailRubyWrap_{side:+.0f}", (0.042, 0.105, 0.118),
                         (side * 0.952, -2.472, 1.045), bevel_w=0.016, bevel_seg=2, mat=mat_tail_red)
        # Element 2 (Middle): Contoured amber turn-signal lens with wrap-around corner
        _add_beveled_box(parts, f"TailAmberRear_{side:+.0f}", (0.148, 0.050, 0.090),
                         (tx + side * 0.005, -2.534, 0.922), bevel_w=0.018, bevel_seg=3, mat=mat_tail_amber)
        _add_beveled_box(parts, f"TailAmberWrap_{side:+.0f}", (0.040, 0.098, 0.084),
                         (side * 0.952, -2.474, 0.922), bevel_w=0.014, bevel_seg=2, mat=mat_tail_amber)
        # Element 3 (Lower): Crisp clear/silver reverse backup lens
        _add_beveled_box(parts, f"TailReverse_{side:+.0f}", (0.144, 0.046, 0.078),
                         (tx + side * 0.003, -2.534, 0.818), bevel_w=0.016, bevel_seg=3, mat=mat_tail_rev)
        # Dark horizontal molded bezel divider ribs separating the 3 lens chambers
        for rz_d in (0.974, 0.866):
            _add_beveled_box(parts, f"TailDivider_{side:+.0f}_{rz_d:.2f}", (0.180, 0.068, 0.018),
                             (tx + side * 0.005, -2.536, rz_d), bevel_w=0.005, mat=mat_trim)

    # ==================== 7. CHROME STEP REAR BUMPER, TEXTURED TREAD PAD, PLATE & HITCH RECEIVER ====================
    # Split chrome step rear bumper wings + lowered center step notch
    for side in (-1.0, 1.0):
        _add_beveled_box(parts, f"RearChromeWing_{side:+.0f}", (0.76, 0.22, 0.21),
                         (side * 0.59, -2.60, 0.54), bevel_w=0.042, bevel_seg=3, mat=mat_chrome)
        _add_beveled_box(parts, f"RearChromeCorner_{side:+.0f}", (0.13, 0.28, 0.205),
                         (side * 0.935, -2.50, 0.54), bevel_w=0.036, mat=mat_chrome)
        # Textured black anti-slip step pad across each wing top
        _add_beveled_box(parts, f"RearStepPadWing_{side:+.0f}", (0.72, 0.17, 0.032),
                         (side * 0.58, -2.59, 0.652), bevel_w=0.010, mat=mat_trim)
        # Heavy rubber rear mudflaps behind rear tires
        _add_beveled_box(parts, f"Mudflap_{side:+.0f}", (0.31, 0.032, 0.34),
                         (side * 0.92, -2.14, 0.29), bevel_w=0.008, mat=mat_tire)
    # Lowered center chrome step bar + black textured anti-slip center step tread pad + embossed tread ribs
    _add_beveled_box(parts, "RearChromeCenter", (0.56, 0.21, 0.13), (0.0, -2.60, 0.495), bevel_w=0.030, mat=mat_chrome)
    _add_beveled_box(parts, "RearStepPadCenter", (0.52, 0.18, 0.030), (0.0, -2.59, 0.568), bevel_w=0.008, mat=mat_trim)
    for t_i in range(5):
        tx_r = -0.18 + t_i * 0.09
        _add_beveled_box(parts, f"StepTreadRib_{t_i}", (0.032, 0.13, 0.014), (tx_r, -2.59, 0.584), bevel_w=0.004, mat=mat_under)
    # Recessed license plate pocket & plate in center step cutout
    _add_beveled_box(parts, "PlateRecess", (0.36, 0.03, 0.18), (0.0, -2.56, 0.625), bevel_w=0.008, mat=mat_under)
    _add_beveled_box(parts, "LicensePlate", (0.31, 0.014, 0.145), (0.0, -2.576, 0.625), bevel_w=0.004, mat=mat_plate)
    # Under-bumper Class IV 2-inch steel hitch receiver tube + reinforcement collar + safety-chain bracket
    _add_beveled_box(parts, "HitchCrossbar", (1.06, 0.075, 0.075), (0.0, -2.52, 0.39), bevel_w=0.012, mat=mat_under)
    _add_beveled_box(parts, "HitchTube", (0.095, 0.24, 0.095), (0.0, -2.62, 0.385), bevel_w=0.012, mat=mat_under)
    _add_beveled_box(parts, "HitchCollar", (0.115, 0.032, 0.115), (0.0, -2.725, 0.385), bevel_w=0.008, mat=mat_trim)
    _add_beveled_box(parts, "HitchChainPlate", (0.28, 0.055, 0.022), (0.0, -2.67, 0.35), bevel_w=0.005, mat=mat_under)

    # ==================== 8. STEEL CONTRACTOR LUMBER RACK & TIE-DOWN STRAPS ====================
    rack_z_top = 2.01
    for side in (-1.0, 1.0):
        rx = side * 0.905
        # Bed-rail base mounting channel
        _add_beveled_box(parts, f"RackBase_{side:+.0f}", (0.068, 1.94, 0.036), (rx, -1.51, 1.195), bevel_w=0.008, mat=mat_rack)
        # Front & rear upright tubular steel posts (slight inward taper matching cab roof width!)
        _add_beveled_box(parts, f"RackPostF_{side:+.0f}", (0.052, 0.052, 0.84),
                         (side * 0.875, -0.58, 1.60), rot=(0.0, -side * 0.08, 0.0), bevel_w=0.012, mat=mat_rack)
        _add_beveled_box(parts, f"RackPostR_{side:+.0f}", (0.052, 0.052, 0.84),
                         (side * 0.875, -2.42, 1.60), rot=(0.0, -side * 0.08, 0.0), bevel_w=0.012, mat=mat_rack)
        # Diagonal reinforcement corner gusset braces welded cleanly inside top corner joints
        _add_beveled_box(parts, f"RackBraceF_{side:+.0f}", (0.034, 0.28, 0.034),
                         (side * 0.852, -0.71, 1.88), rot=(-0.785, 0.0, 0.0), bevel_w=0.008, mat=mat_rack)
        _add_beveled_box(parts, f"RackBraceR_{side:+.0f}", (0.034, 0.28, 0.034),
                         (side * 0.852, -2.29, 1.88), rot=(0.785, 0.0, 0.0), bevel_w=0.008, mat=mat_rack)
        # Overhead longitudinal contractor lumber side rails (cantilevered smoothly over cab roof!)
        _add_beveled_box(parts, f"RackTopRail_{side:+.0f}", (0.052, 2.98, 0.052),
                         (side * 0.84, -0.96, rack_z_top), bevel_w=0.012, mat=mat_rack)
        # Mid-height bed-side guard bar & tie-down anchor cleats
        _add_beveled_box(parts, f"RackSideBar_{side:+.0f}", (0.032, 1.86, 0.032),
                         (side * 0.89, -1.50, 1.54), bevel_w=0.008, mat=mat_rack)
        for cy_t in (-0.84, -1.52, -2.20):
            _add_beveled_box(parts, f"TieCleat_{side:+.0f}_{cy_t:.2f}", (0.045, 0.085, 0.036),
                             (side * 0.945, cy_t, 1.20), bevel_w=0.008, mat=mat_chrome)
    # 3 transverse load crossbars + cab-protection headache rack horizontal bars + upright load stops
    for by_c in (0.42, -0.58, -1.50, -2.42):
        _add_beveled_box(parts, f"RackCross_{by_c:+.2f}", (1.74, 0.052, 0.052),
                         (0.0, by_c, rack_z_top), bevel_w=0.012, mat=mat_rack)
    for hz in (1.36, 1.54, 1.72, 1.88):
        _add_beveled_box(parts, f"HeadacheBar_{hz:.2f}", (1.68, 0.028, 0.028),
                         (0.0, -0.58, hz), bevel_w=0.006, mat=mat_rack)
    for side in (-1.0, 1.0):
        for sy_p in (0.42, -2.42):
            _add_beveled_box(parts, f"LoadStop_{side:+.0f}_{sy_p:+.1f}", (0.036, 0.036, 0.14),
                             (side * 0.84, sy_p, rack_z_top + 0.085), bevel_w=0.008, mat=mat_rack)
    # Coiled contractor ratchet tie-down strap spools stowed cleanly on front & rear rack crossbars + hooked to side cleats
    for sy_s in (-0.58, -2.42):
        _add_beveled_box(parts, f"TieStrapWrap_{sy_s:.2f}", (1.64, 0.068, 0.064),
                         (0.0, sy_s, rack_z_top), bevel_w=0.012, mat=mat_strap)
        for side in (-1.0, 1.0):
            _add_beveled_box(parts, f"TieStrapDown_{side:+.0f}_{sy_s:.2f}", (0.020, 0.048, 0.82),
                             (side * 0.892, sy_s, 1.60), rot=(0.0, -side * 0.065, 0.0), bevel_w=0.004, mat=mat_strap)

    # ==================== 9. 4 REALISTIC BEVELED RUBBER TREADED TIRES ON 6-LUG STEEL RIMS (Z=0) ====================
    for w_name, wx, wy, sgn in (
        ("Wheel_FL", -0.94, y_front_axle, -1.0),
        ("Wheel_FR",  0.94, y_front_axle,  1.0),
        ("Wheel_RL", -0.94, y_rear_axle,  -1.0),
        ("Wheel_RR",  0.94, y_rear_axle,   1.0),
    ):
        _build_treaded_wheel(parts, w_name, wx, wy, z_axle, sgn, mat_tire, mat_rim, mat_chrome, mat_under)

    prop = join_meshes_to_prop(parts, "Prop_ContractorPickup")
    # Ensure exact Z=0 tire grounding while preserving centered X/Y symmetry
    normalize_origin_bottom_center(prop, target_scale=1.0)
    tris = get_mesh_tri_count(prop)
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

    # Sculpted American single-cab contractor work pickup (~2.18m x 5.34m x 2.04m, seated flush at Z=0)
    p, t = build_contractor_pickup(kept)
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
