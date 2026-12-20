from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product, Promotion
from app.services.recommender import VIBES
from app.services import coupon_service, product_service, promotion_service
from app.utils.security import current_user
from app.utils.web import render

router = APIRouter(dependencies=[Depends(current_user)])

INFO_PAGES = {
    "help": ("Help centre", [
        ("Orders", "Track every order from My orders. Guest orders are confirmed on screen and by order number."),
        ("Payments", "This is a demo store. Checkout is simulated and no payment details are collected."),
        ("Contact", "Write to care@loomora.store or call 1800-000-0000, Monday to Saturday, 9 am to 7 pm."),
    ]),
    "shipping": ("Shipping", [
        ("Delivery time", "Orders are delivered in 3 to 7 working days across India."),
        ("Charges", "Free delivery on orders of ₹999 and above. A ₹79 fee applies to smaller orders."),
    ]),
    "returns": ("Returns and exchanges", [
        ("Easy returns", "Return unworn items with tags within 15 days of delivery."),
        ("Exchanges", "Exchange for a different size or colour, subject to availability."),
    ]),
    "privacy": ("Privacy policy", [
        ("Your account", "Your name, email, phone and address are used only to process your orders."),
        ("Analytics", "With your consent we record anonymous shopping behaviour, such as pages viewed and offers used, through zLens. We never send your name, email, phone, address, password or payment details."),
        ("Your choice", "You can accept or decline analytics in the cookie banner and change it any time from the footer."),
    ]),
    "terms": ("Terms of use", [
        ("Demo store", "Loomora is a demonstration store. Orders are simulated and no products are shipped."),
        ("Pricing", "Prices, offers and coupons are shown inclusive of taxes and may change without notice."),
    ]),
}


@router.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    banners = promotion_service.active_banners(db)
    hero = [b for b in banners if b.placement == "hero"]
    strips = [b for b in banners if b.placement == "strip"]
    seasonal = [b for b in banners if b.placement == "seasonal"]
    promotion_service.record_impressions(db, hero + strips + seasonal)
    deals = [p for p in promotion_service.active_promotions(db) if p.show_countdown]
    deal = min(deals, key=lambda p: p.ends_at) if deals else None
    deal_products = product_service.product_rail(db, promotion_service.promotion_filter(deal), [Product.sold_count.desc()], 8) if deal else []
    popularity = (Product.sold_count * 5 + Product.view_count).desc()
    context = {
        "hero": hero,
        "strips": strips,
        "seasonal": seasonal,
        "deal": deal,
        "deal_products": deal_products,
        "trending": product_service.product_rail(db, Product.is_trending.is_(True), [popularity]),
        "vibes": VIBES,
        "new_arrivals": product_service.product_rail(db, Product.is_new.is_(True), [Product.created_at.desc()]),
        "best_sellers": product_service.product_rail(db, None, [Product.sold_count.desc()]),
        "departments": product_service.active_categories(db, "department"),
        "styles": product_service.active_categories(db, "style"),
        "coupons": coupon_service.public_coupons(db),
    }
    return render(request, "home.html", context)


@router.get("/offers")
def offers(request: Request, db: Session = Depends(get_db)):
    promotions = [p for p in promotion_service.active_promotions(db)]
    return render(request, "offers.html", {"coupons": coupon_service.public_coupons(db), "promotions": promotions})


@router.get("/info/{slug}")
def info(request: Request, slug: str):
    if slug not in INFO_PAGES:
        raise HTTPException(status_code=404)
    title, sections = INFO_PAGES[slug]
    return render(request, "pages/info.html", {"title": title, "sections": sections, "slug": slug})


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("select 1"))
    return JSONResponse({"status": "ok", "database": "connected", "promotions": len(db.scalars(select(Promotion.id)).all())})
