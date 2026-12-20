from fastapi import APIRouter, Depends, Request
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Coupon, User
from app.routers.cart import summary_view
from app.services import cart_service, coupon_service, promotion_service
from app.utils.security import current_user
from app.utils.web import flash, is_htmx, redirect, track

router = APIRouter(dependencies=[Depends(current_user)])


@router.post("/cart/coupon")
async def apply_coupon(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    target = form.get("target", "cart")
    user: User | None = request.state.user
    code = coupon_service.normalize_code(form.get("code"))
    cart = cart_service.get_cart(db, request, user, create=True)
    totals = cart_service.compute_totals(db, cart, promotion_service.price_book(request, db), user)
    result = coupon_service.evaluate(db, code, totals.lines, user)
    if result.ok:
        cart.coupon_code = result.code
        db.execute(update(Coupon).where(Coupon.id == result.coupon.id).values(apply_count=Coupon.apply_count + 1))
        db.commit()
        coupon = result.coupon
        track(request, "coupon_applied", coupon_code=result.code, discount_type=coupon.discount_type, discount_value=float(coupon.discount_value),
              discount_amount=float(result.discount), cart_value=float(totals.subtotal - totals.offer_discount))
        flash(request, result.message)
    else:
        if result.coupon is not None:
            db.execute(update(Coupon).where(Coupon.id == result.coupon.id).values(fail_count=Coupon.fail_count + 1))
            db.commit()
        track(request, "coupon_failed", coupon_code=coupon_service.safe_code(code), reason=result.reason)
        flash(request, result.message, "error")
    if is_htmx(request):
        return summary_view(request, db, target)
    return redirect(request, "/checkout" if target == "checkout" else "/cart")


@router.post("/cart/coupon/remove")
async def remove_coupon(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    target = form.get("target", "cart")
    cart = cart_service.get_cart(db, request, request.state.user)
    if cart is not None and cart.coupon_code:
        code = cart.coupon_code
        cart.coupon_code = None
        db.commit()
        track(request, "coupon_removed", coupon_code=code)
        flash(request, f"Coupon {code} removed.")
    if is_htmx(request):
        return summary_view(request, db, target)
    return redirect(request, "/checkout" if target == "checkout" else "/cart")
