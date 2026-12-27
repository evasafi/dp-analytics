# The database refuses a username that differs from an existing one only in case.
# Needs the database owner's password (PGPW or a hidden prompt). Everything it creates is named uc_... and removed.
# Run from the project root: python -m dev.test_username_case
import getpass
import os
import sys

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.db import engine

pw = os.environ.get("PGPW") or getpass.getpass("postgres password: ")
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=pw))
total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def clean():
    with admin.begin() as c:
        c.execute(text("DELETE FROM users WHERE lower(left(username, 3)) = 'uc_'"))


def insert(eng, name):
    """True if the insert went in, False if the database refused it as a duplicate."""
    try:
        with eng.begin() as c:
            c.execute(text("INSERT INTO users (username, password_hash, role) VALUES (:u, 'x', 'supporter')"), {"u": name})
        return True
    except IntegrityError:
        return False


clean()
try:
    check("a first username is accepted", insert(admin, "uc_Mixed"))
    check("the same name in lower case is refused", not insert(admin, "uc_mixed"))
    check("the same name in upper case is refused", not insert(admin, "UC_MIXED"))
    check("the exact same name is still refused", not insert(admin, "uc_Mixed"))
    check("a different name is accepted", insert(admin, "uc_other"))
    check("the app role is held to the same rule", not insert(engine, "uc_MIXED"))
    with admin.connect() as c:
        defn = c.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'users_username_lower_key'")).scalar()
    check("the index is on lower(username)", defn is not None and "lower(username)" in defn)
finally:
    clean()

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
