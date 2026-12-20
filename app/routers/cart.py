from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.services import cart_service, coupon_service, promotion_service
from app.services.cart_service import CartError
from app.utils.security import current_user
from app.utils.web import flash, is_htmx, redirect, render, track

router = APIRouter(dependencies=[Depends(current_user)])


def to_int(value, default: int = 1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def cart_context(request: Request, db: Session) -> dict:
    user: User | None = request.state.user
    cart = cart_service.get_cart(db, request, user)
    totals = cart_service.compute_totals(db, cart, promotion_service.price_book(request, db), user)
    applied = totals.coupon.code if totals.coupon else None
    available = [c for c in coupon_service.public_coupons(db) if c.code != applied]
    return {"cart": cart, "totals": totals, "available_coupons": available}


def cart_view(request: Request, db: Session, partial: bool = False):
    template = "partials/cart_body.html" if partial else "cart.html"
    return render(request, template, cart_context(request, db))


def summary_view(request: Request, db: Session, target: str):
    if target == "checkout":
        from app.routers.checkout import checkout_summary

        return checkout_summary(request, db)
    return cart_view(request, db, partial=True)


@router.get("/cart")
def view_cart(request: Request, db: Session = Depends(get_db)):
    context = cart_context(request, db)
    totals = context["totals"]
    track(request, "cart_viewed", item_count=totals.item_count, cart_value=float(totals.total), coupon_code=totals.coupon.code if totals.coupon and totals.coupon.ok else None)
    return render(request, "cart.html", context)


@router.post("/cart/add")
async def add_to_cart(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    user: User | None = request.state.user
    product_id = to_int(form.get("product_id"), 0)
    quantity = max(1, min(10, to_int(form.get("quantity"), 1)))
    try:
        variant = cart_service.find_variant(db, product_id, form.get("size"), form.get("color"))
        cart = cart_service.get_cart(db, request, user, create=True)
        before = next((i.quantity for i in cart.items if i.variant_id == variant.id), 0)
        item = cart_service.add_item(db, cart, variant, quantity)
        product = variant.product
        price = promotion_service.price_book(request, db).of(product).price
        added = item.quantity - before
        track(request, "add_to_cart", product_id=product.id, product_name=product.name, category=product.category.slug,
              size=variant.size, color=variant.color, quantity=added, price=float(price), value=float(price * added))
        flash(request, f"Added to bag: {product.name} ({variant.size}, {variant.color})")
    except CartError as exc:
        flash(request, str(exc), "error")
        if is_htmx(request):
            return render(request, "partials/empty.html")
        return redirect(request, request.headers.get("referer") or "/cart")
    if is_htmx(request):
        return render(request, "partials/empty.html")
    return redirect(request, "/cart")


@router.post("/cart/items/{item_id}/quantity")
async def update_quantity(request: Request, item_id: int, db: Session = Depends(get_db)):
    form = await request.form()
    user: User | None = request.state.user
    cart = cart_service.get_cart(db, request, user)
    try:
        item = cart_service.get_item(cart, item_id)
        before = item.quantity
        item = cart_service.set_quantity(db, cart, item_id, to_int(form.get("quantity"), before))
        if item.quantity != before:
            track(request, "quantity_updated", product_id=item.product_id, size=item.variant.size, color=item.variant.color, from_quantity=before, to_quantity=item.quantity)
    except CartError as exc:
        flash(request, str(exc), "error")
    if is_htmx(request):
        return summary_view(request, db, form.get("target", "cart"))
    return redirect(request, "/cart")


@router.post("/cart/items/{item_id}/remove")
async def remove_item(request: Request, item_id: int, db: Session = Depends(get_db)):
    form = await request.form()
    user: User | None = request.state.user
    cart = cart_service.get_cart(db, request, user)
    try:
        item = cart_service.get_item(cart, item_id)
        info = dict(product_id=item.product_id, product_name=item.product.name, size=item.variant.size, color=item.variant.color, quantity=item.quantity)
        cart_service.remove_item(db, cart, item_id)
        track(request, "remove_from_cart", **info)
        flash(request, f"Removed {info['product_name']} from your bag.")
    except CartError as exc:
        flash(request, str(exc), "error")
    if is_htmx(request):
        return summary_view(request, db, form.get("target", "cart"))
    return redirect(request, "/cart")


@router.get("/wishlist")
def wishlist(request: Request, db: Session = Depends(get_db)):
    wishlist = cart_service.get_wishlist(db, request, request.state.user)
    items = [i for i in wishlist.items if i.product.is_active] if wishlist else []
    return render(request, "wishlist.html", {"items": items})


@router.post("/wishlist/toggle/{product_id}")
async def toggle_wishlist(request: Request, product_id: int, db: Session = Depends(get_db)):
    form = await request.form()
    try:
        added = cart_service.toggle_wishlist(db, request, request.state.user, product_id)
        track(request, "wishlist_added" if added else "wishlist_removed", product_id=product_id)
        flash(request, "Saved to your wishlist." if added else "Removed from your wishlist.")
    except CartError as exc:
        flash(request, str(exc), "error")
        added = False
    if is_htmx(request):
        return render(request, "partials/wishlist_button.html", {"product_id": product_id, "saved": added, "size": form.get("size", "sm")})
    return redirect(request, request.headers.get("referer") or "/wishlist")
