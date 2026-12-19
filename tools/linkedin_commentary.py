"""Canonical Mini-Kuzai LinkedIn FINAL commentary, without publication side effects."""
from __future__ import annotations

import re


BRAND_HEADER = "MINI-KUZAI // LLM FROM SCRATCH"
MAX_COMMENTARY_CHARS = 2800
STEP_RE = re.compile(r"V[1-9][0-9]*\Z")
BRAND_LINE_RE = re.compile(r"MINI-KUZAI\s*//\s*LLM\s+FROM\s+SCRATCH\Z", re.IGNORECASE)
FLOW_LINE_RE = re.compile(r"FLOW\s+V[0-9A-Z]+\s+OK\Z", re.IGNORECASE)


class LinkedInCommentaryError(ValueError):
    pass


def format_final_commentary(step: str, editorial: str) -> str:
    """Preserve reviewed prose and prepend exactly one canonical FINAL header.

    An already-canonical header is accepted idempotently. Ambiguous, duplicate
    or wrong-version reserved header lines are rejected rather than silently
    removed or corrected. The post length includes the two header lines.
    """
    if not isinstance(step, str) or STEP_RE.fullmatch(step) is None:
        raise LinkedInCommentaryError("Invalid LinkedIn FINAL step")
    if not isinstance(editorial, str) or not editorial.strip():
        raise LinkedInCommentaryError("LinkedIn FINAL editorial body is empty")

    flow_header = f"FLOW {step} OK"
    header = f"{BRAND_HEADER}\n{flow_header}\n\n"
    text = editorial.strip()
    if text.startswith(header):
        body = text[len(header):].strip()
    else:
        body = text

    if not body:
        raise LinkedInCommentaryError("LinkedIn FINAL editorial body is empty")
    for line in body.splitlines():
        stripped = line.strip()
        if (
            BRAND_LINE_RE.fullmatch(stripped)
            or FLOW_LINE_RE.fullmatch(stripped)
        ):
            raise LinkedInCommentaryError(
                "Duplicate, malformed or conflicting LinkedIn FINAL header"
            )

    result = header + body
    if len(result) > MAX_COMMENTARY_CHARS:
        raise LinkedInCommentaryError(
            "LinkedIn FINAL commentary including header exceeds 2800 characters"
        )
    return result
