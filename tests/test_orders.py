from sqlalchemy import select

from app.models import Cart, CouponUsage, Order, ProductVariant
from tests.conftest import CHECKOUT, add_to_cart


def test_checkout_requires_items(client):
    r = client.get("/checkout", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/cart"


def test_checkout_validates_fields(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    bad = dict(CHECKOUT, phone="12345", pincode="12", email="not-an-email")
    r = client.post("/checkout", data=bad)
    assert r.status_code == 422 and "Please correct the highlighted fields" in r.text
    assert db.scalar(select(Order)) is None


def test_order_matches_cart_exactly(client, db):
    v1, _ = add_to_cart(client, db, "Anaya Paisley Cotton Kurta", quantity=2, color="Teal")
    v2, _ = add_to_cart(client, db, "Stride Everyday Sneakers", quantity=1)
    stock_before = {v1.id: v1.stock, v2.id: v2.stock}
    client.post("/cart/coupon", data={"code": "WELCOME10"})
    r = client.post("/checkout", data=CHECKOUT)
    assert r.status_code == 200 and "is confirmed" in r.text
    db.expire_all()
    order = db.scalar(select(Order))
    assert order.coupon_code == "WELCOME10" and order.coupon_discount > 0
    assert order.total == order.subtotal - order.offer_discount - order.coupon_discount + order.shipping_fee
    by_variant = {i.variant_id: i for i in order.items}
    assert by_variant[v1.id].color == "Teal" and by_variant[v1.id].size == v1.size and by_variant[v1.id].quantity == 2
    assert "/0f766e/" in by_variant[v1.id].image_url
    assert by_variant[v2.id].quantity == 1
    assert db.get(ProductVariant, v1.id).stock == stock_before[v1.id] - 2
    assert db.get(ProductVariant, v2.id).stock == stock_before[v2.id] - 1
    assert db.scalar(select(CouponUsage)).discount_amount == order.coupon_discount
    assert db.scalar(select(Cart)).items == []


def test_order_total_equals_cart_total(client, db):
    from app.services import cart_service
    from app.services.promotion_service import PriceBook, active_promotions

    add_to_cart(client, db, "Everyday Crew Tee", quantity=3, min_stock=3)
    add_to_cart(client, db, "Saanvi Banarasi Silk Saree", quantity=1)
    client.post("/cart/coupon", data={"code": "STYLE20"})
    db.expire_all()
    expected = cart_service.compute_totals(db, db.scalar(select(Cart)), PriceBook(active_promotions(db)))
    client.post("/checkout", data=CHECKOUT)
    db.expire_all()
    order = db.scalar(select(Order))
    assert order.total == expected.total and order.offer_discount == expected.offer_discount and order.coupon_discount == expected.coupon_discount


def test_stock_shortage_blocks_order(client, db):
    v, _ = add_to_cart(client, db, "Arjun Oxford Shirt", quantity=2, min_stock=2)
    v = db.get(ProductVariant, v.id)
    v.stock = 1
    db.commit()
    r = client.post("/checkout", data=CHECKOUT)
    assert db.scalar(select(Order)) is None
    assert "attention" in r.text or "exceed" in r.text or "Only 1 left" in r.text


def test_confirmation_is_private_and_listed_for_user(client, db):
    client.post("/register", data={"name": "Meena Iyer", "email": "meena@example.com", "password": "Secret123"})
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    client.post("/checkout", data=dict(CHECKOUT, email="meena@example.com"))
    order = db.scalar(select(Order))
    assert order.user_id is not None
    assert order.number in client.get("/account/orders").text
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as stranger:
        assert stranger.get(f"/orders/{order.number}/confirmation").status_code == 404


def test_admin_cancel_restores_stock(client, db):
    from app.config import settings

    v, _ = add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    client.post("/checkout", data=CHECKOUT)
    db.expire_all()
    order = db.scalar(select(Order))
    after = db.get(ProductVariant, v.id).stock
    client.post("/login", data={"email": settings.admin_email, "password": settings.admin_password})
    client.post(f"/admin/orders/{order.id}/status", data={"status": "cancelled"})
    db.expire_all()
    assert db.get(ProductVariant, v.id).stock == after + 1
    assert db.get(Order, order.id).status == "cancelled"
