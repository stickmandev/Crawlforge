"""SQLAlchemy ORM models matching the logical data model."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from crawlforge.persistence.database import Base

# JSONB on Postgres; plain JSON elsewhere (e.g. SQLite in tests).
JsonType = JSON().with_variant(JSONB(), "postgresql")
UUID = Uuid


class JobStatus(enum.StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobEngine(enum.StrEnum):
    HTTP = "http"
    BROWSER = "browser"


class ProxyStatus(enum.StrEnum):
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    QUARANTINED = "quarantined"


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    engine: Mapped[JobEngine] = mapped_column(
        Enum(JobEngine, name="job_engine", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=JobEngine.HTTP,
    )
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=JobStatus.PENDING,
    )
    configuration: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    request_events: Mapped[list[RequestEvent]] = relationship(back_populates="job")
    diagnostic_events: Mapped[list[DiagnosticEvent]] = relationship(back_populates="job")


class Proxy(Base):
    __tablename__ = "proxies"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    scheme: Mapped[str] = mapped_column(String(32), nullable=False, default="http")
    host: Mapped[str] = mapped_column(String(255), nullable=False)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    credential_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[ProxyStatus] = mapped_column(
        Enum(ProxyStatus, name="proxy_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=ProxyStatus.UNKNOWN,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    health_checks: Mapped[list[ProxyHealthCheck]] = relationship(back_populates="proxy")
    request_events: Mapped[list[RequestEvent]] = relationship(back_populates="proxy")


class RequestEvent(Base):
    __tablename__ = "request_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID,
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    proxy_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID,
        ForeignKey("proxies.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_url: Mapped[str] = mapped_column(Text, nullable=False)
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    outcome_category: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    duration_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JsonType,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    job: Mapped[Job] = relationship(back_populates="request_events")
    proxy: Mapped[Proxy | None] = relationship(back_populates="request_events")
    diagnostic_events: Mapped[list[DiagnosticEvent]] = relationship(back_populates="request_event")


class ProxyHealthCheck(Base):
    __tablename__ = "proxy_health_checks"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    proxy_id: Mapped[uuid.UUID] = mapped_column(
        UUID,
        ForeignKey("proxies.id", ondelete="CASCADE"),
        nullable=False,
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    failure_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False, default=dict)

    proxy: Mapped[Proxy] = relationship(back_populates="health_checks")


class DiagnosticEvent(Base):
    __tablename__ = "diagnostic_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID,
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    request_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID,
        ForeignKey("request_events.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    job: Mapped[Job] = relationship(back_populates="diagnostic_events")
    request_event: Mapped[RequestEvent | None] = relationship(back_populates="diagnostic_events")
