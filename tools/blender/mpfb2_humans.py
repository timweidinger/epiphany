"""
Studio-sculpted Epiphany humans built from MPFB2 (MakeHuman Plugin for Blender, CC0 assets).

Each archetype is a MakeHuman hm08 body shaped by macro and detail targets, dressed in real
MakeHuman garment meshes, posed through the MakeHuman default rig, and then re-skinned onto the
7-bone glTF armature the game animates (root_bone, torso, head, arm_l, forearm_l, arm_r, forearm_r).

Run through tools/blender/crew_workers.py. Requires the MPFB2 extension and the MakeHuman asset
packs staged under /home/tim/projects/epiphany-assets/mpfb2_studio (see CREDITS.md for the packs and licenses):

    BLENDER_USER_RESOURCES=/home/tim/projects/epiphany-assets/mpfb2_studio/blender_user blender --background \
        --python tools/blender/crew_workers.py
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

import human_poses

STUDIO_DIR = os.environ.get("MPFB2_STUDIO_DIR", "/home/tim/projects/epiphany-assets/mpfb2_studio")
MPFB_MODULE = "bl_ext.user_default.mpfb"

LEFT, RIGHT = "L", "R"

import human_hair  # layered hair cards, brows, lashes and facial hair for every head

USE_HUMAN_HAIR = True


# ---------------------------------------------------------------------------
# MPFB2 bootstrap
# ---------------------------------------------------------------------------
def mpfb():
    """Import the MPFB2 services, enabling the extension if the scene reset dropped it."""
    import importlib
    try:
        importlib.import_module(MPFB_MODULE)
    except ImportError as exc:
        raise RuntimeError(
            "MPFB2 is not installed. Install the extension into "
            f"BLENDER_USER_RESOURCES={STUDIO_DIR}/blender_user (see CREDITS.md)."
        ) from exc
    if MPFB_MODULE not in bpy.context.preferences.addons:
        bpy.ops.preferences.addon_enable(module=MPFB_MODULE)
    return {
        "human": importlib.import_module(MPFB_MODULE + ".services.humanservice").HumanService,
        "target": importlib.import_module(MPFB_MODULE + ".services.targetservice").TargetService,
        "location": importlib.import_module(MPFB_MODULE + ".services.locationservice").LocationService,
    }


def asset_path(kind, name, ext=".mhclo"):
    """Find an asset file such as clothes/<name>/<anything>.mhclo in the MPFB user data."""
    root = os.path.join(mpfb()["location"].get_user_data(), kind, name)
    if not os.path.isdir(root):
        raise FileNotFoundError(f"MakeHuman asset not staged: {root}")
    for fn in sorted(os.listdir(root)):
        if fn.lower().endswith(ext):
            return os.path.join(root, fn)
    raise FileNotFoundError(f"No {ext} in {root}")


def read_mhmat(path):
    """Parse the few mhmat keys we use (texture paths resolve relative to the file)."""
    out = {}
    base = os.path.dirname(path)
    with open(path, "r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            parts = line.strip().split(None, 1)
            if len(parts) != 2:
                continue
            key, val = parts
            if key.endswith("Texture"):
                out[key] = os.path.normpath(os.path.join(base, val.strip()))
            elif key in ("diffuseColor", "shininess"):
                out[key] = val
    return out


# ---------------------------------------------------------------------------
# Body creation
# ---------------------------------------------------------------------------
def create_body(spec):
    """Create the hm08 basemesh with macro and detail targets plus the MakeHuman default rig."""
    api = mpfb()
    macro = api["target"].get_default_macro_info_dict()
    macro.update({k: v for k, v in spec["macro"].items() if k != "race"})
    macro["race"] = dict(spec["macro"]["race"])
    # Reach the target stature with MakeHuman's height target (longer legs and torso, same head)
    # instead of a uniform scale, which would grow or shrink the head with the body.
    lo, hi = 0.0, 1.0
    for _ in range(7):
        macro["height"] = 0.5 * (lo + hi)
        probe = api["human"].create_human(scale=0.1, feet_on_ground=True, macro_detail_dict=macro)
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        z0, z1 = _world_z_range(probe, dg)
        tall = z1 - z0
        bpy.data.objects.remove(probe, do_unlink=True)
        if tall < spec["height"]:
            lo = macro["height"]
        else:
            hi = macro["height"]
    macro["height"] = 0.5 * (lo + hi)
    body = api["human"].create_human(scale=0.1, feet_on_ground=True, macro_detail_dict=macro)
    body.name = spec["name"] + "_mh"
    for tname, weight in spec.get("details", {}).items():
        names = [tname]
        # "eye-bag-incr" style names without a side prefix apply to both sides.
        if tname.startswith("lr-"):
            names = ["l-" + tname[3:], "r-" + tname[3:]]
        for nm in names:
            path = api["target"].target_full_path(nm)
            if not path:
                raise FileNotFoundError(f"MakeHuman target not found: {nm}")
            api["target"].load_target(body, path, weight=float(weight), name=nm)
    rig = api["human"].add_builtin_rig(body, "default", import_weights=True)
    return body, rig


def add_asset(body, kind, name, asset_type):
    api = mpfb()
    obj = api["human"].add_mhclo_asset(
        asset_path(kind, name), body, asset_type=asset_type, subdiv_levels=0,
        material_type="MAKESKIN", set_up_rigging=True, interpolate_weights=True,
        import_subrig=False, import_weights=True)
    obj["mh_asset"] = name
    obj["mh_kind"] = kind
    return obj


# ---------------------------------------------------------------------------
# Posing through the MakeHuman default rig
# ---------------------------------------------------------------------------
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
        curl_fingers(rig, side, a.get("curl", (0.34, 0.46, 0.55, 0.62)), thumb=a.get("thumb", 0.22))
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




# ---------------------------------------------------------------------------
# Mesh capture: evaluated MakeHuman meshes -> numpy parts with 7-bone weights
# ---------------------------------------------------------------------------
GAME_BONES = ("root_bone", "torso", "head", "arm_l", "forearm_l", "arm_r", "forearm_r")
_FACE_PREFIXES = ("jaw", "levator", "oculi", "orbicularis", "oris", "risorius", "special",
                  "temporalis", "tongue", "eye.")


COMPAT_BONES = {  # identity control bones the game rotates: name -> MakeHuman bone it sits above
    "torso": "spine04", "head": "neck02", "arm_l": "upperarm01.L", "forearm_l": "lowerarm01.L",
    "arm_r": "upperarm01.R", "forearm_r": "lowerarm01.R",
}
_LID_NAMES = {"orbicularis03": "lid_upper", "orbicularis04": "lid_lower"}


def exported_bone(mh_bone):
    """True for MakeHuman default-rig bones that ship in the GLB skeleton."""
    if mh_bone.startswith(("toe", "breast", "tongue", "levator", "oculi", "oris", "risorius", "special", "temporalis")):
        return mh_bone.startswith("toe1-1")
    return True


def export_bone_name(mh_bone):
    """glTF-safe name: no dots (Three.js strips them), sides as _l / _r."""
    side = ""
    base = mh_bone
    if mh_bone[-2:] in (".L", ".R"):
        side, base = "_" + mh_bone[-1].lower(), mh_bone[:-2]
    base = {"root": "hips", "head": "skull"}.get(base, _LID_NAMES.get(base, base))
    return base.replace("-", "_").replace(".", "_") + side


def game_bone_mix(mh_bone):
    """Map a MakeHuman default-rig bone to weights on the 7 game bones."""
    side = mh_bone[-1].lower() if mh_bone[-2:] in (".L", ".R") else ""
    if mh_bone.startswith(("lowerarm", "wrist", "finger", "metacarpal")):
        return {"forearm_" + side: 1.0}
    if mh_bone.startswith("upperarm"):
        return {"arm_" + side: 1.0}
    if mh_bone.startswith("shoulder01"):
        return {"torso": 0.55, "arm_" + side: 0.45}
    if mh_bone == "head" or mh_bone.startswith(_FACE_PREFIXES):
        return {"head": 1.0}
    if mh_bone == "neck03":
        return {"head": 0.85, "torso": 0.15}
    if mh_bone == "neck02":
        return {"head": 0.55, "torso": 0.45}
    if mh_bone == "neck01":
        return {"head": 0.25, "torso": 0.75}
    if mh_bone.startswith(("spine01", "spine02", "spine03", "spine04", "clavicle", "breast")):
        return {"torso": 1.0}
    return {"root_bone": 1.0}


def capture_part(obj, depsgraph, scale, kind, rig_bones, extra_groups=()):
    """Evaluate modifiers (masks and armature) and return triangle soup arrays in meters."""
    ev = obj.evaluated_get(depsgraph)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=depsgraph)
    me.transform(obj.matrix_world)
    me.calc_loop_triangles()
    nv, nt, nl = len(me.vertices), len(me.loop_triangles), len(me.loops)
    pos = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", pos)
    pos = pos.reshape(nv, 3) * scale
    tri = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(nt, 3)
    tl = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tl)
    uv = np.zeros((nl, 2), np.float32)
    if me.uv_layers:
        buf = np.empty(nl * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", buf)
        uv = buf.reshape(nl, 2)
    nrm = np.empty(nl * 3, np.float32)
    me.corner_normals.foreach_get("vector", nrm)
    nrm = nrm.reshape(nl, 3)
    names = [g.name for g in obj.vertex_groups]
    mixes = [game_bone_mix(n) if n in rig_bones["fold"] else None for n in names]
    w = np.zeros((nv, 7), np.float32)
    # Full-skeleton weights: one column per exported bone. Weights on bones that do not ship
    # (face muscles, small toes) fold into the nearest exported ancestor.
    mw = np.zeros((nv, len(rig_bones["order"])), np.float32)
    fold = [rig_bones["fold"].get(n) for n in names]
    extra = {g: np.zeros(nv, np.float32) for g in extra_groups}
    for v in me.vertices:
        for ge in v.groups:
            nm = names[ge.group]
            mix = mixes[ge.group]
            if mix is not None:
                for gb, gw in mix.items():
                    w[v.index, GAME_BONES.index(gb)] += ge.weight * gw
                mw[v.index, fold[ge.group]] += ge.weight
            elif nm in extra:
                extra[nm][v.index] = ge.weight
    tot = w.sum(axis=1, keepdims=True)
    lost = tot[:, 0] < 1e-5
    w[lost, 0] = 1.0
    w /= np.maximum(w.sum(axis=1, keepdims=True), 1e-6)
    mw[mw.sum(axis=1) < 1e-5, rig_bones["order"].index("root")] = 1.0
    mw /= np.maximum(mw.sum(axis=1, keepdims=True), 1e-6)
    bpy.data.meshes.remove(me)
    return {
        "name": obj.name, "kind": kind, "pos": pos, "tri": tri,
        "uv": uv[tl].reshape(nt, 3, 2), "nrm": nrm[tl].reshape(nt, 3, 3), "w": w, "mw": mw,
        "extra": extra, "keep": np.ones(nt, bool), "mat": np.zeros(nt, np.int32),
        "asset": obj.get("mh_asset", ""),
    }


def tri_normals(part):
    p = part["pos"][part["tri"]]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(ln, 1e-12), p.mean(axis=1)


def build_bvh(parts):
    verts, tris, off = [], [], 0
    for p in parts:
        sel = p["tri"][p["keep"]]
        verts.append(p["pos"])
        tris.append(sel + off)
        off += len(p["pos"])
    if not tris or sum(len(t) for t in tris) == 0:
        return None
    v = np.concatenate(verts)
    t = np.concatenate(tris)
    return BVHTree.FromPolygons([Vector(x) for x in v], [tuple(int(i) for i in x) for x in t])


def cull_hidden(part, cover_bvh, max_dist=0.045, same_facing=False, protect_tri=None):
    """
    Mark triangles hidden when every probe ray leaving the surface hits an opaque cover layer.
    same_facing limits hits to layers that face the same way, so opposing surfaces such as the
    two inner thighs never hide each other.
    """
    if cover_bvh is None:
        return 0
    n, c = tri_normals(part)
    hidden = np.zeros(len(n), bool)
    for i in np.nonzero(part["keep"])[0]:
        if protect_tri is not None and protect_tri[i]:
            continue
        nv = Vector(n[i])
        if nv.length < 0.5:
            continue
        t1 = nv.orthogonal().normalized()
        t2 = nv.cross(t1)
        origin = Vector(c[i]) + nv * 0.0012
        blocked = True
        for d in (nv, nv + t1 * 0.7, nv - t1 * 0.7, nv + t2 * 0.7, nv - t2 * 0.7):
            d = d.normalized()
            hit = cover_bvh.ray_cast(origin, d, max_dist)
            if hit[0] is None or (same_facing and (hit[1].dot(d) <= 0.15 or hit[3] < 0.0015)):
                blocked = False
                break
        hidden[i] = blocked
    # Keep a one-triangle margin around everything visible so no cracks show at openings.
    visible_verts = np.zeros(len(part["pos"]), bool)
    visible_verts[part["tri"][part["keep"] & ~hidden].ravel()] = True
    hidden &= ~visible_verts[part["tri"]].any(axis=1)
    if protect_tri is not None:
        hidden &= ~protect_tri
    part["keep"] &= ~hidden
    return int(hidden.sum())


def clip_part(part, dist):
    """
    Cut a part along the zero level of a per-vertex signed distance, keeping the positive side.
    Straddling triangles are split with interpolated positions, UVs, normals and weights, so the
    cut edge is a clean line instead of a ragged triangle boundary.
    """
    pos, w, mw, tri = part["pos"], part["w"], part["mw"], part["tri"]
    new_pos, new_w, new_mw, cache = [], [], [], {}
    base = len(pos)

    def cut_vertex(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in cache:
            t = float(dist[a] / (dist[a] - dist[b]))
            new_pos.append(pos[a] + (pos[b] - pos[a]) * t)
            new_w.append(w[a] + (w[b] - w[a]) * t)
            new_mw.append(mw[a] + (mw[b] - mw[a]) * t)
            cache[key] = base + len(new_pos) - 1
        return cache[key]

    out = {k: [] for k in ("tri", "uv", "nrm", "keep", "mat")}

    def emit(i, corners):
        # corners: list of (vertex index, uv, normal)
        for j in range(1, len(corners) - 1):
            trio = (corners[0], corners[j], corners[j + 1])
            out["tri"].append([c[0] for c in trio])
            out["uv"].append([c[1] for c in trio])
            out["nrm"].append([c[2] for c in trio])
            out["keep"].append(part["keep"][i])
            out["mat"].append(part["mat"][i])

    inside = dist > 0.0
    for i in range(len(tri)):
        t = tri[i]
        ins = inside[t]
        if ins.all():
            emit(i, [(int(t[j]), part["uv"][i, j], part["nrm"][i, j]) for j in range(3)])
            continue
        if not ins.any():
            continue
        poly = []
        for j in range(3):
            a, b = int(t[j]), int(t[(j + 1) % 3])
            if inside[a]:
                poly.append((a, part["uv"][i, j], part["nrm"][i, j]))
            if inside[a] != inside[b]:
                f = float(dist[a] / (dist[a] - dist[b]))
                poly.append((cut_vertex(a, b),
                             part["uv"][i, j] + (part["uv"][i, (j + 1) % 3] - part["uv"][i, j]) * f,
                             part["nrm"][i, j] + (part["nrm"][i, (j + 1) % 3] - part["nrm"][i, j]) * f))
        emit(i, poly)
    if new_pos:
        part["pos"] = np.concatenate([pos, np.array(new_pos, np.float32)])
        part["w"] = np.concatenate([w, np.array(new_w, np.float32)])
        part["mw"] = np.concatenate([mw, np.array(new_mw, np.float32)])
    part["tri"] = np.array(out["tri"], np.int32).reshape(-1, 3)
    part["uv"] = np.array(out["uv"], np.float32).reshape(-1, 3, 2)
    part["nrm"] = np.array(out["nrm"], np.float32).reshape(-1, 3, 3)
    part["keep"] = np.array(out["keep"], bool)
    part["mat"] = np.array(out["mat"], np.int32)
    return len(dist), len(part["pos"])


def roll_sleeves(part, joints, length):
    """Cut both sleeves a given length past the elbow (rolled sleeves show the forearms)."""
    pos, w = part["pos"], part["w"]
    dist = np.ones(len(pos), np.float32)
    for el, wr, bi in (("l_el", "l_wr", 4), ("r_el", "r_wr", 6)):
        e = np.array((joints[el][0], -joints[el][2], joints[el][1]), np.float32)
        h = np.array((joints[wr][0], -joints[wr][2], joints[wr][1]), np.float32)
        axis = (h - e) / np.linalg.norm(h - e)
        proj = (pos - e) @ axis
        arm = (w[:, bi] + w[:, bi - 1]) > 0.5
        dist[arm] = np.minimum(dist[arm], length - proj[arm])
    clip_part(part, dist)


def uv_islands(part):
    """Label triangles by UV-connected island (union-find over welded UV corners)."""
    tri, uv = part["tri"], part["uv"]
    keys = {}
    parent = []

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    corner = np.empty((len(tri), 3), np.int64)
    for i in range(len(tri)):
        for j in range(3):
            k = (int(tri[i, j]), int(round(float(uv[i, j, 0]) * 8192)), int(round(float(uv[i, j, 1]) * 8192)))
            idx = keys.get(k)
            if idx is None:
                idx = len(parent)
                keys[k] = idx
                parent.append(idx)
            corner[i, j] = idx
    for i in range(len(tri)):
        a, b, c = find(corner[i, 0]), find(corner[i, 1]), find(corner[i, 2])
        parent[b] = a
        parent[find(c)] = a
    return np.array([find(corner[i, 0]) for i in range(len(tri))])


def visible_components(part, mask):
    """Connected components (by shared vertices) of the masked triangles."""
    tri = part["tri"]
    parent = np.arange(len(part["pos"]))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    idxs = np.nonzero(mask)[0]
    for i in idxs:
        a = find(tri[i, 0])
        parent[find(tri[i, 1])] = a
        parent[find(tri[i, 2])] = a
    labels = np.full(len(tri), -1, np.int64)
    for i in idxs:
        labels[i] = find(tri[i, 0])
    return labels


# ---------------------------------------------------------------------------
# Texture helpers
# ---------------------------------------------------------------------------
def load_rgba(path, colorspace="sRGB"):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = colorspace
    w, h = img.size
    buf = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)


def area_resize(arr, out_h, out_w):
    """Box-filter downsample (integer blocks) followed by bilinear to the exact size."""
    h, w = arr.shape[:2]
    fy, fx = max(1, h // out_h), max(1, w // out_w)
    if fy > 1 or fx > 1:
        hh, ww = (h // fy) * fy, (w // fx) * fx
        arr = arr[:hh, :ww].reshape(hh // fy, fy, ww // fx, fx, -1).mean(axis=(1, 3))
    h, w = arr.shape[:2]
    if (h, w) == (out_h, out_w):
        return arr
    ys = np.clip((np.arange(out_h) + 0.5) * h / out_h - 0.5, 0, h - 1)
    xs = np.clip((np.arange(out_w) + 0.5) * w / out_w - 0.5, 0, w - 1)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, h - 1), np.minimum(x0 + 1, w - 1)
    wy, wx = (ys - y0)[:, None, None], (xs - x0)[None, :, None]
    return ((arr[y0][:, x0] * (1 - wx) + arr[y0][:, x1] * wx) * (1 - wy)
            + (arr[y1][:, x0] * (1 - wx) + arr[y1][:, x1] * wx) * wy)


def crop_uv(arr, rect):
    """Crop an image array (row 0 is v=0) to a UV rectangle (u0, v0, u1, v1)."""
    h, w = arr.shape[:2]
    x0, x1 = int(max(0, math.floor(rect[0] * w))), int(min(w, math.ceil(rect[2] * w)))
    y0, y1 = int(max(0, math.floor(rect[1] * h))), int(min(h, math.ceil(rect[3] * h)))
    return arr[y0:y1, x0:x1]


def pack_image(name, arr, colorspace="sRGB", quality=72, tmp_dir="/tmp/epiphany_crew_tex_cache"):
    """Pack an array as a WebP image; the glTF exporter keeps WebP sources as they are."""
    os.makedirs(tmp_dir, exist_ok=True)
    h, w, ch = arr.shape
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, :ch] = np.clip(arr, 0.0, 1.0)
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    tmp = bpy.data.images.new(name + "_tmp", width=w, height=h, alpha=(ch == 4))
    tmp.colorspace_settings.name = colorspace
    tmp.alpha_mode = "STRAIGHT"
    tmp.pixels.foreach_set(rgba.ravel())
    path = os.path.join(tmp_dir, name + ".webp")
    tmp.filepath_raw = path
    tmp.file_format = "WEBP"
    tmp.save(filepath=path, quality=int(quality))
    bpy.data.images.remove(tmp)
    img = bpy.data.images.load(path, check_existing=False)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.alpha_mode = "STRAIGHT"
    img.pack()
    return img


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def rgb_to_hsv(rgb):
    mx, mn = rgb.max(axis=-1), rgb.min(axis=-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hr = ((g - b) / np.where(m, d, 1)) % 6
    hg = (b - r) / np.where(m, d, 1) + 2
    hb = (r - g) / np.where(m, d, 1) + 4
    h = np.where(mx == r, hr, np.where(mx == g, hg, hb))
    h = np.where(m, h / 6.0, 0.0)
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx


def recolor(rgb, rules, region_masks=None):
    """
    Recolor texture regions. Each rule: {"sel": name, "to": (r, g, b), "keep": 0..1}.
    Selectors: all, dark, light, blue, red, green, warm, neutral.
    The region's own luminance detail (weave, folds, stitching) is kept.
    """
    out = rgb.copy()
    h, s, v = rgb_to_hsv(rgb)
    lum = luminance(rgb)
    for rule in rules:
        sel = rule["sel"]
        if sel == "all":
            m = np.ones_like(lum, bool)
        elif sel == "dark":
            m = v < rule.get("v", 0.45)
        elif sel == "light":
            m = (v >= rule.get("v", 0.55)) & (s < rule.get("s", 0.35))
        elif sel == "blue":
            m = (h > 0.5) & (h < 0.75) & (s > rule.get("s", 0.18))
        elif sel == "red":
            m = ((h < 0.06) | (h > 0.92)) & (s > rule.get("s", 0.35))
        elif sel == "green":
            m = (h > 0.2) & (h < 0.45) & (s > rule.get("s", 0.18))
        elif sel == "warm":
            m = (h < 0.17) & (s > rule.get("s", 0.2))
        elif sel == "neutral":
            m = s < rule.get("s", 0.18)
        elif sel == "saturated":
            m = s > rule.get("s", 0.3)
        else:
            raise ValueError(sel)
        if "region" in rule:
            m &= region_masks[rule["region"]]
        if "uv_rect" in rule:
            u0, v0, u1, v1 = rule["uv_rect"]
            hh, ww = rgb.shape[:2]
            yy, xx = np.mgrid[0:hh, 0:ww]
            m &= (xx >= u0 * ww) & (xx <= u1 * ww) & (yy >= v0 * hh) & (yy <= v1 * hh)
        if "vmin" in rule:
            m &= v >= rule["vmin"]
        if "vmax" in rule:
            m &= v <= rule["vmax"]
        if not m.any():
            continue
        ref = float(np.median(lum[m])) + 1e-4
        detail = 1.0 + (np.clip(lum / ref, 0.25, rule.get("gain", 1.6)) - 1.0) * rule.get("contrast", 1.0)
        target = np.array(rule["to"], np.float32)[None, None, :] * detail[..., None]
        keep = rule.get("keep", 0.0)
        out[m] = (target * (1 - keep) + rgb * keep)[m]
    return np.clip(out, 0.0, 1.0)


def rasterize_tris(size_hw, uv_px, values):
    """Rasterize per-corner scalar values over triangles given pixel-space UVs (N, 3, 2)."""
    h, w = size_hw
    out = np.zeros((h, w), np.float32)
    for t in range(len(uv_px)):
        p = uv_px[t]
        x0, x1 = int(max(0, math.floor(p[:, 0].min()))), int(min(w - 1, math.ceil(p[:, 0].max())))
        y0, y1 = int(max(0, math.floor(p[:, 1].min()))), int(min(h - 1, math.ceil(p[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-9:
            continue
        a = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        b = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        c = 1 - a - b
        m = (a >= -0.02) & (b >= -0.02) & (c >= -0.02)
        val = a * values[t, 0] + b * values[t, 1] + c * values[t, 2]
        sub = out[y0:y1 + 1, x0:x1 + 1]
        sub[m] = np.maximum(sub[m], val[m])
    return out
HAIR_TINTS = {
    "dark": (0.085, 0.070, 0.062),
    "brown": (0.26, 0.17, 0.11),
    "chestnut": (0.30, 0.165, 0.10),
    "blonde": (0.70, 0.56, 0.36),
    "auburn": (0.33, 0.15, 0.08),
    "saltpepper": (0.56, 0.56, 0.57),
}
EYE_TEXTURES = {
    "brown": ("brown_eye.png", (0.94, 0.91, 0.86)),
    "espresso": ("brown_eye.png", (0.68, 0.64, 0.60)),
    "hazel": ("brownlight_eye.png", (1.0, 1.0, 0.92)),
    "blue": ("blue_eye.png", (1.0, 1.0, 1.0)),
    "green": ("green_eye.png", (1.0, 1.0, 1.0)),
}
SKIN_KINDS = ("face", "skin")
ALPHA_KINDS = ("hair", "brow", "lash", "lens")


def _fresh_material(cw, name, **kw):
    old = bpy.data.materials.get(name)
    if old is not None:
        bpy.data.materials.remove(old)
    return cw.make_pbr_mat(name, **kw)


def skin_grade(rgb, spec):
    """
    MakeHuman skin diffuse maps are pale, flat albedo. Under the game's key lights, sheen and
    bloom they blow out, so deepen and saturate them a little before applying the tone tint.
    """
    g = spec.get("skin_gamma", 1.22)
    tint = np.array(spec.get("skin_tint", (1.0, 1.0, 1.0)), np.float32)
    out = np.clip(rgb, 0.0, 1.0) ** g
    lum = luminance(out)[..., None]
    out = lum + (out - lum) * spec.get("skin_sat", 1.02)
    return np.clip(out * tint[None, None, :], 0.0, 1.0)


def _stubble_noise(h, w, seed):
    rng = np.random.default_rng(seed)
    return rng.random((h, w)).astype(np.float32)


def build_face_textures(cw, spec, body, shared, head_mask):
    """Crop the head UV island, paint the scalp underlay, and build the face material."""
    mat_name = "mat_face_" + spec["key"]
    if mat_name in shared:
        return shared[mat_name]
    tex = read_mhmat(asset_path("skins", spec["skin"], ".mhmat"))["diffuseTexture"]
    src = load_rgba(tex)[:, :, :3]
    rect = shared["head_rect"]
    fh, fw = shared["face_res"]
    face = skin_grade(area_resize(crop_uv(src, rect), fh, fw), spec)

    # Scalp underlay: hair-colored stubble that fades at the hairline, under the hair cards.
    uvs = body["uv"][head_mask]
    px = np.empty_like(uvs)
    px[..., 0] = (uvs[..., 0] - rect[0]) / (rect[2] - rect[0]) * fw
    px[..., 1] = (uvs[..., 1] - rect[1]) / (rect[3] - rect[1]) * fh
    scalp_w = body["extra"]["scalp"][body["tri"][head_mask]]
    mask = rasterize_tris((fh, fw), px, scalp_w)
    # Subtle recessed scalp-shadow tint strictly inside the hair interior so micro-gaps never flash stark pink skin.
    hcol_key = spec["hair"]["color"]
    if USE_HUMAN_HAIR:
        density = 0.12 if hcol_key in ("blonde", "saltpepper") else 0.30
        recede = max(spec["hair"].get("recede", 2), 4)
    else:
        density = spec["hair"].get("scalp", 0.85)
        recede = spec["hair"].get("recede", 2)
    # Compute full-ear mask (outer pinna, concha, tragus, and lower earlobe, strictly behind front cheeks) early
    # so scalp underlay never mottles the ear margin and ear highlights/roughness clamp uniformly across all heads.
    tri_ear = body["tri"][head_mask]
    hp_ear = body["pos"][tri_ear]
    flat_ear = hp_ear.reshape(-1, 3)
    cx_e = float(np.median(flat_ear[:, 0]))
    lat_max_e = max(float(np.percentile(np.abs(flat_ear[:, 0] - cx_e), 99.5)), 0.06)
    zmin_e, zmax_e = float(flat_ear[:, 2].min()), float(flat_ear[:, 2].max())
    zspan_e = max(zmax_e - zmin_e, 0.15)
    ymin_e, ymax_e = float(flat_ear[:, 1].min()), float(flat_ear[:, 1].max())
    yspan_e = max(ymax_e - ymin_e, 0.15)
    sm_e = lambda e0, e1, val: np.clip((val - e0) / max(e1 - e0, 1e-6), 0.0, 1.0) ** 2 * (3.0 - 2.0 * np.clip((val - e0) / max(e1 - e0, 1e-6), 0.0, 1.0))
    ear_lat = np.abs(hp_ear[..., 0] - cx_e) / lat_max_e
    ear_zn = (hp_ear[..., 2] - zmin_e) / zspan_e
    ear_yn = (hp_ear[..., 1] - ymin_e) / yspan_e
    ear_w = (sm_e(0.60, 0.74, ear_lat)
             * sm_e(0.16, 0.26, ear_zn) * (1.0 - sm_e(0.65, 0.76, ear_zn))
             * sm_e(0.28, 0.40, ear_yn) * (1.0 - sm_e(0.68, 0.80, ear_yn)))
    px_unit = max(1, fw // 448)
    ear_m = cw._box_blur_2d(rasterize_tris((fh, fw), px, ear_w.astype(np.float32)), 2 * px_unit)

    # Blur radii follow the texture size, so the hairline stays a soft gradient at any resolution.
    for _ in range(recede):
        mask = np.minimum(mask, cw._box_blur_2d(mask, 3 * px_unit))
    mask = cw._box_blur_2d(cw._box_blur_2d(cw._box_blur_2d(mask, 5 * px_unit), 4 * px_unit), 3 * px_unit)
    mask = np.clip((mask - 0.25) / 0.6, 0.0, 1.0) * density * (1.0 - np.clip(ear_m * 2.4, 0.0, 1.0))
    hair_rgb = np.array(HAIR_TINTS[spec["hair"]["color"]], np.float32)
    grain = 0.84 + 0.30 * _stubble_noise(fh, fw, 11)
    under = hair_rgb[None, None, :] * grain[..., None] * 0.9
    face = face * (1 - mask[..., None]) + (face * 0.35 + under * 0.65) * mask[..., None]
    if spec.get("stubble", 0.0) > 0.0:
        # Five o'clock shadow: below the nose, forward of the ears, above the jaw line, off the lips.
        tri_h = body["tri"][head_mask]
        hp = body["pos"][tri_h]
        flat = hp.reshape(-1, 3)
        tip = flat[np.argmin(flat[:, 1])]
        chin_z = float(flat[flat[:, 1] < tip[1] + 0.045][:, 2].min())
        unit = max(float(tip[2]) - chin_z, 0.03)
        sm = lambda e0, e1, x: np.clip((x - e0) / (e1 - e0), 0.0, 1.0) ** 2 * (3 - 2 * np.clip((x - e0) / (e1 - e0), 0.0, 1.0))
        bw = (sm(0.12, 0.30, (tip[2] - hp[..., 2]) / unit) * (1.0 - sm(tip[1] + 0.080, tip[1] + 0.120, hp[..., 1]))
              * sm(chin_z - 0.050, chin_z - 0.012, hp[..., 2]) * (1.0 - body["extra"]["lips"][tri_h]))
        stub_blur = 2 * px_unit if spec.get("key") == "packer" else 4 * px_unit
        bm = cw._box_blur_2d(rasterize_tris((fh, fw), px, bw.astype(np.float32)), stub_blur) * spec["stubble"]
        speck = (0.76 + 0.44 * cw._box_blur_2d(_stubble_noise(fh, fw, 23), max(1, px_unit)))[..., None]
        face = face * (1 - bm[..., None]) + (face * 0.52 + hair_rgb[None, None, :] * speck * 0.48) * bm[..., None]
    if spec.get("face_warmth"):
        # Subtle photographic cheek subsurface warmth and natural rose lip tone under flat overhead fluorescents.
        tri_h = body["tri"][head_mask]
        hp = body["pos"][tri_h]
        flat = hp.reshape(-1, 3)
        tip = flat[np.argmin(flat[:, 1])]
        chin_z = float(flat[flat[:, 1] < tip[1] + 0.045][:, 2].min())
        unit = max(float(tip[2]) - chin_z, 0.03)
        cx_h = float(np.median(flat[:, 0]))
        lat_h = np.abs(hp[..., 0] - cx_h)
        dz_h = (hp[..., 2] - tip[2]) / unit
        df_h = (hp[..., 1] - tip[1]) / unit
        # Soft malar cheekbone warmth peaking gently below the outer eye / beside the nose bridge.
        cheek_w = (np.exp(-((lat_h - 0.044) / 0.024) ** 2)
                   * np.exp(-((dz_h - 0.12) / 0.34) ** 2)
                   * np.exp(-((df_h - 0.42) / 0.48) ** 2))
        cheek_m = cw._box_blur_2d(rasterize_tris((fh, fw), px, cheek_w.astype(np.float32)), 8 * px_unit)
        warm_cheek = np.array((1.03, 0.90, 0.86), np.float32)[None, None, :]
        face = np.clip(face * (1.0 - 0.24 * cheek_m[..., None] + 0.24 * cheek_m[..., None] * warm_cheek), 0.0, 1.0)
        lip_m = cw._box_blur_2d(rasterize_tris((fh, fw), px, body["extra"]["lips"][tri_h].astype(np.float32)), 3 * px_unit)
        lip_tint = np.array((0.86, 0.52, 0.50), np.float32)[None, None, :]
        face = np.clip(face * (1.0 - 0.32 * lip_m[..., None]) + (face * 0.42 + lip_tint * 0.58) * (0.32 * lip_m[..., None]), 0.0, 1.0)

    # Normalize baked ear lighting across full pinna & lower earlobes: sample STRICTLY front cheek skin (ear_yn < 0.34,
    # never back-of-head hair!) and lift dark photogrammetry ear shadows to match warm cheek tone across every cast member.
    cheek_lat_m = (ear_lat > 0.18) & (ear_lat < 0.52) & (ear_zn > 0.30) & (ear_zn < 0.55) & (ear_yn < 0.34)
    cheek_m_ref = rasterize_tris((fh, fw), px, cheek_lat_m.astype(np.float32)) > 0.5
    if np.any(cheek_m_ref) and np.any(ear_m > 0.05):
        face_lum = luminance(face)
        cheek_med = float(np.median(face_lum[cheek_m_ref]))
        cheek_rgb = np.median(face[cheek_m_ref], axis=0).astype(np.float32)
        ew = np.clip(ear_m * 1.85, 0.0, 1.0)
        # 1. Lift dark-baked ear shadows smoothly toward warm front cheek tone (preserving ~14% subtle anatomical crease depth).
        floor_lum = max(cheek_med * 0.94, 0.055)
        dark_def = np.clip((floor_lum - face_lum) / max(floor_lum, 1e-4), 0.0, 1.0)
        target_ear = cheek_rgb[None, None, :] * (0.86 + 0.12 * np.clip(face_lum / max(floor_lum, 1e-4), 0.0, 1.0))[..., None]
        lift_mix = (dark_def * 0.94 * ew)[..., None]
        face = np.clip(face * (1.0 - lift_mix) + target_ear * lift_mix, 0.0, 1.0)
        # 2. Cap bright photographic specular hotspots on ear pinna/lobes without darkening normal skin tone.
        face_lum2 = luminance(face)
        cap_lum = max(cheek_med * 0.98, 0.060)
        over = np.clip((face_lum2 - cap_lum) / np.maximum(face_lum2, 1e-4), 0.0, 0.50)
        damp = 1.0 - over * ew
        face = np.clip(face * damp[..., None], 0.0, 1.0)

    albedo = pack_image("tex_face_" + spec["key"], face, "sRGB", quality=shared["q_face"])

    age = spec.get("skin_relief", "standard")
    nkey = "face_nrm_" + age
    if nkey not in shared:
        lum = luminance(area_resize(crop_uv(src, rect), fh // 2, fw // 2))
        hp = lum - cw._box_blur_2d(lum, 5)
        strength = {"smooth": 2.2, "standard": 3.6, "weathered": 5.2}[age]
        shared[nkey] = pack_image("tex_face_norm_" + age, cw._height_to_normal(hp, strength), "Non-Color", quality=60)
        # Keep face roughness naturally satin-matte under overhead fluorescent lights, and extra matte (>= 0.98) on earlobes.
        ear_half = area_resize(ear_m[..., None], fh // 2, fw // 2)[..., 0]
        rough = np.clip(0.84 - hp * 1.0, 0.72, 0.94)
        rough = np.maximum(rough, 0.985 * np.clip(ear_half * 1.85, 0.0, 1.0))
        orm = np.stack([np.ones_like(rough), rough, np.zeros_like(rough)], axis=-1)
        shared["face_orm_" + age] = pack_image("tex_face_orm_" + age, orm, "Non-Color", quality=88)
    mat = _fresh_material(cw, mat_name, albedo_img=albedo, normal_img=shared[nkey],
                          orm_img=shared["face_orm_" + age], normal_strength=0.46, specular=0.25)
    shared[mat_name] = mat
    return mat


def build_skin_atlas(cw, spec, body, skin_mask, shared, layout_only=False, rig_bones=None, joints=None):
    """
    Pack only the visible hand, forearm and neck skin into one small atlas; remap the UVs.
    With layout_only=True, return the graded atlas array instead of a material.
    """
    name = "mat_skin_" + spec["skin_key"]
    if not skin_mask.any():
        return _fresh_material(cw, name, albedo_rgb=(0.7, 0.5, 0.4))
    tex = read_mhmat(asset_path("skins", spec["skin"], ".mhmat"))["diffuseTexture"]
    src = load_rgba(tex)[:, :, :3]
    labels = visible_components(body, skin_mask)
    isl = body["_islands"]
    # A component is one connected visible patch inside one UV island.
    combo = {}
    for i in np.nonzero(skin_mask)[0]:
        combo.setdefault((int(labels[i]), int(isl[i])), []).append(i)
    tiles = []
    for idxs in combo.values():
        idxs = np.array(idxs)
        uv = body["uv"][idxs].reshape(-1, 2)
        lo, hi = uv.min(axis=0) - 0.004, uv.max(axis=0) + 0.004
        tiles.append({"idx": idxs, "lo": lo, "hi": hi})
    size = shared["skin_res"]
    tiles.sort(key=lambda t: -(t["hi"][1] - t["lo"][1]))

    def layout(density):
        x = y = row_h = 0
        for t in tiles:
            tw = max(4, int(math.ceil((t["hi"][0] - t["lo"][0]) * density)))
            th = max(4, int(math.ceil((t["hi"][1] - t["lo"][1]) * density)))
            if tw > size:
                return False
            if x + tw > size:
                x, y, row_h = 0, y + row_h + 2, 0
            t["rect"] = (x, y, tw, th)
            x += tw + 2
            row_h = max(row_h, th)
        return y + row_h <= size

    lo_d, hi_d = 50.0, shared.get("max_density", 6000.0)
    for _ in range(24):
        mid = 0.5 * (lo_d + hi_d)
        if layout(mid):
            lo_d = mid
        else:
            hi_d = mid
    layout(lo_d)
    atlas = np.zeros((size, size, 3), np.float32)
    atlas[:] = skin_grade(src[8:9, 8:9], spec)[0, 0]
    deep_ref = None
    palm_v = None
    if spec.get("skin_key") == "deep":
        # Per-vertex true MakeHuman bone-weight & anatomical wrist-crease mask so 100% of Stan's volar & dorsal
        # forearm above the wrist crease matches deep_ref rich dark brown, and subtle palm warmth is strictly
        # restricted to hand/metacarpal/finger palmar pads well below the wrist crease (NEVER lowerarm/forearm!).
        nv_b = len(body["pos"])
        palm_v = np.zeros(nv_b, np.float32)
        hand_w = np.zeros(nv_b, np.float32)
        arm_w = np.zeros(nv_b, np.float32)
        if rig_bones is not None and "order" in rig_bones:
            order_b = rig_bones["order"]
            hand_cols_b = [i for i, nm in enumerate(order_b) if nm.startswith(("wrist", "metacarpal", "finger"))]
            arm_cols_b = [i for i, nm in enumerate(order_b) if nm.startswith(("lowerarm", "upperarm", "shoulder", "clavicle"))]
            if hand_cols_b:
                hand_w = body["mw"][:, hand_cols_b].sum(axis=1)
            if arm_cols_b:
                arm_w = body["mw"][:, arm_cols_b].sum(axis=1)
        # Smooth vertex normals for inward palmar facing detection.
        vn_b = np.zeros((nv_b, 3), np.float32)
        tn_b, _ = tri_normals(body)
        for cj in range(3):
            np.add.at(vn_b, body["tri"][:, cj], tn_b)
        vn_b /= np.maximum(np.linalg.norm(vn_b, axis=1, keepdims=True), 1e-8)

        # Compute anatomical projection strictly past each wrist crease along the forearm-to-hand axis.
        sm = lambda e0, e1, val: np.clip((val - e0) / max(e1 - e0, 1e-6), 0.0, 1.0) ** 2 * (3.0 - 2.0 * np.clip((val - e0) / max(e1 - e0, 1e-6), 0.0, 1.0))
        if joints is not None and all(k in joints for k in ("l_el", "l_wr", "r_el", "r_wr")):
            for sx_arm, el_k, wr_k in ((1.0, "l_el", "l_wr"), (-1.0, "r_el", "r_wr")):
                el_p = np.array((joints[el_k][0], -joints[el_k][2], joints[el_k][1]), np.float32)
                wr_p = np.array((joints[wr_k][0], -joints[wr_k][2], joints[wr_k][1]), np.float32)
                h_dir = wr_p - el_p
                h_dir /= max(float(np.linalg.norm(h_dir)), 1e-6)
                proj_past = (body["pos"] - wr_p[None, :]) @ h_dir
                on_side = (body["pos"][:, 0] * sx_arm) > 0.05
                # Strictly below wrist crease (>= 3.2 cm past wrist bone), strictly hand/finger bones, facing palm-inward.
                bone_ok = sm(0.86, 0.96, hand_w) * (1.0 - sm(0.01, 0.08, arm_w))
                dist_ok = sm(0.032, 0.062, proj_past)
                inward_ok = sm(0.14, 0.48, -sx_arm * vn_b[:, 0] + 0.35 * vn_b[:, 1])
                palm_v = np.maximum(palm_v, np.where(on_side, bone_ok * dist_ok * inward_ok, 0.0).astype(np.float32))

        # Reference rich dark brown skin tone sampled strictly from Stan's forearm/upper-arm tiles (matched to face).
        arm_samples = []
        for t in tiles:
            tri_v = body["tri"][t["idx"]]
            if float(arm_w[tri_v].mean()) > 0.35 and float(hand_w[tri_v].mean()) < 0.15:
                p0 = area_resize(crop_uv(src, (t["lo"][0], t["lo"][1], t["hi"][0], t["hi"][1])), 32, 32)
                g0 = skin_grade(p0, spec)
                dark_m = luminance(g0) < 0.24
                if np.any(dark_m):
                    arm_samples.append(g0[dark_m])
        if arm_samples:
            deep_ref = np.median(np.concatenate(arm_samples, axis=0), axis=0).astype(np.float32)
        else:
            deep_ref = np.array((0.218, 0.128, 0.084), np.float32)
        # Keep forearm/arm reference tone calibrated to Stan's face_mechanic rich dark brown (lum ~ 0.126) so
        # upward-tilted volar forearms under overhead fluorescents match his face, bicep, and hanging arm seamlessly.
        ref_l0 = float(luminance(deep_ref))
        if ref_l0 > 0.130:
            deep_ref = (deep_ref * (0.126 / ref_l0)).astype(np.float32)
        # Fill atlas gutters with deep_ref so mipmaps never bleed lighter tan edges onto Stan's forearm seams.
        atlas[:] = deep_ref
    for t in tiles:
        x, y, tw, th = t["rect"]
        patch = area_resize(crop_uv(src, (t["lo"][0], t["lo"][1], t["hi"][0], t["hi"][1])), th, tw)
        graded = skin_grade(patch, spec)
        if spec.get("skin_key") == "deep" and deep_ref is not None and palm_v is not None:
            # Rasterize per-texel anatomical palm mask directly into this tile's (th, tw) pixel grid.
            t_uv = body["uv"][t["idx"]]
            t_px = np.empty_like(t_uv)
            t_px[..., 0] = (t_uv[..., 0] - t["lo"][0]) / max(t["hi"][0] - t["lo"][0], 1e-6) * tw
            t_px[..., 1] = (t_uv[..., 1] - t["lo"][1]) / max(t["hi"][1] - t["lo"][1], 1e-6) * th
            palm_m = cw_blur(rasterize_tris((th, tw), t_px, palm_v[body["tri"][t["idx"]]]), 2)[..., None]
            palm_m = np.clip(palm_m, 0.0, 1.0)
            pl = luminance(graded)
            ref_l = float(luminance(deep_ref))
            # Forearm/wrist/dorsal hand/arm/neck (palm_m == 0): strictly uniform rich dark brown matching deep_ref
            # with tight micro-grain (never lifting lighter volar UV texels above dorsal skin).
            micro = np.clip(pl / np.maximum(np.median(pl), 0.12), 0.94, 1.03)[..., None]
            forearm_col = np.clip(deep_ref[None, None, :] * micro, 0.0, 1.0)
            # Palmar pads strictly below wrist crease (palm_m > 0): subtle warm brown palm (never pale pink-tan).
            crease = np.clip(pl / np.maximum(np.percentile(pl, 78), 0.15), 0.84, 1.04)[..., None]
            warm_palm = np.clip(deep_ref[None, None, :] * np.array((1.07, 1.05, 1.02), np.float32)[None, None, :] * crease, 0.0, 1.0)
            graded = forearm_col * (1.0 - palm_m) + warm_palm * palm_m
        atlas[y:y + th, x:x + tw] = graded
        uv = body["uv"][t["idx"]]
        uv[..., 0] = (x + (uv[..., 0] - t["lo"][0]) / (t["hi"][0] - t["lo"][0]) * tw) / size
        uv[..., 1] = (y + (uv[..., 1] - t["lo"][1]) / (t["hi"][1] - t["lo"][1]) * th) / size
        body["uv"][t["idx"]] = uv
    if layout_only:
        return atlas
    albedo = pack_image("tex_skin_" + spec["skin_key"], atlas, "sRGB", quality=shared["q_skin"])
    is_deep = spec.get("skin_key") == "deep"
    return _fresh_material(cw, name, albedo_img=albedo, roughness=(0.95 if is_deep else 0.85), specular=(0.04 if is_deep else 0.18))


IRIS_UV_RADIUS = 0.22  # epiphany_human_shaders.js expects the iris at UV (0.5, 0.5) with this radius


def build_eye_materials(cw, spec, shared, eyep):
    """
    One eyeball tile per eye color with the iris centered at UV (0.5, 0.5), which is the layout
    the runtime eye shader assumes. Both eyes are remapped onto the same tile.
    """
    key = spec["eyes"]
    fn, tint = EYE_TEXTURES[key]
    root = os.path.join(mpfb()["location"].get_user_data(), "eyes", "materials")
    if "eye_alpha" not in shared:
        shared["eye_alpha"] = load_rgba(os.path.join(root, fn))[:, :, 3].copy()
    # Iris center and radius per eye, measured in the texture: the saturated disc inside the
    # UV footprint of each eyeball.
    tri, uv, pos = eyep["tri"], eyep["uv"], eyep["pos"]
    side = pos[tri].mean(axis=1)[:, 0] > 0.0
    if "eye_iris" not in shared:
        rgb = load_rgba(os.path.join(root, fn))[:, :, :3]
        h, w = rgb.shape[:2]
        _, sat, val = rgb_to_hsv(rgb)
        yy, xx = np.mgrid[0:h, 0:w]
        found = {}
        for flag in (True, False):
            fuv = uv[side == flag].reshape(-1, 2)
            lo, hi = fuv.min(axis=0), fuv.max(axis=0)
            box = (xx >= lo[0] * w) & (xx <= hi[0] * w) & (yy >= lo[1] * h) & (yy <= hi[1] * h)
            disc = box & (((sat > 0.42) & (val > 0.12)) | (val < 0.10))
            n = max(int(disc.sum()), 1)
            found[flag] = (np.array((xx[disc].mean() / w, yy[disc].mean() / h), np.float32), math.sqrt(n / math.pi) / w)
        shared["eye_iris"] = found
    centers = {flag: shared["eye_iris"][flag][0] for flag in (True, False)}
    half = shared["eye_iris"][True][1] / (2.0 * IRIS_UV_RADIUS)
    for flag in (True, False):
        idx = np.nonzero(side == flag)[0]
        eyep["uv"][idx] = (uv[idx] - centers[flag]) / (2.0 * half) + 0.5
    mname = "mat_eye_" + key
    if mname not in shared:
        rgb = load_rgba(os.path.join(root, fn))[:, :, :3]
        c = centers[True]
        tile = area_resize(crop_uv(rgb, (c[0] - half, c[1] - half, c[0] + half, c[1] + half)), 256, 256)
        img = pack_image("tex_eye_" + key, tile * np.array(tint, np.float32)[None, None, :], "sRGB", quality=82)
        # One wet, clear-coated eyeball. A separate transparent cornea shell would cast a shadow
        # map shadow onto the iris at runtime, so the gloss lives on the ball itself.
        shared[mname] = _fresh_material(cw, mname, albedo_img=img, roughness=0.10, specular=0.70,
                                        clearcoat=1.0, clearcoat_roughness=0.03)
    return shared[mname]


def build_card_material(cw, name, tex_path, tint, res, shared, normal=True, gain=1.0, quality=80, alpha_edge=(0.22, 0.60)):
    """Alpha-blended strand card material (hair, eyebrows, lashes) tinted to the hair color."""
    if name in shared:
        return shared[name]
    rgba = area_resize(load_rgba(tex_path), res, res)
    lum = luminance(rgba[:, :, :3])
    a = rgba[:, :, 3]
    ref = float((lum * a).sum() / max(a.sum(), 1e-3)) + 1e-3
    # The runtime hair shader cuts cards with a per-strand alpha threshold of up to 0.72, which
    # erases soft MakeHuman strand alpha. Firm up the strand cores so they survive the cut.
    t = np.clip((a - alpha_edge[0]) / (alpha_edge[1] - alpha_edge[0]), 0.0, 1.0)
    a = t * t * (3.0 - 2.0 * t)
    detail = np.clip(lum / ref, 0.2, 2.4)
    # Transparent texels are black in the source. Give them the mean strand color instead, so
    # texture filtering and the path tracer never pull a dark fringe in at the card edges.
    detail = 1.0 + (detail - 1.0) * np.clip(rgba[:, :, 3] * 3.0, 0.0, 1.0)
    rgb = np.array(tint, np.float32)[None, None, :] * detail[..., None] * gain
    out = np.concatenate([np.clip(rgb, 0, 1), np.clip(a, 0, 1)[..., None]], axis=-1)
    img = pack_image("tex_" + name[4:], out, "sRGB", quality=quality)
    nimg = None
    if normal:
        nimg = pack_image("tex_" + name[4:] + "_norm", cw._height_to_normal(area_resize(lum[..., None], res // 2, res // 2)[..., 0], 3.0),
                          "Non-Color", quality=55)
    mat = _fresh_material(cw, name, albedo_img=img, normal_img=nimg, roughness=0.42, specular=0.45,
                          alpha_blend=True, double_sided=True, normal_strength=0.6)
    shared[name] = mat
    return mat


def garment_region_masks(part, joints, res):
    """
    UV-space masks of a garment's upper and lower pieces. Each UV island is one sewn panel;
    panels that mostly follow the legs and pelvis are "lower", all others are "upper".
    """
    isl = uv_islands(part)
    root_w = part["w"][:, 0][part["tri"]].mean(axis=1)
    lower_tri = np.zeros(len(isl), bool)
    for i in np.unique(isl):
        m = isl == i
        lower_tri[m] = root_w[m].mean() > 0.5
    px = part["uv"] * res
    ones = np.ones((len(isl), 3), np.float32)
    grow = lambda mk: cw_blur(mk, 2) > 0.02
    return {"upper": grow(rasterize_tris((res, res), px[~lower_tri], ones[~lower_tri])),
            "lower": grow(rasterize_tris((res, res), px[lower_tri], ones[lower_tri]))}


def cw_blur(arr, radius):
    out = arr.astype(np.float32)
    k = 2 * radius + 1
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (radius, radius)
        cs = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis)
        zero = np.zeros_like(np.take(cs, [0], axis=axis))
        cs = np.concatenate([zero, cs], axis=axis)
        out = (np.take(cs, np.arange(k, cs.shape[axis]), axis=axis) - np.take(cs, np.arange(0, cs.shape[axis] - k), axis=axis)) / k
    return out


def _dilate_uv_gutters(arr, valid, iters=10, erode=0):
    """Erode anti-aliased UV island edges if requested, then dilate valid texels outward across UV gutters."""
    v = valid.astype(bool).copy()
    for _ in range(erode):
        v_er = v.copy()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            v_er &= np.roll(np.roll(v, dy, axis=0), dx, axis=1)
        if not np.any(v_er):
            break
        v = v_er
    if not np.any(v) or np.all(v):
        return arr
    out = arr.astype(np.float32).copy()
    is_3d = out.ndim == 3
    for _ in range(iters):
        nbr_sum = np.zeros_like(out)
        nbr_cnt = np.zeros(v.shape, np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            v_s = np.roll(np.roll(v, dy, axis=0), dx, axis=1)
            a_s = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
            nbr_sum += np.where(v_s[..., None] if is_3d else v_s, a_s, 0.0)
            nbr_cnt += v_s.astype(np.float32)
        fill = (~v) & (nbr_cnt > 0.5)
        if not np.any(fill):
            break
        denom = np.maximum(nbr_cnt, 1.0)
        if is_3d:
            out = np.where(fill[..., None], nbr_sum / denom[..., None], out)
        else:
            out = np.where(fill, nbr_sum / denom, out)
        v = v | fill
    return out


def _paint_overalls_back_pockets(rgb, narr=None, cw=None):
    """Add subtle heavy-denim Carhartt back patch pockets with faint copper-tan double stitching onto pants_mechanic."""
    hh, ww = rgb.shape[:2]
    yy, xx = np.mgrid[0:hh, 0:ww]
    u = xx / float(ww)
    v = yy / float(hh)
    out = rgb.copy()
    n_out = narr.copy() if narr is not None else None
    stitch_col = np.array((0.40, 0.30, 0.20), np.float32)
    # Two symmetric pentagonal patch pockets on the rear seat panel (measured from male_worksuit01 rear seat UVs).
    for (u0, u1, v0, v1) in ((0.636, 0.720, 0.320, 0.422), (0.796, 0.880, 0.314, 0.416)):
        uc = 0.5 * (u0 + u1)
        hw = 0.5 * (u1 - u0)
        # Pentagonal bottom taper below v_knee = v0 + 0.24 * (v1 - v0).
        v_knee = v0 + 0.24 * (v1 - v0)
        bot_v = v0 + (v_knee - v0) * np.clip(np.abs(u - uc) / max(hw, 1e-4), 0.0, 1.0)
        inside = (u >= u0) & (u <= u1) & (v <= v1) & (v >= bot_v)
        # Subtle denim tone step inside the pocket panel + soft top hem shadow.
        out = np.where(inside[..., None], np.clip(out * 0.94, 0.0, 1.0), out)
        top_hem = (u >= u0) & (u <= u1) & (np.abs(v - v1) < 0.0035)
        out = np.where(top_hem[..., None], np.clip(out * 0.78, 0.0, 1.0), out)
        # Signed distance to pocket perimeter for crisp double-needle topstitching.
        du_edge = np.minimum(u - u0, u1 - u)
        dv_top = v1 - v
        dv_bot = v - bot_v
        d_edge = np.minimum(np.minimum(du_edge, dv_top), dv_bot)
        stitch1 = inside & (d_edge >= 0.0018) & (d_edge <= 0.0044)
        stitch2 = inside & (d_edge >= 0.0062) & (d_edge <= 0.0085)
        # Dashed stitch rhythm along perimeter.
        dash = (((xx + yy) // 2) % 2) == 0
        st_m = (stitch1 | stitch2) & dash
        out = np.where(st_m[..., None], out * 0.62 + stitch_col[None, None, :] * 0.38, out)
        if n_out is not None and cw is not None:
            nh, nw = n_out.shape[:2]
            nyy, nxx = np.mgrid[0:nh, 0:nw]
            nu, nv = nxx / float(nw), nyy / float(nh)
            nbot = v0 + (v_knee - v0) * np.clip(np.abs(nu - uc) / max(hw, 1e-4), 0.0, 1.0)
            n_in = ((nu >= u0) & (nu <= u1) & (nv <= v1) & (nv >= nbot)).astype(np.float32)
            # Subtle raised pocket hem bevel into the normal map.
            n_bevel = cw._height_to_normal(cw_blur(n_in, 1) * 0.22, 1.6)
            edge_band = (cw_blur(n_in, 2) > 0.05) & (cw_blur(n_in, 2) < 0.95)
            n_out = np.where(edge_band[..., None], np.clip(n_out * 0.55 + n_bevel * 0.45, 0.0, 1.0), n_out)
    return out, n_out


def build_garment_material(cw, spec, g, shared, part=None, joints=None):
    """Material for one MakeHuman garment: its own diffuse (recolored) and normal or bump map."""
    name = "mat_" + g["mat"]
    if name in shared:
        return shared[name]
    mh = read_mhmat(asset_path("clothes", g["asset"], ".mhmat"))
    res = g.get("res", 512) * shared["tex_scale"]
    kw = {"roughness": g.get("roughness", 0.82), "specular": g.get("specular", 0.22), "double_sided": True}
    rgb = None
    if "diffuseTexture" in mh and os.path.exists(mh["diffuseTexture"]):
        rgb = area_resize(load_rgba(mh["diffuseTexture"])[:, :, :3], res, res)
        if g.get("recolor"):
            masks = None
            if any("region" in r for r in g["recolor"]):
                masks = garment_region_masks(part, joints, res)
            rgb = recolor(rgb, g["recolor"], masks)
        if g["mat"] in ("suit_navy", "jacket_olive"):
            # Dilate garment albedo cleanly across black UV gutters so sleeve/cuff seams never bleed dark or pale halos.
            rgb = _dilate_uv_gutters(rgb, luminance(rgb) > 0.015, iters=10, erode=1)
        if g["mat"] == "pants_mechanic":
            rgb, _ = _paint_overalls_back_pockets(rgb, None)
        if g["mat"] == "boot_black":
            # Lift crushed #040404 work boots into tactile oiled dark leather + weathered Goodyear welt/sole detail.
            hh, ww = rgb.shape[:2]
            rng_b = np.random.default_rng(303)
            grain = cw_blur(rng_b.random((hh, ww)).astype(np.float32), 1)
            lum_b = luminance(rgb)
            # Outer sole/welt band (higher-luminance stitched welt/sole edges in shoes03 UV layout).
            welt_m = np.clip((lum_b - 0.09) / 0.14, 0.0, 1.0)
            leather_base = np.array((0.105, 0.102, 0.106), np.float32)[None, None, :] * (0.86 + 0.28 * grain[..., None])
            welt_col = np.array((0.23, 0.185, 0.145), np.float32)[None, None, :] * (0.88 + 0.24 * grain[..., None])
            rgb = np.clip(rgb * 0.45 + leather_base * (1.0 - welt_m[..., None]) + welt_col * (0.65 * welt_m[..., None]), 0.0, 1.0)
            # Synthesize leather pebble + Goodyear welt/sole ORM roughness and normal relief.
            b_rough = np.clip(0.58 + 0.30 * welt_m + (grain - 0.5) * 0.14, 0.44, 0.94).astype(np.float32)
            b_ao = np.clip(0.84 + 0.16 * (1.0 - welt_m * 0.4) + (grain - 0.5) * 0.08, 0.65, 1.0).astype(np.float32)
            b_orm = np.stack([b_ao, b_rough, np.zeros_like(b_rough)], axis=-1)
            kw["orm_img"] = pack_image("tex_" + g["mat"] + "_orm", b_orm, "Non-Color", quality=58)
            b_hgt = (0.35 * grain + 0.65 * np.clip(lum_b * 2.5, 0.0, 1.0)).astype(np.float32)
            kw["normal_img"] = pack_image("tex_" + g["mat"] + "_norm", cw._height_to_normal(b_hgt, 2.2), "Non-Color", quality=60)
            kw["normal_strength"] = 0.65
            kw["roughness"] = 0.72
            kw["specular"] = 0.28
        kw["albedo_img"] = pack_image("tex_" + g["mat"], rgb, "sRGB", quality=g.get("quality", 74))
    else:
        kw["albedo_rgb"] = tuple(g.get("color", (0.3, 0.3, 0.3)))
    nres = g.get("normal_res", res // (2 * shared["tex_scale"])) * shared["tex_scale"]
    if nres and "normal_img" not in kw:
        npath = mh.get("normalmapTexture")
        if not npath and g.get("normal_file"):
            npath = os.path.join(os.path.dirname(asset_path("clothes", g["asset"], ".mhmat")), g["normal_file"])
        bpath = mh.get("bumpmapTexture") or mh.get("bumpTexture")
        if npath and os.path.exists(npath):
            narr = area_resize(load_rgba(npath, "Non-Color")[:, :, :3], nres, nres)
            if g["mat"] == "pants_mechanic":
                # Smooth the sharp horizontal chest-bib pocket crease artifact in male_worksuit01's normal map and add subtle back pocket bevels.
                nh, nw = narr.shape[:2]
                yy, xx = np.mgrid[0:nh, 0:nw]
                bib_m = (xx >= 0.08 * nw) & (xx <= 0.30 * nw) & (yy >= 0.63 * nh) & (yy <= 0.80 * nh)
                flat_n = np.array((0.5, 0.5, 1.0), np.float32)[None, None, :]
                narr = np.where(bib_m[..., None], narr * 0.25 + flat_n * 0.75, narr)
                if rgb is not None:
                    _, narr = _paint_overalls_back_pockets(rgb, narr, cw=cw)
            elif g["mat"] == "jacket_olive":
                # Neutralize white/cyan normal-map scratches and seam spikes on male_casualsuit05 sleeves and shoulders.
                spike_m = ((narr[..., 0] > 0.70) & (narr[..., 1] > 0.70)) | ((narr[..., 0] > 0.80) | (narr[..., 1] > 0.80))
                if np.any(spike_m):
                    flat_n = np.array((0.5, 0.5, 1.0), np.float32)[None, None, :]
                    narr = np.where(spike_m[..., None], flat_n, narr)
            kw["normal_img"] = pack_image("tex_" + g["mat"] + "_norm", narr, "Non-Color", quality=62)
        elif bpath and os.path.exists(bpath):
            hgt = area_resize(load_rgba(bpath, "Non-Color")[:, :, :1], nres, nres)[..., 0].copy()
            # Erode anti-aliased UV island edges inward before dilating across black UV gutters so Sobel normal
            # derivation never creates stair-stepped cyan/pink bevel cliffs along blazer sleeve seams (e.g. Linda Marsh).
            valid = hgt > 0.020
            if rgb is not None:
                al_sm = area_resize(load_rgba(mh["diffuseTexture"])[:, :, :3], nres, nres)
                valid = valid & (luminance(al_sm) > 0.015)
            hgt = _dilate_uv_gutters(hgt, valid, iters=18, erode=4)
            narr_b = cw._height_to_normal(hgt, 2.5)
            if g["mat"] == "suit_navy":
                # Keep Linda's navy blazer cloth panels (u < 0.70) silky smooth wool with zero UV-border bevel cliffs,
                # while preserving crisp cameo brooch and button relief on the right strip (u >= 0.70).
                nh, nw = narr_b.shape[:2]
                flat_n = np.array((0.5, 0.5, 1.0), np.float32)[None, None, :]
                cloth_cols = np.arange(nw)[None, :] < int(nw * 0.70)
                dev = np.abs(narr_b[..., 0] - 0.5) + np.abs(narr_b[..., 1] - 0.5)
                cliff = cloth_cols & (dev > 0.08)
                narr_b = np.where(cliff[..., None], flat_n, narr_b)
                narr_b = np.where(cloth_cols[..., None], narr_b * 0.45 + flat_n * 0.55, narr_b)
            kw["normal_img"] = pack_image("tex_" + g["mat"] + "_norm", narr_b, "Non-Color", quality=62)
        kw["normal_strength"] = g.get("normal_strength", 0.8)
    mat = _fresh_material(cw, name, **kw)
    shared[name] = mat
    return mat


def _append_vest_quads(vp, pts, nrms, uvs, ws, mws, quads, mat_id):
    """Append indexed quads (each a 4-tuple of local indices) into a vest part dict."""
    if not quads or len(pts) == 0:
        return
    base = len(vp["pos"])
    pts_a = np.asarray(pts, np.float32)
    nrms_a = np.asarray(nrms, np.float32)
    nrms_a /= np.maximum(np.linalg.norm(nrms_a, axis=1, keepdims=True), 1e-9)
    uvs_a = np.asarray(uvs, np.float32)
    ws_a = np.asarray(ws, np.float32)
    mws_a = np.asarray(mws, np.float32)
    tris, tuv, tnrm = [], [], []
    for q in quads:
        a, b, c, d = q
        for t in ((a, b, c), (a, c, d)):
            tris.append([base + t[0], base + t[1], base + t[2]])
            tuv.append([uvs_a[t[0]], uvs_a[t[1]], uvs_a[t[2]]])
            tnrm.append([nrms_a[t[0]], nrms_a[t[1]], nrms_a[t[2]]])
    nt = len(tris)
    vp["pos"] = np.concatenate([vp["pos"], pts_a])
    vp["w"] = np.concatenate([vp["w"], ws_a])
    vp["mw"] = np.concatenate([vp["mw"], mws_a])
    vp["tri"] = np.concatenate([vp["tri"], np.asarray(tris, np.int32)])
    vp["uv"] = np.concatenate([vp["uv"], np.asarray(tuv, np.float32)])
    vp["nrm"] = np.concatenate([vp["nrm"], np.asarray(tnrm, np.float32)])
    vp["keep"] = np.concatenate([vp["keep"], np.ones(nt, bool)])
    vp["mat"] = np.concatenate([vp["mat"], np.full(nt, int(mat_id), np.int32)])


def _vest_cyl_uv(pos, y_mid, hem, top):
    """Seamless cylindrical wraparound UV: branch cut at front center opening (ang = 0), continuous across back (u = 0.5)."""
    ang = np.arctan2(pos[..., 0], -(pos[..., 1] - y_mid))
    u = np.mod(ang, 2.0 * math.pi) / (2.0 * math.pi)
    v = np.clip((pos[..., 2] - hem) / max(top - hem, 1e-4), 0.0, 1.0)
    return np.stack([u, v], axis=-1).astype(np.float32)


def _add_vest_binding_rim(vp, vn, trim_mat=1):
    """
    Build a 3D folded black grosgrain binding trim and solid garment thickness rim around every
    open boundary edge of the vest (V-neck, collar, front opening, armholes, bottom hem).
    """
    pos, tri, w, mw = vp["pos"], vp["tri"], vp["w"], vp["mw"]
    edge_set = set()
    edge_tri = {}
    tn, _ = tri_normals(vp)
    for ti, t in enumerate(tri):
        for a, b in ((int(t[0]), int(t[1])), (int(t[1]), int(t[2])), (int(t[2]), int(t[0]))):
            edge_set.add((a, b))
            edge_tri[(a, b)] = ti
    boundary = [(a, b) for (a, b) in edge_set if (b, a) not in edge_set]
    if not boundary:
        return
    # Accumulate inward-along-surface direction at each boundary vertex.
    b_verts = sorted({v for e in boundary for v in e})
    v_map = {v: i for i, v in enumerate(b_verts)}
    t_in = np.zeros((len(b_verts), 3), np.float32)
    for a, b in boundary:
        e_dir = pos[b] - pos[a]
        el = float(np.linalg.norm(e_dir))
        if el < 1e-7:
            continue
        e_dir /= el
        # (e_dir x face_normal) points outward from the triangle; negate for inward along vest surface.
        inward = -np.cross(e_dir, tn[edge_tri[(a, b)]])
        il = float(np.linalg.norm(inward))
        if il > 1e-7:
            inward /= il
            t_in[v_map[a]] += inward
            t_in[v_map[b]] += inward
    t_in /= np.maximum(np.linalg.norm(t_in, axis=1, keepdims=True), 1e-7)
    # Smooth open-boundary polyline positions gently along nearly-collinear V-neck/shoulder seams (preserving sharp corners)
    # and smooth inward direction over 3 iterations so shoulder V-trim piping is silky even and never sawtooth-stepped.
    b_adj = [[] for _ in range(len(b_verts))]
    for a, b in boundary:
        ia, ib = v_map[a], v_map[b]
        b_adj[ia].append(ib)
        b_adj[ib].append(ia)
    N = vn[b_verts]
    P = pos[b_verts].copy()
    for _ in range(3):
        P_next = P.copy()
        for i, nbs in enumerate(b_adj):
            if len(nbs) == 2:
                d0 = P[nbs[0]] - P[i]
                d1 = P[nbs[1]] - P[i]
                l0, l1 = float(np.linalg.norm(d0)), float(np.linalg.norm(d1))
                if l0 > 1e-6 and l1 > 1e-6:
                    # Opposite unit vectors (-1.0) = straight edge; smooth straight/curved seams, preserve crisp <115 deg corners.
                    cos_a = float(np.dot(d0 / l0, d1 / l1))
                    if cos_a < -0.42:
                        mid = 0.5 * (P[nbs[0]] + P[nbs[1]])
                        delta = mid - P[i]
                        # Keep smoothing strictly tangential to the vest surface so clearance never shrinks inward.
                        delta = delta - N[i] * float(np.dot(delta, N[i]))
                        P_next[i] = P[i] + delta * 0.48
        P = P_next
    # Sync smoothed boundary vertices back into the vest shell so the mesh border and piping stay 100% flush.
    pos[b_verts] = P
    t_sm = t_in.copy()
    for _ in range(3):
        t_next = t_sm.copy()
        for i, nbs in enumerate(b_adj):
            if nbs:
                t_next[i] = t_sm[i] * 0.50 + t_sm[nbs].mean(axis=0) * 0.50
        t_sm = t_next - N * (t_next * N).sum(axis=1, keepdims=True)
        t_sm /= np.maximum(np.linalg.norm(t_sm, axis=1, keepdims=True), 1e-7)
    t_in = t_sm
    nb = len(b_verts)
    W = w[b_verts]
    MW = mw[b_verts]
    # Four rings: crisp tailored 5.0 mm black grosgrain binding tape -> softly rounded bead -> lower thickness lip -> inner return flange.
    r0 = P + t_in * 0.0044 + N * 0.0014
    r1 = P - t_in * 0.0006 + N * 0.0014
    r2 = P - t_in * 0.0010 - N * 0.0012
    r3 = P + t_in * 0.0040 - N * 0.0054
    n0 = N
    n1 = N * 0.82 - t_in * 0.57
    n2 = -N * 0.50 - t_in * 0.86
    n3 = -N
    pts = np.concatenate([r0, r1, r2, r3], axis=0)
    nrms = np.concatenate([n0, n1, n2, n3], axis=0)
    uvs = np.full((nb * 4, 2), 0.5, np.float32)
    ws = np.concatenate([W, W, W, W], axis=0)
    mws = np.concatenate([MW, MW, MW, MW], axis=0)
    quads = []
    for a, b in boundary:
        ia, ib = v_map[a], v_map[b]
        for s in range(3):
            o0, o1 = s * nb, (s + 1) * nb
            quads.append((o0 + ia, o0 + ib, o1 + ib, o1 + ia))
    _append_vest_quads(vp, pts, nrms, uvs, ws, mws, quads, trim_mat)


def _sample_front_surface(f_pos, f_nrm, f_w, f_mw, x, z):
    """Interpolate position, normal and bone weights on the front vest shell at (x, z)."""
    dx = f_pos[:, 0] - x
    dz = f_pos[:, 2] - z
    d2 = dx * dx + dz * dz
    k = min(6, len(f_pos))
    idx = np.argpartition(d2, k - 1)[:k]
    inv = 1.0 / (d2[idx] + 1e-5)
    inv /= inv.sum()
    p = (f_pos[idx] * inv[:, None]).sum(axis=0)
    p[0], p[2] = x, z
    n = (f_nrm[idx] * inv[:, None]).sum(axis=0)
    nl = float(np.linalg.norm(n))
    n = n / nl if nl > 1e-7 else np.array((0.0, -1.0, 0.0), np.float32)
    if n[1] > 0.0:
        n = -n
    w = (f_w[idx] * inv[:, None]).sum(axis=0)
    mw = (f_mw[idx] * inv[:, None]).sum(axis=0)
    return p, n, w, mw


def _add_vest_front_hardware(vp, vn, y_mid, hem, top, vneck, trim_mat=1):
    """Add a 3D front zipper placket + slider pull tab and 3D layered front pockets on the front panel."""
    n_shell = len(vn)
    pos, w, mw = vp["pos"][:n_shell], vp["w"][:n_shell], vp["mw"][:n_shell]
    front = (pos[:, 1] < y_mid - 0.01) & (vn[:, 1] < -0.15)
    if int(front.sum()) < 24:
        return
    f_pos, f_nrm, f_w, f_mw = pos[front], vn[front], w[front], mw[front]

    # 1. Center front zipper track from bottom hem up to just below the V-neck apex.
    z_lo = hem + 0.008
    z_hi = top - vneck - 0.012
    if z_hi > z_lo + 0.04:
        nz = 14
        zs = np.linspace(z_lo, z_hi, nz)
        hw = 0.0062
        # 4 profile points across X: left base -> left proud -> right proud -> right base
        xs = (-hw - 0.0025, -hw, hw, hw + 0.0025)
        offs = (0.0006, 0.0034, 0.0034, 0.0006)
        pts, nrms, uvs, ws, mws = [], [], [], [], []
        for z in zs:
            p0, n0, w0, mw0 = _sample_front_surface(f_pos, f_nrm, f_w, f_mw, 0.0, float(z))
            for ox, od in zip(xs, offs):
                pts.append(p0 + np.array((ox, 0.0, 0.0), np.float32) + n0 * od)
                nrms.append(n0)
                uvs.append((0.5, 0.5))
                ws.append(w0)
                mws.append(mw0)
        quads = []
        for iz in range(nz - 1):
            r0, r1 = iz * 4, (iz + 1) * 4
            for ix in range(3):
                quads.append((r0 + ix, r0 + ix + 1, r1 + ix + 1, r1 + ix))
        _append_vest_quads(vp, pts, nrms, uvs, ws, mws, quads, trim_mat)

        # Compact 3D zipper pull tab right below the V-neck apex.
        p_pull, n_pull, w_pull, mw_pull = _sample_front_surface(f_pos, f_nrm, f_w, f_mw, 0.0, float(z_hi - 0.012))
        pw, ph, pt = 0.0048, 0.0085, 0.0048
        box_p = [
            p_pull + np.array((-pw, 0.0, -ph), np.float32) + n_pull * 0.0025,
            p_pull + np.array(( pw, 0.0, -ph), np.float32) + n_pull * 0.0025,
            p_pull + np.array(( pw, 0.0,  ph), np.float32) + n_pull * 0.0025,
            p_pull + np.array((-pw, 0.0,  ph), np.float32) + n_pull * 0.0025,
            p_pull + np.array((-pw * 0.85, 0.0, -ph * 0.9), np.float32) + n_pull * (0.0025 + pt),
            p_pull + np.array(( pw * 0.85, 0.0, -ph * 0.9), np.float32) + n_pull * (0.0025 + pt),
            p_pull + np.array(( pw * 0.85, 0.0,  ph * 0.9), np.float32) + n_pull * (0.0025 + pt),
            p_pull + np.array((-pw * 0.85, 0.0,  ph * 0.9), np.float32) + n_pull * (0.0025 + pt),
        ]
        box_n = [n_pull] * 8
        box_q = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        _append_vest_quads(vp, box_p, box_n, [(0.5, 0.5)] * 8, [w_pull] * 8, [mw_pull] * 8, box_q, trim_mat)

    # 2. Layered 3D front pockets (left chest radio/ID pocket + twin lower waist pockets).
    x_span = float(np.percentile(np.abs(f_pos[:, 0]), 90))
    def add_pocket(cx, cz, pw, ph, thick=0.0048, flap_h=0.013):
        nu, nv = 5, 5
        # Split body (yellow mesh, mat 0) and top binding flap (black trim, mat 1).
        for is_flap, z0, z1, thk, mid in (
            (False, cz - ph * 0.5, cz + ph * 0.5 - flap_h, thick, 0),
            (True, cz + ph * 0.5 - flap_h, cz + ph * 0.5, thick + 0.0012, trim_mat),
        ):
            grid_top, grid_base, g_n, g_w, g_mw, g_uv = [], [], [], [], [], []
            for iv in range(nv):
                fv = iv / (nv - 1)
                z = z0 + (z1 - z0) * fv
                for iu in range(nu):
                    fu = iu / (nu - 1)
                    x = cx - pw * 0.5 + pw * fu
                    ps, ns, ws0, mws0 = _sample_front_surface(f_pos, f_nrm, f_w, f_mw, float(x), float(z))
                    grid_top.append(ps + ns * thk)
                    grid_base.append(ps + ns * 0.0012)
                    g_n.append(ns)
                    g_w.append(ws0)
                    g_mw.append(mws0)
                    # Map yellow pocket face cleanly to a perforated lime-yellow mesh region (no stripe distortion).
                    g_uv.append((0.18 + fu * 0.14, 0.54 + fv * 0.22) if not is_flap else (0.5, 0.5))
            nt_pts = nu * nv
            pts_p = grid_top + grid_base
            nrms_p = g_n + g_n
            uvs_p = g_uv + g_uv
            ws_p = g_w + g_w
            mws_p = g_mw + g_mw
            quads_p = []
            # Front face
            for iv in range(nv - 1):
                for iu in range(nu - 1):
                    a = iv * nu + iu
                    quads_p.append((a, a + 1, a + nu + 1, a + nu))
            # 4 perimeter walls back to the vest surface
            for iu in range(nu - 1):
                a, b = iu, iu + 1
                quads_p.append((nt_pts + a, nt_pts + b, b, a))
                c, d = (nv - 1) * nu + iu, (nv - 1) * nu + iu + 1
                quads_p.append((c, d, nt_pts + d, nt_pts + c))
            for iv in range(nv - 1):
                a, b = iv * nu, (iv + 1) * nu
                quads_p.append((a, b, nt_pts + b, nt_pts + a))
                c, d = iv * nu + (nu - 1), (iv + 1) * nu + (nu - 1)
                quads_p.append((nt_pts + c, nt_pts + d, d, c))
            _append_vest_quads(vp, pts_p, nrms_p, uvs_p, ws_p, mws_p, quads_p, mid)

    add_pocket(x_span * 0.56, top - (top - hem) * 0.42, 0.068, 0.082, thick=0.0040, flap_h=0.0045)
    for sx in (-1.0, 1.0):
        add_pocket(sx * x_span * 0.58, hem + (top - hem) * 0.21, 0.094, 0.102, thick=0.0038, flap_h=0.0045)


def _build_torso_under_bvh(under_parts):
    """Build a BVH of outward-facing underlying torso garments (excluding sleeves and inward-facing medial sleeve walls)."""
    verts, tris, off = [], [], 0
    for p in under_parts:
        sel_mask = p["keep"].copy()
        w = p["w"]
        arm_w = w[:, 3] + w[:, 4] + w[:, 5] + w[:, 6]
        t_pos = p["pos"][p["tri"]]
        t_arm = arm_w[p["tri"]].mean(axis=1)
        t_absx = np.abs(t_pos[..., 0]).mean(axis=1)
        tn, ctr = tri_normals(p)
        cx_p = float(np.median(p["pos"][:, 0]))
        cy_p = float(np.median(p["pos"][:, 1]))
        radial_out = (ctr[:, 0] - cx_p) * tn[:, 0] + (ctr[:, 1] - cy_p) * tn[:, 1]
        # Drop protruding sleeve tubes AND inward-facing medial sleeve walls so vest projection NEVER caves inward!
        sel_mask &= ~((t_arm > 0.25) & (t_absx > 0.135))
        sel_mask &= (radial_out > 0.002)
        sel = p["tri"][sel_mask]
        if len(sel) == 0:
            continue
        verts.append(p["pos"])
        tris.append(sel + off)
        off += len(p["pos"])
    if not tris:
        return build_bvh(under_parts)
    v = np.concatenate(verts)
    t = np.concatenate(tris)
    return BVHTree.FromPolygons([Vector(x) for x in v], [tuple(int(i) for i in tri_row) for tri_row in t])


def _strip_vest_arm_weights(vp, rig_bones, top):
    """
    Zero out arm/hand bone weights on vest torso & side-rib vertices below the shoulder strap so raising
    arms forward (clipboard/forklift/walk) never pulls or tears the side ribs of the hi-vis vest.
    """
    pos, w, mw = vp["pos"], vp["w"], vp["mw"]
    below_strap = pos[:, 2] < (top - 0.045)
    # 7-bone game weights: move arm_l/forearm_l/arm_r/forearm_r (cols 3..6) into torso (col 1).
    arm_sum = w[:, 3] + w[:, 4] + w[:, 5] + w[:, 6]
    hit_w = below_strap & (arm_sum > 1e-4)
    if np.any(hit_w):
        w[hit_w, 1] += arm_sum[hit_w]
        w[hit_w, 3:7] = 0.0
        w[hit_w] /= np.maximum(w[hit_w].sum(axis=1, keepdims=True), 1e-6)
    if rig_bones is not None and "order" in rig_bones:
        order = rig_bones["order"]
        arm_cols = [i for i, nm in enumerate(order) if nm.startswith(("upperarm", "lowerarm", "wrist", "metacarpal", "finger", "shoulder"))]
        sp1 = order.index("spine01") if "spine01" in order else (order.index("spine02") if "spine02" in order else 0)
        sp2 = order.index("spine02") if "spine02" in order else sp1
        sp3 = order.index("spine03") if "spine03" in order else sp2
        if arm_cols:
            m_arm = mw[:, arm_cols].sum(axis=1)
            hit_m = below_strap & (m_arm > 1e-4)
            if np.any(hit_m):
                mw[np.ix_(hit_m, arm_cols)] = 0.0
                # MakeHuman spine order from bottom to top: spine05 -> spine04 -> spine03 -> spine02 -> spine01 (chest).
                z_h = pos[hit_m, 2]
                t_hi = np.clip((z_h - (top - 0.19)) / 0.14, 0.0, 1.0)
                t_lo = np.clip(((top - 0.25) - z_h) / 0.14, 0.0, 1.0)
                t_mid = np.clip(1.0 - t_hi - t_lo, 0.0, 1.0)
                t_sum = np.maximum(t_hi + t_mid + t_lo, 1e-6)
                mw[hit_m, sp1] += m_arm[hit_m] * (t_hi / t_sum)
                mw[hit_m, sp2] += m_arm[hit_m] * (t_mid / t_sum)
                mw[hit_m, sp3] += m_arm[hit_m] * (t_lo / t_sum)
                mw[hit_m] /= np.maximum(mw[hit_m].sum(axis=1, keepdims=True), 1e-6)


def _tuck_vest_under_garment(shirt, vestp, rig_bones, top, hem, vneck, vneck_slope, armhole_z, vneck_max_hw=0.078):
    """
    Tuck the hidden side-rib, underarm, and upper-strap torso vertices of a garment worn beneath a hi-vis vest cleanly
    inward and synchronize their torso spine weights with the vest so forward-raised arm poses (e.g. seated
    forklift steering) and thick knit sweaters never poke through the side or upper V-neck collar tips of the vest.
    """
    pos, w, mw = shirt["pos"], shirt["w"], shirt["mw"]
    if len(pos) == 0 or len(vestp["tri"]) == 0:
        return
    vpos = vestp["pos"]
    vused = np.unique(vestp["tri"])
    cx0 = float(np.median(vpos[vused, 0]))
    cy0 = float(np.median(vpos[vused, 1]))
    vest_bvh = build_bvh([vestp])

    arm_cols = []
    sp1 = sp2 = sp3 = 0
    if rig_bones is not None and "order" in rig_bones:
        order = rig_bones["order"]
        arm_cols = [i for i, nm in enumerate(order) if nm.startswith(("upperarm", "lowerarm", "wrist", "metacarpal", "finger", "shoulder"))]
        sp1 = order.index("spine01") if "spine01" in order else (order.index("spine02") if "spine02" in order else 0)
        sp2 = order.index("spine02") if "spine02" in order else sp1
        sp3 = order.index("spine03") if "spine03" in order else sp2

    tucked = 0
    reweighted = 0
    for vi in range(len(pos)):
        p = pos[vi]
        z = float(p[2])
        if z < hem + 0.015 or z > top + 0.015:
            continue
        dx = float(p[0] - cx0)
        dy = float(p[1] - cy0)
        ax = abs(dx)
        arm_w_g = float(w[vi, 3] + w[vi, 4] + w[vi, 5] + w[vi, 6])
        m_arm_w = float(mw[vi, arm_cols].sum()) if arm_cols else arm_w_g
        if ax > 0.235 or (m_arm_w > 0.72 and ax > 0.195):
            continue

        # Upper shoulder-strap & V-neck collar tip zone (strictly outside the visible front V-neck chest opening):
        # gently tuck thick knitwear/shirt shoulder peaks inward underneath the yellow V-neck straps.
        if z >= armhole_z - 0.020 and z <= top + 0.012:
            vneck_actual = min(vneck_max_hw, max(0.004, (z - (top - vneck)) * vneck_slope))
            if dy < 0.035 and ax > vneck_actual + 0.002 and ax < 0.168 and m_arm_w < 0.50:
                loc_u, _nrm_u, _idx_u, dist_u = vest_bvh.find_nearest(Vector(p))
                if loc_u is not None and dist_u < 0.038:
                    z_u = float(np.clip((z - (armhole_z - 0.020)) / 0.045, 0.0, 1.0)) * float(np.clip(((top + 0.012) - z) / 0.016, 0.0, 1.0))
                    x_u = float(np.clip((ax - (vneck_actual + 0.002)) / 0.014, 0.0, 1.0)) * float(np.clip((0.168 - ax) / 0.032, 0.0, 1.0))
                    u_w = z_u * x_u
                    if u_w > 0.02:
                        r_xy = math.hypot(dx, dy)
                        if r_xy > 1e-4:
                            pos[vi, 0] -= (dx / r_xy) * (0.0065 * u_w)
                            pos[vi, 1] -= (dy / r_xy) * (0.0105 * u_w)
                            pos[vi, 2] -= 0.0035 * u_w * float(np.clip((z - (top - 0.05)) / 0.05, 0.0, 1.0))
                            tucked += 1

        if z > armhole_z + 0.055:
            continue
        # Keep visible front V-neck chest opening completely untouched.
        if dy < 0.0:
            vneck_hw = min(vneck_max_hw, max(0.012, (z - (top - vneck)) * vneck_slope)) + 0.022
            if ax < vneck_hw:
                continue
        # Smooth spatial weight peaking on the lateral side-rib / underarm zone right beneath the vest.
        z_fade_lo = float(np.clip((z - (hem + 0.015)) / 0.045, 0.0, 1.0))
        z_fade_hi = float(np.clip(((armhole_z + 0.055) - z) / 0.075, 0.0, 1.0))
        lat_w = float(np.clip((ax - 0.085) / 0.055, 0.0, 1.0))
        sleeve_fade = float(np.clip((0.230 - ax) / 0.045, 0.0, 1.0)) * float(np.clip((0.76 - m_arm_w) / 0.30, 0.0, 1.0))
        tuck_w = z_fade_lo * z_fade_hi * lat_w * sleeve_fade
        if tuck_w <= 0.02:
            continue
        # Confirm vertex lies near or inside the vest shell before tucking.
        loc, nrm, _idx, dist = vest_bvh.find_nearest(Vector(p))
        if loc is None or dist > 0.055:
            continue
        # Pull hidden torso/underarm shirt vertex cleanly inward toward the torso core.
        tuck_m = 0.015 * tuck_w
        r_xy = math.hypot(dx, dy)
        if r_xy > 1e-4:
            pos[vi, 0] -= (dx / r_xy) * tuck_m * 1.15
            pos[vi, 1] -= (dy / r_xy) * tuck_m * 0.70
            tucked += 1
        # Transfer arm bone weights on deeply covered torso/underarm shirt vertices into spine01/02/03 so
        # forward arm flexion (forklift steering) never pulls the shirt's hidden side-ribs through the vest.
        rw_z = float(np.clip(((armhole_z + 0.015) - z) / 0.055, 0.0, 1.0))
        rw_x = float(np.clip((0.205 - ax) / 0.040, 0.0, 1.0))
        rw_blend = z_fade_lo * rw_z * rw_x * float(np.clip((0.68 - m_arm_w) / 0.28, 0.0, 1.0))
        if rw_blend > 0.02 and (arm_w_g > 1e-4 or m_arm_w > 1e-4):
            if arm_w_g > 1e-4:
                shift = arm_w_g * rw_blend
                w[vi, 1] += shift
                w[vi, 3:7] *= (1.0 - rw_blend)
                w[vi] /= max(float(w[vi].sum()), 1e-6)
            if arm_cols and m_arm_w > 1e-4:
                shift_m = m_arm_w * rw_blend
                mw[vi, arm_cols] *= (1.0 - rw_blend)
                t_hi = float(np.clip((z - (top - 0.19)) / 0.14, 0.0, 1.0))
                t_lo = float(np.clip(((top - 0.25) - z) / 0.14, 0.0, 1.0))
                t_mid = max(0.0, 1.0 - t_hi - t_lo)
                t_sum = max(t_hi + t_mid + t_lo, 1e-6)
                mw[vi, sp1] += shift_m * (t_hi / t_sum)
                mw[vi, sp2] += shift_m * (t_mid / t_sum)
                mw[vi, sp3] += shift_m * (t_lo / t_sum)
                mw[vi] /= max(float(mw[vi].sum()), 1e-6)
            reweighted += 1
    if tucked or reweighted:
        print(f"[mpfb2_humans]   tucked {tucked} & spine-synced {reweighted} vest-undershirt rib/armpit verts on {shirt['name']}")


def make_hivis_vest(shirt, spec, under_parts=None, body_shell=None, rig_bones=None):
    """
    Build a layered 3D ANSI Class-2 hi-vis safety vest over the shirt: single-piece watertight torso shell
    projected cleanly outside all underlying garments (zero shirt/pants split, zero side-rib tears, razor-straight
    rear hem), seamless 360-degree cylindrical UVs, 3D folded binding rim, front zipper placket, and front pockets.
    """
    v = spec["vest"]
    base_src = body_shell if body_shell is not None else shirt
    vp = {k: (val.copy() if isinstance(val, np.ndarray) else val) for k, val in base_src.items()}
    pos, tri, w = vp["pos"], vp["tri"], vp["w"]

    top, hem = v["top"], v["hem"]
    under_list = under_parts if under_parts else [shirt]
    # Build torso-focused BVH of ALL underlying clothing garments (shirt/sweater + trouser waistband, excluding protruding sleeves).
    shirt_bvh = _build_torso_under_bvh(under_list)

    # Pre-filter to torso band around the vest so smoothing and BVH projection stay fast and strictly on the torso.
    t_pts = pos[tri]
    t_z = t_pts[..., 2].mean(axis=1)
    t_arm = (w[:, 3] + w[:, 4] + w[:, 5] + w[:, 6])[tri].mean(axis=1)
    in_band = (t_z >= hem - 0.14) & (t_z <= top + 0.12) & (t_arm < 0.72)
    if np.any(in_band):
        vp["tri"] = vp["tri"][in_band]
        vp["uv"] = vp["uv"][in_band]
        vp["nrm"] = vp["nrm"][in_band]
        vp["keep"] = vp["keep"][in_band]
        vp["mat"] = vp["mat"][in_band]
        tri = vp["tri"]

    # When starting from a raw garment instead of watertight body_shell, strip folded-over front shirt collar flaps.
    cx0 = float(np.median(pos[np.unique(tri), 0]))
    cy0 = float(np.median(pos[np.unique(tri), 1]))
    if body_shell is None:
        tn0, ctr0 = tri_normals(vp)
        collar_zone = (ctr0[:, 2] > top - 0.115) & (ctr0[:, 1] < cy0 - 0.012) & (np.abs(ctr0[:, 0] - cx0) < 0.140)
        bad_collar = collar_zone & ((tn0[:, 2] < -0.18) | (tn0[:, 1] > 0.14))
        if np.any(bad_collar):
            keep_t = ~bad_collar
            vp["tri"] = vp["tri"][keep_t]
            vp["uv"] = vp["uv"][keep_t]
            vp["nrm"] = vp["nrm"][keep_t]
            vp["keep"] = vp["keep"][keep_t]
            vp["mat"] = vp["mat"][keep_t]
            tri = vp["tri"]

    used_v = np.unique(tri)
    sm_pos = pos.copy()
    # Compute smooth outward vertex normals on the watertight torso base.
    vn = np.zeros_like(sm_pos)
    tn, _ = tri_normals(vp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)

    base_off = v.get("offset", 0.012)
    underarm_clear = float(v.get("underarm_clear", 0.006))
    armhole_z = float(v.get("armhole_z", top - 0.175))
    # Project watertight torso shell cleanly outside all underlying garments (shirt/sweater + trousers) with
    # extra side-rib, upper-armhole flank, and lower-hem clearance so shirts never tear through in seated or arm-raise poses.
    if shirt_bvh is not None:
        for vi in used_v:
            p0 = sm_pos[vi]
            if p0[2] < hem - 0.08 or p0[2] > top + 0.06:
                continue
            n0 = Vector(vn[vi])
            if n0.length < 0.5:
                continue
            n0.normalize()
            is_front = p0[1] < cy0 - 0.01
            near_hem = p0[2] < hem + 0.14
            side_w = float(np.clip((abs(p0[0] - cx0) - 0.105) / 0.065, 0.0, 1.0)) * float(np.clip(((top - 0.04) - p0[2]) / 0.09, 0.0, 1.0))
            upper_flank = float(np.clip((abs(p0[0] - cx0) - 0.105) / 0.055, 0.0, 1.0)) * float(np.clip((p0[2] - (hem + 0.14)) / 0.08, 0.0, 1.0)) * float(np.clip(((top - 0.04) - p0[2]) / 0.08, 0.0, 1.0))
            upper_strap_w = float(np.clip((p0[2] - (top - 0.13)) / 0.08, 0.0, 1.0)) * (1.0 if p0[1] < cy0 + 0.05 else 0.45)
            side_pad = 0.0110 * side_w + underarm_clear * upper_flank + 0.0080 * upper_strap_w
            want_clear = base_off + side_pad + (0.0055 if is_front else (0.0105 if near_hem else 0.0040))
            # Cast ray from slightly inside torso outward along vertex normal to find outermost underlying fabric.
            ray_o = Vector(p0) - n0 * 0.020
            hit = shirt_bvh.ray_cast(ray_o, n0, 0.095)
            # Also check nearest point in case ray grazes a seam.
            loc_n, nrm_n, _i, dist_n = shirt_bvh.find_nearest(Vector(p0))
            best_p = Vector(p0) + n0 * want_clear
            if hit[0] is not None:
                cand = hit[0] + n0 * want_clear
                if (cand - Vector(p0)).dot(n0) > (best_p - Vector(p0)).dot(n0):
                    best_p = cand
            if loc_n is not None and dist_n < 0.055 and n0.dot(nrm_n) > 0.25:
                sd_n = float((best_p - loc_n).dot(nrm_n))
                if sd_n < want_clear:
                    cand_n = loc_n + (n0 * 0.5 + nrm_n * 0.5).normalized() * want_clear
                    if (cand_n - Vector(p0)).dot(n0) > (best_p - Vector(p0)).dot(n0):
                        best_p = cand_n
            sm_pos[vi] = np.array(best_p, np.float32)

    # Smooth the projected outer vest shell so sweater knit/shirt folds drape cleanly without wavy pockets.
    for _ in range(4):
        acc = np.zeros_like(sm_pos)
        cnt = np.zeros(len(sm_pos), np.float32)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(acc, tri[:, a], sm_pos[tri[:, b]])
            np.add.at(acc, tri[:, b], sm_pos[tri[:, a]])
            np.add.at(cnt, tri[:, a], 1.0)
            np.add.at(cnt, tri[:, b], 1.0)
        avg = acc / np.maximum(cnt[:, None], 1.0)
        sm_pos[used_v] = sm_pos[used_v] * 0.64 + avg[used_v] * 0.36

    # Recompute smooth normals after projection + smoothing and run final guaranteed BVH clearance pass.
    vp["pos"] = sm_pos
    vn = np.zeros_like(sm_pos)
    tn, _ = tri_normals(vp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    if shirt_bvh is not None:
        vpos = vp["pos"]
        for vi in used_v:
            p_v = vpos[vi]
            if p_v[2] < hem - 0.05 or p_v[2] > top + 0.04:
                continue
            loc, nrm, _idx, dist = shirt_bvh.find_nearest(Vector(p_v))
            if loc is None or dist > 0.055:
                continue
            v_out = Vector(vn[vi])
            if v_out.dot(nrm) <= 0.25:
                continue
            sd = float((Vector(p_v) - loc).dot(nrm))
            is_front = p_v[1] < cy0 - 0.01
            near_hem = p_v[2] < hem + 0.14
            side_w = float(np.clip((abs(p_v[0] - cx0) - 0.105) / 0.065, 0.0, 1.0)) * float(np.clip(((top - 0.04) - p_v[2]) / 0.09, 0.0, 1.0))
            upper_flank = float(np.clip((abs(p_v[0] - cx0) - 0.105) / 0.055, 0.0, 1.0)) * float(np.clip((p_v[2] - (hem + 0.14)) / 0.08, 0.0, 1.0)) * float(np.clip(((top - 0.04) - p_v[2]) / 0.08, 0.0, 1.0))
            upper_strap_w = float(np.clip((p_v[2] - (top - 0.13)) / 0.08, 0.0, 1.0)) * (1.0 if p_v[1] < cy0 + 0.05 else 0.45)
            min_clear = base_off + 0.0105 * side_w + underarm_clear * upper_flank + 0.0075 * upper_strap_w + (0.0045 if is_front else (0.0095 if near_hem else 0.0035))
            if sd < min_clear:
                push_n = (v_out * 0.45 + nrm * 0.55).normalized()
                cand_v = loc + push_n * min_clear
                if (cand_v - Vector(p_v)).dot(v_out) > 0.0:
                    vpos[vi] = np.array(cand_v, np.float32)

    vp["nrm"] = vn[tri]

    y_mid = float(np.median(vp["pos"][used_v, 1]))
    vneck = v.get("vneck", 0.21)
    vneck_slope = v.get("vneck_slope", 0.46)
    vneck_max_hw = v.get("vneck_max_hw", 0.078)
    arm_cut = v.get("arm_cut", 0.28)
    for fn in (
        lambda p, ww: p[:, 2] - hem,
        lambda p, ww: top - p[:, 2],
        # Keep the side-rib panel solid below armhole_z so blurry latissimus arm weights never carve a canyon down to the stripe.
        lambda p, ww: (arm_cut + 0.36 * np.clip((armhole_z - p[:, 2]) / 0.085, 0.0, 1.0)) - (ww[:, 3] + ww[:, 4] + ww[:, 5] + ww[:, 6]),
        # Front V-neck tapering cleanly into a narrow 8 mm center front zipper channel and capped at vneck_max_hw near top
        # so upper shoulder straps keep a crisp tailored width instead of tapering to jagged needle points.
        lambda p, ww: np.where(
            p[:, 1] < y_mid,
            np.abs(p[:, 0] - cx0) - np.minimum(vneck_max_hw, np.maximum(0.004, (p[:, 2] - (top - vneck)) * vneck_slope)),
            1.0,
        ),
    ):
        clip_part(vp, fn(vp["pos"], vp["w"]).astype(np.float32))

    # Drop any tiny stray clipped triangles (< 20 tris) so binding rim ONLY runs on real vest borders.
    comp_lbl = visible_components(vp, vp["keep"])
    c_ids, c_cnts = np.unique(comp_lbl[comp_lbl >= 0], return_counts=True)
    if len(c_ids) > 1:
        main_cid = c_ids[np.argmax(c_cnts)]
        good_c = comp_lbl == main_cid
        vp["tri"] = vp["tri"][good_c]
        vp["uv"] = vp["uv"][good_c]
        vp["nrm"] = vp["nrm"][good_c]
        vp["keep"] = vp["keep"][good_c]
        vp["mat"] = vp["mat"][good_c]

    # Strip residual arm bone weights below the shoulder strap so posed arm raises never tear the side ribs.
    _strip_vest_arm_weights(vp, rig_bones, top)

    # Recompute and smooth vertex normals on the clipped shell so upper shoulder straps never flash specular pinches.
    vn_clip = np.zeros_like(vp["pos"])
    tn_c, _ = tri_normals(vp)
    for j in range(3):
        np.add.at(vn_clip, vp["tri"][:, j], tn_c)
    vn_clip /= np.maximum(np.linalg.norm(vn_clip, axis=1, keepdims=True), 1e-9)
    for _ in range(2):
        vn_s = vn_clip.copy()
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(vn_s, vp["tri"][:, a], vn_clip[vp["tri"][:, b]])
            np.add.at(vn_s, vp["tri"][:, b], vn_clip[vp["tri"][:, a]])
        vn_clip = vn_s / np.maximum(np.linalg.norm(vn_s, axis=1, keepdims=True), 1e-9)
    vp["nrm"] = vn_clip[vp["tri"]]

    # Seamless 360-degree cylindrical wraparound UVs (branch cut sits at the open front seam!).
    p3 = vp["pos"][vp["tri"]]
    uv = _vest_cyl_uv(p3, y_mid, hem, top)
    # Guard any triangle near u = 0/1 from wrapping across the texture.
    u_span = uv[..., 0].max(axis=1) - uv[..., 0].min(axis=1)
    wrap = u_span > 0.5
    if np.any(wrap):
        uw = uv[wrap, :, 0]
        uv[wrap, :, 0] = np.where(uw < 0.5, uw + 1.0, uw)
        uv[wrap, :, 0] = np.clip(uv[wrap, :, 0], 0.0, 1.0)

    vp.update({
        "name": spec["name"] + "_vest", "kind": "cloth", "uv": uv, "extra": {},
        "asset": "hivis_vest", "mat": np.zeros(len(vp["tri"]), np.int32),
    })
    _add_vest_binding_rim(vp, vn_clip, trim_mat=1)
    _add_vest_front_hardware(vp, vn_clip, y_mid, hem, top, vneck, trim_mat=1)
    return vp


def hivis_vest_materials(cw, shared):
    """
    Build the ANSI Class-2 perforated hi-vis safety mesh material (512x512 albedo + normal + ORM)
    with crisp stitched 3M-style silver retroreflective bands, plus the matte black grosgrain trim material.
    """
    if "mat_hivis_vest_3d" in shared and "mat_vest_trim" in shared:
        return shared["mat_hivis_vest_3d"], shared["mat_vest_trim"]
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / n
    rng = np.random.default_rng(7)

    # Fine perforated birdseye/tricot safety mesh weave (diamond micro-eyelets).
    freq_u, freq_v = 110.0, 72.0
    gx = (xx * freq_u) % 1.0 - 0.5
    gy = (yy * freq_v) % 1.0 - 0.5
    gx2 = ((xx * freq_u + 0.5) % 1.0) - 0.5
    gy2 = ((yy * freq_v + 0.5) % 1.0) - 0.5
    d_pore = np.minimum(np.hypot(gx * 1.15, gy), np.hypot(gx2 * 1.15, gy2))
    pore = np.clip((d_pore - 0.14) / 0.14, 0.0, 1.0)
    yarn_u = 0.5 + 0.5 * np.cos(xx * freq_u * 2.0 * math.pi)
    yarn_v = 0.5 + 0.5 * np.cos(yy * freq_v * 2.0 * math.pi)
    mesh_h = 0.35 + 0.45 * pore + 0.12 * yarn_u + 0.08 * yarn_v

    # Realistic ANSI hi-vis lime-yellow fabric with subtle shop-floor wear near the lower hem.
    lime = np.array((0.74, 0.87, 0.09), np.float32)
    weave_lum = 0.78 + 0.24 * pore + 0.05 * (rng.random((n, n)).astype(np.float32) - 0.5)
    drape = 1.0 + 0.04 * np.sin(xx * 22.0 + np.sin(yy * 7.0) * 0.6)
    wear = 1.0 - 0.11 * cw._box_blur_2d(rng.random((n, n)).astype(np.float32), 14) * (1.15 - 0.55 * yy)
    rgb = lime[None, None, :] * (weave_lum * drape * wear)[..., None]

    # ANSI Class-2 2-inch retroreflective bands (seamless 360-degree horizontal + sleek 2-inch front/back suspenders).
    # Stop front suspenders cleanly below the top collar-strap pinch (yy <= 0.90) so upper straps stay crisp lime/black-bound.
    h1 = (yy >= 0.155) & (yy <= 0.250)
    h2 = (yy >= 0.340) & (yy <= 0.435)
    v_fl = (xx >= 0.094) & (xx <= 0.136) & (yy >= 0.435) & (yy <= 0.905)
    v_fr = (xx >= 0.864) & (xx <= 0.906) & (yy >= 0.435) & (yy <= 0.905)
    v_bl = (xx >= 0.394) & (xx <= 0.444) & (yy >= 0.435)
    v_br = (xx >= 0.556) & (xx <= 0.606) & (yy >= 0.435)
    band = h1 | h2 | v_fl | v_fr | v_bl | v_br

    # Crisp dark contrast edge & inset top-stitching around every silver retroreflective band.
    bf = band.astype(np.float32)
    band_grow = cw._box_blur_2d(bf, 2) > 0.08
    band_erode = cw._box_blur_2d(bf, 2) > 0.92
    band_erode2 = cw._box_blur_2d(bf, 3) > 0.92
    outer_border = band_grow & ~band
    stitch_ring = band & ~band_erode & band_erode2
    # Dash pattern along the stitching line
    dash = ((np.floor((xx + yy) * 260.0).astype(np.int32)) & 1) == 0
    stitch = stitch_ring & dash

    # Subtle glass-bead retroreflective texture on the silver tape (matte-satin under overhead fluorescents, zero white glare).
    bead = 0.92 + 0.16 * rng.random((n, n)).astype(np.float32)
    silver = np.array((0.56, 0.59, 0.63), np.float32)[None, None, :] * (bead * drape * (0.94 + 0.06 * wear))[..., None]
    rgb = np.where(outer_border[..., None], rgb * 0.48, rgb)
    rgb = np.where(band[..., None], silver, rgb)
    rgb = np.where(stitch[..., None], rgb * 0.52, rgb)

    # Height map -> normal map: raised silver tape with recessed edge stitch over perforated mesh.
    height = np.where(band, 0.84 + 0.04 * bead, mesh_h * 0.56)
    height = np.where(outer_border, height - 0.16, height)
    height = np.where(stitch, height - 0.10, height)
    norm_img = pack_image("tex_hivis_vest_norm", cw._height_to_normal(height.astype(np.float32), 2.4), "Non-Color", quality=64)
    img = pack_image("tex_hivis_vest", np.clip(rgb, 0.0, 1.0), "sRGB", quality=76)
    rough = np.where(band, 0.74, 0.88).astype(np.float32)
    metal = np.where(band, 0.03, 0.0).astype(np.float32)
    ao_tex = np.where(outer_border, 0.72, np.where(band, 1.0, 0.86 + 0.14 * pore)).astype(np.float32)
    orm = pack_image("tex_hivis_vest_orm", np.stack([ao_tex, rough, metal], axis=-1), "Non-Color", quality=64)

    mat_body = _fresh_material(
        cw, "mat_hivis_vest_3d", albedo_img=img, normal_img=norm_img, orm_img=orm,
        normal_strength=0.80, specular=0.22, double_sided=True,
    )
    mat_trim = _fresh_material(
        cw, "mat_vest_trim", albedo_rgb=(0.042, 0.046, 0.054),
        roughness=0.94, specular=0.05, double_sided=True,
    )
    shared["mat_hivis_vest_3d"] = mat_body
    shared["mat_vest_trim"] = mat_trim
    return mat_body, mat_trim


# ---------------------------------------------------------------------------
# Ambient occlusion vertex colors (COLOR_0)
# ---------------------------------------------------------------------------
_AO_DIRS = [(0.0, 0.0, 1.0)] + [
    (math.cos(a) * s, math.sin(a) * s, c)
    for s, c, n0 in ((0.55, 0.835, 5), (0.87, 0.49, 6))
    for a in [2 * math.pi * (i + 0.5 * (n0 % 2)) / n0 for i in range(n0)]
]


def bake_ao(parts):
    occluders = [p for p in parts if p["kind"] not in ALPHA_KINDS and p["kind"] != "eye"]
    bvh = build_bvh(occluders)
    for p in parts:
        nv = len(p["pos"])
        ao = np.ones(nv, np.float32)
        if p["kind"] not in ALPHA_KINDS and p["kind"] != "eye" and bvh is not None:
            vn = np.zeros((nv, 3), np.float32)
            tn, _ = tri_normals(p)
            kept = p["tri"][p["keep"]]
            for j in range(3):
                np.add.at(vn, kept[:, j], tn[p["keep"]])
            used = np.zeros(nv, bool)
            used[kept.ravel()] = True
            for i in np.nonzero(used)[0]:
                n = Vector(vn[i])
                if n.length < 1e-9:
                    continue
                n.normalize()
                t1 = n.orthogonal().normalized()
                t2 = n.cross(t1)
                o = Vector(p["pos"][i]) + n * 0.003
                hits = 0.0
                for dx, dy, dz in _AO_DIRS:
                    d = t1 * dx + t2 * dy + n * dz
                    h = bvh.ray_cast(o, d, 0.22)
                    if h[0] is not None:
                        hits += 1.0 - 0.6 * (h[3] / 0.22)
                ao[i] = 1.0 - hits / len(_AO_DIRS)
        if p["kind"] == "mouth":
            col = np.broadcast_to(np.array((0.40, 0.28, 0.28), np.float32), (nv, 3)).copy()
        elif p["kind"] in SKIN_KINDS:
            # Lift skin AO floor so recessed orbital eye sockets never bake into dark hollow rings indoors.
            a = np.maximum(0.62, ao)
            mid = a * (1 - a) * 4.0
            col = np.stack([np.minimum(1, 0.86 + 0.14 * a + 0.028 * mid), np.minimum(1, 0.78 + 0.22 * a + 0.008 * mid),
                            np.minimum(1, 0.73 + 0.27 * a)], axis=1)
        elif p["kind"] in ALPHA_KINDS or p["kind"] == "eye":
            col = np.ones((nv, 3), np.float32)
        else:
            c = 0.68 + 0.32 * ao
            col = np.stack([c * 0.985, c * 0.995, np.minimum(1, c * 1.015)], axis=1)
        p["col"] = col.astype(np.float32)


# ---------------------------------------------------------------------------
# Character build
# ---------------------------------------------------------------------------
def _reset_pose(rig):
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    _update()


def _world_z_range(obj, depsgraph, group=None):
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    z = co.reshape(-1, 3)[:, 2]
    return float(z.min()), float(z.max())


def _game(v):
    """Blender (x, y, z-up, facing -y) -> game (x, y-up, z-forward)."""
    return (float(v[0]), float(v[2]), float(-v[1]))


def assemble(cw, name, parts, mats, arm_obj, bone_names):
    """Merge parts into one skinned mesh object with UVs, custom normals, COLOR_0 and weights."""
    pos_l, tri_l, uv_l, nrm_l, w_l, col_l, mat_l = [], [], [], [], [], [], []
    off = 0
    for p in parts:
        keep = p["keep"]
        if not keep.any():
            continue
        t = p["tri"][keep]
        used = np.unique(t)
        remap = np.full(len(p["pos"]), -1, np.int64)
        remap[used] = np.arange(len(used))
        pos_l.append(p["pos"][used])
        w_l.append(p["mw"][used])
        tri_l.append(remap[t] + off)
        uv_l.append(p["uv"][keep])
        nrm_l.append(p["nrm"][keep])
        col_l.append(p["col"][t])
        mat_l.append(p["mat"][keep])
        off += len(used)
    pos, tri = np.concatenate(pos_l), np.concatenate(tri_l)
    uv, nrm = np.concatenate(uv_l).reshape(-1, 2), np.concatenate(nrm_l).reshape(-1, 3)
    w, col, mat = np.concatenate(w_l), np.concatenate(col_l).reshape(-1, 3), np.concatenate(mat_l)

    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(pos.tolist(), [], tri.tolist())
    used_mats = sorted(set(int(m) for m in mat))
    slot = {m: i for i, m in enumerate(used_mats)}
    for m in used_mats:
        me.materials.append(mats[m])
    me.polygons.foreach_set("material_index", np.array([slot[int(m)] for m in mat], np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(tri), bool))
    uvl = me.uv_layers.new(name="UVMap")
    uvl.data.foreach_set("uv", uv.astype(np.float32).ravel())
    ca = me.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
    rgba = np.ones((len(col), 4), np.float32)
    rgba[:, :3] = col
    ca.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color = ca
    ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    me.normals_split_custom_set((nrm / np.maximum(ln, 1e-9)).tolist())
    me.update()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.parent = arm_obj
    # Keep the 4 strongest influences per vertex (the glTF skinning limit) and renormalize.
    if w.shape[1] > 4:
        cut = np.partition(w, -4, axis=1)[:, -4][:, None]
        w = np.where(w >= cut, w, 0.0)
    w = w / np.maximum(w.sum(axis=1, keepdims=True), 1e-9)
    for bi, bname in enumerate(bone_names):
        col_w = w[:, bi]
        idx = np.nonzero(col_w > 0.004)[0]
        if len(idx) == 0:
            continue
        vg = obj.vertex_groups.new(name=bname)
        for i in idx:
            vg.add([int(i)], float(col_w[i]), "REPLACE")
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    return obj, len(pos)


def finalize_rig(rig, spec, scale, ground, root):
    """
    Turn the posed MakeHuman rig into the exported skeleton:
    the pose becomes the rest pose, the rig moves to final meters with the feet on y = 0, every
    bone is re-oriented to the world axes (so each glTF node has an identity rest rotation and the
    game can set plain rotations on it), bones that do not ship are removed, and the six control
    bones the scenes already animate are inserted above their MakeHuman bones.
    """
    bpy.context.view_layer.update()
    for o in bpy.context.scene.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.scale = (scale, scale, scale)
    rig.location = (0.0, 0.0, -ground * scale)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = rig.data.edit_bones
    for b in list(eb):
        if not exported_bone(b.name):
            keep_parent = b.parent
            for ch in b.children:
                ch.use_connect = False
                ch.parent = keep_parent
            eb.remove(b)
    for b in eb:
        b.use_connect = False
    for b in eb:
        b.tail = b.head + Vector((0.0, 0.0, 0.06))
        b.roll = 0.0
    for b in list(eb):
        b.name = export_bone_name(b.name)
    for name, above in COMPAT_BONES.items():
        child = eb[export_bone_name(above)]
        nb = eb.new(name)
        nb.head = child.head.copy()
        nb.tail = child.head + Vector((0.0, 0.0, 0.12))
        nb.roll = 0.0
        nb.parent = child.parent
        child.parent = nb
    rb = eb.new("root_bone")
    rb.head = Vector((0.0, 0.0, 0.0))
    rb.tail = Vector((0.0, 0.0, 0.12))
    eb["hips"].parent = rb
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.name = spec["name"] + "_armature"
    rig.data.name = spec["name"] + "_armature"
    rig.parent = root
    return rig


_GROOMS_PATCHED = False


def _closed_solid_scalp_cap(fit, mesh, hl, pal, *, offset=0.0026, d_theta=5.2, d_psi=7.4, shade=0.76, alpha=0.96, theta_max=168.0, ear_grow=1.06, ear_soft=0.16, inset=0.0):
    """Smooth solid scalp underlayer closed at the crown whorl pole (no crown bullseye hole, smooth ear contour)."""
    axis = human_hair._norm(fit.whorl - fit.C)
    b1 = human_hair._norm(np.cross(axis, fit.F))
    b2 = np.cross(axis, b1)
    thetas = np.arange(d_theta, theta_max + 0.1, d_theta)
    psis = np.arange(0.0, 360.0, d_psi)
    R, Cn = len(thetas), len(psis)
    P = np.zeros((R, Cn, 3))
    N = np.zeros((R, Cn, 3))
    ok = np.zeros((R, Cn), dtype=bool)
    for i, th in enumerate(np.radians(thetas)):
        for j, ps in enumerate(np.radians(psis)):
            d = math.cos(th) * axis + math.sin(th) * (math.cos(ps) * b1 + math.sin(ps) * b2)
            hit = fit.surface(d)
            if hit is not None:
                P[i, j], N[i, j], ok[i, j] = hit[0], hit[1], True
    # Snap boundary-crossing vertices along the forehead, temples, ear-arch, and nape directly onto the smooth
    # hairline curve dd = inset (or ear-arch clearance contour) so alpha-to-coverage never zigzags across polar quads.
    dd_grid = fit.density(P.reshape(-1, 3), hl)[1].reshape(R, Cn)
    a_grid = fit.scalp_coords(P.reshape(-1, 3))[0].reshape(R, Cn)
    ec_grid = fit.ear_clear(P.reshape(-1, 3), ear_grow, soft=ear_soft).reshape(R, Cn)
    for j, ps in enumerate(np.radians(psis)):
        for i in range(R - 1):
            if not (ok[i, j] and ok[i + 1, j]):
                continue
            d0, d1 = float(dd_grid[i, j]) - inset, float(dd_grid[i + 1, j]) - inset
            e0, e1 = float(ec_grid[i, j]) - 0.5, float(ec_grid[i + 1, j]) - 0.5
            if d0 > 0.0 and d1 <= 0.0 and float(a_grid[i, j]) < 155.0:
                frac = d0 / max(d0 - d1, 1e-6)
                th_snap = math.radians(thetas[i] + frac * (thetas[i + 1] - thetas[i]))
                d_snap = math.cos(th_snap) * axis + math.sin(th_snap) * (math.cos(ps) * b1 + math.sin(ps) * b2)
                hit_s = fit.surface(d_snap)
                if hit_s is not None:
                    P[i + 1, j], N[i + 1, j] = hit_s[0], hit_s[1]
                break
            if e0 > 0.0 and e1 <= 0.0 and d0 > 0.0 and 65.0 <= float(a_grid[i, j]) <= 135.0:
                frac = e0 / max(e0 - e1, 1e-6)
                th_snap = math.radians(thetas[i] + frac * (thetas[i + 1] - thetas[i]))
                d_snap = math.cos(th_snap) * axis + math.sin(th_snap) * (math.cos(ps) * b1 + math.sin(ps) * b2)
                hit_s = fit.surface(d_snap)
                if hit_s is not None:
                    P[i + 1, j], N[i + 1, j] = hit_s[0], hit_s[1]
                break
    flat = P.reshape(-1, 3)
    rho, dd = fit.density(flat, hl)
    soft_cap = max(0.038, float(hl.get("soft", 0.044)))
    al = (human_hair._smoothstep(inset, inset + soft_cap * 0.65, dd) if inset > 0.0 else human_hair._smoothstep(0.0, soft_cap, dd)) * alpha
    # Smooth feathered ear clearance (zero jagged staircase grid boundary around the ear/temple).
    al = al * fit.ear_clear(flat, ear_grow, soft=ear_soft)
    ear_hit = fit.ear_mask(flat, ear_grow)
    ear_grid = ear_hit.reshape(R, Cn)
    al = (al * ok.reshape(-1)).reshape(R, Cn)
    if fit.cap_bvh is not None:
        for i in range(R):
            for j in range(Cn):
                if al[i, j] > 0 and fit.under_cap(P[i, j], N[i, j]):
                    al[i, j] = -1.0
    Po = P + N * offset * fit.k
    used = {}
    quads = []
    for i in range(R - 1):
        for j in range(Cn):
            j2 = (j + 1) % Cn
            idx = ((i, j), (i, j2), (i + 1, j2), (i + 1, j))
            av = np.array([al[k] for k in idx])
            if av.max() < 0.03 or (av < 0).all() or not all(ok[k] for k in idx) or any(ear_grid[k] for k in idx):
                continue
            q4 = np.array([Po[k] for k in idx])
            if max(np.linalg.norm(q4[0] - q4[2]), np.linalg.norm(q4[1] - q4[3])) > 0.046 * fit.k * max(d_theta, d_psi) / 10.0:
                continue
            quads.append([used.setdefault(k, len(used)) for k in idx])
    if not used:
        return
    verts = [Po[k] for k in used]
    norms = [N[k] for k in used]
    alphas = [max(0.0, al[k]) for k in used]
    # Close the crown pole (theta=0) with degenerate quads meeting at the crown apex so no bare ring shows on top.
    pole_hit = fit.surface(axis)
    if pole_hit is not None and all((0, j) in used for j in range(Cn)):
        p_al = float(fit.density(pole_hit[0][None, :], hl)[0][0]) * alpha
        if p_al > 0.05:
            pole_idx = len(verts)
            verts.append(pole_hit[0] + pole_hit[1] * offset * fit.k)
            norms.append(pole_hit[1])
            alphas.append(p_al)
            for j in range(0, Cn, 2):
                j1 = (j + 1) % Cn
                j2 = (j + 2) % Cn
                quads.append([pole_idx, used[(0, j)], used[(0, j1)], used[(0, j2)]])
    uv = np.array(human_hair.tile_uv("solid", 0.5, 0.5))
    col = np.empty((len(verts), 4))
    col[:, :3] = pal.base * shade
    col[:, 3] = alphas
    mesh.add_indexed(np.array(verts), np.array(norms), np.tile(uv, (len(verts), 1)), col, quads)


def _groom_buzz_clean(fit, mesh, rng, pal, hl):
    """worker_packer: smooth close-cropped buzz cut with matte-satin grain and cleanly feathered hairline (zero leopard-spot stipple)."""
    _closed_solid_scalp_cap(fit, mesh, hl, pal, offset=0.0027, d_theta=4.8, d_psi=6.8, shade=0.86, alpha=0.98, ear_grow=1.05, inset=0.0)
    roots = human_hair.scalp_roots(fit, rng, hl)
    # Softly overlapping matte "fur"-only clipper cards matched to the solid cap shade (zero isolated dot contrast or specular stipple).
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, human_hair.flow_whorl(fit, swirl=0.18, down=0.32),
        radius=0.0118, where=lambda r: r["d"] > 0.045, length=(0.015, 0.021), width=(0.020, 0.026),
        tiles=(("fur", 1.0),), jitter=6.0, nseg=2, lift=0.02,
        off=(0.0029, 0.0036), hug=0.99, stiff=0.92, len_rho=0.25, taper=0.04,
        ao=(0.93, 0.99), normal_bend=0.99, root_alpha=0.64, alpha=(0.64, 0.22), v_span=0.76,
    )


def _groom_fade_coils_clean(fit, mesh, rng, pal, hl):
    """worker_mechanic: smooth clean buzz fade without speckled dither patches or crown hole."""
    _closed_solid_scalp_cap(fit, mesh, hl, pal, offset=0.0026, d_theta=5.4, d_psi=7.6, shade=0.80, alpha=1.0, ear_grow=1.05, inset=0.0)
    roots = human_hair.scalp_roots(fit, rng, hl)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, human_hair.flow_whorl(fit, swirl=0.20, down=0.45),
        radius=0.0110, where=lambda r: (r["zn"] > 0.28) & (r["d"] > 0.035), length=(0.009, 0.013), width=(0.015, 0.019),
        tiles=(("dense", 0.65), ("coil", 0.35)), jitter=24.0, nseg=2, lift=0.14,
        off=(0.0028, 0.0062), hug=0.92, stiff=0.85, len_rho=0.25, taper=0.04,
        ao=(0.86, 0.98), normal_bend=0.95, root_alpha=0.90, v_span=0.55,
    )


def _groom_bob_clean(fit, mesh, rng, pal, hl):
    """investor_exec_f: chin-length bob with soft side-parted layered bangs, sealed crown part, and clean jawline tips."""
    _closed_solid_scalp_cap(fit, mesh, hl, pal, offset=0.0025, d_theta=5.4, d_psi=7.6, shade=0.84, alpha=1.0, inset=0.012)
    roots = human_hair.scalp_roots(fit, rng, hl)
    part_x = -0.024
    trim = fit.chin_z + 0.016
    base_part = human_hair.flow_part(fit, part_x, back=0.26, down=1.22, width=0.012)
    sweep_back = human_hair.flow_vec(fit, fwd=-1.0, up=-0.45, lat=0.95)
    part = human_hair.flow_mix(
        base_part, sweep_back,
        lambda p: 0.78 * human_hair._smoothstep(0.030, 0.072, (p[1] - fit.ear_y) * fit.fy)
        * human_hair._smoothstep(0.18, 0.48, (p[2] - fit.eye_z) / fit.H),
    )
    # Exclude the immediate front forehead hairline from full-length vertical drop cards so no stiff flat bang ribbon hangs over the eye.
    not_front_bang = lambda r: ~((r["a"] < 38) & (r["d"] < 0.13))
    for radius, where, off1, cols in (
        (0.0165, lambda r: (r["zn"] < 0.46) & not_front_bang(r), 0.012, 2),
        (0.0135, lambda r: (r["zn"] >= 0.25) & not_front_bang(r), 0.017, 2),
    ):
        m = where(roots)
        idx = np.where(m & (rng.random(len(m)) < roots["rho"]))[0]
        for i in idx[human_hair.poisson_pick(roots["P"][idx], radius, rng)]:
            ang = math.radians(rng.normal(0.0, 3.5))
            fl = (lambda q, nq, _a=ang: human_hair._rot_about(part(q, nq), nq, _a))
            human_hair.grow_card(
                fit, mesh, rng, roots["P"][i], roots["N"][i], fl,
                pal.card(rng, roots["a"][i], roots["zn"][i]), length=0.2,
                width=rng.uniform(0.025, 0.031), nseg=6, lift=0.06, off=(0.0044, off1),
                hug=0.88, gravity=0.52, stiff=0.45,
                tile=("dense" if rng.random() < 0.96 else "clumpy"), cols=cols, camber=0.05,
                ear_stop=False, trim_z=trim + rng.normal(0.0, 0.0020), max_off=0.024, taper=0.24, step=0.016,
                ao=(0.90, 1.0), normal_bend=0.84, root_alpha=0.98, alpha=(1.0, 0.94), v_span=0.84,
            )
    # Continuous crown layer sitting clearly above the scalp cap (4.6 to 8.6 mm) closing any crown gap.
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, part, radius=0.0090, where=lambda r: (r["zn"] > 0.44) & not_front_bang(r),
        length=(0.055, 0.085), width=(0.026, 0.033), len_rho=0.20,
        tiles=(("dense", 1.0),), jitter=4.0, nseg=4, lift=0.03,
        off=(0.0046, 0.0086), hug=0.98, ear_stop=False, normal_bend=0.94, root_alpha=0.98, alpha=(1.0, 0.88), v_span=0.86,
    )
    # Dense overlapping part-bridge layer right along the crown part seam so zero scalp gap shows at the part.
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, part, radius=0.0072,
        where=lambda r: (r["zn"] > 0.46) & (r["d"] > 0.02) & (np.abs(r["lat"] - part_x) < 0.042),
        length=(0.044, 0.066), width=(0.024, 0.030), len_rho=0.12,
        tiles=(("dense", 1.0),), jitter=3.0, nseg=4, lift=0.02,
        off=(0.0050, 0.0088), hug=0.99, ear_stop=False, normal_bend=0.94, root_alpha=0.99, alpha=(1.0, 0.90), v_span=0.86,
    )
    # Soft side-parted layered bangs: two overlapping curved layers sweeping naturally sideways past the temples (no flat strip!).
    bang_flow = human_hair.flow_part(fit, part_x, back=0.42, down=0.52, width=0.010)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, bang_flow, radius=0.0082,
        where=lambda r: (r["a"] < 52) & (r["d"] < 0.16),
        length=(0.038, 0.056), width=(0.016, 0.022), len_rho=0.35,
        tiles=(("dense", 0.82), ("clumpy", 0.18)), jitter=5.5, nseg=4, lift=0.06,
        off=(0.0042, 0.0086), hug=0.94, cols=3, camber=0.07, taper=0.36,
        wave=(0.0014, 0.9), ear_stop=False, normal_bend=0.92, root_alpha=0.94, alpha=(1.0, 0.62), v_span=0.86,
    )
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, bang_flow, radius=0.0102,
        where=lambda r: (r["a"] < 46) & (r["d"] < 0.14),
        length=(0.034, 0.050), width=(0.013, 0.018), len_rho=0.35,
        tiles=(("dense", 0.55), ("clumpy", 0.45)), jitter=7.0, nseg=4, lift=0.10,
        off=(0.0054, 0.0102), hug=0.90, cols=3, camber=0.06, taper=0.42,
        wave=(0.0016, 1.0), ear_stop=False, normal_bend=0.92, root_alpha=0.86, alpha=(0.96, 0.44), v_span=0.84,
    )


def _groom_short_taper_clean(fit, mesh, rng, pal, hl):
    """worker_carpenter: clean men's short tapered crop with continuous temple/ear undercap and smooth forehead hairline (zero jagged fringe)."""
    _closed_solid_scalp_cap(fit, mesh, hl, pal, offset=0.0027, d_theta=4.2, d_psi=5.8, shade=0.84, alpha=0.99, ear_grow=1.06, ear_soft=0.12, inset=0.0)
    roots = human_hair.scalp_roots(fit, rng, hl)
    # Keep side/temple cards strictly inside the solid hairline AND clear of the ear-arch taper so zero mottled tufts protrude over/behind the ear!
    sides_flow = human_hair.flow_mix(
        human_hair.flow_vec(fit, fwd=-0.22, up=-1.0, lat=0.04),
        human_hair.flow_vec(fit, fwd=-0.10, up=-1.0, lat=0.04),
        lambda p: human_hair._smoothstep(-0.005, 0.035, (p[1] - fit.ear_y) * fit.fy),
    )
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, sides_flow, radius=0.0110,
        where=lambda r: (r["zn"] < 0.50) & (r["d"] > 0.072) & (fit.ear_clear(r["P"], grow=1.22, soft=0.12) > 0.85),
        length=(0.011, 0.015), width=(0.015, 0.019), len_rho=0.30,
        tiles=(("fur", 0.72), ("dense", 0.28)), jitter=4.0, nseg=2, lift=0.02,
        off=(0.0030, 0.0042), hug=0.99, ao=(0.88, 0.98), normal_bend=0.96, root_alpha=0.92, alpha=(0.96, 0.54), v_span=0.72, ear_stop=True,
    )
    top_flow = human_hair.flow_mix(
        human_hair.flow_part(fit, 0.030, back=0.45, down=0.55),
        human_hair.flow_vec(fit, fwd=-0.35, up=-0.08, lat=0.70),
        lambda p: human_hair._smoothstep(-0.02, 0.06, (p[1] - fit.ear_y) * fit.fy),
    )
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, top_flow, radius=0.0124, where=lambda r: (r["zn"] >= 0.30) & (r["d"] > 0.072),
        length=(0.018, 0.026), width=(0.016, 0.021), len_rho=0.38,
        tiles=(("dense", 0.88), ("fur", 0.12)), jitter=5.0, nseg=3, lift=0.04,
        off=(0.0033, 0.0052), hug=0.97, gravity=0.10, ao=(0.86, 0.98), normal_bend=0.96, root_alpha=0.90, v_span=0.78, ear_stop=True,
    )
    # Subtle backward/side-swept crown-front cards well inside hairline (d > 0.072) for texture without forehead teeth!
    fringe_flow = human_hair.flow_vec(fit, fwd=-0.42, up=0.04, lat=0.82)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, fringe_flow, radius=0.0120,
        where=lambda r: (r["a"] < 64) & (r["d"] > 0.072) & (r["d"] < 0.16),
        length=(0.010, 0.014), width=(0.013, 0.017), len_rho=0.30,
        tiles=(("fur", 0.60), ("dense", 0.40)), jitter=4.5, nseg=2, lift=0.02,
        off=(0.0030, 0.0042), hug=0.98, ao=(0.88, 0.98), normal_bend=0.96, root_alpha=0.88, alpha=(0.95, 0.52), v_span=0.72, ear_stop=True,
    )


def _groom_executive_saltpepper_clean(fit, mesh, rng, pal, hl):
    """plant_manager_m / investor_exec_m: natural combed-back salt-and-pepper executive hair (zero chalky crown or scalp specks)."""
    _closed_solid_scalp_cap(fit, mesh, hl, pal, offset=0.0026, d_theta=5.2, d_psi=7.4, shade=0.68, alpha=1.0, ear_grow=1.05, inset=0.008)
    roots = human_hair.scalp_roots(fit, rng, hl)
    # Full tapered sides and back combed cleanly backward.
    back_sides = human_hair.flow_vec(fit, fwd=-1.0, up=-0.52, lat=0.10)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, back_sides, radius=0.0124, where=lambda r: r["zn"] < 0.62,
        length=(0.028, 0.042), width=(0.020, 0.026), len_rho=0.50,
        tiles=(("dense", 0.78), ("clumpy", 0.22)), jitter=7.0, nseg=3, lift=0.06,
        off=(0.0030, 0.0058), hug=0.96, ao=(0.76, 0.98), normal_bend=0.96, root_alpha=0.88, ear_stop=True,
    )
    # Layered combed-back salt-and-pepper crown sitting cleanly above the undercap (zero scalp specks!).
    crown_flow = human_hair.flow_vec(fit, fwd=-1.0, up=-0.12, lat=0.18)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, crown_flow, radius=0.0108, where=lambda r: r["zn"] >= 0.42,
        length=(0.036, 0.052), width=(0.019, 0.025), len_rho=0.32,
        tiles=(("dense", 0.72), ("clumpy", 0.28)), jitter=6.5, nseg=3, lift=0.08,
        off=(0.0034, 0.0068), hug=0.95, ao=(0.78, 0.98), normal_bend=0.96, root_alpha=0.92, alpha=(1.0, 0.75), ear_stop=True,
    )
    # Fine silver-streaked upper strands for authentic 59-year-old executive texture.
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, crown_flow, radius=0.0158, where=lambda r: r["zn"] >= 0.50, prob=0.65,
        length=(0.038, 0.054), width=(0.014, 0.019), len_rho=0.30,
        tiles=(("clumpy", 0.45), ("wispy", 0.55)), jitter=9.0, nseg=3, lift=0.14,
        off=(0.0044, 0.0086), hug=0.90, ao=(0.86, 1.0), normal_bend=0.95, root_alpha=0.78, alpha=(0.95, 0.45), ear_stop=True,
    )


def _groom_messy_clean(fit, mesh, rng, pal, hl):
    """worker_machinist_young: messy layered cut with continuous temple/ear/nape undercap (clean under both blond and dark hairTint!)."""
    hl_cap = dict(hl, nape=max(hl.get("nape", -0.52) + 0.02, -0.50))
    _closed_solid_scalp_cap(fit, mesh, hl_cap, pal, offset=0.0026, d_theta=5.2, d_psi=7.4, shade=0.80, alpha=0.98, ear_grow=1.04, inset=0.0)
    roots = human_hair.scalp_roots(fit, rng, hl)
    # Smooth continuous temple, sideburn & lower-side base layer inside hairline (d > 0.036) so dark-tinted extras never show polka dots.
    side_base = human_hair.flow_vec(fit, fwd=-0.20, up=-1.0, lat=0.05)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, side_base, radius=0.0120,
        where=lambda r: (r["zn"] < 0.46) & (r["d"] > 0.036),
        length=(0.013, 0.019), width=(0.016, 0.021), len_rho=0.35,
        tiles=(("fur", 0.60), ("dense", 0.40)), jitter=5.0, nseg=2, lift=0.03,
        off=(0.0030, 0.0044), hug=0.98, ao=(0.86, 0.98), normal_bend=0.96, root_alpha=0.90, alpha=(0.96, 0.52), v_span=0.74, ear_stop=True,
    )
    sweep = human_hair.flow_mix(
        human_hair.flow_whorl(fit, swirl=0.42, down=0.55),
        human_hair.flow_vec(fit, fwd=0.85, up=-0.20, lat=0.50),
        lambda p: human_hair._smoothstep(0.0, 0.08, (p[1] - fit.ear_y) * fit.fy),
    )
    side_len = lambda r, i: 0.52 + 0.48 * float(human_hair._smoothstep(0.14, 0.55, r["zn"][i]))
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, sweep, radius=0.0166, where=lambda r: r["d"] > 0.038,
        length=(0.030, 0.044), width=(0.021, 0.027), len_rho=0.48,
        length_fn=side_len, tiles=(("dense", 0.80), ("clumpy", 0.20)), jitter=8.0, nseg=3, lift=0.10, off=(0.0032, 0.0066),
        hug=0.94, wave=(0.0012, 1.1), normal_bend=0.95, root_alpha=0.90, v_span=0.82,
    )
    nape_flow = human_hair.flow_vec(fit, fwd=-0.18, up=-1.0, lat=0.04)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, nape_flow, radius=0.0128,
        where=lambda r: (r["a"] > 115) & (r["zn"] < 0.18) & (r["d"] > 0.035),
        length=(0.014, 0.020), width=(0.015, 0.020), len_rho=0.45,
        tiles=(("fur", 0.55), ("dense", 0.45)), jitter=6.0, nseg=2, lift=0.03,
        off=(0.0029, 0.0044), hug=0.98, ao=(0.84, 0.98), normal_bend=0.96, root_alpha=0.88, alpha=(0.98, 0.46), v_span=0.76,
    )
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, sweep, radius=0.0168, where=lambda r: r["zn"] > 0.42, length=(0.036, 0.052), width=(0.018, 0.024),
        tiles=(("dense", 0.50), ("clumpy", 0.50)), jitter=15.0, nseg=3, lift=0.24, off=(0.0034, 0.011), hug=0.70, gravity=0.25,
        wave=(0.0022, 1.3), twist=0.12, normal_bend=0.94, v_span=0.84,
    )
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, human_hair.flow_vec(fit, fwd=0.85, up=0.15, lat=0.75), radius=0.0122,
        where=lambda r: (r["a"] < 58) & (r["d"] > 0.036) & (r["d"] < 0.14), length=(0.020, 0.030), width=(0.012, 0.016), len_rho=0.35,
        tiles=(("dense", 0.65), ("clumpy", 0.35)), jitter=14.0, nseg=3, lift=0.35, off=(0.0028, 0.009), hug=0.55, gravity=0.45,
        wave=(0.0020, 1.1), twist=0.18, normal_bend=0.94, v_span=0.82,
    )


def _groom_cap_short_clean(fit, mesh, rng, pal, hl):
    """worker_machinist: clean barber-tapered sides & nape beneath a raised cap (continuous temple undercap, zero scalloped dots)."""
    _closed_solid_scalp_cap(fit, mesh, hl, pal, offset=0.0027, d_theta=5.2, d_psi=7.4, shade=0.80, alpha=0.98, ear_grow=1.05, inset=0.0)
    roots = human_hair.scalp_roots(fit, rng, hl)
    down = human_hair.flow_vec(fit, fwd=-0.20, up=-1.0)
    human_hair.card_layer(
        fit, mesh, rng, roots, pal, down, radius=0.0108, where=lambda r: r["d"] > 0.038,
        length=(0.010, 0.015), width=(0.015, 0.020), len_rho=0.30,
        tiles=(("fur", 0.72), ("dense", 0.28)), jitter=4.5, nseg=2, lift=0.02, off=(0.0030, 0.0042), hug=0.99,
        ao=(0.88, 0.98), normal_bend=0.96, root_alpha=0.92, alpha=(0.96, 0.52), v_span=0.72, ear_stop=True,
    )


def _configure_groom_fixes():
    global _GROOMS_PATCHED
    if _GROOMS_PATCHED:
        return
    _GROOMS_PATCHED = True
    human_hair.GROOMS["worker_carpenter"] = dict(
        groom=_groom_short_taper_clean,
        hl=dict(f0=0.54, rec=0.04, tp=0.22, sb=-0.04, nape=-0.56, soft=0.044, rough=0.0),
        hair=dict(base_srgb=(0.115, 0.105, 0.100), tip_srgb=(0.155, 0.142, 0.135)),
        brows=dict(thick=1.15, length=1.0, arch=0.001, density=0.95, tail_drop=0.002),
        lashes=dict(length=0.8, density=0.8),
        stubble=dict(parts=("mustache", "chin", "jaw"), density=0.42, sb=-0.08),
    )
    human_hair.GROOMS["worker_machinist"]["groom"] = _groom_cap_short_clean
    human_hair.GROOMS["worker_machinist"]["hl"] = dict(f0=0.56, rec=0.05, tp=0.24, sb=-0.10, nape=-0.54, soft=0.048, rough=0.02)
    human_hair.GROOMS["worker_machinist"]["beard"] = dict(
        parts=("mustache", "goatee", "chin", "soul"), kind="stranded", length=0.0042, density=0.82, neck=0.013,
    )
    human_hair.GROOMS["worker_machinist"]["beard_srgb"] = dict(
        base_srgb=(0.095, 0.078, 0.068), tip_srgb=(0.145, 0.118, 0.098), var=0.06,
    )
    human_hair.GROOMS["worker_machinist_young"]["groom"] = _groom_messy_clean
    human_hair.GROOMS["worker_machinist_young"]["hl"] = dict(f0=0.55, rec=0.05, sb=-0.08, nape=-0.52, soft=0.050, rough=0.03)
    human_hair.GROOMS["worker_mechanic"]["groom"] = _groom_fade_coils_clean
    human_hair.GROOMS["worker_mechanic"]["hl"] = dict(f0=0.57, rec=0.03, sb=-0.12, nape=-0.52, soft=0.044, rough=0.04)
    human_hair.GROOMS["worker_mechanic"]["hair"] = dict(base_srgb=(0.075, 0.068, 0.065), tip_srgb=(0.095, 0.088, 0.084), var=0.02)
    human_hair.GROOMS["worker_mechanic"]["beard"] = dict(
        parts=("mustache", "chin", "jaw"), kind="short", length=0.0032, density=0.66, sb=-0.12, cheek=-0.010, neck=0.017,
    )
    human_hair.GROOMS["worker_packer"]["groom"] = _groom_buzz_clean
    human_hair.GROOMS["worker_packer"]["hl"] = dict(f0=0.575, peak=0.020, rec=0.11, tp=0.26, sb=-0.18, nape=-0.58, soft=0.054, rough=0.02)
    human_hair.GROOMS["worker_packer"]["hair"] = dict(base_srgb=(0.24, 0.18, 0.13), tip_srgb=(0.28, 0.21, 0.15), gray=0.02, var=0.014)
    human_hair.GROOMS["plant_manager_m"]["groom"] = _groom_executive_saltpepper_clean
    human_hair.GROOMS["plant_manager_m"]["hair"] = dict(
        base_srgb=(0.21, 0.205, 0.20), tip_srgb=(0.31, 0.305, 0.295), gray=0.38, gray_srgb=(0.44, 0.435, 0.425), var=0.07,
    )
    human_hair.GROOMS["investor_exec_m"]["groom"] = _groom_executive_saltpepper_clean
    human_hair.GROOMS["investor_exec_m"]["hair"] = dict(
        base_srgb=(0.21, 0.205, 0.20), tip_srgb=(0.31, 0.305, 0.295), gray=0.38, gray_srgb=(0.44, 0.435, 0.425), var=0.07,
    )
    human_hair.GROOMS["investor_exec_f"]["groom"] = _groom_bob_clean
    human_hair.GROOMS["investor_exec_f"]["hl"] = dict(f0=0.495, rec=0.0, tp=0.22, sb=-0.20, nape=-0.56, soft=0.030, rough=0.08)


def _preclean_jacket_leg_weights_on_mesh(obj, rig):
    """
    Strip leg-bone weights from suit jacket / upper-body connected components on a MakeHuman garment
    object BEFORE pose_seated() runs. That way the seated thigh rotation (-86 deg) bends only the
    trousers, while the suit jacket skirt hangs straight and tailored over the hips, eliminating
    both the seated lap flare and the standing hip gap/pinch when Glen stands up in the Break Room!
    """
    me = obj.data
    hip_z = 0.5 * (rig.data.bones["upperleg01.L"].head_local.z + rig.data.bones["upperleg01.R"].head_local.z)
    vgs = obj.vertex_groups
    leg_vgs = [vg for vg in vgs if vg.name.startswith(("upperleg", "lowerleg", "foot", "toe"))]
    leg_ids = {vg.index for vg in leg_vgs}
    if not leg_ids:
        return
    # Note: MakeHuman suit meshes have pelvis.L, pelvis.R, and spine05 (not "root") in their vertex groups.
    spine_vg = vgs.get("spine05") or vgs.get("root") or vgs.new(name="root")
    pel_l = vgs.get("pelvis.L") or spine_vg
    pel_r = vgs.get("pelvis.R") or spine_vg

    # Connected components by shared edges in the unposed garment mesh.
    nv = len(me.vertices)
    parent = list(range(nv))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for p in me.polygons:
        vs = p.vertices
        r0 = find(vs[0])
        for vi in vs[1:]:
            parent[find(vi)] = r0
    comp_verts = {}
    for i in range(nv):
        comp_verts.setdefault(find(i), []).append(i)

    cleaned = 0
    for verts in comp_verts.values():
        max_z = max(me.vertices[i].co.z for i in verts)
        # Jacket / shirt / tie panels reach well above the hips; trouser panels stay at or below waist height.
        if max_z <= hip_z + 0.20:
            continue
        for i in verts:
            v = me.vertices[i]
            leg_w = 0.0
            for ge in list(v.groups):
                if ge.group in leg_ids:
                    leg_w += ge.weight
            if leg_w <= 1e-4:
                continue
            for vg in leg_vgs:
                try:
                    vg.remove([i])
                except RuntimeError:
                    pass
            x = v.co.x
            if x > 0.02:
                pel_l.add([i], leg_w * 0.60, "ADD")
                spine_vg.add([i], leg_w * 0.40, "ADD")
            elif x < -0.02:
                pel_r.add([i], leg_w * 0.60, "ADD")
                spine_vg.add([i], leg_w * 0.40, "ADD")
            else:
                pel_l.add([i], leg_w * 0.30, "ADD")
                pel_r.add([i], leg_w * 0.30, "ADD")
                spine_vg.add([i], leg_w * 0.40, "ADD")
            cleaned += 1
    if cleaned:
        print(f"[mpfb2_humans]   pre-pose cleaned jacket leg weights on {cleaned} verts of {obj.name}")


def _clean_seated_jacket_leg_weights(gp, rig_bones, hip_z):
    """
    On seated one-piece suit garments (e.g. toigo_male_suit_3), the jacket skirt hangs over the seated
    thighs and picks up upperleg weights. When standUp() rotates the thighs +77 deg downward, those
    weights yank the jacket hem inward into a black V-pinch. Zero all leg-bone weights on jacket/torso
    connected components (max z well above hips) and transfer them cleanly to hips/pelvis.
    """
    order = rig_bones["order"]
    leg_cols = [i for i, nm in enumerate(order) if nm.startswith(("upperleg", "lowerleg", "foot", "toe"))]
    if not leg_cols or "root" not in order:
        return
    hips_col = order.index("root")
    pel_l = order.index("pelvis.L") if "pelvis.L" in order else hips_col
    pel_r = order.index("pelvis.R") if "pelvis.R" in order else hips_col
    labels = visible_components(gp, gp["keep"])
    pos, mw, tri = gp["pos"], gp["mw"], gp["tri"]
    cleaned = 0
    for cid in np.unique(labels):
        if cid < 0:
            continue
        ctris = tri[labels == cid]
        verts = np.unique(ctris)
        # Jacket / shirt / tie panels reach well up the chest; trouser panels stay at or below the waist.
        if float(pos[verts, 2].max()) <= hip_z + 0.18:
            continue
        leg_sum = mw[verts][:, leg_cols].sum(axis=1)
        hit = leg_sum > 1e-4
        if not np.any(hit):
            continue
        hverts = verts[hit]
        add_w = leg_sum[hit]
        mw[np.ix_(hverts, leg_cols)] = 0.0
        # Transfer former thigh weight smoothly to the matching pelvis side + hips so the jacket skirt drapes cleanly.
        lx = pos[hverts, 0]
        mw[hverts, pel_l] += add_w * np.where(lx > 0.02, 0.55, np.where(lx < -0.02, 0.0, 0.25))
        mw[hverts, pel_r] += add_w * np.where(lx < -0.02, 0.55, np.where(lx > 0.02, 0.0, 0.25))
        mw[hverts, hips_col] += add_w * np.where(np.abs(lx) > 0.02, 0.45, 0.50)
        tot = mw[hverts].sum(axis=1, keepdims=True)
        mw[hverts] /= np.maximum(tot, 1e-6)
        cleaned += len(hverts)
    if cleaned:
        print(f"[mpfb2_humans]   cleaned seated jacket leg weights on {cleaned} verts of {gp['name']}")


def _unify_suit_cuff_weights(gp, rig_bones, joints, snug_cuff=False, bodyp=None):
    """
    Keep tailored suit jacket cuffs and inner white shirt cuffs bound cleanly to the forearm bone
    (never split across wrist/hand bones), and tailor sleeve/cuff termination so the suit jacket
    cuff sits cleanly at the wrist bone while the white shirt cuff extends ~1.5 cm past it without
    ever poking into the dorsal hand or knuckles. When snug_cuff=True, also narrow the white shirt
    cuff around the wrist, snug the jacket sleeve onto it, and insert a dark recessed inner cuff
    liner ring so gesturing wrists never reveal a bright hollow sleeve gap.
    """
    order = rig_bones["order"]
    pos, mw, tri, uv = gp["pos"], gp["mw"], gp["tri"], gp["uv"]
    cleaned = 0

    # Identify white shirt cuff vertices and cuff button vertices on toigo_male_suit_3 via their disjoint UV islands.
    nv = len(pos)
    is_shirt_cuff = np.zeros(nv, bool)
    is_cuff_btn = np.zeros(nv, bool)
    t_u = uv[..., 0]
    t_v = uv[..., 1]
    sc_mask = (t_u >= 0.67) & (t_u <= 0.84) & (t_v >= 0.52) & (t_v <= 0.62)
    bt_mask = (t_u >= 0.65) & (t_v >= 0.85)
    is_shirt_cuff[tri[sc_mask]] = True
    is_cuff_btn[tri[bt_mask]] = True

    liner_quads_data = []

    for sd, el_key, wr_key in (("L", "l_el", "l_wr"), ("R", "r_el", "r_wr")):
        fore = f"lowerarm02.{sd}" if f"lowerarm02.{sd}" in order else (f"lowerarm01.{sd}" if f"lowerarm01.{sd}" in order else None)
        if fore is None or wr_key not in joints or el_key not in joints:
            continue
        fore_col = order.index(fore)
        la_cols = [order.index(nm) for nm in (f"lowerarm01.{sd}", f"lowerarm02.{sd}") if nm in order]
        hand_cols = [
            i for i, nm in enumerate(order)
            if nm.endswith("." + sd) and nm.startswith(("wrist", "metacarpal", "finger"))
        ]
        wr_b = np.array((joints[wr_key][0], -joints[wr_key][2], joints[wr_key][1]), np.float32)
        el_b = np.array((joints[el_key][0], -joints[el_key][2], joints[el_key][1]), np.float32)
        axis = wr_b - el_b
        axis /= max(float(np.linalg.norm(axis)), 1e-6)

        if hand_cols:
            near = np.linalg.norm(pos - wr_b[None, :], axis=1) < 0.12
            if np.any(near):
                verts = np.nonzero(near)[0]
                hand_sum = mw[verts][:, hand_cols].sum(axis=1)
                hit = hand_sum > 1e-4
                if np.any(hit):
                    hv = verts[hit]
                    mw[np.ix_(hv, hand_cols)] = 0.0
                    mw[hv, fore_col] += hand_sum[hit]
                    tot = mw[hv].sum(axis=1, keepdims=True)
                    mw[hv] /= np.maximum(tot, 1e-6)
                    cleaned += len(hv)

        # Pull back jacket sleeve to sit right at the wrist bone (-0.002 m) and white shirt cuff to +0.013 m (1.5 cm show).
        arm_w = mw[:, la_cols].sum(axis=1) if la_cols else np.zeros(nv, np.float32)
        proj = (pos - wr_b[None, :]) @ axis
        on_fore = (arm_w > 0.5) & (proj > -0.11)
        sl_mask = on_fore & ~is_shirt_cuff & ~is_cuff_btn
        cf_mask = on_fore & is_shirt_cuff
        bt_side = on_fore & is_cuff_btn
        if np.any(sl_mask):
            max_sl = float(proj[sl_mask].max())
            target_sl = -0.002
            if max_sl > target_sl:
                pull_sl = max_sl - target_sl
                ramp = np.clip((proj[sl_mask] + 0.11) / max(max_sl + 0.11, 1e-4), 0.0, 1.0)
                pos[sl_mask] -= axis[None, :] * (pull_sl * ramp)[:, None]
                if np.any(bt_side):
                    bt_mean = float(proj[bt_side].mean())
                    bt_ramp = float(np.clip((bt_mean + 0.11) / max(max_sl + 0.11, 1e-4), 0.0, 1.0))
                    pos[bt_side] -= axis[None, :] * (pull_sl * bt_ramp)
        if np.any(cf_mask):
            max_cf = float(proj[cf_mask].max())
            target_cf = 0.013
            if max_cf > target_cf:
                pull_cf = max_cf - target_cf
                ramp = np.clip((proj[cf_mask] + 0.09) / max(max_cf + 0.09, 1e-4), 0.0, 1.0)
                pos[cf_mask] -= axis[None, :] * (pull_cf * ramp)[:, None]
        if snug_cuff and np.any(sl_mask) and np.any(cf_mask):
            p_cf = pos[cf_mask]
            cf_rel = p_cf - wr_b[None, :]
            cf_proj = cf_rel @ axis
            cf_perp = cf_rel - cf_proj[:, None] * axis[None, :]
            # Measure actual wrist skin centerline & radius so the white dress-shirt cuff narrows cleanly around the wrist.
            wr_center_off = cf_perp.mean(axis=0)
            wrist_rad = 0.032
            if bodyp is not None and len(bodyp["pos"]):
                bp = bodyp["pos"]
                b_rel = bp - wr_b[None, :]
                b_proj = b_rel @ axis
                b_perp = b_rel - b_proj[:, None] * axis[None, :]
                b_near = (np.abs(b_proj) < 0.035) & (np.linalg.norm(b_perp, axis=1) < 0.075)
                if int(b_near.sum()) >= 12:
                    wr_center_off = b_perp[b_near].mean(axis=0)
                    wrist_rad = float(np.percentile(np.linalg.norm(b_perp[b_near] - wr_center_off[None, :], axis=1), 92))
            cf_rad_vec = cf_perp - wr_center_off[None, :]
            cf_rad_v = np.linalg.norm(cf_rad_vec, axis=1)
            # Narrow wide shirt cuff opening inward to hug the wrist (target <= wrist_rad + 5.0 mm) without clipping skin.
            want_cf_rad = wrist_rad + 0.0048
            cf_excess = np.maximum(0.0, cf_rad_v - want_cf_rad)
            cf_pull = np.minimum(cf_excess * 0.78, 0.014)
            cf_unit = cf_rad_vec / np.maximum(cf_rad_v[:, None], 1e-6)
            pos[cf_mask] = p_cf - cf_unit * cf_pull[:, None]

            # Re-measure tightened shirt cuff perimeter and snug the charcoal jacket sleeve cleanly around it.
            p_cf2 = pos[cf_mask]
            cf2_rel = p_cf2 - wr_b[None, :]
            cf2_proj = cf2_rel @ axis
            cf2_perp = cf2_rel - cf2_proj[:, None] * axis[None, :]
            cf_center_off = cf2_perp.mean(axis=0)
            cf_rad = float(np.percentile(np.linalg.norm(cf2_perp - cf_center_off[None, :], axis=1), 92))
            p_sl = pos[sl_mask]
            sl_rel = p_sl - wr_b[None, :]
            sl_proj = sl_rel @ axis
            sl_perp = sl_rel - sl_proj[:, None] * axis[None, :] - cf_center_off[None, :]
            sl_rad = np.linalg.norm(sl_perp, axis=1)
            t_dist = np.clip((sl_proj + 0.095) / 0.095, 0.0, 1.0)
            t_dist = t_dist * t_dist * (3.0 - 2.0 * t_dist)
            want_rad = cf_rad + 0.0038
            excess = np.maximum(0.0, sl_rad - want_rad)
            pull_rad = np.minimum(excess * 0.78, 0.018) * t_dist
            unit_perp = sl_perp / np.maximum(sl_rad[:, None], 1e-6)
            pos[sl_mask] = p_sl - unit_perp * pull_rad[:, None]

            # Build a dark inner cuff shadow liner ring recessed 1.4 cm inside the white cuff opening so gesturing wrists
            # never expose a bright hollow cavity inside the shirt/jacket sleeve.
            up_ref = np.array((0.0, 0.0, 1.0), np.float32)
            if abs(float(np.dot(axis, up_ref))) > 0.9:
                up_ref = np.array((1.0, 0.0, 0.0), np.float32)
            b1 = np.cross(axis, up_ref)
            b1 /= max(float(np.linalg.norm(b1)), 1e-6)
            b2 = np.cross(axis, b1)
            ctr_liner = wr_b + cf_center_off - axis * 0.018
            r_out = max(cf_rad - 0.0005, wrist_rad + 0.0038)
            r_in = max(wrist_rad - 0.0050, 0.016)
            n_seg = 16
            angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
            w_game = np.zeros(gp["w"].shape[1], np.float32)
            w_game[4 if sd == "L" else 6] = 1.0
            w_mh = np.zeros(mw.shape[1], np.float32)
            w_mh[fore_col] = 1.0
            liner_quads_data.append((ctr_liner, axis, b1, b2, r_in, r_out, angs, w_game, w_mh))

    if liner_quads_data:
        pts_l, nrms_l, uvs_l, ws_l, mws_l, quads_l = [], [], [], [], [], []
        for ctr_liner, axis, b1, b2, r_in, r_out, angs, w_game, w_mh in liner_quads_data:
            base_i = len(pts_l)
            n_s = len(angs)
            for a in angs:
                radial = b1 * math.cos(float(a)) + b2 * math.sin(float(a))
                # Outer ring tucked inside cuff wall -> inner ring recessed slightly deeper toward forearm core.
                pts_l.append(ctr_liner + radial * r_out + axis * 0.004)
                nrms_l.append(-axis)
                uvs_l.append((0.08, 0.08))
                ws_l.append(w_game)
                mws_l.append(w_mh)
            for a in angs:
                radial = b1 * math.cos(float(a)) + b2 * math.sin(float(a))
                pts_l.append(ctr_liner + radial * r_in - axis * 0.010)
                nrms_l.append(-axis)
                uvs_l.append((0.08, 0.08))
                ws_l.append(w_game)
                mws_l.append(w_mh)
            for k_i in range(n_s):
                kn = (k_i + 1) % n_s
                quads_l.append((base_i + k_i, base_i + kn, base_i + n_s + kn, base_i + n_s + k_i))
        _append_vest_quads(gp, pts_l, nrms_l, uvs_l, ws_l, mws_l, quads_l, int(gp["mat"][0]))

    if cleaned:
        print(f"[mpfb2_humans]   unified & tailored suit cuffs on {cleaned} verts of {gp['name']}")


def _square_standing_clavicles(rig, spec):
    """
    Raise slumped standing clavicles from human_poses' default downward (-0.10) slant to a natural
    squared adult shoulder posture, then apply the exact inverse quaternion to upperarm01 so every
    arm, wrist, palm-normal, and finger pose from human_poses.py stays 100% identical.
    """
    clav_z = float(spec.get("pose", {}).get("clavicle_z", 0.055))
    for side, sx in ((LEFT, 1.0), (RIGHT, -1.0)):
        cname = "clavicle." + side
        uname = "upperarm01." + side
        if cname not in rig.pose.bones or uname not in rig.pose.bones:
            continue
        cur = human_poses.bone_dir(rig, cname)
        target = Vector((sx, 0.02, clav_z)).normalized()
        q = cur.rotation_difference(target)
        human_poses.rotate_world(rig, cname, q)
        human_poses.rotate_world(rig, uname, q.inverted())


def _sculpt_tailored_shoulders(gp, joints, pad_cfg):
    """
    Tailor structured 1995 wool suit/blazer shoulder seams over the acromion: crisp horizontal shoulder
    line from collar to acromion seam with a clean vertical deltoid drop (no rounded football pads).
    """
    if not pad_cfg or "l_sh" not in joints or "r_sh" not in joints:
        return
    lift = float(pad_cfg.get("lift", 0.008))
    out = float(pad_cfg.get("out", 0.005))
    trim_deltoid = float(pad_cfg.get("trim_deltoid", 0.0))
    pos = gp["pos"]
    tri = gp["tri"]
    disp = np.zeros_like(pos)

    def sm(e0, e1, x):
        t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    for sx, sh_key in ((1.0, "l_sh"), (-1.0, "r_sh")):
        sh = np.array((joints[sh_key][0], -joints[sh_key][2], joints[sh_key][1]), np.float32)
        side_x = pos[:, 0] * sx
        sh_x = abs(float(sh[0]))
        # Keep neck collar, tie, and chest center (|x| < 7.5 cm) 100% untouched.
        wx = sm(0.075, sh_x + 0.022, side_x)
        wy = np.exp(-((pos[:, 1] - sh[1]) / 0.115) ** 2)
        # Horizontal tailored shoulder-seam lift peaking cleanly at the outer acromion corner.
        wz_lift = np.exp(-((pos[:, 2] - (sh[2] + 0.044)) / 0.056) ** 2) * sm(sh[2] - 0.05, sh[2] + 0.012, pos[:, 2])
        # Subtle tailored seam corner; if trim_deltoid > 0, trim the rounded lower-deltoid balloon inward.
        wz_out = np.exp(-((pos[:, 2] - (sh[2] + 0.032)) / 0.058) ** 2) * sm(sh[2] - 0.04, sh[2] + 0.005, pos[:, 2])
        disp[:, 2] += lift * wx * wy * wz_lift
        disp[:, 0] += sx * out * wx * wy * wz_out
        if trim_deltoid > 0.0:
            wx_d = sm(sh_x + 0.018, sh_x + 0.068, side_x)
            wz_d = np.exp(-((pos[:, 2] - (sh[2] - 0.048)) / 0.075) ** 2) * sm(sh[2] - 0.16, sh[2] - 0.08, pos[:, 2]) * (1.0 - sm(sh[2] + 0.018, sh[2] + 0.055, pos[:, 2]))
            disp[:, 0] -= sx * trim_deltoid * wx_d * wy * wz_d

    mag = np.linalg.norm(disp, axis=1)
    if float(mag.max()) < 1e-5:
        return
    pos[:] = pos + disp
    vn = np.zeros_like(pos)
    tn, _ = tri_normals(gp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    blend = np.clip(mag / 0.003, 0.0, 1.0)[tri][..., None]
    new_n = gp["nrm"] * (1.0 - blend) + vn[tri] * blend
    gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
    print(f"[mpfb2_humans]   sculpted tailored shoulders on {gp['name']} (lift={lift*100:.1f}cm, out={out*100:.1f}cm, trim={trim_deltoid*100:.1f}cm)")


def _tailor_executive_suit(gp, joints, cfg):
    """
    Tailor toigo_male_suit_3 for authentic 1995 single-breasted executive drape:
      1. Remove the kyphotic rear upper-back shelf hunch in side profile.
      2. Relax the narrow bodysuit waist taper into a straight-cut jacket silhouette (arms untouched).
      3. Add subtle 3D sculpted lapel edge relief on the front chest (avoiding shirt V & pocket square).
    """
    if not cfg or "l_sh" not in joints or "r_sh" not in joints:
        return
    pos = gp["pos"]
    tri = gp["tri"]
    w = gp["w"]
    sh_z = 0.5 * (float(joints["l_sh"][1]) + float(joints["r_sh"][1]))
    arm_w = w[:, 3] + w[:, 4] + w[:, 5] + w[:, 6]
    is_torso = np.clip((0.18 - arm_w) / 0.14, 0.0, 1.0)
    disp = np.zeros_like(pos)

    def sm(e0, e1, x):
        t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 1. Flatten rear upper-back shelf hunch (Blender +Y is back).
    back_in = float(cfg.get("back_in", 0.0))
    if back_in > 0.0:
        wy = sm(0.030, 0.090, pos[:, 1])
        wx = 1.0 - sm(0.115, 0.215, np.abs(pos[:, 0]))
        wz = np.exp(-((pos[:, 2] - (sh_z - 0.055)) / 0.095) ** 2) * sm(sh_z - 0.25, sh_z - 0.14, pos[:, 2]) * (1.0 - sm(sh_z + 0.035, sh_z + 0.095, pos[:, 2]))
        disp[:, 1] -= back_in * wy * wx * wz * is_torso

    # 1b. Full upper-back & scapular flattening (flat upright 1995 tailored back from mid-back right up to collar).
    upper_back_flat = float(cfg.get("upper_back_flat", 0.0))
    if upper_back_flat > 0.0:
        wy_u = sm(0.015, 0.075, pos[:, 1])
        wx_u = 1.0 - sm(0.165, 0.245, np.abs(pos[:, 0]))
        # Smooth flat back line from lower-mid back (sh_z - 0.36) up across shoulder blades and into neck collar.
        wz_u = (sm(sh_z - 0.38, sh_z - 0.14, pos[:, 2])
                * (1.0 - sm(sh_z + 0.085, sh_z + 0.175, pos[:, 2])))
        # Include torso + inner rear-shoulder blend so the scapula-to-deltoid transition stays silky smooth.
        torso_scap = np.clip((0.55 - arm_w) / 0.35, 0.0, 1.0)
        disp[:, 1] -= upper_back_flat * wy_u * wx_u * wz_u * torso_scap

    # 1c. Natural gently sloping 1995 tailored shoulders (zero upward football-pad flare, slim outer deltoid cap).
    shoulder_slope = float(cfg.get("shoulder_slope", 0.0))
    deltoid_in = float(cfg.get("deltoid_in", 0.0))
    if shoulder_slope > 0.0 or deltoid_in > 0.0:
        for sx, sh_key in ((1.0, "l_sh"), (-1.0, "r_sh")):
            sh = np.array((joints[sh_key][0], -joints[sh_key][2], joints[sh_key][1]), np.float32)
            side_x = pos[:, 0] * sx
            sh_x = abs(float(sh[0]))
            wy_s = np.exp(-((pos[:, 1] - sh[1]) / 0.135) ** 2)
            if shoulder_slope > 0.0:
                # Gently slope outer shoulder seam downward from collar/trapezius (0.11 m) out to acromion cap.
                wx_sl = sm(0.110, sh_x + 0.045, side_x)
                wz_sl = sm(sh[2] - 0.045, sh[2] + 0.040, pos[:, 2]) * (1.0 - sm(sh[2] + 0.115, sh[2] + 0.170, pos[:, 2]))
                disp[:, 2] -= shoulder_slope * wx_sl * wy_s * wz_sl
            if deltoid_in > 0.0:
                # Pull outer upper-sleeve / deltoid cap inward to natural adult bideltoid proportions (~45-47 cm total).
                wx_di = sm(sh_x - 0.015, sh_x + 0.045, side_x)
                wz_di = sm(sh[2] - 0.170, sh[2] - 0.045, pos[:, 2]) * (1.0 - sm(sh[2] + 0.085, sh[2] + 0.145, pos[:, 2]))
                disp[:, 0] -= sx * deltoid_in * wx_di * wy_s * wz_di

    # 2. Relax narrow bodysuit waist taper outward on torso-only side panels.
    waist_out = float(cfg.get("waist_out", 0.0))
    if waist_out > 0.0:
        wz_w = np.exp(-((pos[:, 2] - (sh_z - 0.27)) / 0.115) ** 2) * sm(sh_z - 0.48, sh_z - 0.36, pos[:, 2]) * (1.0 - sm(sh_z - 0.14, sh_z - 0.04, pos[:, 2]))
        ax = np.abs(pos[:, 0])
        wx_w = sm(0.085, 0.155, ax)
        disp[:, 0] += np.sign(pos[:, 0]) * waist_out * wx_w * wz_w * is_torso
        # Slight rear lumbar relaxation so jacket hangs straight instead of hugging the lower back.
        wy_lb = sm(0.040, 0.105, pos[:, 1]) * (1.0 - sm(0.12, 0.20, ax))
        disp[:, 1] += (waist_out * 0.35) * wy_lb * wz_w * is_torso

    # 3. Real 3D notched lapel edge relief on the front chest (Blender -Y is front).
    lapel_relief = float(cfg.get("lapel_relief", 0.0))
    if lapel_relief > 0.0:
        z = pos[:, 2]
        z_bot = sh_z - 0.215
        z_top = sh_z + 0.048
        ax = np.abs(pos[:, 0])
        # Inner V-opening matches the white shirt edge; outer lapel edge steps cleanly outward ~6.2 cm.
        x_in = 0.014 + np.clip(z - z_bot, 0.0, 0.30) * 0.30
        notch = 0.011 * np.exp(-((z - (sh_z - 0.005)) / 0.016) ** 2)
        x_out = x_in + 0.062 - notch
        front_m = sm(-0.085, -0.145, pos[:, 1])
        z_m = sm(z_bot, z_bot + 0.025, z) * (1.0 - sm(z_top - 0.025, z_top, z))
        # Soft step up from inner roll, crisp bevel drop at outer lapel edge.
        in_m = sm(x_in + 0.004, x_in + 0.016, ax)
        out_m = 1.0 - sm(x_out - 0.010, x_out + 0.004, ax)
        # Keep the left-chest pocket square (x > 0.055, z around sh_z - 0.085) clean.
        ps_excl = 1.0 - (sm(0.050, 0.065, pos[:, 0]) * np.exp(-((z - (sh_z - 0.085)) / 0.028) ** 2))
        lap_w = front_m * z_m * in_m * out_m * ps_excl * is_torso
        disp[:, 1] -= lapel_relief * lap_w

    mag = np.linalg.norm(disp, axis=1)
    if float(mag.max()) < 1e-5:
        return
    pos[:] = pos + disp
    vn = np.zeros_like(pos)
    tn, _ = tri_normals(gp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    blend = np.clip(mag / 0.0022, 0.0, 1.0)[tri][..., None]
    new_n = gp["nrm"] * (1.0 - blend) + vn[tri] * blend
    gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
    print(f"[mpfb2_humans]   tailored executive suit on {gp['name']} (back_in={back_in*100:.1f}cm, waist_out={waist_out*100:.1f}cm, lapel={lapel_relief*1000:.1f}mm)")


def _adjust_cap(gp, cfg):
    """Raise and gently pitch a baseball cap so the brim sits naturally ~1.8 cm above the eyebrows."""
    if not cfg:
        return
    dz = float(cfg.get("dz", 0.0))
    pitch = math.radians(float(cfg.get("pitch_deg", 0.0)))
    scale_xy = float(cfg.get("scale_xy", 1.0))
    pos = gp["pos"]
    ctr = pos.mean(axis=0)
    # Pivot slightly behind the crown center so tilting upward raises the front brim cleanly without floating the back.
    pivot = np.array([ctr[0], ctr[1] + 0.025, ctr[2] - 0.010], np.float32)
    rel = pos - pivot[None, :]
    rel[:, 0] *= scale_xy
    rel[:, 1] *= scale_xy
    if abs(pitch) > 1e-6:
        # Positive pitch lifts front (-Y) upward (+Z): rotate around +X by -pitch.
        c, s = math.cos(-pitch), math.sin(-pitch)
        y_new = rel[:, 1] * c - rel[:, 2] * s
        z_new = rel[:, 1] * s + rel[:, 2] * c
        rel[:, 1] = y_new
        rel[:, 2] = z_new
        nrm = gp["nrm"]
        ny = nrm[..., 1] * c - nrm[..., 2] * s
        nz = nrm[..., 1] * s + nrm[..., 2] * c
        gp["nrm"][..., 1] = ny
        gp["nrm"][..., 2] = nz
    pos[:] = pivot[None, :] + rel
    pos[:, 2] += dz
    print(f"[mpfb2_humans]   adjusted cap on {gp['name']} (dz=+{dz*100:.2f}cm, pitch={cfg.get('pitch_deg', 0.0):.1f}deg)")


def _smooth_deltoid_sleeve(gp, joints, cfg):
    """Smooth angular outer-deltoid sleeve-cap steps and trim excess shoulder puff on work shirts/sweaters."""
    if not cfg or "l_sh" not in joints or "r_sh" not in joints:
        return
    iters = int(cfg.get("iters", 4))
    trim = float(cfg.get("trim", 0.0))
    step_alpha = float(cfg.get("alpha", 0.42))
    pos = gp["pos"]
    tri = gp["tri"]

    def sm(e0, e1, x):
        t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    mask = np.zeros(len(pos), np.float32)
    trim_disp = np.zeros_like(pos)
    for sx, sh_key in ((1.0, "l_sh"), (-1.0, "r_sh")):
        sh = np.array((joints[sh_key][0], -joints[sh_key][2], joints[sh_key][1]), np.float32)
        side_x = pos[:, 0] * sx
        sh_x = abs(float(sh[0]))
        wx = sm(sh_x - 0.028, sh_x + 0.028, side_x)
        wz = sm(sh[2] - 0.145, sh[2] - 0.065, pos[:, 2]) * (1.0 - sm(sh[2] + 0.045, sh[2] + 0.105, pos[:, 2]))
        w_s = wx * wz
        mask = np.maximum(mask, w_s)
        if trim > 0.0:
            trim_disp[:, 0] -= sx * trim * sm(sh_x + 0.010, sh_x + 0.068, side_x) * wz
            # Gently relax upward shoulder-cap puff alongside lateral trim.
            trim_disp[:, 2] -= (trim * 0.45) * sm(sh_x - 0.005, sh_x + 0.055, side_x) * sm(sh[2] - 0.02, sh[2] + 0.045, pos[:, 2]) * (1.0 - sm(sh[2] + 0.08, sh[2] + 0.13, pos[:, 2]))

    if not np.any(mask > 0.02):
        return
    orig = pos.copy()
    for _ in range(iters):
        acc = np.zeros_like(pos)
        cnt = np.zeros(len(pos), np.float32)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(acc, tri[:, a], pos[tri[:, b]])
            np.add.at(acc, tri[:, b], pos[tri[:, a]])
            np.add.at(cnt, tri[:, a], 1.0)
            np.add.at(cnt, tri[:, b], 1.0)
        avg = acc / np.maximum(cnt[:, None], 1.0)
        alpha = (step_alpha * mask)[:, None]
        pos[:] = pos * (1.0 - alpha) + avg * alpha
    if trim > 0.0:
        pos[:] = pos + trim_disp
    mag = np.linalg.norm(pos - orig, axis=1)
    vn = np.zeros_like(pos)
    tn, _ = tri_normals(gp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    blend = np.clip(mag / 0.0025, 0.0, 1.0)[tri][..., None]
    new_n = gp["nrm"] * (1.0 - blend) + vn[tri] * blend
    gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
    print(f"[mpfb2_humans]   smoothed deltoid sleeve on {gp['name']} (iters={iters}, trim={trim*100:.1f}cm)")


def _soften_upper_eyelids(bodyp, eyep, drop_m):
    """
    Gently lower upper-eyelid drape along the eyeball surface by drop_m meters so upper sclera
    above the iris is naturally framed (calms wide-eyed stares without moving the lower lid).
    Runs before assemble() so human_hair.py's _eye_opening() places eyelashes cleanly on the new lid.
    """
    if not drop_m or drop_m <= 0.0:
        return
    epos = eyep["pos"][np.unique(eyep["tri"])]
    if len(epos) < 16:
        return
    mx = float(np.median(epos[:, 0]))
    pos = bodyp["pos"]
    tri = bodyp["tri"]
    orig = pos.copy()
    for mask_e in (epos[:, 0] > mx, epos[:, 0] <= mx):
        ev = epos[mask_e]
        if len(ev) < 8:
            continue
        ec = 0.5 * (ev.min(axis=0) + ev.max(axis=0))
        er = float(np.clip(0.25 * ((ev[:, 0].max() - ev[:, 0].min()) + (ev[:, 2].max() - ev[:, 2].min())), 0.009, 0.015))
        dx = pos[:, 0] - ec[0]
        dy = pos[:, 1] - ec[1]
        dz = pos[:, 2] - ec[2]
        # Only upper-eyelid skin right in front of the eyeball (Blender -Y is front).
        wx = np.clip(1.0 - (np.abs(dx) / (1.40 * er)) ** 2, 0.0, 1.0)
        wy = np.clip((-dy - 0.0015) / 0.006, 0.0, 1.0) * np.clip((0.022 + dy) / 0.006, 0.0, 1.0)
        # Peak at upper lid margin (dz ~ +0.0025..+0.0065), taper smoothly to 0 at brow (+0.0155) and below center (0.0).
        wz_lo = np.clip((dz - 0.0005) / 0.0025, 0.0, 1.0)
        wz_hi = np.clip((0.0155 - dz) / 0.0095, 0.0, 1.0)
        w_lid = (wx * wx) * wy * (wz_lo * wz_lo * (3.0 - 2.0 * wz_lo)) * (wz_hi * wz_hi * (3.0 - 2.0 * wz_hi))
        hit = w_lid > 0.01
        if not np.any(hit):
            continue
        orig_dist = np.linalg.norm(pos[hit] - ec[None, :], axis=1)
        pos[hit, 2] -= drop_m * w_lid[hit]
        # Keep lowered lid vertices at least at their original distance from the eyeball center (never clip into cornea or bulge inner folds!).
        rel = pos[hit] - ec[None, :]
        dist = np.linalg.norm(rel, axis=1)
        min_r = np.minimum(orig_dist, er + 0.0008)
        too_in = dist < min_r
        if np.any(too_in):
            hi_idx = np.nonzero(hit)[0][too_in]
            r_dir = rel[too_in] / np.maximum(dist[too_in, None], 1e-6)
            pos[hi_idx] = ec[None, :] + r_dir * min_r[too_in, None]
    mag = np.linalg.norm(pos - orig, axis=1)
    if float(mag.max()) > 1e-5:
        vn = np.zeros_like(pos)
        tn, _ = tri_normals(bodyp)
        for j in range(3):
            np.add.at(vn, tri[:, j], tn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        blend = np.clip(mag / 0.0012, 0.0, 1.0)[tri][..., None]
        new_n = bodyp["nrm"] * (1.0 - blend) + vn[tri] * blend
        bodyp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
        print(f"[mpfb2_humans]   softened upper eyelids (drop={drop_m*1000:.2f}mm, max_disp={float(mag.max())*1000:.2f}mm)")


def _loosen_work_overalls(gp, joints, cfg, rig_bones=None):
    """
    Relax vacuum-tight denim overalls (male_worksuit01) around the hips, glutes, crotch, thighs,
    knees, and calves into genuine loose straight-leg Carhartt work denim: bridge the inter-gluteal
    cleft smoothly across X, ease rear glutes and front crotch cling, drape straight down over the
    boot shaft, and keep inner legs strictly clear for stride cycles.
    """
    if not cfg:
        return
    pos = gp["pos"]
    tri = gp["tri"]
    orig = pos.copy()
    hip_z = float(cfg.get("hip_z", 0.96))
    thigh_out = float(cfg.get("thigh_out", 0.028))
    crotch_drop = float(cfg.get("crotch_drop", 0.026))
    calf_out = float(cfg.get("calf_out", 0.018))
    glute_out = float(cfg.get("glute_out", 0.022))

    def sm(e0, e1, x):
        t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # Vertical envelopes: clean handoff at the knee so thigh ease and straight-leg calf ease never double-stack into ballooned calves.
    wz = sm(0.44, 0.62, pos[:, 2]) * (1.0 - sm(hip_z + 0.07, hip_z + 0.24, pos[:, 2]))
    wz_calf = sm(0.06, 0.14, pos[:, 2]) * (1.0 - sm(0.46, 0.62, pos[:, 2]))
    z_bins = np.linspace(0.06, hip_z + 0.16, 20)
    disp = np.zeros_like(pos)
    for bi in range(len(z_bins) - 1):
        z0, z1 = z_bins[bi], z_bins[bi + 1]
        in_z = (pos[:, 2] >= z0) & (pos[:, 2] < z1)
        if not np.any(in_z):
            continue
        if z0 < hip_z - 0.06:
            # Separate left (+X) and right (-X) pant legs cleanly with a relaxed straight-leg Carhartt taper over the boot.
            for sx in (1.0, -1.0):
                m = in_z & ((pos[:, 0] * sx) > 0.004)
                if int(m.sum()) < 8:
                    continue
                p_sub = pos[m]
                cx = float(np.median(p_sub[:, 0]))
                cy = float(np.median(p_sub[:, 1]))
                dx = p_sub[:, 0] - cx
                dy = p_sub[:, 1] - cy
                rad = np.maximum(np.hypot(dx, dy), 1e-5)
                ux, uy = dx / rad, dy / rad
                # Generous outer/front/rear looseness; restrained strictly on medial inseam so legs never touch during stride.
                is_outer = sm(-0.35, 0.40, ux * sx)
                is_rear = sm(-0.15, 0.50, uy)
                in_keep = 0.28 + 0.72 * is_outer
                amp = thigh_out * in_keep * wz[m]
                if calf_out > 0.0:
                    # Gentle straight-leg calf drape over boot shaft (fills pinched ankle valleys without ballooning wider than thigh).
                    straight_floor = np.maximum(0.0, 0.084 - rad) * 0.38 * (0.45 + 0.55 * is_outer)
                    amp = amp + (calf_out * (0.58 + 0.42 * is_rear) * in_keep + straight_floor) * wz_calf[m]
                disp[m, 0] += ux * amp
                disp[m, 1] += uy * (amp * 0.94)
        else:
            # Pelvis / hips / waist denim band: expand radially around torso midline for relaxed heavy work-denim drape.
            p_sub = pos[in_z]
            cx = float(np.median(p_sub[:, 0]))
            cy = float(np.median(p_sub[:, 1]))
            dx = p_sub[:, 0] - cx
            dy = p_sub[:, 1] - cy
            rad = np.maximum(np.hypot(dx, dy), 1e-5)
            amp = (thigh_out * 0.90) * wz[in_z]
            disp[in_z, 0] += (dx / rad) * amp
            disp[in_z, 1] += (dy / rad) * (amp * 0.95)

    # Relax the tight crotch/gluteal inseam contour downward and ease rear seat cleanly outward.
    crotch_w = (1.0 - sm(0.025, 0.105, np.abs(pos[:, 0]))) * np.exp(-((pos[:, 2] - (hip_z - 0.11)) / 0.095) ** 2)
    disp[:, 2] -= crotch_drop * crotch_w
    if glute_out > 0.0:
        glute_w = sm(0.010, 0.060, pos[:, 1]) * sm(hip_z - 0.34, hip_z - 0.18, pos[:, 2]) * (1.0 - sm(hip_z + 0.03, hip_z + 0.16, pos[:, 2]))
        disp[:, 1] += glute_out * glute_w

    # Bridge the inter-gluteal cleft cleanly across X all the way down through the lower seat/upper rear thigh
    # (z = hip_z - 0.30 .. hip_z + 0.08, strictly rear y > 0.035) so denim hangs flat like heavy Carhartt bib overalls.
    if cfg.get("bridge_cleft", True):
        cleft_bins = np.linspace(hip_z - 0.30, hip_z + 0.08, 16)
        for bi in range(len(cleft_bins) - 1):
            z0, z1 = cleft_bins[bi], cleft_bins[bi + 1]
            zm = 0.5 * (z0 + z1)
            wz_c = float(sm(hip_z - 0.30, hip_z - 0.21, zm) * (1.0 - sm(hip_z + 0.00, hip_z + 0.08, zm)))
            if wz_c <= 0.01:
                continue
            in_b = (pos[:, 2] >= z0) & (pos[:, 2] < z1)
            # Rear inter-gluteal cleft bridge (+Y is rear in Blender); restrict strictly to rear surface (y > 0.035).
            cheeks = in_b & (pos[:, 1] > 0.045) & (np.abs(pos[:, 0]) >= 0.055) & (np.abs(pos[:, 0]) <= 0.150)
            cleft = in_b & (pos[:, 1] > 0.035) & (np.abs(pos[:, 0]) < 0.115)
            if int(cheeks.sum()) >= 6 and np.any(cleft):
                y_cheek = float(np.percentile((pos[cheeks, 1] + disp[cheeks, 1]), 88))
                ax_c = np.abs(pos[cleft, 0])
                wx_c = 1.0 - sm(0.035, 0.115, ax_c)
                # Natural flat-arched denim bridge across the seat (~99% of cheek rear plane), capped cleanly <= 52 mm.
                y_target = y_cheek * (0.992 - 0.012 * (ax_c / 0.115) ** 2)
                cur_y = pos[cleft, 1] + disp[cleft, 1]
                push_y = np.minimum(np.maximum(0.0, y_target - cur_y), 0.052) * wx_c * wz_c
                disp[cleft, 1] += push_y
            # Gentle front crotch crease bridge (-Y is front in Blender) so front denim fly hangs flat during stride.
            f_sides = in_b & (pos[:, 1] < -0.050) & (np.abs(pos[:, 0]) >= 0.045) & (np.abs(pos[:, 0]) <= 0.130)
            f_mid = in_b & (pos[:, 1] < -0.045) & (np.abs(pos[:, 0]) < 0.085)
            if int(f_sides.sum()) >= 6 and np.any(f_mid):
                y_front = float(np.percentile((pos[f_sides, 1] + disp[f_sides, 1]), 14))
                ax_f = np.abs(pos[f_mid, 0])
                wx_f = 1.0 - sm(0.025, 0.085, ax_f)
                cur_yf = pos[f_mid, 1] + disp[f_mid, 1]
                push_yf = np.minimum(np.maximum(0.0, cur_yf - (y_front * 0.96)), 0.028) * wx_f * wz_c * 0.72
                disp[f_mid, 1] -= push_yf

    # Smooth displacement gently across neighboring vertices so bin transitions and bridged seat curves are silky smooth.
    for _ in range(4):
        acc = np.zeros_like(disp)
        cnt = np.zeros(len(disp), np.float32)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(acc, tri[:, a], disp[tri[:, b]])
            np.add.at(acc, tri[:, b], disp[tri[:, a]])
            np.add.at(cnt, tri[:, a], 1.0)
            np.add.at(cnt, tri[:, b], 1.0)
        avg = acc / np.maximum(cnt[:, None], 1.0)
        disp = disp * 0.54 + avg * 0.46

    pos[:] = pos + disp
    # Clamp inner-thigh & inner-calf vertices below crotch so left & right pant legs always keep >= 12 mm total separation.
    below_crotch = pos[:, 2] < (hip_z - 0.14)
    left_in = below_crotch & (orig[:, 0] > 0.005) & (pos[:, 0] < 0.007)
    right_in = below_crotch & (orig[:, 0] < -0.005) & (pos[:, 0] > -0.007)
    pos[left_in, 0] = 0.007
    pos[right_in, 0] = -0.007

    # Align lower-calf/ankle pant weights (z = 0.12..0.30) with the boot shaft (lowerleg02) so stride ankle flexion
    # never pinches rear-calf denim against the upper boot collar.
    if rig_bones is not None and "order" in rig_bones and "mw" in gp:
        order = rig_bones["order"]
        mw = gp["mw"]
        for sx, sd in ((1.0, "L"), (-1.0, "R")):
            foot_nm, shin_nm = f"foot.{sd}", f"lowerleg02.{sd}"
            if foot_nm in order and shin_nm in order:
                fc, sc = order.index(foot_nm), order.index(shin_nm)
                ankle_m = ((pos[:, 0] * sx) > 0.01) & (pos[:, 2] >= 0.12) & (pos[:, 2] <= 0.30) & (mw[:, fc] > 0.01)
                if np.any(ankle_m):
                    # Fade foot transfer from 0% at z=0.12 up to 100% by z=0.19 (matching shoes03 boot top shaft).
                    tf = sm(0.12, 0.19, pos[ankle_m, 2])
                    move = mw[ankle_m, fc] * tf
                    mw[ankle_m, fc] -= move
                    mw[ankle_m, sc] += move

    mag = np.linalg.norm(pos - orig, axis=1)
    if float(mag.max()) > 1e-5:
        vn = np.zeros_like(pos)
        tn, _ = tri_normals(gp)
        for j in range(3):
            np.add.at(vn, tri[:, j], tn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        blend = np.clip(mag / 0.0025, 0.0, 1.0)[tri][..., None]
        new_n = gp["nrm"] * (1.0 - blend) + vn[tri] * blend
        gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
        print(f"[mpfb2_humans]   loosened work overalls on {gp['name']} (max_disp={float(mag.max())*1000:.1f}mm)")


def _flare_polo_hem(gp, gparts, bodyp, rig_bones=None):
    """
    Flare the lower front/side hem of a shop polo (namuhekam_male_polo_shirt) cleanly outward over the
    trouser waistband, synchronize lower-hem weights to spine05 (removing upperleg01 pull during stance),
    and tuck hidden underlying trouser waistband & waist skin inward so zero belly or belt slits ever poke through.
    """
    pos = gp["pos"]
    tri = gp["tri"]
    orig = pos.copy()
    z_min = float(pos[:, 2].min())
    z_band_hi = z_min + 0.16

    def sm(e0, e1, x):
        t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    cx = float(np.median(pos[:, 0]))
    cy = float(np.median(pos[:, 1]))
    dx = pos[:, 0] - cx
    dy = pos[:, 1] - cy
    rad = np.maximum(np.hypot(dx, dy), 1e-5)
    # Peak smooth radial flare right along the lower hem (z_min .. z_min + 16 cm), strongest across front/sides.
    wz_hem = 1.0 - sm(z_min + 0.025, z_band_hi, pos[:, 2])
    front_boost = 0.72 + 0.48 * sm(0.02, -0.06, dy)
    flare = 0.0155 * wz_hem * front_boost
    pos[:, 0] += (dx / rad) * flare
    pos[:, 1] += (dy / rad) * flare
    # Gently drop front-center hem by 9 mm so it drapes cleanly over the trouser waistband with zero gap.
    front_drop = 0.009 * (1.0 - sm(z_min + 0.015, z_min + 0.095, pos[:, 2])) * sm(0.02, -0.06, dy)
    pos[:, 2] -= front_drop

    # Transfer upperleg/pelvis bone weights on the lower polo hem into spine05 so contrapposto leg angles
    # never pull the polo hem backward into the trouser waistband during breathing or smoking poses.
    if rig_bones is not None and "order" in rig_bones and "mw" in gp:
        order = rig_bones["order"]
        mw = gp["mw"]
        sp5 = order.index("spine05") if "spine05" in order else (order.index("spine04") if "spine04" in order else None)
        leg_cols = [i for i, nm in enumerate(order) if nm.startswith(("upperleg", "pelvis"))]
        if sp5 is not None and leg_cols:
            hem_m = pos[:, 2] < (z_min + 0.15)
            if np.any(hem_m):
                l_sum = mw[hem_m][:, leg_cols].sum(axis=1)
                hit = l_sum > 1e-4
                if np.any(hit):
                    hv = np.nonzero(hem_m)[0][hit]
                    mw[np.ix_(hv, leg_cols)] = 0.0
                    mw[hv, sp5] += l_sum[hit]
                    mw[hv] /= np.maximum(mw[hv].sum(axis=1, keepdims=True), 1e-6)
        # Keep game 7-bone weights on the lower hem synchronized to torso (col 1) / root (col 0).
        if "w" in gp:
            hem_m = pos[:, 2] < (z_min + 0.15)
            gp["w"][hem_m, 0] = np.maximum(gp["w"][hem_m, 0], 0.35)
            gp["w"][hem_m] /= np.maximum(gp["w"][hem_m].sum(axis=1, keepdims=True), 1e-6)

    # Recompute smooth normals on the flared lower hem.
    mag = np.linalg.norm(pos - orig, axis=1)
    if float(mag.max()) > 1e-5:
        vn = np.zeros_like(pos)
        tn, _ = tri_normals(gp)
        for j in range(3):
            np.add.at(vn, tri[:, j], tn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        blend = np.clip(mag / 0.0025, 0.0, 1.0)[tri][..., None]
        new_n = gp["nrm"] * (1.0 - blend) + vn[tri] * blend
        gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)

    # Tuck the hidden upper trouser waistband (covered beneath the polo hem) cleanly inward and sync its weights to spine05.
    for other in gparts:
        if other is gp or other.get("kind") != "cloth":
            continue
        op = other["pos"]
        in_waist = (op[:, 2] >= z_min - 0.015) & (op[:, 2] <= z_min + 0.18)
        if not np.any(in_waist):
            continue
        odx = op[:, 0] - cx
        ody = op[:, 1] - cy
        orad = np.maximum(np.hypot(odx, ody), 1e-5)
        # Smooth inward tuck peaking strictly above the polo hem edge (z_min + 0.015 .. z_min + 0.18) so exposed thighs stay untouched.
        wt = sm(z_min - 0.012, z_min + 0.022, op[:, 2]) * (1.0 - sm(z_min + 0.14, z_min + 0.20, op[:, 2]))
        tuck = 0.0135 * wt
        op[:, 0] -= (odx / orad) * tuck
        op[:, 1] -= (ody / orad) * tuck
        if rig_bones is not None and "order" in rig_bones and "mw" in other:
            order = rig_bones["order"]
            omw = other["mw"]
            sp5 = order.index("spine05") if "spine05" in order else None
            leg_cols = [i for i, nm in enumerate(order) if nm.startswith(("upperleg", "pelvis"))]
            if sp5 is not None and leg_cols:
                hi_w = op[:, 2] >= (z_min + 0.015)
                if np.any(hi_w):
                    ls = omw[hi_w][:, leg_cols].sum(axis=1)
                    hit = ls > 1e-4
                    if np.any(hit):
                        hv = np.nonzero(hi_w)[0][hit]
                        # Blend 75% of hidden upper waistband leg weights into spine05 to move in lockstep with the polo hem.
                        move = omw[np.ix_(hv, leg_cols)] * 0.75
                        omw[np.ix_(hv, leg_cols)] -= move
                        omw[hv, sp5] += move.sum(axis=1)
                        omw[hv] /= np.maximum(omw[hv].sum(axis=1, keepdims=True), 1e-6)

    # Tuck hidden torso waist skin beneath the polo hem inward so skin can never peek out under any stance.
    if bodyp is not None and len(bodyp["pos"]):
        bp = bodyp["pos"]
        sk_waist = (bp[:, 2] >= z_min - 0.02) & (bp[:, 2] <= z_min + 0.18) & (np.abs(bp[:, 0] - cx) < 0.19)
        if np.any(sk_waist):
            sdx = bp[sk_waist, 0] - cx
            sdy = bp[sk_waist, 1] - cy
            srad = np.maximum(np.hypot(sdx, sdy), 1e-5)
            bp[sk_waist, 0] -= (sdx / srad) * 0.014
            bp[sk_waist, 1] -= (sdy / srad) * 0.014
    print(f"[mpfb2_humans]   flared polo hem & tucked waistband/waist skin on {gp['name']} (max_disp={float(mag.max())*1000:.1f}mm)")


def _inflate_jacket_sleeves(gp, joints, cfg, rig_bones=None):
    """
    Add smooth radial clearance around outer-jacket deltoid shoulders and forearm cuffs (e.g. male_casualsuit05)
    and transfer stray wrist/hand bone weights on the sleeve cuffs cleanly onto lowerarm02 so deep seated arm
    bends and pronation never fold/clip inner shirt or skin polygons through the outer jacket.
    """
    if not cfg:
        return
    pos = gp["pos"]
    tri = gp["tri"]
    orig = pos.copy()
    deltoid_out = float(cfg.get("deltoid_out", 0.0055))
    forearm_out = float(cfg.get("forearm_out", 0.0050))

    # Compute smooth vertex normals for outward-only inflation.
    vn = np.zeros_like(pos)
    tn, _ = tri_normals(gp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)

    # Identify outer jacket component (spans wide arm X > 0.30) so inner shirt/pants are never inflated outward.
    labels = visible_components(gp, gp["keep"])
    outer_v = np.zeros(len(pos), bool)
    for cid in np.unique(labels):
        if cid < 0:
            continue
        cverts = np.unique(tri[labels == cid])
        if float(np.abs(pos[cverts, 0]).max()) > 0.30:
            outer_v[cverts] = True

    def sm(e0, e1, x):
        t = np.clip((x - e0) / np.maximum(e1 - e0, 1e-6), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    boost = np.zeros(len(pos), np.float32)
    for sx, sh_k, el_k, wr_k, sd in ((1.0, "l_sh", "l_el", "l_wr", "L"), (-1.0, "r_sh", "r_el", "r_wr", "R")):
        if not all(k in joints for k in (sh_k, el_k, wr_k)):
            continue
        sh_b = np.array((joints[sh_k][0], -joints[sh_k][2], joints[sh_k][1]), np.float32)
        el_b = np.array((joints[el_k][0], -joints[el_k][2], joints[el_k][1]), np.float32)
        wr_b = np.array((joints[wr_k][0], -joints[wr_k][2], joints[wr_k][1]), np.float32)
        on_side = outer_v & ((pos[:, 0] * sx) > 0.11)
        # Deltoid / shoulder cap zone (top & outer shoulder around upperarm01 joint).
        d_sh = np.linalg.norm(pos - sh_b[None, :], axis=1)
        w_sh = np.where(on_side, (1.0 - sm(0.06, 0.17, d_sh)) * sm(sh_b[2] - 0.10, sh_b[2] - 0.01, pos[:, 2]), 0.0)
        boost = np.maximum(boost, deltoid_out * w_sh.astype(np.float32))
        # Forearm & cuff tube (distance along elbow -> wrist segment).
        fa_axis = wr_b - el_b
        fa_len = max(float(np.linalg.norm(fa_axis)), 1e-5)
        fa_u = fa_axis / fa_len
        t_fa = np.clip(((pos - el_b[None, :]) @ fa_u) / fa_len, 0.0, 1.0)
        closest_fa = el_b[None, :] + (t_fa * fa_len)[:, None] * fa_u[None, :]
        rad_fa = np.linalg.norm(pos - closest_fa, axis=1)
        w_fa = np.where(on_side & (rad_fa < 0.095), sm(0.05, 0.35, t_fa) * (1.0 - sm(0.065, 0.095, rad_fa)), 0.0)
        boost = np.maximum(boost, forearm_out * w_fa.astype(np.float32))

        # Keep sleeve cuff vertices cleanly bound to lowerarm02 (never split onto wrist/hand bones).
        if rig_bones is not None and "order" in rig_bones and "mw" in gp:
            order = rig_bones["order"]
            mw = gp["mw"]
            fore_nm = f"lowerarm02.{sd}" if f"lowerarm02.{sd}" in order else f"lowerarm01.{sd}"
            hand_cols = [i for i, nm in enumerate(order) if nm.endswith("." + sd) and nm.startswith(("wrist", "metacarpal", "finger"))]
            if fore_nm in order and hand_cols:
                fc = order.index(fore_nm)
                cuff_v = np.nonzero(on_side & (np.linalg.norm(pos - wr_b[None, :], axis=1) < 0.11))[0]
                if len(cuff_v):
                    hsum = mw[cuff_v][:, hand_cols].sum(axis=1)
                    hit = hsum > 1e-4
                    if np.any(hit):
                        hv = cuff_v[hit]
                        mw[np.ix_(hv, hand_cols)] = 0.0
                        mw[hv, fc] += hsum[hit]
                        mw[hv] /= np.maximum(mw[hv].sum(axis=1, keepdims=True), 1e-6)

    pos[:] = pos + vn * boost[:, None]
    mag = np.linalg.norm(pos - orig, axis=1)
    if float(mag.max()) > 1e-5:
        vn2 = np.zeros_like(pos)
        tn2, _ = tri_normals(gp)
        for j in range(3):
            np.add.at(vn2, tri[:, j], tn2)
        vn2 /= np.maximum(np.linalg.norm(vn2, axis=1, keepdims=True), 1e-9)
        blend = np.clip(mag / 0.0025, 0.0, 1.0)[tri][..., None]
        new_n = gp["nrm"] * (1.0 - blend) + vn2[tri] * blend
        gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
        print(f"[mpfb2_humans]   inflated jacket shoulders/sleeves on {gp['name']} (max_disp={float(mag.max())*1000:.1f}mm)")


def _close_rear_collar_gap(gp, joints, body_bvh=None):
    """
    Snug the rear neckline/collar of namuhekam_male_polo_shirt flush around the back of the neck
    while preserving positive BVH clearance over upper-back skin and smoothing out any vertex pucker.
    """
    if "neck" not in joints:
        return
    nk = np.array((joints["neck"][0], -joints["neck"][2], joints["neck"][1]), np.float32)
    pos = gp["pos"]
    tri = gp["tri"]
    z_lo = float(nk[2]) - 0.105
    z_hi = float(nk[2]) - 0.040
    # Smooth cosine bell centered on the rear spine (|x| < 0.095, y > 0.015).
    ax = np.abs(pos[:, 0] - nk[0])
    wx = np.where(ax < 0.095, np.cos(0.5 * math.pi * ax / 0.095) ** 2, 0.0).astype(np.float32)
    t_z = np.clip((pos[:, 2] - z_lo) / max(z_hi - z_lo, 1e-4), 0.0, 1.0)
    wz = t_z * t_z * (3.0 - 2.0 * t_z)
    t_y = np.clip((pos[:, 1] - (nk[1] + 0.012)) / 0.032, 0.0, 1.0)
    wy = t_y * t_y * (3.0 - 2.0 * t_y)
    w_all = wx * wz * wy
    if not np.any(w_all > 0.01):
        return
    pos[:, 2] += 0.014 * w_all
    pos[:, 1] -= 0.0035 * w_all
    # Smooth the upper-back collar/scapula zone so no vertex pinch or crease dot forms on Hector's back.
    back_sm = np.where(ax < 0.14, np.cos(0.5 * math.pi * ax / 0.14) ** 2, 0.0).astype(np.float32) * wy * np.clip((pos[:, 2] - (z_lo - 0.08)) / 0.08, 0.0, 1.0)
    for _ in range(3):
        acc = np.zeros_like(pos)
        cnt = np.zeros(len(pos), np.float32)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(acc, tri[:, a], pos[tri[:, b]])
            np.add.at(acc, tri[:, b], pos[tri[:, a]])
            np.add.at(cnt, tri[:, a], 1.0)
            np.add.at(cnt, tri[:, b], 1.0)
        avg = acc / np.maximum(cnt[:, None], 1.0)
        alpha = (0.38 * back_sm)[:, None]
        pos[:] = pos * (1.0 - alpha) + avg * alpha
    # Enforce guaranteed >= 4.5 mm positive clearance over upper-back skin so skin never pokes through the polo.
    if body_bvh is not None:
        for vi in np.nonzero(back_sm > 0.02)[0]:
            p_v = pos[vi]
            loc, nrm, _idx, dist = body_bvh.find_nearest(Vector(p_v))
            if loc is not None and dist < 0.025:
                sd = float((Vector(p_v) - loc).dot(nrm))
                if sd < 0.0048:
                    pos[vi] = np.array(loc + nrm * 0.0048, np.float32)
    vn = np.zeros_like(pos)
    tn, _ = tri_normals(gp)
    for j in range(3):
        np.add.at(vn, tri[:, j], tn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    blend = np.clip(np.maximum(w_all * 2.0, back_sm), 0.0, 1.0)[tri][..., None]
    new_n = gp["nrm"] * (1.0 - blend) + vn[tri] * blend
    gp["nrm"] = new_n / np.maximum(np.linalg.norm(new_n, axis=-1, keepdims=True), 1e-9)
    print(f"[mpfb2_humans]   snugged & smoothed rear polo collar on {gp['name']}")


def _lift_bob_tip_normals(hair_obj, head_obj):
    """
    Prevent downward-pointing normals on lower jawline bob cards from falling into black shadow against
    bright walls: gently lift lower-bob custom normals toward horizontal so overhead light illuminates the tips.
    """
    me = hair_obj.data
    hme = head_obj.data
    zs = [v.co.z for v in hme.vertices]
    z_eye_approx = min(zs) + 0.56 * (max(zs) - min(zs))
    nl = len(me.loops)
    nrms = np.empty(nl * 3, np.float32)
    me.corner_normals.foreach_get("vector", nrms)
    nrms = nrms.reshape(nl, 3)
    vidx = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vidx)
    vco = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", vco)
    vco = vco.reshape(-1, 3)
    lco = vco[vidx]
    low = (lco[:, 2] < z_eye_approx) & (np.abs(lco[:, 0]) > 0.032) & (nrms[:, 2] < 0.08)
    if np.any(low):
        # Lift downward normals smoothly to slightly upward (+0.12) while keeping horizontal outward direction.
        nrms[low, 2] = np.maximum(nrms[low, 2], 0.10)
        ln = np.linalg.norm(nrms[low], axis=1, keepdims=True)
        nrms[low] /= np.maximum(ln, 1e-6)
        me.normals_split_custom_set([tuple(x) for x in nrms])
        me.update()
        print(f"[mpfb2_humans]   lifted {int(low.sum())} lower-jawline bob tip normals on {hair_obj.name}")


def _enforce_hair_skull_clearance(hair_obj, head_obj, min_clearance=0.0026, clear_ears=False):
    """
    Push any scalp, temple, sideburn, above-ear, or nape hair vertex that dips inside the skull
    outward so temple/forehead skin never pokes through hair cards as scalloped tiger-stripe blotches,
    while leaving front brows, lashes, and facial hair undisturbed. When clear_ears=True (short cuts),
    also delete any stray hair polygons draped over the outer ear pinna so ears never turn black.
    """
    hme = head_obj.data
    skin_mats = {i for i, m in enumerate(hme.materials) if m and "face" in m.name.lower()}
    verts = [v.co.copy() for v in hme.vertices]
    polys = [tuple(p.vertices) for p in hme.polygons if (not skin_mats or p.material_index in skin_mats)]
    if not polys:
        return
    bvh = BVHTree.FromPolygons(verts, polys)
    xs = [v.x for v in verts]
    ys = [v.y for v in verts]
    zs = [v.z for v in verts]
    cx = 0.5 * (min(xs) + max(xs))
    z_min, z_max = min(zs), max(zs)
    z_brow = z_min + 0.60 * (z_max - z_min)
    z_side_min = z_min + 0.28 * (z_max - z_min)
    # In Blender space, face looks along -Y; back of head is +Y. Keep front brows/lashes/beard untouched.
    y_front_face = min(ys) + 0.34 * (max(ys) - min(ys))

    # Locate anatomical left/right ear pinna centers from head geometry lateral extrema for ear clearance.
    ear_centers = []
    if clear_ears:
        v_np = np.array([(v.x, v.y, v.z) for v in verts], np.float64)
        z_e_lo, z_e_hi = z_min + 0.25 * (z_max - z_min), z_min + 0.68 * (z_max - z_min)
        for sgn in (1.0, -1.0):
            side_m = (v_np[:, 2] >= z_e_lo) & (v_np[:, 2] <= z_e_hi) & ((v_np[:, 0] - cx) * sgn > 0.04)
            if np.any(side_m):
                sv = v_np[side_m]
                lat_vals = (sv[:, 0] - cx) * sgn
                top_lat = sv[lat_vals >= np.percentile(lat_vals, 96)]
                ear_centers.append((sgn, float(top_lat[:, 0].mean()), float(top_lat[:, 1].mean()), float(top_lat[:, 2].mean()), float(lat_vals.max())))

    def _on_ear(co, pad=1.0):
        for sgn, ex, ey, ez, lat_max in ear_centers:
            lat = (co.x - cx) * sgn
            if lat < 0.72 * lat_max:
                continue
            df = co.y - ey
            dz = co.z - ez
            rf = (0.027 if df < 0 else 0.030) * pad
            rz = (0.035 if dz > 0 else 0.038) * pad
            if (df / rf) ** 2 + (dz / rz) ** 2 < 1.0:
                return True
        return False

    # Strip any stray short-hair polygons overlapping the outer ear pinna before clearance pushing,
    # preserving custom hair dome normals on every surviving vertex.
    if clear_ears and ear_centers:
        import bmesh
        me_h = hair_obj.data
        nl_h = len(me_h.loops)
        cn_buf = np.empty(nl_h * 3, np.float32)
        me_h.corner_normals.foreach_get("vector", cn_buf)
        cn_buf = cn_buf.reshape(nl_h, 3)
        lv_buf = np.empty(nl_h, np.int32)
        me_h.loops.foreach_get("vertex_index", lv_buf)
        vn_saved = np.zeros((len(me_h.vertices), 3), np.float32)
        np.add.at(vn_saved, lv_buf, cn_buf)
        vn_len = np.linalg.norm(vn_saved, axis=1, keepdims=True)
        vn_saved = np.where(vn_len > 1e-6, vn_saved / np.maximum(vn_len, 1e-6), np.array((0.0, 0.0, 1.0), np.float32))
        bm = bmesh.new()
        bm.from_mesh(me_h)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        n_lay = bm.verts.layers.float_vector.new("orig_nrm")
        for vi, bv in enumerate(bm.verts):
            bv[n_lay] = tuple(float(c) for c in vn_saved[vi])
        drop = [f for f in bm.faces if any(_on_ear(v.co, pad=1.02) for v in f.verts)]
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="FACES")
            bm.verts.ensure_lookup_table()
            kept_n = [tuple(bv[n_lay]) for bv in bm.verts]
            bm.verts.layers.float_vector.remove(n_lay)
            bm.to_mesh(me_h)
            if kept_n:
                me_h.normals_split_custom_set_from_vertices(kept_n)
            me_h.update()
            print(f"[mpfb2_humans]   cleared {len(drop)} ear-overlapping hair faces on {hair_obj.name}")
        bm.free()

    # Exclude brow and lash cards by their atlas UV rect so tilted heads (e.g. Linda) never get an eyebrow pushed outward.
    protected_v = set()
    uv_layer = hair_obj.data.uv_layers.active.data if hair_obj.data.uv_layers.active else None
    if uv_layer is not None:
        bu0, bv0 = human_hair.tile_uv("brow", 0.0, 0.0)
        bu1, bv1 = human_hair.tile_uv("brow", 1.0, 1.0)
        lu0, lv0 = human_hair.tile_uv("lash", 0.0, 0.0)
        lu1, lv1 = human_hair.tile_uv("lash", 1.0, 1.0)
        bu_lo, bu_hi = min(bu0, bu1) - 0.005, max(bu0, bu1) + 0.005
        bv_lo, bv_hi = min(bv0, bv1) - 0.005, max(bv0, bv1) + 0.005
        lu_lo, lu_hi = min(lu0, lu1) - 0.005, max(lu0, lu1) + 0.005
        lv_lo, lv_hi = min(lv0, lv1) - 0.005, max(lv0, lv1) + 0.005
        for lp in hair_obj.data.loops:
            u, v_uv = uv_layer[lp.index].uv.x, uv_layer[lp.index].uv.y
            if (bu_lo <= u <= bu_hi and bv_lo <= v_uv <= bv_hi) or (lu_lo <= u <= lu_hi and lv_lo <= v_uv <= lv_hi):
                protected_v.add(lp.vertex_index)
    pushed = 0
    for v in hair_obj.data.vertices:
        if v.index in protected_v:
            continue
        if clear_ears and _on_ear(v.co, pad=1.08):
            continue
        in_crown = v.co.z >= z_brow
        in_temple_or_nape = (v.co.z >= z_side_min) and ((abs(v.co.x - cx) > 0.054) or (v.co.y > y_front_face))
        if not (in_crown or in_temple_or_nape):
            continue
        loc, nrm, _idx, dist = bvh.find_nearest(v.co)
        if loc is None or dist > 0.022:
            continue
        if clear_ears and _on_ear(loc, pad=1.06):
            continue
        signed = (v.co - loc).dot(nrm)
        if signed < min_clearance:
            v.co = loc + nrm * (min_clearance + 0.0004)
            pushed += 1
    if pushed:
        hair_obj.data.update()
        print(f"[mpfb2_humans]   skull clearance pushed {pushed} vertices on {hair_obj.name}")


def _weld_garment_seams(obj, dist=0.004):
    """Weld overlapping unwelded garment seam vertices (e.g. sleeve-to-torso armpit seams) before posing."""
    import bmesh
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    n0 = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=float(dist))
    n1 = len(bm.verts)
    if n1 < n0:
        bm.to_mesh(me)
        me.update()
        print(f"[mpfb2_humans]   welded {n0 - n1} seam vertices on {obj.name} (dist={dist*1000:.1f}mm)")
    bm.free()


def _tuck_inner_shirt(obj):
    """
    Tuck the hidden rear, side, armpit, and upper-shoulder surfaces of an inner undershirt component
    (e.g. male_casualsuit05) inward and downward so they never poke through the outer jacket's
    shoulders, deltoids, or armpits when posed seated or standing.
    """
    me = obj.data
    nv = len(me.vertices)
    parent = list(range(nv))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for p in me.polygons:
        r0 = find(p.vertices[0])
        for vi in p.vertices[1:]:
            parent[find(vi)] = r0
    comps = {}
    for i in range(nv):
        comps.setdefault(find(i), []).append(i)
    tucked = 0
    for vs in comps.values():
        # Inner shirt component has torso X span (< 0.22 m half-width) and spans chest-to-waist (> 0.45 m Z span).
        xs = [me.vertices[i].co.x for i in vs]
        zs = [me.vertices[i].co.z for i in vs]
        if max(abs(min(xs)), abs(max(xs))) > 0.22 or (max(zs) - min(zs)) < 0.45:
            continue
        z_hi = max(zs)
        for i in vs:
            v = me.vertices[i]
            # Keep the visible front V-neck chest (y < -0.060, |x| < 0.082, below collar) untouched; tuck hidden sides/back/shoulders.
            side_t = max(0.0, min(1.0, (abs(v.co.x) - 0.076) / 0.040))
            back_t = max(0.0, min(1.0, (v.co.y + 0.060) / 0.048))
            sh_t = max(0.0, min(1.0, (v.co.z - (z_hi - 0.22)) / 0.085)) * max(side_t, back_t, max(0.0, min(1.0, (abs(v.co.x) - 0.062) / 0.038)))
            w_t = max(side_t, back_t, sh_t)
            if w_t > 0.01:
                v.co.x *= (1.0 - 0.24 * w_t)
                v.co.y -= 0.024 * back_t
                v.co.z -= 0.032 * sh_t
                tucked += 1
    if tucked:
        me.update()
        print(f"[mpfb2_humans]   tucked {tucked} inner-shirt shoulder/armpit/rear vertices on {obj.name}")


def build_character(spec, cw, shared):
    api = mpfb()
    seated = bool(spec.get("seated"))
    body, rig = create_body(spec)
    # Measure the natural height now, before garment delete-groups mask most of the body.
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    z0, z1 = _world_z_range(body, dg)
    k = spec["height"] / (z1 - z0)
    eyes = add_asset(body, "eyes", "high-poly", "Eyes")
    brows = add_asset(body, "eyebrows", spec["brows"], "Eyebrows")
    lashes = add_asset(body, "eyelashes", spec.get("lashes", "eyelashes01"), "Eyelashes")
    hair = None
    if spec["hair"].get("asset"):
        hair = add_asset(body, spec["hair"].get("dir", "hair"), spec["hair"]["asset"], "Hair")
    garments = [(add_asset(body, "clothes", g["asset"], "Clothes"), g) for g in spec["garments"]]
    for o, g in garments:
        if g.get("tuck_inner_shirt"):
            _tuck_inner_shirt(o)
        if g.get("weld_seams"):
            _weld_garment_seams(o, dist=float(g["weld_seams"]) if isinstance(g["weld_seams"], (int, float)) else 0.004)
        if g.get("clean_jacket_leg_weights"):
            _preclean_jacket_leg_weights_on_mesh(o, rig)
        if g.get("subdiv"):
            # Smooth the silhouette of garments seen in close-up (suit shoulders and lapels).
            sub = o.modifiers.new("Subdivision", "SUBSURF")
            sub.levels = sub.render_levels = int(g["subdiv"])
        if g.get("decimate"):
            # Some community garments are far denser than the game needs.
            dec = o.modifiers.new("Decimate", "DECIMATE")
            dec.ratio = float(g["decimate"])
    for _, g in garments:
        if g.get("roll_sleeves"):
            # Rolled sleeves expose the forearms, so take them out of the garment's delete group.
            dgroup = next((vg for vg in body.vertex_groups if vg.name.startswith("Delete.") and g["asset"] in vg.name), None)
            fore = [body.vertex_groups[n].index for n in body.vertex_groups.keys()
                    if n.startswith(("lowerarm", "wrist", "finger", "metacarpal"))]
            if dgroup is not None:
                idx = [v.index for v in body.data.vertices if sum(ge.weight for ge in v.groups if ge.group in fore) > 0.35]
                dgroup.remove(idx)
    api["target"].bake_targets(body)
    all_objs = [body, eyes, brows, lashes] + ([hair] if hair else []) + [o for o, _ in garments]

    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    order = [b.name for b in rig.data.bones if exported_bone(b.name)]
    fold = {}
    for b in rig.data.bones:
        anc = b
        while not exported_bone(anc.name):
            anc = anc.parent
        fold[b.name] = order.index(anc.name)
    rig_bones = {"order": order, "fold": fold}
    shoe_objs = [o for o, g in garments if g.get("kind") == "shoes"] or [body]

    def ground():
        dg.update()
        return min(_world_z_range(o, dg)[0] for o in shoe_objs)

    if seated:
        hip_z = spec.get("hip_height", 0.57) / k
        wrist_fix = {LEFT: 0.0, RIGHT: 0.0}
        # Hand vertices by skin weights, so crossed or clasped hands are still told apart.
        hand_groups = {side: {vg.index for vg in body.vertex_groups
                              if vg.name.startswith(("wrist", "finger", "metacarpal")) and vg.name.endswith("." + side)}
                       for side in (LEFT, RIGHT)}
        for _ in range(3):
            _reset_pose(rig)
            pb = rig.pose.bones["root"]
            hip = 0.5 * (rig.pose.bones["upperleg01.L"].head.z + rig.pose.bones["upperleg01.R"].head.z)
            pb.matrix = Matrix.Translation((0, 0, hip_z - hip)) @ pb.matrix
            _update()
            sp = dict(spec)
            sp["pose"] = dict(spec.get("pose", {}))
            for side in (LEFT, RIGHT):
                a = dict(sp["pose"]["arm_" + side.lower()])
                if a.get("rest", "table") == "table":
                    gx, gy, gz = a["wrist_game"]
                    a["wrist"] = (gx, -gz, gy + wrist_fix[side])
                sp["pose"]["arm_" + side.lower()] = a
            human_poses.pose_seated(rig, sp, k)
            gz0 = ground()
            # Rest the hands on the table: lowest hand vertex at the target height.
            dg.update()
            ev = body.evaluated_get(dg)
            me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            hand_idx = {side: np.array([v.index for v in me.vertices
                                        if sum(ge.weight for ge in v.groups if ge.group in hand_groups[side]) > 0.5],
                                       dtype=np.int64) for side in (LEFT, RIGHT)}
            ev.to_mesh_clear()
            for side in (LEFT, RIGHT):
                a = spec["pose"]["arm_" + side.lower()]
                if a.get("rest", "table") != "table" or not len(hand_idx[side]):
                    continue
                # A hand on the table rests on its surface; "rest_y" lifts a hand that lies on the other.
                low = float(co[hand_idx[side], 2].min())
                wrist_fix[side] += a.get("rest_y", spec.get("hand_rest_y", 0.757)) - (low - gz0) * k
    else:
        human_poses.pose_standing(rig, spec)
        _square_standing_clavicles(rig, spec)
    gz0 = ground()
    dg.update()

    parts = []
    bodyp = capture_part(body, dg, k, "skin", rig_bones, extra_groups=("scalp", "lips"))
    parts.append(bodyp)
    eyep = capture_part(eyes, dg, k, "eye", rig_bones)
    browp = capture_part(brows, dg, k, "brow", rig_bones)
    lashp = capture_part(lashes, dg, k, "lash", rig_bones)
    parts += [eyep, browp, lashp]
    hairp = capture_part(hair, dg, k, "hair", rig_bones) if hair else None
    if hairp:
        # Float the cards a hair's breadth off the scalp. Roots buried in the skin leave a black
        # contact line along the hairline in the path tracer.
        center = hairp["pos"].mean(axis=0)
        hairp["pos"] = center + (hairp["pos"] - center) * spec["hair"].get("lift", 1.02)
        parts.append(hairp)
    gparts = []
    for o, g in garments:
        gp = capture_part(o, dg, k, g.get("kind", "cloth"), rig_bones)
        if g.get("inflate"):
            # Slightly offset tight knitwear outward along smooth vertex normals so underlying skin never pokes through.
            vn = np.zeros_like(gp["pos"])
            tri = gp["tri"]
            fn = np.cross(gp["pos"][tri[:, 1]] - gp["pos"][tri[:, 0]], gp["pos"][tri[:, 2]] - gp["pos"][tri[:, 0]])
            for c_i in range(3):
                np.add.at(vn, tri[:, c_i], fn)
            ln = np.linalg.norm(vn, axis=1, keepdims=True)
            vn = np.where(ln > 1e-8, vn / np.maximum(ln, 1e-8), 0.0)
            gp["pos"] = gp["pos"] + vn * float(g["inflate"])
        gp["g"] = g
        gparts.append(gp)
        parts.append(gp)
    vestp = None
    if spec.get("vest"):
        base = next(gp for gp in gparts if gp["g"]["asset"] == spec["vest"]["over"])
        under_cloth = [gp for gp in gparts if gp["kind"] == "cloth"]
        # Capture an unmasked watertight MakeHuman body torso shell for the vest so it never inherits
        # shirt/pants splits or crumpled sweater hems, then restore body mask modifiers immediately.
        mask_mods = [(m, m.show_viewport) for m in body.modifiers if m.type == "MASK"]
        for m, _sv in mask_mods:
            m.show_viewport = False
        dg.update()
        body_vest_base = capture_part(body, dg, k, "cloth", rig_bones)
        for m, sv in mask_mods:
            m.show_viewport = sv
        dg.update()
        v = dict(spec["vest"])
        vspec = dict(spec)
        vspec["vest"] = v
        v["top"] = v["top"] + gz0 * k
        v["hem"] = v["hem"] + gz0 * k
        if "armhole_z" in v:
            v["armhole_z"] = v["armhole_z"] + gz0 * k
        vestp = make_hivis_vest(base, vspec, under_parts=under_cloth, body_shell=body_vest_base, rig_bones=rig_bones)
        _tuck_vest_under_garment(
            base, vestp, rig_bones, v["top"], v["hem"],
            v.get("vneck", 0.21), v.get("vneck_slope", 0.46), v.get("armhole_z", v["top"] - 0.175),
            vneck_max_hw=v.get("vneck_max_hw", 0.078),
        )
        parts.append(vestp)
    for p in parts:
        p["pos"][:, 2] -= gz0 * k
    if spec.get("eyelid_drop"):
        _soften_upper_eyelids(bodyp, eyep, float(spec["eyelid_drop"]))

    joints = {}
    for key, bone in (("torso", "spine04"), ("neck", "neck02"), ("l_sh", "upperarm01.L"), ("l_el", "lowerarm01.L"),
                      ("r_sh", "upperarm01.R"), ("r_el", "lowerarm01.R"), ("l_wr", "wrist.L"), ("r_wr", "wrist.R"),
                      ("eye", "eye.L")):
        h = (rig.matrix_world @ rig.pose.bones[bone].head) * k
        h.z -= gz0 * k
        joints[key] = _game(h)

    for gp in gparts:
        if gp["g"].get("roll_sleeves"):
            roll_sleeves(gp, joints, gp["g"]["roll_sleeves"])
        if gp["g"].get("cap_adjust"):
            _adjust_cap(gp, gp["g"]["cap_adjust"])
        if gp["g"].get("smooth_deltoid"):
            _smooth_deltoid_sleeve(gp, joints, gp["g"]["smooth_deltoid"])
        if gp["g"].get("loosen_overalls"):
            _loosen_work_overalls(gp, joints, gp["g"]["loosen_overalls"], rig_bones=rig_bones)
        if gp["g"].get("inflate_sleeves"):
            _inflate_jacket_sleeves(gp, joints, gp["g"]["inflate_sleeves"], rig_bones=rig_bones)
        if gp["g"].get("tailored_shoulders"):
            _sculpt_tailored_shoulders(gp, joints, gp["g"]["tailored_shoulders"])
        if gp["g"].get("tailor_suit"):
            _tailor_executive_suit(gp, joints, gp["g"]["tailor_suit"])
        if gp["g"].get("snug_rear_collar"):
            _close_rear_collar_gap(gp, joints, body_bvh=build_bvh([bodyp]))
        if gp["g"].get("flare_polo_hem"):
            _flare_polo_hem(gp, gparts, bodyp, rig_bones=rig_bones)
        if gp["g"].get("clean_jacket_leg_weights"):
            hip_bone = (rig.matrix_world @ rig.pose.bones["upperleg01.L"].head) * k
            _clean_seated_jacket_leg_weights(gp, rig_bones, float(hip_bone.z - gz0 * k))
        if gp["g"].get("unify_cuff_weights"):
            _unify_suit_cuff_weights(gp, rig_bones, joints, snug_cuff=bool(gp["g"].get("snug_cuff")), bodyp=bodyp)

    # --- hidden geometry removal -------------------------------------------------------------
    cover = [gp for gp in gparts if gp["g"].get("cover", gp["kind"] in ("cloth", "shoes"))]
    if vestp:
        cover.append(vestp)
    bvh = build_bvh(cover)
    # Never cull wrist/hand/finger skin (e.g. when arms are folded in rest pose and tucked behind the opposite sleeve),
    # except hidden upper-wrist/forearm skin well inside long-sleeve cuffs (so seated cuffs never expose inner arm skin).
    hand_cols = [i for i, nm in enumerate(rig_bones["order"]) if nm.startswith(("wrist", "metacarpal", "finger"))]
    hand_v = (bodyp["mw"][:, hand_cols].sum(axis=1) > 0.05) if hand_cols else np.zeros(len(bodyp["pos"]), bool)
    # Measure actual long-sleeve cuff distal projection PER ARM on worker_machinist_young (extra_f) along each arm's
    # elbow->wrist axis so ALL hidden forearm skin tucked inside either bent or straight sleeve is cleanly culled.
    young_arm_axes = []
    if spec["name"] == "worker_machinist_young" and "l_wr" in joints and "r_wr" in joints and "l_el" in joints and "r_el" in joints:
        jkt_p = next((gp for gp in cover if gp.get("asset") == "male_casualsuit05"), None)
        bp_pos = bodyp["pos"]
        for sx, el_k, wr_k in ((1.0, "l_el", "l_wr"), (-1.0, "r_el", "r_wr")):
            el_b = np.array((joints[el_k][0], -joints[el_k][2], joints[el_k][1]), np.float32)
            wr_b = np.array((joints[wr_k][0], -joints[wr_k][2], joints[wr_k][1]), np.float32)
            ax = wr_b - el_b
            arm_len = max(float(np.linalg.norm(ax)), 1e-5)
            ax = ax / arm_len
            cuff_proj = arm_len + 0.015
            if jkt_p is not None and len(jkt_p["pos"]):
                jp = jkt_p["pos"]
                side_j = (jp[:, 0] * sx) > 0.14
                if np.any(side_j):
                    rel_j = jp[side_j] - el_b[None, :]
                    pj = rel_j @ ax
                    perp_j = np.linalg.norm(rel_j - pj[:, None] * ax[None, :], axis=1)
                    sl_j = pj[(perp_j < 0.095) & (pj > arm_len * 0.35) & (pj < arm_len + 0.08)]
                    if len(sl_j) >= 12:
                        cuff_proj = float(np.percentile(sl_j, 99.2))
            young_arm_axes.append((sx, el_b, ax, arm_len, cuff_proj))
            rel_v = bp_pos - el_b[None, :]
            pv = rel_v @ ax
            perp_v = np.linalg.norm(rel_v - pv[:, None] * ax[None, :], axis=1)
            in_arm_v = ((bp_pos[:, 0] * sx) > 0.12) & (perp_v < 0.095) & (pv > -0.02) & (pv < cuff_proj - 0.002)
            hand_v = hand_v & ~in_arm_v
    hand_tri = hand_v[bodyp["tri"]].any(axis=1)
    culled = {"skin": cull_hidden(bodyp, bvh, same_facing=True, protect_tri=hand_tri)}
    # Explicitly drop hidden forearm skin tucked deep inside long-sleeve cuffs on worker_machinist_young (extra_f)
    # and hidden waist skin beneath worker_carpenter's shop polo so seated bends/stances never graze inner skin through cloth.
    if spec["name"] == "worker_machinist_young" and young_arm_axes:
        t_ctr = bodyp["pos"][bodyp["tri"]].mean(axis=1)
        tot_drop = 0
        for sx, el_b, ax, arm_len, cuff_proj in young_arm_axes:
            rel_t = t_ctr - el_b[None, :]
            pt = rel_t @ ax
            perp_t = np.linalg.norm(rel_t - pt[:, None] * ax[None, :], axis=1)
            in_sl = ((t_ctr[:, 0] * sx) > 0.12) & (perp_t < 0.095) & (pt > -0.04) & (pt < cuff_proj - 0.002)
            bodyp["keep"] &= ~in_sl
            tot_drop += int(in_sl.sum())
        print(f"[mpfb2_humans]   culled {tot_drop} per-arm forearm skin tris inside olive jacket cuffs on worker_machinist_young")
    if spec["name"] == "worker_carpenter":
        t_ctr = bodyp["pos"][bodyp["tri"]].mean(axis=1)
        in_waist_sk = (np.abs(t_ctr[:, 0]) < 0.19) & (t_ctr[:, 2] > 0.84) & (t_ctr[:, 2] < 1.12)
        bodyp["keep"] &= ~in_waist_sk
    for gp in cover:
        if gp is not vestp and gp["g"].get("cull", True):
            culled[gp["asset"]] = cull_hidden(gp, bvh, max_dist=0.035, same_facing=True)

    # --- skin split: head UV island vs oral cavity vs the rest --------------------------------
    isl = uv_islands(bodyp)
    bodyp["_islands"] = isl
    headw = bodyp["w"][:, 2][bodyp["tri"]].mean(axis=1)
    ids, counts = np.unique(isl[headw > 0.9], return_counts=True)
    head_id = ids[np.argmax(counts)]
    head_mask = isl == head_id
    # Keep the MakeHuman inner oral cavity island (the non-head island sewn to the lips) so speaking jaws
    # never expose a see-through white wall slit between the lips; drop only internal eye helper shells.
    mouth_mask = np.zeros(len(bodyp["tri"]), bool)
    for iid in ids:
        if iid == head_id:
            continue
        im = (isl == iid) & (headw > 0.9)
        if np.any(bodyp["extra"]["lips"][bodyp["tri"][im]] > 0.1):
            mouth_mask |= im
    if "head_rect" not in shared:
        huv = bodyp["uv"][head_mask].reshape(-1, 2)
        shared["head_rect"] = (float(huv[:, 0].min()) - 0.004, float(huv[:, 1].min()) - 0.004,
                               float(huv[:, 0].max()) + 0.004, float(huv[:, 1].max()) + 0.004)
    bodyp["keep"] &= ~((headw > 0.9) & ~head_mask & ~mouth_mask)

    mats = []

    def mat_index(m):
        if m not in mats:
            mats.append(m)
        return mats.index(m)

    face_part = dict(bodyp)
    face_part["kind"] = "face"
    face_part["keep"] = bodyp["keep"] & head_mask
    face_part["uv"] = bodyp["uv"].copy()
    rect = shared["head_rect"]
    face_part["uv"][..., 0] = (face_part["uv"][..., 0] - rect[0]) / (rect[2] - rect[0])
    face_part["uv"][..., 1] = (face_part["uv"][..., 1] - rect[1]) / (rect[3] - rect[1])
    face_part["mat"] = np.full(len(bodyp["tri"]), mat_index(build_face_textures(cw, spec, bodyp, shared, head_mask)), np.int32)
    mouth_part = None
    if mouth_mask.any():
        if "mat_mouth_interior" not in shared:
            shared["mat_mouth_interior"] = _fresh_material(
                cw, "mat_mouth_interior", albedo_rgb=(0.055, 0.022, 0.020),
                roughness=0.90, specular=0.05, double_sided=True,
            )
        mouth_part = dict(bodyp)
        mouth_part["kind"] = "mouth"
        mouth_part["keep"] = bodyp["keep"] & mouth_mask
        mouth_part["mat"] = np.full(len(bodyp["tri"]), mat_index(shared["mat_mouth_interior"]), np.int32)
    skin_mask = bodyp["keep"] & ~head_mask & ~mouth_mask
    bodyp["mat"][:] = mat_index(build_skin_atlas(cw, spec, bodyp, skin_mask, shared, rig_bones=rig_bones, joints=joints))
    bodyp["keep"] = skin_mask

    # The high-poly eye carries an outer shell mapped to the texture's transparent texels. Drop it.
    if "eye_alpha" not in shared:
        build_eye_materials(cw, spec, shared, {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in eyep.items()})
    ea = shared["eye_alpha"]
    c_uv = eyep["uv"].mean(axis=1)
    ax = np.clip((c_uv[:, 0] * ea.shape[1]).astype(int), 0, ea.shape[1] - 1)
    ay = np.clip((c_uv[:, 1] * ea.shape[0]).astype(int), 0, ea.shape[0] - 1)
    ball = ea[ay, ax] >= 0.5
    eyep["tri"], eyep["uv"], eyep["nrm"] = eyep["tri"][ball], eyep["uv"][ball], eyep["nrm"][ball]
    eyep["keep"], eyep["mat"] = eyep["keep"][ball], eyep["mat"][ball]
    eyep["mat"][:] = mat_index(build_eye_materials(cw, spec, shared, eyep))

    hcolor = spec["hair"]["color"]
    tint = HAIR_TINTS[hcolor]
    brow_tex = read_mhmat(asset_path("eyebrows", spec["brows"], ".mhmat"))["diffuseTexture"]
    brow_tint = tuple(min(1.0, c * spec.get("brow_gain", 0.8)) for c in tint)
    browp["mat"][:] = mat_index(build_card_material(
        cw, f"mat_hair_card_brow_{hcolor}_{spec['brows'][-3:]}", brow_tex, brow_tint, 256, shared, normal=False,
        alpha_edge=(0.05, 0.55)))
    lash_tex = read_mhmat(asset_path("eyelashes", spec.get("lashes", "eyelashes01"), ".mhmat"))["diffuseTexture"]
    lashp["mat"][:] = mat_index(build_card_material(
        cw, "mat_hair_card_lash_" + spec.get("lashes", "eyelashes01")[-2:], lash_tex, (0.05, 0.04, 0.04), 256, shared, normal=False,
        alpha_edge=(0.10, 0.30)))
    if hairp:
        hdir = spec["hair"].get("dir", "hair")
        htex = read_mhmat(asset_path(hdir, spec["hair"]["asset"], ".mhmat"))["diffuseTexture"]
        hname = "mat_hair_card_" + hcolor
        if hname in shared and shared.get(hname + "_style") != spec["hair"]["asset"]:
            hname += "_" + spec["hair"]["asset"]
        shared[hname + "_style"] = spec["hair"]["asset"]
        hairp["mat"][:] = mat_index(build_card_material(
            cw, hname, htex, tint, spec["hair"].get("res", 512), shared, gain=spec["hair"].get("gain", 1.0)))

    for gp in gparts:
        g = gp["g"]
        if gp["kind"] == "glasses":
            mh = read_mhmat(asset_path("clothes", g["asset"], ".mhmat"))
            lens = np.zeros(len(gp["tri"]), bool)
            if "diffuseTexture" in mh:
                ga = load_rgba(mh["diffuseTexture"])[:, :, 3]
                cu = gp["uv"].mean(axis=1)
                lens = ga[np.clip((cu[:, 1] * ga.shape[0]).astype(int), 0, ga.shape[0] - 1),
                          np.clip((cu[:, 0] * ga.shape[1]).astype(int), 0, ga.shape[1] - 1)] < 0.9
            if "mat_glasses_lens" not in shared:
                lm = _fresh_material(cw, "mat_glasses_lens", albedo_rgb=(0.86, 0.92, 0.96), roughness=0.04, specular=0.9)
                next(n for n in lm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = 0.16
                lm.blend_method = "BLEND"
                shared["mat_glasses_lens"] = lm
            fname = "mat_" + g["mat"]
            if fname not in shared:
                shared[fname] = _fresh_material(cw, fname, albedo_rgb=tuple(g.get("color", (0.05, 0.05, 0.06))),
                                                roughness=0.3, metallic=g.get("metallic", 0.2), specular=0.6)
            gp["mat"][:] = mat_index(shared[fname])
            lensp = dict(gp)
            lensp["kind"] = "lens"
            lensp["keep"] = gp["keep"] & lens
            lensp["mat"] = np.full(len(gp["tri"]), mat_index(shared["mat_glasses_lens"]), np.int32)
            gp["keep"] = gp["keep"] & ~lens
            parts.append(lensp)
        else:
            gp["mat"][:] = mat_index(build_garment_material(cw, spec, g, shared, gp, joints))
    if vestp:
        m_vest_body, m_vest_trim = hivis_vest_materials(cw, shared)
        i_body, i_trim = mat_index(m_vest_body), mat_index(m_vest_trim)
        vestp["mat"] = np.where(vestp["mat"] == 1, i_trim, i_body).astype(np.int32)

    parts.append(face_part)
    if mouth_part is not None:
        parts.append(mouth_part)
    bake_ao(parts)

    head_kinds = ("face", "mouth", "eye", "brow", "lash", "hair", "hat", "glasses", "lens")
    root = cw.make_empty(spec["name"], loc_g=(0.0, 0.0, 0.0))
    for o in all_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    arm_obj = finalize_rig(rig, spec, k, gz0, root)
    bone_names = [export_bone_name(n) for n in rig_bones["order"]]
    if USE_HUMAN_HAIR:   # hair, brows and lashes come from human_hair.py as a separate "<name>_hair" card mesh
        parts = [p for p in parts if p["kind"] not in ("brow", "lash", "hair")]
    head_obj, n_head = assemble(cw, spec["name"] + "_head_mesh", [p for p in parts if p["kind"] in head_kinds], mats, arm_obj, bone_names)
    if USE_HUMAN_HAIR:
        _configure_groom_fixes()
        hair_obj = human_hair.build_hair(spec["name"], head_obj, arm_obj, "head")
        if spec["name"] in ("investor_exec_f", "worker_carpenter", "worker_packer", "worker_mechanic",
                            "plant_manager_m", "investor_exec_m", "investor_exec_m2", "worker_machinist_young", "worker_machinist") and hair_obj is not None:
            _enforce_hair_skull_clearance(hair_obj, head_obj, min_clearance=0.0026, clear_ears=(spec["name"] != "investor_exec_f"))
        if spec["name"] == "investor_exec_f" and hair_obj is not None:
            _lift_bob_tip_normals(hair_obj, head_obj)
    body_obj, n_body = assemble(cw, spec["name"] + "_body", [p for p in parts if p["kind"] not in head_kinds], mats, arm_obj, bone_names)

    hand_y = {}
    sk = bodyp["pos"][np.unique(bodyp["tri"][bodyp["keep"]])] if bodyp["keep"].any() else np.zeros((0, 3))
    for side, key in ((LEFT, "l_wr"), (RIGHT, "r_wr")):
        wr = np.array((joints[key][0], -joints[key][2], joints[key][1]))
        near = np.linalg.norm(sk - wr, axis=1) < 0.21
        hand_y[side] = float(sk[near, 2].min()) if near.any() else float("nan")
    print("[mpfb2_humans]   parts:", {p["name"].split(".")[-1] + ":" + p["kind"]: int(p["keep"].sum()) for p in parts})
    print(f"[mpfb2_humans] {spec['name']}: scale={k:.3f} head_verts={n_head} body_verts={n_body} "
          f"culled={culled} hand_min_y=({hand_y[LEFT]:.3f}, {hand_y[RIGHT]:.3f}) "
          f"elbow_l={tuple(round(c, 3) for c in joints['l_el'])} eye_height={joints['eye'][1]:.3f}")

    return {"root": root, "head": head_obj, "body": body_obj, "joints": joints, "hand_y": hand_y,
            "head_verts": n_head, "body_verts": n_body}


# ---------------------------------------------------------------------------
# The eight archetypes
# ---------------------------------------------------------------------------
def _race(c=0.0, a=0.0, f=0.0):
    return {"caucasian": c, "asian": a, "african": f}


def _seat_arms(lat, fwd_l=0.30, fwd_r=0.31, **kw):
    return {
        "arm_l": {"wrist_game": (lat, 0.80, fwd_l), "hand_in": 0.34, "curl": (0.14, 0.20, 0.26, 0.32), **kw.get("l", {})},
        "arm_r": {"wrist_game": (-lat, 0.80, fwd_r), "hand_in": 0.22, "curl": (0.22, 0.26, 0.30, 0.38), **kw.get("r", {})},
    }


CHARCOAL, SLATE, NAVY = (0.19, 0.195, 0.21), (0.20, 0.225, 0.26), (0.055, 0.075, 0.14)

SPECS = [
    {   # Hispanic machinist (Dale), late 30s, stocky solid build, cap and hi-vis vest over a navy work shirt.
        "name": "worker_machinist", "key": "machinist", "skin_key": "hispanic", "height": 1.74,
        "macro": {"gender": 1.0, "age": 0.60, "muscle": 0.58, "weight": 0.58, "proportions": 0.64, "race": _race(c=0.55, a=0.25, f=0.20)},
        "details": {"head-round": 0.45, "nose-width2-incr": 0.35, "nose-scale-vert-decr": 0.2, "chin-width-incr": 0.3,
                    "lr-cheek-volume-incr": 0.25, "mouth-scale-horiz-incr": 0.2, "lr-eye-bag-incr": 0.2,
                    "measure-shoulder-dist-incr": 0.08, "torso-vshape-incr": 0.10, "lr-upperarm-shoulder-muscle-incr": 0.04,
                    "lr-lowerarm-muscle-incr": 0.14, "head-scale-horiz-decr": 0.08, "head-scale-vert-decr": 0.08},
        "skin": "middleage_caucasian_male", "skin_tint": (0.88, 0.75, 0.64), "skin_relief": "standard", "eyes": "brown", "stubble": 0.12,
        "brows": "eyebrow006", "hair": {"color": "dark", "scalp": 0.9, "recede": 1},
        "garments": [
            {"asset": "male_casualsuit01", "mat": "shirt_dickies", "cull": False, "roll_sleeves": 0.075,
             "recolor": [{"sel": "all", "region": "upper", "to": (0.14, 0.165, 0.24)}]},
            {"asset": "shoes01", "mat": "boot_brown", "kind": "shoes", "res": 256},
            {"asset": "toigo_maga_hat", "mat": "cap_canvas", "kind": "hat", "res": 128,
             "cap_adjust": {"dz": 0.0185, "pitch_deg": 5.0, "scale_xy": 1.015},
             "recolor": [{"sel": "all", "to": (0.13, 0.135, 0.145), "gain": 1.0}]},
        ],
        "vest": {"over": "male_casualsuit01", "top": 1.430, "hem": 0.945, "vneck": 0.21, "vneck_slope": 0.48, "offset": 0.0145, "armhole_z": 1.270, "underarm_clear": 0.008},
        "pose": {"weight_shift": 0.035, "clavicle_z": 0.005,
                 "arm_l": {"bend": 0.26, "out": 0.080, "curl": (0.26, 0.34, 0.42, 0.50), "spread": -0.11, "thumb": 0.28},
                 "arm_r": {"bend": 0.20, "out": 0.090, "curl": (0.28, 0.36, 0.44, 0.52), "spread": -0.11, "thumb": 0.28}, "leg_l": {"toe_out": 0.22}},
    },
    {   # Young white machinist (Devon), 26, tall and lean, blond, canvas jacket.
        "name": "worker_machinist_young", "key": "machinist_young", "skin_key": "fair_young", "height": 1.89,
        "macro": {"gender": 1.0, "age": 0.505, "muscle": 0.50, "weight": 0.38, "proportions": 0.70, "race": _race(c=1.0)},
        "details": {"head-oval": 0.5, "nose-scale-horiz-decr": 0.3, "nose-point-up": 0.25, "chin-width-decr": 0.3,
                    "lr-cheek-volume-decr": 0.3, "measure-neck-circ-decr": 0.22, "lr-ear-wing-incr": 0.3,
                    "measure-shoulder-dist-incr": 0.12, "torso-vshape-incr": 0.10, "lr-upperarm-shoulder-muscle-incr": 0.12,
                    "head-scale-horiz-decr": 0.10, "head-scale-vert-decr": 0.10},
        "skin": "young_caucasian_male", "skin_tint": (1.0, 0.97, 0.95), "skin_relief": "smooth", "eyes": "blue",
        "brows": "eyebrow003", "brow_gain": 0.55, "hair": {"asset": "short02", "color": "blonde", "scalp": 0.55},
        "garments": [
            {"asset": "male_casualsuit05", "mat": "jacket_olive", "cull": False, "weld_seams": 0.002, "tuck_inner_shirt": True,
             "clean_jacket_leg_weights": True, "subdiv": 1, "inflate": 0.0036, "normal_strength": 0.28,
             "inflate_sleeves": {"deltoid_out": 0.0085, "forearm_out": 0.0115},
             "recolor": [{"sel": "all", "region": "lower", "to": (0.16, 0.16, 0.17)}]},
            {"asset": "shoes03", "mat": "boot_black", "kind": "shoes", "res": 256},
            {"asset": "kwnet_at_optical_glasses", "mat": "glasses_safety", "kind": "glasses", "color": (0.10, 0.10, 0.11)},
        ],
        "pose": {"weight_shift": -0.03, "clavicle_z": 0.005,
                 "arm_l": {"bend": 0.16, "out": 0.070, "curl": (0.26, 0.34, 0.42, 0.48), "spread": -0.11, "thumb": 0.28},
                 "arm_r": {"bend": 0.28, "out": 0.080, "curl": (0.30, 0.38, 0.46, 0.54), "spread": -0.11, "thumb": 0.30},
                 "leg_r": {"toe_out": 0.24}},
    },
    {   # Black mechanic (Stan), early 30s, muscular natural broad shoulders, buzz cut, dark bib overalls.
        "name": "worker_mechanic", "key": "mechanic", "skin_key": "deep", "height": 1.84,
        "macro": {"gender": 1.0, "age": 0.555, "muscle": 0.68, "weight": 0.54, "proportions": 0.66, "race": _race(f=1.0)},
        "details": {"head-square": 0.3, "chin-prominent-incr": 0.2, "lr-cheek-bones-incr": 0.3,
                    "measure-shoulder-dist-incr": 0.06, "torso-vshape-incr": 0.10, "lr-upperarm-shoulder-muscle-incr": 0.01,
                    "lr-lowerarm-muscle-incr": 0.14, "head-scale-vert-decr": 0.06},
        "skin": "young_african_male", "skin_tint": (0.98, 0.94, 0.92), "skin_gamma": 1.15, "skin_relief": "standard", "eyes": "espresso",
        "eyelid_drop": 0.0025, "stubble": 0.34,
        "brows": "eyebrow009", "hair": {"color": "dark", "scalp": 1.0, "recede": 0},
        "garments": [
            {"asset": "male_worksuit01", "mat": "pants_mechanic", "weld_seams": 0.002, "subdiv": 1, "cull": False, "inflate": 0.0018,
             "smooth_deltoid": {"iters": 6, "trim": 0.013},
             "loosen_overalls": {"hip_z": 0.96, "thigh_out": 0.024, "crotch_drop": 0.026, "calf_out": 0.014, "glute_out": 0.022, "bridge_cleft": True},
             "recolor": [{"sel": "blue", "to": (0.205, 0.225, 0.275), "s": 0.2},
                         {"sel": "light", "uv_rect": (0.30, 0.63, 0.72, 0.99), "to": (0.48, 0.50, 0.53)},
                         {"sel": "all", "uv_rect": (0.04, 0.60, 0.32, 0.82), "to": (0.200, 0.220, 0.268), "contrast": 0.22},
                         {"sel": "all", "uv_rect": (0.19, 0.14, 0.25, 0.21), "to": (0.200, 0.220, 0.268), "contrast": 0.15}]},
            {"asset": "shoes03", "mat": "boot_black", "kind": "shoes", "res": 256},
        ],
        "pose": {"weight_shift": 0.02, "clavicle_z": 0.010,
                 "arm_l": {"bend": 0.24, "out": 0.105, "curl": (0.28, 0.36, 0.44, 0.52), "spread": -0.11, "thumb": 0.30},
                 "arm_r": {"bend": 0.24, "out": 0.105, "curl": (0.30, 0.38, 0.46, 0.54), "spread": -0.11, "thumb": 0.30}},
    },
    {   # East Asian plant worker (Hector), early 30s, athletic male build, short tapered cut, steel-blue shop polo and tan duck pants.
        "name": "worker_carpenter", "key": "carpenter", "skin_key": "east_asian", "height": 1.75,
        "macro": {"gender": 1.0, "age": 0.56, "muscle": 0.64, "weight": 0.54, "proportions": 0.70, "race": _race(a=1.0)},
        "details": {"head-square": 0.35, "chin-width-incr": 0.30, "chin-prominent-incr": 0.22,
                    "lr-cheek-bones-incr": 0.20, "measure-neck-circ-incr": 0.22,
                    "measure-shoulder-dist-incr": 0.08, "torso-vshape-incr": 0.09, "lr-upperarm-shoulder-muscle-incr": 0.04,
                    "lr-lowerarm-muscle-incr": 0.10, "head-scale-horiz-decr": 0.08, "head-scale-vert-decr": 0.08},
        "skin": "young_asian_male", "skin_tint": (0.95, 0.88, 0.78), "skin_relief": "standard", "eyes": "espresso", "stubble": 0.30,
        "brows": "eyebrow010", "hair": {"asset": "short01", "color": "dark", "scalp": 0.9},
        "garments": [
            {"asset": "namuhekam_male_polo_shirt", "mat": "shirt_shop", "weld_seams": 0.002, "subdiv": 1, "cull": False, "snug_rear_collar": True,
             "flare_polo_hem": True,
             "smooth_deltoid": {"iters": 8, "trim": 0.0, "alpha": 0.42},
             "inflate": 0.0044, "normal_file": "Polo_Normal_OpenGL.png", "normal_strength": 1.0,
             "recolor": [{"sel": "light", "v": 0.20, "s": 0.5, "to": (0.21, 0.31, 0.41)}]},
            {"asset": "mindfront_male_trousers_1", "mat": "canvas_duck", "recolor": [{"sel": "all", "to": (0.40, 0.32, 0.21)}]},
            {"asset": "shoes03", "mat": "boot_black", "kind": "shoes", "res": 256},
        ],
        "pose": {"weight_shift": -0.04, "clavicle_z": 0.005,
                 "arm_l": {"bend": 0.36, "out": 0.080, "curl": (0.26, 0.34, 0.42, 0.48), "spread": -0.11, "thumb": 0.28},
                 "arm_r": {"bend": 0.18, "out": 0.080, "curl": (0.26, 0.34, 0.42, 0.48), "spread": -0.11, "thumb": 0.28}, "leg_l": {"toe_out": 0.26, "fwd": 0.05}},
    },
    {   # White packer (Marek), early 40s, solid adult male build, brown hair and beard, navy knit work sweater under a vest.
        "name": "worker_packer", "key": "packer", "skin_key": "rugged", "height": 1.93,
        "macro": {"gender": 1.0, "age": 0.63, "muscle": 0.60, "weight": 0.70, "proportions": 0.64, "race": _race(c=1.0)},
        "details": {"head-rectangular": 0.5, "chin-width-incr": 0.5, "nose-width2-incr": 0.3, "nose-hump-incr": 0.3,
                    "measure-neck-circ-incr": 0.34, "neck-double-incr": 0.20, "lr-eye-scale-decr": 0.2,
                    "measure-shoulder-dist-incr": 0.04, "torso-scale-horiz-incr": 0.04, "torso-vshape-incr": 0.05,
                    "lr-upperarm-shoulder-muscle-decr": 0.14, "lr-upperarm-muscle-incr": 0.02, "lr-lowerarm-muscle-incr": 0.08,
                    "head-scale-horiz-decr": 0.10, "head-scale-vert-decr": 0.12},
        "skin": "jartur69_middleage_slavic_male_with_genitals_and_beard", "skin_tint": (0.97, 0.92, 0.90),
        "skin_relief": "weathered", "eyes": "hazel", "stubble": 0.24,
        "brows": "eyebrow012", "hair": {"asset": "short01", "color": "brown", "scalp": 0.9},
        "garments": [
            {"asset": "toigo_fisherman_sweater", "mat": "hoodie_navy", "cull": False, "inflate": 0.0068,
             "recolor": [{"sel": "all", "to": (0.145, 0.172, 0.245)}]},
            {"asset": "mindfront_male_trousers_2", "mat": "cargo_dark", "recolor": [{"sel": "all", "to": (0.195, 0.195, 0.190)}]},
            {"asset": "shoes03", "mat": "boot_black", "kind": "shoes", "res": 256},
        ],
        "vest": {"over": "toigo_fisherman_sweater", "top": 1.635, "hem": 1.135, "vneck": 0.23, "vneck_slope": 0.42, "arm_cut": 0.26, "offset": 0.014, "armhole_z": 1.470, "underarm_clear": 0.006},
        "pose": {"weight_shift": 0.025, "clavicle_z": 0.010,
                 "arm_l": {"bend": 0.22, "out": 0.115, "palm_back": 0.78, "curl": (0.30, 0.38, 0.46, 0.54), "spread": -0.11, "thumb": 0.30},
                 "arm_r": {"bend": 0.28, "out": 0.115, "palm_back": 0.78, "curl": (0.30, 0.38, 0.46, 0.54), "spread": -0.11, "thumb": 0.30},
                 "leg_l": {"out": 0.06}, "leg_r": {"out": 0.06}},
    },
    {   # White senior partner, 59, tailored charcoal suit, salt-and-pepper combed-back hair, navy tie.
        "name": "investor_exec_m", "key": "exec_m", "skin_key": "veteran", "height": 1.82, "seated": True,
        "macro": {"gender": 1.0, "age": 0.72, "muscle": 0.50, "weight": 0.62, "proportions": 0.72, "race": _race(c=1.0)},
        "details": {"head-square": 0.5, "chin-prominent-incr": 0.3, "nose-scale-vert-incr": 0.25, "nose-hump-incr": 0.2,
                    "neck-double-incr": 0.28, "lr-eye-bag-incr": 0.4, "mouth-scale-horiz-incr": 0.2,
                    "measure-shoulder-dist-incr": 0.14, "torso-vshape-incr": 0.08, "torso-scale-horiz-incr": 0.06,
                    "torso-muscle-pectoral-incr": 0.10, "lr-upperarm-muscle-incr": 0.06,
                    "head-scale-horiz-decr": 0.12, "head-scale-vert-decr": 0.14, "head-scale-depth-decr": 0.10},
        "skin": "old_caucasian_male", "skin_tint": (0.93, 0.90, 0.89), "skin_gamma": 1.30, "skin_relief": "weathered", "eyes": "hazel",
        "brows": "eyebrow001", "brow_gain": 0.95, "hair": {"asset": "short04", "color": "saltpepper", "scalp": 0.95, "recede": 0, "gain": 1.0},
        "garments": [
            {"asset": "toigo_male_suit_3", "mat": "suit_charcoal", "subdiv": 1, "cull": False, "res": 1024, "normal_res": 512,
             "clean_jacket_leg_weights": True, "unify_cuff_weights": True,
             "tailored_shoulders": {"lift": 0.015, "out": 0.005, "trim_deltoid": 0.009},
             "tailor_suit": {"back_in": 0.022, "waist_out": 0.015, "lapel_relief": 0.0042},
             "recolor": [{"sel": "blue", "to": CHARCOAL, "vmax": 0.5}, {"sel": "light", "to": (0.90, 0.91, 0.92), "v": 0.5, "s": 0.4},
                         {"sel": "red", "to": (0.07, 0.11, 0.26)}]},
            {"asset": "shoes04", "mat": "dress_shoe_black", "kind": "shoes", "res": 256},
        ],
        # Lead partner: leaning back with arms folded.
        "pose": {"lean": -0.10, "turn": 0.05, "head_tilt": -0.04,
                 "arm_l": {"rest": "folded", "curl": (0.34, 0.42, 0.48, 0.54), "spread": -0.10, "thumb": 0.24},
                 "arm_r": {"rest": "folded", "curl": (0.38, 0.46, 0.52, 0.58), "spread": -0.10, "thumb": 0.26}},
    },
    {   # Standing plant manager (Glen Whitlock), 59, crisp 1995 tailored charcoal suit, salt-and-pepper hair, navy tie.
        # Natural gently sloping tailored shoulders, flat upright upper back, relaxed middle-aged waist, closed cuffs.
        "name": "plant_manager_m", "key": "exec_m", "skin_key": "veteran_stand", "height": 1.82, "seated": False,
        "macro": {"gender": 1.0, "age": 0.72, "muscle": 0.44, "weight": 0.62, "proportions": 0.72, "race": _race(c=1.0)},
        "details": {"head-square": 0.5, "chin-prominent-incr": 0.3, "nose-scale-vert-incr": 0.25, "nose-hump-incr": 0.2,
                    "neck-double-incr": 0.14, "neck-back-scale-depth-decr": 0.18, "lr-eye-bag-incr": 0.4, "mouth-scale-horiz-incr": 0.2,
                    "measure-shoulder-dist-decr": 0.08, "measure-waist-circ-incr": 0.12, "torso-scale-horiz-incr": 0.04,
                    "lr-upperarm-shoulder-muscle-decr": 0.10,
                    "head-scale-horiz-decr": 0.12, "head-scale-vert-decr": 0.14, "head-scale-depth-decr": 0.10},
        "skin": "old_caucasian_male", "skin_tint": (0.93, 0.90, 0.89), "skin_gamma": 1.30, "skin_relief": "weathered", "eyes": "hazel",
        "brows": "eyebrow001", "brow_gain": 0.95, "hair": {"asset": "short04", "color": "saltpepper", "scalp": 0.95, "recede": 0, "gain": 1.0},
        "garments": [
            {"asset": "toigo_male_suit_3", "mat": "suit_charcoal", "subdiv": 1, "cull": False, "res": 1024, "normal_res": 512,
             "unify_cuff_weights": True, "snug_cuff": True,
             "tailor_suit": {"upper_back_flat": 0.042, "shoulder_slope": 0.015, "deltoid_in": 0.016, "waist_out": 0.024, "lapel_relief": 0.0042},
             "recolor": [{"sel": "blue", "to": CHARCOAL, "vmax": 0.5}, {"sel": "light", "to": (0.90, 0.91, 0.92), "v": 0.5, "s": 0.4},
                         {"sel": "red", "to": (0.07, 0.11, 0.26)}]},
            {"asset": "shoes04", "mat": "dress_shoe_black", "kind": "shoes", "res": 256},
        ],
        "pose": {"weight_shift": 0.018, "clavicle_z": -0.055,
                 "arm_l": {"out": 0.082, "back": 0.03, "bend": 0.18, "palm_back": 0.62, "curl": (0.34, 0.42, 0.50, 0.58), "spread": -0.14, "thumb": 0.34},
                 "arm_r": {"out": 0.082, "back": 0.03, "bend": 0.20, "palm_back": 0.62, "curl": (0.24, 0.30, 0.36, 0.44), "spread": -0.12, "thumb": 0.28},
                 "leg_l": {"out": 0.032, "toe_out": 0.14},
                 "leg_r": {"out": 0.032, "toe_out": 0.14}},
    },
    {   # White associate, mid 40s, slim tailored slate suit, auburn hair, glasses, burgundy tie.
        "name": "investor_exec_m2", "key": "exec_m2", "skin_key": "auburn", "height": 1.77, "seated": True,
        "macro": {"gender": 1.0, "age": 0.655, "muscle": 0.46, "weight": 0.34, "proportions": 0.68, "race": _race(c=1.0)},
        "details": {"head-triangular": 0.45, "nose-scale-horiz-decr": 0.35, "nose-greek-incr": 0.3, "chin-width-decr": 0.35,
                    "lr-cheek-volume-decr": 0.4, "measure-neck-circ-decr": 0.32, "forehead-scale-vert-incr": 0.3,
                    "measure-shoulder-dist-incr": 0.14, "torso-vshape-incr": 0.12, "lr-upperarm-shoulder-muscle-incr": 0.12,
                    "head-scale-horiz-decr": 0.08, "head-scale-vert-decr": 0.10},
        "skin": "toigo_light_skin_male_freckles", "skin_relief": "standard", "eyes": "green",
        "brows": "eyebrow005", "brow_gain": 0.9, "hair": {"asset": "short02", "color": "auburn", "scalp": 0.8},
        "garments": [
            {"asset": "toigo_male_suit_tie_and_jacket", "mat": "suit_slate", "subdiv": 1, "cull": False, "res": 1024, "normal_res": 512,
             "tailored_shoulders": {"lift": 0.007, "out": 0.004},
             "recolor": [{"sel": "dark", "to": SLATE, "v": 0.45}, {"sel": "light", "to": (0.66, 0.76, 0.88), "v": 0.6, "s": 0.3},
                         {"sel": "warm", "to": (0.30, 0.05, 0.08), "s": 0.3}, {"sel": "red", "to": (0.30, 0.05, 0.08)}]},
            {"asset": "shoes04", "mat": "dress_shoe_black", "kind": "shoes", "res": 256},
            {"asset": "frankyaye_glasses_library_male", "mat": "glasses_frame", "kind": "glasses", "color": (0.05, 0.04, 0.04)},
        ],
        # Associate: turned toward the speaker, right hand loose on the table, left hand in his lap.
        "pose": {"lean": 0.03, "turn": 0.16, "tilt": 0.035, "head_tilt": 0.05,
                 "arm_l": {"rest": "lap", "curl": (0.40, 0.50, 0.58, 0.64), "spread": -0.06, "thumb": 0.25},
                 "arm_r": {"wrist_game": (-0.13, 0.80, 0.30), "hand_in": 0.55, "roll": 0.45, "elbow_out": 0.55,
                           "curl": (0.50, 0.62, 0.70, 0.76), "spread": -0.07, "thumb": 0.3}},
    },
    {   # Female managing director / HR director (Linda Marsh), mid 40s, chestnut bob, structured navy blazer suit, warm natural face modeling.
        "name": "investor_exec_f", "key": "exec_f", "skin_key": "exec_f", "height": 1.59, "seated": True,
        "macro": {"gender": 0.0, "age": 0.64, "muscle": 0.48, "weight": 0.44, "proportions": 0.72, "cupsize": 0.45,
                  "race": _race(c=0.85, a=0.15)},
        "details": {"head-oval": 0.4, "lr-cheek-bones-incr": 0.36, "chin-width-decr": 0.22,
                    "lr-eye-height2-decr": 0.28,
                    "measure-shoulder-dist-incr": 0.18, "lr-upperarm-shoulder-muscle-incr": 0.12,
                    "head-scale-horiz-decr": 0.08, "head-scale-vert-decr": 0.08, "head-scale-depth-decr": 0.06},
        "skin": "middleage_caucasian_female", "skin_tint": (0.96, 0.855, 0.785), "skin_gamma": 1.25, "skin_sat": 1.12,
        "skin_relief": "standard", "face_warmth": True, "eyelid_drop": 0.0017, "eyes": "brown",
        "brows": "eyebrow002", "brow_gain": 0.95, "hair": {"asset": "toigo_curled_under_bob", "color": "chestnut", "scalp": 0.8},
        "garments": [
            {"asset": "toigo_female_suit", "mat": "suit_navy", "weld_seams": 0.002, "subdiv": 1, "cull": False, "res": 1024, "normal_res": 512,
             "normal_strength": 0.35, "roughness": 0.86, "specular": 0.14,
             "tailored_shoulders": {"lift": 0.008, "out": 0.005},
             "recolor": [{"sel": "dark", "v": 0.55, "to": NAVY}, {"sel": "light", "v": 0.60, "s": 0.25, "to": (0.93, 0.91, 0.87)}]},
            {"asset": "mindfront_shoes_oxford_female", "mat": "dress_shoe_f", "kind": "shoes", "res": 256},
        ],
        # Managing director: leaning in on her forearms, right hand resting softly near the left.
        "pose": {"lean": 0.10, "turn": -0.06, "head_tilt": -0.05,
                 "arm_l": {"wrist_game": (0.060, 0.80, 0.27), "hand_in": 1.25, "elbow_out": 0.75, "rest_y": 0.764,
                           "curl": (0.18, 0.24, 0.28, 0.34), "spread": -0.10, "thumb": 0.18},
                 "arm_r": {"wrist_game": (-0.075, 0.80, 0.30), "hand_in": 1.35, "elbow_out": 0.75, "rest_y": 0.778,
                           "curl": (0.20, 0.26, 0.30, 0.36), "spread": -0.10, "thumb": 0.20}},
    },
]


def build_all(cw, only=None):
    """Build the archetypes into the current scene. Returns the per-character report dicts."""
    mpfb()
    # "full" is the per-character build (2K face region, 2K garments). "web" is the light combined
    # crew_workers.glb the game loads today.
    full = os.environ.get("EPIPHANY_CREW_LOD", "web") == "full"
    shared = {"face_res": (4096, 2048) if full else (1024, 512), "skin_res": 2048 if full else 512,
              "q_face": 88 if full else 80, "q_skin": 86 if full else 76, "tex_scale": 2 if full else 1}
    out = []
    for spec in SPECS:
        if only and spec["name"] not in only:
            continue
        out.append(build_character(spec, cw, shared))
    return out
