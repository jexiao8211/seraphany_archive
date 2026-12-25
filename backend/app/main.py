"""FastAPI application: the API under /api, uploaded photos, and the built website."""

import logging
import mimetypes
import threading
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.middleware.gzip import GZipMiddleware

from . import maintenance
from .config import settings
from .dependencies import DbSession
from .payments import PaymentError
from .routers import (
    admin,
    auth,
    messages,
    orders,
    payments,
    products,
    uploads,
)
from .routers import settings as shop_settings
from .schemas import MAX_IMAGES
from .storage import MAX_FILE_SIZE, PRODUCTS_DIR, PRODUCTS_URL

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

WEBHOOK_PATH = "/api/payments/webhook"
UPLOAD_PATH = "/api/upload/product-images"
MAX_BODY = 1024 * 1024
MAX_UPLOAD_BODY = (MAX_IMAGES + 1) * MAX_FILE_SIZE  # the photos and the form
CONTENT_POLICY = (
    "default-src 'self'; img-src 'self' https: data: blob:; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    stop = threading.Event()
    if settings.run_maintenance:
        threading.Thread(target=maintenance.run_forever, args=(stop,), daemon=True).start()
    yield
    stop.set()


app = FastAPI(
    title="Seraphany Archive",
    lifespan=lifespan,
    docs_url="/api/docs" if settings.debug else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if settings.debug else None,
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


def _refusal(request: Request) -> tuple[int, str] | None:
    """Why a request should not even be read, if it shouldn't."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    # Browsers say which site a request comes from. The login cookie must not work for others.
    origin = request.headers.get("origin")
    if origin and origin != settings.site_url and request.url.path != WEBHOOK_PATH:
        return status.HTTP_403_FORBIDDEN, "Requests from other sites are not allowed"
    length = request.headers.get("content-length", "")
    if "transfer-encoding" in request.headers or (length and not length.isdigit()):
        return status.HTTP_411_LENGTH_REQUIRED, "Say how long the request is"
    if int(length or 0) > (MAX_UPLOAD_BODY if request.url.path == UPLOAD_PATH else MAX_BODY):
        return status.HTTP_413_CONTENT_TOO_LARGE, "The request is too large"
    return None


@app.middleware("http")
async def protect(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response: Response
    if refusal := _refusal(request):
        response = JSONResponse({"detail": refusal[1]}, refusal[0])
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path != "/api/docs":  # the docs page loads its scripts from elsewhere
        response.headers["Content-Security-Policy"] = CONTENT_POLICY
    if settings.secure_cookies:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    elif request.url.path.startswith(("/assets/", PRODUCTS_URL)) and response.status_code == 200:
        # A changed file gets a new name.
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.exception_handler(RequestValidationError)
def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    """Say what is wrong without repeating the input: it may be a password, or not even text."""
    problem = error.errors()[0]
    field, message = problem["loc"][-1], problem["msg"].removeprefix("Value error, ")
    # Problems with the whole body or a list entry have no field name to show.
    if isinstance(field, str) and field not in ("body", "shipping_address"):
        message = f"{field.replace('_', ' ')}: {message}"
    return JSONResponse({"detail": message}, status.HTTP_422_UNPROCESSABLE_CONTENT)


@app.exception_handler(PaymentError)
def payment_error(request: Request, error: PaymentError) -> JSONResponse:
    log.error("Payment provider problem at %s: %s", request.url.path, error)
    return JSONResponse(
        {"detail": "The payment service did not answer. Please try again in a moment."},
        status.HTTP_502_BAD_GATEWAY,
    )


api = APIRouter(prefix="/api")
for module in (auth, products, orders, payments, uploads, messages, shop_settings, admin):
    api.include_router(module.router)


@api.get("/health", tags=["Health"])
def health_check(db: DbSession) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "healthy"}


@api.api_route(
    "/{path:path}",
    methods=["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
def unknown_api_address(path: str) -> None:
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")


app.include_router(api)

PRODUCTS_DIR.mkdir(parents=True, exist_ok=True)
mimetypes.add_type("image/webp", ".webp")  # Python 3.11 only knows it from the system
app.mount(PRODUCTS_URL, StaticFiles(directory=PRODUCTS_DIR), name="uploads")


def _serve_website(folder: Path) -> None:
    """Send the built site's files, and its one page for every other address."""
    root = folder.resolve()
    app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def website(path: str) -> FileResponse:
        file = root / "index.html"
        try:
            wanted = (root / path).resolve()
            if path and wanted.is_relative_to(root) and wanted.is_file():
                file = wanted
            elif Path(path).suffix:  # a missing picture or script, not a page
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
        except (OSError, ValueError):  # not a possible file name
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found") from None
        return FileResponse(file, headers={"Cache-Control": "no-cache"})


if settings.frontend_dir:
    _serve_website(settings.frontend_dir)
