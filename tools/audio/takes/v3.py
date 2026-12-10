from el import *
import os, wave
OUT = "/home/tim/dirac/docs/epiphany/proofs/r17_cast_voices/model_v2_vs_v3"
os.makedirs(OUT, exist_ok=True); os.makedirs("raw", exist_ok=True)
man = g.load_manifest()
LINES = {
 "arthur_call1": ("pNInz6obpgDQGcFmaJgB", "Hello? Is this the engineer who overnighted the ThermoLock-82 valve to Meridian Auto in Detroit? This is Arthur Vance, Director of Powertrain Procurement."),
 "uncle_ray_q1": ("TTyZrDYo6LQowrH8mixJ", "Kid, I ran heating trucks for thirty years. Forget Silicon Valley slides. When you sell one valve, how much real cash stays in your pocket after parts and day-labor?"),
}
s0 = get("/user/subscription")["character_count"]
for lid, (vid, text) in LINES.items():
    for model, vs in (("eleven_multilingual_v2", {"stability": 0.5, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}), ("eleven_v3", {"stability": 0.5, "similarity_boost": 0.8})):
        raw = f"raw/{lid}__{model}.wav"
        try:
            b = get("/user/subscription")["character_count"]
            data = g.api_post(f"/text-to-speech/{vid}?output_format=pcm_44100", {"text": text, "model_id": model, "voice_settings": vs, "seed": 7}, accept="audio/pcm", key=KEY, timeout=300)
            cost = get("/user/subscription")["character_count"] - b
            with wave.open(raw, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(data)
            mp3 = f"{OUT}/{lid}__{model}.mp3"
            lufs, tp = g.master_voice(raw, mp3, {"id": lid}, {"phone_eq": False}, man["targets"])
            vq = g.measure_vq(raw); heard = g.stt_transcribe(mp3, KEY)
            print(f"{lid:13s} {model:24s} chars={len(text)} cost={cost} dur={g.ffprobe_info(mp3)['duration']:5.2f}s hf={vq['hf']} decay={vq['decay_ms']} noise={vq['noise_db']} wer={g.word_error_rate(text, heard):.0%}\n   STT: {heard}", flush=True)
        except Exception as e:
            print(lid, model, "ERROR", str(e)[:400], flush=True)
print("total spent", get("/user/subscription")["character_count"] - s0)
