from el import *
from narr2 import f0
import os, wave, subprocess, re, concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_player_voice/auditions"
os.makedirs(OUT + "/raw", exist_ok=True); os.makedirs(OUT + "/lines", exist_ok=True)
LINES = [("wait", "Wait a second..."), ("condensation", "That's not condensation."), ("eighty_two", "Eighty-two degrees. Every time."), ("huh", "Huh."), ("six_weeks", "Six weeks?")]
CANDS = dict([("vance_natural_dialogue", "kQWyq6XfiOkDFCzENZHW"), ("nate_warm_relaxed", "R0NHZSY77YjjG5oXHqmE"), ("cole_relaxed_soft", "VNwFREYja0aVVrBmwEME"), ("spence_soft_spoken", "ZTho75k1M56OV0k9XtSC"),
 ("seth_genuine_midwest", "c6kFzbpMaJ8UMD5P6l72"), ("rj_midwest_casual", "IALR99tcrXPFq9f7zuST"), ("wade_soft_midwest", "zFvp6tUPOtYKPXFpWJ6V"), ("matthew_casual_chill_deep", "FYZl5JbWOAm6O1fPKAOu"),
 ("chxpo_low_gritty", "dag0x2dW9i5XIWwJ5KlD"), ("chris_stock", "iP95p4xoKVk53GoZ742B"), ("roger_stock", "CwhRBWXzGAHq8TQ4Fs17")])
MODES = {"v2": ("eleven_multilingual_v2", {"stability": 0.35, "similarity_boost": 0.8, "style": 0.0, "use_speaker_boost": True}, ""),
         "v3": ("eleven_v3", {"stability": 0.5, "similarity_boost": 0.8}, ""),
         "v3tag": ("eleven_v3", {"stability": 0.5, "similarity_boost": 0.8}, "[quietly, thinking out loud to himself] ")}
TARGET = -19.0
def lufs_of(path):
    return g.measure_loudness(path)
def gen(name, mode, lid, text):
    model, vs, prefix = MODES[mode]; raw = f"{OUT}/raw/{name}__{mode}__{lid}.wav"
    if not os.path.exists(raw):
        data = g.api_post(f"/text-to-speech/{CANDS[name]}?output_format=pcm_44100", {"text": prefix + text, "model_id": model, "voice_settings": vs, "seed": 11}, accept="audio/pcm", key=KEY, timeout=300)
        with wave.open(raw, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(data)
    return raw
TRIM = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse"
def one(job):
    name, mode = job
    try:
        raws = [gen(name, mode, lid, text) for lid, text in LINES]
        cat = f"{OUT}/raw/{name}__{mode}__all.wav"
        ins = sum((["-i", r] for r in raws), [])
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", f"concat=n={len(raws)}:v=0:a=1", cat], check=True)
        vq = g.measure_vq(cat); pitch = f0(cat)
        # one gain per voice: trimmed lines joined with 0.7 s gaps, measured, then set to the target
        parts = "".join(f"[{i}:a]{TRIM},highpass=f=80,apad=pad_dur=0.7[a{i}];" for i in range(len(raws)))
        joined = parts + "".join(f"[a{i}]" for i in range(len(raws))) + f"concat=n={len(raws)}:v=0:a=1"
        tmp = f"{OUT}/raw/{name}__{mode}__joined.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex", joined, tmp], check=True)
        cur, _ = lufs_of(tmp); gain = TARGET - cur
        chain = f"volume={gain:.2f}dB,alimiter=limit=0.70:attack=2:release=50:level=false"
        allmp3 = f"{OUT}/{name}__{mode}.mp3"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-af", chain, "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k", allmp3], check=True)
        got, tp = lufs_of(allmp3)
        durs, wers, heards = [], [], []
        for (lid, text), r in zip(LINES, raws):
            mp3 = f"{OUT}/lines/{name}__{mode}__{lid}.mp3"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", r, "-af", f"{TRIM},highpass=f=80,{chain},apad=pad_dur=0.06", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k", mp3], check=True)
            durs.append(round(g.ffprobe_info(mp3)["duration"], 2))
        heard = g.stt_transcribe(allmp3, KEY)
        ref = " ".join(t for _, t in LINES)
        return dict(name=name, mode=mode, file=allmp3, f0=round(pitch, 1), noise=vq["noise_db"], decay=vq["decay_ms"] or 0, hf=vq["hf"], gain=round(gain, 1), lufs=got, tp=tp, durs=durs, wer=round(g.word_error_rate(ref, heard), 3), heard=heard)
    except Exception as e:
        return dict(name=name, mode=mode, error=str(e)[:300])
import sys
jobs = [(n, m) for n in CANDS for m in MODES if not sys.argv[1:] or n in sys.argv[1:]]
with cf.ThreadPoolExecutor(1 if sys.argv[1:] else 4) as ex: res = list(ex.map(one, jobs))
old = json.load(open(OUT + "/metrics.json")) if sys.argv[1:] else []
res = [r for r in old if r["name"] not in sys.argv[1:]] + res
json.dump(res, open(OUT + "/metrics.json", "w"), indent=1)
for r in sorted(res, key=lambda r: (r["name"], r["mode"])):
    if "error" in r: print(r["name"], r["mode"], "ERROR", r["error"]); continue
    print(f"{r['name']:26s} {r['mode']:5s} f0={r['f0']:5.1f} noise={r['noise']:6.1f} decay={r['decay']:4.0f} hf={r['hf']:6.1f} gain={r['gain']:+5.1f} I={r['lufs']:.1f} TP={r['tp']:.1f} wer={r['wer']:.0%} durs={r['durs']}\n     {r['heard']}")
print("total spent", get("/user/subscription")["character_count"] - 118663)
