"""Studio-quality audit of the plant opening voice lines against David and Roger.

Usage (from the repo root, ffmpeg on PATH, no network, no credits):
    PYTHONDONTWRITEBYTECODE=1 python3 tools/proofs/plant_studio_qc.py [--out DIR] [--ids a,b]

Reads the shipped masters in public/audio/ and the raw 44.1 kHz takes in
/home/tim/dirac/docs/epiphany/proofs/r17_act1_masters/<id>.wav. Writes
qc.json, qc.md (per-line table) and spectrograms.png to --out.

Checks per line:
  shipped master: format, integrated loudness (LUFS), true peak (dBTP), tail level, a stray blip
                  before the first or after the last word (tools/audio/takes/trim_end_blips.py)
  raw take: noise bed between words, energy above 8 kHz, clipped samples,
            clicks in quiet stretches, spike rate in speech, chunk-join glitches
            (tools/audio/takes/fix_chunk_clicks.py, above -80 dBFS), pitch jumps, spectral flatness
            in voiced frames (a metallic or warbly proxy)
Every threshold is relative to the David and Roger reference lines, measured
the same way in the same run.
"""
import argparse, json, math, os, re, statistics, struct, subprocess, sys
from concurrent.futures import ProcessPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "tools/audio/takes"))
from fix_chunk_clicks import flagged as chunk_joins  # noqa: E402
from trim_end_blips import blips as end_blips, read as read16  # noqa: E402

RAW_DIR = "/home/tim/dirac/docs/epiphany/proofs/r17_act1_masters"
PLANT = ["v_lk_stan_doughnuts", "v_lk_devon_contract", "v_lk_marek_suits", "v_lk_hector_house", "v_lk_stan_bathrooms",
         "v_lk_devon_quarter", "v_lk_marek_four", "p_lk_suits", "v_lk_hector_friday", "v_lk_marek_friday", "v_lk_stan_rog",
         "v_lk_marek_coffee", "p_lk_doughnuts", "v_pa_allhands", "v_ah_mgr_morning", "v_ah_mgr_year", "v_ah_mgr_leaner",
         "v_ah_mgr_staffing", "v_ah_mgr_thanks", "v_ah_marek", "v_ah_hector", "v_ah_stan", "p_ah_who"]
TP_CEILING = -1.0
RAW_REFS = ["v_eureka", "n_open", "n_wait", "n_found", "n_day1", "n_proto1",
            "p_pro_early", "p_pro_flyer", "p_pro_nothing", "p_pro_rhythm", "p_pro_stopped", "p_pro_minute"]


def pcm(path, sr, af=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr)] + (["-af", af] if af else []) + ["-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return [v / 32768 for v in struct.unpack(f"<{len(raw) // 2}h", raw)]


def db(p):
    return 10 * math.log10(max(p, 1e-12))


def frames(x, hop):
    return [sum(v * v for v in x[i:i + hop]) / hop for i in range(0, len(x) - hop + 1, hop)]


def ebur(path):
    err = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    summ = err[err.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1)), float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", summ).group(1))


def fmt(path):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,bit_rate,channels", "-of", "csv=p=0", path],
                       capture_output=True, text=True).stdout.strip().split(",")
    return f"{int(o[0]) / 1000:g} kHz {int(o[2]) // 1000} kbps {'mono' if o[1] == '1' else o[1] + 'ch'}"


def pitch(fr, sr=16000):
    n = len(fr); m = sum(fr) / n; fr = [v - m for v in fr]; e = sum(v * v for v in fr)
    if e / n < 0.0004: return 0
    best, bk = 0, 0
    for k in range(sr // 300, sr // 60):
        ac = sum(fr[j] * fr[j + k] for j in range(0, n - k, 2)) * n / (n - k) * 2
        if ac > best * 1.05: best, bk = ac, k
    # A lag at the edge of the search range means no period was found (a fricative), not 300 Hz
    return sr / bk if bk and bk != sr // 300 and best > 0.45 * e else 0


def raw_checks(path):
    sr = 44100
    x = pcm(path, sr)
    hop = sr // 50
    pw = frames(x, hop)
    dbs = [db(p) for p in pw]
    loud = sorted(dbs)[int(len(dbs) * 0.95)]
    speech = [i for i, d in enumerate(dbs) if d > loud - 30]
    a, b = speech[0], speech[-1]
    # The bed is measured in pauses of 100 ms or more; shorter dips are consonants such as an aspirated h
    gaps, run = [], []
    for i in range(a, b + 1):
        if i < b and dbs[i] < loud - 35:
            run.append(dbs[i])
        else:
            if len(run) >= 5: gaps += run
            run = []
    bed = statistics.median(gaps) if gaps else None
    hf = pcm(path, sr, "highpass=f=8000:p=2,highpass=f=8000:p=2")
    hf_db = db(sum(hf[i * hop + j] ** 2 for i in speech for j in range(hop) if i * hop + j < len(hf))) - db(sum(pw[i] * hop for i in speech))
    clipped = sum(1 for v in x if abs(v) >= 0.999)
    e = [x[n] - 2 * x[n - 1] + x[n - 2] for n in range(2, len(x))]
    blk = 110
    bp = [max(abs(v) for v in e[i:i + blk]) for i in range(0, len(e) - blk + 1, blk)]
    br = [math.sqrt(sum(v * v for v in e[i:i + blk]) / blk) for i in range(0, len(e) - blk + 1, blk)]
    # Voiced speech has sharp glottal pulses, so spikes inside speech are counted
    # as a rate and judged against the references. In quiet stretches a spike is
    # an audible click by itself.
    spikes, clicks, last = 0, [], -99
    for i, p in enumerate(bp):
        ref = sorted(br[max(0, i - 10):i] + br[i + 1:i + 11])
        med = ref[len(ref) // 2] if ref else 0
        quiet = dbs[min(len(dbs) - 1, i * blk // hop)] < loud - 35
        if quiet and p > 0.003 and p > 10 * max(med, 1e-5) and i - last > 4:
            clicks.append(round(i * blk / sr, 3)); last = i
        elif not quiet and p > 0.02 and med > 0 and p > 14 * med:
            spikes += 1
    y = pcm(path, 16000)
    f0 = []
    for i in range(0, len(y) - 640, 320):
        f0.append(pitch(y[i:i + 640]))
    jumps = []
    # Only inside sustained voicing (the tracker misreads the first and last frame of a voiced stretch),
    # and only a jump that holds for the next frame too (a lone frame off by an octave or so is the tracker)
    for i in range(2, len(f0) - 1):
        if all(f0[i - 2:i + 2]):
            st = abs(12 * math.log2(f0[i] / f0[i - 1]))
            holds = abs(12 * math.log2(f0[i + 1] / f0[i])) < 2
            if holds and (5 < st < 10.5 or 13.5 < st):
                jumps.append(round(i * 0.02, 2))
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-af",
                          "aspectralstats=win_size=2048:overlap=0:measure=flatness,ametadata=print:file=-", "-f", "null", "-"],
                         capture_output=True, text=True).stdout
    flat, t = [], None
    for line in out.splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m: t = float(m.group(1)); continue
        m = re.search(r"flatness=([\d.eE+-]+)", line)
        if m and t is not None:
            k = int(t * 50)
            if k < len(dbs) and dbs[k] > loud - 15 and f0[min(len(f0) - 1, int(t * 50))]:
                flat.append(float(m.group(1)))
    return {"bed_db": None if bed is None else round(bed, 1), "hf_db": round(hf_db, 1), "clipped": clipped,
            "clicks": clicks, "spike_rate": round(spikes / max(0.1, (b - a) / 50), 1), "pitch_jumps": jumps, "flatness": round(statistics.median(flat), 4) if flat else None,
            "joins": [c for c, lv in chunk_joins(path) if lv > -80], "raw_end_db": round(statistics.mean(dbs[-3:]) - loud, 1)}


def master_checks(path):
    lufs, tp = ebur(path)
    x = pcm(path, 44100)
    pw = frames(x, 441 * 2)
    dbs = [db(p) for p in pw]
    loud = sorted(dbs)[int(len(dbs) * 0.95)]
    return {"format": fmt(path), "lufs": lufs, "tp": tp, "dur": round(len(x) / 44100, 2), "tail_db": round(statistics.mean(dbs[-3:]) - loud, 1),
            "end_blips": sorted(end_blips(read16(path)))}


def audit(cid):
    r = {"id": cid}
    r.update(master_checks(os.path.join(REPO, "public/audio", cid + ".mp3")))
    raw = os.path.join(RAW_DIR, cid + ".wav")
    if os.path.exists(raw):
        r.update(raw_checks(raw))
    return r


def refs():
    mf = json.load(open(os.path.join(REPO, "tools/audio/audio_manifest.json")))
    clips = mf["clips"] if isinstance(mf, dict) and "clips" in mf else mf
    david, roger = [], []
    for c in clips:
        cid = c.get("id", "")
        if cid in PLANT or not os.path.exists(os.path.join(REPO, "public/audio", cid + ".mp3")): continue
        v = c.get("voice")
        if v == "narrator": david.append(cid)
        elif v == "player": roger.append(cid)
    return david, roger


def spectrogram_sheet(ids, labels, out, tmp):
    tiles = []
    for i, cid in enumerate(ids):
        p = os.path.join(tmp, f"spec_{i:02d}.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(REPO, "public/audio", cid + ".mp3"), "-lavfi",
                        "showspectrumpic=s=600x160:legend=1:scale=log:color=intensity,"
                        f"drawbox=x=0:y=0:w=520:h=40:color=black:t=fill,drawtext=text='{labels[i]}':fontcolor=white:fontsize=22:x=8:y=8",
                        p], check=True)
        tiles.append(p)
    if len(tiles) % 2: tiles.append(tiles[0])
    inputs = sum((["-i", t] for t in tiles), [])
    layout = "|".join(f"{'w0' if i % 2 else '0'}_{'+'.join(['h0'] * (i // 2)) or '0'}" for i in range(len(tiles)))
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", f"xstack=inputs={len(tiles)}:layout={layout}", out], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/home/tim/dirac/docs/epiphany/proofs/r17_plant_qc")
    ap.add_argument("--ids", default=",".join(PLANT))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    ids = a.ids.split(",")
    david, roger = refs()
    # A fixed reference set, so the limits do not move when a line gains a raw take; never one under audit
    ref_raw = [c for c in RAW_REFS if c not in ids]
    with ProcessPoolExecutor() as ex:
        rows = list(ex.map(audit, ids))
        ref_master = list(ex.map(master_checks, [os.path.join(REPO, "public/audio", c + ".mp3") for c in david + roger]))
        ref_rows = list(ex.map(audit, ref_raw))
    rd = [r for c, r in zip(david + roger, ref_master) if c in david]
    rr = [r for c, r in zip(david + roger, ref_master) if c in roger]
    def span(rs, k): return [min(r[k] for r in rs), max(r[k] for r in rs)] if rs else None
    ref = {"david_n": len(rd), "roger_n": len(rr), "david_lufs": span(rd, "lufs"), "david_tp": span(rd, "tp"),
           "roger_lufs": span(rr, "lufs"), "roger_tp": span(rr, "tp"),
           "david_formats": sorted({r["format"] for r in rd}), "roger_formats": sorted({r["format"] for r in rr}),
           "raw_refs": ref_rows}
    rb = [r for r in ref_rows if r.get("bed_db") is not None]
    lim = {"bed_db": max(r["bed_db"] for r in rb) + 3 if rb else -60, "hf_db_min": min(r["hf_db"] for r in ref_rows) - 6,
           "flat_max": max(r["flatness"] or 0 for r in ref_rows) * 1.5,
           "clicks_max": max(len(r["clicks"]) for r in ref_rows), "spike_rate_max": max(r["spike_rate"] for r in ref_rows) * 1.25, "jumps_max": max(len(r["pitch_jumps"]) for r in ref_rows)}
    for r in rows:
        fails = []
        if r["tp"] > TP_CEILING: fails.append(f"true peak {r['tp']} above {TP_CEILING}")
        if r["end_blips"]: fails.append(f"stray blip at the {' and '.join(r['end_blips'])}")
        if "bed_db" in r:
            if r["bed_db"] is not None and r["bed_db"] > lim["bed_db"]: fails.append(f"noise bed {r['bed_db']}")
            if r["hf_db"] < lim["hf_db_min"]: fails.append(f"little energy above 8 kHz ({r['hf_db']})")
            if r["clipped"]: fails.append(f"{r['clipped']} clipped samples")
            if len(r["clicks"]) > lim["clicks_max"]: fails.append(f"clicks in quiet stretches at {r['clicks']}")
            if r["joins"]: fails.append(f"chunk-join glitch at samples {r['joins']}")
            if r["spike_rate"] > lim["spike_rate_max"]: fails.append(f"spike rate {r['spike_rate']}/s")
            if len(r["pitch_jumps"]) > lim["jumps_max"]: fails.append(f"pitch jumps at {r['pitch_jumps']}")
            if r["flatness"] and r["flatness"] > lim["flat_max"]: fails.append(f"flatness {r['flatness']}")
        else:
            fails.append("raw take missing")
        r["result"] = "pass" if not fails else "; ".join(fails)
    json.dump({"rows": rows, "refs": ref, "limits": lim}, open(os.path.join(a.out, "qc.json"), "w"), indent=1)
    md = ["| Line | Format | LUFS | True peak | Noise bed | >8 kHz | Clip | Quiet clicks | Spikes/s | Join glitches | Pitch jumps | Flatness | Tail | End blip | Result |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows + [dict(x, id="ref " + x["id"], result="reference") for x in ref_rows]:
        md.append(f"| {r['id']} | {r['format']} | {r['lufs']} | {r['tp']} | {r.get('bed_db')} | {r.get('hf_db')} | {r.get('clipped')} | "
                  f"{len(r.get('clicks', []))} | {r.get('spike_rate')} | {len(r.get('joins', []))} | {len(r.get('pitch_jumps', []))} | {r.get('flatness')} | {r['tail_db']} | {' '.join(r.get('end_blips', [])) or 'none'} | {r['result']} |")
    md.append("")
    md.append(f"David shipped lines: {ref['david_n']}, LUFS {ref['david_lufs']}, true peak {ref['david_tp']}, {ref['david_formats']}")
    md.append(f"Roger shipped lines: {ref['roger_n']}, LUFS {ref['roger_lufs']}, true peak {ref['roger_tp']}, {ref['roger_formats']}")
    md.append(f"Limits from the raw references: {json.dumps({k: round(v, 4) for k, v in lim.items()})}")
    open(os.path.join(a.out, "qc.md"), "w").write("\n".join(md) + "\n")
    sheet_ids = (david[:1] + roger[:1] + ids)
    spectrogram_sheet(sheet_ids, [("DAVID REF " if i == 0 else "ROGER REF " if i == 1 else "") + c for i, c in enumerate(sheet_ids)],
                      os.path.join(a.out, "spectrograms.png"), a.out)
    for f in os.listdir(a.out):
        if f.startswith("spec_"): os.remove(os.path.join(a.out, f))
    print("\n".join(md))
    bad = [r["id"] for r in rows if r["result"] != "pass"]
    print("FAIL:" if bad else "ok: all lines pass", " ".join(bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
