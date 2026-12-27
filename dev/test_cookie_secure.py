# The session and CSRF cookies carry the Secure flag only when DP_COOKIE_SECURE is on. No database needed.
# Run from the project root: python -m dev.test_cookie_secure
import sys

from fastapi.testclient import TestClient
from starlette.responses import Response

from app.auth import clear_session_cookie, set_session_cookie
from app.config import settings
from app.main import app

total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


def attrs(header):
    return [a.strip().lower() for a in header.split(";")]


def session_header():
    r = Response()
    set_session_cookie(r, 1)
    return attrs(r.headers["set-cookie"])


def clear_header():
    r = Response()
    clear_session_cookie(r)
    return attrs(r.headers["set-cookie"])


def csrf_header():
    return attrs(TestClient(app).get("/login").headers.get("set-cookie", ""))


original = settings.cookie_secure
try:
    settings.cookie_secure = False
    h = session_header()
    check("off: the session cookie is HttpOnly, SameSite=strict, 8 hours and not Secure",
          "httponly" in h and "samesite=strict" in h and "max-age=28800" in h and "secure" not in h)
    h = clear_header()
    check("off: clearing the session cookie expires it", "max-age=0" in h and "secure" not in h)
    h = csrf_header()
    check("off: the login page sets the csrf cookie, not Secure", any(a.startswith("csrf=") for a in h) and "secure" not in h)

    settings.cookie_secure = True
    h = session_header()
    check("on: the session cookie is Secure and keeps HttpOnly and SameSite=strict",
          "secure" in h and "httponly" in h and "samesite=strict" in h)
    h = clear_header()
    check("on: clearing the session cookie is Secure too", "max-age=0" in h and "secure" in h)
    h = csrf_header()
    check("on: the csrf cookie is Secure", any(a.startswith("csrf=") for a in h) and "secure" in h)
finally:
    settings.cookie_secure = original

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
