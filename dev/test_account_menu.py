"""Account menu: one menu at the top right of every signed-in page holding My page, Notifications, Delete my
account (requester and supporter only) and Sign out; the old per-page sign-out forms and delete links are gone.

Run from the project root as a module: python -m dev.test_account_menu
Needs the database owner's password (hidden prompt). Everything it creates has the username prefix mnu_ and is
removed at the end.
"""
import getpass
import re

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.auth import hash_password
from app.config import settings
from app.main import app

PW = "throwaway-password-1"
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=getpass.getpass("postgres password: ")))
USERS = {"mnu_req": "requester", "mnu_sup": "supporter", "mnu_ver": "verifier"}
fails, total = [], 0


def check(label, ok):
    global total
    total += 1
    print(("OK   " if ok else "FAIL ") + label)
    if not ok:
        fails.append(label)


def csrf_from(html):
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def one(sql, **p):
    with admin.connect() as c:
        return c.execute(text(sql), p).scalar()


def run(sql, **p):
    with admin.begin() as c:
        c.execute(text(sql), p)


def cleanup():
    sub = "(SELECT id FROM users WHERE left(username, 4) = 'mnu_')"
    with admin.begin() as c:
        c.execute(text(f"DELETE FROM notifications WHERE user_id IN {sub}"))
        c.execute(text("DELETE FROM users WHERE left(username, 4) = 'mnu_'"))


def client_for(u):
    cl = TestClient(app, base_url="http://127.0.0.1:8000")
    tok = csrf_from(cl.get("/login").text)
    code = cl.post("/login", data={"username": u, "password": PW, "csrf": tok}, follow_redirects=False).status_code
    assert code == 303, f"login failed for {u}: {code}"
    return cl


cleanup()
try:
    for u, role in USERS.items():
        run("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, :r)", u=u, h=hash_password(PW), r=role)
    sup_id = one("SELECT id FROM users WHERE username = 'mnu_sup'")

    anon = TestClient(app, base_url="http://127.0.0.1:8000")
    for path in ("/login", "/board"):
        t = anon.get(path).text
        check(f"signed out {path}: no account menu", 'class="acct"' not in t and 'action="/logout"' not in t)

    req = client_for("mnu_req")
    r = req.get("/needs/mine")
    t = r.text
    check("requester page opens", r.status_code == 200)
    check("requester: menu with the three-lines button", 'class="acct"' in t and "&#9776;" in t)
    check("requester: own username and role in the menu", "mnu_req (requester)" in t)
    check("requester: exactly one sign-out form (the menu)", t.count('action="/logout"') == 1)
    check("requester: exactly one delete link (the menu)", t.count('href="/account/delete"') == 1)
    check("requester: my page and notifications links", 'href="/"' in t and 'href="/notifications"' in t)
    r = req.get("/needs/new")
    check("requester /needs/new opens", r.status_code == 200)
    check("requester /needs/new: exactly one sign-out form", r.text.count('action="/logout"') == 1)

    sup = client_for("mnu_sup")
    for path in ("/support", "/me", "/notifications", "/board", "/account/delete"):
        r = sup.get(path)
        t = r.text
        check(f"supporter {path}: opens", r.status_code == 200)
        check(f"supporter {path}: menu with exactly one sign-out form", 'class="acct"' in t and t.count('action="/logout"') == 1)
        check(f"supporter {path}: delete link only in the menu", t.count('href="/account/delete"') == 1)

    ver = client_for("mnu_ver")
    r = ver.get("/verify")
    t = r.text
    check("verifier /verify opens", r.status_code == 200)
    check("verifier: menu with exactly one sign-out form", 'class="acct"' in t and t.count('action="/logout"') == 1)
    check("verifier: no delete link (not offered to this role)", 'href="/account/delete"' not in t)

    run("SELECT add_notification(:u, :m, :l)", u=sup_id, m="Menu test notice.", l="/support")
    t = sup.get("/support").text
    check("unread count shown in the menu", "Notifications (1 unread)" in t)
    sup.get("/notifications")
    t = sup.get("/support").text
    check("after opening the history page the menu has no unread count", "unread" not in t)

    t = sup.get("/support").text
    r = sup.post("/logout", data={"csrf": csrf_from(t)}, follow_redirects=False)
    check("the menu sign-out form signs out", r.status_code == 303 and r.headers.get("location") == "/login")
    r = sup.get("/support", follow_redirects=False)
    check("after sign-out the supporter page is not served", r.status_code != 200)
finally:
    cleanup()

print(f"\n{total - len(fails)} of {total} checks passed")
if fails:
    raise SystemExit(1)