import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.database import engine
from app.core.exceptions import AppException
from app.modules import models as _all_models  # noqa: F401
from app.modules.router import api_router

logger = logging.getLogger(f"{settings.APP_NAME}.main")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # shared async resources (httpx.AsyncClient etc.) are created here and kept in app.state
    yield
    await engine.dispose()


app = FastAPI(
    title="ShiftLoad API",
    version="0.1.0",
    description="Load planning for a microgrid (REST, JSON, /api/v1).",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppException)
async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, **exc.extra})


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_: Request, exc: IntegrityError) -> JSONResponse:
    logger.warning("integrity error: %s", exc.orig)
    return JSONResponse(status_code=409, content={"detail": "Conflict with existing data"})


app.include_router(api_router)
