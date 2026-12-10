from direct import *
import concurrent.futures as cf
ROGER = "CwhRBWXzGAHq8TQ4Fs17"; V3 = {"stability": 0.5, "similarity_boost": 0.8}; D = "[quietly, thinking out loud to himself] "
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_player_voice/roger_tests"; os.makedirs(OUT + "/raw", exist_ok=True)
TRIM = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse"
GAIN = 2.6  # dB, the per-voice gain that put the picked audition file at -19 LUFS
TESTS = {
 "six_weeks": (D + "Six weeks?", "Six weeks?"),
 "six_weeks_plain": ("Six weeks?", "Six weeks?"),
 "huh": (D + "Huh.", "Huh."),
 "exhale_tag": (D + "[exhales]", ""),
 "exhale_desc": ("[a short, quiet exhale through the nose]", ""),
 "laugh_breath": (D + "[a short breath of a laugh]", ""),
 "laugh_tag": ("[quietly] [chuckles]", ""),
}
def tail_pitch(wav):
    x = pcm16k(wav); sr = 16000
    ps = []
    for i in range(0, len(x) - 640, 320):
        p = frame_pitch(x[i:i+640]); 
        if p: ps.append((i / sr, p))
    if len(ps) < 4: return None, None, len(ps)
    med = statistics.median(p for _, p in ps); n = max(2, len(ps) // 4)
    first = statistics.median(p for _, p in ps[:len(ps) - n]); last = statistics.median(p for _, p in ps[-n:])
    return round(med, 1), round(12 * math.log2(last / first), 1), len(ps)
def one(job):
    tid, seed = job; say, ref = TESTS[tid]; raw = f"{OUT}/raw/{tid}__s{seed}.wav"; mp3 = f"{OUT}/{tid}__s{seed}.mp3"
    try:
        tts(say, "eleven_v3", V3, seed, raw, voice=ROGER)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", f"{TRIM},highpass=f=80,volume={GAIN}dB,alimiter=limit=0.70:attack=2:release=50:level=false,apad=pad_dur=0.06", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k", mp3], check=True)
        heard = g.stt_transcribe(mp3, KEY); med, rise, nv = tail_pitch(raw)
        x = pcm16k(mp3); pk = max(abs(v) for v in x) if x else 0
        return dict(test=tid, seed=seed, dur=round(g.ffprobe_info(mp3)["duration"], 2), heard=heard, f0=med, end_rise_st=rise, voiced_frames=nv, peak_db=round(20 * math.log10(max(pk, 1e-6)), 1))
    except Exception as e: return dict(test=tid, seed=seed, error=str(e)[:200])
seeds = {"six_weeks": range(1, 9), "six_weeks_plain": range(1, 4)}
jobs = [(t, s) for t in TESTS for s in seeds.get(t, range(1, 5))]
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
json.dump(res, open(OUT + "/metrics.json", "w"), indent=1)
for r in res: print(r)
print("total spent", get("/user/subscription")["character_count"] - 118663)
