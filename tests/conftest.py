import os
import warnings

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import app.models
from app import main as main_module
from app import seed
from app.config import normalize_db_url, settings
from app.database import Base, build_engine, get_db
from app.main import app
from app.models import Product, ProductVariant

warnings.filterwarnings("ignore", message=".*Decimal objects natively.*")

TEST_URL = normalize_db_url(os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_loomora.db"))


@pytest.fixture()
def session_factory():
    engine = build_engine(TEST_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        cats = seed.seed_categories(db)
        seed.seed_products(db, cats)
        seed.seed_offers(db, cats)
        seed.seed_admin(db)
        db.commit()
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()
    if TEST_URL.startswith("sqlite:///./") and os.path.exists(TEST_URL[len("sqlite:///./"):]):
        os.remove(TEST_URL[len("sqlite:///./"):])


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def client(session_factory, monkeypatch):
    def override(request: Request):
        session = session_factory()
        request.state.db = session
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override
    monkeypatch.setattr(main_module, "SessionLocal", session_factory)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def variant_for(db, name: str, size: str | None = None, color: str | None = None, min_stock: int = 1) -> ProductVariant:
    product = db.scalar(select(Product).where(Product.name == name))
    for v in product.variants:
        if (size is None or v.size == size) and (color is None or v.color == color) and v.stock >= min_stock:
            return v
    v = product.variants[0]
    v.stock = max(v.stock, min_stock, 20)
    db.commit()
    return v


def add_to_cart(client, db, name: str, quantity: int = 1, min_stock: int | None = None, **kw):
    v = variant_for(db, name, min_stock=min_stock or quantity, **kw)
    if v.stock < quantity:
        v.stock = quantity + 5
        db.commit()
    response = client.post("/cart/add", data={"product_id": v.product_id, "size": v.size, "color": v.color, "quantity": quantity})
    return v, response


CHECKOUT = {
    "full_name": "Asha Rao", "email": "asha@example.com", "phone": "9876543210", "address_line": "12 MG Road, Indiranagar",
    "city": "Bengaluru", "state": "Karnataka", "pincode": "560038", "payment_method": "cod",
}


@pytest.fixture()
def zlens_on(monkeypatch):
    monkeypatch.setattr(settings, "zlens_script_url", "https://zlens.example.com/z.js")
    monkeypatch.setattr(settings, "zlens_site_id", "fashion-site-123")
