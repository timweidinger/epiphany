# MPFB2 humans: status (paused 2026-12-10, Act 2 locked)

## On origin/main (d030357)

- `assets/crew_workers.glb`: 8 MakeHuman characters, web texture tier, 4.14 MiB.
- 90 joints per character with identity rest rotations; face bones `jaw`, `eye_l/r`, `lid_upper_l/r`, `lid_lower_l/r`. The six control bones the scenes animate are kept.
- Heights 1.59 to 1.93 m through MakeHuman's height target.
- Three different seated investor poses (from `human_poses.py`).
- Build: `bash tools/blender/stage_mpfb2_studio.sh` once, then
  `BLENDER_USER_RESOURCES=/home/tim/projects/epiphany-assets/mpfb2_studio/blender_user blender --background --python tools/blender/crew_workers.py` (about 70 s).
- `EPIPHANY_CREW_LOD=full` builds 2K face and garment textures (10.5 MiB in one file). Not shipped.

## On this branch only (wt/epiphany-mpfb2-humans-r17), not pushed

- `tools/blender/fp_hands.py` and `assets/fp_hands.glb`: first-person hands and forearms for Act 1. Unwired. Waiting for the lead's review. Not good enough yet: see "Hands" below.

## Remaining work, in the lead's order

1. Faces: eyelid thickness, tear line, lip volume, ear depth, asymmetry, a real pore normal and unlit albedo, and a normal and ORM map for `mat_skin_*`.
2. Hair, brows, lashes, beards: owned by epi-hair. When `tools/blender/human_hair.py` is callable, call `build_hair(name, head_obj, arm_obj, "skull", landmarks)` after the two `assemble()` calls in `build_character`, and delete my hair, brow and lash cards plus the scalp and stubble paint in `build_face_textures`. Then update the hair assertions in `tests/lifelike_humans_pbr.test.mjs`.
3. A real hi-vis vest garment (thickness, sewn tape, zipper, pockets). Today it is a shell cut from the shirt.
4. One GLB per character at full tier once epi-perf has a lazy loader. The garage still fetches the combined file at boot; epi-perf has a proposed change.
5. Path-traced mode: dark eye sockets; materials must read right with standard properties.
6. Delete the procedural path in `crew_workers.py` (about 4,000 lines) and its test tokens once epi-appendages confirms nothing depends on it.
7. Seated pose check in `build_character` still targets `hand_rest_y`; the rule is now "table hands touch the table".

## Hands

`fp_hands.py` cuts a MakeHuman body at 42 percent of the forearm, subdivides twice (111,804 triangles, 0.44 MiB) and packs a 2K skin atlas. The shape and silhouette hold up. The skin does not: the MakeHuman source texture gives the hand region only a few hundred pixels, so at 2K it is an upscale with no pores, veins, tendon shading, forearm hair or nail detail. It needs a real high-resolution hand and forearm skin source (albedo plus normal), or hand-authored detail maps. No rolled cuff option yet.

## Known defects

- `investor_exec_m2` suit: fixed by turning off the self-cull for suits; verified only in the boardroom view.
- Brows are soft card strips; the hairline has a pale band.
