import sys; sys.argv = sys.argv[:1]
import ptakes as P
from ptakes import *
jobs = [(pid, v, s) for pid in ("p_dry", "p_wrong_c") for v in ("base", "directed") for s in range(3, 7)]
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(P.one, jobs))
# sounds: gentler trim so a quiet breath survives
T2 = P.TRIM.replace("-45dB", "-62dB")
mp = P.OUT + "/metrics.json"; old = json.load(open(mp))
for r in old:
    if r["id"] in P.SOUNDS:
        raw = r["file"].replace("/takes/", "/takes/raw/").replace(".mp3", ".wav")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", f"{T2},highpass=f=80,volume={P.GAIN}dB,alimiter=limit=0.70:attack=2:release=50:level=false,apad=pad_dur=0.06", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k", r["file"]], check=True)
        r["dur"] = round(g.ffprobe_info(r["file"])["duration"], 2); r["db"] = P.speech_db(r["file"]); r["heard"] = g.stt_transcribe(r["file"], KEY)
        x = pcm16k(r["file"]); r["peak"] = round(20 * math.log10(max(max(abs(v) for v in x), 1e-6)), 1)
        print(r["id"], r["seed"], r["dur"], r["db"], r["peak"], r["heard"])
json.dump(old + res, open(mp, "w"), indent=1)
for r in res: print(r["id"], r["var"], r["seed"], r["dur"], r["rise"], r["db"], r["heard"])
