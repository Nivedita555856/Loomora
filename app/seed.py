import random
import sys
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import (
    Category, Coupon, Product, ProductImage, ProductReview, ProductVariant, Promotion, PromotionalBanner, User,
)
from app.models.base import utcnow
from app.seed_data import C, CATEGORIES, FESTIVE25_PRODUCTS, LIGHTNING_PRODUCTS, PRODUCTS, REVIEW_TEXT, REVIEWERS, SIZES
from app.services.art_service import art_url
from app.services.product_service import slugify
from app.utils.security import hash_password

PROMOTIONS = [
    dict(slug="festive-sale", name="Festive Sale", headline="Up to 50% OFF", description="Handpicked festive styles at their best prices.", offer_type="collection", tag="festive", min_discount=40, days=45),
    dict(slug="ethnic-collection", name="Ethnic Collection", headline="Extra 15% OFF with ETHNIC15", description="Kurtas, sarees, lehengas and more.", offer_type="collection", category="ethnic-wear", coupon_code="ETHNIC15", days=60),
    dict(slug="summer-collection", name="Summer Collection", headline="Starting at ₹499", description="Light fabrics and bright colours for warm days.", offer_type="collection", tag="summer", days=60),
    dict(slug="weekend-deals", name="Weekend Deals", headline="Extra 10% OFF, this weekend only", description="Extra savings on weekend favourites.", offer_type="percent_off", discount_percent=10, tag="weekend", countdown=True, days=5),
    dict(slug="lightning-deals", name="Lightning Deals", headline="Extra 20% OFF for a few hours", description="Limited-time prices on bestsellers.", offer_type="percent_off", discount_percent=20, products=LIGHTNING_PRODUCTS, countdown=True, days=2),
    dict(slug="buy-2-get-1", name="Buy 2 Get 1 Free", headline="Buy 2 Get 1 FREE on casual wear", description="Add any 3 casual-wear items. The lowest-priced one is free.", offer_type="bogo", category="casual-wear", days=30),
    dict(slug="wedding-edit", name="The Wedding Edit", headline="Celebration-ready looks", description="Lehengas, sherwanis, juttis and jewellery.", offer_type="collection", tag="wedding", days=90),
    dict(slug="winter-layers", name="Winter Layers", headline="Jackets and hoodies", description="Warm layers for cooler days.", offer_type="collection", tag="winter", days=90),
]

BANNERS = [
    dict(campaign="festive_sale", placement="hero", eyebrow="Festive Sale", title="Up to 50% OFF", subtitle="Festive styles for women, men and kids.", cta_label="Shop the sale", promotion="festive-sale", bg="#fbeee6", accent="#b4235a", art="lehenga:b4235a,kurta:d97706,sherwani:f5f0e6", position=1),
    dict(campaign="ethnic_collection", placement="hero", eyebrow="Ethnic Collection", title="Extra 15% OFF", subtitle="Use code ETHNIC15 on kurtas, sarees and more.", cta_label="Explore ethnic", promotion="ethnic-collection", bg="#eef5f1", accent="#0f766e", art="saree:0f766e,kurta:b4235a,juttis:c99a2e", position=2),
    dict(campaign="summer_collection", placement="hero", eyebrow="Summer Collection", title="Starting at ₹499", subtitle="Light layers in bright colours.", cta_label="Shop summer", promotion="summer-collection", bg="#fff7e0", accent="#c2410c", art="dress:f97362,tshirt:7fb3d5,sunglasses:111827", position=3),
    dict(campaign="weekend_deals", placement="strip", eyebrow="Limited time", title="Weekend Deals", subtitle="Extra 10% off weekend favourites.", cta_label="Grab deals", promotion="weekend-deals", bg="#111827", accent="#facc15", text="#ffffff", art="hoodie:6b7280", position=1),
    dict(campaign="buy2get1_casual", placement="strip", eyebrow="Mix and match", title="Buy 2 Get 1 Free", subtitle="On all casual wear.", cta_label="Shop casual", promotion="buy-2-get-1", bg="#e9f3ec", accent="#15803d", art="tshirt:15803d", position=2),
    dict(campaign="new_customer", placement="strip", eyebrow="New here?", title="10% OFF your first order", subtitle="Use code WELCOME10 at checkout.", cta_label="View offers", link="/offers", bg="#f3eefe", accent="#6d28d9", art="handbag:a16207", position=3),
    dict(campaign="wedding_edit", placement="seasonal", eyebrow="Season edit", title="The Wedding Edit", subtitle="Celebration-ready lehengas, sherwanis and juttis.", cta_label="Shop the edit", promotion="wedding-edit", bg="#7f1d1d", accent="#facc15", text="#ffffff", art="lehenga:c99a2e,sherwani:f5f0e6", position=1),
    dict(campaign="winter_layers", placement="seasonal", eyebrow="Season edit", title="Winter Layers", subtitle="Jackets and hoodies to layer up in.", cta_label="Shop layers", promotion="winter-layers", bg="#1e293b", accent="#7fb3d5", text="#ffffff", art="jacket:4d5d2a,hoodie:b45309", position=2),
    dict(campaign="ethnic_category", placement="category", eyebrow="Ethnic Collection", title="Extra 15% OFF with ETHNIC15", subtitle="Applies to every item in Ethnic Wear.", cta_label="See offer", promotion="ethnic-collection", bg="#eef5f1", accent="#0f766e", art="kurta:0f766e", position=1),
    dict(campaign="casual_bogo_category", placement="category", eyebrow="Mix and match", title="Buy 2 Get 1 Free", subtitle="Add any 3 casual-wear items. The lowest-priced one is free.", cta_label="How it works", promotion="buy-2-get-1", bg="#e9f3ec", accent="#15803d", art="tshirt:15803d", position=1),
]

COUPONS = [
    dict(code="WELCOME10", title="New customer offer", description="10% off your first order.", discount_type="percent", value=10, first_order_only=True),
    dict(code="STYLE20", title="Style upgrade", description="20% off on orders of ₹1,999 or more.", discount_type="percent", value=20, min_cart_value=1999),
    dict(code="ETHNIC15", title="Ethnic collection", description="15% off on all Ethnic Wear.", discount_type="percent", value=15, category="ethnic-wear"),
    dict(code="FESTIVE25", title="Festive picks", description="25% off on selected festive products.", discount_type="percent", value=25, products=FESTIVE25_PRODUCTS),
]


def seed_categories(db: Session) -> dict[str, Category]:
    cats = {c.slug: c for c in db.scalars(select(Category))}
    for name, slug, kind, tagline, art, color, position in CATEGORIES:
        if slug not in cats:
            cats[slug] = Category(name=name, slug=slug, kind=kind, tagline=tagline, art=art, art_color=color, position=position)
            db.add(cats[slug])
    db.flush()
    return cats


def seed_products(db: Session, cats: dict[str, Category]) -> None:
    if db.scalar(select(func.count(Product.id))):
        return
    rng = random.Random(7)
    now = utcnow()
    for index, row in enumerate(PRODUCTS):
        name, dept, style, garment, pattern, material, mrp, price, colors, size_key, tags, is_new, trending, description = row
        slug = slugify(name)
        product = Product(
            name=name, slug=slug, brand="Loomora", description=description, category_id=cats[dept].id, style_id=cats[style].id,
            garment=garment, pattern=pattern, material=material, tags=tags, mrp=Decimal(mrp), price=Decimal(price),
            is_new=is_new, is_trending=trending, view_count=rng.randint(40, 900), sold_count=rng.randint(5, 240),
            created_at=now - timedelta(days=(len(PRODUCTS) - index) * 2 if not is_new else rng.randint(0, 6)),
        )
        db.add(product)
        position = 0
        for color in colors:
            hex_color = C[color]
            for view in (1, 2, 3):
                alt = f"{name} in {color}" + {1: "", 2: ", close-up", 3: ", alternate view"}[view]
                product.images.append(ProductImage(url=art_url(garment, pattern, hex_color, view), alt=alt, color=color, position=position))
                position += 1
            for size in SIZES[size_key]:
                sku = f"LM-{index + 1:03d}-{color[:3].upper()}-{size.replace('-', '')}"
                stock = rng.choice([4, 9, 15, 25, 40, 60]) if size not in ("XS", "XXL", "UK4", "UK11") else rng.choice([0, 3, 12])
                product.variants.append(ProductVariant(size=size, color=color, color_hex=hex_color, sku=sku, stock=stock))
        if all(v.stock == 0 for v in product.variants):
            product.variants[0].stock = 10
        for r in range(rng.randint(1, 4)):
            rating, title, body = rng.choice(REVIEW_TEXT)
            product.reviews.append(ProductReview(author_name=rng.choice(REVIEWERS), rating=rating, title=title, body=body, created_at=now - timedelta(days=rng.randint(1, 60))))
        ratings = [rv.rating for rv in product.reviews]
        product.rating_avg = Decimal(str(round(sum(ratings) / len(ratings), 2)))
        product.rating_count = len(ratings)
    db.flush()


def product_ids(db: Session, names: list[str]) -> list[Product]:
    return list(db.scalars(select(Product).where(Product.name.in_(names))))


def seed_offers(db: Session, cats: dict[str, Category], refresh: bool = False) -> None:
    now = utcnow()
    promos = {p.slug: p for p in db.scalars(select(Promotion))}
    for spec in PROMOTIONS:
        promo = promos.get(spec["slug"])
        if promo is None:
            promo = Promotion(slug=spec["slug"])
            db.add(promo)
            promos[spec["slug"]] = promo
        elif not refresh:
            continue
        promo.name, promo.headline, promo.description = spec["name"], spec["headline"], spec["description"]
        promo.offer_type = spec["offer_type"]
        promo.discount_percent = spec.get("discount_percent")
        promo.category_id = cats[spec["category"]].id if spec.get("category") else None
        promo.tag = spec.get("tag")
        promo.min_discount = spec.get("min_discount")
        promo.coupon_code = spec.get("coupon_code")
        promo.show_countdown = spec.get("countdown", False)
        promo.starts_at = now - timedelta(hours=1)
        promo.ends_at = now + timedelta(days=spec["days"])
        promo.is_active = True
        if spec.get("products"):
            promo.products = product_ids(db, spec["products"])
    db.flush()
    banners = {b.campaign: b for b in db.scalars(select(PromotionalBanner))}
    for spec in BANNERS:
        banner = banners.get(spec["campaign"])
        if banner is None:
            banner = PromotionalBanner(campaign=spec["campaign"])
            db.add(banner)
        elif not refresh:
            continue
        banner.placement, banner.eyebrow, banner.title = spec["placement"], spec["eyebrow"], spec["title"]
        banner.subtitle, banner.cta_label = spec["subtitle"], spec["cta_label"]
        banner.promotion_id = promos[spec["promotion"]].id if spec.get("promotion") else None
        banner.link_url = spec.get("link")
        banner.bg_color, banner.accent_color, banner.text_color = spec["bg"], spec["accent"], spec.get("text", "#111111")
        banner.art, banner.position = spec["art"], spec["position"]
        banner.starts_at = now - timedelta(hours=1)
        banner.ends_at = promos[spec["promotion"]].ends_at if spec.get("promotion") else now + timedelta(days=90)
        banner.is_active = True
    coupons = {c.code: c for c in db.scalars(select(Coupon))}
    for spec in COUPONS:
        coupon = coupons.get(spec["code"])
        if coupon is None:
            coupon = Coupon(code=spec["code"])
            db.add(coupon)
        elif not refresh:
            continue
        coupon.title, coupon.description = spec["title"], spec["description"]
        coupon.discount_type, coupon.discount_value = spec["discount_type"], Decimal(spec["value"])
        coupon.min_cart_value = Decimal(spec.get("min_cart_value", 0))
        coupon.first_order_only = spec.get("first_order_only", False)
        coupon.category_id = cats[spec["category"]].id if spec.get("category") else None
        coupon.valid_from = now - timedelta(hours=1)
        coupon.valid_until = now + timedelta(days=120)
        coupon.is_active, coupon.is_public = True, True
        if spec.get("products"):
            coupon.products = product_ids(db, spec["products"])
    if "MONSOON30" not in coupons:
        db.add(Coupon(code="MONSOON30", title="Monsoon sale", description="Expired seasonal coupon.", discount_type="percent", discount_value=Decimal(30),
                      valid_from=now - timedelta(days=120), valid_until=now - timedelta(days=30), is_active=True, is_public=False))


def seed_admin(db: Session) -> None:
    email = settings.admin_email.strip().lower()
    admin = db.scalar(select(User).where(func.lower(User.email) == email))
    if admin is None:
        db.add(User(email=email, name="Admin", password_hash=hash_password(settings.admin_password), is_admin=True))
    elif not admin.is_admin:
        admin.is_admin = True


def run(refresh: bool = False) -> None:
    with SessionLocal() as db:
        cats = seed_categories(db)
        seed_products(db, cats)
        seed_offers(db, cats, refresh=refresh)
        seed_admin(db)
        db.commit()
        counts = {m.__tablename__: db.scalar(select(func.count()).select_from(m)) for m in (Category, Product, ProductVariant, ProductImage, Promotion, PromotionalBanner, Coupon, User)}
    print("Seed complete:", ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    run(refresh="--refresh-offers" in sys.argv)
