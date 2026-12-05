"""Proxy pool management."""

from crawlforge.proxies.credentials import InMemorySecretStore, build_proxy_url, redact_proxy_url
from crawlforge.proxies.manager import ProxyManager
from crawlforge.proxies.models import (
    HealthCheckRecord,
    HealthScoreBreakdown,
    ProxyCreate,
    ProxyCredentials,
    ProxyPublic,
    ProxyRecord,
    SelectionStrategy,
)
from crawlforge.proxies.selection import ProxySelector

__all__ = [
    "HealthCheckRecord",
    "HealthScoreBreakdown",
    "InMemorySecretStore",
    "ProxyCreate",
    "ProxyCredentials",
    "ProxyManager",
    "ProxyPublic",
    "ProxyRecord",
    "ProxySelector",
    "SelectionStrategy",
    "build_proxy_url",
    "redact_proxy_url",
]
