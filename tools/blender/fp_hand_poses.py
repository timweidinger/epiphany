"""
Hand poses and grip sockets for the first-person hands (assets/fp_hands.glb), not wired into the game yet.

    blender --background --factory-startup --python tools/blender/fp_hand_poses.py

Reads assets/fp_hands.glb and writes assets/fp_hand_poses.json. Angles in POSES are anatomical joint
angles in degrees, measured on the asset's own joints, so they do not depend on how the rig was bound:

- fingers: (MCP, PIP, DIP) flexion of index, middle, ring and pinky; 0 is a straight joint.
- spread: angle of a finger away from the middle finger in the palm plane.
- cup: how far the ring and pinky metacarpals roll toward the palm.
- Grip angles come from a contact fit against the prop at its real size: every contact pad within
  about 2 mm of the surface, nothing more than 0.3 mm inside it.
- thumb: changes from the bind pose. abd tips the thumb out of the palm plane toward the palm side,
  opp swings it across the palm toward the pinky, mcp and ip curl its two outer joints.

Each finger flexes in the plane that holds its proximal phalanx and the base of the thumb (fingers
converge as they close); the middle and end joints use the bend plane the bind pose already has.

The JSON holds, per pose and hand, a glTF-space quaternion [x, y, z, w] for each posed bone, relative to
its parent. Every bone in fp_hands.glb has an identity rest rotation, so the game assigns these to
bone.quaternion directly. Each grip also has a socket in wrist-bone space: where the held part's grip
point goes. Socket axes: +X along the gripped section (toward the thumb side for tool handles), +Z out of
the palm into the part. A held part is placed with partWorld = wristWorld * socket * inverse(partGrip).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GLB = os.environ.get("FP_HANDS_GLB", os.path.join(REPO, "assets", "fp_hands.glb"))
OUT = os.path.join(REPO, "assets", "fp_hand_poses.json")

FINGERS = {"index": 2, "middle": 3, "ring": 4, "pinky": 5}
# MakeHuman names the index metacarpal "metacarpal1", so finger f sits on metacarpal f - 1.
META = {2: "metacarpal1", 3: "metacarpal2", 4: "metacarpal3", 5: "metacarpal4"}

POSES = {
    # Idle hand: fingers in a gentle cascade, slightly fanned, thumb resting beside the index finger.
    "relaxed": {"fingers": {"index": (26, 34, 10), "middle": (32, 40, 12), "ring": (38, 45, 14), "pinky": (44, 48, 15)},
                "spread": {"index": 6, "ring": 4, "pinky": 10}, "cup": 5,
                "thumb": {"abd": 12, "opp": 6, "roll": 12, "mcp": 10, "ip": 12}},
    # Power grip on a 26 mm handle (torque wrench, nut driver, hacksaw grip, UV flashlight, jug handle). The handle
    # runs diagonally from the index base to the heel of the hand; the thumb wraps over it.
    "handle": {"fingers": {"index": (40, 53, 47), "middle": (70, 53, 40), "ring": (53, 105, 58), "pinky": (79, 90, 75)},
        "spread": {"index": 2, "ring": 3, "pinky": 6}, "cup": 10,
        "thumb": {"abd": 23, "opp": 59, "roll": 0, "mcp": 7, "ip": 22},
        "socket": {"at": (0.03449, -0.012, 0), "axis": (0, 0.34, 0.94)}, "radius": 0.013},
    # Power grip on a 22 mm handle (coolant jug handle, 10 mm ratchet).
    "handle_small": {"fingers": {"index": (42, 55, 51), "middle": (65, 62, 42), "ring": (56, 105, 62), "pinky": (86, 92, 68)},
        "spread": {"index": 2, "ring": 3, "pinky": 6}, "cup": 10,
        "thumb": {"abd": 23, "opp": 47, "roll": 0, "mcp": 7, "ip": 30},
        "socket": {"at": (0.03252, -0.012, 0), "axis": (0, 0.34, 0.94)}, "radius": 0.011},
    # Wrap on the 66 mm ThermoLock housing (also the 60 mm stock valve), thumb on the far side.
    "cylinder": {"fingers": {"index": (6, 52, 30), "middle": (37, 34, 32), "ring": (27, 56, 17), "pinky": (54, 66, 33)},
        "spread": {"index": 3, "ring": 3, "pinky": 7}, "cup": 8,
        "thumb": {"abd": 50, "opp": -1, "roll": 0, "mcp": 10, "ip": -9},
        "socket": {"at": (0.05472, 0.005, 0), "axis": (0, 0.15, 0.99)}, "radius": 0.033},
    # Wrap on a 48 mm body (UV dye bottle).
    "bottle": {"fingers": {"index": (18, 45, 27), "middle": (39, 47, 24), "ring": (38, 43, 15), "pinky": (21, 87, 41)},
        "spread": {"index": 3, "ring": 3, "pinky": 7}, "cup": 8,
        "thumb": {"abd": 43, "opp": 3, "roll": 0, "mcp": 18, "ip": -1},
        "socket": {"at": (0.04556, 0.005, 0), "axis": (0, 0.15, 0.99)}, "radius": 0.024},
    # Thumb and index pads on the head of a small part (M6 bolt, pin, fitting), palm down; the part
    # points out of the palm, the way a screw is started.
    "pinch": {"fingers": {"index": (89, 64, 21), "middle": (55, 70, 30), "ring": (65, 80, 38), "pinky": (72, 82, 38)},
        "spread": {"index": 2, "ring": 3, "pinky": 7}, "cup": 6,
        "thumb": {"abd": 45, "opp": 42, "roll": 0, "mcp": 10, "ip": 15},
        "socket": {"at": (0.05578, -0.03139, 0.01257), "axis": (1, 0, 0)}, "radius": 0.005},
    # Tripod on a 7 mm pencil: thumb, index and the side of the middle finger.
    "pen": {"fingers": {"index": (24, 43, 39), "middle": (55, 54, 26), "ring": (68, 80, 38), "pinky": (75, 82, 38)},
        "spread": {"index": 0, "ring": 3, "pinky": 7}, "cup": 8,
        "thumb": {"abd": 15, "opp": 35, "roll": 0, "mcp": 20, "ip": -11},
        "socket": {"at": (0.04722, 0.01062, 0.01449), "axis": (-0.3, -0.7, 0.65)}, "radius": 0.0035},
    # Wide wrap on a 100 mm can (the coffee can), thumb and fingers spread on its sides.
    "can": {"fingers": {"index": (5, 42, 31), "middle": (27, 38, 18), "ring": (26, 41, 11), "pinky": (22, 88, 38)},
        "spread": {"index": 3, "ring": 3, "pinky": 7}, "cup": 8,
        "thumb": {"abd": 69, "opp": 15, "roll": 0, "mcp": 2, "ip": 1},
        "socket": {"at": (0.07185, 0.005, 0), "axis": (0, 0.15, 0.99)}, "radius": 0.05},
    # Lower outer corner of an open book or a board: fingers behind it, thumb on the face. Socket +X runs
    # along the held edge, +Z through the board.
    "book": {"fingers": {"index": (4, 22, 4), "middle": (12, 20, -2), "ring": (13, 22, 6), "pinky": (10, 23, 6)},
        "spread": {"index": 6, "ring": 4, "pinky": 9}, "cup": 0,
        "thumb": {"abd": 42, "opp": 25, "roll": 0, "mcp": 23, "ip": 28},
        "socket": {"at": (0.03551, -0.035, 0), "axis": (0, 0, 1)}},
    # Open palm and finger pads on a surface.
    "flat": {"fingers": {"index": (12, 6, 16), "middle": (12, 22, 10), "ring": (14, 27, 20), "pinky": (14, 25, 5)},
        "spread": {"index": 8, "ring": 5, "pinky": 12}, "cup": 0,
        "thumb": {"abd": -23, "opp": -5, "roll": 0, "mcp": -11, "ip": -5},
        "socket": {"at": (0.03302, -0.03, 0), "axis": (0, 0, 1)}},
    # Symmetrical 10-and-2 steering wheel rim grip: clean finger wrap, natural inward-curved thumb along upper rim/spokes,
    # and gentle rim axis so wrists stay neutral without an outer-palm notch.
    "wheel": {"fingers": {"index": (44, 56, 44), "middle": (62, 56, 38), "ring": (56, 82, 46), "pinky": (68, 78, 52)},
        "spread": {"index": 2, "ring": 3, "pinky": 6}, "cup": 7,
        "thumb": {"abd": 23, "opp": 32, "roll": 13, "mcp": 18, "ip": 26},
        "socket": {"at": (0.03449, -0.012, 0), "axis": (0, 0.50, 0.866)}, "radius": 0.013},
    # Left-hand wall phone handset waist cradle: snug middle-shaft wrap, naturally curved opposing thumb pad,
    # and smooth hypothenar-to-wrist alignment.
    "phone_cradle": {"fingers": {"index": (44, 58, 42), "middle": (62, 64, 40), "ring": (62, 76, 46), "pinky": (70, 76, 48)},
        "spread": {"index": 2, "ring": 3, "pinky": 6}, "cup": 6,
        "thumb": {"abd": 23, "opp": 32, "roll": 10, "mcp": 16, "ip": 18},
        "socket": {"at": (0.03252, -0.012, 0), "axis": (0, 0.18, 0.984)}, "radius": 0.011},
    # Precision small-component inspection pinch (brass wax core, spring, valve half): poised 5-finger cascade with
    # index/middle cradling smoothly behind the lower barrel opposing the thumb pad, and an organic C-curve on ring/pinky.
    "inspect_pinch": {"fingers": {"index": (38, 40, 22), "middle": (50, 52, 28), "ring": (52, 50, 30), "pinky": (50, 46, 34)},
        "spread": {"index": 3, "ring": 3, "pinky": 5}, "cup": 6,
        "thumb": {"abd": 22, "opp": 46, "roll": 6, "mcp": 24, "ip": 30},
        "socket": {"auto_pinch_mid": True, "offset": (0.003, -0.009, 0.002), "axis": (1, 0, 0)}, "radius": 0.0095},
    # Tight M6 flange bolt-head pinch on the workbench: arched thumb and index meet cleanly while middle/ring/pinky tuck clear.
    "bolt_pinch": {"fingers": {"index": (50, 52, 26), "middle": (64, 70, 34), "ring": (68, 74, 36), "pinky": (72, 76, 38)},
        "spread": {"index": 2, "ring": 3, "pinky": 7}, "cup": 8,
        "thumb": {"abd": 22, "opp": 48, "roll": 6, "mcp": 26, "ip": 32},
        "socket": {"auto_pinch_mid": True, "axis": (1, 0, 0)}, "radius": 0.006},
}
# Two-handed holds during assembly: one hand holds the housing, the other fits the part.
COMBOS = {"two_hand": {"l": "cylinder", "r": "pinch"}, "manual_open": {"l": "book", "r": "book"},
          "can_tip": {"l": "can", "r": "can"}, "box_carry": {"l": "flat", "r": "flat"}, "idle": {"l": "relaxed", "r": "relaxed"}}

# First-person arm model. Positions are meters in the player's yaw frame: eye at the origin, +x right, +y up,
# -z forward, not pitched with the look. The right arm is given; mirror x for the left. The elbow comes from
# two-bone IK (pole down and out); the forearm aims from the elbow at the wrist, its roll is chosen to leave
# the smallest wrist bend, and the rest is bent at the wrist bone within these limits (degrees). bend is the
# angle between the forearm and the wrist-to-knuckle line; precision grips (pinch, pen) use bend_precision.
ARM = {"shoulder_r": (0.19, -0.24, 0.06), "upper": 0.30, "forearm": 0.27, "pole_r": (0.45, -1.0, 0.15),
       "wrist_limits": {"bend": 35, "bend_precision": 25, "extension": 20, "flexion": 45, "twist": 5},
       "forearm_rise_max": 0.55, "near_min": 0.05}
# Default hold per grip, as used for the review renders: where the held part's socket sits, its axis (the part
# may tilt up to tilt_max degrees to spare the wrist) and the look pitch the shot assumes. idle.wrist_r is the
# solved right wrist (glTF-space position and rotation in the yaw frame); the left hand mirrors it.
HOLDS = {
    "handle": {"pos": [0.05, -0.51, -0.33], "axis": [-0.85, 0.0, -0.5], "look_pitch": -40, "tilt_max": 15},
    "cylinder": {"pos": [0.05, -0.256, -0.26], "axis": [0.0, 1.0, 0.0], "look_pitch": -35, "tilt_max": 30},
    "bottle": {"pos": [0.05, -0.223, -0.287], "axis": [0.12, 1.0, 0.08], "look_pitch": -30, "tilt_max": 30},
    "pinch": {"pos": [0.04, -0.42, -0.33], "axis": [-0.2, -0.7, -0.6], "look_pitch": -40, "tilt_max": 35},
    "pen": {"pos": [0.075, -0.491, -0.376], "axis": [0.3, 0.8, 0.52], "look_pitch": -45, "tilt_max": 0},
    "flat": {"pos": [0.08, -0.55, -0.42], "axis": [0.0, -1.0, 0.0], "look_pitch": -45, "tilt_max": 0},
    "two_hand": {"l": {"pos": [-0.06, -0.47, -0.34], "axis": [0, 1, 0], "tilt_max": 20}, "r": {"pos": [-0.02, -0.4, -0.35], "axis": [0, -1, 0], "tilt_max": 35}, "look_pitch": -45},
    "manual_open": {"l": {"pos": [-0.14, -0.305, -0.299], "axis": [1, 0, 0], "tilt_max": 0}, "r": {"pos": [0.14, -0.305, -0.299], "axis": [1, 0, 0], "tilt_max": 0}, "look_pitch": -25},
    "can_tip": {"l": {"pos": [-0.0, -0.259, -0.289], "axis": [0, 0.8, -0.6], "tilt_max": 0}, "r": {"pos": [0.0, -0.259, -0.289], "axis": [0, 0.8, -0.6], "tilt_max": 0}, "look_pitch": -30},
    "box_carry": {"l": {"pos": [-0.15, -0.413, -0.316], "axis": [0, 1, 0], "tilt_max": 10}, "r": {"pos": [0.15, -0.413, -0.316], "axis": [0, 1, 0], "tilt_max": 10}, "look_pitch": -30},
    "idle": {"l": {"pos": [-0.17, -0.525, -0.32], "axis": [-1, 0, 0.15], "tilt_max": 20}, "r": {"pos": [0.17, -0.525, -0.32], "axis": [-1, 0, 0.15], "tilt_max": 20}, "look_pitch": -40, "wrist_r": {"pos": [0.2092, -0.5019, -0.2423], "quat": [0.25283, -0.80128, -0.28898, 0.45881]}},
}

# Blender (Z up) to glTF (Y up).
C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))


def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == arm and "cuff" not in o.name)
    arm.matrix_world = Matrix.Identity(4)
    return arm, body


class Hand:
    """One hand of the imported rig, with its frame and joint axes measured on the rest pose."""

    def __init__(self, arm, body, side):
        self.arm, self.side = arm, side
        self.W, k2, k5 = self.head("wrist"), self.head("finger2_1"), self.head("finger5_1")
        self.MID = (k2 + k5) * 0.5
        self.ALONG = (self.MID - self.W).normalized()
        lat = k2 - k5
        self.LAT = (lat - self.ALONG * lat.dot(self.ALONG)).normalized()
        self.cent = self._distal_centroids(body)
        n = self.ALONG.cross(self.LAT).normalized()
        if (self.cent["finger3_3"] - self.head("finger3_1")).dot(n) < 0:
            n = -n  # palm side: where the bind curl puts the fingertips
        self.N = n
        self.K2 = k2
        conv = self.W + self.ALONG * 0.025 + self.LAT * 0.022 + self.N * 0.03
        self.hinge = {}
        for f in FINGERS.values():
            j1, j2, j3 = self.head(f"finger{f}_1"), self.head(f"finger{f}_2"), self.head(f"finger{f}_3")
            u = (j2 - j1).normalized()
            h = u.cross((conv - j1).normalized()).normalized()
            if h.dot(u.cross(self.N)) < 0:
                h = -h
            segs = [u, (j3 - j2).normalized(), (self.cent[f"finger{f}_3"] - j3).normalized()]
            hs = [h]
            for k in (0, 1):
                c = segs[k].cross(segs[k + 1])
                hk = c.normalized() if c.length > 0.12 else h
                hs.append(hk if hk.dot(h) > 0 else -hk)
            self.hinge[f] = hs
        self.rest = self.measure(posed=False)

    def b(self, n):
        return n + "_" + self.side

    def head(self, n):
        return self.arm.data.bones[self.b(n)].head_local.copy()

    def phead(self, n):
        return self.arm.pose.bones[self.b(n)].head.copy()

    def delta(self, n):
        """Posed rotation of a bone relative to its rest, in armature space."""
        return (self.arm.pose.bones[self.b(n)].matrix.to_quaternion()
                @ self.arm.data.bones[self.b(n)].matrix_local.to_quaternion().inverted())

    def _distal_centroids(self, body):
        groups = {g.index: g.name for g in body.vertex_groups}
        acc = {}
        for v in body.data.vertices:
            if not v.groups:
                continue
            g = max(v.groups, key=lambda g: g.weight)
            nm = groups[g.group]
            if nm.endswith("_3_" + self.side) and g.weight > 0.6:
                acc.setdefault(nm[:-2], []).append(Vector(v.co))
        return {k: sum(v, Vector()) / len(v) for k, v in acc.items()}

    def pad(self, n):
        pb = self.arm.pose.bones[self.b(n)]
        return pb.matrix @ self.arm.data.bones[self.b(n)].matrix_local.inverted() @ self.cent[n]

    def measure(self, posed):
        hd = self.phead if posed else self.head
        out = {}
        for name, f in FINGERS.items():
            j1, j2, j3, m = hd(f"finger{f}_1"), hd(f"finger{f}_2"), hd(f"finger{f}_3"), hd(META[f])
            t = self.pad(f"finger{f}_3") if posed else self.cent[f"finger{f}_3"]
            h = (self.delta(f"finger{f}_1") if posed else Quaternion()) @ self.hinge[f][0]
            segs = [j1 - m, j2 - j1, j3 - j2, t - j3]
            ang = [math.degrees(math.atan2(segs[k].cross(segs[k + 1]).dot(h), segs[k].dot(segs[k + 1]))) for k in range(3)]
            u, mid = j2 - j1, hd("finger3_2") - hd("finger3_1")
            u, mid = u - self.N * u.dot(self.N), mid - self.N * mid.dot(self.N)
            sp = math.degrees(mid.angle(u)) if f != 3 else 0.0
            if f != 3 and (u - mid).dot(self.LAT) * (1 if f == 2 else -1) < 0:
                sp = -sp
            out[name] = ang + [sp]
        return out

    def rotate(self, n, q):
        pb = self.arm.pose.bones[self.b(n)]
        hd = pb.matrix.translation.copy()
        pb.matrix = Matrix.Translation(hd) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hd) @ pb.matrix
        bpy.context.view_layer.update()

    def clear(self):
        for pb in self.arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()

    def apply(self, p):
        self.clear()
        mirror = 1 if self.side == "r" else -1
        cup = math.radians(p.get("cup", 0.0))
        for f, k in ((4, 0.55), (5, 1.0)):
            # Positive cup rolls the ring and pinky metacarpals smoothly toward the palm (+N).
            self.rotate(META[f], Quaternion(self.ALONG, cup * k * mirror))
        for name, f in FINGERS.items():
            q_par = self.delta(META[f])
            nn, hh = q_par @ self.N, q_par @ self.hinge[f][0]
            if name in p.get("spread", {}):
                sp = math.radians(p["spread"][name] - self.rest[name][3])
                u = (q_par @ (self.head(f"finger{f}_2") - self.head(f"finger{f}_1"))).normalized()
                away = self.LAT if f == 2 else -self.LAT
                q = Quaternion(nn if u.cross(away).dot(nn) > 0 else -nn, sp)
                self.rotate(f"finger{f}_1", q)
                hh = q @ hh
            for seg in (1, 2, 3):
                d = math.radians(p["fingers"][name][seg - 1] - self.rest[name][seg - 1])
                ax = hh if seg == 1 else self.delta(f"finger{f}_{seg - 1}") @ self.hinge[f][seg - 1]
                self.rotate(f"finger{f}_{seg}", Quaternion(ax, d))
        th = p.get("thumb", {})
        t1 = (self.head("finger1_2") - self.head("finger1_1")).normalized()
        self.rotate("finger1_1", Quaternion(t1.cross(self.N).normalized(), math.radians(th.get("abd", 0.0))))
        hand = 1 if self.ALONG.cross(self.LAT).dot(self.N) > 0 else -1
        # Oppose inward across the palm symmetrically on both left (hand=+1) and right (hand=-1) hands.
        self.rotate("finger1_1", Quaternion(self.N, -math.radians(th.get("opp", 0.0)) * hand))
        self.rotate("finger1_1", Quaternion(self.delta("finger1_1") @ t1, math.radians(th.get("roll", 0.0)) * mirror))
        t2 = (self.head("finger1_3") - self.head("finger1_2")).normalized()
        ht = self.delta("finger1_1") @ t2.cross(self.K2 - self.head("finger1_2")).normalized()
        self.rotate("finger1_2", Quaternion(ht, math.radians(th.get("mcp", 0.0))))
        self.rotate("finger1_3", Quaternion(ht, math.radians(th.get("ip", 0.0))))

    def socket(self, p):
        """Socket position and axes (armature space) on the posed hand."""
        s = p["socket"]
        if s.get("auto_pinch_mid"):
            pos = 0.5 * (self.pad("finger1_3") + self.pad("finger2_3"))
            off = s.get("offset")
            if off:
                pos = pos + self.N * off[0] + self.ALONG * off[1] + self.LAT * off[2]
        else:
            a = s["at"]
            pos = self.MID + self.N * a[0] + self.ALONG * a[1] + self.LAT * a[2]
        ax = s["axis"]
        x = (self.N * ax[0] + self.ALONG * ax[1] + self.LAT * ax[2]).normalized()
        z = (self.N - x * self.N.dot(x)).normalized()
        return pos, x, z.cross(x), z


def gltf_pose(arm, side):
    """Posed bones of one hand as glTF parent-relative quaternions [x, y, z, w]."""
    out = {}
    for pb in arm.pose.bones:
        if not pb.name.endswith("_" + side) or not pb.name.startswith(("finger", "metacarpal")):
            continue
        g = C @ (pb.matrix.to_3x3() @ arm.data.bones[pb.name].matrix_local.to_3x3().inverted()) @ C.transposed()
        par = pb.parent
        gp = (C @ (par.matrix.to_3x3() @ arm.data.bones[par.name].matrix_local.to_3x3().inverted()) @ C.transposed()
              if par else Matrix.Identity(3))
        q = (gp.transposed() @ g).to_quaternion()
        if abs(q.angle) > 1e-4:
            out[pb.name] = [round(q.x, 6), round(q.y, 6), round(q.z, 6), round(q.w, 6)]
    return out


def fk_error(arm, side, quats):
    """Rebuild posed joint positions from rest offsets and the exported quaternions (as three.js would)."""
    worst = 0.0
    for pb in arm.pose.bones:
        if not pb.name.endswith("_" + side) or not pb.name.startswith(("finger", "metacarpal")):
            continue
        chain = []
        b = arm.data.bones[pb.name]
        while b:
            chain.append(b)
            b = b.parent
        chain.reverse()
        rot, pos = Matrix.Identity(3), C @ chain[0].head_local
        for i in range(1, len(chain)):
            q = quats.get(chain[i - 1].name, [0, 0, 0, 1])
            rot = rot @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix()
            pos = pos + rot @ (C @ (chain[i].head_local - chain[i - 1].head_local))
        worst = max(worst, (pos - C @ pb.head).length)
    return worst


def main():
    arm, body = load()
    hands = {s: Hand(arm, body, s) for s in ("l", "r")}
    data = {"source": "assets/fp_hands.glb", "convention": __doc__.strip().split("\n\n")[-1].replace("\n", " "),
            "poses": {}, "combos": COMBOS, "arm": ARM, "holds": HOLDS}
    for name, p in POSES.items():
        entry = {}
        for s, h in hands.items():
            h.apply(p)
            quats = gltf_pose(arm, s)
            err = fk_error(arm, s, quats)
            if err > 1e-4:
                raise RuntimeError(f"{name} {s}: forward kinematics off by {err * 1000:.3f} mm")
            rec = {"bones": quats}
            if "socket" in p:
                pos, x, y, z = h.socket(p)
                rot = (C @ Matrix((x, y, z)).transposed()).to_quaternion()
                rec["socket"] = {"pos": [round(v, 5) for v in C @ (pos - h.W)],
                                 "quat": [round(rot.x, 6), round(rot.y, 6), round(rot.z, 6), round(rot.w, 6)]}
                if "radius" in p:
                    rec["socket"]["radius"] = p["radius"]
            entry[s] = rec
        data["poses"][name] = entry
        print(f"[fp_hand_poses] {name}: {len(entry['r']['bones'])} bones per hand")
    with open(OUT, "w") as fh:
        json.dump(data, fh, indent=1)
    print(f"[fp_hand_poses] wrote {OUT}")


if __name__ == "__main__":
    main()
    sys.exit(0)
