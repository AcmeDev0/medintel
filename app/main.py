"""
MedIntel AI — FastAPI Application.
Serves the web UI and API endpoints for the regulatory decision-support prototype.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.chat import router as chat_router
from app.api.checklists import router as checklist_router
from app.api.classify import router as classify_router
from app.api.discovery import router as discovery_router
from app.api.documents import router as documents_router
from app.api.fulltext import router as fulltext_router
from app.api.pilot import router as pilot_router
from app.api.projects import router as projects_router
from app.api.proposals import router as proposals_router
from app.api.reviews import router as review_router
from app.config import BASE_DIR, settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)

settings.check_runtime()
production = settings.APP_ENV.lower() in {"production", "prod"}
if production:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

# --- App Initialization ---
app = FastAPI(
    openapi_url=None if production else "/openapi.json",
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Regulatory decision-support prototype for medical devices and health AI.",
)

# --- Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach baseline security headers to all HTTP responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path in {"/research", "/workbench"}:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Prevent raw internal exception strings from leaking to clients."""
    logger.error("Unhandled %s on %s", type(exc).__name__, request.method)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )


# --- Static Files & Templates ---
static_dir = BASE_DIR / "static"
templates_dir = BASE_DIR / "templates"

static_dir.mkdir(parents=True, exist_ok=True)
(static_dir / "css").mkdir(parents=True, exist_ok=True)
(static_dir / "js").mkdir(parents=True, exist_ok=True)
(static_dir / "images").mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
templates = Jinja2Templates(directory=str(templates_dir))

# --- API Routes ---
# Composition root: routes validate HTTP inputs; services perform retrieval or
# evidence review. The server does not approve sources or embed files at startup.
app.include_router(chat_router, prefix="/api", tags=["Chat"])
app.include_router(checklist_router, prefix="/api", tags=["Checklists"])
app.include_router(classify_router, prefix="/api", tags=["Classification"])
app.include_router(documents_router, prefix="/api", tags=["Documents"])
app.include_router(review_router, prefix="/api", tags=["Expert review"])
app.include_router(pilot_router, prefix="/api", tags=["Research pilot"])
app.include_router(projects_router, prefix="/api", tags=["Workbench"])


app.include_router(fulltext_router, prefix="/api", tags=["Full-text research"])
app.include_router(proposals_router, prefix="/api", tags=["Proposals"])
app.include_router(discovery_router, prefix="/api", tags=["Research discovery"])


@app.get("/research", response_class=HTMLResponse)
async def discovery_page(request: Request):
    return templates.TemplateResponse(request, "research.html")


# --- Page Routes ---
@app.get("/workbench", response_class=HTMLResponse)
async def workbench_page(request: Request):
    return templates.TemplateResponse(request, "workbench.html")


@app.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    """Serve the landing page."""
    return templates.TemplateResponse(request, "index.html")


@app.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request):
    """Serve the chat interface."""
    return templates.TemplateResponse(request, "chat.html")


@app.get("/checklists", response_class=HTMLResponse)
async def checklists_page(request: Request):
    """Serve the compliance checklists page."""
    return templates.TemplateResponse(request, "checklists.html")


@app.get("/classify", response_class=HTMLResponse)
async def classify_page(request: Request):
    """Serve the device classification helper page."""
    return templates.TemplateResponse(request, "classify.html")


@app.get("/about", response_class=HTMLResponse)
async def about_page(request: Request):
    """Serve the about page."""
    return templates.TemplateResponse(request, "about.html")


# --- Health Check ---
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/ready")
def readiness():
    if settings.DATABASE_URL:
        try:
            from app.postgres import database
            with database(independent=True) as db:
                db.execute("SELECT id FROM imports LIMIT 0")
                if not db.execute("SELECT 1 FROM pg_extension WHERE extname='vector'").fetchone():
                    return JSONResponse({"status": "unavailable"}, status_code=503)
        except Exception:
            return JSONResponse({"status": "unavailable"}, status_code=503)
    return {"status": "ready"}
