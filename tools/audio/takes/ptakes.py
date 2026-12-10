from direct import *
import concurrent.futures as cf, sys
ROGER = "CwhRBWXzGAHq8TQ4Fs17"; V3 = {"stability": 0.5, "similarity_boost": 0.8}; D = "[quietly, thinking out loud to himself] "
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_player_voice/takes"; os.makedirs(OUT + "/raw", exist_ok=True)
TRIM = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse"
GAIN = 2.6
# id: (text, delivery tag, intent)   intent: flat | rise | trail | sound
L = {
 "p_not_condensation": ("That's not condensation.", "flat, certain", "flat"), "p_coolant": ("Coolant.", "flat, a diagnosis", "flat"),
 "p_door_first_a": ("Door first.", "mild, correcting himself", "flat"), "p_door_first_b": ("Not with the door down.", "mild, correcting himself", "flat"), "p_door_first_c": ("Open the door.", "patient", "flat"),
 "p_still_cold": ("Still cold?", "puzzled", "rise"), "p_there": ("There.", "quiet, focused", "flat"), "p_plastic": ("Of course it's plastic.", "dry, unsurprised", "flat"),
 "p_sure_it_isnt": ("Sure it isn't.", "dry disbelief", "flat"), "p_too_hot_a": ("Too hot.", "quick", "flat"), "p_too_hot_b": ("Not yet.", "patient", "flat"), "p_too_hot_c": ("Give it time.", "patient", "flat"),
 "p_stuck_a": ("Come on.", "straining, with effort", "flat"), "p_stuck_b": ("Let go.", "straining, with effort", "flat"), "p_stuck_c": ("There it goes.", "relieved, releasing", "flat"),
 "p_rusted": ("Rusted through.", "flat", "flat"), "p_chewed": ("Chewed up.", "flat", "flat"), "p_cant_read": ("Can't read it.", "muttering", "flat"),
 "p_six_weeks": ("Six weeks?", "disbelief", "rise"), "p_wait_a_second": ("Wait a second...", "slowly, a thought arriving", "trail"), "p_still_works": ("It still works.", "quiet realization", "flat"),
 "p_eighty_two": ("Eighty-two.", "carefully, reading it off", "flat"), "p_eighty_two_again": ("Eighty-two again.", "a little faster", "flat"), "p_eight_mm": ("Eight millimeters.", "reading it off", "flat"),
 "p_everybody": ("It's everybody.", "low, realizing", "flat"), "p_same_seam": ("Same seam.", "certain", "flat"), "p_keep_the_wax": ("Keep the wax.", "deciding", "flat"),
 "p_of_course_leaks": ("Of course it leaks.", "dry, at himself", "flat"), "p_still_weeping": ("Still weeping.", "annoyed, quiet", "flat"), "p_dry": ("Dry.", "small satisfaction", "flat"),
 "p_come_on_open": ("Come on, open.", "willing it, tense", "flat"), "p_late": ("Late.", "flat", "flat"), "p_binding": ("It's binding.", "a diagnosis", "flat"), "p_worse": ("Worse.", "flat", "flat"),
 "p_nine_forty": ("Nine forty.", "flat, absorbing it", "flat"), "p_sure_you_will": ("Sure you will.", "dry", "flat"), "p_well_see": ("We'll see.", "quiet, level", "flat"),
 "p_twelve_flat": ("Twelve flat.", "satisfied", "flat"), "p_on_time": ("Right on time.", "plain", "flat"),
 "p_wrong_a": ("Not that one.", "mild", "flat"), "p_wrong_b": ("Other way.", "mild", "flat"), "p_wrong_c": ("Nope.", "mild", "flat"), "p_wrong_d": ("Wrong side.", "mild", "flat"),
 "p_eureka_82": ("Eighty-two.", "almost a whisper, holding his breath", "flat"), "p_it_works": ("It works.", "quiet, sure, not triumphant", "flat"),
 "p_dry_car": ("Dry.", "low, relieved", "flat"), "p_seven_minutes": ("Seven minutes.", "impressed, understated", "flat"), "p_this_early": ("This early?", "half awake", "rise"),
 "p_huh": ("Huh.", "small surprise", "flat"),
}
SOUNDS = {"p_exhale": "[a short, quiet exhale through the nose] ...", "p_laugh": "[a short breath of a laugh] Heh."}
MANY = {"p_still_cold", "p_six_weeks", "p_this_early", "p_wait_a_second", "p_still_works", "p_eureka_82", "p_it_works"}
def tail_pitch(wav):
    x = pcm16k(wav); sr = 16000; ps = []
    for i in range(0, len(x) - 640, 320):
        p = frame_pitch(x[i:i+640])
        if p: ps.append(p)
    if len(ps) < 4: return None, None
    n = max(2, len(ps) // 4)
    return round(statistics.median(ps), 1), round(12 * math.log2(statistics.median(ps[-n:]) / statistics.median(ps[:len(ps) - n])), 1)
def speech_db(mp3):
    x = pcm16k(mp3); hop = 320
    pw = sorted(sum(v * v for v in x[i:i+hop]) / hop for i in range(0, len(x) - hop, hop))
    top = pw[int(len(pw) * 0.5):] or [1e-10]
    return round(10 * math.log10(max(sum(top) / len(top), 1e-10)), 1)
def one(job):
    pid, var, seed = job
    if pid in SOUNDS: say, ref = SOUNDS[pid], ""
    else:
        text, tag, _ = L[pid]; ref = text
        say = D + text if var == "base" else D + f"[{tag}] " + text
    raw = f"{OUT}/raw/{pid}__{var}__s{seed}.wav"; mp3 = f"{OUT}/{pid}__{var}__s{seed}.mp3"
    try:
        tts(say, "eleven_v3", V3, seed, raw, voice=ROGER)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", f"{TRIM},highpass=f=80,volume={GAIN}dB,alimiter=limit=0.70:attack=2:release=50:level=false,apad=pad_dur=0.06", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "96k", mp3], check=True)
        heard = g.stt_transcribe(mp3, KEY); med, rise = tail_pitch(raw)
        return dict(id=pid, var=var, seed=seed, say=say, file=mp3, dur=round(g.ffprobe_info(mp3)["duration"], 2), heard=heard, exact=g.norm_words(heard) == g.norm_words(ref), f0=med, rise=rise, db=speech_db(mp3))
    except Exception as e: return dict(id=pid, var=var, seed=seed, error=str(e)[-200:])
if __name__ == "__main__":
    ids = sys.argv[1:] or (list(L) + list(SOUNDS)); jobs = []
    for pid in ids:
        n = 4 if pid in MANY else 2
        if pid in SOUNDS: jobs += [(pid, "base", s) for s in range(1, 5)]
        else: jobs += [(pid, v, s) for v in ("base", "directed") for s in range(1, n + 1)]
    with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, jobs))
    mp = OUT + "/metrics.json"; old = [r for r in (json.load(open(mp)) if os.path.exists(mp) else []) if r["id"] not in ids]
    json.dump(old + res, open(mp, "w"), indent=1)
    bad = [r for r in res if "error" in r]; print(len(res), "takes,", len(bad), "errors", bad[:3])
    print("total spent", get("/user/subscription")["character_count"] - 118663)
