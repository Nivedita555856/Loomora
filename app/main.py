import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.config import BASE_DIR, settings
from app.database import SessionLocal
from app.routers import account, admin, auth, cart, categories, checkout, coupons, images, pages, products, promotions
from app.utils.security import LoginRequired, current_user
from app.utils.web import render

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("loomora")

if settings.secret_key == "dev-secret-change-me":
    logger.warning("SECRET_KEY is not set. Set it in .env before deploying.")

app = FastAPI(title=settings.app_name, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="loomora_session",
    max_age=60 * 60 * 24 * 30,
    same_site="lax",
    https_only=settings.https_only_cookies,
)
settings.upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")

for module in (pages, images, products, categories, promotions, cart, coupons, checkout, auth, account, admin):
    app.include_router(module.router)


def error_page(request: Request, status_code: int, title: str, message: str):
    db = SessionLocal()
    request.state.db = db
    request.state.price_book = None
    try:
        current_user(request, db)
        return render(request, "error.html", {"code": status_code, "title": title, "message": message}, status_code=status_code)
    except Exception:
        logger.exception("Error page failed to render")
        return HTMLResponse(f"<h1>{title}</h1><p>{message}</p>", status_code=status_code)
    finally:
        db.close()


@app.exception_handler(LoginRequired)
async def login_required(request: Request, exc: LoginRequired):
    return RedirectResponse(f"/login?next={exc.next_url}", status_code=303)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return error_page(request, 404, "Page not found", "The page you are looking for has moved or no longer exists.")
    if exc.status_code == 403:
        return error_page(request, 403, "Access denied", "You do not have permission to view this page.")
    return error_page(request, exc.status_code, "Something went wrong", str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return error_page(request, 400, "Invalid request", "Some of the information sent was not valid. Please go back and try again.")


@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return error_page(request, 500, "Something went wrong", "We could not complete that request. Please try again in a moment.")
