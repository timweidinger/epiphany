import sys, json
from direct import *
W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "public", "audio") + "/"
M = "/home/tim/dirac/docs/epiphany/proofs/r17_act1_masters/"
K = {"v_call_meridian_1": ["thermolock-82", "powertrain procurement"], "v_call_meridian_2": ["eighty-two degrees", "no ecu reflash"], "v_call_meridian_3": ["five days", "can you build them"]}
for cid, keys in K.items():
    a = analyze(M + cid + ".wav", W + cid + ".mp3", keys)
    a["wer"] = round(g.word_error_rate(CLIPS[cid]["text"], a["heard"]), 3)
    print(cid, json.dumps({k: v for k, v in a.items() if k != "heard"}), "|", a["heard"])
print("total spent", get("/user/subscription")["character_count"] - 118663)
