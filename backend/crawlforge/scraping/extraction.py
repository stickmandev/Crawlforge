"""HTML extraction helpers that can be tested without network I/O."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from crawlforge.scraping.models import ExtractionConfig


def extract_from_html(html: str, config: ExtractionConfig) -> dict[str, Any]:
    """Apply CSS / attribute selectors to an HTML document.

    Missing selectors yield ``None`` for that field rather than raising.
    """
    soup = BeautifulSoup(html, "html.parser")
    extracted: dict[str, Any] = {}

    for field, selector in config.css_selectors.items():
        node = soup.select_one(selector)
        extracted[field] = node.get_text(strip=True) if node else None

    for field, (selector, attr) in config.attribute_selectors.items():
        node = soup.select_one(selector)
        if node is None:
            extracted[field] = None
        else:
            extracted[field] = node.get(attr)

    return extracted


def maybe_truncate_body(text: str | None, max_chars: int) -> str | None:
    if text is None:
        return None
    if len(text) <= max_chars:
        return text
    return text[:max_chars]
