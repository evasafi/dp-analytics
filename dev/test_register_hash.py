# Registering hashes the password before a database connection is taken, so no connection sits idle during the hash.
# Registers a throwaway user (rh_user) and removes it. Needs the database owner's password (PGPW or a hidden prompt).
# Run from the project root: python -m dev.test_register_hash
import getpass
import os
import re
import sys

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

import app.main as main
from app.auth import verify_password
from app.config import settings
from app.db import engine

pw = os.environ.get("PGPW") or getpass.getpass("postgres password: ")
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=pw))
total, fails = 0, []
PASSWORD = "throwaway-password-1"


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def clean():
    with admin.begin() as c:
        c.execute(text("DELETE FROM users WHERE username = 'rh_user'"))


clean()
real = main.hash_password
seen = []


def spy(password):
    seen.append(engine.pool.checkedout())
    return real(password)


try:
    main.hash_password = spy
    cl = TestClient(main.app)
    page = cl.get("/register").text
    tag = re.search(r'<input[^>]*name="csrf"[^>]*>', page)
    token = re.search(r'value="([^"]+)"', tag.group(0)).group(1) if tag else ""
    r = cl.post("/register", data={"username": "rh_user", "password": PASSWORD, "role": "supporter", "csrf": token},
                follow_redirects=False)
    check("registering works and redirects (303): status=%s token_len=%d body=%r"
          % (r.status_code, len(token), r.text[:160]), r.status_code == 303)
    check("the password was hashed once", len(seen) == 1)
    check("no database connection was checked out while hashing: " + str(seen), seen == [0])
    with admin.connect() as c:
        stored = c.execute(text("SELECT password_hash FROM users WHERE username = 'rh_user'")).scalar()
    check("the stored hash verifies the password", stored is not None and verify_password(stored, PASSWORD))
finally:
    main.hash_password = real
    clean()

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
