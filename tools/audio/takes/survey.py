from el import *
s = get("/user/subscription")
print("tier", s.get("tier"), "used", s["character_count"], "limit", s["character_limit"], "voice_slots", s.get("voice_slots_used"), "/", s.get("voice_limit"))
json.dump({"used": s["character_count"]}, open("credits_before.json", "w"))
for m in get("/models"):
    if m.get("can_do_text_to_speech"): print("MODEL", m["model_id"], "|", m["name"], "|", (m.get("description") or "")[:110])
vs = get("/voices")["voices"]
for v in vs:
    l = v.get("labels") or {}
    print("VOICE", v["voice_id"], "|", v["name"], "|", v.get("category"), "|", l.get("accent"), l.get("gender"), l.get("age"), l.get("use_case"), l.get("descriptive") or l.get("description"))
