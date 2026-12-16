import re, sys, uuid
from sqlalchemy import text
from starlette.testclient import TestClient
from app.auth import make_session
from app.avatar import svg_for
from app.db import engine
from app.main import app

passed = failed = 0
def check(label, ok):
    global passed, failed
    if ok: passed += 1
    else: failed += 1
    print(("PASS  " if ok else "FAIL  ") + label)

def sql(q, **p):
    with engine.begin() as c:
        return c.execute(text(q), p).scalar()

def row(uid):
    with engine.connect() as c:
        return c.execute(text("SELECT display_name, avatar_seed FROM users WHERE id=:i"), {"i": uid}).one()

def mk():
    name = "tp_" + uuid.uuid4().hex[:8]
    return name, sql("INSERT INTO users (username, password_hash, role) VALUES (:u, '!', 'requester') RETURNING id", u=name)

uname, uid = mk()
_, other = mk()
other_seed = row(other).avatar_seed

client = TestClient(app)
client.cookies.set("session", make_session(uid))
anon = TestClient(app)

r = client.get("/profile")
check("profile page loads", r.status_code == 200)
check("page shows the username", uname in r.text)
check("page uses the avatar route", "/avatar/me.svg" in r.text)
m = re.search(r"name=\"csrf\" value=\"([^\"]+)\"", r.text)
token = m.group(1) if m else ""
check("page carries a csrf token", bool(token))

a = client.get("/avatar/me.svg")
check("avatar is an svg", a.status_code == 200 and a.headers["content-type"].startswith("image/svg+xml") and a.text.startswith("<svg"))
check("avatar response is private", "private" in a.headers.get("cache-control", ""))
check("avatar matches the stored seed", a.text == svg_for(row(uid).avatar_seed))
check("anonymous visitors cannot fetch an avatar", anon.get("/avatar/me.svg", follow_redirects=False).status_code != 200)
check("anonymous visitors cannot open the profile", anon.get("/profile", follow_redirects=False).status_code != 200)

def post_name(value, tok=None):
    return client.post("/profile/name", data={"csrf": token if tok is None else tok, "display_name": value}, follow_redirects=False)

check("name change with a wrong csrf token is refused", post_name("Nope", tok="wrong").status_code == 403 and row(uid).display_name is None)
check("name saves and redirects", post_name("Eva K").status_code == 303 and row(uid).display_name == "Eva K")
check("page shows the new name", "Eva K" in client.get("/profile").text)
check("41 characters are refused", post_name("x" * 41).status_code == 400 and row(uid).display_name == "Eva K")
check("control characters are refused", post_name("A\x07B").status_code == 400 and row(uid).display_name == "Eva K")
post_name("<b>x</b>")
page = client.get("/profile").text
check("html in a name is escaped on the page", "&lt;b&gt;x&lt;/b&gt;" in page and "<b>x</b>" not in page)
check("empty name clears it", post_name("").status_code == 303 and row(uid).display_name is None)
check("other user's name untouched", row(other).display_name is None)

before = row(uid).avatar_seed
bad = client.post("/profile/avatar", data={"csrf": "wrong"}, follow_redirects=False)
check("shuffle with a wrong csrf token is refused", bad.status_code == 403 and row(uid).avatar_seed == before)
ok = client.post("/profile/avatar", data={"csrf": token}, follow_redirects=False)
after = row(uid).avatar_seed
check("shuffle redirects and changes the seed", ok.status_code == 303 and after != before)
check("avatar now matches the new seed", client.get("/avatar/me.svg").text == svg_for(after))
check("other user's picture untouched by the shuffle", row(other).avatar_seed == other_seed)

sql("SELECT delete_account(:u)", u=uid)
sql("SELECT delete_account(:u)", u=other)
check("a deleted account's session no longer opens the profile", client.get("/profile", follow_redirects=False).status_code != 200)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
