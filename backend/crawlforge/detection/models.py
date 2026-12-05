"""Diagnostic classification models."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class DiagnosticCategory(enum.StrEnum):
    ACCESS_DENIED = "access_denied"
    RATE_LIMITED = "rate_limited"
    CHALLENGE_SUSPECTED = "challenge_suspected"
    TIMEOUT = "timeout"
    NETWORK_ERROR = "network_error"
    DNS_FAILURE = "dns_failure"
    UNEXPECTED_REDIRECT = "unexpected_redirect"
    EMPTY_RESPONSE = "empty_response"
    SERVER_ERROR = "server_error"
    CLIENT_ERROR = "client_error"
    SUCCESS = "success"
    UNKNOWN = "unknown"


# Conservative confidence guidance (documented for operators).
CONFIDENCE_RULES = {
    "exact_status_code": 0.9,
    "outcome_mapping": 0.8,
    "body_keyword_only": 0.55,
    "status_plus_body": 0.95,
    "structural_heuristic": 0.6,
}


SUGGESTED_NEXT_STEPS: dict[DiagnosticCategory, str] = {
    DiagnosticCategory.ACCESS_DENIED: (
        "Verify you have permission to access the target and review domain policy settings."
    ),
    DiagnosticCategory.RATE_LIMITED: (
        "Slow down requests for this domain and increase min_interval / reduce concurrency."
    ),
    DiagnosticCategory.CHALLENGE_SUSPECTED: (
        "Review site terms and configuration; do not attempt to bypass access controls."
    ),
    DiagnosticCategory.TIMEOUT: (
        "Increase timeout cautiously or check proxy/network health for the target domain."
    ),
    DiagnosticCategory.NETWORK_ERROR: (
        "Check connectivity, DNS, and proxy availability; inspect request event metadata."
    ),
    DiagnosticCategory.DNS_FAILURE: (
        "Confirm the hostname resolves and is allowed by CrawlForge URL safety policy."
    ),
    DiagnosticCategory.UNEXPECTED_REDIRECT: (
        "Inspect the redirect chain and confirm the final host is intended and permitted."
    ),
    DiagnosticCategory.EMPTY_RESPONSE: (
        "Confirm extraction selectors and whether the target returned an empty body."
    ),
    DiagnosticCategory.SERVER_ERROR: (
        "Retry later if appropriate; check whether the failure is transient (5xx)."
    ),
    DiagnosticCategory.CLIENT_ERROR: (
        "Review request headers/URL configuration; client errors are not retried by default."
    ),
    DiagnosticCategory.SUCCESS: "No action required.",
    DiagnosticCategory.UNKNOWN: "Inspect request events and response metadata for more signals.",
}


class DiagnosticFinding(BaseModel):
    """One classification result derived from observable signals."""

    category: DiagnosticCategory
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_summary: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    suggested_next_step: str


class DiagnosticEventRecord(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    request_event_id: uuid.UUID | None = None
    category: DiagnosticCategory
    confidence: float
    evidence_summary: str
    evidence: dict[str, Any] = Field(default_factory=dict)
    suggested_next_step: str
    created_at: datetime
