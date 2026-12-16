import random, sys, re, uuid
from sqlalchemy import text
from starlette.testclient import TestClient
from app.auth import COOKIE, hash_password, make_session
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

PW = "correct horse battery staple"
IP = "198.51.100.%d" % random.randint(2, 250)

def mk():
    name = "tp_" + uuid.uuid4().hex[:8]
    return sql("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, 'requester') RETURNING id",
               u=name, h=hash_password(PW))

def email_of(uid):
    return sql("SELECT email FROM users WHERE id=:i", i=uid)

def client(uid=None):
    c = TestClient(app, client=(IP, 50000))
    if uid:
        c.cookies.set(COOKIE, make_session(uid))
    return c

def token_of(c):
    r = c.get("/profile/email")
    m = re.search(r"name=\"csrf\" value=\"([^\"]+)\"", r.text)
    return r, (m.group(1) if m else "")

def post(c, tok, pw, mail):
    return c.post("/profile/email", data={"csrf": tok, "password": pw, "email": mail}, follow_redirects=False)

a, b = mk(), mk()
ca, cb = client(a), client(b)

r, tok = token_of(ca)
check("email page loads", r.status_code == 200 and "not confirmed" in r.text)
check("page carries a csrf token", bool(tok))
check("anonymous visitors cannot open the page", client().get("/profile/email", follow_redirects=False).status_code != 200)
check("profile page says no email is saved", "No email address saved" in ca.get("/profile").text)

check("wrong csrf token is refused", post(ca, "wrong", PW, "a@b.org").status_code == 403 and email_of(a) is None)
check("wrong password is refused", post(ca, tok, "not the password at all", "a@b.org").status_code == 400 and email_of(a) is None)
for bad in ("bad", "a@b", "a b@c.com", "@c.com"):
    check("rejects " + repr(bad), post(ca, tok, PW, bad).status_code == 400 and email_of(a) is None)

ok = post(ca, tok, PW, "  Eva.K@Example.COM ")
check("a valid address redirects", ok.status_code == 303 and ok.headers.get("location", "").startswith("/profile"))
check("address is trimmed and lowercased", email_of(a) == "eva.k@example.com")
page = ca.get("/profile").text
check("profile page shows it, marked not confirmed", "eva.k@example.com" in page and "not confirmed" in page)
check("another person's page does not show it", "eva.k@example.com" not in cb.get("/profile").text)
check("other user's email untouched", email_of(b) is None)

post(ca, tok, PW, "<i>@x.com")
page = ca.get("/profile").text
check("html in an address is escaped", "&lt;i&gt;@x.com" in page and "<i>@x.com" not in page)

check("empty value removes the address", post(ca, tok, PW, "").status_code == 303 and email_of(a) is None)
check("page says none is saved again", "No email address saved" in ca.get("/profile").text)

# lockout on the second user
rb, tokb = token_of(cb)
for i in range(5):
    post(cb, tokb, "wrong password number %d" % i, "x@y.org")
locked = post(cb, tokb, PW, "x@y.org")
check("after five wrong passwords the right one is locked out", locked.status_code == 429 and email_of(b) is None)

# deletion erases it through the real flow
post(ca, tok, PW, "keep@me.org")
check("address saved before deletion", email_of(a) == "keep@me.org")
sql("SELECT delete_account(:u)", u=a)
check("delete_account erased the address", email_of(a) is None)
sql("SELECT delete_account(:u)", u=b)

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
