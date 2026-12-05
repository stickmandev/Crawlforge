"""Shared scrape request and result models."""

from __future__ import annotations

import enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class OutcomeCategory(enum.StrEnum):
    """Structured outcome categories for scrape attempts."""

    SUCCESS = "success"
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    HTTP_CLIENT_ERROR = "http_client_error"
    HTTP_SERVER_ERROR = "http_server_error"
    BROWSER_ERROR = "browser_error"
    INVALID_URL = "invalid_url"
    BLOCKED_URL = "blocked_url"
    EXTRACTION_ERROR = "extraction_error"


class ExtractionConfig(BaseModel):
    """Explicit extraction configuration applied to a response body."""

    css_selectors: dict[str, str] = Field(
        default_factory=dict,
        description="Map of field name -> CSS selector. First match text is extracted.",
    )
    attribute_selectors: dict[str, tuple[str, str]] = Field(
        default_factory=dict,
        description="Map of field name -> (CSS selector, attribute name).",
    )
    include_body_text: bool = Field(
        default=False,
        description="When true, include truncated body text on the result.",
    )
    max_body_chars: int = Field(default=10_000, gt=0, le=1_000_000)


class ScrapeRequest(BaseModel):
    """Input for a single scrape operation."""

    url: str
    method: Literal["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    headers: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: float | None = Field(default=None, gt=0)
    follow_redirects: bool = True
    extraction: ExtractionConfig | None = None
    proxy_url: str | None = None
    body: str | bytes | None = None

    @field_validator("url")
    @classmethod
    def url_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            msg = "url must not be blank"
            raise ValueError(msg)
        return cleaned


class ScrapeResult(BaseModel):
    """Consistent result shape across HTTP and browser engines."""

    engine: Literal["http", "browser"]
    requested_url: str
    final_url: str | None = None
    status_code: int | None = None
    outcome: OutcomeCategory
    duration_ms: float
    content_type: str | None = None
    response_headers: dict[str, str] = Field(default_factory=dict)
    body_text: str | None = None
    extracted: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.outcome == OutcomeCategory.SUCCESS
