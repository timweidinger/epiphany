import os, sys, json, importlib
from direct import *
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import generate_epiphany_audio as G2
importlib.reload(G2)
O = "/home/tim/dirac/docs/epiphany/proofs/r17_cast_voices/arthur_landline_takes/"
man = G2.load_manifest(); vc = man["voices"]["meridian"]; clips = {c["id"]: c for c in man["clips"]}
K = {"v_call_meridian_1": ["powertrain procurement"], "v_call_meridian_2": ["eighty-two degrees", "no ecu reflash"]}
for cid, seed in (("v_call_meridian_1", 301), ("v_call_meridian_2", 302)):
    raw = f"{O}{cid}__s{seed}.wav"; mp3 = f"{O}{cid}__s{seed}.mp3"
    tts(clips[cid]["text"], "eleven_multilingual_v2", vc["settings"], seed, raw, voice=vc["voice_id"])
    print(G2.master_voice(raw, mp3, clips[cid], vc, man["targets"]))
    a = analyze(raw, mp3, K[cid]); a["wer"] = round(g.word_error_rate(clips[cid]["text"], a["heard"]), 3)
    print(cid, seed, json.dumps({k: v for k, v in a.items() if k != "heard"}), "|", a["heard"])
print("total spent", get("/user/subscription")["character_count"] - 118663)
