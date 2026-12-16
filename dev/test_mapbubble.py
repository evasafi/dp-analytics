import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fastapi.testclient import TestClient
from app.main import app
from app.reference import PURPOSES

passed = 0
failed = 0
def check(name, ok):
    global passed, failed
    if ok:
        passed += 1; print("PASS", name)
    else:
        failed += 1; print("FAIL", name)

c = TestClient(app, base_url="http://127.0.0.1:8000")
r = c.get("/board/map-data")
d = r.json()
check("map data answers with every province", r.status_code == 200 and len(d) == 81)
check("every province has a needs list", all(isinstance(p.get("needs"), list) for p in d))
check("preview holds the need count, up to 3", all(len(p["needs"]) == min(p["count"], 3) for p in d))
fields = {"id", "label", "place", "goal", "funding", "conf_pct", "more_pct", "donors"}
check("each preview has exactly the public fields", all(set(n) == fields for p in d for n in p["needs"]))
check("newest need first within a province", all([n["id"] for n in p["needs"]] == sorted([n["id"] for n in p["needs"]], reverse=True) for p in d))
low = r.text.lower()
check("no private field names in the data", not any(w in low for w in ("contact", "payee", "iban", "household", "password")))
check("bars are percentages", all(0 <= n["conf_pct"] <= 100 and 0 <= n["more_pct"] <= 100 for p in d for n in p["needs"]))
total_all = sum(p["count"] for p in d)
key = PURPOSES[0][0]
rp = c.get("/board/map-data", params={"purpose": key})
dp = rp.json()
check("purpose filter narrows the data", rp.status_code == 200 and sum(p["count"] for p in dp) <= total_all
      and all(len(p["needs"]) == min(p["count"], 3) for p in dp))
check("unknown purpose is refused", c.get("/board/map-data", params={"purpose": "nonsense"}).status_code == 400)

b = c.get("/board").text
check("board has the list anchor and home has the bubble script", 'id="needs"' in b and "bubble" in c.get("/home").text and "See all" in c.get("/home").text)
busy = [p for p in d if p["count"] > 0]
if busy:
    p = max(busy, key=lambda x: x["count"])
    page = c.get("/board", params={"province": p["name"]})
    cards = page.text.count('data-need="')
    check(f"the 'see all' page for {p['name']} lists its needs", page.status_code == 200 and cards == min(p["count"], 20))
else:
    print("NOTE no open needs in the database, bubble content not checked")

print(f"\n{passed} of {passed + failed} checks passed")
sys.exit(0 if failed == 0 else 1)
