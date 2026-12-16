from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import text

from app.auth import current_user
from app.avatar import svg_for
from app.db import engine
from app.web import check_csrf, render

router = APIRouter()

OK = {"name": "Your display name was saved.", "avatar": "Your picture was shuffled."}


def _page(request, user, status=200, error=None, ok=None, typed=None):
    return render(request, "profile.html", status_code=status, user=user, error=error, ok=ok, typed=typed)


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
