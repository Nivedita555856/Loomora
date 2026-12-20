import json
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import BASE_DIR, settings

IST = timezone(timedelta(hours=5, minutes=30))
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))


def money(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def inr(value: Any) -> str:
    amount = money(value)
    negative = amount < 0
    amount = abs(amount)
    rupees = int(amount)
    paise = int((amount - rupees) * 100)
    digits = str(rupees)
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups) + "," + tail
    text = f"₹{digits}" + (f".{paise:02d}" if paise else "")
    return f"-{text}" if negative else text


def ist(value: datetime | None, fmt: str = "%d %b %Y, %I:%M %p") -> str:
    if value is None:
        return ""
    return value.replace(tzinfo=UTC).astimezone(IST).strftime(fmt)


def iso_utc(value: datetime | None) -> str:
    return value.replace(tzinfo=UTC).isoformat().replace("+00:00", "Z") if value else ""


def local_input(value: datetime | None) -> str:
    return value.replace(tzinfo=UTC).astimezone(IST).strftime("%Y-%m-%dT%H:%M") if value else ""


templates.env.filters["inr"] = inr
templates.env.filters["ist"] = ist
templates.env.filters["iso_utc"] = iso_utc
templates.env.filters["local_input"] = local_input
templates.env.globals["settings"] = settings


def track(request: Request, name: str, **props: Any) -> None:
    events = getattr(request.state, "zl_events", None)
    if events is None:
        events = []
        request.state.zl_events = events
    events.append({"name": name, "props": {k: v for k, v in props.items() if v is not None}})


def flash(request: Request, message: str, kind: str = "success") -> None:
    request.session.setdefault("flash", [])
    request.session["flash"] = request.session["flash"] + [{"message": message, "kind": kind}]


def is_htmx(request: Request) -> bool:
    return request.headers.get("HX-Request") == "true"


def _base_context(request: Request) -> dict[str, Any]:
    from app.services import cart_service, promotion_service

    db = getattr(request.state, "db", None)
    user = getattr(request.state, "user", None)
    ctx: dict[str, Any] = {"request": request, "user": user, "cart_count": 0, "wishlist_ids": set(), "prices": None}
    if db is not None:
        ctx["cart_count"] = cart_service.count_items(db, request, user)
        ctx["wishlist_ids"] = cart_service.wishlist_product_ids(db, request, user)
        ctx["prices"] = promotion_service.price_book(request, db)
    return ctx


def render(request: Request, template: str, context: dict[str, Any] | None = None, status_code: int = 200) -> HTMLResponse:
    ctx = _base_context(request)
    ctx.update(context or {})
    events = list(getattr(request.state, "zl_events", []) or [])
    if is_htmx(request):
        response = templates.TemplateResponse(request, template, ctx, status_code=status_code)
        trigger: dict[str, Any] = {}
        if events:
            trigger["zlens"] = events
        toasts = request.session.pop("flash", [])
        if toasts:
            trigger["toast"] = toasts
        trigger["cartCount"] = ctx["cart_count"]
        trigger["wishCount"] = len(ctx["wishlist_ids"])
        response.headers["HX-Trigger"] = json.dumps(trigger)
        return response
    ctx["flashes"] = request.session.pop("flash", [])
    ctx["zl_events"] = request.session.pop("zl_events", []) + events
    return templates.TemplateResponse(request, template, ctx, status_code=status_code)


def redirect(request: Request, url: str) -> Response:
    events = list(getattr(request.state, "zl_events", []) or [])
    if events:
        request.session["zl_events"] = request.session.get("zl_events", []) + events
        request.state.zl_events = []
    if is_htmx(request):
        return Response(status_code=204, headers={"HX-Redirect": url})
    return RedirectResponse(url, status_code=303)
