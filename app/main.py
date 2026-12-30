from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, RedirectResponse

from app.auth import authenticate, clear_session_cookie, current_user, set_session_cookie
from app.ratelimit import attempt_guard, is_locked, record_failure

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
from app.web import CSRF_DETAIL, check_csrf, render


@app.get("/")
def root(request: Request):
    try:
        user = current_user(request)
    except HTTPException:
        return RedirectResponse("/home", status_code=303)
    home = {"analyst": "/analyst", "admin": "/admin", "requester": "/needs/mine", "verifier": "/verify", "supporter": "/support"}
    return RedirectResponse(home.get(user.role, "/me"), status_code=303)


@app.get("/login")
def login_page(request: Request):
    return render(request, "login.html")


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...),
          csrf: str = Form(...)):
    check_csrf(request, csrf)
    ip = request.client.host if request.client else "unknown"
    with attempt_guard(username, ip):
        locked = is_locked(username, ip)
        user_id = None if locked else authenticate(username, password)
        if not locked and user_id is None:
            record_failure(username, ip)
    if locked:
        return render(request, "login.html", status_code=429,
                      error="Too many failed attempts. Try again in a few minutes.")
    if user_id is None:
        return render(request, "login.html", status_code=401,
                      error="Invalid username or password.")
    resp = RedirectResponse("/", status_code=303)
    set_session_cookie(resp, user_id)
    return resp


@app.post("/logout")
def logout(request: Request, csrf: str = Form(...)):
    check_csrf(request, csrf)
    resp = RedirectResponse("/login", status_code=303)
    clear_session_cookie(resp)
    return resp


@app.get("/me")
def me(request: Request):
    user = current_user(request)
    return render(request, "me.html", user=user)


# ---------------- analyst routes ----------------
from fastapi import Depends
from sqlalchemy import text

from app.auth import require_role
from app.db import engine
from app.routes.analytics import budgets as _budgets



from sqlalchemy.exc import IntegrityError

# ---------------- admin routes ----------------


def _params_text(p) -> str:
    # A readable one-line description of an audit-log query: dataset, measure, grouping and filters.
    if not isinstance(p, dict):
        return str(p)

    def part(v):
        if isinstance(v, dict):
            if {"column", "op", "value"} <= set(v):
                return f"{v['column']} {v['op']} {v['value']}"
            return ", ".join(f"{k} {x}" for k, x in v.items())
        if isinstance(v, (list, tuple)):
            return ", ".join(part(i) for i in v)
        return str(v)

    bits = []
    if "dataset" in p:
        bits.append("dataset " + part(p["dataset"]))
    if "measure" in p:
        bits.append("measure " + part(p["measure"]))
    if "group_by" in p:
        bits.append("grouped by " + part(p["group_by"]) if p["group_by"] else "no grouping")
    if "filters" in p:
        bits.append("filters: " + part(p["filters"]) if p["filters"] else "no filters")
    for k in sorted(p):
        if k not in ("dataset", "measure", "group_by", "filters"):
            bits.append(f"{k}: {part(p[k])}")
    return "; ".join(bits)

ADMIN_PAGE_SIZE = 50


@app.get("/admin")
def admin_page(request: Request, page: int = Query(1, ge=1, le=1000), user=Depends(require_role("admin"))):
    with engine.connect() as c:
        rows = c.execute(text(
            "SELECT a.ts, u.username, a.query_type, a.params, a.epsilon_charged, "
            "a.result_hash FROM audit_log a JOIN users u ON u.id = a.user_id "
            "ORDER BY a.id DESC LIMIT :lim OFFSET :off"),
            {"lim": ADMIN_PAGE_SIZE, "off": (page - 1) * ADMIN_PAGE_SIZE}).all()
        total = c.execute(text("SELECT count(*) FROM audit_log a JOIN users u ON u.id = a.user_id")).scalar_one()
    rows = [{"ts": r.ts, "username": r.username, "query_type": r.query_type, "params_text": _params_text(r.params),
             "epsilon_charged": r.epsilon_charged, "result_hash": r.result_hash} for r in rows]
    offset = (page - 1) * ADMIN_PAGE_SIZE
    first = offset + 1 if rows else 0
    return render(request, "admin.html", user=user, budgets=_budgets(), rows=rows, total=total, first=first,
                  last=offset + len(rows),
                  prev_url=f"/admin?page={page - 1}" if page > 1 else None,
                  next_url=f"/admin?page={page + 1}" if offset + ADMIN_PAGE_SIZE < total else None)



# ---------------- engine results ----------------
import csv
import io

from fastapi.responses import Response

from app.needs_engine import SUPPRESS_BELOW

def _load_result(rid: int, user):
    with engine.connect() as c:
        row = c.execute(
            text("SELECT r.id, r.spec, r.cells, a.query_type, d.name AS dataset FROM results r JOIN audit_log a ON a.id = r.audit_id "
                 "JOIN datasets d ON d.id = r.dataset_id WHERE r.id = :r AND r.user_id = :u"),
            {"r": rid, "u": user.id}).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="not found")
    return row


def _show(v):
    if v is None:
        return "suppressed"
    return v if isinstance(v, int) else round(v, 1)


@app.get("/engine/result/{rid}")
def engine_result(request: Request, rid: int, user=Depends(require_role("analyst"))):
    row = _load_result(rid, user)
    rows = [[*k, _show(v)] for k, v in row.cells]
    return render(request, "engine_result.html", user=user, rid=rid, spec=row.spec,
                  dims=row.spec["group_by"], rows=rows, suppress_below=SUPPRESS_BELOW,
                  is_needs=(row.query_type == "needs_count"), dataset=row.dataset)


@app.get("/engine/result/{rid}/csv")
def engine_result_csv(rid: int, user=Depends(require_role("analyst"))):
    row = _load_result(rid, user)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(list(row.spec["group_by"]) + ["value"])
    for k, v in row.cells:
        w.writerow(list(k) + [_show(v)])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="result_{rid}.csv"'})

# ---------------- builder ----------------
from fastapi.staticfiles import StaticFiles


@app.get("/engine/results")
def engine_results(request: Request, user=Depends(require_role("analyst"))):
    with engine.connect() as c:
        rows = c.execute(text(
            "SELECT r.id, r.ts, r.spec, a.epsilon_charged, a.query_type FROM results r "
            "JOIN audit_log a ON a.id = r.audit_id WHERE r.user_id = :u "
            "ORDER BY r.id DESC LIMIT 50"), {"u": user.id}).all()
    return render(request, "engine_list.html", user=user, rows=rows)


app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")

# ---------------- requesters and supporters ----------------
import re as _re

from app.auth import hash_password
from app.ratelimit import record_registration, registration_blocked

SELF_ROLES = ("requester", "supporter")
USERNAME_RE = _re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,29}$")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@app.get("/register")
def register_page(request: Request):
    return render(request, "register.html")


@app.post("/register")
def register(request: Request, username: str = Form(...), password: str = Form(...),
             role: str = Form(...), csrf: str = Form(...)):
    check_csrf(request, csrf)
    if registration_blocked(_client_ip(request)):
        return render(request, "register.html", status_code=429,
                      error="Too many accounts created from this address. Try again later.")
    if role not in SELF_ROLES or not USERNAME_RE.match(username) or not 12 <= len(password) <= 200:
        return render(request, "register.html", status_code=400,
                      error="Check the username (3 to 30 characters) and the password (12 or more).")
    pw_hash = hash_password(password)
    try:
        with engine.begin() as conn:
            uid = conn.execute(
                text("INSERT INTO users (username, password_hash, role) VALUES (:u, :h, :r) RETURNING id"),
                {"u": username, "h": pw_hash, "r": role}).scalar_one()
    except IntegrityError:
        return render(request, "register.html", status_code=400,
                      error="That username is not available.")
    record_registration(_client_ip(request))
    resp = RedirectResponse("/", status_code=303)
    set_session_cookie(resp, uid)
    return resp


from app.routes import needs as needs_routes

app.include_router(needs_routes.router)


from app.routes import verify as verify_routes

app.include_router(verify_routes.router)
from app.routes import board as board_routes

app.include_router(board_routes.router)
from app.routes import support as support_routes

app.include_router(support_routes.router)
from app.routes import analytics as analytics_routes

app.include_router(analytics_routes.router)
from app.routes import notifications as notifications_routes

app.include_router(notifications_routes.router)
from app.routes import account as account_routes

app.include_router(account_routes.router)
from app.routes import feedback as feedback_routes
app.include_router(feedback_routes.router)
from app.routes import profile as profile_routes
app.include_router(profile_routes.router)


# ---------------- friendly error pages for browsers ----------------
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.web import templates as _error_templates

_ERROR_PAGES = {
    401: ("Please sign in", "This page is only for signed-in people. Sign in, or create an account, and then try again.",
          [("Sign in", "/login"), ("Create an account", "/register"), ("Back to the board", "/board")]),
    403: ("This page is for a different kind of account", "You are signed in, but this page belongs to another role. Requesters, supporters and verifiers each have their own pages.",
          [("Go to my page", "/"), ("Back to the board", "/board")]),
    404: ("Page not found", "We could not find that page. It may not exist, or it may not be public.",
          [("Back to the board", "/board")]),
}
_FORM_EXPIRED = ("This form expired", "The page you submitted from is out of date. Go back, reload it and try again.",
                 [("Back to the board", "/board")])


@app.exception_handler(StarletteHTTPException)
async def friendly_errors(request: Request, exc: StarletteHTTPException):
    """Browsers get a readable page. Anything else (tests, scripts) still gets the same JSON and status code as before.
    The page is rendered without a CSRF cookie, so public pages keep setting no cookies."""
    if "text/html" in request.headers.get("accept", "") and exc.status_code in _ERROR_PAGES:
        heading, message, links = _FORM_EXPIRED if exc.detail == CSRF_DETAIL else _ERROR_PAGES[exc.status_code]
        return _error_templates.TemplateResponse(request, "error.html", {"heading": heading, "message": message, "links": links},
                                                 status_code=exc.status_code)
    return await http_exception_handler(request, exc)


_SERVER_ERROR = ("Something went wrong",
                 "Something went wrong on our side. If you were submitting a form, check the page before trying again, in case it went through.",
                 [("Back to the board", "/board"), ("Go to my page", "/")])


@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    """An unexpected crash. Browsers get a readable page, everything else the plain text it always got. Starlette sends
    this response and then re-raises the exception, so the traceback still reaches the server log."""
    if "text/html" in request.headers.get("accept", ""):
        try:
            return _error_templates.TemplateResponse(
                request, "error.html", {"heading": _SERVER_ERROR[0], "message": _SERVER_ERROR[1], "links": _SERVER_ERROR[2]},
                status_code=500)
        except Exception:
            pass
    return PlainTextResponse("Internal Server Error", status_code=500)
