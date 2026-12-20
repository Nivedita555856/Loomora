from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from app.models import Cart, Coupon, Product
from app.models.base import utcnow
from app.services import cart_service, coupon_service
from app.services.promotion_service import PriceBook, active_promotions
from tests.conftest import CHECKOUT, add_to_cart


def totals(db):
    db.expire_all()
    cart = db.scalar(select(Cart))
    return cart_service.compute_totals(db, cart, PriceBook(active_promotions(db)))


def apply(client, code):
    return client.post("/cart/coupon", data={"code": code, "target": "cart"}, headers={"HX-Request": "true"})


def test_welcome10_applies_ten_percent(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=2, min_stock=2)
    r = apply(client, "welcome10")
    assert "WELCOME10 applied" in r.headers["HX-Trigger"]
    t = totals(db)
    expected = (t.subtotal - t.offer_discount) * Decimal("0.10")
    assert t.coupon_discount == expected.quantize(Decimal("0.01"))
    assert t.total == t.subtotal - t.offer_discount - t.coupon_discount + t.shipping


def test_style20_requires_minimum_cart_value(client, db):
    add_to_cart(client, db, "Street Cotton Cap", quantity=1)
    r = apply(client, "STYLE20")
    assert "more to use STYLE20" in r.headers["HX-Trigger"]
    assert db.scalar(select(Cart)).coupon_code is None
    add_to_cart(client, db, "Vihaan Jacquard Sherwani", quantity=1)
    apply(client, "STYLE20")
    t = totals(db)
    assert t.coupon.ok and t.coupon_discount == ((t.subtotal - t.offer_discount) * Decimal("0.20")).quantize(Decimal("0.01"))


def test_ethnic15_only_discounts_ethnic_items(client, db):
    add_to_cart(client, db, "Everyday Crew Tee", quantity=1)
    r = apply(client, "ETHNIC15")
    assert "Ethnic Wear items only" in r.headers["HX-Trigger"]
    add_to_cart(client, db, "Aarav Cotton Kurta", quantity=1)
    apply(client, "ETHNIC15")
    t = totals(db)
    ethnic = [ln for ln in t.lines if ln.product.name == "Aarav Cotton Kurta"][0]
    assert t.coupon_discount == (ethnic.line_total * Decimal("0.15")).quantize(Decimal("0.01"))


def test_festive25_only_selected_products(client, db):
    add_to_cart(client, db, "Zari Potli Bag", quantity=1)
    add_to_cart(client, db, "Meridian Leather Watch", quantity=1)
    apply(client, "FESTIVE25")
    t = totals(db)
    potli = [ln for ln in t.lines if ln.product.name == "Zari Potli Bag"][0]
    assert t.coupon_discount == (potli.line_total * Decimal("0.25")).quantize(Decimal("0.01"))


def test_expired_and_invalid_coupons_fail(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    assert "expired" in apply(client, "MONSOON30").headers["HX-Trigger"]
    assert "not valid" in apply(client, "NOPE99").headers["HX-Trigger"]
    coupon = db.scalar(select(Coupon).where(Coupon.code == "STYLE20"))
    coupon.is_active = False
    db.commit()
    assert "not valid" in apply(client, "STYLE20").headers["HX-Trigger"]
    assert db.scalar(select(Cart)).coupon_code is None


def test_not_started_and_usage_limit(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    coupon = db.scalar(select(Coupon).where(Coupon.code == "WELCOME10"))
    coupon.valid_from = utcnow() + timedelta(days=1)
    db.commit()
    assert "not active yet" in apply(client, "WELCOME10").headers["HX-Trigger"]
    coupon.valid_from = utcnow() - timedelta(days=1)
    coupon.usage_limit, coupon.times_used = 5, 5
    db.commit()
    assert "usage limit" in apply(client, "WELCOME10").headers["HX-Trigger"]


def test_welcome10_rejected_after_first_order(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    client.post("/checkout", data=CHECKOUT)
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    apply(client, "WELCOME10")
    r = client.post("/checkout", data=CHECKOUT)
    assert "WELCOME10 was removed" in r.text


def test_coupon_removal(client, db):
    add_to_cart(client, db, "Arjun Oxford Shirt", quantity=1)
    apply(client, "WELCOME10")
    r = client.post("/cart/coupon/remove", data={"target": "cart"}, headers={"HX-Request": "true"})
    assert "coupon_removed" in r.headers["HX-Trigger"]
    assert db.scalar(select(Cart)).coupon_code is None


def test_flat_coupon_with_cap_is_never_above_base(db):
    class Line:
        def __init__(self, product, total):
            self.product, self.line_total = product, Decimal(total)

    coupon = Coupon(code="FLAT500", title="Flat", discount_type="flat", discount_value=Decimal(500), min_cart_value=Decimal(0),
                    valid_from=utcnow() - timedelta(days=1), valid_until=utcnow() + timedelta(days=1), is_active=True)
    db.add(coupon)
    db.commit()
    p = db.scalar(select(Product))
    result = coupon_service.evaluate(db, "FLAT500", [Line(p, 300)])
    assert result.ok and result.discount == Decimal("300.00")


def test_buy_2_get_1_makes_cheapest_unit_free(client, db):
    add_to_cart(client, db, "Graphic Polka Tee", quantity=2, min_stock=2)
    add_to_cart(client, db, "Coast Square Sunglasses", quantity=1)
    t = totals(db)
    cheapest = min(ln.unit_price for ln in t.lines)
    assert t.offer_discount == cheapest
    assert t.total == t.subtotal - t.offer_discount + t.shipping
