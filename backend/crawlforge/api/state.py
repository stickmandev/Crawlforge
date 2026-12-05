"""Shared application state for API dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from crawlforge.core.config import Settings, get_settings
from crawlforge.detection.diagnostics import DiagnosticsService
from crawlforge.orchestration.orchestrator import JobOrchestrator
from crawlforge.proxies.manager import ProxyManager


@dataclass
class AppState:
    settings: Settings
    proxies: ProxyManager
    diagnostics: DiagnosticsService
    orchestrator: JobOrchestrator
    started: bool = False

    @classmethod
    def build(cls, settings: Settings | None = None) -> AppState:
        cfg = settings or get_settings()
        proxies = ProxyManager(settings=cfg)
        diagnostics = DiagnosticsService()
        orchestrator = JobOrchestrator(
            settings=cfg,
            proxy_manager=proxies,
            diagnostics=diagnostics,
        )
        return cls(
            settings=cfg,
            proxies=proxies,
            diagnostics=diagnostics,
            orchestrator=orchestrator,
        )


_state: AppState | None = None


def get_state() -> AppState:
    global _state
    if _state is None:
        _state = AppState.build()
    return _state


def set_state(state: AppState | None) -> None:
    global _state
    _state = state


def reset_state() -> None:
    set_state(None)
