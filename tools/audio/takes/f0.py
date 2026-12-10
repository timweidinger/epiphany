import sys, statistics, subprocess, struct
def pcm16k(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return [v / 32768 for v in struct.unpack(f"<{len(raw)//2}h", raw)]
def frame_pitch(fr, sr=16000):
    n = len(fr); m = sum(fr) / n; fr = [v - m for v in fr]; e = sum(v * v for v in fr)
    if e / n < 0.0004: return 0
    best, bk = 0, 0
    for k in range(sr // 300, sr // 55):
        ac = sum(fr[j] * fr[j + k] for j in range(0, n - k, 2)) * n / (n - k) * 2
        if ac > best * 1.05: best, bk = ac, k
    return sr / bk if bk and best > 0.35 * e else 0
for f in sys.argv[1:]:
    x = pcm16k(f); ps = [p for i in range(0, len(x) - 640, 640) if (p := frame_pitch(x[i:i+640]))]
    print(f.split("/")[-1], round(statistics.median(ps)), "Hz")
