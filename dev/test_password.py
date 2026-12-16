import random, re, sys, time, uuid
from sqlalchemy import text
from starlette.testclient import TestClient
from app.auth import COOKIE, hash_password, make_session, verify_password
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

PW0 = "correct horse battery staple"
PW1 = "a brand new passphrase 2026"
IP = "198.51.100.%d" % random.randint(2, 250)

def mk():
    name = "tp_" + uuid.uuid4().hex[:8]
    return name, sql("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, 'requester') RETURNING id",
                     u=name, h=hash_password(PW0))

def row(uid):
    with engine.connect() as c:
        return c.execute(text("SELECT password_hash, pw_changed_at FROM users WHERE id=:i"), {"i": uid}).one()

def client(cookie=None):
    c = TestClient(app, client=(IP, 50000))
    if cookie:
        c.cookies.set(COOKIE, cookie)
    return c

def token_of(c):
    r = c.get("/profile/password")
    m = re.search(r"name=\"csrf\" value=\"([^\"]+)\"", r.text)
    return r, (m.group(1) if m else "")

def post(c, tok, cur, new, again):
    return c.post("/profile/password", data={"csrf": tok, "current": cur, "new": new, "again": again}, follow_redirects=False)

name_a, a = mk()
name_b, b = mk()
old_cookie = make_session(a)
ca = client(old_cookie)

r, tok = token_of(ca)
check("password page loads", r.status_code == 200 and "Change password" in r.text)
check("page carries a csrf token", bool(tok))
check("anonymous visitors cannot open the page", client().get("/profile/password", follow_redirects=False).status_code != 200)

h0 = row(a).password_hash
check("wrong csrf token is refused", post(ca, "wrong", PW0, PW1, PW1).status_code == 403 and row(a).password_hash == h0)
check("11 characters are refused", post(ca, tok, PW0, "x" * 11, "x" * 11).status_code == 400 and row(a).password_hash == h0)
check("201 characters are refused", post(ca, tok, PW0, "y" * 201, "y" * 201).status_code == 400 and row(a).password_hash == h0)
check("mismatched confirmation is refused", post(ca, tok, PW0, PW1, PW1 + "x").status_code == 400 and row(a).password_hash == h0)
check("reusing the current password is refused", post(ca, tok, PW0, PW0, PW0).status_code == 400 and row(a).password_hash == h0)
check("wrong current password is refused", post(ca, tok, "not the password at all", PW1, PW1).status_code == 400 and row(a).password_hash == h0)
check("no password change time yet", row(a).pw_changed_at is None)

time.sleep(1.1)
ok = post(ca, tok, PW0, PW1, PW1)
check("a correct change redirects to the profile", ok.status_code == 303 and ok.headers.get("location", "").startswith("/profile"))
r = row(a)
check("stored hash now matches the new password only", verify_password(r.password_hash, PW1) and not verify_password(r.password_hash, PW0))
check("pw_changed_at is set", r.pw_changed_at is not None)
set_cookies = [v for v in ok.headers.get_list("set-cookie") if v.startswith(COOKIE + "=")]
check("a fresh session cookie is issued", len(set_cookies) == 1)
flags = set_cookies[0].lower() if set_cookies else ""
check("fresh cookie is httponly and samesite strict", "httponly" in flags and "samesite=strict" in flags)
new_cookie = set_cookies[0].split(";")[0].split("=", 1)[1] if set_cookies else ""
check("the fresh cookie opens the profile", client(new_cookie).get("/profile", follow_redirects=False).status_code == 200)
check("the old cookie is rejected on another device", client(old_cookie).get("/profile", follow_redirects=False).status_code != 200)
check("the old cookie is rejected on other pages too", client(old_cookie).get("/support", follow_redirects=False).status_code != 200)

# lockout, on a second user
cb = client(make_session(b))
rb, tokb = token_of(cb)
hb = row(b).password_hash
for i in range(5):
    post(cb, tokb, "wrong password number %d" % i, PW1, PW1)
locked = post(cb, tokb, PW0, PW1, PW1)
check("after five wrong passwords the right one is locked out", locked.status_code == 429 and row(b).password_hash == hb)

sql("SELECT delete_account(:u)", u=a)
sql("SELECT delete_account(:u)", u=b)
print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
