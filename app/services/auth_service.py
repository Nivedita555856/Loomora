from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User
from app.services.cart_service import merge_on_login
from app.utils.security import hash_password, verify_password


class AuthError(Exception):
    pass


def register(db: Session, name: str, email: str, password: str, phone: str | None = None) -> User:
    email = email.strip().lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise AuthError("An account with this email already exists. Please sign in.")
    user = User(name=name.strip(), email=email, phone=phone or None, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise AuthError("Incorrect email or password.")
    return user


def login(db: Session, request: Request, user: User) -> None:
    merge_on_login(db, request, user)
    request.session["uid"] = user.id


def logout(request: Request) -> None:
    request.session.pop("uid", None)
    request.session.pop("sk", None)
