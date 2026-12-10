"""
First-person hands and forearms for the Act 1 garage (not wired into the game yet).

A MakeHuman hm08 body (man of about 38, plant-floor build) cut at mid-forearm, skinned to the same
forearm, wrist and finger bones as the crew rig, with a 2K skin atlas of just the visible skin.

    BLENDER_USER_RESOURCES=/home/tim/projects/epiphany-assets/mpfb2_studio/blender_user \
        blender --background --python tools/blender/fp_hands.py

Writes assets/fp_hands.glb. Set FP_HANDS_PREVIEW=/path/prefix to also save a Cycles CPU close-up.
"""
import importlib.util
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_spec = importlib.util.spec_from_file_location("crew_workers", os.path.join(HERE, "crew_workers.py"))
cw = importlib.util.module_from_spec(_spec)
sys.modules["crew_workers"] = cw
_spec.loader.exec_module(cw)
import human_poses  # noqa: E402
import mpfb2_humans as H  # noqa: E402

OUT_GLB = os.path.join(cw.REPO_ROOT, "assets", "fp_hands.glb")
KEEP_BONES = ("lowerarm", "wrist", "metacarpal", "finger")
SPEC = {
    "name": "fp_hands", "key": "fp_hands", "skin_key": "fp_mechanic", "height": 1.80,
    "macro": {"gender": 1.0, "age": 0.60, "muscle": 0.72, "weight": 0.56, "proportions": 0.55,
              "race": {"caucasian": 1.0, "asian": 0.0, "african": 0.0}},
    "details": {"l-lowerarm-muscle-incr": 0.5, "r-lowerarm-muscle-incr": 0.5},
    "skin": "middleage_caucasian_male", "skin_tint": (0.93, 0.86, 0.80), "skin_gamma": 1.18,
}


def build():
    H.mpfb()
    cw.reset_scene()
    api = H.mpfb()
    body, rig = H.create_body(SPEC)
    api["target"].bake_targets(body)
    # Relaxed open hands as the bind pose; this also records the finger axes the grip clips need.
    for side in (H.LEFT, H.RIGHT):
        human_poses.curl_fingers(rig, side, (0.18, 0.24, 0.30, 0.36), thumb=0.15)
    # This asset fills the screen, so smooth the silhouette: two subdivision levels (after skinning).
    sub = body.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 2
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    order = [b.name for b in rig.data.bones if H.exported_bone(b.name)]
    fold = {}
    for b in rig.data.bones:
        anc = b
        while not H.exported_bone(anc.name):
            anc = anc.parent
        fold[b.name] = order.index(anc.name)
    rig_bones = {"order": order, "fold": fold}
    part = H.capture_part(body, dg, 1.0, "skin", rig_bones)

    # Keep each arm from mid-forearm to the fingertips.
    dist = -np.ones(len(part["pos"]), np.float32)
    for side, bi in ((H.LEFT, 4), (H.RIGHT, 6)):
        elbow = np.array(rig.matrix_world @ rig.pose.bones["lowerarm01." + side].head, np.float32)
        wrist = np.array(rig.matrix_world @ rig.pose.bones["wrist." + side].head, np.float32)
        axis = wrist - elbow
        length = float(np.linalg.norm(axis))
        proj = (part["pos"] - elbow) @ (axis / length)
        arm = part["w"][:, bi] > 0.5
        dist[arm] = proj[arm] - 0.42 * length
    H.clip_part(part, dist)

    shared = {"skin_res": 2048, "q_skin": 90, "tex_scale": 2}
    part["_islands"] = H.uv_islands(part)
    mats = [H.build_skin_atlas(cw, SPEC, part, part["keep"].copy(), shared)]
    part["mat"][:] = 0
    H.bake_ao([part])

    root = cw.make_empty("fp_hands", loc_g=(0.0, 0.0, 0.0))
    bpy.data.objects.remove(body, do_unlink=True)
    arm_obj = H.finalize_rig(rig, SPEC, 1.0, 0.0, root)
    # Drop every bone that is not part of a forearm or hand; the two forearm control bones stay.
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones
    for b in list(eb):
        if b.name.startswith(KEEP_BONES) or b.name in ("root_bone", "forearm_l", "forearm_r"):
            continue
        for ch in b.children:
            ch.parent = eb["root_bone"]
        eb.remove(b)
    bpy.ops.object.mode_set(mode="OBJECT")
    kept = {b.name for b in arm_obj.data.bones}
    names = [H.export_bone_name(n) for n in order]
    keep_cols = np.array([n in kept for n in names])
    part["mw"] = part["mw"] * keep_cols[None, :]
    lost = part["mw"].sum(axis=1) < 1e-5
    for side, col in (("l", names.index("lowerarm01_l")), ("r", names.index("lowerarm01_r"))):
        sel = lost & ((part["pos"][:, 0] > 0) == (side == "l"))
        part["mw"][sel, col] = 1.0
    obj, n_verts = H.assemble(cw, "fp_hands_mesh", [part], mats, arm_obj, names)
    print(f"[fp_hands] verts={n_verts} tris={int(part['keep'].sum())} bones={len(kept)}")
    return root, arm_obj, obj


def preview(prefix, obj):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.30, 0.31, 0.33, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 3.0
    sun.data.angle = 0.15
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(-40))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    co = np.array([v.co[:] for v in obj.data.vertices])
    left = co[co[:, 0] > 0]
    c = Vector(left.mean(axis=0))
    for tag, off in (("back", Vector((0.18, -0.10, 0.34))), ("palm", Vector((0.10, -0.20, -0.32)))):
        cam.location = c + off
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = 70
        sc.render.filepath = f"{prefix}_{tag}.png"
        bpy.ops.render.render(write_still=True)
    for o in (cam, sun):
        bpy.data.objects.remove(o, do_unlink=True)


def main():
    root, arm_obj, obj = build()
    if os.environ.get("FP_HANDS_PREVIEW"):
        preview(os.environ["FP_HANDS_PREVIEW"], obj)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB, export_format="GLB", export_yup=True, export_apply=True, export_skins=True,
        export_vertex_color="ACTIVE", export_materials="EXPORT", export_image_format="AUTO",
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=10,
        export_draco_position_quantization=14, export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12, export_draco_color_quantization=8)
    print(f"[fp_hands] Exported {OUT_GLB} ({os.path.getsize(OUT_GLB) / 1048576.0:.3f} MiB)")


if __name__ == "__main__":
    main()
