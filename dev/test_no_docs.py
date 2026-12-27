# The interactive API docs must not be public: they list every route, including the admin and analyst ones.
# No database needed. Run from the project root: python -m dev.test_no_docs
import sys

from fastapi.testclient import TestClient

from app.main import app

cl = TestClient(app)
total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


for path in ("/docs", "/redoc", "/openapi.json"):
    check(f"{path} is not served (404)", cl.get(path).status_code == 404)
check("an ordinary page still renders: /login gives 200", cl.get("/login").status_code == 200)

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
