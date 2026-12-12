"""
First-person hands and forearms for the Act 1 garage (not wired into the game yet).

A MakeHuman hm08 body (man of about 38, plant-floor build) cut just short of the elbow, skinned to the same
forearm, wrist and finger bones as the crew rig, with a 2K skin atlas of just the visible skin.

    BLENDER_USER_RESOURCES=/home/tim/projects/epiphany-assets/mpfb2_studio/blender_user \
        blender --background --python tools/blender/fp_hands.py

Writes assets/fp_hands.glb. Set FP_HANDS_PREVIEW=/path/prefix to also save Cycles CPU close-ups.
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
import fp_hands_cuff as cuff  # noqa: E402
import fp_hands_skin as skin  # noqa: E402
import human_poses  # noqa: E402
import mpfb2_humans as H  # noqa: E402

OUT_GLB = os.path.join(cw.REPO_ROOT, "assets", "fp_hands.glb")
SHIP_RES = int(os.environ.get("FP_HANDS_RES", "2048"))
CT_RES = SHIP_RES // 2  # curvature, thickness and cavity are smooth fields; half resolution is enough
PAINT_RES = 2 * SHIP_RES
KEEP_BONES = ("lowerarm", "wrist", "metacarpal", "finger")
CUT_FRAC = 0.06  # forearm cut, as a fraction of the forearm from the elbow (about 0.25 m from the wrist)
FOLD_LEVELS = int(os.environ.get("FP_HANDS_FOLD_LEVELS", "1"))
SPEC = {
    "name": "fp_hands", "key": "fp_hands", "skin_key": "fp_mechanic", "height": 1.80,
    "macro": {"gender": 1.0, "age": 0.60, "muscle": 0.72, "weight": 0.56, "proportions": 0.55,
              "race": {"caucasian": 1.0, "asian": 0.0, "african": 0.0}},
    # A worker's hands: thicker, slightly shorter fingers with blunter pads, and a broader hand.
    "details": {"l-lowerarm-muscle-incr": 0.5, "r-lowerarm-muscle-incr": 0.5,
                "l-hand-fingers-diameter-incr": 0.7, "r-hand-fingers-diameter-incr": 0.7,
                "l-hand-fingers-length-decr": 0.3, "r-hand-fingers-length-decr": 0.3,
                "l-hand-scale-incr": 0.2, "r-hand-scale-incr": 0.2},
    "skin": "middleage_caucasian_male", "skin_tint": (0.90, 0.80, 0.72), "skin_gamma": 1.28,
}


def skin_material(maps):
    """Downsample albedo and ORM to the shipped size and build the skin material."""
    half = lambda a: H.area_resize(a, SHIP_RES, SHIP_RES)
    albedo = H.pack_image("tex_skin_fp_hands", half(maps["albedo"]), "sRGB", quality=92)
    # The normal map stays at the paint resolution: at 2K a texel is 0.35 mm, too coarse for creases.
    # Lossless: lossy WebP kept only about 72% of the wrinkle detail.
    normal = H.pack_image("tex_skin_fp_hands_norm", maps["normal"], "Non-Color", quality=100)
    orm = H.pack_image("tex_skin_fp_hands_orm", half(maps["orm"]), "Non-Color", quality=85)
    return H._fresh_material(cw, "mat_skin_" + SPEC["skin_key"], albedo_img=albedo, normal_img=normal,
                             orm_img=orm, normal_strength=0.94, specular=0.24)


def attach_skin_ct(path, ct):
    """
    Add the skin shader map (R curvature, G thickness, B cavity, linear) to the GLB as an image and
    reference it from the skin material as extras.epiphany_skin_ct (glTF has no slot for it).
    """
    import json
    import struct
    H.pack_image("tex_skin_fp_hands_ct", ct, "Non-Color", quality=100)
    data = open(os.path.join("/tmp/epiphany_crew_tex_cache", "tex_skin_fp_hands_ct.webp"), "rb").read()
    raw = open(path, "rb").read()
    jlen = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20:20 + jlen])
    blen = struct.unpack_from("<I", raw, 20 + jlen)[0]
    binc = bytearray(raw[28 + jlen:28 + jlen + blen])
    off = (len(binc) + 3) & ~3
    binc += b"\0" * (off - len(binc)) + data
    binc += b"\0" * ((-len(binc)) % 4)
    gltf["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(data)})
    gltf["images"].append({"name": "tex_skin_fp_hands_ct", "mimeType": "image/webp", "bufferView": len(gltf["bufferViews"]) - 1})
    gltf["buffers"][0]["byteLength"] = len(binc)
    mat = next(m for m in gltf["materials"] if m["name"].startswith("mat_skin_"))
    mat.setdefault("extras", {})["epiphany_skin_ct"] = len(gltf["images"]) - 1
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binc))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(binc), 0x004E4942) + bytes(binc)
    open(path, "wb").write(out)


def curvature_thickness(part):
    """
    Skin shader data at the shipped size: R = curvature (row of the skin lookup texture, v*v*0.5 per mm),
    G = thickness (1 at 0 mm, 0 at 20 mm or more, from an inward ray along the normal), A = 1.
    """
    from mathutils import Vector as V
    from mathutils.bvhtree import BVHTree
    pos, keep = part["pos"], part["keep"]
    t = part["tri"][keep]
    vn = skin.vertex_normals(pos, part["tri"], keep, part["nrm"])
    bvh = BVHTree.FromPolygons(pos.tolist(), t.tolist(), all_triangles=True)
    thick = np.full(len(pos), 0.02, np.float32)
    for i in np.unique(t):
        o = V((pos[i] - vn[i] * 1e-4).tolist())
        hit = bvh.ray_cast(o, V((-vn[i]).tolist()), 0.02)
        if hit[0] is not None:
            thick[i] = (hit[0] - o).length
    curv = skin.curvature(pos, part["tri"], keep, part["nrm"], iters=8) / 1000.0
    # Smoothly clamp curvature and thickness so close-up fingers and the forearm border never spike red/orange.
    curv_r = np.sqrt(np.clip(curv / 0.5, 0.0, 0.14))
    thick_g = (1.0 - np.clip(thick / 0.02, 0.0, 1.0)) * 0.35
    vals = np.stack([curv_r, thick_g, np.zeros(len(pos)), np.ones(len(pos))], axis=1).astype(np.float32)
    return skin.bake_vertex_fields(CT_RES, part["uv"], part["tri"], keep, vals)


def card_part(name, kind, g, mat):
    nt = len(g["tri"])
    return {"name": name, "kind": kind, "pos": g["pos"], "tri": g["tri"], "uv": g["uv"], "nrm": g["nrm"],
            "keep": np.ones(nt, bool), "mat": np.full(nt, mat, np.int32), "extra": {}}


def hair_material():
    path = os.path.join("/tmp/epiphany_crew_tex_cache", "fp_forearm_strands.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tex = skin.strand_texture()
    img = bpy.data.images.new("fp_strands_tmp", tex.shape[1], tex.shape[0], alpha=True)
    img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(tex.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return H.build_card_material(cw, "mat_hair_card_fp_forearm", path, (0.50, 0.38, 0.27), 512, {}, quality=85)


def build_cuffs(part, bones, models):
    """Both sleeves/cuffs and their small outer-ulnar horn buttons, skinned like the nearest forearm skin vertex."""
    rng = np.random.default_rng(21)
    used = np.zeros(len(part["pos"]), bool)
    used[part["tri"][part["keep"]].ravel()] = True
    pos_l, tri_l, uv_l, src_l, shade_l, off = [], [], [], [], [], 0
    bpos_l, btri_l, buv_l, bsrc_l, bshade_l, boff = [], [], [], [], [], 0
    cuff_meta = None
    for side in ("L", "R"):
        p, t, uv, cuff_meta, cap_shade, btn = cuff.cuff_side(
            part["pos"], used, bones, side, models[side]["dorsal"], rng, lat=models[side]["lat"])
        cand = np.nonzero(used & ((part["pos"][:, 0] > 0) == (side == "L")))[0]
        cand = cand[np.linalg.norm(part["pos"][cand] - bones["wrist." + side][0], axis=1) > 0.06]
        near = np.array([cand[np.argmin(np.linalg.norm(part["pos"][cand] - q, axis=1))] for q in p])
        pos_l.append(p)
        tri_l.append(t + off)
        uv_l.append(uv)
        src_l.append(near)
        shade_l.append(cap_shade)
        off += len(p)
        # Skin the entire cuff button rigidly to the nearest forearm vertex to its center so it never stretches.
        btn_center = btn["pos"].mean(axis=0)
        btn_near = int(cand[np.argmin(np.linalg.norm(part["pos"][cand] - btn_center, axis=1))])
        bpos_l.append(btn["pos"])
        btri_l.append(btn["tri"] + boff)
        buv_l.append(btn["uv"])
        bsrc_l.append(np.full(len(btn["pos"]), btn_near, np.int64))
        bshade_l.append(btn["shade"])
        boff += len(btn["pos"])

    def _pack_soup(pl, tl, uvl, sl, shl):
        pos_a, tri_a, uv_a = np.concatenate(pl), np.concatenate(tl), np.concatenate(uvl)
        fn = np.cross(pos_a[tri_a[:, 1]] - pos_a[tri_a[:, 0]], pos_a[tri_a[:, 2]] - pos_a[tri_a[:, 0]])
        vn = np.zeros_like(pos_a)
        for j in range(3):
            np.add.at(vn, tri_a[:, j], fn)
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
        return {"pos": pos_a, "tri": tri_a, "uv": uv_a[tri_a], "nrm": vn[tri_a],
                "src": np.concatenate(sl), "cap_shade": np.concatenate(shl)}

    out = _pack_soup(pos_l, tri_l, uv_l, src_l, shade_l)
    out["cuff_meta"] = cuff_meta
    out["button"] = _pack_soup(bpos_l, btri_l, buv_l, bsrc_l, bshade_l)
    return out


def smooth_wrist_weights(part, bones, iters=3):
    """Smooth skinning weights strictly across the wrist-to-hypothenar transition band to prevent polygonal pinching."""
    pos, tri, keep = part["pos"], part["tri"], part["keep"]
    t = tri[keep]
    _, wid = np.unique(np.round(pos / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    wid = wid.ravel()
    nw = int(wid.max()) + 1
    e = np.concatenate([wid[t[:, [0, 1]]], wid[t[:, [1, 2]]], wid[t[:, [2, 0]]]])
    e = np.concatenate([e, e[:, ::-1]])
    # Determine smooth blend mask per welded vertex within +-28 mm of wrist head along the forearm axis.
    P = np.zeros((nw, 3), np.float32)
    P[wid] = pos
    mask = np.zeros(nw, np.float32)
    for side in ("L", "R"):
        W = bones["wrist." + side][0]
        E = bones["lowerarm01." + side][0]
        ax = (W - E)
        ax = ax / max(float(np.linalg.norm(ax)), 1e-9)
        sel = (P[:, 0] > 0) == (side == "L")
        rel = P - W
        s = rel @ ax
        rad = np.linalg.norm(rel - s[:, None] * ax, axis=1)
        band = np.exp(-((s - 0.004) / 0.018) ** 2) * (np.abs(s) < 0.032) * (rad < 0.055)
        mask = np.where(sel, np.maximum(mask, band.astype(np.float32)), mask)
    Wmat = np.zeros((nw, part["mw"].shape[1]), np.float32)
    Wcnt = np.zeros(nw, np.float32)
    np.add.at(Wmat, wid, part["mw"])
    np.add.at(Wcnt, wid, 1.0)
    Wmat /= np.maximum(Wcnt[:, None], 1.0)
    deg = np.zeros(nw, np.float32)
    np.add.at(deg, e[:, 0], 1.0)
    deg = np.maximum(deg, 1.0)
    for _ in range(iters):
        acc = np.zeros_like(Wmat)
        np.add.at(acc, e[:, 0], Wmat[e[:, 1]])
        avg = acc / deg[:, None]
        blend = (0.48 * mask)[:, None]
        Wmat = (1.0 - blend) * Wmat + blend * avg
    row_sum = Wmat.sum(axis=1, keepdims=True)
    good = row_sum[:, 0] > 1e-5
    Wmat[good] /= row_sum[good]
    part["mw"] = Wmat[wid].astype(part["mw"].dtype)


def cuff_material(cuff_meta):
    alb, nrm = cuff.chambray_texture(1024, cuff_meta)
    albedo = H.pack_image("tex_fp_cuff_chambray", alb, "sRGB", quality=88)
    normal = H.pack_image("tex_fp_cuff_chambray_norm", nrm, "Non-Color", quality=85)
    return H._fresh_material(cw, "mat_shirt_fp_cuff_chambray", albedo_img=albedo, normal_img=normal,
                             roughness=0.86, specular=0.28, normal_strength=1.0, double_sided=True)


def button_material():
    return H._fresh_material(cw, "mat_button_fp_horn", albedo_rgb=(0.64, 0.58, 0.49),
                             roughness=0.40, specular=0.38)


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
    part = H.capture_part(body, dg, 1.0, "skin", rig_bones, extra_groups=("fingernails",))
    bones = {}
    for pb in rig.pose.bones:
        if pb.name.startswith(KEEP_BONES):
            bones[pb.name] = (np.array(rig.matrix_world @ pb.head, np.float32),
                              np.array(rig.matrix_world @ pb.tail, np.float32))

    # Keep each arm from just short of the elbow to the fingertips, so the cut stays below a low
    # first-person frame; the rolled sleeve's upper tube starts at the same place.
    dist = -np.ones(len(part["pos"]), np.float32)
    for side, bi in ((H.LEFT, 4), (H.RIGHT, 6)):
        elbow = np.array(rig.matrix_world @ rig.pose.bones["lowerarm01." + side].head, np.float32)
        wrist = np.array(rig.matrix_world @ rig.pose.bones["wrist." + side].head, np.float32)
        axis = wrist - elbow
        length = float(np.linalg.norm(axis))
        proj = (part["pos"] - elbow) @ (axis / length)
        arm = part["w"][:, bi] > 0.5
        dist[arm] = proj[arm] - CUT_FRAC * length
    H.clip_part(part, dist)

    # clip_part appends the cut vertices (all at the forearm cut) without extending the extra groups.
    nails = np.zeros(len(part["pos"]), np.float32)
    nails[:len(part["extra"]["fingernails"])] = part["extra"]["fingernails"]
    part["extra"]["fingernails"] = nails
    # Around the joints the mesh carries the deep knuckle folds, so it is refined there first.
    for level in range(FOLD_LEVELS):
        models = {s: skin.hand_model(bones, s, part["pos"], part["extra"]["fingernails"]) for s in ("L", "R")}
        c = part["pos"][part["tri"]].mean(axis=1)
        mark = part["keep"] & (skin.fold_zone(c, models["L"]) | skin.fold_zone(c, models["R"]))
        skin.refine(part, mark)
    nails = part["extra"]["fingernails"]

    # The MakeHuman skin map gives a hand only a few hundred pixels, so the atlas supplies layout and
    # base tone only. All detail is painted at twice the shipped resolution from the 3D surface.
    part["_islands"] = H.uv_islands(part)
    base = H.build_skin_atlas(cw, SPEC, part, part["keep"].copy(), {"skin_res": PAINT_RES, "max_density": 10.0 * PAINT_RES}, layout_only=True)
    if os.environ.get("FP_HANDS_DUMP"):
        np.savez_compressed(os.environ["FP_HANDS_DUMP"], pos=part["pos"], tri=part["tri"], uv=part["uv"],
                            nrm=part["nrm"], keep=part["keep"], nails=nails, base=base,
                            bone_names=np.array(list(bones)), bone_ht=np.array(list(bones.values())))
    if os.environ.get("FP_HANDS_DUMP_ONLY"):
        sys.exit(0)
    maps = skin.paint(part["pos"], part["tri"], part["uv"], part["nrm"], part["keep"], nails, base, bones)
    skin.displace(part, maps["disp"])
    maps["ct"] = curvature_thickness(part)
    maps["ct"][..., 2] = H.area_resize(maps["cavity"][..., None], CT_RES, CT_RES)[..., 0]
    if os.environ.get("FP_HANDS_CT_PNG"):
        img = bpy.data.images.new("ct_dump", CT_RES, CT_RES)
        img.pixels.foreach_set(maps["ct"].ravel())
        img.filepath_raw = os.environ["FP_HANDS_CT_PNG"]
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
    part["mat"][:] = 0
    hc = skin.hair_cards(part["pos"], part["tri"], part["keep"], part["nrm"], maps["models"])
    hair = card_part("fp_hands_hair", "hair", hc, 1)
    cf = build_cuffs(part, bones, maps["models"])
    cuffp = card_part("fp_hands_cuff", "garment", cf, 0)
    btnp = card_part("fp_hands_cuff_button", "garment", cf["button"], 1)
    mats = [skin_material(maps), hair_material()]
    # Blend soft cuff-lip ambient occlusion onto the forearm skin so the wrist enters the sleeve organically
    # without a harsh bright-skin-vs-dark-cuff cutoff seam.
    H.bake_ao([part, hair])
    skin_col = part["col"].copy()
    H.bake_ao([part, cuffp, btnp])
    cuffp["col"] = (cuffp["col"] * cf["cap_shade"][:, None]).astype(np.float32)
    btnp["col"] = (btnp["col"] * cf["button"]["cap_shade"][:, None]).astype(np.float32)
    part["col"] = (0.50 * skin_col + 0.50 * part["col"]).astype(np.float32)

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
    smooth_wrist_weights(part, bones, iters=3)
    hair["mw"] = part["mw"][hc["src"]]
    cuffp["mw"] = part["mw"][cf["src"]]
    btnp["mw"] = part["mw"][cf["button"]["src"]]
    obj, n_verts = H.assemble(cw, "fp_hands_mesh", [part, hair], mats, arm_obj, names)
    cuff_obj, n_cuff = H.assemble(cw, "fp_hands_cuff_mesh", [cuffp, btnp], [cuff_material(cf["cuff_meta"]), button_material()], arm_obj, names)
    print(f"[fp_hands] verts={n_verts} skin_tris={int(part['keep'].sum())} hair_cards={len(hc['tri']) // 8} "
          f"cuff_verts={n_cuff} bones={len(kept)}")
    return root, arm_obj, obj, maps["models"], bones, maps["ct"]


def preview(prefix, models, bones):
    """
    Cycles CPU close-ups for review. Subsurface scattering is switched on for the renders only, as a
    stand-in for the runtime skin shader; the exported material has none.
    """
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(os.environ.get("FP_HANDS_SPP", "48"))
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1200, 900
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.42, 0.43, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    bs = bpy.data.materials["mat_skin_" + SPEC["skin_key"]].node_tree.nodes["Principled BSDF"]
    bs.inputs["Subsurface Weight"].default_value = 1.0
    bs.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    bs.inputs["Subsurface Scale"].default_value = 0.0025
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 4.0
    sun.data.angle = math.radians(8)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.01
    m = models["L"]
    D, A, Lt = Vector(m["dorsal"]), Vector(m["along"]), Vector(m["lat"])
    knuckles = np.mean([bones[f"finger{f}-1.L"][0] for f in range(2, 6)], axis=0)
    center = Vector(0.6 * knuckles + 0.4 * 0.5 * (m["W"] + np.mean([bones[f"finger{f}-2.L"][0] for f in range(2, 6)], axis=0)))
    cuff_obj = bpy.data.objects["fp_hands_cuff_mesh"]
    views = [
        ("back", center, D * 0.26 - A * 0.06 + Lt * 0.03, D * 0.5 + Lt * 0.6 - A * 0.4, 55, False),
        ("palm", center, -D * 0.26 - A * 0.05 - Lt * 0.03, -D * 0.6 + Lt * 0.5 - A * 0.5, 55, False),
        ("pip", Vector(bones["finger3-2.L"][0]), D * 0.07 - A * 0.02 + Lt * 0.02, D * 0.6 + Lt * 0.4 + A * 0.5, 60, False),
        ("nails", Vector(bones["finger3-3.L"][1]), D * 0.06 + A * 0.05 + Lt * 0.02, D * 0.7 + Lt * 0.3 + A * 0.3, 60, False),
        ("forearm", center - A * 0.07, D * 0.30 - A * 0.16 - Lt * 0.05, D * 0.7 + Lt * 0.5 - A * 0.3, 40, False),
        ("forearm_cuff", center - A * 0.07, D * 0.30 - A * 0.16 - Lt * 0.05, D * 0.7 + Lt * 0.5 - A * 0.3, 40, True),
        ("hair", Vector(m["W"]) - A * 0.07, D * 0.09 - A * 0.01 + Lt * 0.02, D * 0.7 + Lt * 0.5 - A * 0.3, 60, False),
    ]
    want = os.environ.get("FP_HANDS_VIEWS", ",".join(v[0] for v in views)).split(",")
    for tag, target, off, light, lens, show_cuff in views:
        if tag not in want:
            continue
        cuff_obj.hide_render = not show_cuff
        cam.location = target + off
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sun.rotation_euler = (-light.normalized()).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{prefix}_{tag}.png"
        bpy.ops.render.render(write_still=True)
    cuff_obj.hide_render = False
    bs.inputs["Subsurface Weight"].default_value = 0.0
    for o in (cam, sun):
        bpy.data.objects.remove(o, do_unlink=True)


def main():
    root, arm_obj, obj, models, bones, maps_ct = build()
    if os.environ.get("FP_HANDS_PREVIEW"):
        preview(os.environ["FP_HANDS_PREVIEW"], models, bones)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB, export_format="GLB", export_yup=True, export_apply=True, export_skins=True,
        export_vertex_color="ACTIVE", export_materials="EXPORT", export_image_format="AUTO",
        export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=10,
        export_draco_position_quantization=14, export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12, export_draco_color_quantization=8)
    attach_skin_ct(OUT_GLB, maps_ct)
    print(f"[fp_hands] Exported {OUT_GLB} ({os.path.getsize(OUT_GLB) / 1048576.0:.3f} MiB)")


if __name__ == "__main__":
    main()
