# An unexpected crash gives browsers a readable page and leaks nothing. The crashing route exists only in this test.
# No database needed. Run from the project root: python -m dev.test_server_error
import sys

from fastapi.testclient import TestClient

from app.main import app


def boom():
    raise RuntimeError("secret-internal-detail")


app.add_api_route("/_boom", boom)
cl = TestClient(app, raise_server_exceptions=False)
total, fails = 0, []


def check(label, ok):
    global total
    total += 1
    print(("ok   " if ok else "FAIL ") + f"{total}. {label}")
    if not ok:
        fails.append(label)


html = cl.get("/_boom", headers={"accept": "text/html"})
check("a crash gives status 500 to a browser", html.status_code == 500)
check("a browser gets the friendly page", "Something went wrong" in html.text and "/board" in html.text)
check("the page shows no exception text and no traceback", "secret-internal-detail" not in html.text and "Traceback" not in html.text)
check("the error page sets no cookie", "set-cookie" not in html.headers)
plain = cl.get("/_boom")
check("a client that is not a browser still gets the plain text", plain.status_code == 500 and plain.text == "Internal Server Error")
nf = cl.get("/no-such-page", headers={"accept": "text/html"})
check("the 404 page is unchanged", nf.status_code == 404 and "Page not found" in nf.text)

print()
print(f"{total - len(fails)} of {total} checks passed")
sys.exit(1 if fails else 0)
