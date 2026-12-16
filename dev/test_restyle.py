import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fastapi.testclient import TestClient
from app.main import app

passed = 0
failed = 0
def check(name, ok):
    global passed, failed
    if ok:
        passed += 1; print("PASS", name)
    else:
        failed += 1; print("FAIL", name)

def lum(h):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
def ratio(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)

root = Path(__file__).resolve().parent.parent
css = (root / "app" / "static" / "style.css").read_text(encoding="utf-8")
v = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", css))

check("palette variables are defined", all(k in v for k in ("navy", "navy-2", "accent", "muted", "bg", "hero-text", "hero-muted")))
check("coral button text (white on coral) is at least 4.5:1", ratio("#ffffff", v["accent"]) >= 4.5)
check("white on navy is at least 4.5:1", ratio("#ffffff", v["navy"]) >= 4.5)
check("muted text on white is at least 4.5:1", ratio(v["muted"], "#ffffff") >= 4.5)
check("muted text on the page background is at least 4.5:1", ratio(v["muted"], v["bg"]) >= 4.5)
check("hero text on navy is at least 4.5:1", ratio(v["hero-text"], v["navy-2"]) >= 4.5)
check("hero muted text on navy is at least 4.5:1", ratio(v["hero-muted"], v["navy-2"]) >= 4.5)
check("motion is switched off for reduced-motion users", "prefers-reduced-motion: reduce" in css and "animation: none" in css)

c = TestClient(app, base_url="http://127.0.0.1:8000")
s = c.get("/static/style.css?v=25")
check("stylesheet is served with the version in its address", s.status_code == 200 and "--accent" in s.text)
b = c.get("/board")
t = b.text
check("board renders", b.status_code == 200)
check("stylesheet link carries a version", "/static/style.css?v=" in t)
check("page is wrapped in main", '<main class="page">' in t and "</main>" in t)
h = c.get("/home").text
check("the stats section is present on the home page", 'class="impact"' in h)
check("stats sentence is still in the page", 'id="stats"' in t and "Every figure is demo data" in t)
check("footer states it is a prototype with invented data", "student prototype" in t)
check("old inline card style is gone", "border-left: 5px solid" not in t)
check("map uses classes, not hard-coded colors", "'prov'" in h and "'dot'" in h and "#cfe3ff" not in h)
check("filter button still exists for no-JavaScript use", ">Filter</button>" in t)
check("signed-out visitor gets no account menu", 'class="acct"' not in t)
check("signed-out visitor gets sign-in and register buttons", 'href="/login"' in t and 'href="/register"' in t)
if "data-need=" in t:
    check("cards use the need class", 'class="need' in t and 'class="ledger"' in t)
else:
    print("NOTE no open needs in the database, card markup not checked")
lg = c.get("/login")
check("login page renders inside main", lg.status_code == 200 and '<main class="page">' in lg.text)

print(f"\n{passed} of {passed + failed} checks passed")
sys.exit(0 if failed == 0 else 1)
