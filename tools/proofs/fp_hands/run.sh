#!/usr/bin/env bash
# Renders first-person hand proof shots. Usage: tools/proofs/fp_hands/run.sh <names,comma> [side]
# env: GLB (default assets/fp_hands.glb), OUT (default ./fp_hands_out), FP, CYCLES, SPP, TW, TH, TAG, VIEWS, TILE, CLOSE
D=$(cd "$(dirname "$0")" && pwd)
R=$(cd "$D/../../.." && pwd)
GLB=${GLB:-$R/assets/fp_hands.glb}
OUT=${OUT:-$PWD/fp_hands_out}
nice -n 10 blender --background --factory-startup --python "$D/fpp.py" -- "$GLB" "$D/poses.json" "$OUT" "$1" "${2:-r}" 2>&1 \
  | grep -E "Error|Traceback|File \"/|line [0-9]|FRAME|ANGLES|WROTE|PADS|SOLV|ROLL|HAIRMAT|WRIST|NEAR|BEND|HOLDREC|HOLDCHK" | head -30
