import sys
from fastapi.testclient import TestClient
from app.main import app
import app.routes.board as B
from app import area_context as A

NAMES = [n for _c, n, _la, _lo in B.PROVINCES]
client = TestClient(app)
results = []


def check(label, ok):
    results.append(bool(ok))
    print(("ok   " if ok else "FAIL ") + f"{len(results)}. {label}")


check("an unknown province gives 404", client.get("/board/area/Atlantis").status_code == 404)

answers = {n: client.get("/board/area/" + n) for n in NAMES}
check("every province answers 200 with json", all(r.status_code == 200 for r in answers.values()))

bursa = answers["Bursa"].json()
check("the answer has exactly the expected keys", set(bursa) == {"name", "count", "summary", "profile", "needs"})

FIELDS = {"id", "label", "place", "goal", "funding", "conf_pct", "more_pct", "donors", "kind", "month"}
all_needs = [n for r in answers.values() for n in r.json()["needs"]]
check("every need has exactly the public fields", all(set(n) == FIELDS for n in all_needs))

mapdata = {m["name"]: m["count"] for m in client.get("/board/map-data").json()}
check("counts agree with the map for every province",
      all(answers[n].json()["count"] == mapdata[n] and len(answers[n].json()["needs"]) == min(mapdata[n], 50) for n in NAMES))

check("needs are newest first",
      all([x["id"] for x in r.json()["needs"]] == sorted([x["id"] for x in r.json()["needs"]], reverse=True) for r in answers.values()))

check("the summary adds up to the listed needs",
      all(sum(s["count"] for s in r.json()["summary"]) == len(r.json()["needs"]) for r in answers.values()))

blob = " ".join(r.text for r in answers.values()).lower()
check("no private detail in any answer", not any(w in blob for w in ("iban", "@", "phone", "password", "hash")))

check("every profile belongs to a real province name", all(k in NAMES for k in A.PROFILES))

def good(p):
    return (p["text"] and p["source"] and isinstance(p["year"], int) and p["url"].startswith("https://") and "<" not in p["text"])

profiles = [A.profile_for(n) for n in NAMES]
check("every profile has a headline and sourced points with https links",
      all(p["headline"] and p["points"] and all(good(x) for x in p["points"]) for p in profiles if p))

check("the four provinces with dots have a profile", all(A.profile_for(n) for n in ("Bursa", "Konya", "Adana", "Hatay")))
check("all 11 earthquake provinces have a profile", all(n in NAMES and A.profile_for(n) for n in A.EARTHQUAKE_PROVINCES))

bare = next(n for n in NAMES if A.profile_for(n) is None)
check("a province with nothing sourced shows no profile", answers[bare].json()["profile"] is None)

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)