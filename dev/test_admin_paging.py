# The admin audit log is paged: rows, counts, links and limits. It creates its own audit rows for a throwaway admin
# (pg_admin) and removes them, and the admin, at the end. Needs the database owner's password (PGPW or a hidden prompt).
# Run from the project root: python -m dev.test_admin_paging
import getpass
import math
import os
import re
import sys

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

import app.main as main
from app.auth import COOKIE, hash_password, make_session
from app.config import settings
from app.db import engine

pw = os.environ.get("PGPW") or getpass.getpass("postgres password: ")
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=pw))
cl = TestClient(main.app)
total_checks, fails = 0, []
SIZE = 2
ROW = re.compile(r"<tr>\s*" + r"\s*".join([r"<td>(.*?)</td>"] * 6) + r"\s*</tr>", re.S)
token = ""


def check(label, ok):
    global total_checks
    total_checks += 1
    print(("ok   " if ok else "FAIL ") + f"{total_checks}. {label}")
    if not ok:
        fails.append(label)


def shown(html):
    return [(m[0], m[1], m[5]) for m in ROW.findall(html)]


def expected(page):
    with engine.connect() as c:
        rows = c.execute(text("SELECT a.ts, u.username, a.result_hash FROM audit_log a JOIN users u ON u.id = a.user_id "
                              "ORDER BY a.id DESC LIMIT :l OFFSET :o"), {"l": SIZE, "o": (page - 1) * SIZE}).all()
    return [(r.ts.strftime("%Y-%m-%d %H:%M:%S"), r.username, r.result_hash[:12]) for r in rows]


def get(url):
    return cl.get(url, headers={"cookie": f"{COOKIE}={token}"})


def clean():
    sub = "(SELECT id FROM users WHERE username = 'pg_admin')"
    with admin.begin() as c:
        c.execute(text(f"DELETE FROM results WHERE user_id IN {sub}"))
        c.execute(text(f"DELETE FROM audit_log WHERE user_id IN {sub}"))
        c.execute(text("DELETE FROM users WHERE username = 'pg_admin'"))


clean()
original = getattr(main, "ADMIN_PAGE_SIZE", None)
try:
    with admin.begin() as c:
        uid = c.execute(text("INSERT INTO users (username, password_hash, role) VALUES ('pg_admin', :h, 'admin') RETURNING id"),
                        {"h": hash_password("throwaway-password-1")}).scalar_one()
        c.execute(text("INSERT INTO audit_log (user_id, dataset_id, query_type, params, epsilon_charged, result_hash) "
                       "SELECT :u, d.id, 'paging_test', '{}'::jsonb, 0, lpad(g::text, 12, '0') "
                       "FROM datasets d, generate_series(1, 7) g WHERE d.name = 'needs_synthetic' ORDER BY g"), {"u": uid})
    token = make_session(uid)
    main.ADMIN_PAGE_SIZE = SIZE
    with engine.connect() as c:
        count = c.execute(text("SELECT count(*) FROM audit_log a JOIN users u ON u.id = a.user_id")).scalar_one()
    pages = math.ceil(count / SIZE)

    p1, p2, last = get("/admin?page=1"), get("/admin?page=2"), get(f"/admin?page={pages}")
    check("page 1 shows exactly the newest rows", p1.status_code == 200 and shown(p1.text) == expected(1))
    check("page 2 shows exactly the next rows", shown(p2.text) == expected(2))
    check(f"the last page ({pages}) shows exactly the remaining rows", shown(last.text) == expected(pages))
    check("the page with no number is page 1", shown(get("/admin").text) == expected(1))
    check("page 1 says how many it shows", f"Showing 1 to {SIZE} of {count}" in p1.text)
    check("page 1 has an Older link and no Newer link", 'href="/admin?page=2"' in p1.text and "Newer" not in p1.text)
    check("the last page has a Newer link and no Older link",
          f'href="/admin?page={pages - 1}"' in last.text and "Older" not in last.text)
    beyond = get(f"/admin?page={pages + 1}")
    check("a page past the end is empty and says so", beyond.status_code == 200 and shown(beyond.text) == [] and "No entries on this page" in beyond.text)
    check("page 0 and page 1001 give 422", get("/admin?page=0").status_code == 422 and get("/admin?page=1001").status_code == 422)
finally:
    if original is None:
        if hasattr(main, "ADMIN_PAGE_SIZE"):
            del main.ADMIN_PAGE_SIZE
    else:
        main.ADMIN_PAGE_SIZE = original
    clean()

print()
print(f"{total_checks - len(fails)} of {total_checks} checks passed")
sys.exit(1 if fails else 0)
