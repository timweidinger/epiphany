from el import *
import os, wave, sys
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/auditions"
os.makedirs(OUT, exist_ok=True); os.makedirs("raw", exist_ok=True)
man = g.load_manifest()
clips = {c["id"]: c for c in man["clips"]}
settings = man["voices"]["narrator"]["settings"]
CANDS = [
 ("brian_stock", "nPczCjzI2devNBz1zQrb"),
 ("christian_warm_documentary", "KMLpM4tgKxYUlv81Ue0p"),
 ("rollin_midwest", "lh03wW2cCRf05ksqPizq"),
 ("robert_cummer_great_lakes", "qJasGs5XMUjDBjQvokt2"),
 ("evan_calm_midwestern", "0TTPEqCaS5DxN1MVUivW"),
 ("jason_warm_storyteller", "FmtiHEcHpocK7YiZwa46"),
]
if len(sys.argv) > 1: CANDS = [c for c in CANDS if c[0] in sys.argv[1:]]
def f0(path):
    import subprocess, struct, statistics
    sr = 8000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = [v / 32768 for v in struct.unpack(f"<{len(raw)//2}h", raw)]
    out = []; n = 320
    for i in range(0, len(x) - n, n):
        fr = x[i:i+n]; m = sum(fr) / n; fr = [v - m for v in fr]
        e = sum(v * v for v in fr)
        if e / n < 0.0009: continue
        best, bk = 0, 0
        for k in range(sr // 300, sr // 60):
            ac = sum(fr[j] * fr[j + k] for j in range(n - k))
            if ac > best: best, bk = ac, k
        if bk and best > 0.4 * e: out.append(sr / bk)
    return statistics.median(out) if out else 0.0
for name, vid in CANDS:
    for cid in ("v_intro_1", "v_intro_2"):
        c = clips[cid]; raw = f"raw/{name}__{cid}.wav"
        try:
            if not os.path.exists(raw):
                data = g.api_post(f"/text-to-speech/{vid}?output_format=pcm_44100", {"text": c["text"], "model_id": "eleven_multilingual_v2", "voice_settings": settings, "seed": int(c["seed"]), "apply_text_normalization": "auto"}, accept="audio/pcm", key=KEY, timeout=300)
                with wave.open(raw, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(data)
            mp3 = f"{OUT}/{name}__{cid}.mp3"
            lufs, tp = g.master_voice(raw, mp3, c, {"phone_eq": False}, man["targets"])
            vq = g.measure_vq(raw); heard = g.stt_transcribe(mp3, KEY)
            wer = g.word_error_rate(c["text"], heard)
            print(f"{name:28s} {cid:10s} dur={g.ffprobe_info(mp3)['duration']:5.2f}s I={lufs:+.1f} TP={tp:+.1f} f0={f0(raw):5.1f}Hz hf={vq['hf']} decay={vq['decay_ms']} noise={vq['noise_db']} wer={wer:.0%}\n    STT: {heard}", flush=True)
        except Exception as e:
            print(name, cid, "ERROR", str(e)[:300], flush=True)
