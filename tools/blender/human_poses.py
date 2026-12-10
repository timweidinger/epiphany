"""
Hand and limb poses for the Epiphany crew, applied to the MakeHuman default rig before the
meshes are captured and re-skinned onto the 7-bone game armature.

The game armature has no finger, leg or foot bones, so everything set here is baked into the
exported mesh: finger curls and grips, foot placement and the standing weight shift.

Entry points: pose_standing(rig, spec) and pose_seated(rig, spec, scale). Both read spec["pose"].
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

LEFT, RIGHT = "L", "R"


def _update():
    bpy.context.view_layer.update()


def bone_dir(rig, name):
    pb = rig.pose.bones[name]
    return (pb.tail - pb.head).normalized()


def rotate_world(rig, name, quat):
    """Rotate a pose bone (and its children) by a world-space quaternion about its own head."""
    pb = rig.pose.bones[name]
    mat = pb.matrix.copy()
    head = mat.translation.copy()
    rot = quat.to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(head) @ rot @ Matrix.Translation(-head) @ mat
    _update()


def aim(rig, name, direction):
    """Swing a pose bone along the shortest arc so that it points along a world direction."""
    cur = bone_dir(rig, name)
    rotate_world(rig, name, cur.rotation_difference(Vector(direction).normalized()))


def twist(rig, name, angle):
    rotate_world(rig, name, Quaternion(bone_dir(rig, name), angle))


def aim_with_normal(rig, name, direction, local_normal, want_normal):
    """Aim a bone, then roll it about its axis so a bone-local normal faces a world direction."""
    aim(rig, name, direction)
    pb = rig.pose.bones[name]
    axis = bone_dir(rig, name)
    cur = (pb.matrix.to_3x3() @ Vector(local_normal)).normalized()
    cur_p = (cur - axis * cur.dot(axis))
    want = Vector(want_normal)
    want_p = (want - axis * want.dot(axis))
    if cur_p.length < 1e-5 or want_p.length < 1e-5:
        return
    cur_p.normalize()
    want_p.normalize()
    ang = math.atan2(axis.dot(cur_p.cross(want_p)), cur_p.dot(want_p))
    rotate_world(rig, name, Quaternion(axis, ang))


def rest_local(rig, name, world_vec):
    """Express a rest-pose world direction in the bone's local frame."""
    return rig.data.bones[name].matrix_local.to_3x3().inverted() @ Vector(world_vec)


def palm_local_normal(rig, side):
    """Bone-local palm normal of the wrist bone, measured on the rest pose (palms face down)."""
    b = rig.data.bones
    wrist = b["wrist." + side].head_local
    idx = b["finger2-1." + side].head_local
    pinky = b["finger5-1." + side].head_local
    n = (idx - wrist).cross(pinky - wrist).normalized()
    if n.z > 0.0:
        n = -n
    return rest_local(rig, "wrist." + side, n)


def curl_fingers(rig, side, curls, spread=0.0, thumb=0.25):
    """
    Curl fingers toward the palm with local rotations measured on the rest pose.
    curls: four base curl angles (index, middle, ring, pinky) in radians.
    """
    b = rig.data.bones
    down = Vector((0.0, 0.0, -1.0))
    for fi, base in zip((2, 3, 4, 5), curls):
        for seg, gain in ((1, 0.85), (2, 1.0), (3, 0.7)):
            name = f"finger{fi}-{seg}.{side}"
            d = (b[name].tail_local - b[name].head_local).normalized()
            axis_w = d.cross(down)
            if axis_w.length < 1e-5:
                continue
            axis_l = rest_local(rig, name, axis_w.normalized())
            pb = rig.pose.bones[name]
            pb.rotation_mode = "QUATERNION"
            q = Quaternion(axis_l, base * gain)
            if seg == 1 and spread:
                up_l = rest_local(rig, name, down)
                q = Quaternion(up_l, spread * (fi - 3.5) * (1.0 if side == LEFT else -1.0)) @ q
            pb.rotation_quaternion = q
    # Thumb: fold toward the index knuckle.
    idx_base = b["finger2-1." + side].head_local
    for seg, gain in ((1, 0.5), (2, 1.0), (3, 0.8)):
        name = f"finger1-{seg}.{side}"
        d = (b[name].tail_local - b[name].head_local).normalized()
        to_idx = (idx_base - b[name].head_local).normalized()
        axis_w = d.cross(to_idx)
        if axis_w.length < 1e-5:
            continue
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion(rest_local(rig, name, axis_w.normalized()), thumb * gain)
    _update()


def two_bone_elbow(shoulder, wrist, l1, l2, pole):
    """Analytic two-bone IK: return the elbow position bending toward the pole direction."""
    sw = wrist - shoulder
    dist = min(sw.length, (l1 + l2) * 0.999)
    sw_n = sw.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2.0 * dist)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    pole_p = Vector(pole) - sw_n * Vector(pole).dot(sw_n)
    pole_p.normalize()
    return shoulder + sw_n * a + pole_p * h, shoulder + sw_n * dist


def pose_standing(rig, spec):
    """Relaxed standing pose: arms hanging with a soft elbow bend, weight shifted to one leg."""
    p = spec.get("pose", {})
    lean = p.get("weight_shift", 0.03)  # radians of pelvis roll, positive drops the right hip
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        a = p.get("arm_" + side.lower(), {})
        out = a.get("out", 0.075)
        back = a.get("back", 0.05)
        bend = a.get("bend", 0.24)
        aim(rig, "clavicle." + side, Vector((sx, 0.03, -0.10)))
        aim(rig, "upperarm01." + side, Vector((sx * out, back, -1.0)))
        normal_l = palm_local_normal(rig, side)
        aim(rig, "lowerarm01." + side, Vector((sx * (out - 0.03), back - bend, -1.0)))
        # Palm faces the thigh, turned slightly back, as a relaxed hand does.
        aim_with_normal(rig, "wrist." + side, Vector((sx * (out - 0.07), back - bend - 0.06, -1.0)),
                        normal_l, Vector((-sx, 0.45, 0.0)))
        # A hanging hand closes its fingers together; the rest mesh has them fanned apart
        curl_fingers(rig, side, a.get("curl", (0.34, 0.46, 0.55, 0.62)), spread=a.get("spread", -0.09),
                     thumb=a.get("thumb", 0.22))
    # Contrapposto: roll the pelvis, counter-roll the spine, open the unloaded foot.
    rotate_world(rig, "root", Quaternion(Vector((0, 1, 0)), lean))
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        leg = p.get("leg_" + side.lower(), {})
        aim(rig, "upperleg01." + side, Vector((sx * leg.get("out", 0.035), -leg.get("fwd", 0.0), -1.0)))
        aim(rig, "lowerleg01." + side, Vector((sx * leg.get("out", 0.035) * 0.6, leg.get("knee", 0.0), -1.0)))
        rotate_world(rig, "foot." + side, Quaternion(Vector((0, 0, 1)), sx * leg.get("toe_out", 0.16)))
    rotate_world(rig, "spine03", Quaternion(Vector((0, 1, 0)), -lean * 0.9))
    rotate_world(rig, "spine01", Quaternion(Vector((1, 0, 0)), p.get("chest_pitch", 0.0)))
    rotate_world(rig, "neck01", Quaternion(Vector((0, 1, 0)), -lean * 0.2))


def pose_seated(rig, spec, scale):
    """Seated boardroom pose: thighs forward, shins down, forearms resting on the table."""
    p = spec.get("pose", {})
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        leg = p.get("leg_" + side.lower(), {})
        aim(rig, "upperleg01." + side, Vector((sx * leg.get("out", 0.07), -1.0, -leg.get("drop", 0.06))))
        aim(rig, "lowerleg01." + side, Vector((sx * 0.02, -leg.get("shin_fwd", 0.10), -1.0)))
        pb = rig.pose.bones["foot." + side]
        flat = (pb.tail - pb.head)
        flat.z = min(flat.z, -0.25 * flat.length)
        aim(rig, "foot." + side, flat)
    rotate_world(rig, "spine03", Quaternion(Vector((1, 0, 0)), p.get("lean", 0.05)))
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        a = p.get("arm_" + side.lower(), {})
        normal_l = palm_local_normal(rig, side)
        aim(rig, "clavicle." + side, Vector((sx, -0.10, 0.02)))
        pbs = rig.pose.bones
        shoulder = pbs["upperarm01." + side].head.copy()
        l1 = (pbs["lowerarm01." + side].head - shoulder).length
        l2 = (pbs["wrist." + side].head - pbs["lowerarm01." + side].head).length
        wrist_target = Vector(a["wrist"]) / scale
        elbow, wrist_pos = two_bone_elbow(shoulder, wrist_target, l1, l2, Vector((sx * a.get("elbow_out", 0.30), 0.55, -0.75)))
        aim(rig, "upperarm01." + side, elbow - shoulder)
        aim(rig, "lowerarm01." + side, wrist_pos - pbs["lowerarm01." + side].head)
        hand_dir = Vector((-sx * a.get("hand_in", 0.30), -1.0, -0.04))
        # Pronate the forearm twist bone halfway so the wrist does not candy-wrap.
        aim_with_normal(rig, "wrist." + side, hand_dir, normal_l, Vector((sx * a.get("roll", 0.10), 0.0, -1.0)))
        curl_fingers(rig, side, a.get("curl", (0.16, 0.20, 0.24, 0.30)), spread=a.get("spread", 0.05),
                     thumb=a.get("thumb", 0.12))


def seat_root_offset(rig, scale, hip_height):
    """Vertical offset (rig units) that puts the hip joints at the seated height in meters."""
    hip = 0.5 * (rig.pose.bones["upperleg01.L"].head.z + rig.pose.bones["upperleg01.R"].head.z)
    return hip_height / scale - hip


