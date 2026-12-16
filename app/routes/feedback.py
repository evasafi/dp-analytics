"""Suggestions: anyone can send one, only the admin reads them.

A suggestion stores its text, the kind of account it came from (or visitor) and the time. It is never linked to a person."""
import re
import threading
import time
from collections import deque

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import text

from app.auth import current_user, require_role
from app.db import engine
from app.web import check_csrf, client_ip, render

router = APIRouter()
MIN_LEN, MAX_LEN = 5, 2000
LIMIT, WINDOW = 5, 3600  # at most 5 suggestions per address per hour
_SENT = {}
_LOCK = threading.Lock()
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _allowed(ip: str) -> bool:
    now = time.monotonic()
    with _LOCK:
        if len(_SENT) > 10000:
            _SENT.clear()
        q = _SENT.setdefault(ip, deque())
        while q and now - q[0] > WINDOW:
            q.popleft()
        if len(q) >= LIMIT:
            return False
        q.append(now)
        return True


def _who(request: Request):
    try:
        return current_user(request)
    except HTTPException:
        return None


@router.get("/suggest")
def suggest_form(request: Request):
    me = _who(request)
    return render(request, "suggest.html", user=me, viewer=me, sent=bool(request.query_params.get("sent")), message="", error=None)


@router.post("/suggest")
def suggest_send(request: Request, message: str = Form(""), csrf: str = Form(...)):
    check_csrf(request, csrf)
    me = _who(request)
    msg = _CONTROL.sub("", message.replace("\r\n", "\n").replace("\r", "\n")).strip()

    def again(code, error):
        return render(request, "suggest.html", status_code=code, user=me, viewer=me, sent=False, message=msg, error=error)

    if len(msg) < MIN_LEN:
        return again(400, f"Please write at least {MIN_LEN} characters.")
    if len(msg) > MAX_LEN:
        return again(400, f"Please keep it to {MAX_LEN} characters or fewer.")
    if not _allowed(client_ip(request)):
        return again(429, "You have sent several suggestions in the last hour. Please try again later.")
    with engine.begin() as c:
        c.execute(text("INSERT INTO feedback (message, sender) VALUES (:m, :s)"), {"m": msg, "s": me.role if me else "visitor"})
    return RedirectResponse("/suggest?sent=1", status_code=303)


@router.get("/admin/suggestions")
def suggestions_list(request: Request, user=Depends(require_role("admin"))):
    with engine.connect() as c:
        rows = c.execute(text("SELECT id, message, sender, created_at, read_at FROM feedback ORDER BY id DESC LIMIT 200")).all()
        unread = c.execute(text("SELECT count(*) FROM feedback WHERE read_at IS NULL")).scalar_one()
    shown = [{"id": r.id, "message": r.message, "sender": r.sender, "created": r.created_at.strftime("%Y-%m-%d %H:%M"),
              "read": r.read_at is not None} for r in rows]
    return render(request, "admin_suggestions.html", user=user, viewer=user, rows=shown, unread=unread)


@router.post("/admin/suggestions/{sid}/read")
def suggestion_read(request: Request, sid: int, csrf: str = Form(...), user=Depends(require_role("admin"))):
    check_csrf(request, csrf)
    with engine.begin() as c:
        c.execute(text("UPDATE feedback SET read_at = now() WHERE id = :i AND read_at IS NULL"), {"i": sid})
    return RedirectResponse("/admin/suggestions", status_code=303)