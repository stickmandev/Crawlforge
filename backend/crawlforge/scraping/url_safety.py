"""URL validation and SSRF protections for scrape targets."""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlparse

from crawlforge.scraping.models import OutcomeCategory

ALLOWED_SCHEMES = frozenset({"http", "https"})


@dataclass(frozen=True, slots=True)
class UrlValidationResult:
    ok: bool
    normalized_url: str | None = None
    outcome: OutcomeCategory | None = None
    reason: str | None = None


def _is_prohibited_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    # Include cloud metadata / link-local ranges via is_link_local (e.g. 169.254.169.254).
    if ip.version == 6 and ip.ipv4_mapped is not None:
        return _is_prohibited_ip(ip.ipv4_mapped)
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_scrape_url(
    url: str,
    *,
    allow_private_networks: bool = False,
    resolve_dns: bool = True,
) -> UrlValidationResult:
    """Validate and normalize a scrape target URL.

    By default, loopback/private/link-local destinations are blocked to reduce SSRF risk.
    Set ``allow_private_networks=True`` for local development and controlled tests.
    """
    raw = url.strip()
    if not raw:
        return UrlValidationResult(
            ok=False,
            outcome=OutcomeCategory.INVALID_URL,
            reason="URL is empty",
        )

    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return UrlValidationResult(
            ok=False,
            outcome=OutcomeCategory.INVALID_URL,
            reason=f"Unsupported URL scheme: {parsed.scheme or '(none)'}",
        )

    if not parsed.hostname:
        return UrlValidationResult(
            ok=False,
            outcome=OutcomeCategory.INVALID_URL,
            reason="URL is missing a hostname",
        )

    hostname = parsed.hostname
    # Literal IP host
    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        ip = None

    if ip is not None and _is_prohibited_ip(ip) and not allow_private_networks:
        return UrlValidationResult(
            ok=False,
            outcome=OutcomeCategory.BLOCKED_URL,
            reason=f"Prohibited IP address: {hostname}",
        )

    if resolve_dns and ip is None and not allow_private_networks:
        try:
            addr_infos = socket.getaddrinfo(hostname, parsed.port or None, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            return UrlValidationResult(
                ok=False,
                outcome=OutcomeCategory.INVALID_URL,
                reason=f"DNS resolution failed: {exc}",
            )

        for info in addr_infos:
            resolved = ipaddress.ip_address(info[4][0])
            if _is_prohibited_ip(resolved):
                return UrlValidationResult(
                    ok=False,
                    outcome=OutcomeCategory.BLOCKED_URL,
                    reason=f"Hostname resolves to prohibited address: {resolved}",
                )

    # Rebuild a normalized URL without credentials in the authority.
    netloc = hostname
    if parsed.port:
        netloc = f"{hostname}:{parsed.port}"
    normalized = f"{parsed.scheme.lower()}://{netloc}{parsed.path or ''}"
    if parsed.query:
        normalized = f"{normalized}?{parsed.query}"
    if parsed.fragment:
        normalized = f"{normalized}#{parsed.fragment}"

    if parsed.username or parsed.password:
        # Credentials in the URL are allowed for the request client, but we keep them
        # out of the normalized public form used for logging.
        pass

    return UrlValidationResult(ok=True, normalized_url=normalized)
