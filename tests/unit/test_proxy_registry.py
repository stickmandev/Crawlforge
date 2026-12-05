"""Unit tests for proxy registry (add/list/remove without leaking secrets)."""

import pytest

from crawlforge.core.exceptions import NotFoundError, ValidationError
from crawlforge.proxies.models import ProxyCreate, ProxyCredentials
from crawlforge.proxies.registry import ProxyRegistry


def test_add_and_list_without_secrets() -> None:
    registry = ProxyRegistry()
    public = registry.add(
        ProxyCreate(
            name="edge-1",
            host="10.0.0.2",
            port=3128,
            credentials=ProxyCredentials(username="user", password="hunter2"),
        )
    )
    assert public.has_credentials is True
    dumped = public.model_dump()
    assert "password" not in dumped
    assert "hunter2" not in str(dumped)

    listed = registry.list_public()
    assert len(listed) == 1
    assert listed[0].name == "edge-1"
    assert "hunter2" not in listed[0].model_dump_json()


def test_duplicate_name_rejected() -> None:
    registry = ProxyRegistry()
    registry.add(ProxyCreate(name="dup", host="1.1.1.1", port=8080))
    with pytest.raises(ValidationError):
        registry.add(ProxyCreate(name="dup", host="2.2.2.2", port=8080))


def test_remove_deletes_secrets() -> None:
    registry = ProxyRegistry()
    public = registry.add(
        ProxyCreate(
            name="tmp",
            host="1.1.1.1",
            port=8080,
            credentials=ProxyCredentials(username="u", password="p"),
        )
    )
    record = registry.get(public.id)
    assert record.credential_reference is not None
    ref = record.credential_reference
    registry.remove(public.id)
    assert registry.secret_store.get(ref) is None
    with pytest.raises(NotFoundError):
        registry.get(public.id)


def test_set_enabled() -> None:
    registry = ProxyRegistry()
    public = registry.add(ProxyCreate(name="toggle", host="1.1.1.1", port=8080))
    updated = registry.set_enabled(public.id, False)
    assert updated.enabled is False
