#!/usr/bin/env bash
# Frame sheet for the longer plant opening: the 16 step frames of opening_steps.mjs in a 4 x 4 grid, each labeled
# with its file name. Usage: opening_sheet.sh <frames dir> (writes <frames dir>/opening_sheet.jpg).
set -euo pipefail
D="$1"; cd "$D"
FILES=(01_hallway_way_locker_room 02_locker_talk 03_stan_asks_roger 04_way_your_locker 05_changing_fade 06_way_time_clock 07_time_clock 08_press_coworker 09_line_stops_pa 10_way_all_hands 11_crowd_front 12_manager_front 13_speech 14_reactions 15_dale_asks 16_way_dale_follow)
IN=(); F=""; L=""
for i in "${!FILES[@]}"; do
  IN+=(-i "${FILES[$i]}.png")
  F+="[$i:v]scale=640:360,drawtext=text='${FILES[$i]}':x=8:y=8:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6[v$i];"
  L+="[v$i]"
done
LAYOUT="0_0|w0_0|w0+w1_0|w0+w1+w2_0|0_h0|w0_h0|w0+w1_h0|w0+w1+w2_h0|0_h0+h4|w0_h0+h4|w0+w1_h0+h4|w0+w1+w2_h0+h4|0_h0+h4+h8|w0_h0+h4+h8|w0+w1_h0+h4+h8|w0+w1+w2_h0+h4+h8"
ffmpeg -loglevel error -y "${IN[@]}" -filter_complex "${F}${L}xstack=inputs=16:layout=${LAYOUT}" -q:v 3 opening_sheet.jpg
echo "$D/opening_sheet.jpg"
