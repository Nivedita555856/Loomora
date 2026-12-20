import secrets

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Cart, Coupon, CouponUsage, Order, OrderItem, ProductVariant, User
from app.models.base import utcnow
from app.schemas.forms import CheckoutForm
from app.services.cart_service import Totals, compute_totals
from app.services.promotion_service import PriceBook


class CheckoutError(Exception):
    pass


def new_order_number(db: Session) -> str:
    while True:
        number = f"LM{utcnow():%y%m%d}{secrets.randbelow(90000) + 10000}"
        if db.scalar(select(Order.id).where(Order.number == number)) is None:
            return number


def place_order(db: Session, request: Request, cart: Cart | None, user: User | None, form: CheckoutForm, book: PriceBook) -> tuple[Order, Totals]:
    totals = compute_totals(db, cart, book, user, form.email)
    if cart is None or not totals.lines:
        raise CheckoutError("Your bag is empty.")
    if totals.has_issues:
        raise CheckoutError("Some items in your bag are out of stock or exceed available quantity. Please update your bag.")
    if cart.coupon_code and (totals.coupon is None or not totals.coupon.ok):
        message = totals.coupon.message if totals.coupon else "Coupon is not valid."
        code = cart.coupon_code
        cart.coupon_code = None
        db.commit()
        raise CheckoutError(f"Coupon {code} was removed: {message} Please review your total and place the order again.")
    locked: dict[int, ProductVariant] = {}
    for line in totals.lines:
        variant = db.scalar(select(ProductVariant).where(ProductVariant.id == line.variant.id).with_for_update())
        if variant is None or variant.stock < line.quantity:
            db.rollback()
            raise CheckoutError(f"{line.product.name} ({line.variant.size} / {line.variant.color}) just went out of stock.")
        locked[variant.id] = variant
    order = Order(
        number=new_order_number(db),
        user_id=user.id if user else None,
        email=form.email.lower(),
        full_name=form.full_name,
        phone=form.phone,
        address_line=form.address_line,
        city=form.city,
        state=form.state,
        pincode=form.pincode,
        payment_method=form.payment_method,
        status="confirmed",
        mrp_total=totals.mrp_total,
        subtotal=totals.subtotal,
        offer_discount=totals.offer_discount,
        coupon_code=totals.coupon.code if totals.coupon and totals.coupon.ok else None,
        coupon_discount=totals.coupon_discount,
        shipping_fee=totals.shipping,
        total=totals.total,
        campaign=request.session.get("campaign"),
        banner_id=request.session.get("banner_id"),
    )
    db.add(order)
    for line in totals.lines:
        variant = locked[line.variant.id]
        order.items.append(
            OrderItem(
                product_id=line.product.id,
                variant_id=variant.id,
                product_name=line.product.name,
                product_slug=line.product.slug,
                image_url=line.image_url,
                sku=variant.sku,
                size=variant.size,
                color=variant.color,
                quantity=line.quantity,
                unit_mrp=line.unit_mrp,
                unit_price=line.unit_price,
                offer_discount=line.offer_discount,
                line_total=line.line_total,
            )
        )
        variant.stock -= line.quantity
        line.product.sold_count += line.quantity
    db.flush()
    if totals.coupon and totals.coupon.ok:
        coupon = db.get(Coupon, totals.coupon.coupon.id)
        coupon.times_used += 1
        db.add(CouponUsage(coupon_id=coupon.id, order_id=order.id, user_id=user.id if user else None, discount_amount=totals.coupon_discount))
    for item in list(cart.items):
        db.delete(item)
    cart.coupon_code = None
    if user is not None and not user.address_line:
        user.phone = user.phone or form.phone
        user.address_line, user.city, user.state, user.pincode = form.address_line, form.city, form.state, form.pincode
    db.commit()
    request.session.pop("campaign", None)
    request.session.pop("banner_id", None)
    return get_order(db, order.id), totals


def get_order(db: Session, order_id: int) -> Order | None:
    return db.scalar(select(Order).options(selectinload(Order.items)).where(Order.id == order_id))
