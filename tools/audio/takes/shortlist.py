from el import *
import urllib.parse as U
B = "language=en&category=professional&page_size=40&accent=american"
Q = {
 "carlos_m (60s, Hispanic Detroit tool-and-die, firm)": ["gender=male&age=old&search=hispanic", "gender=male&search=latino%20american%20older", "gender=male&age=old&use_cases=conversational"],
 "devon_r (20s, community-college auto tech)": ["gender=male&age=young&use_cases=conversational", "gender=male&age=young&search=african%20american"],
 "hector_v (40s, Hispanic carpenter)": ["gender=male&age=middle_aged&search=latino", "gender=male&age=middle_aged&search=mexican%20american"],
 "toby_k (18-20, eager kid)": ["gender=male&age=young&search=teen", "gender=male&age=young&search=youthful%20eager"],
 "marek_p (50s, laid-off press operator, proud)": ["gender=male&age=middle_aged&search=gruff%20blue%20collar", "gender=male&search=working%20class%20midwest"],
 "elena_s (30s-40s, methodical solderer)": ["gender=female&age=middle_aged&use_cases=conversational", "gender=female&search=calm%20precise%20natural"],
 "big_ray (40s, Black, dock loader, straight)": ["gender=male&age=middle_aged&search=african%20american%20deep", "gender=male&search=black%20american%20warm%20deep"],
 "jules_d (30s, gig mechanic)": ["gender=male&age=middle_aged&search=casual%20laid%20back%20natural", "gender=male&search=mechanic"],
 "uncle_ray (late 60s, retired HVAC contractor)": ["gender=male&age=old&search=gruff%20grandfather%20midwest", "gender=male&age=old&search=blue%20collar"],
 "arthur_vance (50s, procurement director)": ["gender=male&age=middle_aged&search=executive%20authoritative%20corporate", "gender=male&age=middle_aged&search=businessman%20firm"],
 "female investor / loan officer": ["gender=female&age=middle_aged&search=executive%20professional%20confident", "gender=female&search=asian%20american%20professional"],
}
BAD = ("asmr","horror","villain","santa","cartoon","trailer","wizard","pirate","meditation","anime","monster","demon","creepy","whisper")
out = {}
for ch, qs in Q.items():
    seen = {}
    for q in qs:
        try: r = get(f"/shared-voices?{B}&{q}")
        except Exception as e: print("ERR", q, str(e)[:120]); continue
        for v in r.get("voices", []):
            t = (v["name"] + " " + (v.get("description") or "")).lower()
            if any(b in t for b in BAD): continue
            seen.setdefault(v["voice_id"], v)
    rows = sorted(seen.values(), key=lambda v: -(v.get("usage_character_count_1y") or 0))[:9]
    out[ch] = rows
    print("\n##", ch)
    for v in rows:
        print(" ", v["voice_id"], "|", v["name"][:48], "|", v.get("age"), v.get("descriptive"), "|", (v.get("usage_character_count_1y") or 0)//1000000, "M |", (v.get("description") or "")[:130].replace("\n", " "))
json.dump(out, open("shortlist.json", "w"))
