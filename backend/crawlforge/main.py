"""FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from crawlforge import __version__
from crawlforge.api.errors import register_exception_handlers
from crawlforge.api.routes import api_router
from crawlforge.api.state import get_state, reset_state
from crawlforge.core.config import get_settings
from crawlforge.core.logging import configure_logging, get_logger


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings)
    logger = get_logger(__name__)
    state = get_state()
    logger.info("crawlforge.startup", version=__version__, env=settings.app_env)
    await state.orchestrator.start()
    state.started = True
    try:
        yield
    finally:
        await state.orchestrator.stop(mark_interrupted=True)
        state.started = False
        logger.info("crawlforge.shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["http://localhost:3737"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()


def run() -> None:
    """CLI entrypoint for `crawlforge` console script."""
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "crawlforge.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.is_development,
    )


__all__ = ["app", "create_app", "reset_state", "run"]
