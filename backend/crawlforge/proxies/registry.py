"""In-memory proxy registry with secret-safe public listing."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from crawlforge.core.exceptions import NotFoundError, ValidationError
from crawlforge.proxies.credentials import InMemorySecretStore
from crawlforge.proxies.models import (
    ProxyCreate,
    ProxyCredentials,
    ProxyPublic,
    ProxyRecord,
    to_public,
)


class ProxyRegistry:
    """Register, update, and remove proxy configurations."""

    def __init__(self, secret_store: InMemorySecretStore | None = None) -> None:
        self._proxies: dict[uuid.UUID, ProxyRecord] = {}
        self._by_name: dict[str, uuid.UUID] = {}
        self._secrets = secret_store or InMemorySecretStore()

    @property
    def secret_store(self) -> InMemorySecretStore:
        return self._secrets

    def add(self, payload: ProxyCreate) -> ProxyPublic:
        if payload.name in self._by_name:
            raise ValidationError(
                f"Proxy name already exists: {payload.name}",
                code="DUPLICATE_NAME",
            )

        credential_reference = None
        if payload.credentials and not payload.credentials.is_empty():
            credential_reference = self._secrets.put(payload.credentials)

        now = datetime.now(UTC)
        record = ProxyRecord(
            id=uuid.uuid4(),
            name=payload.name,
            scheme=payload.scheme,
            host=payload.host,
            port=payload.port,
            credential_reference=credential_reference,
            enabled=payload.enabled,
            created_at=now,
            updated_at=now,
        )
        self._proxies[record.id] = record
        self._by_name[record.name] = record.id
        return to_public(record)

    def get(self, proxy_id: uuid.UUID) -> ProxyRecord:
        record = self._proxies.get(proxy_id)
        if record is None:
            raise NotFoundError(f"Proxy not found: {proxy_id}", code="PROXY_NOT_FOUND")
        return record

    def get_public(self, proxy_id: uuid.UUID) -> ProxyPublic:
        return to_public(self.get(proxy_id))

    def list_public(self) -> list[ProxyPublic]:
        records = sorted(self._proxies.values(), key=lambda p: p.name)
        return [to_public(r) for r in records]

    def list_records(self) -> list[ProxyRecord]:
        return sorted(self._proxies.values(), key=lambda p: p.name)

    def remove(self, proxy_id: uuid.UUID) -> None:
        record = self.get(proxy_id)
        if record.credential_reference:
            self._secrets.delete(record.credential_reference)
        del self._proxies[proxy_id]
        self._by_name.pop(record.name, None)

    def set_enabled(self, proxy_id: uuid.UUID, enabled: bool) -> ProxyPublic:
        record = self.get(proxy_id)
        updated = record.model_copy(
            update={"enabled": enabled, "updated_at": datetime.now(UTC)},
        )
        self._proxies[proxy_id] = updated
        return to_public(updated)

    def update_record(self, record: ProxyRecord) -> ProxyRecord:
        if record.id not in self._proxies:
            raise NotFoundError(f"Proxy not found: {record.id}", code="PROXY_NOT_FOUND")
        previous = self._proxies[record.id]
        if previous.name != record.name:
            self._by_name.pop(previous.name, None)
            if record.name in self._by_name:
                raise ValidationError(
                    f"Proxy name already exists: {record.name}",
                    code="DUPLICATE_NAME",
                )
            self._by_name[record.name] = record.id
        self._proxies[record.id] = record
        return record

    def credentials_for(self, record: ProxyRecord) -> ProxyCredentials | None:
        if not record.credential_reference:
            return None
        return self._secrets.get(record.credential_reference)
