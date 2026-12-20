import re
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Coupon, Order, User
from app.models.base import utcnow
from app.utils.web import inr, money

CODE_RE = re.compile(r"^[A-Z0-9]{3,20}$")


@dataclass
class CouponResult:
    code: str
    ok: bool
    coupon: Coupon | None = None
    discount: Decimal = Decimal("0.00")
    reason: str | None = None
    message: str = ""


def normalize_code(code: str | None) -> str:
    return (code or "").strip().upper()[:40]


def safe_code(code: str) -> str:
    return code if CODE_RE.match(code) else "[invalid_format]"


def has_previous_orders(db: Session, user: User | None, email: str | None) -> bool:
    clauses = []
    if user is not None:
        clauses.append(Order.user_id == user.id)
        clauses.append(func.lower(Order.email) == user.email.lower())
    if email:
        clauses.append(func.lower(Order.email) == email.strip().lower())
    if not clauses:
        return False
    return (db.scalar(select(func.count(Order.id)).where(or_(*clauses))) or 0) > 0


def eligible_lines(coupon: Coupon, lines: list) -> list:
    if coupon.products:
        ids = {p.id for p in coupon.products}
        return [ln for ln in lines if ln.product.id in ids]
    if coupon.category_id is not None:
        return [ln for ln in lines if coupon.category_id in (ln.product.category_id, ln.product.style_id)]
    return list(lines)


def evaluate(db: Session, code: str | None, lines: list, user: User | None = None, email: str | None = None) -> CouponResult:
    code = normalize_code(code)
    if not code:
        return CouponResult(code=code, ok=False, reason="empty_code", message="Enter a coupon code.")
    coupon = db.scalar(select(Coupon).options(selectinload(Coupon.products), selectinload(Coupon.category)).where(Coupon.code == code))
    if coupon is None or not coupon.is_active:
        return CouponResult(code=code, ok=False, reason="invalid", message="This coupon code is not valid.")
    now = utcnow()
    if now < coupon.valid_from:
        return CouponResult(code=code, ok=False, coupon=coupon, reason="not_started", message="This coupon is not active yet.")
    if now >= coupon.valid_until:
        return CouponResult(code=code, ok=False, coupon=coupon, reason="expired", message="This coupon has expired.")
    if coupon.usage_limit is not None and coupon.times_used >= coupon.usage_limit:
        return CouponResult(code=code, ok=False, coupon=coupon, reason="usage_limit", message="This coupon has reached its usage limit.")
    if coupon.first_order_only and has_previous_orders(db, user, email):
        return CouponResult(code=code, ok=False, coupon=coupon, reason="first_order_only", message="This coupon is valid on your first order only.")
    if not lines:
        return CouponResult(code=code, ok=False, coupon=coupon, reason="empty_cart", message="Add items to your bag first.")
    eligible = eligible_lines(coupon, lines)
    if not eligible:
        scope = f"{coupon.category.name} items" if coupon.category else "selected products"
        return CouponResult(code=code, ok=False, coupon=coupon, reason="not_eligible", message=f"This coupon is valid on {scope} only.")
    base = money(sum((ln.line_total for ln in eligible), Decimal("0")))
    if base < coupon.min_cart_value:
        gap = money(coupon.min_cart_value - base)
        return CouponResult(code=code, ok=False, coupon=coupon, reason="min_cart_value", message=f"Add {inr(gap)} more to use {code}.")
    if coupon.discount_type == "percent":
        discount = money(base * coupon.discount_value / 100)
        if coupon.max_discount is not None:
            discount = min(discount, money(coupon.max_discount))
    else:
        discount = min(money(coupon.discount_value), base)
    return CouponResult(code=code, ok=True, coupon=coupon, discount=money(discount), message=f"{code} applied. You save {inr(discount)}.")


def public_coupons(db: Session) -> list[Coupon]:
    now = utcnow()
    stmt = (
        select(Coupon)
        .where(Coupon.is_active.is_(True), Coupon.is_public.is_(True), Coupon.valid_from <= now, Coupon.valid_until > now)
        .order_by(Coupon.discount_value.desc())
    )
    return list(db.scalars(stmt))
