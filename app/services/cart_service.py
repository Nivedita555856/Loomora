from dataclasses import dataclass, field
from decimal import Decimal

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import Cart, CartItem, Product, ProductVariant, User, Wishlist, WishlistItem
from app.services import coupon_service
from app.services.coupon_service import CouponResult
from app.services.promotion_service import PriceBook
from app.utils.security import session_key
from app.utils.web import money

MAX_QTY = 10
ZERO = Decimal("0.00")


class CartError(Exception):
    pass


def _owner_clause(model, request: Request, user: User | None, create: bool):
    if user is not None:
        return model.user_id == user.id, {"user_id": user.id}
    key = session_key(request) if create else request.session.get("sk")
    if not key:
        return None, None
    return model.session_key == key, {"session_key": key}


def get_cart(db: Session, request: Request, user: User | None, create: bool = False) -> Cart | None:
    clause, values = _owner_clause(Cart, request, user, create)
    if clause is None:
        return None
    stmt = select(Cart).options(
        selectinload(Cart.items).selectinload(CartItem.product).selectinload(Product.images),
        selectinload(Cart.items).selectinload(CartItem.product).selectinload(Product.variants),
        selectinload(Cart.items).selectinload(CartItem.variant),
    ).where(clause)
    cart = db.scalar(stmt)
    if cart is None and create:
        cart = Cart(**values)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def get_wishlist(db: Session, request: Request, user: User | None, create: bool = False) -> Wishlist | None:
    clause, values = _owner_clause(Wishlist, request, user, create)
    if clause is None:
        return None
    stmt = select(Wishlist).options(
        selectinload(Wishlist.items).selectinload(WishlistItem.product).selectinload(Product.images),
        selectinload(Wishlist.items).selectinload(WishlistItem.product).selectinload(Product.variants),
    ).where(clause)
    wishlist = db.scalar(stmt)
    if wishlist is None and create:
        wishlist = Wishlist(**values)
        db.add(wishlist)
        db.commit()
        db.refresh(wishlist)
    return wishlist


def count_items(db: Session, request: Request, user: User | None) -> int:
    clause, _ = _owner_clause(Cart, request, user, False)
    if clause is None:
        return 0
    total = db.scalar(select(func.coalesce(func.sum(CartItem.quantity), 0)).join(Cart, Cart.id == CartItem.cart_id).where(clause))
    return int(total or 0)


def wishlist_product_ids(db: Session, request: Request, user: User | None) -> set[int]:
    clause, _ = _owner_clause(Wishlist, request, user, False)
    if clause is None:
        return set()
    rows = db.scalars(select(WishlistItem.product_id).join(Wishlist, Wishlist.id == WishlistItem.wishlist_id).where(clause))
    return set(rows)


def find_variant(db: Session, product_id: int, size: str | None, color: str | None) -> ProductVariant:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise CartError("This product is no longer available.")
    if not size or not color:
        raise CartError("Please select a size and colour.")
    variant = db.scalar(select(ProductVariant).where(ProductVariant.product_id == product_id, ProductVariant.size == size, ProductVariant.color == color))
    if variant is None:
        raise CartError(f"{size} / {color} is not available for this product.")
    if variant.stock <= 0:
        raise CartError(f"{size} / {color} is out of stock.")
    return variant


def add_item(db: Session, cart: Cart, variant: ProductVariant, quantity: int = 1) -> CartItem:
    quantity = max(1, int(quantity))
    item = next((i for i in cart.items if i.variant_id == variant.id), None)
    current = item.quantity if item else 0
    limit = min(MAX_QTY, variant.stock)
    if current >= limit:
        raise CartError(f"You already have the maximum available quantity ({limit}) in your bag.")
    new_qty = min(limit, current + quantity)
    if item is None:
        item = CartItem(cart=cart, product_id=variant.product_id, variant_id=variant.id, quantity=new_qty)
        db.add(item)
    else:
        item.quantity = new_qty
    db.commit()
    return item


def get_item(cart: Cart | None, item_id: int) -> CartItem:
    item = next((i for i in cart.items if i.id == item_id), None) if cart else None
    if item is None:
        raise CartError("That item is no longer in your bag.")
    return item


def set_quantity(db: Session, cart: Cart, item_id: int, quantity: int) -> CartItem:
    item = get_item(cart, item_id)
    limit = max(1, min(MAX_QTY, item.variant.stock))
    item.quantity = max(1, min(limit, int(quantity)))
    db.commit()
    return item


def remove_item(db: Session, cart: Cart, item_id: int) -> CartItem:
    item = get_item(cart, item_id)
    cart.items.remove(item)
    db.delete(item)
    db.commit()
    return item


@dataclass
class Line:
    item: CartItem
    product: Product
    variant: ProductVariant
    quantity: int
    unit_mrp: Decimal
    unit_price: Decimal
    deal_label: str | None = None
    bogo_label: str | None = None
    offer_discount: Decimal = ZERO
    free_units: int = 0
    issue: str | None = None
    bogo_promo_id: int | None = None

    @property
    def line_mrp(self) -> Decimal:
        return money(self.unit_mrp * self.quantity)

    @property
    def line_subtotal(self) -> Decimal:
        return money(self.unit_price * self.quantity)

    @property
    def line_total(self) -> Decimal:
        return money(self.line_subtotal - self.offer_discount)

    @property
    def image_url(self) -> str:
        return self.product.image_for(self.variant.color)

    @property
    def max_qty(self) -> int:
        return max(1, min(MAX_QTY, self.variant.stock))


@dataclass
class Totals:
    lines: list[Line] = field(default_factory=list)
    unavailable: list[Line] = field(default_factory=list)
    mrp_total: Decimal = ZERO
    subtotal: Decimal = ZERO
    offer_discount: Decimal = ZERO
    coupon: CouponResult | None = None
    coupon_discount: Decimal = ZERO
    shipping: Decimal = ZERO
    total: Decimal = ZERO

    @property
    def item_count(self) -> int:
        return sum(ln.quantity for ln in self.lines)

    @property
    def product_savings(self) -> Decimal:
        return money(self.mrp_total - self.subtotal)

    @property
    def total_savings(self) -> Decimal:
        return money(self.product_savings + self.offer_discount + self.coupon_discount)

    @property
    def free_shipping_gap(self) -> Decimal:
        net = self.subtotal - self.offer_discount - self.coupon_discount
        return money(max(ZERO, Decimal(settings.free_shipping_threshold) - net))

    @property
    def has_issues(self) -> bool:
        return bool(self.unavailable) or any(ln.issue for ln in self.lines)


def apply_bogo(lines: list[Line]) -> None:
    groups: dict[int, list[tuple[Decimal, Line]]] = {}
    for ln in lines:
        if ln.bogo_label is None or ln.issue:
            continue
        key = ln.bogo_promo_id
        for _ in range(ln.quantity):
            groups.setdefault(key, []).append((ln.unit_price, ln))
    for units in groups.values():
        free = len(units) // 3
        units.sort(key=lambda u: u[0])
        for price, ln in units[:free]:
            ln.offer_discount = money(ln.offer_discount + price)
            ln.free_units += 1


def compute_totals(db: Session, cart: Cart | None, book: PriceBook, user: User | None = None, email: str | None = None) -> Totals:
    totals = Totals()
    if cart is None:
        return totals
    for item in cart.items:
        product, variant = item.product, item.variant
        info = book.of(product)
        line = Line(item=item, product=product, variant=variant, quantity=item.quantity, unit_mrp=info.mrp, unit_price=info.price)
        line.deal_label = info.deal.name if info.deal else None
        line.bogo_label = info.bogo.name if info.bogo else None
        line.bogo_promo_id = info.bogo.id if info.bogo else None
        if not product.is_active or variant.stock <= 0:
            line.issue = "Out of stock"
            totals.unavailable.append(line)
            continue
        if item.quantity > variant.stock:
            line.issue = f"Only {variant.stock} left"
        totals.lines.append(line)
    apply_bogo(totals.lines)
    totals.mrp_total = money(sum((ln.line_mrp for ln in totals.lines), ZERO))
    totals.subtotal = money(sum((ln.line_subtotal for ln in totals.lines), ZERO))
    totals.offer_discount = money(sum((ln.offer_discount for ln in totals.lines), ZERO))
    if cart.coupon_code:
        totals.coupon = coupon_service.evaluate(db, cart.coupon_code, totals.lines, user, email)
        if totals.coupon.ok:
            totals.coupon_discount = totals.coupon.discount
    net = money(totals.subtotal - totals.offer_discount - totals.coupon_discount)
    if totals.lines and net < settings.free_shipping_threshold:
        totals.shipping = money(settings.shipping_fee)
    totals.total = money(net + totals.shipping)
    return totals


def merge_on_login(db: Session, request: Request, user: User) -> None:
    key = request.session.get("sk")
    if not key:
        return
    guest_cart = db.scalar(select(Cart).options(selectinload(Cart.items).selectinload(CartItem.variant)).where(Cart.session_key == key))
    if guest_cart is not None and guest_cart.items:
        user_cart = get_cart(db, request, user, create=True)
        for item in list(guest_cart.items):
            existing = next((i for i in user_cart.items if i.variant_id == item.variant_id), None)
            limit = max(1, min(MAX_QTY, item.variant.stock))
            if existing:
                existing.quantity = min(limit, existing.quantity + item.quantity)
            else:
                db.add(CartItem(cart=user_cart, product_id=item.product_id, variant_id=item.variant_id, quantity=min(limit, item.quantity)))
        if guest_cart.coupon_code and not user_cart.coupon_code:
            user_cart.coupon_code = guest_cart.coupon_code
    if guest_cart is not None:
        db.delete(guest_cart)
    guest_wishlist = db.scalar(select(Wishlist).options(selectinload(Wishlist.items)).where(Wishlist.session_key == key))
    if guest_wishlist is not None:
        if guest_wishlist.items:
            user_wishlist = get_wishlist(db, request, user, create=True)
            owned = {i.product_id for i in user_wishlist.items}
            for item in guest_wishlist.items:
                if item.product_id not in owned:
                    db.add(WishlistItem(wishlist=user_wishlist, product_id=item.product_id))
        db.delete(guest_wishlist)
    db.commit()


def toggle_wishlist(db: Session, request: Request, user: User | None, product_id: int) -> bool:
    product = db.get(Product, product_id)
    if product is None:
        raise CartError("Product not found.")
    wishlist = get_wishlist(db, request, user, create=True)
    item = next((i for i in wishlist.items if i.product_id == product_id), None)
    if item:
        wishlist.items.remove(item)
        db.delete(item)
        db.commit()
        return False
    db.add(WishlistItem(wishlist=wishlist, product_id=product_id))
    db.commit()
    return True
