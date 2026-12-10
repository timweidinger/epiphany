# Records epi-story's 45 extra Roger thoughts (approved 2026-12-10): one plain and one directed take
# per line, four for the question. Rerun with ids to retake only those (next seeds). Spends credits.
# Usage: python3 tools/audio/takes/roger_more.py [id ...]
import sys, os, json
sys.argv, ARGS = sys.argv[:1], sys.argv[1:]
import ptakes as P
from direct import *
import concurrent.futures as cf
P.OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_player_voice/takes_more"; os.makedirs(P.OUT + "/raw", exist_ok=True)
# id: (text, delivery tag for the directed take, intent)
MORE = {
 "p_look_stub": ("Twenty-four hundred. That's it.", "flat, reading the number, quiet dismay", "flat"),
 "p_look_bills": ("Power, phone, gas. All due.", "tired, listing them off", "flat"),
 "p_look_photo": ("Haven't told them yet.", "quiet, guilty", "flat"),
 "p_look_phone": ("Should call somebody. Not yet.", "low and flat, putting it off", "flat"),
 "p_look_car": ("Fifteen years. Don't quit on me now.", "half under his breath, talking to the car", "flat"),
 "p_look_valve": ("Twelve dollars of plastic. Figures.", "dry, unsurprised", "flat"),
 "p_look_calendar": ("First of the month. Close.", "quiet worry", "flat"),
 "p_look_lot": ("Same spot as always.", "flat, habit", "flat"),
 "p_look_clock": ("Punched that thing ten thousand times.", "flat, dry, a little bitter", "flat"),
 "p_look_locker": ("Not much to show for it.", "quiet, flat", "flat"),
 "p_look_notebook": ("Dad's handwriting. Still neat.", "soft, fond", "flat"),
 "p_look_vise": ("Dad's vise. Still square.", "flat, quiet approval, a statement", "flat"),
 "p_look_dyno": ("Haven't fired this up in years.", "mildly surprised at himself", "flat"),
 "p_quiet_1": ("Should've seen it coming.", "quiet regret", "flat"),
 "p_quiet_2": ("One thing at a time.", "steadying himself", "flat"),
 "p_quiet_3": ("Fix the car first.", "deciding", "flat"),
 "p_quiet_4": ("Hands still smell like oil.", "quiet, noticing", "flat"),
 "p_quiet_5": ("Monday's going to be strange.", "low, uneasy", "flat"),
 "p_quiet_6": ("Twenty-four hundred won't last.", "quiet worry, practical", "flat"),
 "p_quiet_7": ("Stamping brackets. Great resume.", "dry, self-mocking", "flat"),
 "p_quiet_8": ("Could pick up nights somewhere.", "thinking it over", "flat"),
 "p_quiet_9": ("Dad would've figured this out.", "quiet, wistful", "flat"),
 "p_quiet_10": ("Don't think about Monday.", "firm with himself", "flat"),
 "p_quiet_11": ("Coffee first. Then panic.", "deadpan", "flat"),
 "p_quiet_12": ("Quiet without the presses.", "low, noticing", "flat"),
 "p_beat_manual": ("Diagram's no help.", "dry, unimpressed", "flat"),
 "p_beat_quote": ("Three eighty-nine. For that?", "incredulous, the question rising at the end", "rise"),
 "p_beat_saw": ("Let's see your insides.", "curious, focused", "flat"),
 "p_beat_spring": ("That spring's half gone.", "a diagnosis", "flat"),
 "p_beat_bore": ("Bare plastic bore. That's why.", "realizing, certain", "flat"),
 "p_beat_drawing": ("Cup, pin, spool, body.", "methodical, ticking them off", "flat"),
 "p_fit_backwards": ("Wrong way round.", "mild, correcting himself", "flat"),
 "p_fit_seat": ("Doesn't seat.", "mild frustration", "flat"),
 "p_fit_tight": ("Too tight. Back it off.", "careful", "flat"),
 "p_fit_force": ("Don't force it.", "patient, to himself", "flat"),
 "p_fit_snug": ("That's snug.", "small satisfaction", "flat"),
 "p_fit_next": ("Good. Next.", "brisk and flat, moving on", "flat"),
 "p_fit_half": ("Halfway. Don't get cocky.", "dry, warning himself", "flat"),
 "p_fit_last": ("Last one.", "quiet, focused", "flat"),
 "p_dyno_watch": ("Okay. Watch the pin.", "focused, tense", "flat"),
 "p_dyno_towel": ("Towel's still clean.", "quiet hope", "flat"),
 "p_dyno_again": ("Run it again.", "deciding", "flat"),
 "p_dyno_numbers": ("Write that down.", "quick, certain", "flat"),
 "p_drive_needle": ("Needle's sitting right. Finally.", "relieved", "flat"),
 "p_drive_quiet": ("Engine sounds happy.", "content, quiet", "flat"),
}
P.L.update(MORE)
if __name__ == "__main__":
    mp = P.OUT + "/metrics.json"; old = json.load(open(mp)) if os.path.exists(mp) else []
    ids = ARGS or list(MORE); jobs = []
    for pid in ids:
        have = [r["seed"] for r in old if r["id"] == pid]; s0 = (max(have) if have else 0) + 1
        n = 2 if MORE[pid][2] == "rise" else 1
        jobs += [(pid, v, s) for v in ("base", "directed") for s in range(s0, s0 + n)]
    before = get("/user/subscription")["character_count"]
    with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(P.one, jobs))
    json.dump(old + res, open(mp, "w"), indent=1)
    for r in res:
        if "error" in r: print(r["id"], "ERROR", r["error"]); continue
        print(f"{r['id']:18s} {r['var']:8s} s{r['seed']} dur={r['dur']:4.2f} rise={r['rise']} db={r['db']} exact={r['exact']} heard={r['heard']}")
    after = get("/user/subscription")["character_count"]
    print(len(res), "takes; this run", after - before, "total spent", after - 118663)
