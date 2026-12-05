"""Playwright-backed browser scraping engine."""

from __future__ import annotations

import time
from typing import Any

from crawlforge.core.config import Settings, get_settings
from crawlforge.scraping.extraction import extract_from_html, maybe_truncate_body
from crawlforge.scraping.models import OutcomeCategory, ScrapeRequest, ScrapeResult
from crawlforge.scraping.url_safety import validate_scrape_url


class BrowserScrapeEngine:
    """Execute scrape requests in a headless browser via Playwright."""

    name = "browser"

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        allow_private_networks: bool | None = None,
        headless: bool = True,
    ) -> None:
        self._settings = settings or get_settings()
        if allow_private_networks is None:
            allow_private_networks = self._settings.allow_private_networks or self._settings.is_test
        self._allow_private_networks = allow_private_networks
        self._headless = headless

    async def scrape(self, request: ScrapeRequest) -> ScrapeResult:
        started = time.perf_counter()
        validation = validate_scrape_url(
            request.url,
            allow_private_networks=self._allow_private_networks,
        )
        if not validation.ok:
            return ScrapeResult(
                engine="browser",
                requested_url=request.url,
                outcome=validation.outcome or OutcomeCategory.INVALID_URL,
                duration_ms=_elapsed_ms(started),
                error_message=validation.reason,
            )

        timeout_ms = int(
            (request.timeout_seconds or self._settings.default_request_timeout_seconds) * 1000
        )

        try:
            from playwright.async_api import Error as PlaywrightError
            from playwright.async_api import TimeoutError as PlaywrightTimeoutError
            from playwright.async_api import async_playwright
        except ImportError:
            return ScrapeResult(
                engine="browser",
                requested_url=request.url,
                outcome=OutcomeCategory.BROWSER_ERROR,
                duration_ms=_elapsed_ms(started),
                error_message=(
                    "Playwright is not installed. Install with: pip install 'crawlforge[browser]'"
                ),
            )

        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=self._headless)
                try:
                    context_kwargs: dict[str, Any] = {}
                    if request.proxy_url:
                        context_kwargs["proxy"] = {"server": request.proxy_url}
                    context = await browser.new_context(**context_kwargs)
                    if request.headers:
                        await context.set_extra_http_headers(request.headers)
                    page = await context.new_page()
                    response = await page.goto(
                        request.url,
                        wait_until="domcontentloaded",
                        timeout=timeout_ms,
                    )
                    html = await page.content()
                    final_url = page.url
                    status_code = response.status if response is not None else None
                    headers = await response.all_headers() if response is not None else {}
                finally:
                    await browser.close()
        except PlaywrightTimeoutError as exc:
            return ScrapeResult(
                engine="browser",
                requested_url=request.url,
                outcome=OutcomeCategory.TIMEOUT,
                duration_ms=_elapsed_ms(started),
                error_message=str(exc) or "Browser navigation timed out",
                metadata={"exception_type": type(exc).__name__},
            )
        except PlaywrightError as exc:
            return ScrapeResult(
                engine="browser",
                requested_url=request.url,
                outcome=OutcomeCategory.BROWSER_ERROR,
                duration_ms=_elapsed_ms(started),
                error_message=str(exc) or "Browser error",
                metadata={"exception_type": type(exc).__name__},
            )
        except Exception as exc:  # noqa: BLE001 — map to structured browser outcome
            return ScrapeResult(
                engine="browser",
                requested_url=request.url,
                outcome=OutcomeCategory.BROWSER_ERROR,
                duration_ms=_elapsed_ms(started),
                error_message=str(exc) or "Browser error",
                metadata={"exception_type": type(exc).__name__},
            )

        outcome = OutcomeCategory.SUCCESS
        if status_code is not None:
            if 400 <= status_code < 500:
                outcome = OutcomeCategory.HTTP_CLIENT_ERROR
            elif status_code >= 500:
                outcome = OutcomeCategory.HTTP_SERVER_ERROR

        extracted: dict[str, Any] = {}
        body_text: str | None = None
        error_message: str | None = None
        extraction = request.extraction
        if extraction is not None:
            try:
                extracted = extract_from_html(html, extraction)
                if extraction.include_body_text:
                    body_text = maybe_truncate_body(html, extraction.max_body_chars)
            except Exception as exc:  # noqa: BLE001
                outcome = OutcomeCategory.EXTRACTION_ERROR
                error_message = f"Extraction failed: {exc}"

        content_type = None
        for key, value in headers.items():
            if key.lower() == "content-type":
                content_type = value
                break

        return ScrapeResult(
            engine="browser",
            requested_url=request.url,
            final_url=final_url,
            status_code=status_code,
            outcome=outcome,
            duration_ms=_elapsed_ms(started),
            content_type=content_type,
            response_headers=dict(headers),
            body_text=body_text,
            extracted=extracted,
            error_message=error_message,
            metadata={"wait_until": "domcontentloaded"},
        )


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 3)
