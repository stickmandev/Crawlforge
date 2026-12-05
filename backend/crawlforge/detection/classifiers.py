"""Conservative response classifiers based on observable signals only."""

from __future__ import annotations

from urllib.parse import urlparse

from crawlforge.detection.models import (
    CONFIDENCE_RULES,
    SUGGESTED_NEXT_STEPS,
    DiagnosticCategory,
    DiagnosticFinding,
)
from crawlforge.scraping.models import OutcomeCategory, ScrapeResult

CHALLENGE_MARKERS = (
    "captcha",
    "cf-challenge",
    "challenge-platform",
    "hcaptcha",
    "recaptcha",
    "attention required",
    "verify you are human",
    "bot detection",
)


def _finding(
    category: DiagnosticCategory,
    confidence: float,
    evidence_summary: str,
    **evidence: object,
) -> DiagnosticFinding:
    return DiagnosticFinding(
        category=category,
        confidence=round(min(1.0, max(0.0, confidence)), 3),
        evidence_summary=evidence_summary,
        evidence=dict(evidence),
        suggested_next_step=SUGGESTED_NEXT_STEPS[category],
    )


def _body_text(result: ScrapeResult) -> str:
    parts: list[str] = []
    if result.body_text:
        parts.append(result.body_text)
    # Extracted values can also contain challenge markers in rare cases.
    for value in result.extracted.values():
        if isinstance(value, str):
            parts.append(value)
    return "\n".join(parts).lower()


def _has_challenge_markers(text: str) -> bool:
    return any(marker in text for marker in CHALLENGE_MARKERS)


def _is_unexpected_redirect(result: ScrapeResult) -> bool:
    if not result.final_url:
        return False
    requested_host = (urlparse(result.requested_url).hostname or "").lower()
    final_host = (urlparse(result.final_url).hostname or "").lower()
    if not requested_host or not final_host:
        return False
    return requested_host != final_host


def classify_scrape_result(result: ScrapeResult) -> list[DiagnosticFinding]:
    """Classify a scrape result into zero or more diagnostic findings.

    Classification is conservative: status codes and page markers are signals,
    not proof of the exact upstream cause.
    """
    findings: list[DiagnosticFinding] = []
    body = _body_text(result)
    challenge = _has_challenge_markers(body)

    if result.status_code == 403:
        confidence = (
            CONFIDENCE_RULES["status_plus_body"]
            if challenge
            else CONFIDENCE_RULES["exact_status_code"]
        )
        findings.append(
            _finding(
                DiagnosticCategory.ACCESS_DENIED,
                confidence,
                "HTTP 403 observed" + (" with challenge-like page markers" if challenge else ""),
                status_code=result.status_code,
                challenge_markers=challenge,
            )
        )
    elif result.status_code == 429:
        findings.append(
            _finding(
                DiagnosticCategory.RATE_LIMITED,
                CONFIDENCE_RULES["exact_status_code"],
                "HTTP 429 rate-limit response observed",
                status_code=429,
            )
        )
    elif result.status_code is not None and 500 <= result.status_code <= 599:
        findings.append(
            _finding(
                DiagnosticCategory.SERVER_ERROR,
                CONFIDENCE_RULES["exact_status_code"],
                f"HTTP {result.status_code} server error observed",
                status_code=result.status_code,
            )
        )
    elif result.status_code is not None and 400 <= result.status_code <= 499:
        findings.append(
            _finding(
                DiagnosticCategory.CLIENT_ERROR,
                CONFIDENCE_RULES["exact_status_code"],
                f"HTTP {result.status_code} client error observed",
                status_code=result.status_code,
            )
        )

    if challenge and not any(
        f.category
        in {
            DiagnosticCategory.ACCESS_DENIED,
            DiagnosticCategory.RATE_LIMITED,
            DiagnosticCategory.CHALLENGE_SUSPECTED,
        }
        for f in findings
    ):
        confidence = (
            CONFIDENCE_RULES["status_plus_body"]
            if result.status_code in {401, 403, 429, 503}
            else CONFIDENCE_RULES["body_keyword_only"]
        )
        findings.append(
            _finding(
                DiagnosticCategory.CHALLENGE_SUSPECTED,
                confidence,
                "Page content contains challenge/CAPTCHA-like markers",
                status_code=result.status_code,
                markers=[m for m in CHALLENGE_MARKERS if m in body],
            )
        )

    if result.outcome == OutcomeCategory.TIMEOUT:
        findings.append(
            _finding(
                DiagnosticCategory.TIMEOUT,
                CONFIDENCE_RULES["outcome_mapping"],
                "Request timed out",
                outcome=result.outcome.value,
            )
        )
    elif result.outcome == OutcomeCategory.NETWORK_ERROR:
        message = (result.error_message or "").lower()
        if "dns" in message or "name or service not known" in message or "getaddrinfo" in message:
            findings.append(
                _finding(
                    DiagnosticCategory.DNS_FAILURE,
                    CONFIDENCE_RULES["outcome_mapping"],
                    "Network failure appears DNS-related",
                    outcome=result.outcome.value,
                    error_message=result.error_message,
                )
            )
        else:
            findings.append(
                _finding(
                    DiagnosticCategory.NETWORK_ERROR,
                    CONFIDENCE_RULES["outcome_mapping"],
                    "Network/transport failure observed",
                    outcome=result.outcome.value,
                    error_message=result.error_message,
                )
            )

    if _is_unexpected_redirect(result):
        findings.append(
            _finding(
                DiagnosticCategory.UNEXPECTED_REDIRECT,
                CONFIDENCE_RULES["structural_heuristic"],
                "Final URL host differs from requested host",
                requested_url=result.requested_url,
                final_url=result.final_url,
            )
        )

    if (
        result.outcome == OutcomeCategory.SUCCESS
        and result.status_code is not None
        and 200 <= result.status_code < 300
        and result.body_text is not None
        and not result.body_text.strip()
    ):
        findings.append(
            _finding(
                DiagnosticCategory.EMPTY_RESPONSE,
                CONFIDENCE_RULES["structural_heuristic"],
                "Successful status with empty response body",
                status_code=result.status_code,
            )
        )

    if not findings:
        if result.outcome == OutcomeCategory.SUCCESS:
            findings.append(
                _finding(
                    DiagnosticCategory.SUCCESS,
                    CONFIDENCE_RULES["outcome_mapping"],
                    "Request completed without notable diagnostic signals",
                    outcome=result.outcome.value,
                    status_code=result.status_code,
                )
            )
        else:
            findings.append(
                _finding(
                    DiagnosticCategory.UNKNOWN,
                    0.4,
                    "No specific diagnostic rule matched",
                    outcome=result.outcome.value,
                    status_code=result.status_code,
                    error_message=result.error_message,
                )
            )

    return findings
