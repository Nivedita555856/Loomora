import uuid

from fastapi import Depends, HTTPException, Request
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(password, hashed)
    except (ValueError, TypeError):
        return False


def session_key(request: Request) -> str:
    key = request.session.get("sk")
    if not key:
        key = uuid.uuid4().hex
        request.session["sk"] = key
    return key


def current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    user = None
    user_id = request.session.get("uid")
    if user_id:
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            request.session.pop("uid", None)
            user = None
    request.state.user = user
    return user


class LoginRequired(Exception):
    def __init__(self, next_url: str):
        self.next_url = next_url


def require_user(request: Request, user: User | None = Depends(current_user)) -> User:
    if user is None:
        raise LoginRequired(request.url.path)
    return user


def require_admin(request: Request, user: User | None = Depends(current_user)) -> User:
    if user is None:
        raise LoginRequired(request.url.path)
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access only")
    return user
