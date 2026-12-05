"""Unit tests for offline HTML extraction."""

from crawlforge.scraping.extraction import extract_from_html, maybe_truncate_body
from crawlforge.scraping.models import ExtractionConfig

SAMPLE = """
<html>
  <body>
    <h1 id="title">Hello</h1>
    <a class="link" href="/next">Next</a>
  </body>
</html>
"""


def test_css_and_attribute_extraction() -> None:
    config = ExtractionConfig(
        css_selectors={"title": "#title"},
        attribute_selectors={"href": ("a.link", "href")},
    )
    extracted = extract_from_html(SAMPLE, config)
    assert extracted["title"] == "Hello"
    assert extracted["href"] == "/next"


def test_missing_selector_returns_none() -> None:
    config = ExtractionConfig(css_selectors={"missing": "#nope"})
    extracted = extract_from_html(SAMPLE, config)
    assert extracted["missing"] is None


def test_truncate_body() -> None:
    assert maybe_truncate_body("abcdef", 4) == "abcd"
    assert maybe_truncate_body("abc", 10) == "abc"
    assert maybe_truncate_body(None, 10) is None
