from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.forms import LoginForm, RegisterForm, parse_form
from app.services import auth_service
from app.services.auth_service import AuthError
from app.utils.security import current_user
from app.utils.web import flash, redirect, render, track

router = APIRouter(dependencies=[Depends(current_user)])


def safe_next(value: str | None) -> str:
    if not value:
        return "/account"
    parsed = urlparse(value)
    if parsed.scheme or parsed.netloc or not value.startswith("/") or value.startswith("//"):
        return "/account"
    return value


@router.get("/login")
def login_page(request: Request):
    if request.state.user:
        return redirect(request, "/account")
    return render(request, "account/login.html", {"values": {}, "errors": {}, "next": safe_next(request.query_params.get("next"))})


@router.post("/login")
async def login(request: Request, db: Session = Depends(get_db)):
    data = dict(await request.form())
    next_url = safe_next(data.get("next"))
    form, errors = parse_form(LoginForm, data)
    if not errors:
        try:
            user = auth_service.authenticate(db, form.email, form.password)
            auth_service.login(db, request, user)
            track(request, "login_completed")
            flash(request, f"Welcome back, {user.name.split()[0]}!")
            return redirect(request, "/admin" if user.is_admin and next_url == "/account" else next_url)
        except AuthError as exc:
            errors = {"form": str(exc)}
    return render(request, "account/login.html", {"values": {"email": data.get("email", "")}, "errors": errors, "next": next_url}, status_code=400)


@router.get("/register")
def register_page(request: Request):
    if request.state.user:
        return redirect(request, "/account")
    return render(request, "account/register.html", {"values": {}, "errors": {}, "next": safe_next(request.query_params.get("next"))})


@router.post("/register")
async def register(request: Request, db: Session = Depends(get_db)):
    data = dict(await request.form())
    next_url = safe_next(data.get("next"))
    form, errors = parse_form(RegisterForm, data)
    if not errors:
        try:
            user = auth_service.register(db, form.name, form.email, form.password, form.phone)
            auth_service.login(db, request, user)
            track(request, "signup_completed")
            flash(request, f"Welcome to Loomora, {user.name.split()[0]}! Use WELCOME10 on your first order.")
            return redirect(request, next_url)
        except AuthError as exc:
            errors = {"email": str(exc)}
    values = {k: v for k, v in data.items() if k != "password"}
    return render(request, "account/register.html", {"values": values, "errors": errors, "next": next_url}, status_code=400)


@router.post("/logout")
def logout(request: Request):
    auth_service.logout(request)
    flash(request, "You have been signed out.")
    return redirect(request, "/")
