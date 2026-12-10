from el import *
import os, wave, sys, subprocess, struct, statistics, concurrent.futures as cf
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_narrator_us/auditions_round2"
os.makedirs(OUT + "/raw", exist_ok=True)
man = g.load_manifest(); clips = {c["id"]: c for c in man["clips"]}
CANDS = dict([
 ("chuck_miller_deep_raspy", "HIGUfNOdjuWQwwapnTRW"), ("sam_deep_americana", "iRc49NKOKzEg1DVxmcRs"), ("david_deep_southern", "0hh7H4ZVAtaGpm1VZyEN"),
 ("john_texas_deep_smooth", "7FroLDTDG92jPfUW6BlQ"), ("atlas_deep_gravelly", "3YzGaTGef0x5PLEK9yGq"), ("aaron_mccall", "i3vl9aMZeShais0QgQnh"),
 ("jimmy_rural_experienced", "BaM0BNY0ovEPFiJpeus8"), ("christian_warm_documentary", "KMLpM4tgKxYUlv81Ue0p"), ("damyen_gravel_velvet", "cLZJjgQQOC6OGbBGwVS6"),
 ("bill_american_south", "904GxMGdESbkMtNiWylt"), ("matthew_old_outlaw", "dWi43pgmQOjZTMYtl9lg"), ("the_doc_midwestern", "yE92kjHV7JLsMwRaRjeg"),
 ("wyatt_wise_rustic", "YXpFCvM1S3JbWEJhoskW"), ("tucker_thomas_deep", "EI3BL0ECeQayX8N4doHx"), ("sully_mature_deep", "wAGzRVkxKEs8La0lmdrE"), ("brian_stock", "nPczCjzI2devNBz1zQrb"),
])
def f0(path):
    sr = 8000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = [v / 32768 for v in struct.unpack(f"<{len(raw)//2}h", raw)]
    out = []; n = 400
    for i in range(0, len(x) - n, n):
        fr = x[i:i+n]; m = sum(fr) / n; fr = [v - m for v in fr]
        e = sum(v * v for v in fr)
        if e / n < 0.0009: continue
        best, bk = 0, 0
        for k in range(sr // 260, sr // 50):
            ac = sum(fr[j] * fr[j + k] for j in range(n - k)) * n / (n - k)
            if ac > best * 1.05: best, bk = ac, k
        if bk and best > 0.4 * e: out.append(sr / bk)
    return statistics.median(out) if out else 0.0
def run(name, cid, model="eleven_multilingual_v2", stab=0.40, tag="v2"):
    vid = CANDS[name]; c = clips[cid]; base = f"{name}__{cid}__{tag}"
    raw = f"{OUT}/raw/{base}.wav"; mp3 = f"{OUT}/{base}.mp3"
    try:
        if not os.path.exists(raw):
            vs = {"stability": stab, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True} if model != "eleven_v3" else {"stability": stab, "similarity_boost": 0.8}
            data = g.api_post(f"/text-to-speech/{vid}?output_format=pcm_44100", {"text": c["text"], "model_id": model, "voice_settings": vs, "seed": int(c["seed"])}, accept="audio/pcm", key=KEY, timeout=300)
            with wave.open(raw, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(data)
        lufs, tp = g.master_voice(raw, mp3, c, {"phone_eq": False}, man["targets"])
        vq = g.measure_vq(raw); heard = g.stt_transcribe(mp3, KEY); wer = g.word_error_rate(c["text"], heard)
        r = dict(name=name, clip=cid, tag=tag, file=mp3, dur=round(g.ffprobe_info(mp3)["duration"], 2), f0=round(f0(raw), 1), noise=vq["noise_db"], decay=vq["decay_ms"] or 0, hf=vq["hf"], wer=round(wer, 3), lufs=lufs, tp=tp, heard=heard)
        return r
    except Exception as e:
        return dict(name=name, clip=cid, tag=tag, error=str(e)[:200])
if __name__ == "__main__":
    jobs = [(n, "v_intro_1") for n in CANDS]
    with cf.ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda a: run(*a), jobs))
    json.dump(res, open(OUT + "/metrics_pass1.json", "w"), indent=1)
    for r in sorted(res, key=lambda r: r.get("noise", 0)):
        if "error" in r: print(r["name"], "ERROR", r["error"]); continue
        print(f"{r['name']:28s} f0={r['f0']:5.1f}Hz noise={r['noise']:6.1f} decay={r['decay']:4.0f}ms hf={r['hf']:6.1f} wer={r['wer']:.0%} dur={r['dur']:5.2f}s")
