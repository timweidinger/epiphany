"""Repair the step (a click) some ElevenLabs PCM takes carry at their 22528-sample chunk joins.

Usage (ffmpeg on PATH, no network, no credits):
    PYTHONDONTWRITEBYTECODE=1 python3 fix_chunk_clicks.py RAW_DIR id [id ...] [--check]

At a chunk join (every 22528 samples of the 44.1 kHz take) the next chunk can start offset
by a constant step, up to about 1,200 of 32768. The step is an audible click and shows as a
full-band line above the take's 16 kHz content. A join is flagged when energy above 17.5 kHz
within 1 ms of it is at least 12 dB over the 5 to 14 ms around it and above -88 dBFS (a few
LSB). Because the take itself holds
nothing above 16 kHz, the repair fits the join's own shape (a step eased over 64 samples,
1.5 ms, plus a one-sample error on each side) to the energy above 17.5 kHz by least squares
and subtracts it. The file is rewritten in place. --check only reports.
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


def write(path, x):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(struct.pack(f"<{len(x)}h", *x))


def highpass(x, taps=101, fc=17500 / 44100):
    """Windowed-sinc FIR high-pass at 17.5 kHz, same length out (zero-padded edges)."""
    m = taps // 2
    h = [(-math.sin(2 * math.pi * fc * (k - m)) / (math.pi * (k - m)) if k != m else 1 - 2 * fc)
         * (0.42 - 0.5 * math.cos(2 * math.pi * k / (taps - 1)) + 0.08 * math.cos(4 * math.pi * k / (taps - 1)))
         for k in range(taps)]
    return [sum(h[k] * x[n + m - k] for k in range(taps) if 0 <= n + m - k < len(x)) for n in range(len(x))]


def solve(a, b):
    """Least squares: the weights on columns a[i] that best cancel b."""
    n = len(a)
    g = [[sum(p * q for p, q in zip(a[i], a[j])) for j in range(n)] for i in range(n)]
    r = [sum(p * q for p, q in zip(a[i], b)) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            f = g[j][i] / g[i][i]
            g[j] = [u - f * v for u, v in zip(g[j], g[i])]; r[j] -= f * r[i]
    w = [0.0] * n
    for i in reversed(range(n)):
        w[i] = (r[i] - sum(g[i][j] * w[j] for j in range(i + 1, n))) / g[i][i]
    return w


def repair(path, taper=64, span=240):
    hits = flagged(path)
    if hits:
        x = read(path)
        for c, _ in hits:
            # The take holds nothing above 16 kHz, so the click is whatever the join adds up there.
            # Fit a step eased over 1.5 ms plus a one-sample error on each side of the join to the
            # energy above 17.5 kHz, and subtract it.
            lo = c - span
            seg = x[lo:c + span]
            step = [(0.5 * (1 + math.cos(math.pi * (c - 1 - n) / taper)) / 2 if c - n <= taper else 0) if n < c else
                    (-0.5 * (1 + math.cos(math.pi * (n - c) / taper)) / 2 if n - c < taper else 0) for n in range(lo, c + span)]
            imp = [[1.0 if n == k else 0.0 for n in range(lo, c + span)] for k in (c - 1, c)]
            basis = [step] + imp
            w = solve([highpass(v) for v in basis], highpass(seg))
            for i, n in enumerate(range(lo, c + span)):
                x[n] = max(-32768, min(32767, round(x[n] - sum(wk * v[i] for wk, v in zip(w, basis)))))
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
