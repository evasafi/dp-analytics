# The "bad CSRF token" text is defined once (web.CSRF_DETAIL) and shared by the code that raises it and the
# error handler that recognises it, so rewording it cannot silently break the friendly "form expired" page.
# No database needed. Run from the project root: python -m dev.test_csrf_detail
import sys
from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main
import app.web as web

total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


w = getattr(web, "CSRF_DETAIL", None)
m = getattr(main, "CSRF_DETAIL", None)
check("web defines CSRF_DETAIL as text", isinstance(w, str) and bool(w))
check("main uses the same CSRF_DETAIL object", w is not None and m is w)

r = TestClient(main.app).post("/login", data={"username": "x", "password": "y", "csrf": "bad"},
                              follow_redirects=False)
check("a forged token is still 403 with the same JSON body: " + str(r.status_code),
      r.status_code == 403 and w is not None and r.json() == {"detail": w})

LIT = '"bad CSRF token"'
main_src = Path(main.__file__).read_text(encoding="utf-8")
web_src = Path(web.__file__).read_text(encoding="utf-8")
check("the literal text is gone from main.py", LIT not in main_src)
check("the literal text appears exactly once in web.py", web_src.count(LIT) == 1)

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
