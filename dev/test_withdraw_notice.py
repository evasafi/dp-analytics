# Withdrawing a need marks its "approved and is now on the public board" notice as read (it stays in the history),
# and leaves other requests' notices alone, including one whose number only starts with the same digits.
# Works on a real published need inside a transaction that is rolled back, so nothing is kept.
# Needs the database owner's password (PGPW or a hidden prompt). Run from the project root: python -m dev.test_withdraw_notice
import getpass
import os
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import settings

pw = os.environ.get("PGPW") or getpass.getpass("postgres password: ")
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=pw))
total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def plant(c, uid, msg):
    c.execute(text("SELECT add_notification(:u, :m, '/needs/mine')"), {"u": uid, "m": msg})
    return c.execute(text("SELECT id FROM notifications WHERE user_id = :u AND message = :m ORDER BY id DESC LIMIT 1"),
                     {"u": uid, "m": msg}).scalar_one()


def unread(c, nid):
    return c.execute(text("SELECT read_at IS NULL FROM notifications WHERE id = :i"), {"i": nid}).scalar_one()


with admin.connect() as c:
    tx = c.begin()
    try:
        need = c.execute(text("SELECT id, requester_id FROM needs WHERE status = 'published' ORDER BY id LIMIT 1")).one_or_none()
        check("a published need exists to test with", need is not None)
        if need is not None:
            nid, uid = need.id, need.requester_id
            mine = plant(c, uid, f"Your request #{nid} was approved and is now on the public board.")
            other = plant(c, uid, f"Your request #{nid}0 was approved and is now on the public board.")
            check("before the withdrawal the approval notice is unread", unread(c, mine))
            c.execute(text("UPDATE needs SET status = 'withdrawn', withdrawn_reason = 'rolled back test withdrawal' WHERE id = :n"),
                      {"n": nid})
            check("after the withdrawal the approval notice is marked read", not unread(c, mine))
            check("a notice for request #" + str(nid) + "0 is left unread", unread(c, other))
            kept = c.execute(text("SELECT count(*) FROM notifications WHERE id = :i"), {"i": mine}).scalar_one()
            check("the read notice is still in the history", kept == 1)
    finally:
        tx.rollback()

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
