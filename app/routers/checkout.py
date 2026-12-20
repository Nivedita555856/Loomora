from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Order, User
from app.schemas.forms import CheckoutForm, parse_form
from app.routers.cart import cart_context
from app.services import order_service, promotion_service
from app.services.order_service import CheckoutError
from app.utils.security import current_user
from app.utils.web import flash, redirect, render, track

router = APIRouter(dependencies=[Depends(current_user)])

STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Delhi", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
]


def load(request: Request, db: Session):
    context = cart_context(request, db)
    return request.state.user, context


def checkout_summary(request: Request, db: Session):
    _, context = load(request, db)
    return render(request, "partials/checkout_summary.html", context)


def prefill(user: User | None) -> dict:
    if user is None:
        return {"payment_method": "cod"}
    return {"full_name": user.name, "email": user.email, "phone": user.phone or "", "address_line": user.address_line or "",
            "city": user.city or "", "state": user.state or "", "pincode": user.pincode or "", "payment_method": "cod"}


@router.get("/checkout")
def checkout(request: Request, db: Session = Depends(get_db)):
    user, context = load(request, db)
    totals = context["totals"]
    if not totals.lines:
        flash(request, "Your bag is empty.", "error")
        return redirect(request, "/cart")
    if totals.has_issues:
        flash(request, "Some items in your bag need attention before checkout.", "error")
        return redirect(request, "/cart")
    track(request, "checkout_started", item_count=totals.item_count, cart_value=float(totals.total),
          coupon_code=totals.coupon.code if totals.coupon and totals.coupon.ok else None)
    return render(request, "checkout.html", {**context, "values": prefill(user), "errors": {}, "states": STATES})


@router.post("/checkout")
async def place_order(request: Request, db: Session = Depends(get_db)):
    user, context = load(request, db)
    data = dict(await request.form())
    form, errors = parse_form(CheckoutForm, data)
    if errors:
        if not context["totals"].lines:
            return redirect(request, "/cart")
        return render(request, "checkout.html", {**context, "values": data, "errors": errors, "states": STATES}, status_code=422)
    try:
        order, _ = order_service.place_order(db, request, context["cart"], user, form, promotion_service.price_book(request, db))
    except CheckoutError as exc:
        flash(request, str(exc), "error")
        db.expire_all()
        _, context = load(request, db)
        if not context["totals"].lines or context["totals"].has_issues:
            return redirect(request, "/cart")
        return render(request, "checkout.html", {**context, "values": data, "errors": {}, "states": STATES}, status_code=409)
    request.session["orders"] = (request.session.get("orders", []) + [order.number])[-10:]
    request.session["just_ordered"] = order.number
    return redirect(request, f"/orders/{order.number}/confirmation")


@router.get("/orders/{number}/confirmation")
def confirmation(request: Request, number: str, db: Session = Depends(get_db)):
    user: User | None = request.state.user
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.number == number))
    if order is None:
        raise HTTPException(status_code=404)
    owns = number in request.session.get("orders", []) or (user is not None and order.user_id == user.id)
    if not owns:
        raise HTTPException(status_code=404)
    if request.session.get("just_ordered") == number:
        request.session.pop("just_ordered", None)
        track(request, "purchase_completed", value=float(order.total), item_count=order.item_count,
              coupon_code=order.coupon_code, discount=float(order.coupon_discount + order.offer_discount), shipping=float(order.shipping_fee),
              payment_method=order.payment_method, campaign=order.campaign,
              products=[{"product_id": i.product_id, "quantity": i.quantity, "price": float(i.unit_price)} for i in order.items])
    return render(request, "order_confirmation.html", {"order": order})
