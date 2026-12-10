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

- `tools/blender/fp_hands.py`, `fp_hands_skin.py`, `fp_hands_cuff.py` and `assets/fp_hands.glb`: first-person hands and forearms for Act 1, with authored skin detail, forearm hair cards and an optional rolled cuff. Unwired. Waiting for the lead's review: see "Hands" below.

## Remaining work, in the lead's order

1. Faces: eyelid thickness, tear line, lip volume, ear depth, asymmetry, a real pore normal and unlit albedo, and a normal and ORM map for `mat_skin_*`.
2. Hair, brows, lashes, beards: owned by epi-hair. When `tools/blender/human_hair.py` is callable, call `build_hair(name, head_obj, arm_obj, "skull", landmarks)` after the two `assemble()` calls in `build_character`, and delete my hair, brow and lash cards plus the scalp and stubble paint in `build_face_textures`. Then update the hair assertions in `tests/lifelike_humans_pbr.test.mjs`.
3. A real hi-vis vest garment (thickness, sewn tape, zipper, pockets). Today it is a shell cut from the shirt.
4. One GLB per character at full tier once epi-perf has a lazy loader. The garage still fetches the combined file at boot; epi-perf has a proposed change.
5. Path-traced mode: dark eye sockets; materials must read right with standard properties.
6. Delete the procedural path in `crew_workers.py` (about 4,000 lines) and its test tokens once epi-appendages confirms nothing depends on it.
7. Seated pose check in `build_character` still targets `hand_rest_y`; the rule is now "table hands touch the table".

## Hands

`fp_hands.py` cuts a MakeHuman body at 42 percent of the forearm and subdivides twice (111,804 skin triangles). The GLB is 1.73 MiB.

- Skin (`fp_hands_skin.py`): every atlas texel is mapped back to its 3D bind-pose position and normal, and detail is painted from a per-hand anatomical frame built from the bones and the `fingernails` group. Details are therefore continuous across UV seams. The MakeHuman skin map gives only one median base tone, because its islands differ in tone at the seams and carry no detail at this size.
- Geometry relief: veins, extensor tendons and knuckle heads displace the mesh (up to about 2 mm).
- Maps: joint creases, palm lines, crosshatch, pores, dermal ridges, nails (plate, lunula, free edge, folds), calluses, tone, painted hair and light grime. Normal map 4096 (0.17 mm per texel; at 2048 a texel is 0.35 mm, too coarse for creases); albedo and ORM 2048.
- Forearm hair: about 3,400 alpha cards with five rows each, snapped to the skin and gently curved; material `mat_hair_card_fp_forearm`, in `fp_hands_mesh`.
- Rolled cuff (`fp_hands_cuff.py`): separate mesh `fp_hands_cuff_mesh`, material `mat_shirt_fp_cuff_chambray`, skinned to the forearm. It hides the forearm cut edge. Skin ambient occlusion is baked without it, so it can be toggled.
- Review renders: `FP_HANDS_PREVIEW=/path/prefix` (Cycles CPU; subsurface on for the renders only, as a stand-in for the runtime skin shader). Proofs: /home/tim/dirac/docs/epiphany/proofs/r17_fp_hands/v4/ (round 3 in v3/).

## Known defects

- `investor_exec_m2` suit: fixed by turning off the self-cull for suits; verified only in the boardroom view.
- Brows are soft card strips; the hairline has a pale band.
