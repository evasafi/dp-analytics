from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import text

from app.auth import COOKIE, MAX_AGE, current_user, hash_password, make_session, verify_password
from app.avatar import svg_for
from app.db import engine
from app.ratelimit import is_locked, record_failure
from app.web import check_csrf, client_ip, render

router = APIRouter()

OK = {"name": "Your display name was saved.", "avatar": "Your picture was shuffled.",
      "password": "Your password was changed. Other devices were signed out.",
      "email": "Your email address was saved."}


def _email_of(uid):
    with engine.connect() as c:
        return c.execute(text("SELECT email FROM users WHERE id = :i"), {"i": uid}).scalar()


def _page(request, user, status=200, error=None, ok=None, typed=None):
    return render(request, "profile.html", status_code=status, user=user, error=error, ok=ok, typed=typed,
                  email=_email_of(user.id))


@router.get("/profile")
def profile(request: Request, ok: str = "", user=Depends(current_user)):
    return _page(request, user, ok=OK.get(ok))


@router.get("/avatar/me.svg")
def my_avatar(user=Depends(current_user)):
    # Only ever the signed-in person's own picture; there is no route for anyone else's.
    return Response(svg_for(user.avatar_seed), media_type="image/svg+xml",
                    headers={"Cache-Control": "private, no-cache", "X-Content-Type-Options": "nosniff"})


@router.post("/profile/name")
def set_name(request: Request, csrf: str = Form(""), display_name: str = Form(""), user=Depends(current_user)):
    check_csrf(request, csrf)
    name = display_name.strip()
    if len(name) > 40:
        return _page(request, user, 400, error="Please keep the name to 40 characters or fewer.", typed=display_name)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        return _page(request, user, 400, error="The name contains characters that are not allowed.", typed=display_name)
    with engine.begin() as c:
        done = c.execute(text("SELECT set_display_name(:u, :n)"), {"u": user.id, "n": name}).scalar()
    if not done:
        return _page(request, user, 400, error="The name could not be saved.", typed=display_name)
    return RedirectResponse("/profile?ok=name", status_code=303)


@router.post("/profile/avatar")
def shuffle_avatar(request: Request, csrf: str = Form(""), user=Depends(current_user)):
    check_csrf(request, csrf)
    with engine.begin() as c:
        c.execute(text("SELECT reroll_avatar(:u)"), {"u": user.id})
    return RedirectResponse("/profile?ok=avatar", status_code=303)

def _pw_page(request, user, status=200, error=None):
    return render(request, "password.html", status_code=status, user=user, error=error)


@router.get("/profile/password")
def password_page(request: Request, user=Depends(current_user)):
    return _pw_page(request, user)


@router.post("/profile/password")
def password_submit(request: Request, current: str = Form(""), new: str = Form(""), again: str = Form(""),
                    csrf: str = Form(""), user=Depends(current_user)):
    check_csrf(request, csrf)
    ip = client_ip(request)
    if is_locked(user.username, ip):
        return _pw_page(request, user, 429, "Too many wrong passwords. Try again in a few minutes. Your password was not changed.")
    with engine.connect() as c:
        stored = c.execute(text("SELECT password_hash FROM users WHERE id = :i"), {"i": user.id}).scalar_one()
    if not verify_password(stored, current):
        record_failure(user.username, ip)
        return _pw_page(request, user, 400, "That is not your current password. Your password was not changed.")
    if new != again:
        return _pw_page(request, user, 400, "The two new passwords do not match. Your password was not changed.")
    if not 12 <= len(new) <= 200:
        return _pw_page(request, user, 400, "The new password must be 12 to 200 characters. Your password was not changed.")
    if new == current:
        return _pw_page(request, user, 400, "Choose a password different from the current one. Your password was not changed.")
    with engine.begin() as c:
        done = c.execute(text("SELECT change_password(:u, :h)"), {"u": user.id, "h": hash_password(new)}).scalar_one()
    if not done:
        return _pw_page(request, user, 409, "Your password could not be changed.")
    # Other devices hold older cookies and are now rejected; this device gets a fresh one.
    resp = RedirectResponse("/profile?ok=password", status_code=303)
    resp.set_cookie(COOKIE, make_session(user.id), max_age=MAX_AGE, httponly=True, samesite="strict")
    return resp

def _email_page(request, user, status=200, error=None, typed=None):
    return render(request, "email.html", status_code=status, user=user, error=error,
                  email=_email_of(user.id), typed=typed)


@router.get("/profile/email")
def email_page(request: Request, user=Depends(current_user)):
    return _email_page(request, user)


@router.post("/profile/email")
def email_submit(request: Request, password: str = Form(""), email: str = Form(""), csrf: str = Form(""),
                 user=Depends(current_user)):
    check_csrf(request, csrf)
    ip = client_ip(request)
    if is_locked(user.username, ip):
        return _email_page(request, user, 429, "Too many wrong passwords. Try again in a few minutes. Nothing was changed.", email)
    with engine.connect() as c:
        stored = c.execute(text("SELECT password_hash FROM users WHERE id = :i"), {"i": user.id}).scalar_one()
    if not verify_password(stored, password):
        record_failure(user.username, ip)
        return _email_page(request, user, 400, "That is not your current password. Nothing was changed.", email)
    with engine.begin() as c:
        done = c.execute(text("SELECT set_email(:u, :m)"), {"u": user.id, "m": email}).scalar_one()
    if not done:
        return _email_page(request, user, 400, "That does not look like an email address. Nothing was changed.", email)
    return RedirectResponse("/profile?ok=email", status_code=303)
