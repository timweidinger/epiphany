"""Cut the stray blip some ElevenLabs takes leave after the last word (or before the first).

Usage (ffmpeg on PATH, no network, no credits):
    PYTHONDONTWRITEBYTECODE=1 python3 trim_end_blips.py RAW_DIR id [id ...] [--check]

A blip is a burst of 60 ms or less, louder than 45 dB under the take's speech level, set apart from the
speech by 200 ms or more of quiet, or a burst in the last 20 ms of the buffer. Mastering keeps it, since it trims only true silence. Everything past a
point 150 ms into the quiet gap (or halfway, if the gap is shorter than 300 ms) is silenced, and the
take is rewritten in place at its full length.
--check only reports.
"""
import struct, subprocess, sys, wave

HOP = 441  # 10 ms at 44.1 kHz


def read(path):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "44100", "-f", "s16le", "-"],
                       capture_output=True, check=True).stdout
    return list(struct.unpack(f"<{len(b) // 2}h", b))


def blips(x):
    import math
    dbs = [10 * math.log10(max(sum(v * v for v in x[i:i + HOP]) / HOP, 1e-3)) for i in range(0, len(x) - HOP + 1, HOP)]
    loud = sorted(dbs)[int(len(dbs) * 0.95)]
    act = [d > loud - 45 for d in dbs]
    found = {}
    for edge in ("end", "start"):
        a = act if edge == "end" else act[::-1]
        if not any(a): continue
        last = max(i for i, v in enumerate(a) if v); i = last
        while i >= 0 and a[i]: i -= 1
        run = last - i; j = i
        while j >= 0 and not a[j]: j -= 1
        gap = i - j
        if run <= 6 and gap >= 20 and j >= 0:
            keep = j + 1 + min(15, gap // 2)  # frames from this edge's speech into the gap
            found[edge] = keep * HOP if edge == "end" else len(x) - keep * HOP
    # A burst in the last 20 ms of the buffer, 15 dB over the 100 ms before it, is the same blip cut short
    if "end" not in found and len(dbs) > 12 and max(dbs[-2:]) > sorted(dbs[-12:-2])[5] + 15:
        found["end"] = (len(dbs) - 2) * HOP
    return found


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    raw_dir, ids = args[0], args[1:]
    for cid in ids:
        p = f"{raw_dir}/{cid}.wav"; x = read(p); b = blips(x)
        if b and "--check" not in sys.argv:
            # Silence the blip rather than cut it, so the take keeps its length and quiet tail (the room-decay
            # check reads that tail); mastering trims the silence. A 5 ms fade avoids a new edge.
            fade = 220
            if "end" in b:
                e = b["end"]
                for n in range(e, len(x)): x[n] = 0
                for k in range(fade): x[e - fade + k] = round(x[e - fade + k] * (1 - (k + 1) / fade))
            if "start" in b:
                s0 = b["start"]
                for n in range(0, s0): x[n] = 0
                for k in range(fade): x[s0 + k] = round(x[s0 + k] * (k + 1) / fade)
            with wave.open(p, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(struct.pack(f"<{len(x)}h", *x))
        print(cid, {k: round(v / 44100, 2) for k, v in b.items()}, "after", blips(read(p)) if b else {})
