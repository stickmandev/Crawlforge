"""Unit tests for credential storage and redaction."""

import uuid
from datetime import UTC, datetime

import pytest

from crawlforge.proxies.credentials import (
    InMemorySecretStore,
    build_proxy_url,
    redact_proxy_url,
)
from crawlforge.proxies.models import ProxyCredentials, ProxyRecord


def test_secret_store_roundtrip() -> None:
    store = InMemorySecretStore()
    ref = store.put(ProxyCredentials(username="u", password="s3cret"))
    loaded = store.get(ref)
    assert loaded is not None
    assert loaded.username == "u"
    assert loaded.password == "s3cret"
    store.delete(ref)
    assert store.get(ref) is None


def test_secret_store_rejects_empty() -> None:
    store = InMemorySecretStore()
    with pytest.raises(ValueError):
        store.put(ProxyCredentials())


def test_redact_proxy_url() -> None:
    url = "http://user:s3cret@10.0.0.1:8080"
    assert redact_proxy_url(url) == "http://user:***@10.0.0.1:8080"
    assert "s3cret" not in redact_proxy_url(url)


def test_build_proxy_url_with_and_without_credentials() -> None:
    record = ProxyRecord(
        id=uuid.uuid4(),
        name="p1",
        scheme="http",
        host="proxy.example",
        port=8080,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    assert build_proxy_url(record) == "http://proxy.example:8080"
    with_auth = build_proxy_url(record, ProxyCredentials(username="u", password="p@ss"))
    assert with_auth.startswith("http://u:p%40ss@proxy.example:8080")
