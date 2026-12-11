"""Repair the one-sample glitch some ElevenLabs PCM takes carry at their 22528-sample chunk joins.

Usage (ffmpeg on PATH, no network, no credits):
    PYTHONDONTWRITEBYTECODE=1 python3 fix_chunk_clicks.py RAW_DIR id [id ...] [--check]

At a chunk join (every 22528 samples of the 44.1 kHz take) the first sample of the next
chunk can be off by up to about 250 of 32768. It shows as a full-band spike above the
take's 16 kHz content. A join is flagged when energy above 17.5 kHz within 1 ms of it is
at least 12 dB over the 5 to 14 ms around it and above -88 dBFS (a few LSB). The first sample
of the chunk is redrawn from the six on each side (Lagrange interpolation; on clean speech this
lands within 5 of 32768 at the median and 45 at the 90th percentile, while redrawing four or
more samples misses by hundreds). The file is rewritten in place. --check only reports.
"""
import math, struct, subprocess, sys, wave

CHUNK = 22528


def read(path, af=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "44100"] + (["-af", af] if af else []) + ["-f", "s16le", "-"]
    b = subprocess.run(cmd, capture_output=True, check=True).stdout
    return list(struct.unpack(f"<{len(b) // 2}h", b))


def flagged(path):
    h = read(path, ",".join(["highpass=f=17500:p=2"] * 4))
    out = []
    for c in range(CHUNK, len(h) - 700, CHUNK):
        w = max(abs(v) for v in h[c - 44:c + 44])
        bg = max(abs(v) for v in h[c - 620:c - 220] + h[c + 220:c + 620])
        lv = 20 * math.log10(max(w, 1e-3) / 32768)
        if lv > -88 and w > 4 * max(bg, 1e-3):
            out.append((c, round(lv, 1)))
    return out


def lagrange(xs, ys, x):
    t = 0.0
    for i, xi in enumerate(xs):
        p = ys[i]
        for j, xj in enumerate(xs):
            if j != i:
                p *= (x - xj) / (xi - xj)
        t += p
    return t


def write(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(struct.pack(f"<{len(x)}h", *x))


def repair(path):
    hits = flagged(path)
    if hits:
        x = read(path)
        for c, _ in hits:
            xs = list(range(c - 6, c)) + list(range(c + 1, c + 7))
            x[c] = max(-32768, min(32767, round(lagrange(xs, [x[i] for i in xs], c))))
        write(path, x)
    return hits


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    raw_dir, ids = args[0], args[1:]
    for cid in ids:
        p = f"{raw_dir}/{cid}.wav"
        if "--check" in sys.argv:
            print(cid, "flagged", flagged(p))
        else:
            print(cid, "repaired", repair(p), "after", flagged(p))
