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
   Resolution target from epi-clarity (measured): a face at 1 m covers about 200 px on 1080p and 270 px on 1440p. Ship at least 512 texels across the face (head albedo 1024 x 2048 if the atlas covers the whole head; normal and ORM at least 512 x 1024; WebP quality high enough to keep pores and stubble). Today crew faces are 512 x 1024 albedo and 256 x 512 normal/ORM. Check new heads in path-traced mode too (old heads show black speckles on cheeks and chin; proofs in /home/tim/dirac/docs/epiphany/proofs/r21_clarity/).
2. Hair, brows, lashes, beards: owned by epi-hair. When `tools/blender/human_hair.py` is callable, call `build_hair(name, head_obj, arm_obj, "skull", landmarks)` after the two `assemble()` calls in `build_character`, and delete my hair, brow and lash cards plus the scalp and stubble paint in `build_face_textures`. Then update the hair assertions in `tests/lifelike_humans_pbr.test.mjs`.
   epi-hair (now stopped) already wired this on main (e8d90b9): `USE_HUMAN_HAIR` in `mpfb2_humans.py`. Merge main first and rebuild from source; do not overwrite its hair. crew_workers.glb was 4.147 MiB, near the 4.15 MiB cap.
3. A real hi-vis vest garment (thickness, sewn tape, zipper, pockets). Today it is a shell cut from the shirt.
4. One GLB per character at full tier once epi-perf has a lazy loader. The garage still fetches the combined file at boot; epi-perf has a proposed change.
5. Path-traced mode: dark eye sockets; materials must read right with standard properties.
6. Delete the procedural path in `crew_workers.py` (about 4,000 lines) and its test tokens once epi-appendages confirms nothing depends on it.
7. Seated pose check in `build_character` still targets `hand_rest_y`; the rule is now "table hands touch the table".

## Hands

`fp_hands.py` cuts a MakeHuman body just short of the elbow (about 0.25 m from the wrist, so the cut stays below a low first-person frame) and subdivides twice, then once more around the joints and along the first two finger segments, where the mesh carries the folds (253,196 skin triangles). The GLB is about 6.6 MiB, most of it the lossless 4096 normal map.

- Skin (`fp_hands_skin.py`): every atlas texel is mapped back to its 3D bind-pose position and normal, and detail is painted from a per-hand anatomical frame built from the bones and the `fingernails` group. Details are therefore continuous across UV seams. The MakeHuman skin map gives only one median base tone, because its islands differ in tone at the seams and carry no detail at this size.
- Geometry relief: veins, extensor tendons and knuckle heads displace the mesh (up to about 2 mm). The deep folds are in the mesh too: up to 1 mm at the knuckles and 0.3 mm across the finger segments, plus the main finger flexion creases. At the finger middle and end joints the fold pattern comes from a CC0 photograph (`fp_hands_knuckle_folds.png`, see `fp_hands_fold_patch.py` and CREDITS.md); procedural rings cover the big knuckles and thumb base. The photo version read clearly more real than the procedural rings in a side-by-side at game distance.
- Maps: joint creases, palm lines, crosshatch, pores, dermal ridges, nails (plate, lunula, free edge, folds), calluses, tone and light grime. Normal map 4096 (lossless WebP; lossy quality 88 kept only 72 percent of the wrinkle detail) (0.17 mm per texel; at 2048 a texel is 0.35 mm, too coarse for creases); albedo and ORM 2048.
- Forearm hair: about 6,400 alpha cards (the forearm is longer now) with five rows each, snapped to the skin, flowing in one direction with light, varied strands; only a few on the wrist end of the back of the hand and none on the fingers. Material `mat_hair_card_fp_forearm`, in `fp_hands_mesh`.
- Rolled cuff (`fp_hands_cuff.py`): separate mesh `fp_hands_cuff_mesh`, material `mat_shirt_fp_cuff_chambray`, skinned to the forearm. It hides the forearm cut edge. Skin ambient occlusion is baked without it, so it can be toggled.
- Review renders: `FP_HANDS_PREVIEW=/path/prefix` (Cycles CPU; subsurface on for the renders only, as a stand-in for the runtime skin shader). Proofs: /home/tim/dirac/docs/epiphany/proofs/r17_fp_hands/v5/ (round 4 in v4/, round 3 in v3/). Round 5 is also judged in the game's own raster pipeline (three.js, garage lookdev preset, human skin shader) from first-person distance.

## Known defects

- `investor_exec_m2` suit: fixed by turning off the self-cull for suits; verified only in the boardroom view.
- Brows are soft card strips; the hairline has a pale band.
