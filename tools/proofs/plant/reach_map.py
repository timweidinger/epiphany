#!/usr/bin/env python3
"""
Where the player can walk in a plant space: floods the collision map from the space's spawn node the way
fp_controls.js canStand does (body clearance >= radius - half a cell) and writes a PNG, cell per pixel, north up:
light = reachable, dark = blocked, mid gray = free but unreachable from the spawn. A region reachable behind a
wall is a walk-through-wall bug (PR19).

Usage: python3 tools/proofs/plant/reach_map.py <space: lot|entrance|floor> <out.png> [set: night|morning] [radius]
"""

import base64
import json
import os
import struct
import sys
import zlib
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SPAWN = {"lot": "plant_lot_player_stand", "entrance": "plant_entrance_spawn", "floor": "plant_floor_spawn"}


def glb_node(path, name):
    with open(path, "rb") as f:
        b = f.read()
    n = struct.unpack_from("<I", b, 12)[0]
    j = json.loads(b[20:20 + n])
    for node in j["nodes"]:
        if node.get("name") == name:
            return node.get("translation", [0, 0, 0])
    raise SystemExit("no node " + name)


def png(path, w, h, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def reach(space, set_name="night", radius=0.25):
    spec = json.load(open(os.path.join(ROOT, "assets", f"plant_{space}.json")))
    col = spec["collision"]
    rel = col.get("sets", {}).get(set_name, col["out"])
    d = json.load(open(os.path.join(ROOT, rel)))
    body = base64.b64decode(d["bodyField"])
    cols, rows, cell, step = d["cols"], d["rows"], d["cell"], d["fieldStep"]
    sp = glb_node(os.path.join(ROOT, spec["glb"]), SPAWN[space])
    ci = int((sp[0] - d["x0"]) / cell) + int((sp[2] - d["z0"]) / cell) * cols
    ok = [body[i] * step >= radius - cell * 0.5 for i in range(cols * rows)]
    seen = bytearray(cols * rows)
    q = deque([ci])
    seen[ci] = 1
    while q:
        i = q.popleft()
        c, r = i % cols, i // cols
        for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if 0 <= nc < cols and 0 <= nr < rows:
                k = nr * cols + nc
                if not seen[k] and ok[k]:
                    seen[k] = 1
                    q.append(k)
    return d, ok, seen


def main():
    space, out = sys.argv[1], sys.argv[2]
    set_name = sys.argv[3] if len(sys.argv) > 3 else "night"
    radius = float(sys.argv[4]) if len(sys.argv) > 4 else 0.25
    d, ok, seen = reach(space, set_name, radius)
    cols, rows = d["cols"], d["rows"]
    img = []
    for r in range(rows):  # z0 at the top: north (the building, -z) up
        row = []
        for c in range(cols):
            i = r * cols + c
            row += (235, 235, 225) if seen[i] else ((40, 40, 46) if not ok[i] else (130, 130, 130))
        img.append(row)
    png(out, cols, rows, img)
    print(f"{space}: {sum(seen)} reachable cells of {cols * rows}, cell {d['cell']} m, x0 {d['x0']} z0 {d['z0']}")


if __name__ == "__main__":
    main()
