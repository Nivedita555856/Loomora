from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Promotion, PromotionalBanner
from app.routers.products import listing
from app.services import promotion_service
from app.utils.security import current_user
from app.utils.web import redirect, render, track

router = APIRouter(dependencies=[Depends(current_user)])


@router.get("/deals")
def deals(request: Request, db: Session = Depends(get_db)):
    return render(request, "deals.html", {"promotions": promotion_service.active_promotions(db)})


@router.get("/deals/{slug}")
def promotion_page(request: Request, slug: str, db: Session = Depends(get_db)):
    promo = db.scalar(select(Promotion).where(Promotion.slug == slug))
    if promo is None:
        raise HTTPException(status_code=404)
    if not promotion_service.is_live(promo):
        return render(request, "promotion_ended.html", {"promo": promo}, status_code=410)
    if request.query_params.get("page", "1") == "1":
        track(request, "promotion_viewed", promotion_id=promo.slug, promotion_name=promo.name, offer_type=promo.offer_type)
    context = {"title": promo.name, "subtitle": promo.headline, "page_kind": "promotion", "promo": promo}
    return listing(request, db, promotion_service.promotion_filter(promo), context)


@router.get("/promo/{banner_id}")
def banner_click(request: Request, banner_id: int, db: Session = Depends(get_db)):
    banner = db.get(PromotionalBanner, banner_id)
    if banner is None:
        raise HTTPException(status_code=404)
    promotion_service.record_click(db, banner)
    request.session["campaign"] = banner.campaign
    request.session["banner_id"] = banner.id
    return redirect(request, banner.target_url)
