"""Job orchestration and concurrency control."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from crawlforge.orchestration.models import (
    DomainPolicy,
    JobCreate,
    JobPublic,
    RequestEventRecord,
    RetryPolicy,
)

if TYPE_CHECKING:
    from crawlforge.orchestration.orchestrator import JobOrchestrator

__all__ = [
    "DomainPolicy",
    "JobCreate",
    "JobOrchestrator",
    "JobPublic",
    "RequestEventRecord",
    "RetryPolicy",
]


def __getattr__(name: str) -> Any:
    if name == "JobOrchestrator":
        from crawlforge.orchestration.orchestrator import JobOrchestrator

        return JobOrchestrator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
