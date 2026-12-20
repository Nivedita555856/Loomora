from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import (
    Category, Coupon, CouponUsage, Order, Product, ProductImage, ProductVariant, Promotion, PromotionalBanner, User,
)
from app.models.base import utcnow
from app.schemas.forms import (
    BannerForm, CategoryForm, CouponForm, ProductForm, PromotionForm, VariantForm, parse_form,
)
from app.services.art_service import PATTERNS, SHAPES, art_url
from app.services.image_service import ImageError, save_upload
from app.services.product_service import slugify
from app.utils.security import require_admin
from app.utils.web import flash, redirect, render

router = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])

ORDER_STATUSES = ["placed", "confirmed", "shipped", "delivered", "cancelled"]
LOW_STOCK = 5


def form_data(raw, multi: tuple[str, ...] = ()) -> dict:
    data = {k: v for k, v in raw.items() if not hasattr(v, "filename")}
    for key in multi:
        data[key] = [v for v in raw.getlist(key) if v]
    return data


def lookups(db: Session) -> dict:
    categories = list(db.scalars(select(Category).order_by(Category.kind, Category.position)))
    products = list(db.scalars(select(Product).order_by(Product.name)))
    promotions = list(db.scalars(select(Promotion).order_by(Promotion.name)))
    return {
        "categories": categories,
        "products_all": products,
        "category_options": [(c.id, c.name) for c in categories],
        "product_options": [(p.id, p.name) for p in products],
        "promotion_options": [(p.id, p.name) for p in promotions],
        "garments": sorted(SHAPES),
        "patterns": sorted(PATTERNS),
    }


def unique_slug(db: Session, model, base: str, exclude_id: int | None = None) -> str:
    slug, n = base, 2
    while True:
        stmt = select(model.id).where(model.slug == slug)
        if exclude_id:
            stmt = stmt.where(model.id != exclude_id)
        if db.scalar(stmt) is None:
            return slug
        slug, n = f"{base}-{n}", n + 1


@router.get("")
def dashboard(request: Request, db: Session = Depends(get_db)):
    revenue = db.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.status != "cancelled")) or 0
    order_count = db.scalar(select(func.count(Order.id))) or 0
    stats = {
        "revenue": revenue,
        "orders": order_count,
        "aov": Decimal(revenue) / order_count if order_count else 0,
        "products": db.scalar(select(func.count(Product.id)).where(Product.is_active.is_(True))) or 0,
        "customers": db.scalar(select(func.count(User.id)).where(User.is_admin.is_(False))) or 0,
        "low_stock": db.scalar(select(func.count(ProductVariant.id)).where(ProductVariant.stock <= LOW_STOCK)) or 0,
    }
    recent = list(db.scalars(select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc()).limit(8)))
    banners = list(db.scalars(select(PromotionalBanner).order_by(PromotionalBanner.clicks.desc()).limit(5)))
    coupons = list(db.scalars(select(Coupon).order_by(Coupon.times_used.desc()).limit(5)))
    return render(request, "admin/dashboard.html", {"stats": stats, "recent": recent, "banners": banners, "coupons": coupons, "section": "dashboard"})


@router.get("/products")
def products(request: Request, q: str = "", db: Session = Depends(get_db)):
    stmt = select(Product).options(selectinload(Product.variants), selectinload(Product.images), selectinload(Product.category)).order_by(Product.id.desc())
    if q:
        stmt = stmt.where(or_(Product.name.ilike(f"%{q}%"), Product.tags.ilike(f"%{q}%")))
    return render(request, "admin/products.html", {"products": list(db.scalars(stmt)), "q": q, "section": "products"})


def product_context(db: Session, product: Product | None, values: dict, errors: dict) -> dict:
    return {"product": product, "values": values, "errors": errors, "section": "products", **lookups(db)}


def product_values(product: Product) -> dict:
    return {k: getattr(product, k) for k in ("name", "brand", "description", "category_id", "style_id", "garment", "pattern", "material", "tags", "mrp", "price", "is_active", "is_new", "is_trending")}


@router.get("/products/new")
def new_product(request: Request, db: Session = Depends(get_db)):
    return render(request, "admin/product_form.html", product_context(db, None, {"is_active": True, "brand": "Loomora", "pattern": "plain"}, {}))


@router.post("/products/new")
async def create_product(request: Request, db: Session = Depends(get_db)):
    data = form_data(await request.form())
    form, errors = parse_form(ProductForm, data)
    if errors:
        return render(request, "admin/product_form.html", product_context(db, None, data, errors), status_code=400)
    product = Product(**form.model_dump(), slug=unique_slug(db, Product, slugify(form.name)))
    db.add(product)
    db.commit()
    flash(request, "Product created. Add sizes and colours below.")
    return redirect(request, f"/admin/products/{product.id}")


def load_product(db: Session, product_id: int) -> Product:
    product = db.scalar(select(Product).options(selectinload(Product.variants), selectinload(Product.images)).where(Product.id == product_id))
    if product is None:
        raise HTTPException(status_code=404)
    return product


@router.get("/products/{product_id}")
def edit_product(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = load_product(db, product_id)
    return render(request, "admin/product_form.html", product_context(db, product, product_values(product), {}))


@router.post("/products/{product_id}")
async def update_product(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = load_product(db, product_id)
    data = form_data(await request.form())
    form, errors = parse_form(ProductForm, data)
    if errors:
        return render(request, "admin/product_form.html", product_context(db, product, data, errors), status_code=400)
    for key, value in form.model_dump().items():
        setattr(product, key, value)
    db.commit()
    flash(request, "Product saved.")
    return redirect(request, f"/admin/products/{product.id}")


@router.post("/products/{product_id}/delete")
def delete_product(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = load_product(db, product_id)
    db.delete(product)
    db.commit()
    flash(request, f"Deleted {product.name}.")
    return redirect(request, "/admin/products")


@router.post("/products/{product_id}/variants")
async def add_variant(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = load_product(db, product_id)
    form, errors = parse_form(VariantForm, form_data(await request.form()))
    if errors:
        flash(request, "Enter a size, a colour name, a colour code and stock.", "error")
        return redirect(request, f"/admin/products/{product_id}#variants")
    if any(v.size == form.size and v.color == form.color for v in product.variants):
        flash(request, f"{form.size} / {form.color} already exists.", "error")
        return redirect(request, f"/admin/products/{product_id}#variants")
    sku = f"LM-{product.id:03d}-{slugify(form.color)[:3].upper()}-{slugify(form.size).upper()}"
    while db.scalar(select(ProductVariant.id).where(ProductVariant.sku == sku)):
        sku += "X"
    product.variants.append(ProductVariant(size=form.size, color=form.color, color_hex=form.color_hex.lower(), sku=sku, stock=form.stock))
    if not any(i.color == form.color for i in product.images):
        for view in (1, 2, 3):
            product.images.append(ProductImage(url=art_url(product.garment, product.pattern, form.color_hex.lstrip("#"), view), alt=f"{product.name} in {form.color}", color=form.color, position=len(product.images)))
    db.commit()
    flash(request, f"Added {form.size} / {form.color}.")
    return redirect(request, f"/admin/products/{product_id}#variants")


@router.post("/variants/{variant_id}")
async def update_variant(request: Request, variant_id: int, db: Session = Depends(get_db)):
    variant = db.get(ProductVariant, variant_id)
    if variant is None:
        raise HTTPException(status_code=404)
    raw = await request.form()
    try:
        variant.stock = max(0, min(100000, int(raw.get("stock", variant.stock))))
    except ValueError:
        flash(request, "Stock must be a whole number.", "error")
        return redirect(request, raw.get("back") or f"/admin/products/{variant.product_id}#variants")
    db.commit()
    flash(request, f"Stock for {variant.sku} set to {variant.stock}.")
    back = raw.get("back") or ""
    return redirect(request, back if back.startswith("/admin") else f"/admin/products/{variant.product_id}#variants")


@router.post("/variants/{variant_id}/delete")
def delete_variant(request: Request, variant_id: int, db: Session = Depends(get_db)):
    variant = db.get(ProductVariant, variant_id)
    if variant is None:
        raise HTTPException(status_code=404)
    product_id = variant.product_id
    db.delete(variant)
    db.commit()
    flash(request, "Variant removed.")
    return redirect(request, f"/admin/products/{product_id}#variants")


@router.post("/products/{product_id}/images")
async def upload_image(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = load_product(db, product_id)
    raw = await request.form()
    upload = raw.get("image")
    try:
        url = save_upload(await upload.read() if hasattr(upload, "read") else b"")
    except ImageError as exc:
        flash(request, str(exc), "error")
        return redirect(request, f"/admin/products/{product_id}#images")
    color = raw.get("color") or None
    if color and color not in [c for c, _ in product.colors]:
        color = None
    position = -1 if raw.get("primary") else len(product.images)
    product.images.append(ProductImage(url=url, alt=f"{product.name}" + (f" in {color}" if color else ""), color=color, position=position))
    db.commit()
    flash(request, "Image uploaded.")
    return redirect(request, f"/admin/products/{product_id}#images")


@router.post("/images/{image_id}/delete")
def delete_image(request: Request, image_id: int, db: Session = Depends(get_db)):
    image = db.get(ProductImage, image_id)
    if image is None:
        raise HTTPException(status_code=404)
    product_id = image.product_id
    db.delete(image)
    db.commit()
    flash(request, "Image removed.")
    return redirect(request, f"/admin/products/{product_id}#images")


@router.post("/products/{product_id}/images/regenerate")
def regenerate_images(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = load_product(db, product_id)
    for image in [i for i in product.images if i.url.startswith("/art/")]:
        product.images.remove(image)
        db.delete(image)
    position = 0
    for color, hex_color in product.colors:
        for view in (1, 2, 3):
            product.images.append(ProductImage(url=art_url(product.garment, product.pattern, hex_color.lstrip("#"), view), alt=f"{product.name} in {color}", color=color, position=position))
            position += 1
    db.commit()
    flash(request, "Illustrations regenerated for every colour.")
    return redirect(request, f"/admin/products/{product_id}#images")


@router.get("/categories")
def categories(request: Request, db: Session = Depends(get_db)):
    counts = dict(db.execute(select(Product.category_id, func.count(Product.id)).group_by(Product.category_id)).all())
    style_counts = dict(db.execute(select(Product.style_id, func.count(Product.id)).group_by(Product.style_id)).all())
    return render(request, "admin/categories.html", {"rows": list(db.scalars(select(Category).order_by(Category.kind, Category.position))), "counts": counts, "style_counts": style_counts, "garments": sorted(SHAPES), "errors": {}, "section": "categories"})


@router.post("/categories")
async def save_category(request: Request, db: Session = Depends(get_db)):
    data = form_data(await request.form())
    form, errors = parse_form(CategoryForm, data)
    if errors:
        flash(request, "; ".join(f"{k}: {v}" for k, v in errors.items()), "error")
        return redirect(request, "/admin/categories")
    category_id = data.get("id")
    category = db.get(Category, int(category_id)) if category_id else None
    if category is None:
        category = Category(slug=unique_slug(db, Category, slugify(form.name)))
        db.add(category)
    for key, value in form.model_dump().items():
        setattr(category, key, value)
    db.commit()
    flash(request, f"Saved category {category.name}.")
    return redirect(request, "/admin/categories")


@router.post("/categories/{category_id}/delete")
def delete_category(request: Request, category_id: int, db: Session = Depends(get_db)):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404)
    used = db.scalar(select(func.count(Product.id)).where(or_(Product.category_id == category_id, Product.style_id == category_id)))
    if used:
        flash(request, f"{category.name} has {used} products. Deactivate it instead, or move the products first.", "error")
        return redirect(request, "/admin/categories")
    db.delete(category)
    db.commit()
    flash(request, "Category deleted.")
    return redirect(request, "/admin/categories")


@router.get("/banners")
def banners(request: Request, db: Session = Depends(get_db)):
    rows = list(db.scalars(select(PromotionalBanner).options(selectinload(PromotionalBanner.promotion), selectinload(PromotionalBanner.category), selectinload(PromotionalBanner.product)).order_by(PromotionalBanner.placement, PromotionalBanner.position)))
    return render(request, "admin/banners.html", {"rows": rows, "now": utcnow(), "section": "banners"})


def banner_values(banner: PromotionalBanner) -> dict:
    keys = ("campaign", "placement", "eyebrow", "title", "subtitle", "cta_label", "promotion_id", "category_id", "product_id", "link_url", "bg_color", "accent_color", "text_color", "art", "position", "starts_at", "ends_at", "is_active")
    return {k: getattr(banner, k) for k in keys}


def banner_context(db: Session, banner, values, errors) -> dict:
    return {"banner": banner, "values": values, "errors": errors, "section": "banners", **lookups(db)}


@router.get("/banners/new")
def new_banner(request: Request, db: Session = Depends(get_db)):
    now = utcnow()
    values = {"placement": "hero", "cta_label": "Shop now", "bg_color": "#f5efe6", "accent_color": "#b4235a", "text_color": "#111111", "starts_at": now, "ends_at": now + timedelta(days=30), "is_active": True, "position": 1}
    return render(request, "admin/banner_form.html", banner_context(db, None, values, {}))


async def save_banner(request: Request, db: Session, banner: PromotionalBanner | None):
    raw = await request.form()
    data = form_data(raw)
    form, errors = parse_form(BannerForm, data)
    if errors:
        return render(request, "admin/banner_form.html", banner_context(db, banner, data, errors), status_code=400)
    if banner is None:
        banner = PromotionalBanner()
        db.add(banner)
    for key, value in form.model_dump().items():
        setattr(banner, key, value)
    upload = raw.get("image")
    if hasattr(upload, "read"):
        content = await upload.read()
        if content:
            try:
                banner.image_url = save_upload(content)
            except ImageError as exc:
                flash(request, str(exc), "error")
    if raw.get("remove_image"):
        banner.image_url = None
    db.commit()
    flash(request, "Banner saved.")
    return redirect(request, "/admin/banners")


@router.post("/banners/new")
async def create_banner(request: Request, db: Session = Depends(get_db)):
    return await save_banner(request, db, None)


@router.get("/banners/{banner_id}")
def edit_banner(request: Request, banner_id: int, db: Session = Depends(get_db)):
    banner = db.get(PromotionalBanner, banner_id)
    if banner is None:
        raise HTTPException(status_code=404)
    return render(request, "admin/banner_form.html", banner_context(db, banner, banner_values(banner), {}))


@router.post("/banners/{banner_id}")
async def update_banner(request: Request, banner_id: int, db: Session = Depends(get_db)):
    banner = db.get(PromotionalBanner, banner_id)
    if banner is None:
        raise HTTPException(status_code=404)
    return await save_banner(request, db, banner)


@router.post("/banners/{banner_id}/toggle")
def toggle_banner(request: Request, banner_id: int, db: Session = Depends(get_db)):
    banner = db.get(PromotionalBanner, banner_id)
    if banner is None:
        raise HTTPException(status_code=404)
    banner.is_active = not banner.is_active
    db.commit()
    flash(request, f"Banner {'activated' if banner.is_active else 'deactivated'}.")
    return redirect(request, "/admin/banners")


@router.post("/banners/{banner_id}/delete")
def delete_banner(request: Request, banner_id: int, db: Session = Depends(get_db)):
    banner = db.get(PromotionalBanner, banner_id)
    if banner is None:
        raise HTTPException(status_code=404)
    db.delete(banner)
    db.commit()
    flash(request, "Banner deleted.")
    return redirect(request, "/admin/banners")


@router.get("/promotions")
def promotions(request: Request, db: Session = Depends(get_db)):
    rows = list(db.scalars(select(Promotion).options(selectinload(Promotion.products), selectinload(Promotion.category)).order_by(Promotion.ends_at.desc())))
    return render(request, "admin/promotions.html", {"rows": rows, "now": utcnow(), "section": "promotions"})


def promotion_values(promo: Promotion) -> dict:
    keys = ("name", "headline", "description", "offer_type", "discount_percent", "category_id", "tag", "min_discount", "max_price", "coupon_code", "starts_at", "ends_at", "show_countdown", "is_active")
    values = {k: getattr(promo, k) for k in keys}
    values["product_ids"] = [p.id for p in promo.products]
    return values


def promotion_context(db: Session, promo, values, errors) -> dict:
    return {"promo": promo, "values": values, "errors": errors, "section": "promotions", **lookups(db)}


@router.get("/promotions/new")
def new_promotion(request: Request, db: Session = Depends(get_db)):
    now = utcnow()
    return render(request, "admin/promotion_form.html", promotion_context(db, None, {"offer_type": "collection", "starts_at": now, "ends_at": now + timedelta(days=14), "is_active": True, "product_ids": []}, {}))


async def save_promotion(request: Request, db: Session, promo: Promotion | None):
    data = form_data(await request.form(), multi=("product_ids",))
    form, errors = parse_form(PromotionForm, data)
    if errors:
        data["product_ids"] = [int(i) for i in data.get("product_ids", []) if str(i).isdigit()]
        return render(request, "admin/promotion_form.html", promotion_context(db, promo, data, errors), status_code=400)
    if promo is None:
        promo = Promotion(slug=unique_slug(db, Promotion, slugify(form.name)))
        db.add(promo)
    values = form.model_dump(exclude={"product_ids"})
    for key, value in values.items():
        setattr(promo, key, value)
    promo.products = list(db.scalars(select(Product).where(Product.id.in_(form.product_ids)))) if form.product_ids else []
    db.commit()
    flash(request, "Promotion saved.")
    return redirect(request, "/admin/promotions")


@router.post("/promotions/new")
async def create_promotion(request: Request, db: Session = Depends(get_db)):
    return await save_promotion(request, db, None)


def load_promotion(db: Session, promo_id: int) -> Promotion:
    promo = db.scalar(select(Promotion).options(selectinload(Promotion.products)).where(Promotion.id == promo_id))
    if promo is None:
        raise HTTPException(status_code=404)
    return promo


@router.get("/promotions/{promo_id}")
def edit_promotion(request: Request, promo_id: int, db: Session = Depends(get_db)):
    promo = load_promotion(db, promo_id)
    return render(request, "admin/promotion_form.html", promotion_context(db, promo, promotion_values(promo), {}))


@router.post("/promotions/{promo_id}")
async def update_promotion(request: Request, promo_id: int, db: Session = Depends(get_db)):
    return await save_promotion(request, db, load_promotion(db, promo_id))


@router.post("/promotions/{promo_id}/toggle")
def toggle_promotion(request: Request, promo_id: int, db: Session = Depends(get_db)):
    promo = load_promotion(db, promo_id)
    promo.is_active = not promo.is_active
    db.commit()
    flash(request, f"Promotion {'activated' if promo.is_active else 'deactivated'}.")
    return redirect(request, "/admin/promotions")


@router.get("/coupons")
def coupons(request: Request, db: Session = Depends(get_db)):
    rows = list(db.scalars(select(Coupon).options(selectinload(Coupon.category), selectinload(Coupon.products)).order_by(Coupon.valid_until.desc())))
    discounts = dict(db.execute(select(CouponUsage.coupon_id, func.sum(CouponUsage.discount_amount)).group_by(CouponUsage.coupon_id)).all())
    return render(request, "admin/coupons.html", {"rows": rows, "discounts": discounts, "now": utcnow(), "section": "coupons"})


def coupon_values(coupon: Coupon) -> dict:
    keys = ("code", "title", "description", "discount_type", "discount_value", "max_discount", "min_cart_value", "first_order_only", "category_id", "valid_from", "valid_until", "usage_limit", "is_active", "is_public")
    values = {k: getattr(coupon, k) for k in keys}
    values["product_ids"] = [p.id for p in coupon.products]
    return values


def coupon_context(db: Session, coupon, values, errors) -> dict:
    return {"coupon": coupon, "values": values, "errors": errors, "section": "coupons", **lookups(db)}


@router.get("/coupons/new")
def new_coupon(request: Request, db: Session = Depends(get_db)):
    now = utcnow()
    return render(request, "admin/coupon_form.html", coupon_context(db, None, {"discount_type": "percent", "min_cart_value": 0, "valid_from": now, "valid_until": now + timedelta(days=30), "is_active": True, "is_public": True, "product_ids": []}, {}))


async def save_coupon(request: Request, db: Session, coupon: Coupon | None):
    data = form_data(await request.form(), multi=("product_ids",))
    form, errors = parse_form(CouponForm, data)
    if not errors:
        clash = select(Coupon.id).where(Coupon.code == form.code)
        if coupon is not None:
            clash = clash.where(Coupon.id != coupon.id)
        if db.scalar(clash):
            errors = {"code": "This code already exists."}
    if errors:
        data["product_ids"] = [int(i) for i in data.get("product_ids", []) if str(i).isdigit()]
        return render(request, "admin/coupon_form.html", coupon_context(db, coupon, data, errors), status_code=400)
    if coupon is None:
        coupon = Coupon()
        db.add(coupon)
    for key, value in form.model_dump(exclude={"product_ids"}).items():
        setattr(coupon, key, value)
    coupon.products = list(db.scalars(select(Product).where(Product.id.in_(form.product_ids)))) if form.product_ids else []
    db.commit()
    flash(request, f"Coupon {coupon.code} saved.")
    return redirect(request, "/admin/coupons")


@router.post("/coupons/new")
async def create_coupon(request: Request, db: Session = Depends(get_db)):
    return await save_coupon(request, db, None)


def load_coupon(db: Session, coupon_id: int) -> Coupon:
    coupon = db.scalar(select(Coupon).options(selectinload(Coupon.products)).where(Coupon.id == coupon_id))
    if coupon is None:
        raise HTTPException(status_code=404)
    return coupon


@router.get("/coupons/{coupon_id}")
def edit_coupon(request: Request, coupon_id: int, db: Session = Depends(get_db)):
    coupon = load_coupon(db, coupon_id)
    return render(request, "admin/coupon_form.html", coupon_context(db, coupon, coupon_values(coupon), {}))


@router.post("/coupons/{coupon_id}")
async def update_coupon(request: Request, coupon_id: int, db: Session = Depends(get_db)):
    return await save_coupon(request, db, load_coupon(db, coupon_id))


@router.post("/coupons/{coupon_id}/toggle")
def toggle_coupon(request: Request, coupon_id: int, db: Session = Depends(get_db)):
    coupon = load_coupon(db, coupon_id)
    coupon.is_active = not coupon.is_active
    db.commit()
    flash(request, f"Coupon {coupon.code} {'activated' if coupon.is_active else 'deactivated'}.")
    return redirect(request, "/admin/coupons")


@router.get("/orders")
def orders(request: Request, status: str = "", db: Session = Depends(get_db)):
    stmt = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc()).limit(200)
    if status in ORDER_STATUSES:
        stmt = stmt.where(Order.status == status)
    return render(request, "admin/orders.html", {"rows": list(db.scalars(stmt)), "status": status, "statuses": ORDER_STATUSES, "section": "orders"})


@router.get("/orders/{order_id}")
def order_detail(request: Request, order_id: int, db: Session = Depends(get_db)):
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=404)
    banner = db.get(PromotionalBanner, order.banner_id) if order.banner_id else None
    return render(request, "admin/order_detail.html", {"order": order, "banner": banner, "statuses": ORDER_STATUSES, "section": "orders"})


@router.post("/orders/{order_id}/status")
async def order_status(request: Request, order_id: int, db: Session = Depends(get_db)):
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=404)
    status = (await request.form()).get("status")
    if status not in ORDER_STATUSES:
        flash(request, "Choose a valid status.", "error")
        return redirect(request, f"/admin/orders/{order_id}")
    if status == "cancelled" and order.status != "cancelled":
        for item in order.items:
            variant = db.get(ProductVariant, item.variant_id) if item.variant_id else None
            if variant is not None:
                variant.stock += item.quantity
    elif order.status == "cancelled" and status != "cancelled":
        flash(request, "A cancelled order cannot be reopened.", "error")
        return redirect(request, f"/admin/orders/{order_id}")
    order.status = status
    db.commit()
    flash(request, f"Order {order.number} marked {status}.")
    return redirect(request, f"/admin/orders/{order_id}")


@router.get("/inventory")
def inventory(request: Request, q: str = "", low: str = "", db: Session = Depends(get_db)):
    stmt = select(ProductVariant).options(selectinload(ProductVariant.product)).join(Product).order_by(ProductVariant.stock, Product.name).limit(400)
    if q:
        stmt = stmt.where(or_(Product.name.ilike(f"%{q}%"), ProductVariant.sku.ilike(f"%{q}%")))
    if low:
        stmt = stmt.where(ProductVariant.stock <= LOW_STOCK)
    return render(request, "admin/inventory.html", {"rows": list(db.scalars(stmt)), "q": q, "low": low, "low_stock": LOW_STOCK, "section": "inventory"})


@router.get("/performance")
def performance(request: Request, db: Session = Depends(get_db)):
    banner_orders = {row[0]: (row[1], row[2]) for row in db.execute(select(Order.banner_id, func.count(Order.id), func.sum(Order.total)).where(Order.banner_id.is_not(None), Order.status != "cancelled").group_by(Order.banner_id))}
    banners = list(db.scalars(select(PromotionalBanner).options(selectinload(PromotionalBanner.promotion)).order_by(PromotionalBanner.clicks.desc())))
    coupon_rows = list(db.scalars(select(Coupon).order_by(Coupon.times_used.desc())))
    coupon_money = {row[0]: (row[1], row[2]) for row in db.execute(select(Order.coupon_code, func.sum(Order.coupon_discount), func.sum(Order.total)).where(Order.coupon_code.is_not(None), Order.status != "cancelled").group_by(Order.coupon_code))}
    campaigns = list(db.execute(select(Order.campaign, func.count(Order.id), func.sum(Order.total)).where(Order.campaign.is_not(None), Order.status != "cancelled").group_by(Order.campaign).order_by(func.count(Order.id).desc())))
    viewed = list(db.scalars(select(Product).order_by(Product.view_count.desc()).limit(8)))
    sold = list(db.scalars(select(Product).order_by(Product.sold_count.desc()).limit(8)))
    return render(request, "admin/performance.html", {"banners": banners, "banner_orders": banner_orders, "coupons": coupon_rows, "coupon_money": coupon_money, "campaigns": campaigns, "viewed": viewed, "sold": sold, "section": "performance"})
