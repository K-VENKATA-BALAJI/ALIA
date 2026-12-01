"""Application factory. Run with:  uvicorn app.main:create_app --factory"""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.db import make_engine, make_session_factory
from app.deps import get_settings as settings_dep
from app.rate_limit import RateLimiter
from app.routers import assistant, auth, billing, cases, documents, laws
from app.services.llm import LLMClient, LLMError, LLMUnavailable, build_llm
from app.services.pdf_extractor import SUPPORTED_LANGUAGES, ocr_available

log = logging.getLogger(__name__)

_CSP = (
    "default-src 'self'; "
    "script-src 'self' https://checkout.razorpay.com; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https:; "
    "font-src 'self' data:; "
    "connect-src 'self' https://*.razorpay.com; "
    "frame-src https://*.razorpay.com; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


def _meta_router() -> APIRouter:
    router = APIRouter(tags=["meta"])

    @router.get("/health")
    def health(settings: Settings = Depends(settings_dep)) -> dict:
        return {"status": "ok", "ai_enabled": settings.ai_enabled, "ocr_available": ocr_available()}

    @router.get("/meta")
    def meta(settings: Settings = Depends(settings_dep)) -> dict:
        return {
            "languages": SUPPORTED_LANGUAGES,
            "max_upload_mb": settings.max_upload_mb,
            "max_pages": settings.max_pages,
            "ai_enabled": settings.ai_enabled,
        }

    return router


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = FastAPI(
        title="ALIA API",
        version="1.0.0",
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
    )
    app.state.settings = settings
    app.state.session_factory = make_session_factory(make_engine(settings.database_url))
    app.state.llm = llm or build_llm(settings)
    app.state.rate_limiter = RateLimiter()

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE"],
            allow_headers=["Content-Type"],
        )

    @app.middleware("http")
    async def guard_and_secure(request: Request, call_next):
        # Reject oversized bodies before they are read (the upload limit plus multipart overhead).
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > settings.max_upload_bytes + 1024 * 1024:
            return JSONResponse({"detail": f"Files must be under {settings.max_upload_mb} MB."}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = _CSP
        if settings.cookie_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(LLMError)
    async def llm_error_handler(_: Request, exc: LLMError) -> JSONResponse:
        code = 503 if isinstance(exc, LLMUnavailable) else 502
        return JSONResponse({"detail": str(exc)}, status_code=code)

    for router in (auth.router, cases.router, documents.router, assistant.router, laws.router, billing.router):
        app.include_router(router, prefix="/api")
    app.include_router(_meta_router(), prefix="/api")

    if settings.frontend_dist:
        _mount_frontend(app, settings.frontend_dist)
    return app


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built React app with SPA fallback (single-origin deployment)."""
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        log.warning("FRONTEND_DIST=%s has no index.html; frontend not served.", dist)
        return
    if (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist):
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
