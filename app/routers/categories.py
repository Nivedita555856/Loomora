from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, Product
from app.routers.products import listing
from app.services import promotion_service
from app.utils.security import current_user
from app.utils.web import track

router = APIRouter(dependencies=[Depends(current_user)])


@router.get("/c/{slug}")
def category_page(request: Request, slug: str, db: Session = Depends(get_db)):
    category = db.scalar(select(Category).where(Category.slug == slug, Category.is_active.is_(True)))
    if category is None:
        raise HTTPException(status_code=404)
    banners = [
        b for b in promotion_service.active_banners(db, "category")
        if (b.promotion and b.promotion.category_id == category.id) or b.category_id == category.id
    ]
    promotion_service.record_impressions(db, banners)
    if request.query_params.get("page", "1") == "1":
        track(request, "category_selected", category=category.slug, category_type=category.kind)
    clause = or_(Product.category_id == category.id, Product.style_id == category.id)
    return listing(request, db, clause, {"title": category.name, "subtitle": category.tagline or "", "page_kind": "category", "category": category, "category_banners": banners})
