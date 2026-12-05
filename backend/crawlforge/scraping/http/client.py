"""HTTPX-backed asynchronous scraping engine."""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urljoin

import httpx

from crawlforge.core.config import Settings, get_settings
from crawlforge.scraping.extraction import extract_from_html, maybe_truncate_body
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult
from crawlforge.scraping.url_safety import validate_scrape_url

_REDIRECT_STATUS = frozenset({301, 302, 303, 307, 308})


def _outcome_for_status(status_code: int) -> OutcomeCategory:
    if 200 <= status_code < 400:
        return OutcomeCategory.SUCCESS
    if 400 <= status_code < 500:
        return OutcomeCategory.HTTP_CLIENT_ERROR
    return OutcomeCategory.HTTP_SERVER_ERROR


class HttpScrapeEngine:
    """Execute scrape requests using HTTPX."""

    name = "http"

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        allow_private_networks: bool | None = None,
        resolve_dns: bool = True,
        client: httpx.AsyncClient | None = None,
        max_redirects: int | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        if allow_private_networks is None:
            allow_private_networks = self._settings.allow_private_networks or self._settings.is_test
        self._allow_private_networks = allow_private_networks
        self._resolve_dns = resolve_dns
        self._client = client
        self._max_redirects = (
            self._settings.max_redirects if max_redirects is None else max_redirects
        )

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        started = time.perf_counter()
        validation = validate_scrape_url(
            request.url,
            allow_private_networks=self._allow_private_networks,
            resolve_dns=self._resolve_dns,
        )
        if not validation.ok:
            return ScrapeResult(
                engine="http",
                requested_url=request.url,
                outcome=validation.outcome or OutcomeCategory.INVALID_URL,
                duration_ms=_elapsed_ms(started),
                error_message=validation.reason,
            )

        timeout = request.timeout_seconds or self._settings.default_request_timeout_seconds
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False,
            proxy=request.proxy_url,
        )

        try:
            response = await self._request_with_safe_redirects(
                client,
                request,
                timeout=timeout,
                started=started,
            )
            if isinstance(response, ScrapeResult):
                return response
            return self._build_success_result(request, response, started)
        except httpx.TimeoutException as exc:
            return ScrapeResult(
                engine="http",
                requested_url=request.url,
                outcome=OutcomeCategory.TIMEOUT,
                duration_ms=_elapsed_ms(started),
                error_message=str(exc) or "Request timed out",
                metadata={"exception_type": type(exc).__name__},
            )
        except httpx.HTTPError as exc:
            return ScrapeResult(
                engine="http",
                requested_url=request.url,
                outcome=OutcomeCategory.NETWORK_ERROR,
                duration_ms=_elapsed_ms(started),
                error_message=str(exc) or "HTTP client error",
                metadata={"exception_type": type(exc).__name__},
            )
        finally:
            if owns_client:
                await client.aclose()

    async def _request_with_safe_redirects(
        self,
        client: httpx.AsyncClient,
        request: ScrapeRequest,
        *,
        timeout: float,
        started: float,
    ) -> httpx.Response | ScrapeResult:
        """Follow redirects manually so every hop is SSRF-validated."""
        current_url = request.url
        method = request.method
        content = request.body
        headers = request.headers or None
        hops: list[str] = []

        for _ in range(self._max_redirects + 1):
            response = await client.request(
                method=method,
                url=current_url,
                headers=headers,
                content=content,
                timeout=timeout,
                follow_redirects=False,
            )
            hops.append(str(response.url))

            if (
                not request.follow_redirects
                or response.status_code not in _REDIRECT_STATUS
                or "location" not in response.headers
            ):
                response.extensions["crawlforge_redirect_hops"] = hops
                return response

            next_url = urljoin(str(response.url), response.headers["location"])
            validation = validate_scrape_url(
                next_url,
                allow_private_networks=self._allow_private_networks,
                resolve_dns=self._resolve_dns,
            )
            if not validation.ok:
                return ScrapeResult(
                    engine="http",
                    requested_url=request.url,
                    final_url=str(response.url),
                    status_code=response.status_code,
                    outcome=validation.outcome or OutcomeCategory.BLOCKED_URL,
                    duration_ms=_elapsed_ms(started),
                    error_message=f"Redirect blocked: {validation.reason}",
                    metadata={
                        "redirect_hops": hops,
                        "blocked_redirect_url": next_url,
                    },
                )

            # Switch to GET for 301/302/303 with body-bearing methods, matching common clients.
            if response.status_code in {301, 302, 303} and method not in {"GET", "HEAD"}:
                method = "GET"
                content = None
            current_url = next_url

        return ScrapeResult(
            engine="http",
            requested_url=request.url,
            final_url=current_url,
            outcome=OutcomeCategory.NETWORK_ERROR,
            duration_ms=_elapsed_ms(started),
            error_message=f"Exceeded max redirects ({self._max_redirects})",
            metadata={"redirect_hops": hops},
        )

    def _build_success_result(
        self,
        request: ScrapeRequest,
        response: httpx.Response,
        started: float,
    ) -> ScrapeResult:
        outcome = _outcome_for_status(response.status_code)
        content_type = response.headers.get("content-type")
        body_text: str | None = None
        extracted: dict[str, Any] = {}
        error_message: str | None = None

        text = response.text
        extraction = request.extraction
        if extraction is not None:
            try:
                is_html = (content_type is not None and "html" in content_type.lower()) or (
                    text.lstrip().startswith("<")
                )
                if is_html:
                    extracted = extract_from_html(text, extraction)
                if extraction.include_body_text:
                    body_text = maybe_truncate_body(text, extraction.max_body_chars)
            except Exception as exc:  # noqa: BLE001 — surface as structured outcome
                outcome = OutcomeCategory.EXTRACTION_ERROR
                error_message = f"Extraction failed: {exc}"

        hops = response.extensions.get("crawlforge_redirect_hops", [])
        return ScrapeResult(
            engine="http",
            requested_url=request.url,
            final_url=str(response.url),
            status_code=response.status_code,
            outcome=outcome,
            duration_ms=_elapsed_ms(started),
            content_type=content_type,
            response_headers={k: v for k, v in response.headers.items()},
            body_text=body_text,
            extracted=extracted,
            error_message=error_message,
            metadata={
                "http_version": response.http_version,
                "redirect_hops": hops,
            },
        )


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)
