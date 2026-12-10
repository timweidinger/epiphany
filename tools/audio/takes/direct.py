from el import *
import os, wave, subprocess, struct, statistics, math, uuid, re
DAVID = "0hh7H4ZVAtaGpm1VZyEN"
def stt_words(path):
    b = "----" + uuid.uuid4().hex
    def field(k, v): return (f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    body = field("model_id", "scribe_v1") + field("language_code", "en") + field("timestamps_granularity", "word") + (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"c.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n").encode() + open(path, "rb").read() + f"\r\n--{b}--\r\n".encode()
    r = g.api_post("/speech-to-text", body, key=KEY, headers={"Content-Type": f"multipart/form-data; boundary={b}"}, timeout=120)
    return r.get("text", ""), [w for w in r.get("words", []) if w.get("type", "word") == "word"]
def pcm16k(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return [v / 32768 for v in struct.unpack(f"<{len(raw)//2}h", raw)]
def frame_pitch(fr, sr=16000):
    n = len(fr); m = sum(fr) / n; fr = [v - m for v in fr]; e = sum(v * v for v in fr)
    if e / n < 0.0004: return 0
    best, bk = 0, 0
    for k in range(sr // 220, sr // 55):
        ac = sum(fr[j] * fr[j + k] for j in range(0, n - k, 2)) * n / (n - k) * 2
        if ac > best * 1.05: best, bk = ac, k
    return sr / bk if bk and best > 0.35 * e else 0
def nw(t): return re.sub(r"[^a-z0-9]", "", t.lower())
def analyze(wav, mp3, keys):
    """keys: list of phrases. Returns landing metrics relative to the line's speech average."""
    x = pcm16k(wav); sr = 16000; hop = 320
    pw = [sum(v * v for v in x[i:i+hop]) / hop for i in range(0, len(x) - hop, hop)]
    dbs = [10 * math.log10(max(p, 1e-10)) for p in pw]
    top = sorted(dbs)[int(len(dbs) * 0.95)]
    speech = [i for i, d in enumerate(dbs) if d > top - 30]
    avg = 10 * math.log10(sum(pw[i] for i in speech) / len(speech))
    def win_db(t0, t1):
        a, b = max(0, int(t0 * sr / hop)), min(len(pw), int(t1 * sr / hop) + 1)
        return 10 * math.log10(max(sum(pw[a:b]) / max(1, b - a), 1e-10)) - avg
    def win_f0(t0, t1):
        vals = []
        t = t0
        while t + 0.04 <= t1 + 0.001:
            p = frame_pitch(x[int(t * sr): int(t * sr) + 640]); 
            if p: vals.append(p)
            t += 0.02
        return statistics.median(vals) if vals else 0
    T = (speech[-1] + 1) * hop / sr
    f_all = win_f0(speech[0] * hop / sr, T)
    text, words = stt_words(mp3)
    out = {"heard": text, "dur": round(T - speech[0] * hop / sr, 2), "f0": round(f_all, 1), "end_db": round(win_db(T - 0.6, T), 1)}
    fe = win_f0(T - 0.6, T); out["end_st"] = round(12 * math.log2(fe / f_all), 1) if fe and f_all else None
    if words:
        lw = words[-1]; out["last_word"] = lw["text"]; out["last_db"] = round(win_db(lw["start"], lw["end"]), 1)
    flat = []
    for wi, w in enumerate(words):
        for t in g.norm_words(w["text"].replace("%", " percent").replace("$", " dollars ")): flat.append((t, wi))
    for k in keys:
        kt = g.norm_words(k); hit = None
        for i in range(len(flat) - len(kt) + 1):
            if all(flat[i + j][0] == kt[j] for j in range(len(kt))): hit = (words[flat[i][1]]["start"], words[flat[i + len(kt) - 1][1]]["end"])
        if hit:
            fk = win_f0(*hit)
            out["key:" + k] = (round(win_db(*hit), 1), round(12 * math.log2(fk / f_all), 1) if fk and f_all else None)
        else: out["key:" + k] = None
    return out
def tts(text, model, vs, seed, raw, voice=DAVID, speed=None, prev=None, nxt=None):
    if os.path.exists(raw): return raw
    body = {"text": text, "model_id": model, "voice_settings": dict(vs), "seed": seed}
    if speed: body["voice_settings"]["speed"] = speed
    if prev: body["previous_text"] = prev
    if nxt: body["next_text"] = nxt
    data = g.api_post(f"/text-to-speech/{voice}?output_format=pcm_44100", body, accept="audio/pcm", key=KEY, timeout=300)
    with wave.open(raw, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(data)
    return raw
MAN = g.load_manifest(); CLIPS = {c["id"]: c for c in MAN["clips"]}
def master(raw, mp3, cid="x"):
    return g.master_voice(raw, mp3, {"id": cid}, {"phone_eq": False}, MAN["targets"])
