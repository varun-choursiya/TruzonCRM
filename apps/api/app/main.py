from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.db.seed import seed_initial_data
from app.db.session import SessionLocal, get_redis_client

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Ensure storage directories exist and default org/owner/pipeline stages are seeded.
    settings.storage_root.mkdir(parents=True, exist_ok=True)
    (settings.storage_root / "selfies").mkdir(parents=True, exist_ok=True)
    (settings.storage_root / "imports").mkdir(parents=True, exist_ok=True)
    try:
        with SessionLocal() as db:
            seed_initial_data(db)
    except Exception as exc:
        logger.warning("Startup seed skipped (run alembic upgrade head first): %s", exc)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check():
    db_ok = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    redis_ok = get_redis_client() is not None
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "redis": "connected" if redis_ok else "unavailable",
    }


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
