#!/usr/bin/env bash
# Stage the MPFB2 (MakeHuman Plugin for Blender) studio used by mpfb2_humans.py from scratch.
# Everything comes from public mirrors without a login. See CREDITS.md for the asset licenses.
#
#   bash tools/blender/stage_mpfb2_studio.sh [studio_dir]
#   BLENDER_USER_RESOURCES=<studio_dir>/blender_user blender --background --python tools/blender/crew_workers.py
set -euo pipefail

STUDIO="${1:-/home/tim/projects/epiphany-assets/mpfb2_studio}"
BLENDER="${BLENDER:-/run/current-system/sw/bin/blender}"
MPFB_SHA="c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad"
MPFB_URL="https://extensions.blender.org/download/sha256:${MPFB_SHA}/add-on-mpfb-v2.0.18.zip"
PACK_BASE="https://files.makehumancommunity.org/asset_packs"
# Packs that hold the assets the eight archetypes use.
PACKS="makehuman_system_assets/makehuman_system_assets_cc0 suits01/suits01_cc0 skins02/skins02_cc0
shirts01/shirts01_cc0 shirts02/shirts02_ccby pants02/pants02_ccby shoes02/shoes02_ccby
glasses01/glasses01_cc0 hats01/hats01_cc0 hair01/hair01_cc0"

mkdir -p "$STUDIO/addon" "$STUDIO/packs" "$STUDIO/blender_user"
export BLENDER_USER_RESOURCES="$STUDIO/blender_user"

if [ ! -s "$STUDIO/addon/mpfb-2.0.18.zip" ]; then
  curl -fsSL -o "$STUDIO/addon/mpfb-2.0.18.zip" "$MPFB_URL"
fi
echo "${MPFB_SHA}  $STUDIO/addon/mpfb-2.0.18.zip" | sha256sum -c -
"$BLENDER" --command extension install-file -r user_default --enable "$STUDIO/addon/mpfb-2.0.18.zip"

DATA="$STUDIO/blender_user/extensions/.user/user_default/mpfb/data"
mkdir -p "$DATA"
for pack in $PACKS; do
  zip="$STUDIO/packs/$(basename "$pack").zip"
  if [ ! -s "$zip" ]; then
    curl -fsSL -o "$zip" "$PACK_BASE/$pack.zip"
  fi
  unzip -q -o "$zip" -d "$DATA"
done
echo "MPFB2 studio staged at $STUDIO"
