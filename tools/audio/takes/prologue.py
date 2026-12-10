import sys, os, json
sys.argv, ARGS = sys.argv[:1], sys.argv[1:]
import ptakes as P
from direct import *
import concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_prologue"; os.makedirs(OUT + "/raw", exist_ok=True)
P.OUT = OUT + "/player"; os.makedirs(P.OUT + "/raw", exist_ok=True)
ROGER = {
 "p_pro_early": ("Twenty minutes early. Again.", "dry, out of habit", "flat"),
 "p_pro_flyer": ("That's new.", "mildly noticing", "flat"),
 "p_pro_nothing": ("Probably nothing.", "not believing it", "flat"),
 "p_pro_rhythm": ("Same bracket. Eleven years.", "flat, not bitter", "flat"),
 "p_pro_stopped": ("That's not a jam.", "quiet, knowing", "flat"),
 "p_pro_minute": ("A minute.", "wary, repeating it", "flat"),
 "p_pro_eleven": ("Eleven years.", "quiet, stunned", "flat"),
 "p_pro_dont_look": ("Don't look at anybody.", "low, to himself", "flat"),
 "p_pro_money": ("House payment's due on the first.", "quiet fear, practical", "flat"),
 "p_pro_badge": ("Can't even clock out.", "a little bitter humor", "flat"),
 "p_pro_okay": ("Okay. Get to the car.", "steadying himself", "flat"),
 "p_pro_gauge": ("No. Not today.", "tired dread", "flat"),
 "p_pro_kidding": ("You've got to be kidding me.", "tired disbelief, not shouting", "flat"),
}
P.L.update(ROGER)
DAVID_VS = {"stability": 0.40, "similarity_boost": 0.8, "style": 0.30, "use_speaker_boost": True}
CAST = {
 "dale": ("kSSJYNGo5Kev6qgwVloV", {"stability": 0.5, "similarity_boost": 0.8, "style": 0.2, "use_speaker_boost": True}, " he said quietly, tired, not unkind."),
 "linda": ("umwdC76NumBsGtudno3p", {"stability": 0.65, "similarity_boost": 0.8, "style": 0.05, "use_speaker_boost": True}, " she said evenly, reading from a script."),
 "david": (DAVID, DAVID_VS, None),
}
LINES = {
 "n_pro_open": ("david", "Roger had worked the end of line four at Halvorsen Stamping for eleven years.", "Roger had worked the end of line four, at Halvorsen Stamping, for eleven years.", " he said, low and unhurried, remembering."),
 "n_open_pro": ("david", "He made it home with the needle in the red. By Saturday morning, the car was dripping on the floor.", "He made it home with the needle in the red. By Saturday morning... the car was dripping on the floor.", " he said, flat and plain."),
 "v_pro_dale_office": ("dale", "Roger. Need you in the office a minute.", None, None),
 "v_pro_dale_work": ("dale", "It's not about your work.", None, None),
 "v_pro_dale_sorry": ("dale", "I'm sorry, Roger.", None, None),
 "v_pro_linda_seat": ("linda", "Have a seat, Roger. This won't take long.", None, None),
 "v_pro_linda_cut": ("linda", "Due to lost volume, Halvorsen is eliminating twelve positions on the press lines, effective today.", None, None),
 "v_pro_linda_envelope": ("linda", "Your final check and severance details are in the envelope.", None, None),
 "v_pro_linda_badge": ("linda", "I'll need your badge.", None, None),
}
def one(job):
    cid, var, seed = job; who, text, say, cue = LINES[cid]; vid, vs, ccue = CAST[who]
    base = f"{cid}__{var}__s{seed}"; raw = f"{OUT}/raw/{base}.wav"; mp3 = f"{OUT}/{base}.mp3"
    try:
        tts(say or text, "eleven_multilingual_v2", vs, seed, raw, voice=vid, nxt=(cue or ccue) if var == "context" else None)
        lufs, tp = master(raw, mp3, cid); vq = g.measure_vq(raw); a = analyze(raw, mp3, [])
        return dict(clip=cid, who=who, var=var, seed=seed, text=text, say=say or text, next_text=(cue or ccue) if var == "context" else None, file=mp3, raw=raw, noise=vq["noise_db"], **a)
    except Exception as e: return dict(clip=cid, var=var, seed=seed, error=str(e)[:300])
if __name__ == "__main__":
    before = get("/user/subscription")["character_count"]
    jobs = [(c, v, s) for c in LINES for v, s in (("punct", 1), ("punct", 2), ("context", 1))]
    pjobs = [(c, v, s) for c in ROGER for v, s in (("base", 1), ("base", 2), ("directed", 1))]
    with cf.ThreadPoolExecutor(3) as ex:
        res = list(ex.map(one, jobs)); pres = list(ex.map(P.one, pjobs))
    json.dump(res, open(OUT + "/metrics.json", "w"), indent=1); json.dump(pres, open(P.OUT + "/metrics.json", "w"), indent=1)
    for r in res + pres:
        if "error" in r: print(r.get("clip", r.get("id")), "ERROR", r["error"]); continue
        if "clip" in r: print(f"{r['clip']:22s} {r['var']:7s} s{r['seed']} dur={r['dur']:5.2f} noise={r['noise']:6.1f} end={r['end_db']:+5.1f}dB/{r['end_st']}st heard={r['heard']}")
        else: print(f"{r['id']:22s} {r['var']:8s} s{r['seed']} dur={r['dur']:5.2f} rise={r['rise']} db={r['db']} exact={r['exact']} heard={r['heard']}")
    after = get("/user/subscription")["character_count"]
    print("this run", after - before, "total spent", after - 118663)
