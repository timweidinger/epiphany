"""
Shadow-only player body: a MakeHuman worker (man of about 38, 1.75 m to the crown in boots, eye at about 1.66 m) in a work
coverall and boots, decimated to about 8,000 triangles, one plain material, on the crew skeleton.

    BLENDER_USER_RESOURCES=/home/tim/projects/epiphany-assets/mpfb2_studio/blender_user \
        blender --background --python tools/blender/player_body.py

Writes assets/player_body.glb: origin on the floor between the feet, facing -z, meters, Draco. Three
single-key clips: "player_body|stand", "player_body|crouch" (eye about 1.10 m) and "player_body|seated_car"
(hip point 0.30 m above the floor, feet forward, hands on a wheel). Set PLAYER_BODY_PREVIEW=/path/prefix
to also save a Workbench silhouette of each clip.
"""
import importlib.util
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_spec = importlib.util.spec_from_file_location("crew_workers", os.path.join(HERE, "crew_workers.py"))
cw = importlib.util.module_from_spec(_spec)
sys.modules["crew_workers"] = cw
_spec.loader.exec_module(cw)
import human_poses as hp  # noqa: E402
import mpfb2_humans as H  # noqa: E402

OUT_GLB = os.path.join(cw.REPO_ROOT, "assets", "player_body.glb")
TARGET_TRIS = 8000
SPEC = {
    "name": "player_body", "key": "player_body", "skin_key": "player_body", "height": 1.75,
    "macro": {"gender": 1.0, "age": 0.60, "muscle": 0.72, "weight": 0.56, "proportions": 0.55,
              "race": {"caucasian": 1.0, "asian": 0.0, "african": 0.0}},
    "details": {},
    "skin": "middleage_caucasian_male",
    "pose": {"weight_shift": 0.0, "arm_l": {"bend": 0.18, "out": 0.07}, "arm_r": {"bend": 0.18, "out": 0.07}},
}
L, R = hp.LEFT, hp.RIGHT


def build_mesh():
    H.mpfb()
    cw.reset_scene()
    api = H.mpfb()
    body, rig = H.create_body(SPEC)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    z0, z1 = H._world_z_range(body, dg)
    k = SPEC["height"] / (z1 - z0)
    suit = H.add_asset(body, "clothes", "male_worksuit01", "Clothes")
    shoes = H.add_asset(body, "clothes", "shoes03", "Clothes")
    api["target"].bake_targets(body)
    hp.pose_standing(rig, SPEC)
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
    gz0 = H._world_z_range(shoes, dg)[0]
    bodyp = H.capture_part(body, dg, k, "skin", rig_bones)
    suitp = H.capture_part(suit, dg, k, "cloth", rig_bones)
    shoep = H.capture_part(shoes, dg, k, "shoes", rig_bones)
    parts = [bodyp, suitp, shoep]
    for p in parts:
        p["pos"][:, 2] -= gz0 * k
        p["mat"][:] = 0
        p["col"] = np.ones((len(p["pos"]), 3), np.float32)
    H.cull_hidden(bodyp, H.build_bvh([suitp, shoep]), same_facing=True)

    root = cw.make_empty("player_body", loc_g=(0.0, 0.0, 0.0))
    for o in (body, suit, shoes):
        bpy.data.objects.remove(o, do_unlink=True)
    arm = H.finalize_rig(rig, SPEC, k, gz0, root)
    names = [H.export_bone_name(n) for n in order]
    mat = H._fresh_material(cw, "mat_player_body_shadow", albedo_rgb=(0.32, 0.32, 0.33), roughness=0.9)
    obj, _ = H.assemble(cw, "player_body_mesh", parts, [mat], arm, names)
    # Decimate below the armature so the exported mesh is the reduced one.
    obj.data.calc_loop_triangles()
    n0 = len(obj.data.loop_triangles)
    dec = obj.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = min(1.0, TARGET_TRIS / n0)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_move_to_index(modifier="Decimate", index=0)
    print(f"[player_body] source tris={n0} decimate ratio={dec.ratio:.3f}")
    return root, arm, obj


def _head_z(arm, name):
    return (arm.matrix_world @ hp._pb(arm, name).head).z


def _all_bones(arm):
    return [b.name for b in arm.pose.bones]


def clip_stand(arm):
    hp._begin(arm, SPEC, "stand")
    hp._key(arm, _all_bones(arm), 0.0, location=("hips",))


def clip_crouch(arm, eye_target=1.10):
    hp._begin(arm, SPEC, "crouch")
    planted = {s: hp._pb(arm, "foot." + s).matrix.copy() for s in (L, R)}
    drop = 0.0
    for _ in range(4):
        hp._clear_pose(arm)
        pb = hp._pb(arm, "root")
        pb.matrix = Matrix.Translation((0.0, 0.10, -drop)) @ pb.matrix
        hp._update()
        hp.rotate_world(arm, "root", Quaternion(Vector((1, 0, 0)), 0.25))
        hp.rotate_world(arm, "spine03", Quaternion(Vector((1, 0, 0)), 0.20))
        hp.rotate_world(arm, "neck01", Quaternion(Vector((1, 0, 0)), -0.35))
        hp._plant_feet(arm, planted)
        drop += _head_z(arm, "eye.L") - eye_target
    hp._key(arm, _all_bones(arm), 0.0, location=("hips",))
    return _head_z(arm, "eye.L")


def clip_seated_car(arm, hip_z=0.30):
    hp._begin(arm, SPEC, "seated_car")
    hip0 = 0.5 * (_head_z(arm, "upperleg01.L") + _head_z(arm, "upperleg01.R"))
    pb = hp._pb(arm, "root")
    pb.matrix = Matrix.Translation((0.0, 0.0, hip_z - hip0)) @ pb.matrix
    hp._update()
    hp.rotate_world(arm, "root", Quaternion(Vector((1, 0, 0)), -0.33))   # seat back reclined
    hp.rotate_world(arm, "neck01", Quaternion(Vector((1, 0, 0)), 0.30))  # eyes back on the road
    mw = arm.matrix_world
    for side, sx in ((L, 1.0), (R, -1.0)):
        hip = hp._pb(arm, "upperleg01." + side).head.copy()
        knee0 = hp._pb(arm, "lowerleg01." + side).head.copy()
        foot0 = hp._pb(arm, "foot." + side).head.copy()
        l1, l2 = (knee0 - hip).length, (foot0 - knee0).length
        ankle_t = Vector((hip.x + sx * 0.05, hip.y - 0.70, 0.12 - mw.translation.z))
        knee, ankle = hp.two_bone_elbow(hip, ankle_t, l1, l2, Vector((0.0, -0.4, 1.0)))
        hp._swing_joint(arm, "upperleg01." + side, "lowerleg01." + side, knee)
        hp._swing_joint(arm, "lowerleg01." + side, "foot." + side, ankle)
    sh_l, sh_r = hp._pb(arm, "upperarm01.L").head, hp._pb(arm, "upperarm01.R").head
    wheel = 0.5 * (sh_l + sh_r) + Vector((0.0, -0.46, -0.20))
    for side, sx in ((L, 1.0), (R, -1.0)):
        sh = hp._pb(arm, "upperarm01." + side).head.copy()
        el0 = hp._pb(arm, "lowerarm01." + side).head.copy()
        wr0 = hp._pb(arm, "wrist." + side).head.copy()
        grip = wheel + Vector((sx * 0.18, 0.0, 0.06))
        elbow, wrist = hp.two_bone_elbow(sh, grip, (el0 - sh).length, (wr0 - el0).length, Vector((sx * 0.6, 0.3, -1.0)))
        hp._swing_joint(arm, "upperarm01." + side, "lowerarm01." + side, elbow)
        hp._swing_joint(arm, "lowerarm01." + side, "wrist." + side, wrist)
    hp._key(arm, _all_bones(arm), 0.0, location=("hips",))
    hip1 = 0.5 * (_head_z(arm, "upperleg01.L") + _head_z(arm, "upperleg01.R"))
    return hip1


def preview(prefix, arm, obj):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 600, 800
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.2
    cam.location = (2.4, -2.4, 0.95)
    cam.rotation_euler = (math.radians(90), 0, math.radians(45))
    for act in [a for a in bpy.data.actions if a.name.startswith("player_body|")]:
        arm.animation_data.action = act
        sc.frame_set(1)
        sc.render.filepath = f"{prefix}_{act.name.split('|')[1]}.png"
        bpy.ops.render.render(write_still=True)
    arm.animation_data.action = None
    bpy.data.objects.remove(cam, do_unlink=True)


def main():
    root, arm, obj = build_mesh()
    stand_eye = _head_z(arm, "eye.L")
    clip_stand(arm)
    crouch_eye = clip_crouch(arm)
    seat_hip = clip_seated_car(arm)
    hp._clear_pose(arm)
    arm.animation_data.action = None
    print(f"[player_body] eye standing={stand_eye:.3f} crouching={crouch_eye:.3f} seated hip={seat_hip:.3f}")
    if os.environ.get("PLAYER_BODY_PREVIEW"):
        preview(os.environ["PLAYER_BODY_PREVIEW"], arm, obj)
    # The rig faces -y in Blender, which is +z in glTF; turn it to face -z (three.js forward).
    root.rotation_euler = (0.0, 0.0, math.pi)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB, export_format="GLB", export_yup=True, export_apply=True, export_skins=True,
        export_materials="EXPORT", export_animations=True, export_animation_mode="ACTIONS",
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=10,
        use_selection=False)
    print(f"[player_body] Exported {OUT_GLB} ({os.path.getsize(OUT_GLB) / 1048576:.3f} MiB)")


main()
