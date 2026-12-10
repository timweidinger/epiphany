#!/usr/bin/env python3
"""
Audition candidate ElevenLabs voices for each character in tools/audio/casting.json.

Each candidate reads the character's own line. The clip is mastered like a shipped
voice line, measured (noise floor, pause decay, high-band level), transcribed, and
ranked. Audition clips and metrics.json are written outside git.

Usage:
  python3 tools/audio/audition_voices.py [--only id1,id2] [--out DIR] [--force]
"""

import argparse
import json
import os
import re
import wave

import generate_epiphany_audio as g

CASTING_PATH = os.path.join(g.HERE, "casting.json")
DEFAULT_OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_cast_voices/auditions"
MAX_NOISE_DB = -45.0
MAX_DECAY_MS = 180
MAX_WER = 0.10


def spoken(text):
    """Spell out money and percent signs so the transcript comparison is fair."""
    text = re.sub(r"\$([\d,]+)", r"\1 dollars", text).replace("%", " percent")
    return re.sub(r"\bdollar\b", "dollars", text.lower())


def slug(name):
    return "".join(ch if ch.isalnum() else "_" for ch in name.lower()).strip("_")


def audition(char_id, char, cand, casting, out_dir, key, force):
    cdir = os.path.join(out_dir, char_id)
    os.makedirs(os.path.join(cdir, "raw"), exist_ok=True)
    base = slug(cand["name"])
    raw = os.path.join(cdir, "raw", base + ".wav")
    mp3 = os.path.join(cdir, base + ".mp3")
    if force or not os.path.exists(raw):
        data = g.api_post(
            f"/text-to-speech/{cand['voice_id']}?output_format=pcm_44100",
            {
                "text": char.get("direction", "") + char["line"],
                "model_id": char.get("model", casting["model"]),
                "voice_settings": char.get("settings", casting["settings"]),
                "seed": int(char.get("seed", casting.get("seed", 42))),
                "apply_text_normalization": "auto",
            },
            accept="audio/pcm",
            key=key,
            timeout=300,
        )
        with wave.open(raw, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(data)
    targets = g.load_manifest()["targets"]
    lufs, tp = g.master_voice(raw, mp3, {"id": char_id}, {"phone_eq": False}, targets)
    vq = g.measure_vq(raw)
    heard = g.stt_transcribe(mp3, key)
    wer = g.word_error_rate(spoken(char["line"]), spoken(heard))
    decay = vq["decay_ms"] if vq["decay_ms"] is not None else 0
    return {
        "name": cand["name"],
        "voice_id": cand["voice_id"],
        "source": cand.get("source", ""),
        "file": mp3,
        "duration_s": round(g.ffprobe_info(mp3)["duration"], 2),
        "lufs": lufs,
        "true_peak_dbtp": tp,
        "noise_db": vq["noise_db"],
        "decay_ms": decay,
        "hf_db": vq["hf"],
        "wer": round(wer, 3),
        "heard": heard,
        "clean": vq["noise_db"] <= MAX_NOISE_DB and decay <= MAX_DECAY_MS and wer <= MAX_WER,
    }


def main():
    p = argparse.ArgumentParser(description="Audition and measure candidate voices per character")
    p.add_argument("--only", default="")
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--force", action="store_true")
    args = p.parse_args()

    with open(CASTING_PATH, "r", encoding="utf-8") as f:
        casting = json.load(f)
    only = set(args.only.split(",")) if args.only else None
    key = g.get_api_key()
    metrics_path = os.path.join(args.out, "metrics.json")
    os.makedirs(args.out, exist_ok=True)
    metrics = {}
    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf-8") as f:
            metrics = json.load(f)

    for char_id, char in casting["characters"].items():
        if only and char_id not in only:
            continue
        rows = []
        for cand in char["candidates"]:
            try:
                rows.append(audition(char_id, char, cand, casting, args.out, key, args.force))
            except Exception as e:
                print(f"{char_id:20s} {cand['name'][:38]:38s} ERROR {str(e)[:200]}", flush=True)
        # Cleanest first: passing candidates, then lowest noise floor, then shortest pause decay
        rows.sort(key=lambda r: (not r["clean"], r["noise_db"], r["decay_ms"]))
        metrics[char_id] = {"line": char["line"], "ranked": rows}
        print(f"\n## {char_id}: {char['brief']}", flush=True)
        for r in rows:
            print(
                f"  {'ok  ' if r['clean'] else 'FLAG'} {r['name'][:40]:40s} noise={r['noise_db']:6.1f}dB "
                f"decay={r['decay_ms']:5.0f}ms hf={r['hf_db']:6.1f}dB wer={r['wer']:.0%} {r['duration_s']:5.2f}s",
                flush=True,
            )
        with open(metrics_path, "w", encoding="utf-8") as f:
            json.dump(metrics, f, indent=2, ensure_ascii=False)
            f.write("\n")


if __name__ == "__main__":
    main()
