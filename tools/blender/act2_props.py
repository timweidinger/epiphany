#!/usr/bin/env python3
"""
Build assets/act2_props.glb from CC0 Poly Haven laser-scanned photogrammetry assets
for Epiphany Act 2 (Detroit 18th-Floor Boardroom & Home Supply Depot Dawn Parking Lot).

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

MAX_GLB_BYTES = 1048576  # Strict 1.00 MiB budget for Round 15 shared headroom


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


# ==================== ROUND 15: SCULPTED EXECUTIVE BOARDROOM MICRO-GEOMETRY ====================

def _add_tube_sweep(parts, name, pts, radius_fn, segs=10, mat=None, cap=True, smooth=True):
    """Sweep a circular cross-section (or callable radius(t)) along a 3D polyline."""
    bm = bmesh.new()
    n_pts = len(pts)
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        p_vec = Vector(p)
        if i == 0:
            t_vec = (Vector(pts[1]) - p_vec).normalized()
        elif i == n_pts - 1:
            t_vec = (p_vec - Vector(pts[i - 1])).normalized()
        else:
            t_vec = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        if t_vec.length < 1e-6:
            t_vec = Vector((0.0, 0.0, 1.0))
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t_vec.z) < 0.92 else Vector((1.0, 0.0, 0.0))
            n_vec = t_vec.cross(ref).normalized()
        else:
            n_vec = (prev_n - t_vec * prev_n.dot(t_vec))
            if n_vec.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(t_vec.z) < 0.92 else Vector((1.0, 0.0, 0.0))
                n_vec = t_vec.cross(ref).normalized()
            else:
                n_vec.normalize()
        b_vec = t_vec.cross(n_vec).normalized()
        prev_n = n_vec

        u_t = i / float(max(1, n_pts - 1))
        rad = radius_fn(u_t) if callable(radius_fn) else float(radius_fn)
        ring = []
        for s in range(segs):
            ang = (s / float(segs)) * math.pi * 2.0
            v_pos = p_vec + (n_vec * math.cos(ang) + b_vec * math.sin(ang)) * rad
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for i in range(n_pts - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for s in range(segs):
            s2 = (s + 1) % segs
            try:
                bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
            except ValueError:
                pass
    if cap and n_pts >= 2:
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(list(rings[-1]))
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
    parts.append(obj)
    return obj


def _add_uv_loft(parts, name, grid_pts, uv_scale=(1.0, 1.0), mat=None, closed_u=False, smooth=True, flip=False):
    """Build a quad loft mesh with clean parametric UVMap coordinates."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rows = len(grid_pts)
    cols = len(grid_pts[0])
    vgrid = [[bm.verts.new(Vector(p)) for p in row] for row in grid_pts]
    for r in range(rows - 1):
        v0 = (r / float(max(1, rows - 1))) * uv_scale[1]
        v1 = ((r + 1) / float(max(1, rows - 1))) * uv_scale[1]
        c_end = cols if closed_u else cols - 1
        for c in range(c_end):
            c2 = (c + 1) % cols
            u0 = (c / float(max(1, cols - 1))) * uv_scale[0]
            u1 = ((c + 1) / float(max(1, cols - 1))) * uv_scale[0]
            verts = (vgrid[r][c], vgrid[r][c2], vgrid[r + 1][c2], vgrid[r + 1][c])
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            if flip:
                verts = tuple(reversed(verts))
                uvs = tuple(reversed(uvs))
            try:
                f = bm.faces.new(verts)
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv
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
    parts.append(obj)
    return obj


def _add_uv_quad(parts, name, corners, mat=None, smooth=False):
    """Create a 4-corner quad with exact [0..1] planar UVs (BL, BR, TR, TL)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new(Vector(c)) for c in corners]
    f = bm.faces.new(vs)
    uvs = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    for lp, uv in zip(f.loops, uvs):
        lp[uv_layer].uv = uv
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    parts.append(obj)
    return obj


def _make_leather_normal_image():
    """Generate a 256x256 organic full-aniline leather pebble normal map."""
    sz = 256
    img = bpy.data.images.new("exec_chair_leather_nor", width=sz, height=sz, alpha=False)
    img.colorspace_settings.name = "Non-Color"

    seed = 71829
    def rnd():
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
        return seed / 4294967296.0

    g1 = [rnd() for _ in range(32 * 32)]
    g2 = [rnd() for _ in range(64 * 64)]

    def sample(arr, gs, u, v):
        gx = u * gs
        gy = v * gs
        x0 = int(gx) & (gs - 1)
        y0 = int(gy) & (gs - 1)
        x1 = (x0 + 1) & (gs - 1)
        y1 = (y0 + 1) & (gs - 1)
        fx = gx - int(gx)
        fy = gy - int(gy)
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        a = arr[y0 * gs + x0] * (1.0 - sx) + arr[y0 * gs + x1] * sx
        b = arr[y1 * gs + x0] * (1.0 - sx) + arr[y1 * gs + x1] * sx
        return a * (1.0 - sy) + b * sy

    hmap = [0.0] * (sz * sz)
    for y in range(sz):
        ny = y / float(sz)
        for x in range(sz):
            nx = x / float(sz)
            c1 = sample(g1, 32, nx, ny)
            c2 = sample(g2, 64, nx, ny)
            # Soft rounded pebble ridges + fine pores
            peb = 1.0 - abs(c1 * 2.0 - 1.0) * 0.65
            hmap[y * sz + x] = peb * 0.68 + c2 * 0.32

    px = [0.0] * (sz * sz * 4)
    strength = 1.65
    for y in range(sz):
        ym = (y - 1) % sz
        yp = (y + 1) % sz
        for x in range(sz):
            xm = (x - 1) % sz
            xp = (x + 1) % sz
            gx = (hmap[y * sz + xp] - hmap[y * sz + xm]) * strength
            gy = (hmap[yp * sz + x] - hmap[ym * sz + x]) * strength
            inv = 1.0 / math.sqrt(gx * gx + gy * gy + 1.0)
            i4 = (y * sz + x) * 4
            px[i4] = max(0.0, min(1.0, -gx * inv * 0.5 + 0.5))
            px[i4 + 1] = max(0.0, min(1.0, -gy * inv * 0.5 + 0.5))
            px[i4 + 2] = max(0.0, min(1.0, inv * 0.5 + 0.5))
            px[i4 + 3] = 1.0
    img.pixels.foreach_set(px)
    img.update()
    return img


def _fill_rect(buf, w, h, x0, y0, x1, y1, col):
    """Fill a rectangle in a bottom-up RGBA float buffer."""
    ix0 = max(0, min(w, int(x0)))
    ix1 = max(0, min(w, int(x1)))
    iy0 = max(0, min(h, int(y0)))
    iy1 = max(0, min(h, int(y1)))
    r, g, b = col
    for y in range(iy0, iy1):
        row_base = y * w * 4
        for x in range(ix0, ix1):
            i = row_base + x * 4
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b
            buf[i + 3] = 1.0


def _draw_circle(buf, w, h, cx, cy, rad, col, ring_w=0.0):
    ix0 = max(0, int(cx - rad - 1))
    ix1 = min(w, int(cx + rad + 2))
    iy0 = max(0, int(cy - rad - 1))
    iy1 = min(h, int(cy + rad + 2))
    r2 = rad * rad
    r_in2 = (rad - ring_w) ** 2 if ring_w > 0.0 else -1.0
    r, g, b = col
    for y in range(iy0, iy1):
        dy = y - cy
        row_base = y * w * 4
        for x in range(ix0, ix1):
            dx = x - cx
            d2 = dx * dx + dy * dy
            if d2 <= r2 and d2 >= r_in2:
                i = row_base + x * 4
                buf[i] = r
                buf[i + 1] = g
                buf[i + 2] = b
                buf[i + 3] = 1.0


def _make_ultrabook_screen_image():
    """Generate a crisp 512x320 pitch-deck financial & CAD display texture for Prop_Ultrabook."""
    w, h = 512, 320
    img = bpy.data.images.new("ultrabook_screen_diff", width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB"
    buf = [0.0] * (w * h * 4)

    # Dark executive presentation slide background (deep slate-navy)
    _fill_rect(buf, w, h, 0, 0, w, h, (0.045, 0.068, 0.105))
    # Subtle top window chrome & amber rule (note: y=h is top in Blender image coords!)
    _fill_rect(buf, w, h, 0, h - 48, w, h, (0.025, 0.040, 0.066))
    _fill_rect(buf, w, h, 0, h - 50, w, h - 48, (0.88, 0.62, 0.24))
    # Header title blocks (crisp executive typography feel)
    _fill_rect(buf, w, h, 24, h - 22, 162, h - 15, (0.88, 0.62, 0.24))
    _fill_rect(buf, w, h, 24, h - 38, 255, h - 28, (0.92, 0.95, 0.98))
    # Top-right status pill (emerald)
    _fill_rect(buf, w, h, w - 148, h - 36, w - 24, h - 16, (0.12, 0.36, 0.26))
    _fill_rect(buf, w, h, w - 134, h - 29, w - 38, h - 23, (0.42, 0.90, 0.68))

    # Left panel: 3 KPI metric cards (muted executive slate/amber/sage tones for photographic screen realism)
    card_cols = [
        (0.76, 0.54, 0.22),
        (0.22, 0.64, 0.46),
        (0.28, 0.58, 0.76),
    ]
    for ci in range(3):
        cy1 = h - 68 - ci * 74
        cy0 = cy1 - 62
        _fill_rect(buf, w, h, 22, cy0, 228, cy1, (0.068, 0.096, 0.142))
        _fill_rect(buf, w, h, 32, cy1 - 12, 92, cy1 - 7, card_cols[ci])
        _fill_rect(buf, w, h, 32, cy1 - 30, 148 - ci * 12, cy1 - 18, (0.82, 0.86, 0.90))
        # Progress bar
        _fill_rect(buf, w, h, 32, cy0 + 12, 214, cy0 + 20, (0.12, 0.16, 0.22))
        bar_end = 158 + ci * 22
        _fill_rect(buf, w, h, 32, cy0 + 12, bar_end, cy0 + 20, card_cols[ci])

    # Right upper panel: Revenue / Margin growth bar chart
    _fill_rect(buf, w, h, 244, 134, w - 22, h - 68, (0.062, 0.090, 0.136))
    _fill_rect(buf, w, h, 258, h - 84, 370, h - 78, (0.64, 0.72, 0.80))
    bar_heights = [22, 34, 48, 60, 74, 90]
    for bi, bh in enumerate(bar_heights):
        bx0 = 262 + bi * 36
        col = (0.22, 0.64, 0.46) if bi >= 4 else (0.28, 0.58, 0.76)
        _fill_rect(buf, w, h, bx0, 146, bx0 + 22, 146 + bh, col)

    # Right lower panel: ThermoLock-82 CAD schematic silhouette
    _fill_rect(buf, w, h, 244, 34, w - 22, 122, (0.060, 0.088, 0.132))
    _draw_circle(buf, w, h, 314, 78, 28, (0.76, 0.54, 0.22), ring_w=4.0)
    _draw_circle(buf, w, h, 314, 78, 12, (0.28, 0.60, 0.76), ring_w=3.0)
    _fill_rect(buf, w, h, 342, 72, 412, 84, (0.70, 0.76, 0.82))
    _fill_rect(buf, w, h, 412, 66, 466, 90, (0.76, 0.54, 0.22))
    _fill_rect(buf, w, h, 354, 46, 466, 52, (0.46, 0.56, 0.66))

    # Bottom footer ticker
    _fill_rect(buf, w, h, 0, 0, w, 24, (0.024, 0.038, 0.060))
    _fill_rect(buf, w, h, 22, 9, 240, 14, (0.48, 0.58, 0.68))
    _fill_rect(buf, w, h, w - 130, 9, w - 22, 14, (0.24, 0.78, 0.54))

    img.pixels.foreach_set(buf)
    img.update()
    return img


def _make_pitch_cover_image():
    """Generate a crisp 512x384 printed matte ivory Series Seed pitch deck cover."""
    w, h = 512, 384
    img = bpy.data.images.new("pitch_binder_cover_diff", width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB"
    buf = [0.0] * (w * h * 4)

    # Warm matte heavyweight ivory stock background
    _fill_rect(buf, w, h, 0, 0, w, h, (0.91, 0.89, 0.84))
    # Subtle dark charcoal-navy architectural spine & top brand header band
    _fill_rect(buf, w, h, 0, 0, 34, h, (0.11, 0.14, 0.19))
    _fill_rect(buf, w, h, 34, h - 88, w, h, (0.09, 0.13, 0.19))
    # Warm brass accent rule below header
    _fill_rect(buf, w, h, 34, h - 94, w, h - 88, (0.78, 0.54, 0.20))

    # Header title bars (EPIPHANY PRECISION HARDWARE / SERIES SEED)
    _fill_rect(buf, w, h, 56, h - 34, 240, h - 25, (0.82, 0.58, 0.22))
    _fill_rect(buf, w, h, 56, h - 62, 388, h - 46, (0.94, 0.95, 0.97))
    _fill_rect(buf, w, h, 56, h - 78, 290, h - 70, (0.64, 0.70, 0.78))

    # Crisp engineering technical drawing block on right half of cover
    _fill_rect(buf, w, h, 272, 92, 482, 264, (0.86, 0.84, 0.79))
    # Subtle grid lines inside technical drawing box
    for gx in range(292, 480, 26):
        _fill_rect(buf, w, h, gx, 92, gx + 1, 264, (0.78, 0.76, 0.71))
    for gy in range(112, 264, 26):
        _fill_rect(buf, w, h, 272, gy, 482, gy + 1, (0.78, 0.76, 0.71))
    # Minimalist ThermoLock-82 valve orthographic schematic
    _draw_circle(buf, w, h, 377, 178, 54, (0.15, 0.20, 0.28), ring_w=5.0)
    _draw_circle(buf, w, h, 377, 178, 30, (0.74, 0.50, 0.18), ring_w=4.0)
    _draw_circle(buf, w, h, 377, 178, 12, (0.15, 0.20, 0.28), ring_w=3.0)
    _fill_rect(buf, w, h, 294, 174, 325, 182, (0.15, 0.20, 0.28))
    _fill_rect(buf, w, h, 429, 174, 460, 182, (0.74, 0.50, 0.18))

    # Left half: executive summary metric rows & bullet rules
    _fill_rect(buf, w, h, 56, 248, 224, 258, (0.12, 0.16, 0.22))
    _fill_rect(buf, w, h, 56, 228, 198, 235, (0.34, 0.38, 0.44))
    _fill_rect(buf, w, h, 56, 212, 232, 219, (0.34, 0.38, 0.44))
    _fill_rect(buf, w, h, 56, 196, 178, 203, (0.34, 0.38, 0.44))

    # 3 summary KPI boxes on lower left
    for ki in range(3):
        ky0 = 92 + ki * 32
        _fill_rect(buf, w, h, 56, ky0, 244, ky0 + 22, (0.85, 0.83, 0.78))
        _fill_rect(buf, w, h, 56, ky0, 62, ky0 + 22, (0.78, 0.54, 0.20) if ki != 1 else (0.18, 0.56, 0.40))
        _fill_rect(buf, w, h, 72, ky0 + 8, 164 + ki * 18, ky0 + 14, (0.20, 0.24, 0.30))

    # Footer bar (CONFIDENTIAL | DETROIT, MI)
    _fill_rect(buf, w, h, 56, 48, 482, 50, (0.72, 0.70, 0.65))
    _fill_rect(buf, w, h, 56, 28, 195, 35, (0.36, 0.40, 0.46))
    _fill_rect(buf, w, h, 356, 28, 482, 35, (0.74, 0.50, 0.18))

    img.pixels.foreach_set(buf)
    img.update()
    return img


def build_exec_chair(kept, leather_nor_img):
    """
    Sculpted High-Back Ribbed Leather Executive Boardroom Chair (Prop_ExecChair).
    Blender Z-up: chair faces -Y (glTF +Z), origin (0,0,0) on floor at swivel column axis (Z_min=0).
    Ergonomically fitted to crew_workers.glb seated investors (seat pan top ~0.432m, backrest front at Y=+0.182m -> glTF Z=-0.182m).
    """
    parts = []

    mat_leather = make_pbr_mat(
        "Mat_ExecChair_Leather", (0.056, 0.042, 0.034),
        metallic=0.02, roughness=0.45, clearcoat=0.14, clearcoat_rough=0.46, specular=0.46
    )
    # Connect organic leather pebble normal map
    nt = mat_leather.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = leather_nor_img
    nor_node = nt.nodes.new("ShaderNodeNormalMap")
    nor_node.inputs["Strength"].default_value = 0.34
    nt.links.new(tex_node.outputs["Color"], nor_node.inputs["Color"])
    nt.links.new(nor_node.outputs["Normal"], bsdf.inputs["Normal"])

    mat_stitch = make_pbr_mat(
        "Mat_ExecChair_Stitch", (0.022, 0.016, 0.013),
        metallic=0.02, roughness=0.72, specular=0.30
    )
    mat_alum = make_pbr_mat(
        "Mat_ExecChair_Alum", (0.76, 0.78, 0.81),
        metallic=0.92, roughness=0.22, specular=0.62
    )
    mat_dark_metal = make_pbr_mat(
        "Mat_ExecChair_DarkMetal", (0.052, 0.056, 0.064),
        metallic=0.68, roughness=0.38, specular=0.48
    )
    mat_rubber = make_pbr_mat(
        "Mat_ExecChair_Rubber", (0.028, 0.030, 0.034),
        metallic=0.02, roughness=0.78, specular=0.30
    )

    # 1. 5-Star Arched Cast-Aluminum Swivel Base + Hooded Twin-Wheel Casters (seated flush at Z=0.000)
    _add_cyl(parts, "BaseHub", 0.046, 0.038, 0.068, 18, loc=(0.0, 0.0, 0.092), mat=mat_alum)
    _add_cyl(parts, "BaseHubCap", 0.036, 0.030, 0.018, 16, loc=(0.0, 0.0, 0.130), mat=mat_dark_metal)

    for k in range(5):
        ang = (k / 5.0) * math.pi * 2.0 + math.pi * 0.1
        ca = math.cos(ang)
        sa = math.sin(ang)
        # Sculpted gently arched tapered cast-aluminum leg arm
        leg_pts = []
        for s_i in range(7):
            u = s_i / 6.0
            r = 0.032 + u * 0.278
            z = 0.098 - (u ** 1.35) * 0.042 + math.sin(u * math.pi) * 0.008
            leg_pts.append((ca * r, sa * r, z))
        _add_tube_sweep(
            parts, f"StarArm_{k}", leg_pts,
            radius_fn=lambda u: 0.018 * (1.0 - 0.36 * u),
            segs=8, mat=mat_alum
        )
        # Caster stem pin + contoured matte-black caster hood + dual polyurethane wheels (r=0.025, bottom at Z=0.0)
        tip_x = ca * 0.308
        tip_y = sa * 0.308
        _add_cyl(parts, f"CasterStem_{k}", 0.008, 0.008, 0.024, 8, loc=(tip_x, tip_y, 0.048), mat=mat_alum)
        _add_beveled_box(
            parts, f"CasterHood_{k}", (0.046, 0.042, 0.030),
            (tip_x, tip_y, 0.036), rot=(0.0, 0.0, ang), bevel_w=0.009, mat=mat_dark_metal
        )
        # Twin wheels straddling the caster hood
        px_n = -sa
        py_n = ca
        for w_s in (-0.015, 0.015):
            wx = tip_x + px_n * w_s
            wy = tip_y + py_n * w_s
            _add_cyl(
                parts, f"CasterWheel_{k}_{w_s:+.2f}", 0.0245, 0.0245, 0.013, 14,
                loc=(wx, wy, 0.0245), rot=(math.pi * 0.5, 0.0, ang), mat=mat_rubber
            )

    # 2. Telescoping Gas-Lift Pneumatic Cylinder & Under-Seat Tilt Mechanism
    _add_cyl(parts, "GasPiston", 0.016, 0.016, 0.130, 14, loc=(0.0, 0.0, 0.168), mat=mat_alum)
    _add_cyl(parts, "GasOuterSleeve", 0.026, 0.025, 0.195, 16, loc=(0.0, 0.0, 0.278), mat=mat_dark_metal)
    _add_beveled_box(parts, "TiltHousing", (0.145, 0.195, 0.056), (0.0, 0.020, 0.382), bevel_w=0.012, mat=mat_dark_metal)
    _add_cyl(parts, "TensionKnob", 0.024, 0.020, 0.052, 12, loc=(0.0, -0.095, 0.365), rot=(0.35, 0.0, 0.0), mat=mat_dark_metal)
    # Height adjustment paddle rod on right side (+X)
    _add_cyl(parts, "LiftRod", 0.0045, 0.0045, 0.14, 8, loc=(0.135, -0.01, 0.382), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_alum)
    _add_beveled_box(parts, "LiftPaddle", (0.052, 0.026, 0.008), (0.205, -0.01, 0.382), bevel_w=0.003, mat=mat_dark_metal)

    # 3. Sculpted Ribbed Leather Ergonomic S-Curve Seat Pan (5 horizontal stitched ribs + contoured waterfall lip!)
    # Facing -Y (front = -0.245, rear = +0.205); top leather saddle around Z = 0.428..0.436m
    seat_y_vals = [
        -0.252, -0.238, -0.205, -0.172, -0.158, -0.144,
        -0.112, -0.080, -0.066, -0.052,
        -0.020,  0.012,  0.026,  0.040,
         0.072,  0.104,  0.118,  0.132,
         0.162,  0.192,  0.206
    ]
    seat_x_fracs = [-1.0, -0.92, -0.76, -0.48, 0.0, 0.48, 0.76, 0.92, 1.0]
    seat_top_grid = []
    seat_bot_grid = []
    for y in seat_y_vals:
        u_y = (y - (-0.252)) / (0.206 - (-0.252))
        half_w = 0.244 - 0.014 * ((u_y - 0.35) ** 2)
        # Waterfall front roll + subtle ergonomic hip scoop
        base_z = 0.428 - 0.010 * math.sin(u_y * math.pi)
        if y < -0.205:
            tf = (-0.205 - y) / 0.047
            base_z -= 0.024 * (tf * tf)
        # 5 distinct horizontal stitched leather ribs with crisp stitch valleys
        rib_phase = u_y * 5.0 * math.pi
        rib_puff = 0.011 * (abs(math.sin(rib_phase)) ** 0.72)
        top_row = []
        bot_row = []
        for xf in seat_x_fracs:
            ax = abs(xf)
            px = xf * half_w
            # Gentle side thigh bolster lift + crisp beveled outer welt edge
            bolster = 0.010 * (ax ** 2.4) if ax < 0.90 else 0.010 * (0.90 ** 2.4) - (ax - 0.90) * 0.08
            z_top = base_z + rib_puff * (1.0 - 0.30 * ax * ax) + bolster
            z_bot = base_z - 0.026 + (0.016 if ax > 0.90 else 0.0)
            top_row.append(Vector((px, y, z_top)))
            bot_row.append(Vector((px, y, z_bot)))
        seat_top_grid.append(top_row)
        seat_bot_grid.append(bot_row)

    _add_uv_loft(parts, "SeatTopLeather", seat_top_grid, uv_scale=(2.2, 2.2), mat=mat_leather, flip=True)
    _add_uv_loft(parts, "SeatBotShell", seat_bot_grid, uv_scale=(1.0, 1.0), mat=mat_dark_metal, flip=False)
    # Close front & rear perimeter edges of seat pan cleanly
    front_cap = [seat_top_grid[0], seat_bot_grid[0]]
    rear_cap = [seat_top_grid[-1], seat_bot_grid[-1]]
    _add_uv_loft(parts, "SeatFrontCap", front_cap, mat=mat_leather, flip=False)
    _add_uv_loft(parts, "SeatRearCap", rear_cap, mat=mat_leather, flip=True)

    # 4. Sculpted High-Back Lumbar-Contoured Ribbed Leather Backrest (7 stitched pillow ribs + aluminum side rails!)
    # Front leather surface sits safely at Blender Y = +0.185..+0.258 (glTF Z = -0.185..-0.258) -> ZERO suit clipping!
    back_z_vals = []
    n_ribs = 7
    z_lo, z_hi = 0.445, 1.115
    for r_i in range(n_ribs):
        za = z_lo + (r_i / float(n_ribs)) * (z_hi - z_lo)
        zb = z_lo + ((r_i + 1) / float(n_ribs)) * (z_hi - z_lo)
        if r_i == 0:
            back_z_vals.append(za)
        back_z_vals.extend([za + (zb - za) * 0.16, za + (zb - za) * 0.50, za + (zb - za) * 0.84, zb])

    back_x_fracs = [-1.0, -0.90, -0.70, -0.38, 0.0, 0.38, 0.70, 0.90, 1.0]
    back_front_grid = []
    back_rear_grid = []
    for z in back_z_vals:
        uz = (z - z_lo) / (z_hi - z_lo)
        # Subtle executive headrest taper at top, generous shoulder width mid-back
        half_w = 0.244 - 0.022 * (uz ** 2.2)
        # Ergonomic S-curve: slight lumbar forward swell around uz=0.25, smooth recline toward top
        y_center = 0.194 + uz * 0.072 - 0.016 * math.sin(uz * math.pi * 1.15)
        # 7 crisp horizontal pillow ribs with recessed stitch creases
        rib_u = uz * n_ribs
        rib_frac = rib_u - math.floor(rib_u)
        if uz >= 0.999:
            rib_frac = 1.0
        rib_puff = 0.0185 * (math.sin(rib_frac * math.pi) ** 0.70)
        f_row = []
        r_row = []
        for xf in back_x_fracs:
            ax = abs(xf)
            px = xf * half_w
            # Gentle concave shoulder/lumbar wrap curving forward at edges
            wrap_y = -0.024 * (ax ** 2.0)
            yf = y_center + wrap_y - rib_puff * (1.0 - 0.25 * ax * ax)
            yr = y_center + wrap_y + 0.028 + (0.004 * (1.0 - ax * ax))
            f_row.append(Vector((px, yf, z)))
            r_row.append(Vector((px, yr, z)))
        back_front_grid.append(f_row)
        back_rear_grid.append(r_row)

    _add_uv_loft(parts, "BackFrontLeather", back_front_grid, uv_scale=(2.2, 3.0), mat=mat_leather, flip=False)
    _add_uv_loft(parts, "BackRearLeather", back_rear_grid, uv_scale=(2.2, 3.0), mat=mat_leather, flip=True)
    # Top & bottom cap strips closing the high-back leather pillow cleanly
    _add_uv_loft(parts, "BackTopCap", [back_front_grid[-1], back_rear_grid[-1]], mat=mat_leather, flip=False)
    _add_uv_loft(parts, "BackBotCap", [back_front_grid[0], back_rear_grid[0]], mat=mat_stitch, flip=True)

    # 5. Signature Brushed Cast-Aluminum Side Frame Rails, Rear Spreader Bar & Curved Spine (Eames/Vitra silhouette!)
    for side in (-1.0, 1.0):
        rail_pts = []
        # Runs from front-under seat edge -> rear seat corner -> sweeps up the entire S-curved backrest edge!
        rail_pts.append((side * 0.248, -0.236, 0.402))
        rail_pts.append((side * 0.248, -0.120, 0.414))
        rail_pts.append((side * 0.248,  0.040, 0.412))
        rail_pts.append((side * 0.248,  0.178, 0.422))
        for j in range(10):
            uz = j / 9.0
            zz = z_lo + uz * (z_hi - z_lo)
            hw = 0.248 - 0.022 * (uz ** 2.2)
            yc = 0.194 + uz * 0.072 - 0.016 * math.sin(uz * math.pi * 1.15) - 0.012
            rail_pts.append((side * hw, yc, zz))
        _add_tube_sweep(parts, f"AlumSideRail_{side:+.0f}", rail_pts, radius_fn=0.0115, segs=10, mat=mat_alum)

        # Swept Cast-Aluminum Loop Armrests (inner edge X=0.252 -> completely clears seated hips & elbows, top Z=0.628 -> clears under table!)
        arm_pts = [
            (side * 0.248, -0.145, 0.415),
            (side * 0.268, -0.165, 0.485),
            (side * 0.272, -0.145, 0.595),
            (side * 0.272, -0.090, 0.622),
            (side * 0.272,  0.040, 0.622),
            (side * 0.272,  0.135, 0.618),
            (side * 0.265,  0.185, 0.560),
            (side * 0.248,  0.198, 0.455),
        ]
        _add_tube_sweep(parts, f"ArmLoop_{side:+.0f}", arm_pts, radius_fn=0.011, segs=10, mat=mat_alum)
        # Contoured stitched leather armrest top pad
        _add_beveled_box(
            parts, f"ArmPad_{side:+.0f}", (0.042, 0.245, 0.018),
            (side * 0.272, -0.015, 0.630), bevel_w=0.007, bevel_seg=2, mat=mat_leather
        )

    # Rear cast-aluminum horizontal spreader crossbar & curved structural spine connecting backrest to tilt mechanism
    _add_tube_sweep(
        parts, "RearSpreaderBar",
        [(-0.238, 0.258, 0.78), (-0.12, 0.274, 0.78), (0.0, 0.280, 0.78), (0.12, 0.274, 0.78), (0.238, 0.258, 0.78)],
        radius_fn=0.012, segs=8, mat=mat_alum
    )
    _add_tube_sweep(
        parts, "RearSpineBracket",
        [(0.0, 0.04, 0.382), (0.0, 0.16, 0.392), (0.0, 0.245, 0.455), (0.0, 0.268, 0.615), (0.0, 0.280, 0.785)],
        radius_fn=lambda u: 0.022 - 0.006 * u, segs=10, mat=mat_alum
    )

    prop = join_meshes_to_prop(parts, "Prop_ExecChair")
    # Preserve swivel column axis at X=0, Y=0 and exact caster bottom Z=0.000!
    mn, mx = world_bounds_of_objs([prop])
    prop.data.transform(Matrix.Translation(Vector((0.0, 0.0, -mn.z))))
    prop.location = (0.0, 0.0, 0.0)
    prop.data.update()
    tris = get_mesh_tri_count(prop)
    kept.append(prop)
    return prop, tris


def build_ultrabook(kept, screen_img):
    """
    Anodized Brushed-Aluminum CNC Unibody Ultrabook (Prop_Ultrabook, ~0.344m x 0.236m).
    Blender Z-up: front edge (trackpad) at -Y (glTF +Z), rear hinge & open lid (108 deg) at +Y (glTF -Z), seated flush at Z=0.
    """
    parts = []

    mat_body = make_pbr_mat(
        "Mat_Ultrabook_Alum", (0.30, 0.33, 0.37),
        metallic=0.84, roughness=0.35, specular=0.52
    )
    mat_dark_alum = make_pbr_mat(
        "Mat_Ultrabook_DarkAlum", (0.068, 0.074, 0.084),
        metallic=0.72, roughness=0.38, specular=0.45
    )
    mat_keycap = make_pbr_mat(
        "Mat_Ultrabook_Keycap", (0.028, 0.030, 0.036),
        metallic=0.04, roughness=0.46, specular=0.42
    )
    mat_trackpad = make_pbr_mat(
        "Mat_Ultrabook_Trackpad", (0.36, 0.39, 0.43),
        metallic=0.45, roughness=0.16, clearcoat=0.65, clearcoat_rough=0.10, specular=0.55
    )
    mat_bezel = make_pbr_mat(
        "Mat_Ultrabook_Bezel", (0.015, 0.018, 0.024),
        metallic=0.06, roughness=0.08, clearcoat=0.90, clearcoat_rough=0.06, specular=0.60
    )
    mat_rubber = make_pbr_mat(
        "Mat_Ultrabook_Rubber", (0.022, 0.024, 0.028),
        metallic=0.0, roughness=0.82
    )

    # Display screen material mapped with crisp pitch-deck texture (calibrated below bloom threshold!)
    mat_screen = make_pbr_mat(
        "Mat_Ultrabook_Screen", (0.08, 0.10, 0.14),
        metallic=0.04, roughness=0.14, clearcoat=0.45, clearcoat_rough=0.12
    )
    nt = mat_screen.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex_s = nt.nodes.new("ShaderNodeTexImage")
    tex_s.image = screen_img
    nt.links.new(tex_s.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(tex_s.outputs["Color"], bsdf.inputs["Emission Color"])
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.20

    # 1. 4 Micro Rubber Feet (Z=0.000..0.0022)
    for fx in (-0.142, 0.142):
        for fy in (-0.092, 0.092):
            _add_cyl(parts, f"Foot_{fx:+.2f}_{fy:+.2f}", 0.009, 0.008, 0.0022, 10, loc=(fx, fy, 0.0011), mat=mat_rubber)

    # 2. Chamfered CNC Aluminum Unibody Base Deck (0.344m x 0.236m x 0.0125m)
    _add_beveled_box(
        parts, "ChassisLower", (0.344, 0.236, 0.0118),
        (0.0, 0.0, 0.0078), bevel_w=0.0042, bevel_seg=3, mat=mat_body
    )
    # Recessed front thumb-lift notch + side speaker micro-grille strips + USB-C port slots on right (+X) & left (-X) flanks
    _add_beveled_box(parts, "ThumbNotch", (0.068, 0.012, 0.0042), (0.0, -0.115, 0.0125), bevel_w=0.0015, mat=mat_dark_alum)
    for sx in (-0.155, 0.155):
        _add_beveled_box(parts, f"SpeakerGrille_{sx:+.2f}", (0.018, 0.096, 0.0014), (sx, 0.020, 0.0138), bevel_w=0.0004, mat=mat_dark_alum)
    for py in (0.068, 0.048):
        _add_beveled_box(parts, f"UsbcPortR_{py:.2f}", (0.003, 0.0095, 0.0036), (0.1715, py, 0.0076), bevel_w=0.0010, mat=mat_keycap)
        _add_beveled_box(parts, f"UsbcPortL_{py:.2f}", (0.003, 0.0095, 0.0036), (-0.1715, py, 0.0076), bevel_w=0.0010, mat=mat_keycap)

    # 3. Recessed Dark Keyboard Well + Sculpted 3D Chiclet Keycap Array
    _add_beveled_box(parts, "KeyboardWell", (0.284, 0.110, 0.0022), (0.0, 0.022, 0.0134), bevel_w=0.0008, mat=mat_dark_alum)
    bm_keys = bmesh.new()
    # 5 rows of chiclet keycaps (function row + 3 alpha rows + spacebar/modifier row)
    row_specs = [
        (0.068, 0.0095, 13, 0.0195),   # Function row
        (0.050, 0.0155, 13, 0.0195),   # Number row
        (0.031, 0.0155, 13, 0.0195),   # QWERTY row
        (0.012, 0.0155, 12, 0.0212),   # Home row
        (-0.007, 0.0155, 11, 0.0230),  # Shift row
    ]
    for ry, kh, n_cols, step_x in row_specs:
        kw = step_x - 0.0026
        x_start = -((n_cols - 1) * step_x) * 0.5
        for c in range(n_cols):
            kx = x_start + c * step_x
            res = bmesh.ops.create_cube(bm_keys, size=1.0)
            bmesh.ops.scale(bm_keys, vec=Vector((kw, kh, 0.0022)), verts=res["verts"])
            bmesh.ops.translate(bm_keys, vec=Vector((kx, ry, 0.0148)), verts=res["verts"])
    # Bottom row with wide center spacebar + left/right modifier keys
    bot_keys = [
        (-0.122, 0.026), (-0.092, 0.026), (-0.062, 0.026),
        (0.000, 0.092),
        (0.062, 0.026), (0.092, 0.026), (0.122, 0.026),
    ]
    for kx, kw in bot_keys:
        res = bmesh.ops.create_cube(bm_keys, size=1.0)
        bmesh.ops.scale(bm_keys, vec=Vector((kw, 0.0155, 0.0022)), verts=res["verts"])
        bmesh.ops.translate(bm_keys, vec=Vector((kx, -0.026, 0.0148)), verts=res["verts"])
    bmesh.ops.recalc_face_normals(bm_keys, faces=bm_keys.faces)
    k_mesh = bpy.data.meshes.new("Keycaps_Mesh")
    bm_keys.to_mesh(k_mesh)
    bm_keys.free()
    k_obj = bpy.data.objects.new("Keycaps", k_mesh)
    k_obj.data.materials.append(mat_keycap)
    bpy.context.collection.objects.link(k_obj)
    parts.append(k_obj)

    # 4. Glass Trackpad Recess + Micro Chamfer Border
    _add_beveled_box(parts, "TrackpadRim", (0.126, 0.080, 0.0014), (0.0, -0.074, 0.0135), bevel_w=0.0006, mat=mat_dark_alum)
    _add_beveled_box(parts, "TrackpadGlass", (0.122, 0.076, 0.0016), (0.0, -0.074, 0.0138), bevel_w=0.0006, mat=mat_trackpad)

    # 5. Barrel Clutch Hinge Cylinder at Rear (+Y = 0.111)
    _add_cyl(parts, "HingeCylinder", 0.0062, 0.0062, 0.256, 14,
             loc=(0.0, 0.111, 0.0145), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_dark_alum)

    # 6. Thin-Bezel Open Display Lid (108 degrees open: tilted 18 degrees backward from vertical!)
    lid_w = 0.342
    lid_h = 0.226
    lid_thick = 0.0052
    tilt_back = math.radians(18.0)  # 90 + 18 = 108 deg open angle
    hinge_y = 0.112
    hinge_z = 0.0155
    # Lid local center along tilted axis (+Y = back, +Z = up)
    cy = hinge_y + math.sin(tilt_back) * (lid_h * 0.5)
    cz = hinge_z + math.cos(tilt_back) * (lid_h * 0.5)
    _add_beveled_box(
        parts, "DisplayShell", (lid_w, lid_thick, lid_h),
        (0.0, cy, cz), rot=(-tilt_back, 0.0, 0.0), bevel_w=0.0020, bevel_seg=2, mat=mat_body
    )
    # Glossy black glass bezel frame facing front (-Y)
    ny_f = -math.cos(tilt_back)
    nz_f = math.sin(tilt_back)
    _add_beveled_box(
        parts, "DisplayGlassBezel", (lid_w - 0.006, 0.0014, lid_h - 0.006),
        (0.0, cy + ny_f * (lid_thick * 0.5 + 0.0004), cz + nz_f * (lid_thick * 0.5 + 0.0004)),
        rot=(-tilt_back, 0.0, 0.0), bevel_w=0.0005, mat=mat_bezel
    )
    # Active screen plane with exact UV mapping (thin 6mm side/top bezels, 11mm chin bezel)
    scr_w = lid_w - 0.016
    scr_h = lid_h - 0.022
    scr_mid_along = lid_h * 0.5 + 0.003
    s_cy = hinge_y + math.sin(tilt_back) * scr_mid_along + ny_f * (lid_thick * 0.5 + 0.0014)
    s_cz = hinge_z + math.cos(tilt_back) * scr_mid_along + nz_f * (lid_thick * 0.5 + 0.0014)
    up_y = math.sin(tilt_back)
    up_z = math.cos(tilt_back)
    # Quad corners facing -Y (viewer/founder): BL, BR, TR, TL so image reads left-to-right!
    bl = (-scr_w * 0.5, s_cy - up_y * (scr_h * 0.5), s_cz - up_z * (scr_h * 0.5))
    br = ( scr_w * 0.5, s_cy - up_y * (scr_h * 0.5), s_cz - up_z * (scr_h * 0.5))
    tr = ( scr_w * 0.5, s_cy + up_y * (scr_h * 0.5), s_cz + up_z * (scr_h * 0.5))
    tl = (-scr_w * 0.5, s_cy + up_y * (scr_h * 0.5), s_cz + up_z * (scr_h * 0.5))
    _add_uv_quad(parts, "DisplayScreen", (bl, br, tr, tl), mat=mat_screen)
    # Subtle micro webcam dot at top center bezel
    cam_along = lid_h - 0.006
    _add_cyl(
        parts, "WebcamLens", 0.0020, 0.0020, 0.0012, 10,
        loc=(0.0, hinge_y + math.sin(tilt_back) * cam_along + ny_f * (lid_thick * 0.5 + 0.0012),
             hinge_z + math.cos(tilt_back) * cam_along + nz_f * (lid_thick * 0.5 + 0.0012)),
        rot=(math.pi * 0.5 - tilt_back, 0.0, 0.0), mat=mat_dark_alum
    )

    prop = join_meshes_to_prop(parts, "Prop_Ultrabook")
    # Keep X=0, Y=0 at keyboard chassis center (so cable port coordinates remain exact!) and seat feet at Z=0.0
    mn, mx = world_bounds_of_objs([prop])
    prop.data.transform(Matrix.Translation(Vector((0.0, 0.0, -mn.z))))
    prop.location = (0.0, 0.0, 0.0)
    prop.data.update()
    tris = get_mesh_tri_count(prop)
    kept.append(prop)
    return prop, tris


def build_ceramic_mug(kept):
    """
    Artisanal Two-Tone Stoneware Coffee Mug + Beveled Slate/Cork Coaster (Prop_CeramicMug).
    Thick beveled ceramic wall, curved sculpted ear handle, glossy dark espresso meniscus (roughness 0.06).
    """
    parts = []

    mat_coaster_cork = make_pbr_mat(
        "Mat_Mug_CoasterCork", (0.34, 0.23, 0.14),
        metallic=0.0, roughness=0.86, specular=0.25
    )
    mat_coaster_slate = make_pbr_mat(
        "Mat_Mug_CoasterSlate", (0.068, 0.072, 0.080),
        metallic=0.04, roughness=0.64, specular=0.38
    )
    mat_raw_clay = make_pbr_mat(
        "Mat_Mug_RawClay", (0.38, 0.30, 0.23),
        metallic=0.0, roughness=0.78, specular=0.28
    )
    mat_glaze = make_pbr_mat(
        "Mat_Mug_Glaze", (0.64, 0.61, 0.56),
        metallic=0.02, roughness=0.24, clearcoat=0.42, clearcoat_rough=0.18, specular=0.52
    )
    mat_coffee = make_pbr_mat(
        "Mat_Mug_Coffee", (0.032, 0.014, 0.006),
        metallic=0.02, roughness=0.06, clearcoat=1.0, clearcoat_rough=0.04, specular=0.65
    )
    mat_crema = make_pbr_mat(
        "Mat_Mug_Crema", (0.28, 0.14, 0.055),
        metallic=0.0, roughness=0.22, clearcoat=0.65, clearcoat_rough=0.14, specular=0.50
    )

    segs = 32
    # 1. Beveled Cork-Backed Natural Slate Coaster (Z=0.000..0.0075m)
    _add_cyl(parts, "CoasterCorkPad", 0.050, 0.051, 0.0026, segs, loc=(0.0, 0.0, 0.0013), mat=mat_coaster_cork)
    coaster_prof = [
        (0.0515, 0.0024),
        (0.0525, 0.0046),
        (0.0500, 0.0072),
        (0.0445, 0.0074),
        (0.0425, 0.0060),
        (0.0010, 0.0060),
    ]
    c_grid = []
    for i in range(segs):
        a = (i / float(segs)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        c_grid.append([Vector((ca * r, sa * r, z)) for r, z in coaster_prof])
    c_grid.append(c_grid[0])
    _add_loft_surface(parts, "CoasterSlateTop", c_grid, mat=mat_coaster_slate, smooth=True, flip=True)

    # 2. Lower Unglazed Speckled Raw Clay Foot Band (Z=0.006..0.028m)
    clay_prof = [
        (0.001, 0.0060),
        (0.0335, 0.0060),
        (0.0372, 0.0095),
        (0.0398, 0.0200),
        (0.0405, 0.0285),
    ]
    cl_grid = []
    for i in range(segs):
        a = (i / float(segs)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        cl_grid.append([Vector((ca * r, sa * r, z)) for r, z in clay_prof])
    cl_grid.append(cl_grid[0])
    _add_loft_surface(parts, "MugRawFoot", cl_grid, mat=mat_raw_clay, smooth=True, flip=True)

    # 3. Thick-Walled Satin-Glazed Stoneware Mug Body & Hollow Interior (Z=0.028..0.098m, 4.5mm beveled lip!)
    glaze_prof = [
        (0.0405, 0.0280),
        (0.0414, 0.0520),
        (0.0418, 0.0820),
        (0.0414, 0.0940),
        (0.0396, 0.0978),
        (0.0372, 0.0982),
        (0.0352, 0.0962),
        (0.0348, 0.0840),
        (0.0340, 0.0240),
        (0.0290, 0.0170),
        (0.0010, 0.0165),
    ]
    gl_grid = []
    for i in range(segs):
        a = (i / float(segs)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        gl_grid.append([Vector((ca * r, sa * r, z)) for r, z in glaze_prof])
    gl_grid.append(gl_grid[0])
    _add_loft_surface(parts, "MugGlazeBody", gl_grid, mat=mat_glaze, smooth=True, flip=True)

    # 4. Sculpted Curved Ceramic Ear Handle (smoothly flared into mug wall at top & bottom!)
    handle_pts = []
    n_h = 15
    for i in range(n_h):
        u = i / float(n_h - 1)
        ang = (u - 0.5) * math.pi * 1.06
        hx = 0.039 + math.cos(ang) * 0.0265
        hz = 0.058 + math.sin(ang) * 0.0265
        handle_pts.append((hx, 0.0, hz))
    _add_tube_sweep(
        parts, "MugEarHandle", handle_pts,
        radius_fn=lambda u: 0.0056 + 0.0022 * ((2.0 * u - 1.0) ** 4),
        segs=10, mat=mat_glaze, cap=False
    )

    # 5. Glossy Dark Espresso Surface with Subtle Meniscus & Thin Golden Crema Ring (Z=0.081m)
    cof_prof = [
        (0.0010, 0.0805),
        (0.0180, 0.0806),
        (0.0295, 0.0810),
        (0.0346, 0.0824),
    ]
    cf_grid = []
    for i in range(segs):
        a = (i / float(segs)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        cf_grid.append([Vector((ca * r, sa * r, z)) for r, z in cof_prof])
    cf_grid.append(cf_grid[0])
    _add_loft_surface(parts, "EspressoMeniscus", cf_grid, mat=mat_coffee, smooth=True, flip=False)

    # Delicate crema meniscus ring hugging the inner ceramic wall
    crema_pts = []
    for i in range(segs + 1):
        a = (i / float(segs)) * math.pi * 2.0
        crema_pts.append((math.cos(a) * 0.0332, math.sin(a) * 0.0332, 0.0818))
    _add_tube_sweep(parts, "EspressoCremaRing", crema_pts, radius_fn=0.0014, segs=6, mat=mat_crema, cap=False)

    prop = join_meshes_to_prop(parts, "Prop_CeramicMug")
    # Keep centered on coaster axis (X=0, Y=0) with cork bottom flush at Z=0.000
    mn, mx = world_bounds_of_objs([prop])
    prop.data.transform(Matrix.Translation(Vector((0.0, 0.0, -mn.z))))
    prop.location = (0.0, 0.0, 0.0)
    prop.data.update()
    tris = get_mesh_tri_count(prop)
    kept.append(prop)
    return prop, tris


def build_pitch_binder(kept, cover_img):
    """
    Printed Investor Pitch Deck (30 slightly fanned matte ivory sheets + twin-wire spine)
    + Tapered Anodized Rollerball/Fountain Pen resting beside it (Prop_PitchBinder).
    Landscape 0.285m x 0.214m, seated flush at Z=0.000.
    """
    parts = []

    mat_cover = make_pbr_mat(
        "Mat_Binder_Cover", (0.90, 0.88, 0.84),
        metallic=0.0, roughness=0.62, specular=0.35
    )
    nt = mat_cover.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex_c = nt.nodes.new("ShaderNodeTexImage")
    tex_c.image = cover_img
    nt.links.new(tex_c.outputs["Color"], bsdf.inputs["Base Color"])

    mat_paper_a = make_pbr_mat("Mat_Binder_PaperIvory", (0.89, 0.87, 0.82), metallic=0.0, roughness=0.84, specular=0.22)
    mat_paper_b = make_pbr_mat("Mat_Binder_PaperEdge", (0.81, 0.78, 0.73), metallic=0.0, roughness=0.88, specular=0.20)
    mat_backboard = make_pbr_mat("Mat_Binder_BackBoard", (0.09, 0.11, 0.15), metallic=0.04, roughness=0.68, specular=0.32)
    mat_wire = make_pbr_mat("Mat_Binder_WireSpine", (0.032, 0.036, 0.044), metallic=0.82, roughness=0.30, specular=0.55)
    mat_pen_barrel = make_pbr_mat("Mat_Binder_PenGunmetal", (0.042, 0.048, 0.058), metallic=0.78, roughness=0.28, clearcoat=0.35, clearcoat_rough=0.18)
    mat_pen_brass = make_pbr_mat("Mat_Binder_PenBrass", (0.78, 0.58, 0.26), metallic=0.94, roughness=0.20, specular=0.65)

    deck_w = 0.284
    deck_d = 0.212
    # 1. Heavy matte charcoal backing card (Z=0.000..0.0018)
    _add_beveled_box(parts, "DeckBackBoard", (deck_w, deck_d, 0.0018), (0.0, 0.0, 0.0009), bevel_w=0.0006, mat=mat_backboard)

    # 2. 6 Micro-Stepped Slightly Fanned Paper Strata representing ~30 matte ivory sheets (Z=0.0018..0.0114)
    fan_offsets = [
        (0.0000,  0.0000,  0.000),
        (0.0012, -0.0008,  0.008),
        (0.0006,  0.0010, -0.006),
        (0.0018, -0.0012,  0.012),
        (0.0009,  0.0006, -0.004),
        (0.0016, -0.0005,  0.009),
    ]
    for si, (dx, dy, rz) in enumerate(fan_offsets):
        sz = 0.0018 + (si + 0.5) * 0.0016
        mat_s = mat_paper_a if (si % 2 == 0) else mat_paper_b
        _add_beveled_box(
            parts, f"PaperStrata_{si}", (deck_w - 0.002, deck_d - 0.002, 0.0015),
            (dx, dy, sz), rot=(0.0, 0.0, rz), bevel_w=0.0004, bevel_seg=1, mat=mat_s, smooth=False
        )

    # 3. Printed Top Cover Sheet with Subtle Natural Paper Curl & Crisp Cover Graphics (Z=0.0118m)
    cover_grid = []
    for r in range(5):
        v = r / 4.0
        py = -deck_d * 0.5 + v * deck_d
        row = []
        for c in range(7):
            u = c / 6.0
            px = -deck_w * 0.5 + u * deck_w
            # Tiny 1.2mm organic lift at right edge so the printed cover catches realistic light
            curl_z = 0.0117 + 0.0012 * (u ** 3) * (0.4 + 0.6 * abs(v - 0.5) * 2.0)
            row.append(Vector((px + 0.001, py, curl_z)))
        cover_grid.append(row)
    _add_uv_loft(parts, "DeckTopCover", cover_grid, uv_scale=(1.0, 1.0), mat=mat_cover, flip=False)

    # 4. Twin Black Wire-O Binding Rings along Left Spine (X = -deck_w*0.5 = -0.142)
    n_rings = 11
    for ri in range(n_rings):
        ry = -0.090 + (ri / float(n_rings - 1)) * 0.180
        for r_off in (-0.0026, 0.0026):
            ring_pts = []
            for s in range(11):
                ang = (s / 10.0) * math.pi * 2.0
                rx = -deck_w * 0.5 - 0.001 + math.cos(ang) * 0.0085
                rz = 0.0072 + math.sin(ang) * 0.0072
                ring_pts.append((rx, ry + r_off, max(0.0008, rz)))
            _add_tube_sweep(parts, f"WireRing_{ri}_{r_off:+.3f}", ring_pts, radius_fn=0.0010, segs=6, mat=mat_wire, cap=False)

    # 5. Tapered Anodized Gunmetal & Brushed Brass Executive Rollerball Pen resting casually beside right edge
    pen_parts = []
    pen_segs = 14
    # Lathed pen body along X axis centered at (0,0,0), total length ~0.140m
    pen_prof_gun = [
        (-0.070, 0.0010), (-0.068, 0.0046), (-0.056, 0.0056), (-0.014, 0.0062),
        ( 0.018, 0.0060), ( 0.044, 0.0054),
    ]
    pg_grid = []
    for i in range(pen_segs):
        a = (i / float(pen_segs)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        pg_grid.append([Vector((px, ca * r, sa * r)) for px, r in pen_prof_gun])
    pg_grid.append(pg_grid[0])
    _add_loft_surface(pen_parts, "PenBarrel", pg_grid, mat=mat_pen_barrel, smooth=True)

    # Brushed brass tapered tip cone + center accent ring + top finial + angled pocket clip
    pen_prof_tip = [
        (0.044, 0.0054), (0.052, 0.0046), (0.065, 0.0018), (0.070, 0.0005)
    ]
    pt_grid = []
    for i in range(pen_segs):
        a = (i / float(pen_segs)) * math.pi * 2.0
        ca, sa = math.cos(a), math.sin(a)
        pt_grid.append([Vector((px, ca * r, sa * r)) for px, r in pen_prof_tip])
    pt_grid.append(pt_grid[0])
    _add_loft_surface(pen_parts, "PenBrassTip", pt_grid, mat=mat_pen_brass, smooth=True)
    _add_cyl(pen_parts, "PenBrassRing", 0.0064, 0.0064, 0.0055, pen_segs, loc=(-0.014, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_pen_brass)
    _add_cyl(pen_parts, "PenBrassFinial", 0.0048, 0.0042, 0.0040, pen_segs, loc=(-0.069, 0.0, 0.0), rot=(0.0, math.pi * 0.5, 0.0), mat=mat_pen_brass)
    _add_beveled_box(pen_parts, "PenBrassClip", (0.044, 0.0024, 0.0024), (-0.042, 0.0, 0.0074), bevel_w=0.0006, mat=mat_pen_brass)

    # Bake each pen sub-part's local location/rotation into its mesh BEFORE applying pen_mat!
    bpy.context.view_layer.update()
    pen_mat = Matrix.Translation(Vector((0.162, -0.018, 0.0064))) @ Euler((0.0, 0.0, 1.34), "XYZ").to_matrix().to_4x4()
    for po in pen_parts:
        bake_world_transform_into_mesh(po)
        po.data.transform(pen_mat)
        po.data.update()
        parts.append(po)

    prop = join_meshes_to_prop(parts, "Prop_PitchBinder")
    mn, mx = world_bounds_of_objs([prop])
    prop.data.transform(Matrix.Translation(Vector((0.0, 0.0, -mn.z))))
    prop.location = (0.0, 0.0, 0.0)
    prop.data.update()
    tris = get_mesh_tri_count(prop)
    kept.append(prop)
    return prop, tris


def build_table_grommet(kept):
    """
    Recessed Brushed-Brass Conference Table Power/Data Grommet Box + Braided USB-C Cable (Prop_TableGrommet).
    Origin (0,0,0) is centered on the brass bezel at tabletop Z=0.000.
    Braided cable arcs cleanly from the grommet brush seal to (-0.348, -0.068) in Blender coords (glTF (-0.348, +0.068))
    to plug directly into Prop_Ultrabook's right-rear USB-C Thunderbolt port!
    """
    parts = []

    mat_brass = make_pbr_mat(
        "Mat_Grommet_Brass", (0.74, 0.56, 0.28),
        metallic=0.92, roughness=0.24, specular=0.62
    )
    mat_recess = make_pbr_mat(
        "Mat_Grommet_Recess", (0.022, 0.025, 0.030),
        metallic=0.22, roughness=0.58, specular=0.35
    )
    mat_outlet = make_pbr_mat(
        "Mat_Grommet_Outlet", (0.045, 0.048, 0.055),
        metallic=0.08, roughness=0.44, specular=0.40
    )
    mat_slot = make_pbr_mat(
        "Mat_Grommet_SlotDark", (0.008, 0.009, 0.012),
        metallic=0.0, roughness=0.90
    )
    mat_chrome = make_pbr_mat(
        "Mat_Grommet_Chrome", (0.80, 0.82, 0.86),
        metallic=0.95, roughness=0.16, specular=0.65
    )
    mat_cable = make_pbr_mat(
        "Mat_Grommet_BraidedCable", (0.052, 0.056, 0.064),
        metallic=0.04, roughness=0.76, specular=0.32
    )
    mat_led = make_pbr_mat(
        "Mat_Grommet_LinkLed", (0.12, 0.65, 0.34),
        metallic=0.0, roughness=0.25, emission=(0.18, 0.82, 0.42), emission_strength=0.45
    )

    # 1. Flush Beveled Brushed-Brass Perimeter Bezel Frame (4 mitered bars forming open center bay!)
    outer_w, outer_d = 0.244, 0.124
    bar_t = 0.015
    frame_h = 0.0052
    # Front & Rear brass rim rails
    for sy in (-1.0, 1.0):
        _add_beveled_box(
            parts, f"GrommetRimY_{sy:+.0f}", (outer_w, bar_t, frame_h),
            (0.0, sy * (outer_d * 0.5 - bar_t * 0.5), frame_h * 0.5), bevel_w=0.0018, bevel_seg=2, mat=mat_brass
        )
    # Left & Right brass rim rails
    for sx in (-1.0, 1.0):
        _add_beveled_box(
            parts, f"GrommetRimX_{sx:+.0f}", (bar_t, outer_d - bar_t * 2.0, frame_h),
            (sx * (outer_w * 0.5 - bar_t * 0.5), 0.0, frame_h * 0.5), bevel_w=0.0018, bevel_seg=2, mat=mat_brass
        )

    # 2. Recessed Dark Anodized Bay Floor & Angled Power/Data Module Plate
    _add_beveled_box(parts, "GrommetBayBase", (outer_w - bar_t * 1.8, outer_d - bar_t * 1.8, 0.0016),
                     (0.0, 0.0, 0.0009), bevel_w=0.0004, mat=mat_recess)
    # Half-open brushed-brass hinged flip lid on the back (+Y) half revealing the recessed outlets
    _add_beveled_box(
        parts, "GrommetFlipLid", (outer_w - bar_t * 2.2, 0.044, 0.0038),
        (0.0, 0.032, 0.015), rot=(-0.48, 0.0, 0.0), bevel_w=0.0012, mat=mat_brass
    )
    # Dark nylon brush-seal strip along front lip for cable passthrough
    _add_beveled_box(parts, "GrommetBrushStrip", (outer_w - bar_t * 2.2, 0.014, 0.0030),
                     (0.0, -0.040, 0.0022), bevel_w=0.0006, mat=mat_slot)

    # 3. Two Recessed US 3-Prong AC Duplex Outlets + RJ45 Ethernet Jack + Dual USB-C Ports
    for ox in (-0.068, -0.018):
        _add_beveled_box(parts, f"AcFace_{ox:+.3f}", (0.036, 0.034, 0.0026), (ox, -0.004, 0.0024), bevel_w=0.0006, mat=mat_outlet)
        # Neutral slot (longer), hot slot, and ground hole
        _add_beveled_box(parts, f"AcNeutral_{ox:+.3f}", (0.0032, 0.011, 0.0012), (ox - 0.0065, -0.001, 0.0036), bevel_w=0.0003, mat=mat_slot)
        _add_beveled_box(parts, f"AcHot_{ox:+.3f}", (0.0032, 0.009, 0.0012), (ox + 0.0065, -0.001, 0.0036), bevel_w=0.0003, mat=mat_slot)
        _add_cyl(parts, f"AcGround_{ox:+.3f}", 0.0028, 0.0028, 0.0012, 8, loc=(ox, -0.011, 0.0036), mat=mat_slot)

    # RJ45 Ethernet Module + tiny emerald link status lens
    _add_beveled_box(parts, "Rj45Bezel", (0.030, 0.034, 0.0026), (0.030, -0.004, 0.0024), bevel_w=0.0006, mat=mat_outlet)
    _add_beveled_box(parts, "Rj45Port", (0.013, 0.014, 0.0014), (0.030, -0.004, 0.0036), bevel_w=0.0003, mat=mat_slot)
    _add_beveled_box(parts, "Rj45Led", (0.0035, 0.0025, 0.0014), (0.039, 0.005, 0.0036), bevel_w=0.0003, mat=mat_led)

    # Dual USB-C PD Charging Ports with Chrome Collars
    _add_beveled_box(parts, "UsbcModule", (0.034, 0.034, 0.0026), (0.074, -0.004, 0.0024), bevel_w=0.0006, mat=mat_outlet)
    for uy in (-0.010, 0.004):
        _add_beveled_box(parts, f"UsbcCollar_{uy:+.3f}", (0.012, 0.0055, 0.0014), (0.074, uy, 0.0036), bevel_w=0.0005, mat=mat_chrome)
        _add_beveled_box(parts, f"UsbcHole_{uy:+.3f}", (0.009, 0.0030, 0.0016), (0.074, uy, 0.0038), bevel_w=0.0003, mat=mat_slot)

    # 4. Braided Fabric USB-C Cable sweeping cleanly across the walnut table into Prop_Ultrabook's right-rear USB-C port!
    # Grommet mounted at (-0.56, 0.750, -0.06); Ultrabook at (-1.04, 0.750, 0.14) rotY=0.42 -> port at local Blender (-0.348, -0.068, 0.0076)
    cable_ctrl = [
        Vector((0.066, -0.010, 0.0040)),
        Vector((0.056, -0.042, 0.0068)),
        Vector((0.018, -0.082, 0.0035)),
        Vector((-0.055, -0.095, 0.0033)),
        Vector((-0.142, -0.088, 0.0033)),
        Vector((-0.228, -0.076, 0.0033)),
        Vector((-0.296, -0.068, 0.0042)),
        Vector((-0.332, -0.068, 0.0074)),
    ]
    # Catmull-Rom smooth interpolation for lifelike braided cord drape
    cable_pts = []
    for seg_i in range(len(cable_ctrl) - 1):
        p0 = cable_ctrl[max(0, seg_i - 1)]
        p1 = cable_ctrl[seg_i]
        p2 = cable_ctrl[seg_i + 1]
        p3 = cable_ctrl[min(len(cable_ctrl) - 1, seg_i + 2)]
        steps = 4
        for st in range(steps):
            t = st / float(steps)
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            pt.z = max(0.0032, pt.z)
            cable_pts.append(pt)
    cable_pts.append(cable_ctrl[-1])
    _add_tube_sweep(parts, "BraidedUsbcCable", cable_pts, radius_fn=0.0031, segs=8, mat=mat_cable, cap=True)

    # Anodized aluminum USB-C connector boot & metallic tongue at Ultrabook entry end
    _add_beveled_box(
        parts, "UsbcPlugBoot", (0.022, 0.0115, 0.0068),
        (-0.338, -0.068, 0.0076), rot=(0.0, 0.0, -0.34), bevel_w=0.0020, mat=mat_chrome
    )
    _add_beveled_box(
        parts, "UsbcStrainRelief", (0.012, 0.0075, 0.0062),
        (-0.324, -0.068, 0.0068), rot=(0.0, 0.0, -0.22), bevel_w=0.0015, mat=mat_outlet
    )

    prop = join_meshes_to_prop(parts, "Prop_TableGrommet")
    # Preserve grommet frame origin (0, 0) and exact flush tabletop bottom Z=0.000
    mn, mx = world_bounds_of_objs([prop])
    prop.data.transform(Matrix.Translation(Vector((0.0, 0.0, -mn.z))))
    prop.location = (0.0, 0.0, 0.0)
    prop.data.update()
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
            f"act2_props.glb exceeded 1.00 MiB budget: {sz:,} bytes ({sz / (1024 * 1024):.3f} MB)"
        )
    return sz


def main():
    clear_scene()
    kept = []
    report = []

    # Procedural textures for Round 15 sculpted boardroom props
    leather_nor_img = _make_leather_normal_image()
    screen_img = _make_ultrabook_screen_image()
    cover_img = _make_pitch_cover_image()

    # Boardroom props: sculpted Blender executive micro-geometry (Round 15) + Poly Haven stationery accents
    p, t = build_exec_chair(kept, leather_nor_img)
    report.append((p.name, t, p.dimensions))

    p, t = build_ultrabook(kept, screen_img)
    report.append((p.name, t, p.dimensions))

    p, t = build_ceramic_mug(kept)
    report.append((p.name, t, p.dimensions))

    p, t = build_pitch_binder(kept, cover_img)
    report.append((p.name, t, p.dimensions))

    p, t = build_table_grommet(kept)
    report.append((p.name, t, p.dimensions))

    p, t = build_office_notepads(kept)
    report.append((p.name, t, p.dimensions))

    (p_stat, t_stat), (p_pen, t_pen) = build_stationery_and_pen(kept)
    report.append((p_stat.name, t_stat, p_stat.dimensions))
    if p_pen:
        report.append((p_pen.name, t_pen, p_pen.dimensions))

    # Real scanned clipboard (0.23m x 0.34m; shared with Home Supply Depot Lot)
    p, t = build_standard_prop(
        kept, "clipboard/clipboard.gltf", "Prop_Clipboard",
        target_scale=1.0, max_tris=2200
    )
    report.append((p.name, t, p.dimensions))

    # Home Supply Depot Lot props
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
