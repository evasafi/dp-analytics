import getpass
import re
import sys

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.auth import COOKIE, make_session
from app.config import settings
from app.main import app
from app.routes import feedback as fb

admin = create_engine(make_url(settings.database_url).set(username="postgres", password=getpass.getpass("postgres password: ")))
USERS = {"fb_admin": "admin", "fb_sup": "supporter"}
fails, total = [], 0


def check(label, ok):
    global total
    total += 1
    print(("OK   " if ok else "FAIL ") + label)
    if not ok:
        fails.append(label)


def one(sql, **p):
    with admin.connect() as c:
        return c.execute(text(sql), p).scalar_one()


def stored():
    with admin.connect() as c:
        return [tuple(r) for r in c.execute(text("SELECT message, sender FROM feedback WHERE message LIKE 'fbt%' ORDER BY id")).all()]


def cleanup():
    with admin.begin() as c:
        c.execute(text("DELETE FROM feedback WHERE message LIKE 'fbt%'"))
        c.execute(text("DELETE FROM users WHERE left(username, 3) = 'fb_'"))


with admin.connect() as c:
    if not c.execute(text("SELECT to_regclass('public.feedback')")).scalar_one():
        raise SystemExit("The feedback table is missing; apply dev/migrate_feedback.sql first.")
cleanup()
with admin.begin() as c:
    for u, role in USERS.items():
        c.execute(text("INSERT INTO users (username, password_hash, role) VALUES (:u, '!', :r)"), {"u": u, "r": role})
uid = {u: one("SELECT id FROM users WHERE username = :u", u=u) for u in USERS}


def client(user=None):
    cl = TestClient(app)
    if user:
        cl.cookies.set(COOKIE, make_session(uid[user]))
    return cl


def token(cl, path):
    m = re.search(r'name="csrf" value="([^"]+)"', cl.get(path).text)
    return m.group(1) if m else ""


def send(cl, msg, tok=None, reset=True):
    if reset:
        fb._SENT.clear()
    return cl.post("/suggest", data={"message": msg, "csrf": token(cl, "/suggest") if tok is None else tok}, follow_redirects=False)


try:
    vis = client()
    r = vis.get("/suggest")
    check("the suggestion page opens for a visitor with a form and a CSRF field",
          r.status_code == 200 and 'action="/suggest"' in r.text and token(vis, "/suggest") != "")
    check("a wrong CSRF token is refused", send(vis, "fbt wrong token", tok="nope").status_code == 403)
    r = send(vis, "fbt first suggestion from a visitor")
    check("a visitor can send one and is sent back with the thank-you flag", r.status_code == 303 and r.headers["location"] == "/suggest?sent=1")
    check("the thank-you message shows", "Thank you" in vis.get("/suggest?sent=1").text)
    check("it is stored as a visitor", ("fbt first suggestion from a visitor", "visitor") in stored())
    r = send(vis, "abcd")
    check("a message under 5 characters is refused and not stored",
          r.status_code == 400 and "at least 5" in r.text and one("SELECT count(*) FROM feedback WHERE message = 'abcd'") == 0)
    r = send(vis, "fbt" + "x" * 2000)
    check("a message over 2000 characters is refused", r.status_code == 400 and one("SELECT count(*) FROM feedback WHERE message LIKE 'fbtxxxx%'") == 0)
    sup = client("fb_sup")
    send(sup, "fbt from a supporter")
    check("a signed-in supporter's suggestion records only the kind of account", ("fbt from a supporter", "supporter") in stored())
    cols = {r[0] for r in admin.connect().execute(text("SELECT column_name FROM information_schema.columns WHERE table_name = 'feedback'")).all()}
    check("the table has no column that could identify a person", cols == {"id", "message", "sender", "created_at", "read_at"})
    send(vis, "fbt ctl\x00 ok\x07")
    check("control characters are removed", ("fbt ctl ok", "visitor") in stored())
    send(vis, "fbt line one\nline two")
    check("line breaks are kept", ("fbt line one\nline two", "visitor") in stored())
    send(vis, "fbt <script>alert(1)</script>")

    fb._SENT.clear()
    rl = client()
    codes = [send(rl, f"fbt rate {i}", reset=False).status_code for i in range(6)]
    check("the sixth suggestion within an hour from one address is refused", codes == [303] * 5 + [429])
    fb._SENT.clear()

    check("an anonymous visitor cannot open the admin list", client().get("/admin/suggestions").status_code == 401)
    check("a supporter cannot open the admin list", sup.get("/admin/suggestions").status_code == 403)
    ad = client("fb_admin")
    page = ad.get("/admin/suggestions")
    check("the admin sees the suggestions", page.status_code == 200 and "fbt first suggestion from a visitor" in page.text and "from supporter" in page.text)
    check("hostile text is shown escaped", "&lt;script&gt;alert(1)&lt;/script&gt;" in page.text and "<script>alert(1)" not in page.text)
    sid = one("SELECT id FROM feedback WHERE message = 'fbt first suggestion from a visitor'")
    check("marking as read needs a valid CSRF token", ad.post(f"/admin/suggestions/{sid}/read", data={"csrf": "bad"}, follow_redirects=False).status_code == 403)
    check("a supporter cannot mark one as read",
          sup.post(f"/admin/suggestions/{sid}/read", data={"csrf": token(sup, "/suggest")}, follow_redirects=False).status_code == 403)
    r = ad.post(f"/admin/suggestions/{sid}/read", data={"csrf": token(ad, "/admin/suggestions")}, follow_redirects=False)
    check("the admin can mark one as read",
          r.status_code == 303 and one("SELECT read_at IS NOT NULL FROM feedback WHERE id = :i", i=sid) is True)
    check("the home page has the suggestions section", 'href="/suggest"' in vis.get("/home").text and "Got any suggestions for us?" in vis.get("/home").text)
finally:
    cleanup()

print(f"\n{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)