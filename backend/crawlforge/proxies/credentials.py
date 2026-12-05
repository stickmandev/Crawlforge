"""Credential storage and redaction helpers.

Secrets are kept in a process-local store keyed by opaque references.
Public models and logs never receive plaintext passwords.
"""

from __future__ import annotations

import re
import uuid
from urllib.parse import quote

from crawlforge.proxies.models import ProxyCredentials, ProxyRecord


class InMemorySecretStore:
    """Ephemeral credential store suitable for tests and single-process runs."""

    def __init__(self) -> None:
        self._secrets: dict[str, ProxyCredentials] = {}

    def put(self, credentials: ProxyCredentials) -> str:
        if credentials.is_empty():
            msg = "cannot store empty credentials"
            raise ValueError(msg)
        reference = f"cred_{uuid.uuid4().hex}"
        self._secrets[reference] = credentials.model_copy(deep=True)
        return reference

    def get(self, reference: str) -> ProxyCredentials | None:
        value = self._secrets.get(reference)
        return value.model_copy(deep=True) if value else None

    def delete(self, reference: str) -> None:
        self._secrets.pop(reference, None)

    def clear(self) -> None:
        self._secrets.clear()


_USERINFO_RE = re.compile(r"(://[^:/@]+:)([^@/]+)(@)")


def redact_proxy_url(proxy_url: str) -> str:
    """Replace password in a proxy URL with ``***`` for safe logging."""
    return _USERINFO_RE.sub(r"\1***\3", proxy_url)


def build_proxy_url(record: ProxyRecord, credentials: ProxyCredentials | None = None) -> str:
    """Build an HTTPX/Playwright-compatible proxy URL.

    Credentials are embedded only when provided; the result must not be logged
    without passing through ``redact_proxy_url``.
    """
    auth = ""
    if credentials and not credentials.is_empty():
        user = quote(credentials.username or "", safe="")
        password = quote(credentials.password or "", safe="")
        auth = f"{user}:{password}@"
    return f"{record.scheme}://{auth}{record.host}:{record.port}"
