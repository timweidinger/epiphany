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


def stt_transcribe(path, key):
    boundary = "----" + uuid.uuid4().hex
    def field(k, v):
        return (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
        ).encode("utf-8")
    with open(path, "rb") as f:
        audio_bytes = f.read()
    body = (
        field("model_id", "scribe_v1")
        + field("language_code", "en")
        + (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="clip.mp3"\r\n'
            "Content-Type: audio/mpeg\r\n\r\n"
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
        timeout=120,
    )
    return res.get("text", "")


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
    t = t.replace("donuts", "doughnuts").replace("back order", "backorder")
    t = re.sub(r"\bax\b", "axe", t)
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
                if w > 0.15:
                    flags.append(f"stt_mismatch({w:.0%}: {heard!r})")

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

    v = sub.add_parser("verify")
    v.add_argument("--only", default="")
    v.add_argument("--stt", action="store_true")
    v.add_argument("--raw-dir", default="")

    args = p.parse_args()
    if args.cmd == "generate":
        cmd_generate(args)
    elif args.cmd == "remaster":
        cmd_remaster(args)
    elif args.cmd == "verify":
        cmd_verify(args)


if __name__ == "__main__":
    main()
