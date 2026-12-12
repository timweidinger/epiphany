#!/usr/bin/env python3
"""
Generate, master, and verify all audio assets for Epiphany via ElevenLabs + ffmpeg.

Usage:
  python3 tools/audio/generate_epiphany_audio.py generate [--only id1,id2] [--force] [--raw-dir /tmp/epiphany_audio_raw]
  python3 tools/audio/generate_epiphany_audio.py remaster [--only id1,id2] [--raw-dir /tmp/epiphany_audio_raw]
  python3 tools/audio/generate_epiphany_audio.py verify   [--stt] [--raw-dir /tmp/epiphany_audio_raw]
"""

import argparse
import array
import base64
import concurrent.futures as cf
import json
import math
import os
import re
import statistics
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MANIFEST_PATH = os.path.join(HERE, "audio_manifest.json")
OUT_DIR = os.path.join(ROOT, "public", "audio")
INDEX_PATH = os.path.join(OUT_DIR, "index.json")

API_BASE = "https://api.elevenlabs.io/v1"
SR = 44100
MAX_GAIN_DB = 12.5
MAX_LIMIT_DB = 6.0
CEIL_DBFS = -2.0


def load_manifest():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_api_key():
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key
    try:
        res = subprocess.run(
            ["zsh", "-ic", 'printf "%s" "$ELEVENLABS_API_KEY"'],
            capture_output=True,
            text=True,
            timeout=10,
        )
        key = res.stdout.strip()
        if key:
            return key
    except Exception:
        pass
    raise RuntimeError("ELEVENLABS_API_KEY not found in environment or zsh profile")


def api_post(path, body, accept="application/json", key=None, headers=None, timeout=600):
    hdrs = {"xi-api-key": key or get_api_key(), "Accept": accept}
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(API_BASE + path, data=body, headers=hdrs)
    for attempt, wait in enumerate((4, 12, 30, 0)):
        try:
            data = urllib.request.urlopen(req, timeout=timeout).read()
            return data if accept != "application/json" else json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:300]
            if e.code in (429, 500, 502, 503, 504) and wait:
                time.sleep(wait)
                continue
            raise RuntimeError(f"ElevenLabs {path} HTTP {e.code}: {detail}")


def api_get(path, key=None, timeout=30):
    req = urllib.request.Request(
        API_BASE + path,
        headers={"xi-api-key": key or get_api_key(), "Accept": "application/json"},
    )
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8"))


def db(val):
    return 20.0 * math.log10(max(val, 1e-9))


def read_f32_pcm(path, ch):
    raw = subprocess.run(
        [
            "ffmpeg", "-loglevel", "error", "-i", path,
            "-af", "aresample=resampler=soxr:precision=28",
            "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-",
        ],
        capture_output=True,
        check=True,
    ).stdout
    return array.array("f", raw)


def ffprobe_info(path):
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size,bit_rate:stream=codec_name,channels,sample_rate",
            "-of", "json", path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    d = json.loads(res.stdout)
    fmt = d.get("format", {})
    st = (d.get("streams") or [{}])[0]
    return {
        "duration": float(fmt.get("duration", 0.0)),
        "bytes": int(fmt.get("size", os.path.getsize(path))),
        "bit_rate": int(fmt.get("bit_rate", 0)),
        "codec": st.get("codec_name", ""),
        "channels": int(st.get("channels", 0)),
        "sample_rate": int(st.get("sample_rate", 0)),
    }


def measure_loudness(path):
    e = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", path,
            "-af", "ebur128=peak=true", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    ).stderr
    tail = e[e.rfind("Summary:"):] if "Summary:" in e else e
    i_match = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", tail)
    tp_match = re.findall(r"Peak:\s+(-?[\d.]+|-inf)\s+dBFS", tail)
    lufs = float(i_match[-1]) if i_match else -70.0
    tp = -99.0 if (not tp_match or tp_match[-1] == "-inf") else float(tp_match[-1])
    return lufs, tp


def peak_100ms_rms(samples, ch, win=SR // 10):
    if ch == 1:
        mono = samples
    else:
        mono = array.array("f", ((samples[i] + samples[i + 1]) * 0.5 for i in range(0, len(samples) - 1, 2)))
    if not mono:
        return 1e-9
    acc = 0.0
    best = 0.0
    w = min(win, len(mono))
    for i, v in enumerate(mono):
        acc += v * v
        if i >= w:
            acc -= mono[i - w] * mono[i - w]
        if acc > best:
            best = acc
    return math.sqrt(max(best, 0.0) / max(1, w))


def encode_mp3(src, ch, out_path, kbps, gain_db, is_f32=False, extra_af="", ceil_dbfs=CEIL_DBFS):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    inp = ["-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-i", "-"] if is_f32 else ["-i", src]
    raw_bytes = src.tobytes() if is_f32 else None
    g = gain_db
    c = ceil_dbfs
    for _ in range(4):
        parts = []
        if extra_af:
            parts.append(extra_af)
        parts.append(f"volume={g:.2f}dB")
        parts.append(
            f"aresample=176400:resampler=soxr,"
            f"alimiter=limit={10 ** (c / 20.0):.5f}:attack=1:release=60:level=false:latency=1,"
            f"aresample={SR}:resampler=soxr:precision=28"
        )
        af = ",".join(parts)
        subprocess.run(
            [
                "ffmpeg", "-loglevel", "error", "-y", *inp,
                "-af", af, "-ac", str(ch), "-ar", str(SR),
                "-c:a", "libmp3lame", "-b:a", f"{kbps}k", out_path,
            ],
            input=raw_bytes,
            check=True,
        )
        _, tp = measure_loudness(out_path)
        over = tp + 1.2
        if over <= 0.0:
            break
        g -= over
        c -= over
    return g


def loop_crossfade_stereo(samples, fade_s):
    """Blend the last fade_s seconds into the first fade_s seconds with equal-power curve."""
    n_frames = len(samples) // 2
    fade_n = int(round(fade_s * SR))
    if fade_n <= 0 or fade_n * 2 >= n_frames:
        return samples
    body_n = n_frames - fade_n
    out = array.array("f", samples[: body_n * 2])
    for i in range(fade_n):
        t = i / float(fade_n)
        w_in = math.sin(t * math.pi * 0.5)
        w_out = math.cos(t * math.pi * 0.5)
        tail_idx = (body_n + i) * 2
        head_idx = i * 2
        out[head_idx] = out[head_idx] * w_in + samples[tail_idx] * w_out
        out[head_idx + 1] = out[head_idx + 1] * w_in + samples[tail_idx + 1] * w_out
    return out


def master_music(raw_wav, out_mp3, clip, targets):
    x = read_f32_pcm(raw_wav, 2)
    xfade = float(clip.get("loop_crossfade_s", 0.0))
    if xfade > 0.0:
        x = loop_crossfade_stereo(x, xfade)
    else:
        n = len(x) // 2
        fi = int(0.015 * SR)
        fo = int(0.60 * SR)
        for i in range(min(fi, n)):
            k = i / float(fi)
            x[i * 2] *= k
            x[i * 2 + 1] *= k
        for i in range(max(0, n - fo), n):
            k = (n - 1 - i) / float(fo)
            x[i * 2] *= k
            x[i * 2 + 1] *= k

    # Measure integrated LUFS of the prepared buffer via temp encode at 0 dB
    target_lufs = float(targets["music_lufs"])
    kbps = int(targets["music_kbps"])
    encode_mp3(x, 2, out_mp3, kbps, 0.0, is_f32=True)
    cur_lufs, _ = measure_loudness(out_mp3)
    gain = max(-12.0, min(MAX_GAIN_DB, target_lufs - cur_lufs))
    for _ in range(3):
        encode_mp3(x, 2, out_mp3, kbps, gain, is_f32=True)
        got, _ = measure_loudness(out_mp3)
        diff = target_lufs - got
        if abs(diff) <= 0.3:
            break
        gain = max(-12.0, min(MAX_GAIN_DB, gain + diff))
    return measure_loudness(out_mp3)


def master_ambience(raw_wav, out_mp3, clip, targets):
    # Leave untrimmed to preserve ElevenLabs loop boundary!
    target_lufs = float(targets["ambience_lufs"])
    kbps = int(targets["ambience_kbps"])
    amb_max_gain = 22.0
    cur_lufs, _ = measure_loudness(raw_wav)
    gain = max(-18.0, min(amb_max_gain, target_lufs - cur_lufs))
    for _ in range(4):
        encode_mp3(raw_wav, 2, out_mp3, kbps, gain, is_f32=False)
        got, _ = measure_loudness(out_mp3)
        diff = target_lufs - got
        if abs(diff) <= 0.3:
            break
        gain = max(-18.0, min(amb_max_gain, gain + diff))
    return measure_loudness(out_mp3)


def master_sfx(raw_wav, out_mp3, clip, targets):
    x = read_f32_pcm(raw_wav, 2)
    L = x[0::2]
    R = x[1::2]
    n = len(L)
    peak = max(max((abs(v) for v in L), default=0.0), max((abs(v) for v in R), default=0.0), 1e-9)

    def hot(i, thresh_db):
        return max(abs(L[i]), abs(R[i])) > peak * (10.0 ** (thresh_db / 20.0))

    a = next((i for i in range(n) if hot(i, -40.0)), 0)
    b = next((i for i in range(n - 1, -1, -1) if hot(i, -58.0)), n - 1)
    a = max(0, a - SR // 200)
    b = min(n, b + SR // 22)
    max_trim_s = clip.get("max_trim_s")
    if max_trim_s is not None:
        max_len = int(round(float(max_trim_s) * SR))
        if b - a > max_len:
            b = a + max_len
    L, R = L[a:b], R[a:b]

    mid = sum(((l + r) * 0.5) ** 2 for l, r in zip(L, R)) or 1e-12
    side = sum(((l - r) * 0.5) ** 2 for l, r in zip(L, R))
    use_stereo = (len(L) >= int(0.9 * SR) and (side / mid) >= 0.08)
    ch = 2 if use_stereo else 1
    if ch == 2:
        y = array.array("f", (v for pair in zip(L, R) for v in pair))
    else:
        y = array.array("f", ((l + r) * 0.5 for l, r in zip(L, R)))

    frames = len(y) // ch
    fi = max(1, SR // 500)      # 2 ms fade-in
    fo = max(1, SR * 25 // 1000)  # 25 ms fade-out
    for i in range(frames):
        k = min(1.0, i / float(fi), (frames - 1 - i) / float(fo))
        if k < 1.0:
            for c_idx in range(ch):
                y[i * ch + c_idx] *= k

    # Keep at least 0.42s so EBU R128 momentary gating window (400ms) yields a valid reading
    min_frames = int(0.42 * SR)
    if frames < min_frames:
        y.extend([0.0] * ((min_frames - frames) * ch))

    st_db = db(peak_100ms_rms(y, ch))
    pk_db = db(max((abs(v) for v in y), default=1e-9))
    want_gain = float(targets["sfx_rms_dbfs"]) - st_db
    room = MAX_LIMIT_DB + CEIL_DBFS - pk_db
    sfx_max_gain = 22.0 if pk_db < -18.0 else MAX_GAIN_DB
    gain = min(want_gain, sfx_max_gain, room)
    kbps = int(targets["sfx_kbps"])
    encode_mp3(y, ch, out_mp3, kbps, gain, is_f32=True)
    return measure_loudness(out_mp3)


PHONE_HISS = 0.0007


def master_voice(raw_wav, out_mp3, clip, voice_cfg, targets):
    kbps = int(targets["voice_kbps"])
    if "fixed_gain_db" in voice_cfg:
        # One gain for the whole voice, so a muttered line stays quieter than a full sentence
        thr = float(clip.get("trim_threshold_db", voice_cfg.get("trim_threshold_db", -45.0)))
        chain = (
            f"silenceremove=start_periods=1:start_threshold={thr}dB:start_silence=0.05,areverse,"
            f"silenceremove=start_periods=1:start_threshold={thr}dB:start_silence=0.08,areverse,"
            f"highpass=f=80,volume={float(voice_cfg['fixed_gain_db']):.2f}dB,"
            f"alimiter=limit=0.70:attack=2:release=50:level=false,apad=pad_dur=0.06"
        )
        subprocess.run(
            [
                "ffmpeg", "-loglevel", "error", "-y", "-i", raw_wav,
                "-af", chain, "-ac", "1", "-ar", str(SR),
                "-c:a", "libmp3lame", "-b:a", f"{kbps}k", out_mp3,
            ],
            check=True,
        )
        return measure_loudness(out_mp3)
    target_lufs = float(voice_cfg.get("lufs", targets["voice_lufs"]))
    trim = (
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
        "areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,"
        "areverse"
    )
    line = ""
    if voice_cfg.get("phone_eq"):
        # Classic landline: a steep 300 Hz to 3.4 kHz band, a small presence lift, and a faint
        # band-limited hiss under the voice (added after the gain, so every call has the same hiss)
        band = "highpass=f=300:poles=2,highpass=f=300:poles=2,lowpass=f=3400:poles=2,lowpass=f=3400:poles=2"
        eq = f"{band},equalizer=f=1800:width_type=q:width=1.2:g=2.5"
        line = f"aeval=exprs=val(0)+{PHONE_HISS}*(random(0)-0.5):channel_layout=mono,{band},"
    elif voice_cfg.get("pa_eq"):
        # Plant PA horn: a 450 Hz to 4.2 kHz band with a 2 kHz honk, light saturation, and two late
        # reflections off the hall walls (padded first so the echo tail is not cut off)
        eq = "highpass=f=450:poles=2,highpass=f=450:poles=2,lowpass=f=4200:poles=2,lowpass=f=4200:poles=2,equalizer=f=2000:width_type=q:width=1.0:g=4"
        line = "asoftclip=type=tanh,apad=pad_dur=0.35,aecho=0.85:0.75:110|240:0.32|0.18,"
    else:
        eq = "highpass=f=70"

    pre_af = f"{trim},{eq}"
    e = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", raw_wav, "-af", f"{pre_af},ebur128", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    i_vals = re.findall(r"I:\s+(-?[\d.]+)\s+LUFS", e)
    cur_lufs = float(i_vals[-1]) if i_vals else -24.0
    gain = target_lufs - cur_lufs
    if gain > MAX_GAIN_DB:
        raise ValueError(f"{clip['id']}: needs {gain:.1f} dB gain (too quiet)")
    first = gain
    limit = 0.78
    for _ in range(6):
        chain = (
            f"{pre_af},volume={gain:.2f}dB,{line}"
            f"alimiter=limit={limit:.3f}:attack=2:release=50:level=false,apad=pad_dur=0.06"
        )
        subprocess.run(
            [
                "ffmpeg", "-loglevel", "error", "-y", "-i", raw_wav,
                "-af", chain, "-ac", "1", "-ar", str(SR),
                "-c:a", "libmp3lame", "-b:a", f"{kbps}k", out_mp3,
            ],
            check=True,
        )
        got, tp = measure_loudness(out_mp3)
        if abs(got - target_lufs) <= 0.3 and tp <= -1.0:
            break
        if tp > -1.0:
            # The limiter already holds the sample peak, so the overshoot comes from the encoder:
            # lower the ceiling rather than the level
            limit *= 10 ** ((-1.2 - tp) / 20)
        else:
            gain = min(gain + (target_lufs - got), first + 8.0)
    return measure_loudness(out_mp3)


def generate_raw_clip(clip, manifest, raw_dir, force, key):
    raw_wav = os.path.join(raw_dir, f"{clip['id']}.wav")
    if os.path.exists(raw_wav) and not force:
        return raw_wav, "cached"

    kind = clip["kind"]
    models = manifest["models"]
    if kind == "music":
        data = api_post(
            "/music?output_format=pcm_44100",
            {
                "prompt": clip["prompt"],
                "music_length_ms": int(clip["ms"]),
                "force_instrumental": True,
                "model_id": models["music"],
            },
            accept="audio/pcm",
            key=key,
            timeout=900,
        )
        with wave.open(raw_wav, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(data)
    elif kind in ("ambience", "sfx"):
        data = api_post(
            "/sound-generation?output_format=wav_48000",
            {
                "text": clip["prompt"],
                "duration_seconds": float(clip["secs"]),
                "prompt_influence": float(clip.get("influence", 0.55)),
                "loop": bool(clip.get("loop", False)),
                "model_id": models["sfx"],
            },
            accept="audio/wav",
            key=key,
            timeout=300,
        )
        with open(raw_wav, "wb") as f:
            f.write(data)
    elif kind == "voice":
        vcfg = manifest["voices"][clip["voice"]]
        model_id = clip.get("model", vcfg.get("model", models["tts"]))
        direction = clip["direction"] if "direction" in clip else vcfg.get("direction", "")
        settings = dict(vcfg["settings"])
        if clip.get("settings"):
            settings.update(clip["settings"])
        body = {
            "text": direction + clip.get("say", clip["text"]),
            "model_id": model_id,
            "voice_settings": settings,
            "seed": int(clip.get("seed", 42)),
            "apply_text_normalization": "auto",
        }
        if clip.get("next_text") and model_id != "eleven_v3":
            body["next_text"] = clip["next_text"]
        data = api_post(
            f"/text-to-speech/{vcfg['voice_id']}?output_format=pcm_44100",
            body,
            accept="audio/pcm",
            key=key,
            timeout=300,
        )
        with wave.open(raw_wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(data)
    else:
        raise ValueError(f"Unknown clip kind: {kind}")

    return raw_wav, "generated"


def master_clip(clip, manifest, raw_wav):
    out_mp3 = os.path.join(OUT_DIR, f"{clip['id']}.mp3")
    targets = manifest["targets"]
    kind = clip["kind"]
    if kind == "music":
        lufs, tp = master_music(raw_wav, out_mp3, clip, targets)
    elif kind == "ambience":
        lufs, tp = master_ambience(raw_wav, out_mp3, clip, targets)
    elif kind == "sfx":
        lufs, tp = master_sfx(raw_wav, out_mp3, clip, targets)
    elif kind == "voice":
        vcfg = manifest["voices"][clip["voice"]]
        lufs, tp = master_voice(raw_wav, out_mp3, clip, vcfg, targets)
    else:
        raise ValueError(f"Unknown clip kind: {kind}")
    return out_mp3, lufs, tp


def write_index(manifest):
    index = {}
    for clip in manifest["clips"]:
        cid = clip["id"]
        mp3_path = os.path.join(OUT_DIR, f"{cid}.mp3")
        if not os.path.exists(mp3_path):
            continue
        info = ffprobe_info(mp3_path)
        lufs, tp = measure_loudness(mp3_path)
        entry = {
            "file": f"{cid}.mp3",
            "kind": clip["kind"],
            "durationSec": round(info["duration"], 2),
            "lufs": round(lufs, 1),
            "truePeakDbtp": round(tp, 1),
            "bytes": info["bytes"],
        }
        if clip.get("loop") or float(clip.get("loop_crossfade_s", 0.0)) > 0.0:
            entry["loop"] = True
        if clip["kind"] == "voice":
            entry["voice"] = clip["voice"]
            entry["text"] = clip["text"]
        index[cid] = entry
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return index


# ---------------------------------------------------------------- voice quality & STT checks
def band_rms_db(path, lo, hi=None):
    af = f"highpass=f={lo}" + (f",lowpass=f={hi}" if hi else "") + ",astats=metadata=0"
    e = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", af, "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    vals = re.findall(r"RMS level dB: (-?[\d.inf]+)", e)
    return float(vals[-1].replace("-inf", "-120")) if vals else -120.0


def measure_vq(path):
    sr, fr = 16000, 320
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    x = struct.unpack(f"<{len(raw) // 2}h", raw)
    env = []
    for i in range(0, len(x) - fr, fr):
        f = x[i : i + fr]
        rms = (sum(v * v for v in f) / fr) ** 0.5
        env.append(20.0 * math.log10(max(rms, 1.0)) - 90.3)
    if not env:
        return {"hf": -99.0, "decay_ms": None, "noise_db": 0.0}
    s_env = sorted(env)
    loud = s_env[int(len(s_env) * 0.95)]
    floor = s_env[int(len(s_env) * 0.05)]
    decays, i = [], 0
    while i < len(env):
        if env[i] < loud - 30.0:
            j = i
            while j < len(env) and env[j] < loud - 30.0:
                j += 1
            if j - i >= 15 and i > 0:
                k = i
                while k > 0 and env[k] < loud - 20.0:
                    k -= 1
                n = k
                while n < len(env) and env[n] > max(loud - 40.0, floor + 3.0):
                    n += 1
                decays.append((n - k) * 20)
            i = j
        else:
            i += 1
    decay = statistics.median(decays) if decays else None
    hf = round(band_rms_db(path, 8000, 12000) - band_rms_db(path, 70), 1)
    return {"hf": hf, "decay_ms": decay, "noise_db": round(floor - loud, 1)}


def stt_transcribe_words(path, key):
    boundary = "----" + uuid.uuid4().hex
    def field(k, v):
        return (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
        ).encode("utf-8")
    with open(path, "rb") as f:
        audio_bytes = f.read()
    ctype = "audio/wav" if path.lower().endswith(".wav") else "audio/mpeg"
    fname = "clip.wav" if path.lower().endswith(".wav") else "clip.mp3"
    body = (
        field("model_id", "scribe_v1")
        + field("language_code", "en")
        + field("timestamps_granularity", "word")
        + (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{fname}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode("utf-8")
        + audio_bytes
        + f"\r\n--{boundary}--\r\n".encode("utf-8")
    )
    res = api_post(
        "/speech-to-text",
        body,
        accept="application/json",
        key=key,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        timeout=180,
    )
    words = []
    for w in res.get("words") or []:
        if w.get("type") == "word" and w.get("text"):
            words.append({
                "text": w["text"],
                "start": float(w["start"]),
                "end": float(w["end"]),
            })
    return res.get("text", ""), words


def align_turns_to_stt_words(turn_meta, stt_words):
    """Align each dialogue turn's normalized word list to exact spans in scribe_v1 word timestamps."""
    # Expand each stt word into normalized tokens keeping its original (start, end)
    hyp_tokens = []
    for w in stt_words:
        toks = norm_words(w["text"])
        for t in toks:
            hyp_tokens.append((t, w["start"], w["end"]))
    if not hyp_tokens:
        return None

    ref_tokens = []
    turn_ranges = []
    for k, tm in enumerate(turn_meta):
        toks = norm_words(tm["spoken_text"])
        s0 = len(ref_tokens)
        for t in toks:
            ref_tokens.append((t, k))
        turn_ranges.append((s0, len(ref_tokens)))

    n, m = len(ref_tokens), len(hyp_tokens)
    if n == 0 or m == 0:
        return None

    # Standard Levenshtein DP with backpointers to align ref_tokens[0..n-1] to hyp_tokens[0..m-1]
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]  # 1=diag, 2=up(del ref), 3=left(ins hyp)
    for i in range(1, n + 1):
        dp[i][0] = i
        bt[i][0] = 2
    for j in range(1, m + 1):
        dp[0][j] = j
        bt[0][j] = 3
    for i in range(1, n + 1):
        rt = ref_tokens[i - 1][0]
        row = dp[i]
        prow = dp[i - 1]
        brow = bt[i]
        for j in range(1, m + 1):
            cost = 0 if rt == hyp_tokens[j - 1][0] else 1
            d_diag = prow[j - 1] + cost
            d_up = prow[j] + 1
            d_left = row[j - 1] + 1
            if d_diag <= d_up and d_diag <= d_left:
                row[j] = d_diag
                brow[j] = 1
            elif d_up <= d_left:
                row[j] = d_up
                brow[j] = 2
            else:
                row[j] = d_left
                brow[j] = 3

    # Traceback: map each ref token index to matched hyp token index (or None)
    ref_to_hyp = [None] * n
    i, j = n, m
    while i > 0 or j > 0:
        b = bt[i][j]
        if b == 1:
            ref_to_hyp[i - 1] = j - 1
            i -= 1
            j -= 1
        elif b == 2:
            i -= 1
        else:
            j -= 1

    out = []
    for k, (r0, r1) in enumerate(turn_ranges):
        matched_h = [ref_to_hyp[r] for r in range(r0, r1) if ref_to_hyp[r] is not None]
        if not matched_h:
            out.append(None)
            continue
        h_lo, h_hi = min(matched_h), max(matched_h)
        out.append((hyp_tokens[h_lo][1], hyp_tokens[h_hi][2]))
    return out


def stt_transcribe(path, key):
    text, _ = stt_transcribe_words(path, key)
    return text


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def num_to_words(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + num_to_words(n % 100))
    return num_to_words(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + num_to_words(n % 1000))


def norm_words(t):
    t = re.sub(r"\[[^\]]+\]", " ", t)
    t = re.sub(r"\b(\d+):00\b", r"\1", t)
    t = re.sub(r"(\d),(\d)", r"\1\2", t.lower())
    t = t.replace("%", " percent")
    t = t.replace("donuts", "doughnuts").replace("back order", "backorder")
    t = re.sub(r"thermo[\s-]*lock?", "thermolock", t)
    t = t.replace("halverson", "halvorsen")
    t = re.sub(r"\braj\b", "rog", t)
    t = re.sub(r"\bax\b", "axe", t)
    t = re.sub(r"\b389\b", "three eighty nine", t)
    t = re.sub(r"\d+", lambda m: num_to_words(int(m.group())), t)
    t = re.sub(r"[^a-z' ]+", " ", t.replace("-", " ")).replace("'", "")
    return [w for w in t.split() if w]


def word_error_rate(ref, hyp):
    a, b = norm_words(ref), norm_words(hyp)
    d = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(b) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (a[i - 1] != b[j - 1]))
    return d[len(b)] / max(1, len(a))


def strip_tags(text):
    return re.sub(r"\[[^\]]+\]", " ", text).strip()


def extract_tag_words(text):
    tags = re.findall(r"\[([^\]]+)\]", text or "")
    out = set()
    for t in tags:
        out.update(norm_words(t))
    return out


def compute_rms_env(samples, win=441, hop=220):
    """Return list of (center_sample, rms) across 16-bit mono samples."""
    n = len(samples)
    if n < win:
        rms = math.sqrt(sum(v * v for v in samples) / max(1, n))
        return [(n // 2, rms)]
    env = []
    acc = sum(samples[i] * samples[i] for i in range(win))
    env.append((win // 2, math.sqrt(acc / win)))
    pos = 0
    while pos + hop + win <= n:
        for i in range(pos, pos + hop):
            acc -= samples[i] * samples[i]
        for i in range(pos + win, pos + win + hop):
            acc += samples[i] * samples[i]
        pos += hop
        env.append((pos + win // 2, math.sqrt(max(acc, 0.0) / win)))
    return env


def find_energy_valley(env, lo_s, hi_s, target_s=None):
    lo_n = int(round(lo_s * SR))
    hi_n = int(round(hi_s * SR))
    if hi_n <= lo_n:
        return max(0, int(round(((lo_s + hi_s) * 0.5) * SR)))
    cands = [(pos, rms) for pos, rms in env if lo_n <= pos <= hi_n]
    if not cands:
        return max(0, (lo_n + hi_n) // 2)
    min_rms = min(r for _, r in cands)
    # Prefer quietest region; break near-ties (within +3 dB of valley floor) closest to target_s
    thresh = max(min_rms * 1.41, 12.0)
    quiet = [pos for pos, rms in cands if rms <= thresh]
    if not quiet:
        return min(cands, key=lambda p: p[1])[0]
    if target_s is not None:
        tgt_n = int(round(target_s * SR))
        return min(quiet, key=lambda p: abs(p - tgt_n))
    return quiet[len(quiet) // 2]


def snap_zero_crossing(samples, idx, radius=132):
    n = len(samples)
    idx = max(0, min(n - 1, idx))
    lo = max(1, idx - radius)
    hi = min(n - 1, idx + radius)
    best = None
    best_dist = radius + 1
    for i in range(lo, hi):
        if (samples[i - 1] <= 0 <= samples[i]) or (samples[i - 1] >= 0 >= samples[i]):
            d = abs(i - idx)
            if d < best_dist:
                best = i
                best_dist = d
    if best is not None:
        return best
    # Fallback: smallest absolute sample near idx
    return min(range(lo, hi + 1), key=lambda i: abs(samples[i]))


def extract_turn_spoken_bounds(seg, align):
    c0 = int(seg["character_start_index"])
    c1 = int(seg["character_end_index"])
    seg_s = float(seg["start_time_seconds"])
    seg_e = float(seg["end_time_seconds"])
    if not align:
        return seg_s, seg_e
    chars = align.get("characters") or []
    starts = align.get("character_start_times_seconds") or []
    ends = align.get("character_end_times_seconds") or []
    in_tag = False
    first_s = None
    last_e = None
    for idx in range(max(0, c0), min(c1, len(chars), len(starts), len(ends))):
        ch = chars[idx]
        if ch == "[":
            in_tag = True
            continue
        if ch == "]":
            in_tag = False
            continue
        if in_tag or ch.isspace():
            continue
        if first_s is None:
            first_s = float(starts[idx])
        last_e = float(ends[idx])
    if first_s is None or last_e is None:
        return seg_s, seg_e
    return first_s, last_e


NONVERBAL_TAG_RE = re.compile(
    r"^\s*\[[^\]]*(sigh|chuckle|chuckling|laugh|clears throat|gasp|groan|exhale|inhale)[^\]]*\]",
    re.IGNORECASE,
)


def repair_raw_blips(raw_wav):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "takes"))
    from trim_end_blips import blips, read as read_blips
    fixed = {}
    for _ in range(4):
        x = read_blips(raw_wav)
        b = blips(x)
        if not b:
            break
        fixed.update(b)
        fade = 220
        if "end" in b:
            e = b["end"]
            for n in range(e, len(x)):
                x[n] = 0
            for k in range(min(fade, e)):
                x[e - fade + k] = round(x[e - fade + k] * (1.0 - (k + 1) / float(fade)))
        if "start" in b:
            s0 = b["start"]
            for n in range(0, s0):
                x[n] = 0
            for k in range(min(fade, len(x) - s0)):
                x[s0 + k] = round(x[s0 + k] * ((k + 1) / float(fade)))
        with wave.open(raw_wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(struct.pack(f"<{len(x)}h", *x))
    return fixed


def repair_raw_chunk_clicks(raw_wav):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "takes"))
    from fix_chunk_clicks import repair
    return repair(raw_wav)


def generate_dialogue_scene(scene, manifest, raw_dir, force, key, seed_override=None, stability_override=None):
    """Generate a multi-speaker dialogue scene via /v1/text-to-dialogue/with-timestamps and slice side-character turns."""
    scene_id = scene["id"]
    clip_by_id = {c["id"]: c for c in manifest["clips"]}
    scenes_dir = os.path.join(raw_dir, "scenes")
    os.makedirs(scenes_dir, exist_ok=True)
    scene_wav = os.path.join(scenes_dir, f"{scene_id}.wav")
    scene_json = os.path.join(scenes_dir, f"{scene_id}.json")

    inputs = []
    turn_meta = []
    for turn in scene["turns"]:
        if turn.get("context_only"):
            voice_key = turn["voice"]
            vcfg = manifest["voices"][voice_key]
            text_to_send = turn["text"]
            inputs.append({"text": text_to_send, "voice_id": vcfg["voice_id"]})
            turn_meta.append({
                "context_only": True,
                "voice": voice_key,
                "raw_text": text_to_send,
                "spoken_text": strip_tags(text_to_send),
            })
        else:
            cid = turn["clip_id"]
            clip = clip_by_id[cid]
            if clip["voice"] == "player":
                raise RuntimeError(f"Refusing to overwrite player clip {cid} from dialogue scene {scene_id}")
            vcfg = manifest["voices"][clip["voice"]]
            direction = clip["direction"] if "direction" in clip else vcfg.get("direction", "")
            text_to_send = direction + clip.get("say", clip["text"])
            inputs.append({"text": text_to_send, "voice_id": vcfg["voice_id"]})
            turn_meta.append({
                "context_only": False,
                "clip": clip,
                "voice": clip["voice"],
                "raw_text": text_to_send,
                "spoken_text": clip["text"],
            })

    if os.path.exists(scene_wav) and os.path.exists(scene_json) and not force:
        with open(scene_json, "r", encoding="utf-8") as f:
            meta = json.load(f)
        status = "cached"
    else:
        body = {
            "inputs": inputs,
            "model_id": manifest["models"].get("dialogue", "eleven_v3"),
            "settings": {
                "stability": float(stability_override if stability_override is not None else scene.get("stability", 0.5)),
            },
            "seed": int(seed_override if seed_override is not None else scene.get("seed", 42)),
            "apply_text_normalization": "auto",
        }
        res = api_post(
            "/text-to-dialogue/with-timestamps?output_format=pcm_44100",
            body,
            accept="application/json",
            key=key,
            timeout=600,
        )
        pcm_bytes = base64.b64decode(res["audio_base64"])
        with wave.open(scene_wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm_bytes)
        repair_raw_chunk_clicks(scene_wav)
        meta = {
            "scene_id": scene_id,
            "seed": body["seed"],
            "stability": body["settings"]["stability"],
            "voice_segments": res.get("voice_segments", []),
            "alignment": res.get("alignment"),
            "normalized_alignment": res.get("normalized_alignment"),
        }
        with open(scene_json, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
        status = "generated"

    with wave.open(scene_wav, "rb") as w:
        raw_frames = w.readframes(w.getnframes())
    samples = list(struct.unpack(f"<{len(raw_frames) // 2}h", raw_frames))
    total_dur = len(samples) / float(SR)
    env = compute_rms_env(samples)

    segments = meta.get("voice_segments") or []
    seg_by_idx = {}
    for seg in segments:
        idx = int(seg["dialogue_input_index"])
        if idx not in seg_by_idx:
            seg_by_idx[idx] = dict(seg)
        else:
            seg_by_idx[idx]["end_time_seconds"] = max(seg_by_idx[idx]["end_time_seconds"], seg["end_time_seconds"])
            seg_by_idx[idx]["character_end_index"] = max(seg_by_idx[idx]["character_end_index"], seg["character_end_index"])

    # Use scribe_v1 word-level forced alignment on the full scene WAV to eliminate any TTS timestamp drift
    stt_words = meta.get("stt_words")
    if stt_words is None or force:
        _, stt_words = stt_transcribe_words(scene_wav, key)
        meta["stt_words"] = stt_words
        with open(scene_json, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
    stt_bounds = align_turns_to_stt_words(turn_meta, stt_words)

    align = meta.get("alignment") or meta.get("normalized_alignment")
    bounds = []
    for k in range(len(turn_meta)):
        if k not in seg_by_idx:
            raise RuntimeError(f"Scene {scene_id}: missing voice_segment for input index {k}")
        seg = seg_by_idx[k]
        sp_s, sp_e = extract_turn_spoken_bounds(seg, align)
        if stt_bounds and stt_bounds[k] is not None:
            sp_s, sp_e = stt_bounds[k]
        bounds.append({
            "seg_start": float(seg["start_time_seconds"]),
            "seg_end": float(seg["end_time_seconds"]),
            "spoken_start": sp_s,
            "spoken_end": sp_e,
            "has_lead_nonverbal": bool(NONVERBAL_TAG_RE.match(turn_meta[k]["raw_text"])),
        })

    pad_zeros = [0] * int(0.10 * SR)
    results = []
    for k, tm in enumerate(turn_meta):
        if tm["context_only"]:
            continue
        clip = tm["clip"]
        cid = clip["id"]
        b = bounds[k]

        if k == 0:
            cut_start = 0
        else:
            prev_end = bounds[k - 1]["spoken_end"]
            curr_start = b["spoken_start"]
            mid = (prev_end + curr_start) * 0.5
            gap = curr_start - prev_end
            if gap > 0.16:
                if b["has_lead_nonverbal"]:
                    # Preserve intentional sigh/chuckle while staying well clear of previous speaker
                    lo_s = prev_end + 0.08
                    hi_s = min(curr_start - 0.03, max(lo_s + 0.04, curr_start - 0.35))
                    tgt_s = lo_s + 0.04
                else:
                    lo_s = max(prev_end + 0.06, curr_start - 0.22)
                    hi_s = curr_start - 0.03
                    tgt_s = (lo_s + hi_s) * 0.5
            else:
                lo_s = min(prev_end + 0.015, curr_start)
                hi_s = max(prev_end + 0.025, curr_start - 0.008)
                tgt_s = mid
            if hi_s <= lo_s:
                lo_s = min(prev_end, curr_start)
                hi_s = max(prev_end, curr_start)
                tgt_s = mid
            cut_start = find_energy_valley(env, lo_s, hi_s, target_s=tgt_s)
            cut_start = snap_zero_crossing(samples, cut_start)

        if k == len(turn_meta) - 1:
            cut_end = len(samples)
        else:
            curr_end = b["spoken_end"]
            next_b = bounds[k + 1]
            next_start = next_b["spoken_start"]
            mid = (curr_end + next_start) * 0.5
            gap = next_start - curr_end
            if gap > 0.16:
                lo_s = curr_end + 0.06
                hi_s = min(next_start - 0.08, curr_end + 0.25)
                if next_b["has_lead_nonverbal"]:
                    hi_s = min(hi_s, curr_end + 0.18)
                tgt_s = min(hi_s, max(lo_s, curr_end + 0.14))
            else:
                lo_s = min(curr_end + 0.015, next_start - 0.008)
                hi_s = max(curr_end + 0.025, next_start - 0.008)
                tgt_s = mid
            if hi_s <= lo_s:
                lo_s = min(curr_end, next_start)
                hi_s = max(curr_end, next_start)
                tgt_s = mid
            cut_end = find_energy_valley(env, lo_s, hi_s, target_s=tgt_s)
            cut_end = snap_zero_crossing(samples, cut_end)

        if cut_end <= cut_start + int(0.15 * SR):
            raise RuntimeError(
                f"Scene {scene_id} clip {cid}: slice too short ({cut_start / SR:.3f}s..{cut_end / SR:.3f}s)"
            )

        seg_samples = samples[cut_start:cut_end]
        fi = min(int(0.020 * SR), len(seg_samples) // 6) if k > 0 else 0
        fo = min(int(0.025 * SR), len(seg_samples) // 6) if k < len(turn_meta) - 1 else 0
        for i in range(fi):
            w_in = 0.5 * (1.0 - math.cos(math.pi * i / float(fi)))
            seg_samples[i] = round(seg_samples[i] * w_in)
        for i in range(fo):
            w_out = 0.5 * (1.0 - math.cos(math.pi * i / float(fo)))
            seg_samples[len(seg_samples) - 1 - i] = round(seg_samples[len(seg_samples) - 1 - i] * w_out)

        padded = pad_zeros + seg_samples + pad_zeros
        raw_wav = os.path.join(raw_dir, f"{cid}.wav")
        with wave.open(raw_wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(struct.pack(f"<{len(padded)}h", *padded))

        repair_raw_blips(raw_wav)
        out_mp3, lufs, tp = master_clip(clip, manifest, raw_wav)
        info = ffprobe_info(out_mp3)
        results.append({
            "id": cid,
            "scene": scene_id,
            "status": status,
            "slice": (round(cut_start / SR, 3), round(cut_end / SR, 3)),
            "duration": info["duration"],
            "lufs": lufs,
            "tp": tp,
            "bytes": info["bytes"],
        })
    return results


def cmd_dialogue(args):
    manifest = load_manifest()
    raw_dir = args.raw_dir or manifest["raw_dir_default"]
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    key = get_api_key()
    scenes = manifest.get("dialogue_scenes") or []
    only = set(args.scene.split(",")) if args.scene else None
    scenes = [s for s in scenes if not only or s["id"] in only]
    if not scenes:
        raise RuntimeError("No matching dialogue_scenes found in manifest")

    sub = api_get("/user/subscription", key=key)
    print(f"ElevenLabs credits before: {sub['character_limit'] - sub['character_count']} remaining", flush=True)

    for scene in scenes:
        t0 = time.time()
        res = generate_dialogue_scene(
            scene,
            manifest,
            raw_dir,
            args.force,
            key,
            seed_override=args.seed,
            stability_override=args.stability,
        )
        dt = time.time() - t0
        print(f"\n[SCENE {scene['id']}] ({len(res)} clips, {dt:.1f}s)", flush=True)
        for r in res:
            print(
                f"  {r['id']:22s} {r['status']:9s} slice={r['slice'][0]:5.2f}..{r['slice'][1]:5.2f}s "
                f"dur={r['duration']:5.2f}s I={r['lufs']:+5.1f} LUFS TP={r['tp']:+5.1f} dBTP {r['bytes']/1024:6.1f} KB",
                flush=True,
            )

    index = write_index(manifest)
    total_bytes = sum(v["bytes"] for v in index.values())
    print(f"\nWrote {INDEX_PATH} ({len(index)}/{len(manifest['clips'])} clips, {total_bytes / (1024 * 1024):.2f} MB)")
    sub2 = api_get("/user/subscription", key=key)
    print(f"ElevenLabs credits after:  {sub2['character_limit'] - sub2['character_count']} remaining")


def cmd_generate(args):
    manifest = load_manifest()
    raw_dir = args.raw_dir or manifest["raw_dir_default"]
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    key = get_api_key()
    only = set(args.only.split(",")) if args.only else None
    clips = [c for c in manifest["clips"] if not only or c["id"] in only]

    sub = api_get("/user/subscription", key=key)
    print(f"ElevenLabs credits before: {sub['character_limit'] - sub['character_count']} remaining", flush=True)

    def run_one(clip):
        t0 = time.time()
        raw_wav, status = generate_raw_clip(clip, manifest, raw_dir, args.force, key)
        out_mp3, lufs, tp = master_clip(clip, manifest, raw_wav)
        info = ffprobe_info(out_mp3)
        dt = time.time() - t0
        return (
            f"{clip['id']:20s} {status:9s} {info['duration']:5.2f}s "
            f"I={lufs:+5.1f} LUFS  TP={tp:+5.1f} dBTP  {info['bytes'] / 1024:6.1f} KB  ({dt:.1f}s)"
        )

    errors = []
    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = {ex.submit(run_one, c): c["id"] for c in clips}
        for fut in cf.as_completed(futs):
            cid = futs[fut]
            try:
                print(fut.result(), flush=True)
            except Exception as e:
                print(f"{cid:20s} ERROR: {e}", flush=True)
                errors.append((cid, str(e)))

    index = write_index(manifest)
    total_bytes = sum(v["bytes"] for v in index.values())
    print(f"\nWrote {INDEX_PATH} ({len(index)}/{len(manifest['clips'])} clips, {total_bytes / (1024 * 1024):.2f} MB)")
    sub2 = api_get("/user/subscription", key=key)
    print(f"ElevenLabs credits after:  {sub2['character_limit'] - sub2['character_count']} remaining")
    if errors:
        sys.exit(1)


def cmd_remaster(args):
    manifest = load_manifest()
    raw_dir = args.raw_dir or manifest["raw_dir_default"]
    only = set(args.only.split(",")) if args.only else None
    clips = [c for c in manifest["clips"] if not only or c["id"] in only]
    # Build scene neighbor map for cross-speaker bleed detection during STT verification
    clip_by_id = {c["id"]: c for c in manifest["clips"]}
    neighbor_words = {}
    for scene in manifest.get("dialogue_scenes") or []:
        turns = scene.get("turns") or []
        turn_words = []
        for t in turns:
            if t.get("context_only"):
                turn_words.append(norm_words(t["text"]))
            else:
                c = clip_by_id.get(t["clip_id"], {})
                turn_words.append(norm_words(c.get("text", "")))
        for k, t in enumerate(turns):
            if t.get("context_only"):
                continue
            prev_tail = turn_words[k - 1][-3:] if k > 0 else []
            next_head = turn_words[k + 1][:3] if k + 1 < len(turns) else []
            neighbor_words[t["clip_id"]] = (prev_tail, next_head)

    for clip in clips:
        raw_wav = os.path.join(raw_dir, f"{clip['id']}.wav")
        if not os.path.exists(raw_wav):
            print(f"{clip['id']:20s} MISSING RAW {raw_wav}", flush=True)
            continue
        out_mp3, lufs, tp = master_clip(clip, manifest, raw_wav)
        info = ffprobe_info(out_mp3)
        print(
            f"{clip['id']:20s} remastered {info['duration']:5.2f}s "
            f"I={lufs:+5.1f} LUFS  TP={tp:+5.1f} dBTP  {info['bytes'] / 1024:6.1f} KB",
            flush=True,
        )
    index = write_index(manifest)
    total_bytes = sum(v["bytes"] for v in index.values())
    print(f"\nUpdated {INDEX_PATH} ({len(index)}/{len(manifest['clips'])} clips, {total_bytes / (1024 * 1024):.2f} MB)")


def chunk_join_clicks(raw_wav):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "takes"))
    from fix_chunk_clicks import flagged
    return flagged(raw_wav)


def stray_blips(mp3_path):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "takes"))
    from trim_end_blips import blips, read
    return sorted(blips(read(mp3_path)))


def cmd_verify(args):
    manifest = load_manifest()
    raw_dir = args.raw_dir or manifest["raw_dir_default"]
    key = get_api_key() if args.stt else None
    only = set(args.only.split(",")) if args.only else None
    clips = [c for c in manifest["clips"] if not only or c["id"] in only]
    problems = []
    no_raw = []
    total_bytes = 0
    count = 0

    # Build scene neighbor map for cross-speaker bleed detection during STT verification
    clip_by_id = {c["id"]: c for c in manifest["clips"]}
    neighbor_words = {}
    for scene in manifest.get("dialogue_scenes") or []:
        turns = scene.get("turns") or []
        turn_words = []
        for t in turns:
            if t.get("context_only"):
                turn_words.append(norm_words(t["text"]))
            else:
                c = clip_by_id.get(t["clip_id"], {})
                turn_words.append(norm_words(c.get("text", "")))
        for k, t in enumerate(turns):
            if t.get("context_only"):
                continue
            prev_tail = turn_words[k - 1][-3:] if k > 0 else []
            next_head = turn_words[k + 1][:3] if k + 1 < len(turns) else []
            neighbor_words[t["clip_id"]] = (prev_tail, next_head)

    for clip in clips:
        cid = clip["id"]
        kind = clip["kind"]
        mp3_path = os.path.join(OUT_DIR, f"{cid}.mp3")
        if not os.path.exists(mp3_path):
            problems.append(f"{cid}: MISSING")
            continue
        count += 1
        info = ffprobe_info(mp3_path)
        lufs, tp = measure_loudness(mp3_path)
        total_bytes += info["bytes"]

        flags = []
        if info["codec"] != "mp3" or info["bytes"] < 1000:
            flags.append(f"invalid_mp3(codec={info['codec']},bytes={info['bytes']})")
        if info["duration"] <= 0.1:
            flags.append(f"too_short({info['duration']}s)")
        if tp > -1.0:
            flags.append(f"true_peak_over_ceiling(TP={tp:+.1f})")
        if lufs < -45.0 and info["duration"] >= 1.0:
            flags.append(f"silent(I={lufs:+.1f})")

        if kind == "music" and not (-16.0 <= lufs <= -14.0):
            flags.append(f"music_lufs({lufs:+.1f})")
        elif kind == "ambience" and not (-27.0 <= lufs <= -25.0):
            flags.append(f"amb_lufs({lufs:+.1f})")
        elif kind == "voice" and "fixed_gain_db" in manifest["voices"][clip["voice"]]:
            if tp > -2.5:
                flags.append(f"thought_peak(TP={tp:+.1f})")
        elif kind == "voice" and abs(lufs - float(manifest["voices"][clip["voice"]].get("lufs", manifest["targets"]["voice_lufs"]))) > 1.0:
            flags.append(f"voice_lufs({lufs:+.1f})")
        elif kind == "sfx":
            x_sfx = read_f32_pcm(mp3_path, info["channels"])
            rms100 = db(peak_100ms_rms(x_sfx, info["channels"]))
            if rms100 < -28.0:
                flags.append(f"sfx_quiet(rms100={rms100:+.1f})")

        extra = ""
        if kind == "voice":
            raw_wav = os.path.join(raw_dir, f"{cid}.wav")
            vq_src = raw_wav if os.path.exists(raw_wav) else mp3_path
            vq = measure_vq(vq_src) if info["duration"] >= 2.5 else {"hf": None, "decay_ms": None, "noise_db": None}
            extra += f"  vq(hf={vq['hf']},decay={vq['decay_ms']}ms,noise={vq['noise_db']}dB)"
            if vq["decay_ms"] is not None and vq["decay_ms"] > 180:
                flags.append(f"room_decay({vq['decay_ms']}ms)")
            ends = stray_blips(mp3_path)
            if ends:
                flags.append(f"stray_blip({'+'.join(ends)}; run tools/audio/takes/trim_end_blips.py, then remaster)")
            if os.path.exists(raw_wav):
                joins = chunk_join_clicks(raw_wav)
                if joins:
                    flags.append(f"chunk_join_click({joins}; run tools/audio/takes/fix_chunk_clicks.py, then remaster)")
            else:
                no_raw.append(cid)
            if args.stt:
                heard = stt_transcribe(mp3_path, key)
                w = word_error_rate(clip["text"], heard) if clip["text"] else 0.0
                extra += f"  wer={w:.0%}"
                if w > (0.0 if args.strict_stt else 0.15):
                    flags.append(f"stt_mismatch({w:.0%}: {heard!r})")
                # Check for leaked acting tags
                vcfg = manifest["voices"][clip["voice"]]
                raw_script = (clip["direction"] if "direction" in clip else vcfg.get("direction", "")) + clip.get("say", clip["text"])
                ref_set = set(norm_words(clip["text"]))
                tag_words = extract_tag_words(raw_script) - ref_set
                heard_words = norm_words(heard)
                leaked = sorted(w_tok for w_tok in tag_words if w_tok in heard_words and len(w_tok) >= 4)
                if leaked:
                    flags.append(f"leaked_tag({','.join(leaked)}: {heard!r})")
                # Check for cross-speaker bleed from adjacent turns in dialogue_scenes
                if cid in neighbor_words and heard_words:
                    prev_tail, next_head = neighbor_words[cid]
                    ref_words = norm_words(clip["text"])
                    if prev_tail and len(heard_words) > len(ref_words):
                        if heard_words[0] == prev_tail[-1] and (not ref_words or ref_words[0] != prev_tail[-1]):
                            flags.append(f"bleed_start({heard_words[0]!r}: {heard!r})")
                    if next_head and len(heard_words) > len(ref_words):
                        if heard_words[-1] == next_head[0] and (not ref_words or ref_words[-1] != next_head[0]):
                            flags.append(f"bleed_end({heard_words[-1]!r}: {heard!r})")

        status = "OK" if not flags else "FLAG: " + ", ".join(flags)
        if flags:
            problems.append(f"{cid}: {', '.join(flags)}")
        print(
            f"{cid:20s} {kind:8s} {info['duration']:5.2f}s {info['channels']}ch "
            f"I={lufs:+5.1f} TP={tp:+5.1f} {info['bytes'] / 1024:6.1f}KB{extra}  [{status}]",
            flush=True,
        )

    if no_raw:
        print(f"\nChunk-join check skipped for {len(no_raw)} voice clips without a raw take in {raw_dir}")
    total_mb = total_bytes / (1024.0 * 1024.0)
    # 14 MB: voices are 128 kbps mono (transparent for speech) and load on demand, not at first load
    print(f"\nSUMMARY: {count}/{len(clips)} files, {total_mb:.2f} MB total (limit 14.00 MB)")
    if total_mb > 14.0:
        problems.append(f"total_size_exceeds_14MB({total_mb:.2f}MB)")
    if not os.path.exists(INDEX_PATH):
        problems.append("missing_index_json")
    if problems:
        print("PROBLEMS:")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    print("ALL CHECKS PASSED!")


def main():
    p = argparse.ArgumentParser(description="Epiphany ElevenLabs audio pipeline")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate")
    g.add_argument("--only", default="")
    g.add_argument("--force", action="store_true")
    g.add_argument("--jobs", type=int, default=4)
    g.add_argument("--raw-dir", default="")

    r = sub.add_parser("remaster")
    r.add_argument("--only", default="")
    r.add_argument("--raw-dir", default="")

    d = sub.add_parser("dialogue")
    d.add_argument("--scene", default="")
    d.add_argument("--force", action="store_true")
    d.add_argument("--seed", type=int, default=None)
    d.add_argument("--stability", type=float, default=None)
    d.add_argument("--raw-dir", default="")

    v = sub.add_parser("verify")
    v.add_argument("--only", default="")
    v.add_argument("--stt", action="store_true")
    v.add_argument("--strict-stt", action="store_true")
    v.add_argument("--raw-dir", default="")

    args = p.parse_args()
    if args.cmd == "generate":
        cmd_generate(args)
    elif args.cmd == "remaster":
        cmd_remaster(args)
    elif args.cmd == "dialogue":
        cmd_dialogue(args)
    elif args.cmd == "verify":
        cmd_verify(args)


if __name__ == "__main__":
    main()
