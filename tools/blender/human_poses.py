"""
Hand and limb poses for the Epiphany crew on the MakeHuman default rig.

Two stages, both called by the character builder while bones still have MakeHuman names:

1. Bind pose: pose_standing(rig, spec) or pose_seated(rig, spec, scale), or apply_bind_pose
   which picks one. The meshes are captured in this pose and it becomes the rest pose.
2. Clips: build_pose_actions(rig, spec) returns Actions named "<character>|<clip>", keyed as
   bone-local rotations relative to the bind pose. Each clip keys only the bones it owns, so
   the game can layer a grip, breathing and its own arm rotations.

The finger axes and bind curl angles are measured on the original rest pose and stored on the
rig object (rig["hp_fingers"]), because they cannot be recovered once the bind pose is applied.
"""
import json
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

LEFT, RIGHT = "L", "R"
FINGERS = {"index": 2, "middle": 3, "ring": 4, "pinky": 5}
_CURL_GAINS = (0.85, 1.0, 0.7)
_THUMB_GAINS = (1.18, 0.82, 0.62)


def bone_name(rig, name):
    """
    Resolve a MakeHuman bone name on either rig naming: the MakeHuman rig itself ("finger2-1.L",
    "root", "head") or the exported skeleton ("finger2_1_l", "hips", "skull").
    """
    if name in rig.data.bones:
        return name
    alias = {"root": "hips", "head": "skull"}.get(name)
    if alias is None:
        alias = name.replace("-", "_")
        if alias.endswith((".L", ".R")):
            alias = alias[:-2] + "_" + alias[-1].lower()
    return alias


def _pb(rig, name):
    return rig.pose.bones[bone_name(rig, name)]


def _db(rig, name):
    return rig.data.bones[bone_name(rig, name)]


def _update():
    bpy.context.view_layer.update()


def bone_dir(rig, name):
    pb = _pb(rig, name)
    return (pb.tail - pb.head).normalized()


def rotate_world(rig, name, quat):
    """Rotate a pose bone (and its children) by a world-space quaternion about its own head."""
    pb = _pb(rig, name)
    mat = pb.matrix.copy()
    head = mat.translation.copy()
    rot = quat.to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(head) @ rot @ Matrix.Translation(-head) @ mat
    _update()


def aim(rig, name, direction):
    """Swing a pose bone along the shortest arc so that it points along a world direction."""
    cur = bone_dir(rig, name)
    rotate_world(rig, name, cur.rotation_difference(Vector(direction).normalized()))


def aim_with_normal(rig, name, direction, local_normal, want_normal):
    """Aim a bone, then roll it about its axis so a bone-local normal faces a world direction."""
    aim(rig, name, direction)
    pb = _pb(rig, name)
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
    return _db(rig, name).matrix_local.to_3x3().inverted() @ Vector(world_vec)


def palm_local_normal(rig, side):
    """Bone-local palm normal of the wrist bone, measured on the rest pose (palms face down)."""
    wrist = _db(rig, "wrist." + side).head_local
    idx = _db(rig, "finger2-1." + side).head_local
    pinky = _db(rig, "finger5-1." + side).head_local
    n = (idx - wrist).cross(pinky - wrist).normalized()
    if n.z > 0.0:
        n = -n
    return rest_local(rig, "wrist." + side, n)


def _finger_store(rig):
    return json.loads(rig.get("hp_fingers", "{}"))


def _finger_axes(rig, side):
    """Bone-local flex and spread axes of every finger bone, measured on the rest hand's true palm plane."""
    wrist = _db(rig, "wrist." + side).head_local
    idx_base = _db(rig, "finger2-1." + side).head_local
    pinky_base = _db(rig, "finger5-1." + side).head_local
    palm = (idx_base - wrist).cross(pinky_base - wrist).normalized()
    if palm.z > 0.0:
        palm = -palm
    lat = (pinky_base - idx_base).normalized()
    d_mid = (_db(rig, "finger3-2." + side).head_local - _db(rig, "finger3-1." + side).head_local).normalized()
    fwd = palm.cross(lat).normalized()
    if fwd.dot(d_mid) < 0.0:
        fwd = -fwd
    axes = {}
    for fi in range(1, 6):
        base_head = _db(rig, f"finger{fi}-1.{side}").head_local
        d1 = (_db(rig, f"finger{fi}-2.{side}").head_local - base_head).normalized()
        if fi == 1:
            toward = (idx_base - base_head).normalized()
            hinge_w = d1.cross(toward)
            rest_fan = 0.0
        else:
            hinge_w = d1.cross(palm)
            d_full = (_db(rig, f"finger{fi}-3.{side}").tail_local - base_head).normalized()
            rest_fan = math.atan2(d_full.dot(lat), d_full.dot(fwd))
        if hinge_w.length < 1e-5:
            continue
        hinge_w.normalize()
        for seg in (1, 2, 3):
            name = f"finger{fi}-{seg}.{side}"
            d = (_db(rig, name).tail_local - _db(rig, name).head_local).normalized()
            # Keep one consistent anatomical hinge plane per finger (for thumb, re-cross each phalanx toward index base).
            flex_w = d.cross((idx_base - _db(rig, name).head_local).normalized()) if fi == 1 else hinge_w
            if flex_w.length < 1e-5:
                continue
            axes[name] = {
                "flex": list(rest_local(rig, name, flex_w.normalized())),
                "spread": list(rest_local(rig, name, palm)),
                # On the thumb base this swings the thumb across the palm; its flex axis instead
                # carries it under the palm to face the fingers.
                "oppose": list(rest_local(rig, name, d.cross(palm).normalized())),
                "rest_fan": rest_fan,
            }
    return axes


def _clip_axes(rig, side):
    """
    Finger axes for keying clips, measured on the current rest pose (the applied bind pose) so
    they hold however the exporter has re-oriented the bones. One hinge axis per finger.
    """
    def head(n):
        return _db(rig, n).head_local

    def local(n, v):
        return list(_db(rig, n).matrix_local.to_3x3().inverted() @ v.normalized())

    wrist = head("wrist." + side)
    idx_base = head("finger2-1." + side)
    palm = (idx_base - wrist).cross(head("finger5-1." + side) - wrist).normalized()
    if side == LEFT:
        palm = -palm
    axes = {}
    for fi in range(1, 6):
        base = head(f"finger{fi}-1.{side}")
        d = (head(f"finger{fi}-2.{side}") - base).normalized()
        flex = d.cross(idx_base - base) if fi == 1 else d.cross(palm)
        for seg in (1, 2, 3):
            n = f"finger{fi}-{seg}.{side}"
            axes[n] = {"flex": local(n, flex), "spread": local(n, palm), "oppose": local(n, d.cross(palm)), "rest_fan": 0.0}
    return axes


def set_hand(rig, side, flex, spread=0.0, bind=False, oppose=0.0):
    """
    Set absolute finger flexion. flex maps "finger<f>-<seg>.<side>" to radians from the flat
    rest hand (finger1 is the thumb). spread fans (positive) or closes (negative) the fingers.
    With bind=True the angles are stored as the bind pose; otherwise the bone rotations are
    written relative to the stored bind pose, for keying clips after the bind pose is applied.
    oppose swings the thumb base across the palm (the bind pose has none); positive thumb-base
    flex carries the thumb under the palm to face the fingers.
    """
    store = _finger_store(rig)
    axes = _finger_axes(rig, side) if bind else _clip_axes(rig, side)
    sgn = 1.0 if side == LEFT else -1.0
    for name, ang in flex.items():
        fi, seg = int(name[6]), int(name[8])
        if seg == 1 and fi >= 2:
            # MakeHuman hm08 rest fingers fan outward ~30 deg asymmetrically (index -20.5 deg, pinky +9.8 deg).
            # Neutralize that built-in fan smoothly when closing fingers (spread < 0), and orient rotation around
            # the true palm normal so negative spread closes fingers toward parallel while positive fans them out.
            rest_fan = axes.get(name, {}).get("rest_fan", 0.0) if bind else 0.0
            if bind and spread < 0.0:
                close_k = min(1.0, abs(spread) / 0.10)
                extra = max(0.0, abs(spread) - 0.10)
                delta_lat = -rest_fan * (0.96 * close_k) - extra * (fi - 3.5)
                sp = -sgn * delta_lat
            else:
                sp = -spread * (fi - 3.5) * sgn
        else:
            sp = 0.0
        if bind:
            if name not in axes:
                continue
            store[name] = {"bind_flex": ang, "bind_spread": sp}
            d_flex, d_spread = ang, sp
        else:
            if name not in store:
                continue
            d_flex, d_spread = ang - store[name]["bind_flex"], sp - store[name]["bind_spread"]
        rec = axes[name]
        pb = _pb(rig, name)
        pb.rotation_mode = "QUATERNION"
        q = Quaternion(Vector(rec["spread"]), d_spread) @ Quaternion(Vector(rec["flex"]), d_flex)
        if fi == 1 and seg == 1 and bind and ang > 0.15:
            # Relax MakeHuman's wide rest thumb abduction so the thumb rests softly alongside the index knuckle.
            q = Quaternion(Vector(rec["oppose"]), -0.11) @ q
        elif fi == 1 and seg == 1 and oppose and not bind:
            q = Quaternion(Vector(rec["oppose"]), oppose) @ q
        pb.rotation_quaternion = q
    if bind:
        rig["hp_fingers"] = json.dumps(store)
    _update()


def hand_flex(side, curls, thumb=0.25, mcp=_CURL_GAINS[0], pip=_CURL_GAINS[1], dip=_CURL_GAINS[2]):
    """Finger flexion table from four base curls (index..pinky) and one thumb curl."""
    flex = {}
    for fi, base in zip((2, 3, 4, 5), curls):
        for seg, gain in zip((1, 2, 3), (mcp, pip, dip)):
            flex[f"finger{fi}-{seg}.{side}"] = base * gain
    for seg, gain in zip((1, 2, 3), _THUMB_GAINS):
        flex[f"finger1-{seg}.{side}"] = thumb * gain
    return flex


def curl_fingers(rig, side, curls, spread=0.0, thumb=0.25):
    """
    Curl fingers toward the palm for the bind pose and remember the angles for later clips.
    curls: four base curl angles (index, middle, ring, pinky) in radians.
    """
    set_hand(rig, side, hand_flex(side, curls, thumb), spread=spread, bind=True)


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
        # Share forearm pronation across lowerarm02 (65%) and wrist (35%) so palms face naturally
        # inward and slightly back toward the thighs with thumbs forward (zero palms-forward hang or wrist twist).
        w_dir = Vector((sx * (out - 0.07), back - bend - 0.06, -1.0))
        want_palm = Vector((-sx, a.get("palm_back", 0.68), 0.0))
        aim(rig, "wrist." + side, w_dir)
        pb_w = _pb(rig, "wrist." + side)
        axis_w = bone_dir(rig, "wrist." + side)
        cur_p = (pb_w.matrix.to_3x3() @ Vector(normal_l)).normalized()
        cur_p = cur_p - axis_w * cur_p.dot(axis_w)
        want_p = want_palm.normalized() - axis_w * want_palm.normalized().dot(axis_w)
        if cur_p.length > 1e-5 and want_p.length > 1e-5 and ("lowerarm02." + side) in rig.pose.bones:
            cur_p.normalize()
            want_p.normalize()
            ang = math.atan2(axis_w.dot(cur_p.cross(want_p)), cur_p.dot(want_p))
            rotate_world(rig, "lowerarm02." + side, Quaternion(bone_dir(rig, "lowerarm02." + side), ang * 0.65))
        aim_with_normal(rig, "wrist." + side, w_dir, normal_l, want_palm)
        # A hanging hand closes its fingers together with a gentle natural cascade and softly tucked thumb.
        curl_fingers(rig, side, a.get("curl", (0.28, 0.36, 0.44, 0.52)), spread=a.get("spread", -0.11),
                     thumb=a.get("thumb", 0.28))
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


def _seated_arm_target(rig, side, sx, a, scale):
    """
    Wrist target, hand direction, palm normal and elbow pole for one seated arm.
    rest "table" (default) uses a["wrist"]; "lap" lays the hand on the same-side thigh;
    "folded" crosses the forearm over the chest (the right arm lies on top).
    """
    rest = a.get("rest", "table")
    m = 1.0 / scale
    if rest == "lap":
        hip = _pb(rig, "upperleg01." + side).head
        knee = _pb(rig, "lowerleg01." + side).head
        wrist = hip + (knee - hip) * a.get("along", 0.50) + Vector((-sx * 0.015, 0.0, 0.092)) * m
        hand_dir = Vector((-sx * a.get("hand_in", 0.30), -1.0, -0.10))
        palm = Vector((sx * 0.15, 0.0, -1.0))
        pole = Vector((sx * 0.55, 0.60, -0.30))
    elif rest == "folded":
        sh_l, sh_r = _pb(rig, "upperarm01.L").head, _pb(rig, "upperarm01.R").head
        mid = (sh_l + sh_r) * 0.5
        top = side == RIGHT
        # The hand reaches across to the opposite upper arm: on top it wraps the biceps from
        # outside, underneath it tucks between the other arm and the ribs.
        wrist = mid + Vector((-sx * (0.075 if top else 0.060), -(0.185 if top else 0.160),
                              -(0.185 if top else 0.225))) * m
        hand_dir = Vector((-sx, 0.22 if top else 0.30, 0.16 if top else 0.05))
        palm = Vector((0.0, 1.0, -0.15))
        pole = Vector((sx * 0.50, -0.10, -0.85))
    else:
        wrist = Vector(a["wrist"]) * m
        hand_dir = Vector((-sx * a.get("hand_in", 0.30), -1.0, -0.04))
        palm = Vector((sx * a.get("roll", 0.10), 0.0, -1.0))
        pole = Vector((sx * a.get("elbow_out", 0.30), 0.55, -0.75))
    return wrist, hand_dir, palm, pole


def pose_seated(rig, spec, scale):
    """
    Seated pose. Legs: thighs forward, shins down, feet flat. Torso: lean, turn and tilt.
    Each arm rests on the table, in the lap or folded across the chest (arm["rest"]).
    """
    p = spec.get("pose", {})
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        leg = p.get("leg_" + side.lower(), {})
        aim(rig, "upperleg01." + side, Vector((sx * leg.get("out", 0.07), -1.0, -leg.get("drop", 0.06))))
        aim(rig, "lowerleg01." + side, Vector((sx * 0.02, -leg.get("shin_fwd", 0.10), -1.0)))
        pb = _pb(rig, "foot." + side)
        flat = (pb.tail - pb.head)
        flat.z = min(flat.z, -0.25 * flat.length)
        aim(rig, "foot." + side, flat)
    # Torso: lean from the lower spine, turn toward the speaker, drop one shoulder, tilt the head.
    rotate_world(rig, "spine03", Quaternion(Vector((1, 0, 0)), p.get("lean", 0.05)))
    if p.get("turn"):
        rotate_world(rig, "spine03", Quaternion(Vector((0, 0, 1)), p["turn"] * 0.6))
        rotate_world(rig, "spine01", Quaternion(Vector((0, 0, 1)), p["turn"] * 0.4))
    if p.get("tilt"):
        rotate_world(rig, "spine02", Quaternion(Vector((0, 1, 0)), p["tilt"]))
        rotate_world(rig, "neck01", Quaternion(Vector((0, 1, 0)), -p["tilt"] * 0.6))
    if p.get("head_tilt"):
        rotate_world(rig, "neck02", Quaternion(Vector((0, 1, 0)), p["head_tilt"]))
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        a = p.get("arm_" + side.lower(), {})
        normal_l = palm_local_normal(rig, side)
        aim(rig, "clavicle." + side, Vector((sx, -0.10, 0.02 + a.get("shoulder_up", 0.0))))
        wrist_target, hand_dir, palm, pole = _seated_arm_target(rig, side, sx, a, scale)
        shoulder = _pb(rig, "upperarm01." + side).head.copy()
        l1 = (_pb(rig, "lowerarm01." + side).head - shoulder).length
        l2 = (_pb(rig, "wrist." + side).head - _pb(rig, "lowerarm01." + side).head).length
        elbow, wrist_pos = two_bone_elbow(shoulder, wrist_target, l1, l2, pole)
        _swing_joint(rig, "upperarm01." + side, "lowerarm01." + side, elbow)
        _swing_joint(rig, "lowerarm01." + side, "wrist." + side, wrist_pos)
        aim_with_normal(rig, "wrist." + side, hand_dir, normal_l, palm)
        curl_fingers(rig, side, a.get("curl", (0.16, 0.20, 0.24, 0.30)), spread=a.get("spread", 0.05),
                     thumb=a.get("thumb", 0.12))


def apply_bind_pose(rig, spec, scale=1.0):
    """Pose the rig for mesh capture: seated at the table or standing with weight on one leg."""
    if spec.get("seated"):
        pose_seated(rig, spec, scale)
    else:
        pose_standing(rig, spec)


# ---------------------------------------------------------------------------
# Clips: Actions keyed relative to the applied bind pose
# ---------------------------------------------------------------------------
FPS = 24.0
_ARM_CHAIN = ("clavicle", "upperarm01", "lowerarm01", "wrist")
_LEG_CHAIN = ("upperleg01", "lowerleg01", "foot")

# Absolute hand shapes (radians from the flat hand): per finger (mcp, pip, dip), thumb, spread.
GRIPS = {
    # Fingers flat under a board, thumb lying across the top of it.
    "clipboard": {"index": (0.10, 0.12, 0.06), "middle": (0.12, 0.14, 0.08), "ring": (0.14, 0.18, 0.10),
                  "pinky": (0.18, 0.22, 0.12), "thumb": (-0.12, 0.10, 0.12), "spread": 0.02, "oppose": 0.38},
    # Wrapped around a mug or a 45 mm housing, thumb facing the fingers.
    "cylinder": {"index": (0.50, 0.80, 0.40), "middle": (0.55, 0.85, 0.45), "ring": (0.60, 0.88, 0.45),
                 "pinky": (0.68, 0.90, 0.45), "thumb": (0.75, 0.20, 0.25), "spread": -0.05, "oppose": 0.30},
    # Closed on a 25 mm tool handle, thumb locked over the index finger.
    "handle": {"index": (1.00, 1.38, 0.78), "middle": (1.08, 1.44, 0.82), "ring": (1.12, 1.46, 0.82),
               "pinky": (1.16, 1.44, 0.82), "thumb": (0.55, 0.45, 0.60), "spread": -0.08, "oppose": 0.45},
    # Thumb and index pads meet on a small part, other fingers loosely tucked.
    "pinch": {"index": (0.75, 0.70, 0.35), "middle": (0.90, 1.10, 0.62), "ring": (1.00, 1.20, 0.68),
              "pinky": (1.06, 1.22, 0.68), "thumb": (0.55, 0.25, 0.30), "spread": -0.06, "oppose": 0.20},
    # Pen held between thumb, index and middle.
    "pen": {"index": (0.70, 0.85, 0.40), "middle": (0.80, 1.00, 0.50), "ring": (1.00, 1.20, 0.68),
            "pinky": (1.06, 1.22, 0.68), "thumb": (0.50, 0.35, 0.35), "spread": -0.06, "oppose": 0.25},
    # Open palm pressing down.
    "flat": {"index": (0.03, 0.05, 0.02), "middle": (0.03, 0.05, 0.02), "ring": (0.04, 0.06, 0.03),
             "pinky": (0.06, 0.08, 0.04), "thumb": (0.10, 0.10, 0.06), "spread": 0.06, "oppose": 0.0},
}


# Where a held cylinder sits for the grips checked against a proxy prop: meters from the midpoint
# of the index and pinky knuckles, out of the palm ("palm") and toward the fingertips ("along").
# The cylinder axis runs along the knuckle line.
GRIP_FRAMES = {
    "handle": {"radius": 0.0125, "palm": 0.026, "along": -0.012},
    "cylinder": {"radius": 0.041, "palm": 0.058, "along": 0.005},
}


def grip_frame(rig, side, grip):
    """Center and axis of the held cylinder in armature space, on the rest (bind) pose."""
    f = GRIP_FRAMES[grip]
    wrist = _db(rig, "wrist." + side).head_local
    k2 = _db(rig, "finger2-1." + side).head_local
    k5 = _db(rig, "finger5-1." + side).head_local
    palm = (k2 - wrist).cross(k5 - wrist).normalized()
    if side == LEFT:
        palm = -palm
    mid = (k2 + k5) * 0.5
    along = (mid - wrist).normalized()
    return mid + palm * f["palm"] + along * f["along"], (k2 - k5).normalized()


def _grip_flex(side, grip):
    g = GRIPS[grip]
    flex = {}
    for fname, fi in FINGERS.items():
        for seg, ang in zip((1, 2, 3), g[fname]):
            flex[f"finger{fi}-{seg}.{side}"] = ang
    for seg, ang in zip((1, 2, 3), g["thumb"]):
        flex[f"finger1-{seg}.{side}"] = ang
    return flex, g["spread"], g["oppose"]


def _bind_flex(rig, side):
    store = _finger_store(rig)
    return {n: r["bind_flex"] for n, r in store.items() if n.endswith("." + side)}


def _finger_bones(side):
    return [f"finger{fi}-{seg}.{side}" for fi in range(1, 6) for seg in (1, 2, 3)]


def _clear_pose(rig):
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    _update()


def _begin(rig, spec, clip):
    """Start a new Action named "<character>|<clip>" on the rig, from the bind pose."""
    _clear_pose(rig)
    if rig.animation_data is None:
        rig.animation_data_create()
    act = bpy.data.actions.new(f"{spec['name']}|{clip}")
    act.use_fake_user = True
    rig.animation_data.action = act
    return act


def _key(rig, bones, seconds, location=()):
    frame = 1.0 + seconds * FPS
    for name in bones:
        if bone_name(rig, name) not in rig.pose.bones:
            continue
        pb = _pb(rig, name)
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = pb.matrix_basis.to_quaternion()
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        if name in location:
            pb.keyframe_insert("location", frame=frame)


def _swing_joint(rig, bone, child, target):
    """Rotate a bone about its head so that the head of a descendant bone lands on target."""
    head = _pb(rig, bone).head
    cur = _pb(rig, child).head - head
    want = Vector(target) - head
    if cur.length > 1e-6 and want.length > 1e-6:
        rotate_world(rig, bone, cur.rotation_difference(want))


def _plant_feet(rig, planted):
    """Re-solve both legs so the ankles and feet return to the stored armature-space matrices."""
    for side in (LEFT, RIGHT):
        foot_m = planted[side]
        hip = _pb(rig, "upperleg01." + side).head.copy()
        knee0 = _pb(rig, "lowerleg01." + side).head.copy()
        l1 = (knee0 - hip).length
        l2 = (_pb(rig, "foot." + side).head - knee0).length
        knee, ankle = two_bone_elbow(hip, foot_m.translation, l1, l2, Vector((0.0, -1.0, 0.15)))
        _swing_joint(rig, "upperleg01." + side, "lowerleg01." + side, knee)
        _swing_joint(rig, "lowerleg01." + side, "foot." + side, ankle)
        pb = _pb(rig, "foot." + side)
        m = foot_m.copy()
        m.translation = pb.matrix.translation
        pb.matrix = m
        _update()


def _shift_weight(rig, planted, lateral, roll, drop=0.0):
    """Move and roll the pelvis over one leg, counter-roll the spine, keep both feet planted."""
    pb = _pb(rig, "root")
    pb.matrix = Matrix.Translation((lateral, 0.0, -drop)) @ pb.matrix
    _update()
    rotate_world(rig, "root", Quaternion(Vector((0, 1, 0)), roll))
    rotate_world(rig, "spine03", Quaternion(Vector((0, 1, 0)), -roll * 0.9))
    rotate_world(rig, "neck01", Quaternion(Vector((0, 1, 0)), -roll * 0.15))
    _plant_feet(rig, planted)


def _breath(rig, amount):
    rotate_world(rig, "spine02", Quaternion(Vector((1, 0, 0)), 0.014 * amount))
    rotate_world(rig, "neck01", Quaternion(Vector((1, 0, 0)), -0.012 * amount))
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        rotate_world(rig, "clavicle." + side, Quaternion(Vector((0, 1, 0)), -sx * 0.016 * amount))


def build_pose_actions(rig, spec, scale=1.0):
    """
    Build the clip library for one character. Call after the bind pose has been applied as the
    rest pose, with the rig in meters. Returns the list of Actions.
    """
    seated = bool(spec.get("seated"))
    actions = []
    _clear_pose(rig)
    planted = {s: _pb(rig, "foot." + s).matrix.copy() for s in (LEFT, RIGHT)}
    leg_bones = [f"{b}.{s}" for s in (LEFT, RIGHT) for b in _LEG_CHAIN]
    weight_bones = ["root", "spine03", "neck01"] + leg_bones
    breath_bones = ["spine02", "neck01", "clavicle.L", "clavicle.R"]

    # Bind hand shape as a clip, so a scene can return a hand from a grip.
    for side in (LEFT, RIGHT):
        actions.append(_begin(rig, spec, "hand_relaxed_" + side.lower()))
        _key(rig, _finger_bones(side), 0.0)

    # Grips: one hand's fingers only. The scene places the arm and wrist.
    for grip in GRIPS:
        for side in (LEFT, RIGHT):
            actions.append(_begin(rig, spec, f"grip_{grip}_{side.lower()}"))
            flex, spread, oppose = _grip_flex(side, grip)
            set_hand(rig, side, flex, spread=spread, oppose=oppose)
            _key(rig, _finger_bones(side), 0.0)

    # Breathing loop, 4 s: quicker inhale, slower exhale.
    actions.append(_begin(rig, spec, "breathe"))
    for t, amt in ((0.0, 0.0), (1.6, 1.0), (4.0, 0.0)):
        _clear_pose(rig)
        _breath(rig, amt)
        _key(rig, breath_bones, t)

    # Finger idle loop, 6 s: small uneven flexion of both hands.
    actions.append(_begin(rig, spec, "finger_idle"))
    for t, phase in ((0.0, 0.0), (2.2, 1.0), (4.1, -0.6), (6.0, 0.0)):
        _clear_pose(rig)
        for side in (LEFT, RIGHT):
            flex = _bind_flex(rig, side)
            for name in flex:
                fi = int(name[6])
                wob = 0.05 * phase * math.sin(1.7 * fi + (0.0 if side == LEFT else 1.3))
                flex[name] += wob * (1.0 if int(name[8]) < 3 else 0.5)
            set_hand(rig, side, flex)
        _key(rig, _finger_bones(LEFT) + _finger_bones(RIGHT), t)

    if not seated:
        # Static weight poses and a slow 9 s shift between them. Feet stay planted.
        for clip, sgn in (("weight_left", 1.0), ("weight_right", -1.0)):
            actions.append(_begin(rig, spec, clip))
            _shift_weight(rig, planted, 0.022 * sgn * scale, -0.030 * sgn, drop=0.004 * scale)
            _key(rig, weight_bones, 0.0, location=("root",))
        actions.append(_begin(rig, spec, "weight_shift"))
        for t, sgn in ((0.0, 0.0), (3.0, 1.0), (5.5, 0.85), (9.0, 0.0)):
            _clear_pose(rig)
            if sgn:
                _shift_weight(rig, planted, 0.016 * sgn * scale, -0.022 * sgn, drop=0.003 * scale)
            _key(rig, weight_bones, t, location=("root",))

    _clear_pose(rig)
    rig.animation_data.action = None
    return actions
