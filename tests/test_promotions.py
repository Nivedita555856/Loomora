from datetime import timedelta

from sqlalchemy import select

from app.models import Order, Product, Promotion, PromotionalBanner
from app.models.base import utcnow
from app.services.promotion_service import PriceBook, active_promotions
from tests.conftest import CHECKOUT, add_to_cart


def test_homepage_renders_banners_from_database(client, db):
    r = client.get("/")
    for banner in db.scalars(select(PromotionalBanner).where(PromotionalBanner.placement.in_(["hero", "strip", "seasonal"]))):
        assert f'href="/promo/{banner.id}"' in r.text
        assert banner.title in r.text
    db.expire_all()
    assert all(b.impressions >= 1 for b in db.scalars(select(PromotionalBanner).where(PromotionalBanner.placement == "hero")))


def test_banner_click_navigates_to_target_and_counts(client, db):
    banner = db.scalar(select(PromotionalBanner).where(PromotionalBanner.campaign == "festive_sale"))
    r = client.get(f"/promo/{banner.id}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/deals/festive-sale"
    db.expire_all()
    assert db.get(PromotionalBanner, banner.id).clicks == 1
    page = client.get("/deals/festive-sale")
    assert page.status_code == 200 and "Festive Sale" in page.text


def test_category_and_link_targets(client, db):
    banner = db.scalar(select(PromotionalBanner).where(PromotionalBanner.campaign == "new_customer"))
    assert client.get(f"/promo/{banner.id}", follow_redirects=False).headers["location"] == "/offers"


def test_banner_campaign_is_attributed_to_order(client, db):
    banner = db.scalar(select(PromotionalBanner).where(PromotionalBanner.campaign == "summer_collection"))
    client.get(f"/promo/{banner.id}")
    add_to_cart(client, db, "Zoya Polka Sundress", quantity=1)
    client.post("/checkout", data=CHECKOUT)
    order = db.scalar(select(Order))
    assert order.campaign == "summer_collection" and order.banner_id == banner.id


def test_inactive_or_expired_banners_are_hidden(client, db):
    banner = db.scalar(select(PromotionalBanner).where(PromotionalBanner.campaign == "winter_layers"))
    banner.is_active = False
    other = db.scalar(select(PromotionalBanner).where(PromotionalBanner.campaign == "wedding_edit"))
    other.ends_at = utcnow() - timedelta(minutes=1)
    db.commit()
    r = client.get("/")
    assert f'href="/promo/{banner.id}"' not in r.text and f'href="/promo/{other.id}"' not in r.text


def test_percent_off_promotion_changes_price(db):
    book = PriceBook(active_promotions(db))
    dress = db.scalar(select(Product).where(Product.name == "Mira Wrap Midi Dress"))
    info = book.of(dress)
    assert info.deal is not None and info.deal.slug == "lightning-deals"
    assert info.price == round(dress.price * 80 / 100)


def test_ended_promotion_page(client, db):
    promo = db.scalar(select(Promotion).where(Promotion.slug == "weekend-deals"))
    promo.ends_at = utcnow() - timedelta(minutes=1)
    db.commit()
    r = client.get("/deals/weekend-deals")
    assert r.status_code == 410 and "has ended" in r.text


def test_collection_only_lists_matching_products(client, db):
    r = client.get("/deals/wedding-edit")
    wedding = [p.name for p in db.scalars(select(Product)) if "wedding" in p.tag_list]
    assert wedding and all(name in r.text for name in wedding)
    assert "Breton Stripe Tee" not in r.text
