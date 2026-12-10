# Human poses: status

Status of `tools/blender/human_poses.py` and the Act 2 pose work, paused on 2026-12-10 so the
machine is free for Act 1. Only the first-person hand grips continue for now.

## Done

- `human_poses.py` holds the bind poses (`pose_standing`, `pose_seated`, `apply_bind_pose`) and
  the clip builder `build_pose_actions`. `mpfb2_humans.py` calls the two bind-pose functions.
- Seated arms take `"rest": "table"` (default), `"lap"` or `"folded"`. Only table arms are
  height-corrected onto the tabletop; `"rest_y"` lifts a hand that lies on the other hand.
- Boardroom: three different baked poses (arms folded; leaning in with one hand over the other;
  turned, one hand on the table and one in the lap). `pitch_room_3d.js` counter-leans only arms
  that rest on the table and puts contact shadows where hands rest (`tableHands` per seat).
- Clips, built but not exported: relaxed hand, six grips per hand, breathing, finger idle,
  two weight poses and a weight-shift loop that keeps both feet planted.
- The module resolves MakeHuman bone names on the exported skeleton too, and measures finger
  axes on the applied bind pose, so clips survive the exporter's bone re-orientation.
- Handle grip (25 mm) and cylinder grip (82 mm) are fitted to proxy props; `grip_frame` returns
  where the held cylinder sits.

## Not done

- `build_pose_actions` is not called by the build, so no clip is in `crew_workers.glb`. It has
  been tested on a re-oriented, renamed rig, not through `finalize_rig` and the real export.
- Seated hands: fingers too straight; the folded-arm hand grips like a claw; the stacked hands
  read as two flat hands. Nobody holds a pen, mug or binder.
- Seat refit: the three seats were checked on the per-person heights and needed no change, but
  the table arms still use fixed `wrist_game` targets that are not scaled per person.
- Pose changes over time (shifting, picking up the mug, writing) and the scene-side selector
  (`epiphany_human_poses.js`, not written).
- Standing: arms hang away from the torso and the left foot is rolled onto its edge in the bind
  stance. No depot stances (hands in pockets, arms crossed, holding a coffee).
- Grips: pen and pinch are not fitted to a prop and look alike; on the mug the thumb does not
  reach the far side; the clipboard thumb lifts instead of lying across the board.
- Work clips, the talking gesture and walk cycles are not started (walks are to come from
  motion capture, not from this module).
