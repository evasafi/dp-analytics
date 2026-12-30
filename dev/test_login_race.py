# The login lockout must hold when guesses arrive together, not only one after another.
# Needs the database owner's password (PGPW or a hidden prompt). Everything it creates is named race_... and removed;
# it also clears the failed-login rows of the test client's address ("testclient"), which only test traffic uses.
# Run from the project root: python -m dev.test_login_race
import getpass
import os
import re
import sys
import threading
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import settings
from app.main import app
from app.ratelimit import MAX_PER_USER

pw = os.environ.get("PGPW") or getpass.getpass("postgres password: ")
admin = create_engine(make_url(settings.database_url).set(username="postgres", password=pw))
total, fails = 0, []
N = 20
USER = "race_" + uuid.uuid4().hex[:8]
BASE = "http://127.0.0.1:8000"


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def clean():
    with admin.begin() as c:
        c.execute(text("DELETE FROM login_failures WHERE left(username, 5) = 'race_' OR ip = 'testclient'"))


def token_of(client):
    return re.search(r'name="csrf" value="([^"]+)"', client.get("/login").text).group(1)


clean()
try:
    clients = [TestClient(app, base_url=BASE) for _ in range(N)]
    tokens = [token_of(c) for c in clients]
    barrier = threading.Barrier(N)
    codes = [None] * N

    def worker(i):
        try:
            barrier.wait(timeout=30)
            r = clients[i].post("/login", data={"username": USER, "password": "wrong-" + str(i), "csrf": tokens[i]},
                                follow_redirects=False)
            codes[i] = r.status_code
        except Exception as e:
            codes[i] = "error: " + type(e).__name__

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(N)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    wrong, locked = codes.count(401), codes.count(429)
    with admin.connect() as c:
        rec = c.execute(text("SELECT count(*) FROM login_failures WHERE username = :u"), {"u": USER}).scalar_one()
        ips = {r[0] for r in c.execute(text("SELECT DISTINCT ip FROM login_failures WHERE username = :u"), {"u": USER})}
    print(f"     {N} guesses at once: {wrong} answered 401, {locked} answered 429, {rec} failures recorded")

    check("every request got a 401 or a 429: " + str(sorted(set(map(str, codes)))), wrong + locked == N)
    check(f"at most {MAX_PER_USER} wrong guesses were verified before the lockout: {wrong}", wrong <= MAX_PER_USER)
    check(f"the failures recorded match the guesses verified: {rec} against {wrong}", rec == wrong)
    check("the requests came from the address the cleanup assumes: " + str(sorted(ips)), ips <= {"testclient"})
    late = TestClient(app, base_url=BASE)
    code = late.post("/login", data={"username": USER, "password": "wrong-late", "csrf": token_of(late)},
                     follow_redirects=False).status_code
    check("a guess after the burst is refused with 429: " + str(code), code == 429)
finally:
    clean()

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
