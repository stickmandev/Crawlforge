"""Consistent API error responses."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from crawlforge.core.exceptions import CrawlForgeError, NotFoundError, ValidationError


class ErrorBody(BaseModel):
    error: str
    code: str
    detail: str | None = None


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(NotFoundError)
    async def not_found_handler(_request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=ErrorBody(error=exc.message, code=exc.code).model_dump(),
        )

    @app.exception_handler(ValidationError)
    async def validation_handler(_request: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=ErrorBody(error=exc.message, code=exc.code).model_dump(),
        )

    @app.exception_handler(CrawlForgeError)
    async def domain_handler(_request: Request, exc: CrawlForgeError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=ErrorBody(error=exc.message, code=exc.code).model_dump(),
        )
