from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from fastapi import Request
from sqlalchemy import and_, literal, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.models import Product, Promotion, PromotionalBanner
from app.models.base import utcnow
from app.utils.web import money


def active_promotions(db: Session) -> list[Promotion]:
    now = utcnow()
    stmt = (
        select(Promotion)
        .options(selectinload(Promotion.products))
        .where(Promotion.is_active.is_(True), Promotion.starts_at <= now, Promotion.ends_at > now)
        .order_by(Promotion.id)
    )
    return list(db.scalars(stmt))


def is_live(promo: Promotion) -> bool:
    now = utcnow()
    return promo.is_active and promo.starts_at <= now < promo.ends_at


def promotion_matches(promo: Promotion, product: Product) -> bool:
    if promo.products:
        return any(p.id == product.id for p in promo.products)
    has_rule = False
    if promo.category_id is not None:
        has_rule = True
        if promo.category_id not in (product.category_id, product.style_id):
            return False
    if promo.tag:
        has_rule = True
        if promo.tag not in product.tag_list:
            return False
    if promo.min_discount is not None:
        has_rule = True
        if product.discount_percent < promo.min_discount:
            return False
    if promo.max_price is not None:
        has_rule = True
        if product.price > promo.max_price:
            return False
    return has_rule


def promotion_filter(promo: Promotion):
    if promo.products:
        return Product.id.in_([p.id for p in promo.products])
    clauses = []
    if promo.category_id is not None:
        clauses.append(or_(Product.category_id == promo.category_id, Product.style_id == promo.category_id))
    if promo.tag:
        clauses.append((literal(",") + Product.tags + literal(",")).like(f"%,{promo.tag},%"))
    if promo.min_discount is not None:
        clauses.append((Product.mrp - Product.price) * 100 >= Product.mrp * promo.min_discount)
    if promo.max_price is not None:
        clauses.append(Product.price <= promo.max_price)
    if not clauses:
        return Product.id.in_([])
    return and_(*clauses)


@dataclass
class PriceInfo:
    mrp: Decimal
    price: Decimal
    deal: Promotion | None
    bogo: Promotion | None

    @property
    def discount_percent(self) -> int:
        if self.mrp <= 0 or self.price >= self.mrp:
            return 0
        return int((self.mrp - self.price) * 100 / self.mrp)


class PriceBook:
    def __init__(self, promotions: list[Promotion]):
        self.promotions = promotions
        self._cache: dict[int, PriceInfo] = {}

    def of(self, product: Product) -> PriceInfo:
        if product.id in self._cache:
            return self._cache[product.id]
        base = money(product.price)
        best = base
        deal = None
        bogo = None
        for promo in self.promotions:
            if not promotion_matches(promo, product):
                continue
            if promo.offer_type == "percent_off" and promo.discount_percent:
                candidate = money((base * (100 - promo.discount_percent) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                if candidate < best:
                    best, deal = candidate, promo
            elif promo.offer_type == "bogo" and bogo is None:
                bogo = promo
        info = PriceInfo(mrp=money(product.mrp), price=best, deal=deal, bogo=bogo)
        self._cache[product.id] = info
        return info


def price_book(request: Request | None, db: Session) -> PriceBook:
    if request is not None:
        book = getattr(request.state, "price_book", None)
        if book is None:
            book = PriceBook(active_promotions(db))
            request.state.price_book = book
        return book
    return PriceBook(active_promotions(db))


def active_banners(db: Session, placement: str | None = None) -> list[PromotionalBanner]:
    now = utcnow()
    stmt = (
        select(PromotionalBanner)
        .options(selectinload(PromotionalBanner.promotion), selectinload(PromotionalBanner.category), selectinload(PromotionalBanner.product))
        .where(PromotionalBanner.is_active.is_(True), PromotionalBanner.starts_at <= now, PromotionalBanner.ends_at > now)
        .order_by(PromotionalBanner.position, PromotionalBanner.id)
    )
    if placement:
        stmt = stmt.where(PromotionalBanner.placement == placement)
    return list(db.scalars(stmt))


def record_impressions(db: Session, banners: list[PromotionalBanner]) -> None:
    ids = [b.id for b in banners]
    if ids:
        db.execute(update(PromotionalBanner).where(PromotionalBanner.id.in_(ids)).values(impressions=PromotionalBanner.impressions + 1))
        db.commit()


def record_click(db: Session, banner: PromotionalBanner) -> None:
    db.execute(update(PromotionalBanner).where(PromotionalBanner.id == banner.id).values(clicks=PromotionalBanner.clicks + 1))
    db.commit()
