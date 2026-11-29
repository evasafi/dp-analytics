"""Notice clearing: when a pledge moves on, the earlier unread notices about it (for the donor and the requester)
are marked read by the database, so the banner never shows an instruction that is no longer true.

Run from the project root as a module: python -m dev.test_notice_clear
Needs the database owner's password (hidden prompt). Everything it creates has the username prefix ncl_ and is
removed at the end.
"""
import getpass
import re

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.auth import hash_password
from app.config import settings
from app.districts import DISTRICTS_BY_PROVINCE
from app.main import app

PW = "throwaway-password-1"
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=getpass.getpass("postgres password: ")))
USERS = {"ncl_req": "requester", "ncl_s1": "supporter", "ncl_s2": "supporter", "ncl_v": "verifier"}
IBAN = "TR330006100519786457841326"
fails, total = [], 0

with admin.connect() as c:
    if "position(NEW.ref_code" not in (c.execute(text("SELECT prosrc FROM pg_proc WHERE proname = 'notify_pledge'")).scalar_one() or ""):
        raise SystemExit("This database does not have the notice clearing yet; run the migration first.")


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
    sub = "(SELECT id FROM users WHERE left(username, 4) = 'ncl_')"
    mine = f"(SELECT id FROM needs WHERE requester_id IN {sub})"
    with admin.begin() as c:
        c.execute(text(f"DELETE FROM notifications WHERE user_id IN {sub}"))
        c.execute(text(f"DELETE FROM need_events WHERE actor_id IN {sub} OR need_id IN {mine}"))
        c.execute(text(f"DELETE FROM pledges WHERE supporter_id IN {sub} OR need_id IN {mine}"))
        c.execute(text(f"DELETE FROM needs WHERE requester_id IN {sub}"))
        c.execute(text("DELETE FROM users WHERE left(username, 4) = 'ncl_'"))


def client_for(u):
    cl = TestClient(app, base_url="http://127.0.0.1:8000")
    tok = csrf_from(cl.get("/login").text)
    code = cl.post("/login", data={"username": u, "password": PW, "csrf": tok}, follow_redirects=False).status_code
    assert code == 303, f"login {u} failed: {code}"
    return cl, tok


cleanup()
try:
    with admin.begin() as c:
        for u, role in USERS.items():
            c.execute(text("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, :r)"),
                      {"u": u, "h": hash_password(PW), "r": role})
    uid = {u: one("SELECT id FROM users WHERE username = :u", u=u) for u in USERS}
    floor = one("SELECT pledge_floor FROM settings")
    district = DISTRICTS_BY_PROVINCE["Istanbul"][0]

    def notes(user):
        return one("SELECT count(*) FROM notifications WHERE user_id = :u", u=uid[user])

    def unread(user):
        return one("SELECT count(*) FROM notifications WHERE user_id = :u AND read_at IS NULL", u=uid[user])

    def unread_text(user):
        return one("SELECT string_agg(message, ' | ') FROM notifications WHERE user_id = :u AND read_at IS NULL", u=uid[user]) or ""

    def clear():
        run("DELETE FROM notifications WHERE user_id IN (SELECT id FROM users WHERE left(username, 4) = 'ncl_')")

    def money_need():
        with admin.begin() as c:
            nid = c.execute(text(
                "INSERT INTO needs (requester_id, purpose, currency, province, district, household_size, goal, description, "
                "contact_method, contact, payee_name, payee_details) VALUES (:r, 'rent_housing', 'TRY', 'Istanbul', :di, 4, 48000, "
                "'private description', 'other', 'ncl private contact', 'Ayse Demir', :ib) RETURNING id"),
                {"r": uid["ncl_req"], "di": district, "ib": IBAN}).scalar_one()
        run("UPDATE needs SET status = 'published', public_text = 'Public text.', payee_verified = true WHERE id = :i", i=nid)
        return nid

    def pledge(cl, tok, amount, need):
        return cl.post(f"/support/pledge/{need}", data={"amount": str(amount), "contact_method": "email",
                                                        "contact": "other@example.com", "csrf": tok, "ack": "on"}, follow_redirects=False)

    def newest(user):
        return one("SELECT max(id) FROM pledges WHERE supporter_id = :s", s=uid[user])

    def code_of(pid):
        return one("SELECT ref_code FROM pledges WHERE id = :p", p=pid)

    nid = money_need()
    c1, t1 = client_for("ncl_s1")
    c2, t2 = client_for("ncl_s2")
    cr, tr = client_for("ncl_req")
    cv, tv = client_for("ncl_v")
    clear()

    # in progress, sent, confirmed
    check("pledge accepted", pledge(c1, t1, floor, nid).status_code == 303)
    p1 = newest("ncl_s1")
    code1 = code_of(p1)
    check("donor has one unread notice, the in-progress one", unread("ncl_s1") == 1 and "now in progress" in unread_text("ncl_s1"))
    c1.post(f"/support/{p1}/sent", data={"csrf": t1}, follow_redirects=False)
    check("marking sent clears the donor's in-progress notice", unread("ncl_s1") == 0)
    check("the requester has one unread notice about it", unread("ncl_req") == 1 and code1 in unread_text("ncl_req"))
    cr.post(f"/needs/pledges/{p1}/confirm", data={"csrf": tr}, follow_redirects=False)
    check("confirming clears the requester's notice", unread("ncl_req") == 0)
    check("the donor has exactly one unread notice, the confirmation",
          unread("ncl_s1") == 1 and "confirmed as received" in unread_text("ncl_s1"))
    banner = re.search(r'<div class="alerts".*?</div>', c1.get("/support").text, re.S)
    check("the donor's banner shows only the confirmation",
          banner is not None and "confirmed as received" in banner.group(0) and "now in progress" not in banner.group(0))
    h = c1.get("/notifications").text
    check("the history still lists the older notices", "now in progress" in h and "confirmed as received" in h)

    # dispute and settlement
    clear()
    pledge(c1, t1, floor + 10, nid)
    p2 = newest("ncl_s1")
    c1.post(f"/support/{p2}/sent", data={"csrf": t1}, follow_redirects=False)
    cr.post(f"/needs/pledges/{p2}/dispute", data={"csrf": tr, "reason": "I checked the account and found nothing."}, follow_redirects=False)
    check("a dispute clears the requester's 'sent' notice", unread("ncl_req") == 0)
    check("the donor's only unread notice is the dispute one", unread("ncl_s1") == 1 and "did not arrive" in unread_text("ncl_s1"))
    cv.post(f"/verify/pledges/{p2}/resolve", data={"csrf": tv, "outcome": "not_arrived", "note": "Checked the receipt, nothing found."},
            follow_redirects=False)
    check("settling leaves the donor only the settlement notice", unread("ncl_s1") == 1 and "not received" in unread_text("ncl_s1"))
    check("settling leaves the requester only the settlement notice", unread("ncl_req") == 1 and "not received" in unread_text("ncl_req"))

    # two pledges at once, and another donor: only the pledge that moved is cleared
    nid2 = money_need()
    clear()
    pledge(c1, t1, floor, nid)
    pa = newest("ncl_s1")
    pledge(c1, t1, floor + 10, nid2)
    pb = newest("ncl_s1")
    pledge(c2, t2, floor, nid)
    pc = newest("ncl_s2")
    check("two in-progress notices for one donor, one for the other", unread("ncl_s1") == 2 and unread("ncl_s2") == 1)
    c1.post(f"/support/{pa}/sent", data={"csrf": t1}, follow_redirects=False)
    check("one pledge moving on clears only its own notice", unread("ncl_s1") == 1 and code_of(pb) in unread_text("ncl_s1")
          and code_of(pa) not in unread_text("ncl_s1"))
    check("another donor's notice is untouched", unread("ncl_s2") == 1 and code_of(pc) in unread_text("ncl_s2"))

    # self-cancel clears the stale notice and adds none
    before = notes("ncl_s2")
    c2.post(f"/support/{pc}/cancel", data={"csrf": t2}, follow_redirects=False)
    check("cancelling one's own pledge clears its notice and adds none",
          one("SELECT status FROM pledges WHERE id = :p", p=pc) == "cancelled" and unread("ncl_s2") == 0 and notes("ncl_s2") == before)

    # expiry replaces the in-progress notice with the expiry notice
    pledge(c2, t2, floor, nid)
    pd = newest("ncl_s2")
    run("UPDATE pledges SET expires_at = now() - interval '1 day' WHERE id = :p", p=pd)
    run("SELECT expire_pledges()")
    check("expiry replaces the in-progress notice with the expiry notice", unread("ncl_s2") == 1 and "expired" in unread_text("ncl_s2"))
finally:
    cleanup()

print(f"\n{total - len(fails)} of {total} checks passed")
if fails:
    print("FAILED:")
    for f in fails:
        print("  " + f)
    raise SystemExit(1)