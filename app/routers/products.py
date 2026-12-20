from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product, ProductReview, User
from app.schemas.forms import ReviewForm, parse_form
from app.services import product_service, promotion_service
from app.services import recommender
from app.services.product_service import SORTS, Filters, to_decimal
from app.utils.privacy import clean_search_term
from app.utils.security import current_user
from app.utils.web import flash, redirect, render, track

router = APIRouter(dependencies=[Depends(current_user)])


def read_filters(request: Request) -> Filters:
    qp = request.query_params
    try:
        page = int(qp.get("page", "1"))
    except ValueError:
        page = 1
    sort = qp.get("sort", "popular")
    return Filters(
        q=(qp.get("q") or "").strip()[:80],
        min_price=to_decimal(qp.get("min_price")),
        max_price=to_decimal(qp.get("max_price")),
        sizes=[s for s in qp.getlist("size") if s][:10],
        colors=[c for c in qp.getlist("color") if c][:10],
        category=(qp.get("cat") or "").strip()[:80],
        sort=sort if sort in SORTS else "popular",
        page=page,
    )


def listing(request: Request, db: Session, base_clause, context: dict, filters: Filters | None = None):
    filters = filters or read_filters(request)
    result = product_service.list_products(db, base_clause, filters)
    if context.get("page_kind") == "search" and filters.page == 1:
        track(request, "search_performed", search_term=clean_search_term(filters.q), results_count=result["total"])
    params = [(k, v) for k, v in request.query_params.multi_items() if k != "page"]
    context.update(result)
    context.update({"filters": filters, "sorts": SORTS, "query_params": params})
    return render(request, "products/list.html", context)


@router.get("/shop")
def shop(request: Request, db: Session = Depends(get_db)):
    return listing(request, db, None, {"title": "All products", "subtitle": "Browse the full Loomora collection", "page_kind": "shop"})


@router.get("/search")
def search(request: Request, db: Session = Depends(get_db)):
    filters = read_filters(request)
    if not filters.q:
        return redirect(request, "/shop")
    return listing(request, db, None, {"title": f"Results for “{filters.q}”", "subtitle": "", "page_kind": "search"}, filters)


@router.get("/search/suggest")
def suggest(request: Request, q: str = "", db: Session = Depends(get_db)):
    q = q.strip()[:80]
    products = product_service.suggestions(db, q) if len(q) >= 2 else []
    return render(request, "partials/suggestions.html", {"suggestions": products, "q": q})


@router.get("/p/{slug}")
def product_detail(request: Request, slug: str, db: Session = Depends(get_db)):
    product = product_service.get_by_slug(db, slug)
    if product is None:
        raise HTTPException(status_code=404)
    db.execute(update(Product).where(Product.id == product.id).values(view_count=Product.view_count + 1))
    db.commit()
    info = promotion_service.price_book(request, db).of(product)
    track(request, "product_view", product_id=product.id, product_name=product.name, category=product.category.slug,
          style=product.style.slug if product.style else None, price=float(info.price), mrp=float(info.mrp),
          discount_percent=info.discount_percent, deal=info.deal.slug if info.deal else None, bogo=bool(info.bogo))
    colors = product.colors
    selected = request.query_params.get("color")
    if selected not in [c for c, _ in colors]:
        in_stock = [v.color for v in product.variants if v.stock > 0]
        selected = in_stock[0] if in_stock else (colors[0][0] if colors else None)
    stock = {f"{v.size}|{v.color}": v.stock for v in product.variants}
    look = recommender.complete_the_look(db, product)
    if look:
        track(request, "recommendation_viewed", widget="complete_the_look", product_name=product.name, count=len(look))
    user: User | None = request.state.user
    can_review = user is not None and db.scalar(select(ProductReview.id).where(ProductReview.product_id == product.id, ProductReview.user_id == user.id)) is None
    context = {
        "product": product,
        "selected_color": selected,
        "sizes": product_service.size_sorted(product.variants),
        "stock_map": stock,
        "gallery": {c: [{"url": i.url, "alt": i.alt} for i in product.images_for(c)] for c, _ in colors},
        "related": product_service.related(db, product),
        "look": look,
        "can_review": can_review,
    }
    return render(request, "products/detail.html", context)


@router.post("/p/{slug}/reviews")
async def add_review(request: Request, slug: str, db: Session = Depends(get_db)):
    user: User | None = request.state.user
    product = product_service.get_by_slug(db, slug)
    if product is None:
        raise HTTPException(status_code=404)
    if user is None:
        flash(request, "Please sign in to write a review.", "error")
        return redirect(request, f"/login?next=/p/{slug}")
    form, errors = parse_form(ReviewForm, dict(await request.form()))
    if errors:
        flash(request, "Please add a rating, a title and a short review.", "error")
        return redirect(request, f"/p/{slug}#reviews")
    exists = db.scalar(select(ProductReview.id).where(ProductReview.product_id == product.id, ProductReview.user_id == user.id))
    if exists:
        flash(request, "You have already reviewed this product.", "error")
        return redirect(request, f"/p/{slug}#reviews")
    db.add(ProductReview(product_id=product.id, user_id=user.id, author_name=user.name.split()[0], rating=form.rating, title=form.title, body=form.body))
    db.flush()
    product_service.refresh_rating(db, product)
    db.commit()
    track(request, "review_submitted", product_id=product.id, rating=form.rating)
    flash(request, "Thanks! Your review is live.")
    return redirect(request, f"/p/{slug}#reviews")


@router.get("/vibe/{slug}")
def vibe(request: Request, slug: str, auto: int = 0, db: Session = Depends(get_db)):
    if slug not in recommender.VIBES:
        raise HTTPException(status_code=404)
    picks = recommender.vibe_picks(db, slug)
    if not auto:
        track(request, "style_selected", style=recommender.VIBES[slug][0], results_count=len(picks))
    return render(request, "partials/vibe_results.html", {"picks": picks, "vibe": slug, "vibe_name": recommender.VIBES[slug][0]})
