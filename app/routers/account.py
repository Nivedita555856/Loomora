from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Order, User
from app.schemas.forms import ProfileForm, parse_form
from app.utils.security import require_user
from app.utils.web import flash, redirect, render

router = APIRouter(prefix="/account")


@router.get("")
def profile(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    recent = list(db.scalars(select(Order).options(selectinload(Order.items)).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(3)))
    return render(request, "account/profile.html", {"values": {}, "errors": {}, "recent": recent})


@router.post("")
async def update_profile(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    data = dict(await request.form())
    form, errors = parse_form(ProfileForm, data)
    if errors:
        return render(request, "account/profile.html", {"values": data, "errors": errors, "recent": []}, status_code=400)
    for field, value in form.model_dump().items():
        setattr(user, field, value)
    db.commit()
    flash(request, "Profile updated.")
    return redirect(request, "/account")


@router.get("/orders")
def orders(request: Request, user: User = Depends(require_user), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(Order).options(selectinload(Order.items)).where(Order.user_id == user.id).order_by(Order.created_at.desc())))
    return render(request, "account/orders.html", {"orders": rows})


@router.get("/orders/{number}")
def order_detail(request: Request, number: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).options(selectinload(Order.items)).where(Order.number == number, Order.user_id == user.id))
    if order is None:
        raise HTTPException(status_code=404)
    return render(request, "account/order_detail.html", {"order": order})
