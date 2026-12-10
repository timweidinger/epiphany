# Proof renders for the first-person hand grips: poses fp_hands.glb and renders clay (Workbench) or Cycles views
# with proxy props, orbit views or the player's first-person view (FP=1). Shot specs live in poses.json here.
# Usage: tools/proofs/fp_hands/run.sh <names,comma> [side]   (env FP, CYCLES, SPP, TW, TH, TAG, VIEWS, TILE, CLOSE)
#   or:  blender -b -P fpp.py -- <glb> <poses.json> <outdir> <names,comma> [side]
import sys, os, json, math
import bpy, bmesh
import numpy as np
from mathutils import Vector, Quaternion, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
GLB, POSES, OUT, NAMES = argv[0], argv[1], argv[2], argv[3].split(",")
SIDE = argv[4] if len(argv) > 4 else "r"
os.makedirs(OUT, exist_ok=True)
poses = json.load(open(POSES))

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
body = next(o for o in bpy.data.objects if o.type == "MESH" and "cuff" not in o.name and o.find_armature() == arm)
for o in bpy.data.objects:
    if o.type == "MESH" and "cuff" in o.name and not os.environ.get("CYCLES"):
        o.hide_render = True
# drop hair cards for clay renders
hair_idx = [i for i, m in enumerate(body.data.materials) if m and "hair" in m.name]
bm = bmesh.new(); bm.from_mesh(body.data)
if not os.environ.get("CYCLES"):
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in hair_idx], context="FACES")
_other = [v for v in bm.verts if (v.co.x > 0) == (SIDE == "r")]
bmesh.ops.delete(bm, geom=_other, context="VERTS")
bm.to_mesh(body.data); bm.free()
AW = arm.matrix_world


def B(n):
    return n + "_" + SIDE


def head(n):
    return arm.data.bones[B(n)].head_local.copy()


def phead(n):
    return arm.pose.bones[B(n)].head.copy()


# vertex centroids per distal bone, for the distal direction
vg = {g.index: g.name for g in body.vertex_groups}
acc = {}
for v in body.data.vertices:
    if not v.groups:
        continue
    g = max(v.groups, key=lambda g: g.weight)
    nm = vg[g.group]
    if nm.endswith("_3_" + SIDE) and g.weight > 0.6:
        acc.setdefault(nm, []).append(Vector(v.co))
cent = {k: sum(v, Vector()) / len(v) for k, v in acc.items()}

W, K2, K5 = head("wrist"), head("finger2_1"), head("finger5_1")
MID = (K2 + K5) * 0.5
ALONG = (MID - W).normalized()
LAT = (K2 - K5); LAT = (LAT - ALONG * LAT.dot(ALONG)).normalized()   # toward the thumb side
N = ALONG.cross(LAT).normalized()
tip3 = cent[B("finger3_3")]
if (tip3 - head("finger3_1")).dot(N) < 0:   # palmar side is where the bind curl puts the tips
    N = -N
print("FRAME", SIDE, "along", tuple(round(c, 3) for c in ALONG), "lat", tuple(round(c, 3) for c in LAT), "palm", tuple(round(c, 3) for c in N))

META = {2: "metacarpal1", 3: "metacarpal2", 4: "metacarpal3", 5: "metacarpal4"}
FN = {"index": 2, "middle": 3, "ring": 4, "pinky": 5}


def ang(u, v, h):
    return math.degrees(math.atan2(u.cross(v).dot(h), u.dot(v)))


HINGE = {}
JHINGE = {}
# Flexed fingers converge toward the base of the thumb: each finger flexes in the plane that holds its
# proximal phalanx and the direction from its knuckle to a point under the thenar base.
CONV = W + ALONG * 0.025 + LAT * 0.022 + N * 0.03
for _f in (2, 3, 4, 5):
    _j1, _j2 = head(f"finger{_f}_1"), head(f"finger{_f}_2")
    _u = (_j2 - _j1).normalized()
    _h = _u.cross((CONV - _j1).normalized()).normalized()
    _ref = _u.cross(N).normalized()
    if _h.dot(_ref) < 0:
        _h = -_h
    HINGE[_f] = _h
    _j3, _t = head(f"finger{_f}_3"), cent[B(f"finger{_f}_3")]
    _segs = [(_j2 - _j1).normalized(), (_j3 - _j2).normalized(), (_t - _j3).normalized()]
    JH = [_h]
    for _k in (0, 1):
        _c = _segs[_k].cross(_segs[_k + 1])
        _hk = _c.normalized() if _c.length > 0.12 else _h
        if _hk.dot(_h) < 0:
            _hk = -_hk
        JH.append(_hk)
    JHINGE[_f] = JH
    print("HINGE_DEV", _f, [round(math.degrees(x.angle(_ref)), 1) for x in JH])


def spread_of(H, f):
    u = H(f"finger{f}_2") - H(f"finger{f}_1"); m = H("finger3_2") - H("finger3_1")
    u = u - N * u.dot(N); m = m - N * m.dot(N)
    a = math.degrees(m.angle(u))
    return a if (u - m).dot(LAT) * (1 if f == 2 else -1) > 0 else -a


def measure(posed=False):
    H = phead if posed else head
    out = {}
    for fname, f in FN.items():
        j1, j2, j3 = H(f"finger{f}_1"), H(f"finger{f}_2"), H(f"finger{f}_3")
        m = H(META[f])
        if posed:
            pb = arm.pose.bones[B(f"finger{f}_3")]
            t = pb.matrix @ arm.data.bones[B(f"finger{f}_3")].matrix_local.inverted() @ cent[B(f"finger{f}_3")]
        else:
            t = cent[B(f"finger{f}_3")]
        u0, u1, u2, u3 = (j1 - m), (j2 - j1), (j3 - j2), (t - j3)
        h = HINGE[f] if not posed else (arm.pose.bones[B(f"finger{f}_1")].matrix.to_quaternion() @ arm.data.bones[B(f"finger{f}_1")].matrix_local.to_quaternion().inverted()) @ HINGE[f]
        out[fname] = [round(ang(u0, u1, h), 1), round(ang(u1, u2, h), 1), round(ang(u2, u3, h), 1)] + ([round(spread_of(H, f), 1)] if f != 3 else [])
    return out


REST = measure()
print("REST_ANGLES", json.dumps(REST))


def rotate_world(name, q):
    pb = arm.pose.bones[B(name)]
    mat = pb.matrix.copy(); hd = mat.translation.copy()
    pb.matrix = Matrix.Translation(hd) @ q.to_matrix().to_4x4() @ Matrix.Translation(-hd) @ mat
    bpy.context.view_layer.update()


def clear():
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def apply(p):
    clear()
    if p.get("bind"):
        return
    # palm cup: ring and pinky metacarpals roll toward the palm about the hand's long axis
    cup = math.radians(p.get("cup", 0.0))
    for f, k in ((4, 0.55), (5, 1.0)):
        rotate_world(META[f], Quaternion(ALONG, -cup * k if SIDE == "r" else cup * k))
    for fname, f in FN.items():
        tgt = p["fingers"][fname]
        h = HINGE[f]
        q_parent = arm.pose.bones[B(META[f])].matrix.to_quaternion() @ arm.data.bones[B(META[f])].matrix_local.to_quaternion().inverted()
        nn = q_parent @ N
        hh = q_parent @ h
        sp = math.radians(p["spread"][fname] - REST[fname][3]) if fname in p.get("spread", {}) else 0.0
        # positive spread fans away from the middle finger; the thumb side is +LAT
        if sp:
            # rotate about the palm normal so the finger moves away from the middle finger
            u = (q_parent @ (head(f"finger{f}_2") - head(f"finger{f}_1"))).normalized()
            away = (LAT if f == 2 else -LAT)
            ax = nn if u.cross(away).dot(nn) > 0 else -nn
            q = Quaternion(ax, sp)
            rotate_world(f"finger{f}_1", q); hh = q @ hh
        twist = math.radians(p.get("twist", {}).get(fname, 0.0))
        for seg in (1, 2, 3):
            d = math.radians(tgt[seg - 1] - REST[fname][seg - 1])
            if seg == 1:
                ax = hh
            else:
                par = f"finger{f}_{seg - 1}"
                qd = arm.pose.bones[B(par)].matrix.to_quaternion() @ arm.data.bones[B(par)].matrix_local.to_quaternion().inverted()
                ax = qd @ JHINGE[f][seg - 1]
            rotate_world(f"finger{f}_{seg}", Quaternion(ax, d))
    th = dict(p.get("thumb", {}))
    if p.get("solve_thumb"):
        th = solve_thumb(th, p["solve_thumb"])
        p["thumb"] = th
        print("SOLVED", json.dumps(th))
    apply_thumb(th)


def pad(bn, toward):
    """Approximate finger pad: posed distal centroid moved 5 mm toward a world direction."""
    pb = arm.pose.bones[B(bn)]
    c = pb.matrix @ arm.data.bones[B(bn)].matrix_local.inverted() @ cent[B(bn)]
    return c


def solve_thumb(th0, spec):
    """Grid search over thumb angles near th0 so the thumb pad sits spec['gap'] m from the target finger pad."""
    tgt_bn = {"index": "finger2_3", "middle": "finger3_3"}[spec.get("target", "index")]
    best = None
    rng = spec.get("range", 20)
    steps = [-rng, -rng / 2, 0, rng / 2, rng]
    for da in steps:
        for do in steps:
            for dm in (-10, 0, 10, 20):
                for di in (-10, 0, 10, 20):
                    th = {"abd": th0.get("abd", 0) + da, "opp": th0.get("opp", 0) + do, "roll": th0.get("roll", 0),
                          "mcp": th0.get("mcp", 0) + dm, "ip": th0.get("ip", 0) + di}
                    apply_thumb(th)
                    d = (pad("finger1_3", None) - pad(tgt_bn, None)).length
                    cost = abs(d - spec["gap"]) * 1000 + 0.02 * (abs(da) + abs(do) + abs(dm) + abs(di))
                    if best is None or cost < best[0]:
                        best = (cost, th, d)
    print("SOLVE_COST", round(best[0], 2), "dist_mm", round(best[2] * 1000, 1))
    return best[1]


def apply_thumb(th):
    for seg in (1, 2, 3):
        arm.pose.bones[B(f"finger1_{seg}")].matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    t1 = (head("finger1_2") - head("finger1_1")).normalized()
    # base: palmar abduction (thumb leaves the palm plane toward the palm side), opposition (swings toward the pinky), roll
    abd_axis = t1.cross(N).normalized()
    rotate_world("finger1_1", Quaternion(abd_axis, math.radians(th.get("abd", 0.0))))
    q1 = arm.pose.bones[B("finger1_1")].matrix.to_quaternion() @ arm.data.bones[B("finger1_1")].matrix_local.to_quaternion().inverted()
    rotate_world("finger1_1", Quaternion(N, -math.radians(th.get("opp", 0.0)) * (1 if SIDE == "r" else -1) * (1 if ALONG.cross(LAT).dot(N) > 0 else -1)))
    q1 = arm.pose.bones[B("finger1_1")].matrix.to_quaternion() @ arm.data.bones[B("finger1_1")].matrix_local.to_quaternion().inverted()
    t1p = q1 @ t1
    rotate_world("finger1_1", Quaternion(t1p, math.radians(th.get("roll", 0.0)) * (1 if SIDE == "r" else -1)))
    q1 = arm.pose.bones[B("finger1_1")].matrix.to_quaternion() @ arm.data.bones[B("finger1_1")].matrix_local.to_quaternion().inverted()
    t2 = (head("finger1_3") - head("finger1_2")).normalized()
    ht = t2.cross(K2 - head("finger1_2")).normalized()
    ht = q1 @ ht
    rotate_world("finger1_2", Quaternion(ht, math.radians(th.get("mcp", 0.0))))
    rotate_world("finger1_3", Quaternion(ht, math.radians(th.get("ip", 0.0))))


def frame_point(o):
    """hand-frame offset (palm, along, lat) in meters from the knuckle midpoint -> armature space"""
    return MID + N * o[0] + ALONG * o[1] + LAT * o[2]


def frame_dir(d):
    return (N * d[0] + ALONG * d[1] + LAT * d[2]).normalized()


def add_prop(pr):
    for o in [o for o in bpy.data.objects if o.name.startswith("prop")]:
        bpy.data.objects.remove(o)
    if not pr:
        return
    for i, part in enumerate(pr if isinstance(pr, list) else [pr]):
        _add_one(part, pr[0] if isinstance(pr, list) else pr)


def _add_one(pr, first):
    if pr.get("same_as_first"):
        q = dict(first); q.update(pr); q.pop("same_as_first"); q.pop("at_pads", None)
        ax = frame_dir(first["axis"]); c0 = frame_point(first["at"]) + ax * pr.get("shift", 0.0)
        d = c0 - MID
        q["at"] = [d.dot(N), d.dot(ALONG), d.dot(LAT)]
        pr = q
    if pr.get("at_pads"):
        pts = [pad(b, None) for b in pr["at_pads"]]
        c0 = sum(pts, Vector()) / len(pts)
        d = c0 - MID
        pr["at"] = [d.dot(N) + pr.get("nudge", [0, 0, 0])[0], d.dot(ALONG) + pr.get("nudge", [0, 0, 0])[1], d.dot(LAT) + pr.get("nudge", [0, 0, 0])[2]]
        print("PADS_AT", [round(x * 1000, 1) for x in pr["at"]])
    loc = AW @ handm()[0] @ frame_point(pr["at"])
    if pr["kind"] == "cyl":
        bpy.ops.mesh.primitive_cylinder_add(radius=pr["r"], depth=pr["len"], vertices=40, location=loc)
    elif pr["kind"] == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=pr["R"], minor_radius=pr["r"], location=loc)
    elif pr["kind"] == "box2":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        o = bpy.context.active_object; o.name = "prop"; o.scale = pr["size"]
        R3 = AW.to_3x3() @ handm()[1]
        x = (R3 @ frame_dir(pr["x"])).normalized(); z = (R3 @ frame_dir(pr["z"])).normalized()
        z = (z - x * z.dot(x)).normalized()
        o.rotation_euler = Matrix((x, z.cross(x), z)).transposed().to_euler()
        if os.environ.get("CYCLES"):
            o.data.materials.append(MAT_PAPER if pr.get("paper") else MAT_WOOD)
        return
    elif pr["kind"] == "box":
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        bpy.context.active_object.scale = pr["size"]
    o = bpy.context.active_object; o.name = "prop"
    if os.environ.get("CYCLES"):
        o.data.materials.append(MAT_STEEL); bpy.ops.object.shade_smooth()
    ax = AW.to_3x3() @ handm()[1] @ frame_dir(pr["axis"])
    o.rotation_euler = ax.to_track_quat("Z", "Y").to_euler()
    if pr["kind"] == "box":
        up = AW.to_3x3() @ frame_dir(pr.get("up", [1, 0, 0]))
        o.rotation_euler = Matrix((ax.cross(up).normalized(), up, ax)).transposed().to_euler() if False else o.rotation_euler


sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading
sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (0.78, 0.6, 0.5); sh.show_cavity = True; sh.cavity_type = "BOTH"
sh.show_shadows = True
sc.display.render_aa = "8"; T = int(os.environ.get("TILE", "380")); sc.render.resolution_x = sc.render.resolution_y = T
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (0.3, 0.32, 0.35)
cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.lens = float(os.environ.get('LENS','85')); cd.clip_start = 0.001
tiles = []
TW, TH = int(os.environ.get("TW", "640")), int(os.environ.get("TH", "360"))
if os.environ.get("CYCLES"):
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = int(os.environ.get("SPP", "32"))
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.32, 0.31, 0.30, 1.0)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.5; sun.data.angle = math.radians(6); sun.rotation_euler = (math.radians(-55), math.radians(25), math.radians(15))
    sun.data.color = (1.0, 0.93, 0.85)
    for m in body.data.materials:
        if m and m.use_nodes and "hair" in m.name:
            nt = m.node_tree; bs = nt.nodes.get("Principled BSDF")
            img = next((n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.name.lower().find("norm") < 0), None)
            print("HAIRMAT", m.name, [n.type for n in nt.nodes], bool(bs and bs.inputs["Alpha"].is_linked))
            if bs and img and not bs.inputs["Alpha"].is_linked:
                nt.links.new(img.outputs["Alpha"], bs.inputs["Alpha"])
        if m and m.use_nodes and "skin" in m.name:
            bs = m.node_tree.nodes.get("Principled BSDF")
            if bs:
                bs.inputs["Subsurface Weight"].default_value = 1.0
                bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
                bs.inputs["Subsurface Scale"].default_value = 0.0025
    MAT_WOOD = bpy.data.materials.new("wood"); MAT_WOOD.diffuse_color = (0.30, 0.20, 0.12, 1)
    MAT_WOOD.use_nodes = True; MAT_WOOD.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.20, 0.12, 1)
    MAT_WOOD.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    MAT_PAPER = bpy.data.materials.new("paper"); MAT_PAPER.use_nodes = True
    MAT_PAPER.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.78, 0.75, 0.68, 1)
    MAT_STEEL = bpy.data.materials.new("steel"); MAT_STEEL.use_nodes = True
    _b = MAT_STEEL.node_tree.nodes["Principled BSDF"]; _b.inputs["Base Color"].default_value = (0.62, 0.62, 0.64, 1)
    _b.inputs["Metallic"].default_value = 1.0; _b.inputs["Roughness"].default_value = 0.32

if os.environ.get("FP"):
    sc.render.resolution_x, sc.render.resolution_y = TW, TH
    cd.sensor_fit = "VERTICAL"; cd.angle_y = math.radians(56); cd.clip_start = 0.03


def shot(tgt, off):
    cam.location = tgt + off
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, "_t.png"); bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath); a = np.empty(T * T * 4, np.float32); im.pixels.foreach_get(a)
    tiles.append(a.reshape(T, T, 4)); bpy.data.images.remove(im)


FA = (head("wrist") - head("lowerarm01")).normalized()


def place_arm(pl):
    """Put the arm so the wrist sits at pl['wrist'] in camera space (camera at origin looking down -Z, +Y up),
    the forearm points along pl['fore'] and the palm faces pl['palm']."""
    def frame(a, b):
        a = Vector(a).normalized(); b = Vector(b); b = (b - a * b.dot(a)).normalized()
        return Matrix((a, b, a.cross(b))).transposed()
    R = frame(pl["fore"], pl["palm"]) @ frame(FA, N).inverted()
    M = R.to_4x4()
    M.translation = Matrix.Rotation(math.radians(pl.get("cam_pitch", 0.0)), 3, "X") @ Vector(pl["wrist"]) - R @ head("wrist")
    arm.matrix_world = M
    bpy.context.view_layer.update()


def place_by_object(p):
    """Solve the arm transform so the first prop sits at obj.pos with its axis along obj.axis (camera space);
    obj.second gives where the palm normal (or, for flat, the finger direction) should point."""
    pr = p["prop"][0] if isinstance(p["prop"], list) else p["prop"]
    ob = p["obj"]
    arm.matrix_world = Matrix.Identity(4); bpy.context.view_layer.update()
    apply(p)  # pad-placed props need the posed hand
    if pr.get("at_pads"):
        pts = [pad(b, None) for b in pr["at_pads"]]
        d = sum(pts, Vector()) / len(pts) - MID
        n_ = pr.get("nudge", [0, 0, 0])
        pr["at"] = [d.dot(N) + n_[0], d.dot(ALONG) + n_[1], d.dot(LAT) + n_[2]]
        pr.pop("at_pads")
    a1 = frame_dir(pr["axis"])
    b1 = ALONG if ob.get("second_is") == "along" else N
    def frame(a, b):
        a = Vector(a).normalized(); b = Vector(b); b = (b - a * b.dot(a)).normalized()
        return Matrix((a, b, a.cross(b))).transposed()
    Rp = Matrix.Rotation(math.radians(p.get("cam_pitch", 0.0)), 3, "X")
    global WRIST_Q, OBJ_POS
    WRIST_Q = Quaternion()
    OBJ_POS = Vector(ob["pos_world"]) if "pos_world" in ob else Rp @ Vector(ob["pos"])
    if "second" in ob:
        R = frame(ob["axis"], ob["second"]) @ frame(a1, b1).inverted()
        M = R.to_4x4(); M.translation = Rp @ Vector(ob["pos"]) - R @ frame_point(pr["at"])
        arm.matrix_world = M; bpy.context.view_layer.update()
        return
    # The object fixes the hand. The forearm points from the elbow (below the frame) to the wrist; its roll
    # (pronation) is chosen to leave the smallest wrist bend, and the rest is bent at the wrist.
    shoulder = Vector(ob.get("shoulder", [0.19, -0.24, 0.06]))
    UPPER, FORE = 0.30, 0.27
    W0 = head("wrist")
    cam_dir = OBJ_POS.normalized()

    def elbow_for(wr):
        sw = wr - shoulder
        d = min(sw.length, (UPPER + FORE) * 0.999)
        n = sw.normalized()
        a_ = (UPPER * UPPER - FORE * FORE + d * d) / (2 * d)
        hh = math.sqrt(max(UPPER * UPPER - a_ * a_, 0.0))
        pole = Vector((0.45, -1.0, 0.15)); pole = (pole - n * pole.dot(n)).normalized()
        return shoulder + n * a_ + pole * hh, sw.length

    WMAX = ob.get("wrist_max", 40)   # extension (positive flex here bends the back of the hand up)
    FMAX = ob.get("flex_max", 45)
    TMAX = ob.get("bend_max", 35)
    HAX = (MID - W0).normalized()
    print("BIND_WRIST_BEND", round(math.degrees(FA.angle(HAX)), 1))
    RISE = ob.get("rise_max", 0.55)  # forearm may climb at most this much per meter toward the hand
    axes = []
    tmax = ob.get("tilt_max", 0)
    base = Vector(ob["axis"]).normalized()
    axes.append((base, 0))
    for tdeg in [t for t in (10, 20, 30) if t <= tmax]:
        pp_ = base.orthogonal().normalized()
        for az in range(8):
            tilt_axis = Quaternion(base, math.radians(45 * az)) @ pp_
            axes.append((Quaternion(tilt_axis, math.radians(tdeg)) @ base, tdeg))
    best = None
    for ax0, tdeg in axes:
        for flip in ((1,) if ob.get("no_flip") else (1, -1)):
            ax = ax0 * flip
            perp = ax.orthogonal().normalized()
            for k in range(72):
                sec = Quaternion(ax, math.radians(5 * k)) @ perp
                Rk = (frame(ax, sec) @ frame(a1, b1).inverted()).to_quaternion()
                wrist = OBJ_POS - Rk @ frame_point(pr["at"]) + Rk @ W0
                elbow, reach = elbow_for(wrist)
                F_ = (wrist - elbow).normalized()
                R0 = FA.rotation_difference(F_)
                vis = max(0.0, (Rk @ N).dot(cam_dir)) * ob.get("visible", 0)
                if "palm_toward" in ob:
                    vis += math.degrees((Rk @ N).angle(Vector(ob["palm_toward"]).normalized())) / 60.0 * ob.get("palm_weight", 1.0)
                for j in range(24):
                    Rf = Quaternion(F_, math.radians(15 * j)) @ R0
                    Q = Rf.inverted() @ Rk
                    v = Vector((Q.x, Q.y, Q.z)); pr_ = FA * v.dot(FA)
                    tw_ = Quaternion((Q.w, pr_.x, pr_.y, pr_.z)).normalized()
                    sw = Q @ tw_.inverted()
                    twist = math.degrees(tw_.angle); twist = min(twist, 360 - twist)
                    sa = sw.axis * math.degrees(sw.angle)
                    flex = sa.dot(LAT); dev = sa.dot(N)
                    bend = math.degrees((Rf @ FA).angle(Rk @ HAX))
                    c = (max(0, bend - TMAX) * 10 + max(0, flex - WMAX) * 8 + max(0, -flex - FMAX) * 8 + max(0, abs(dev) - 15) * 6 + max(0, twist - 5) * 6
                         + 40 * max(0.0, F_.y - RISE)
                         + 0.05 * (abs(flex) + abs(dev)) + 0.3 * tdeg + 60 * vis
                         + 200 * max(0.0, reach - (UPPER + FORE) * 0.98))
                    if best is None or c < best[0]:
                        best = (c, Rk, Rf, Q, flex, dev, twist, wrist, bend)
    c, Rk, Rf, Q, flex, dev, twist, wrist, bend = best
    print("BEND", name, round(bend, 1))
    WRIST_Q = Q
    # the forearm is rigid from the elbow to the wrist; keep it on the wrist
    M = Rf.to_matrix().to_4x4(); M.translation = wrist - Rf @ W0
    arm.matrix_world = M; bpy.context.view_layer.update()
    print("WRIST", name, "flex", round(flex, 1), "dev", round(dev, 1), "twist", round(twist, 1), "cost", round(c, 1))


def bend_wrist():
    if WRIST_Q is not None and WRIST_Q.angle > 1e-6:
        rotate_world("wrist", WRIST_Q)


def handm():
    q = WRIST_Q if WRIST_Q is not None else Quaternion()
    W0 = head("wrist")
    return Matrix.Translation(W0) @ q.to_matrix().to_4x4() @ Matrix.Translation(-W0), q.to_matrix()


WRIST_Q = None


def add_scene(p):
    for o in [o for o in bpy.data.objects if o.name.startswith("scn")]:
        bpy.data.objects.remove(o)
    for b in p.get("scene", []):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=b["pos"])
        o = bpy.context.active_object; o.name = "scn"; o.scale = b["size"]
        if os.environ.get("CYCLES"):
            o.data.materials.append(MAT_WOOD); o.rotation_euler = [math.radians(x) for x in b.get("rot", [0, 0, 0])]


def snapshot_mirror(tag):
    dg = bpy.context.evaluated_depsgraph_get()
    S_ = Matrix.Scale(-1, 4, Vector((1, 0, 0)))
    for src in [body] + [o for o in bpy.data.objects if o.type == "MESH" and "cuff" in o.name and not o.name.startswith("mirror") and not o.hide_render] + [o for o in bpy.data.objects if o.name.startswith("prop")]:
        me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
        ob = bpy.data.objects.new("mirror_" + tag + src.name, me); sc.collection.objects.link(ob)
        ob.matrix_world = S_ @ src.matrix_world


DEFAULT_PLACE = {"wrist": [0.13, -0.13, -0.36], "fore": [-0.30, 0.25, -1.0], "palm": [-1.0, -0.15, 0.0]}
VIEWS = os.environ.get("VIEWS", "back,palm,thumb,fp").split(",")
results = {}
for name in NAMES:
    p = json.loads(json.dumps(poses[name]))
    WRIST_Q = None
    for o in [o for o in bpy.data.objects if o.name.startswith("mirror")]:
        bpy.data.objects.remove(o)
    if os.environ.get("FP"):
        add_scene(p)
        if p.get("left"):
            lp = json.loads(json.dumps(poses[p["left"]]))
            place_by_object(lp); AW = arm.matrix_world.copy(); apply(lp); bend_wrist(); add_prop(lp.get("prop"))
            snapshot_mirror("L")
        if p.get("obj"):
            place_by_object(p)
        else:
            place_arm(p.get("place", DEFAULT_PLACE))
        AW = arm.matrix_world.copy()
    apply(p)
    bend_wrist()
    if os.environ.get("FP"):
        _C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
        _pb = arm.pose.bones["wrist_r"]
        _d = _pb.matrix.to_3x3() @ arm.data.bones["wrist_r"].matrix_local.to_3x3().inverted()
        _q = (arm.matrix_world.to_3x3() @ _d @ _C.transposed()).to_quaternion()
        _w = arm.matrix_world @ _pb.head
        _k = arm.pose.bones["metacarpal2_r"]
        _rest = _C @ (arm.data.bones["metacarpal2_r"].head_local - arm.data.bones["wrist_r"].head_local)
        _pred = _w + _q @ _rest
        print("HOLDCHK_MM", round((_pred - arm.matrix_world @ _k.head).length * 1000, 3))
        print("HOLDREC", json.dumps({"name": name, "pos": [round(x, 4) for x in _w], "quat": [round(_q.x, 5), round(_q.y, 5), round(_q.z, 5), round(_q.w, 5)]}))
    if os.environ.get("FP"):
        _dg = bpy.context.evaluated_depsgraph_get(); _me = body.evaluated_get(_dg).data
        _a = np.empty(len(_me.vertices) * 3, np.float32); _me.vertices.foreach_get("co", _a)
        _a = _a.reshape(-1, 3) @ np.array(body.matrix_world.to_3x3()).T + np.array(body.matrix_world.translation)
        print("NEAR_MM", name, round(float(np.linalg.norm(_a, axis=1).min()) * 1000))
    add_prop(p.get("prop"))
    results[name] = measure(posed=True)
    def _hf(bn):
        pb = arm.pose.bones[B(bn)]
        q = pb.matrix @ arm.data.bones[B(bn)].matrix_local.inverted() @ cent[B(bn)]
        d = q - MID
        return [round(d.dot(N) * 1000), round(d.dot(ALONG) * 1000), round(d.dot(LAT) * 1000)]
    print("PADS", name, "thumb", _hf("finger1_3"), "index", _hf("finger2_3"), "middle", _hf("finger3_3"))
    c = AW @ (MID - ALONG * 0.035 + N * 0.02)
    n, a, l = AW.to_3x3() @ N, AW.to_3x3() @ ALONG, AW.to_3x3() @ LAT
    d = 0.42
    offs = {"back": -n * d + a * 0.05, "palm": n * d + a * 0.05, "thumb": l * d + n * 0.08,
            "fp": (-a * 0.8 - n * 0.55 + l * 0.15).normalized() * d, "tips": (a * 0.8 - n * 0.3).normalized() * d,
            "pinky": -l * d + n * 0.08}
    if os.environ.get("MARKERS"):
        for o in [o for o in bpy.data.objects if o.name.startswith("mk")]:
            bpy.data.objects.remove(o)
        for pb in arm.pose.bones:
            if pb.name.endswith("_" + SIDE) and ("finger" in pb.name or "metacarpal" in pb.name or "wrist" in pb.name):
                bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0028, location=AW @ pb.head)
                bpy.context.active_object.name = "mk" + pb.name
                bpy.context.active_object.show_in_front = True
    if os.environ.get("CLOSE"):
        c = AW @ (MID + ALONG * 0.02 + N * 0.01); d = float(os.environ.get('DIST','0.45'))
        offs = {k: v.normalized() * d for k, v in offs.items()}
    if p.get("mirror"):
        dg = bpy.context.evaluated_depsgraph_get()
        S_ = Matrix.Scale(-1, 4, Vector((1, 0, 0)))
        for src in [body] + [o for o in bpy.data.objects if o.name.startswith("prop")]:
            me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
            ob = bpy.data.objects.new("mirror_" + src.name, me); sc.collection.objects.link(ob)
            ob.matrix_world = S_ @ src.matrix_world
    if os.environ.get("FP"):
        cam.location = (0, 0, 0); cam.rotation_euler = (math.radians(p.get("cam_pitch", 0.0)), 0, 0)
        sc.render.filepath = os.path.join(OUT, "_t.png"); bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(sc.render.filepath); a_ = np.empty(TW * TH * 4, np.float32); im.pixels.foreach_get(a_)
        tiles.append(a_.reshape(TH, TW, 4)); bpy.data.images.remove(im)
        continue
    for v in VIEWS:
        shot(c, offs[v])
if os.environ.get("FP"):
    cols = min(len(NAMES), 2); rows = (len(NAMES) + 1) // 2; th_, tw_ = TH, TW
else:
    cols = len(VIEWS); rows = len(NAMES); th_ = tw_ = T
M = np.zeros((rows * th_, cols * tw_, 4), np.float32); M[..., 3] = 1
for i, t in enumerate(tiles):
    M[(rows - 1 - i // cols) * th_:(rows - i // cols) * th_, (i % cols) * tw_:(i % cols + 1) * tw_] = t
mi = bpy.data.images.new("m", cols * tw_, rows * th_); mi.pixels.foreach_set(M.ravel())
tag = os.environ.get("TAG", "_".join(NAMES))[:60]
mi.filepath_raw = os.path.join(OUT, f"S_{tag}.png"); mi.file_format = "PNG"; mi.save()
print("POSED_ANGLES", json.dumps(results))
print("WROTE", mi.filepath_raw)
