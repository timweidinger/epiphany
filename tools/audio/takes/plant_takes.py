# Voices for the longer plant opening (ACT1_STORY.md 14.1, approved 2026-12-11, hard cap 44,987 credits).
# Spends credits. Usage, from the repo root:
#   python3 tools/audio/takes/plant_takes.py audition          # each finalist reads one real line of its role
#   python3 tools/audio/takes/plant_takes.py takes [id ...]    # the chosen voices: a plain and a cued take a line (SEED=n for retakes)
#   python3 tools/audio/takes/plant_takes.py roger [id ...]    # Roger's three thoughts through ptakes
import sys, os, json
sys.argv, ARGS = sys.argv[:1], sys.argv[1:]
import ptakes as P
from direct import *
import concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_plant_cast"; os.makedirs(OUT + "/raw", exist_ok=True)
MODEL = "eleven_multilingual_v2"
# role: (finalists, voice settings). The first finalist is the default until CHOSEN says otherwise.
ROLES = {
 "stan": (["qA5SHJ9UjGlW2QwXWR7w", "YEkUdc7PezGaXaRslSHB"], {"stability": 0.40, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}),
 "devon": (["QhpsGjDKZmM9qRYdMhBD", "f5HLTX707KIM4SzJYzSz", "h2I5OFX58E5TL5AitYwR"], {"stability": 0.40, "similarity_boost": 0.8, "style": 0.30, "use_speaker_boost": True, "speed": 1.12}),
 "marek": (["xsSg7GkDPDhaGZpbKOLn", "TTyZrDYo6LQowrH8mixJ"], {"stability": 0.60, "similarity_boost": 0.8, "style": 0.10, "use_speaker_boost": True}),
 "hector": (["KcKr4ICZEt7dUvSeC7gx", "sDh3eviBhiuHKi0MjTNq"], {"stability": 0.55, "similarity_boost": 0.8, "style": 0.15, "use_speaker_boost": True}),
 "glen": (["x5jKBpAQmZ4pPWHh3xl6", "l7mlSJVCAXDwFX44amqm"], {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}),
 "dale": (["kSSJYNGo5Kev6qgwVloV"], {"stability": 0.50, "similarity_boost": 0.8, "style": 0.20, "use_speaker_boost": True}),
}
CHOSEN = json.load(open(OUT + "/chosen_voices.json")) if os.path.exists(OUT + "/chosen_voices.json") else {}
# id: (role, text, cue for the context take: unspoken text after the line that sets its delivery)
LINES = {
 "v_lk_stan_doughnuts": ("stan", "I'm telling you, it's doughnuts. Nobody calls an all-hands at nine in the morning without doughnuts.", " he said loudly, grinning, leaning on the lockers."),
 "v_lk_devon_contract": ("devon", "Or it's the Meridian contract. My cousin in shipping says they had suits walking press three all week.", " he said quickly, eager, believing it."),
 "v_lk_marek_suits": ("marek", "Suits walk the floor when they're buying. Or when they're selling. Never when they're handing out raises.", " he said slowly and flatly, without looking up."),
 "v_lk_hector_house": ("hector", "Don't say selling. Rosa just put the deposit down on the bigger house.", " he said quietly, worried, half to himself."),
 "v_lk_stan_bathrooms": ("stan", "Relax. Whoever buys us still needs somebody who knows where the bathrooms are.", " he said, trying to lighten the room."),
 "v_lk_devon_quarter": ("devon", "Could be bonuses. We beat the quarter. It said so right on the board.", " he said hopefully, a little too fast."),
 "v_lk_marek_four": ("marek", "Kid, I've sat through four of these. Good news, they put in your check. Bad news, they call a meeting.", " he said, tired but not unkind."),
 "v_lk_hector_friday": ("hector", "Then why nine o'clock? Bad news they do on a Friday afternoon.", " he asked, grasping for a reason."),
 "v_lk_marek_friday": ("marek", "It's Friday, Hector.", " he said, deadpan."),
 "v_lk_stan_rog": ("stan", "Rog. You settle it. Doughnuts or the axe?", " he called out, too loud, wanting a laugh."),
 "v_lk_marek_coffee": ("marek", "Leave him be. Man hasn't had his coffee.", " he said gruffly."),
 "v_pa_allhands": ("dale", "Line four, shut it down. All hands to the break area. Five minutes.", " he read flatly over the speakers."),
 "v_ah_mgr_morning": ("glen", "Morning, everybody. I'll keep this short. I know the line doesn't run itself.", " he said with practiced warmth."),
 "v_ah_mgr_year": ("glen", "It's been a hard year for this whole industry. Orders are down, steel is up. You've all seen it.", " he said, reasonable and rehearsed."),
 "v_ah_mgr_leaner": ("glen", "Corporate has asked every plant to find a leaner way forward. And Halvorsen is going to come out of this stronger.", " he said, a little too brightly."),
 "v_ah_mgr_staffing": ("glen", "Part of that means some adjustments to staffing. Your supervisors will be speaking with some of you today. Individually.", " he said slowly, reading carefully off a card."),
 "v_ah_mgr_thanks": ("glen", "I want to thank every one of you for what you give this place. That's all. Have a safe day.", " he said quickly, relieved to be done."),
 "v_ah_marek": ("marek", "There it is.", " he said low, to nobody."),
 "v_ah_hector": ("hector", "Individually. What's individually mean?", " he whispered under his breath, scared."),
 "v_ah_stan": ("stan", "Means no doughnuts.", " he said quietly, no joke left in him."),
}
AUDITION = {"stan": "v_lk_stan_doughnuts", "devon": "v_lk_devon_contract", "marek": "v_lk_marek_suits", "hector": "v_lk_hector_house", "glen": "v_ah_mgr_year"}
ROGER = {
 "p_lk_suits": ("Eleven years. Never once saw a suit on our floor.", "uneasy, quiet", "flat"),
 "p_lk_doughnuts": ("Doughnuts. Let it be doughnuts.", "half a joke, half a prayer", "flat"),
 "p_ah_who": ("Leaner. They never say who.", "flat", "flat"),
}
P.L.update(ROGER); P.OUT = OUT + "/roger"; os.makedirs(P.OUT + "/raw", exist_ok=True)
def voice_for(role): return CHOSEN.get(role) or ROLES[role][0][0]
def one(job):
    cid, vid, var, seed = job; role, text, cue = LINES[cid]
    base = f"{cid}__{vid[:6]}__{var}__s{seed}"; raw = f"{OUT}/raw/{base}.wav"; mp3 = f"{OUT}/{base}.mp3"
    try:
        tts(text, MODEL, ROLES[role][1], seed, raw, voice=vid, nxt=cue if var == "context" else None)
        lufs, tp = master(raw, mp3, cid); vq = g.measure_vq(raw); a = analyze(raw, mp3, [])
        return dict(clip=cid, role=role, voice=vid, var=var, seed=seed, text=text, next_text=cue if var == "context" else None, file=mp3, raw=raw,
                    noise=vq["noise_db"], decay=vq["decay_ms"], wer=round(g.word_error_rate(text, a["heard"]), 3), wps=round(len(text.split()) / max(a["dur"], 0.1), 2), **a)
    except Exception as e: return dict(clip=cid, voice=vid, var=var, seed=seed, error=str(e)[:300])
def save(res):
    mp = OUT + "/metrics.json"; old = json.load(open(mp)) if os.path.exists(mp) else []
    keep = {(r["clip"], r["voice"], r["var"], r["seed"]) for r in res}
    json.dump([r for r in old if (r["clip"], r["voice"], r["var"], r["seed"]) not in keep] + res, open(mp, "w"), indent=1)
    return old
if __name__ == "__main__":
    mode, ids = (ARGS[0] if ARGS else "takes"), ARGS[1:]
    before = get("/user/subscription")["character_count"]
    if mode == "roger":
        jobs = [(pid, v, 1) for pid in (ids or list(ROGER)) for v in ("base", "directed")]
        with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(P.one, jobs))
        mp = P.OUT + "/metrics.json"; old = json.load(open(mp)) if os.path.exists(mp) else []
        json.dump(old + res, open(mp, "w"), indent=1)
        for r in res: print(r.get("id"), r.get("var"), r.get("dur"), r.get("rise"), r.get("db"), r.get("exact"), r.get("heard"), r.get("error", ""))
    else:
        mp = OUT + "/metrics.json"; have = json.load(open(mp)) if os.path.exists(mp) else []
        def done(c, v, var, s): return any(r["clip"] == c and r["voice"] == v and r["var"] == var and r["seed"] == s and "error" not in r for r in have)
        if mode == "audition": jobs = [(AUDITION[role], vid, "punct", 1) for role in AUDITION for vid in ROLES[role][0]]
        else: jobs = [(c, voice_for(LINES[c][0]), var, int(os.environ.get("SEED", "1"))) for c in (ids or list(LINES)) for var in ("punct", "context")]
        jobs = [j for j in jobs if not done(*j)]
        print(len(jobs), "takes to record")
        with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
        save(res)
        for r in res:
            if "error" in r: print(r["clip"], r["voice"][:6], "ERROR", r["error"]); continue
            print(f"{r['clip']:22s} {r['voice'][:6]} {r['var']:7s} dur={r['dur']:5.2f} wps={r['wps']} noise={r['noise']:6.1f} decay={r['decay']} wer={r['wer']:.0%} end={r['end_db']:+5.1f}dB/{r['end_st']}st f0={r.get('f0')} heard={r['heard']}")
    after = get("/user/subscription")["character_count"]
    print("this run", after - before, "total spent", after - 118663)
