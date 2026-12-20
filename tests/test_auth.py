from sqlalchemy import select

from app.config import settings
from app.models import User


def register(client, email="neha@example.com", password="Secret123", name="Neha Sharma"):
    return client.post("/register", data={"name": name, "email": email, "password": password, "next": "/account"})


def test_register_creates_user_with_hashed_password(client, db):
    r = register(client)
    assert r.status_code == 200 and "Hello, Neha" in r.text
    user = db.scalar(select(User).where(User.email == "neha@example.com"))
    assert user is not None and user.password_hash != "Secret123" and user.password_hash.startswith("$pbkdf2-sha256$")


def test_register_rejects_duplicate_and_weak_password(client):
    register(client)
    client.post("/logout")
    r = register(client)
    assert r.status_code == 400 and "already exists" in r.text
    r = register(client, email="new@example.com", password="short")
    assert r.status_code == 400


def test_login_logout_and_wrong_password(client):
    register(client)
    client.post("/logout")
    r = client.post("/login", data={"email": "neha@example.com", "password": "wrong-pass"})
    assert r.status_code == 400 and "Incorrect email or password" in r.text
    r = client.post("/login", data={"email": "NEHA@example.com", "password": "Secret123", "next": "/account"})
    assert r.status_code == 200 and "Hello, Neha" in r.text
    client.post("/logout")
    r = client.get("/account", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_open_redirect_is_blocked(client):
    register(client)
    client.post("/logout")
    r = client.post("/login", data={"email": "neha@example.com", "password": "Secret123", "next": "https://evil.example.com"}, follow_redirects=False)
    assert r.headers["location"] == "/account"


def test_admin_is_protected(client):
    r = client.get("/admin", follow_redirects=False)
    assert r.status_code == 303
    register(client)
    assert client.get("/admin").status_code == 403
    client.post("/logout")
    client.post("/login", data={"email": settings.admin_email, "password": settings.admin_password})
    r = client.get("/admin")
    assert r.status_code == 200 and "Dashboard" in r.text
