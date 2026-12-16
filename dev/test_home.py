import sys
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
results = []


def check(label, ok):
    results.append(bool(ok))
    print(("ok   " if ok else "FAIL ") + f"{len(results)}. {label}")


home = client.get("/home")
board = client.get("/board")
h, b = home.text, board.text
check("the home page renders", home.status_code == 200)
check("it explains what AidBridge is and that no money passes through it",
      "What is AidBridge?" in h and "No money ever passes through AidBridge" in h)
check("it has the map and the click-to-open panel", 'id="map"' in h and "areapanel.js" in h and "data-name" in h)
check("it shows the stats and says they are demo data", 'class="impact"' in h and 'id="stats"' in h and "demo data" in h)
check("the order is map, about, stats", h.index('id="map"') < h.index("What is AidBridge?") < h.index('class="impact"'))
check("the needs board has no map and no stats band", 'id="map"' not in b and 'class="impact"' not in b)
check("the needs board keeps the needs list and the stats sentence", 'id="needs"' in b and 'id="stats"' in b)
check("both pages carry the copyright line", "All rights reserved" in h and "All rights reserved" in b)
check("the brand link goes to the home page", 'class="brand" href="/home"' in h)
r = client.get("/", follow_redirects=False)
check("a visitor at / is sent to the home page", r.status_code == 303 and r.headers["location"] == "/home")
check("an unknown filter on the board still gives 400", client.get("/board?province=Atlantis").status_code == 400)

check("the home page has the suggestions section", "Got any suggestions for us?" in h and 'href="/suggest"' in h)
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)