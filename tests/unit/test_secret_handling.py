"""Secret-handling review: credentials must not leak into public payloads."""

from crawlforge.core.config import Settings
from crawlforge.proxies import (
    ProxyCreate,
    ProxyCredentials,
    ProxyManager,
    redact_proxy_url,
)


def test_public_proxy_payload_has_no_secret_fields() -> None:
    manager = ProxyManager(settings=Settings(APP_ENV="test"))
    public = manager.add_proxy(
        ProxyCreate(
            name="secure",
            host="10.1.2.3",
            port=8080,
            credentials=ProxyCredentials(username="agent", password="n3ver-log-me"),
        )
    )
    dumped = public.model_dump()
    serialized = public.model_dump_json()
    assert "password" not in dumped
    assert "username" not in dumped
    assert "n3ver-log-me" not in serialized
    assert "agent" not in serialized
    assert public.has_credentials is True


def test_redacted_url_never_contains_password() -> None:
    raw = "http://agent:n3ver-log-me@10.1.2.3:8080"
    redacted = redact_proxy_url(raw)
    assert "n3ver-log-me" not in redacted
    assert "***" in redacted
