# Writes the FIT_POSE lines of a fit.py log (fingers, thumb, socket) into the POSES table of
# tools/blender/fp_hand_poses.py. Rerun fp_hand_poses.py afterwards to regenerate assets/fp_hand_poses.json.
# Usage, from the repo root: python3 tools/proofs/fp_hands/apply_fit.py <fit.log> [grip,...]
import json
import re
import sys

POSES_PY = "tools/blender/fp_hand_poses.py"


def num(v):
    v = round(float(v), 5)
    return str(int(v)) if v == int(v) and abs(v) >= 1 or v == 0 else str(v)


def tup(vals):
    return "(" + ", ".join(num(v) for v in vals) + ")"


def main(log, only):
    fits = {}
    for line in open(log):
        if line.startswith("FIT_POSE "):
            _, grip, body = line.split(" ", 2)
            fits[grip] = json.loads(body)
    src = open(POSES_PY).read()
    start = src.index("POSES = {")
    for grip, fit in fits.items():
        if only and grip not in only:
            continue
        head = src.index('    "%s": {"fingers": ' % grip, start)
        end = src.index("\n    \"", head + 1) if "\n    \"" in src[head + 1:] else len(src)
        block = src[head:end]
        f = fit["fingers"]
        block = re.sub(r'"fingers": \{[^}]*\}', '"fingers": {' + ", ".join(
            '"%s": %s' % (n, tup(f[n])) for n in ("index", "middle", "ring", "pinky")) + "}", block, count=1)
        t = fit["thumb"]
        block = re.sub(r'"thumb": \{[^}]*\}', '"thumb": {' + ", ".join(
            '"%s": %s' % (k, num(t.get(k, 0))) for k in ("abd", "opp", "roll", "mcp", "ip")) + "}", block, count=1)
        s = fit["socket"]
        block = re.sub(r'"socket": \{"at": \([^)]*\), "axis": \([^)]*\)\}',
                       '"socket": {"at": %s, "axis": %s}' % (tup(s["at"]), tup(s["axis"])), block, count=1)
        src = src[:head] + block + src[end:]
        print("applied", grip)
    open(POSES_PY, "w").write(src)


if __name__ == "__main__":
    main(sys.argv[1], set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None)
