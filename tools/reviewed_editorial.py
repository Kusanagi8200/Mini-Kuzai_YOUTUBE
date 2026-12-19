#!/usr/bin/env python3
"""Bind reviewed editorial copy to the immutable FINAL snapshot."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

from linkedin_commentary import LinkedInCommentaryError, format_final_commentary


class EditorialError(RuntimeError):
    pass


FIELDS = ("timeline", "narration", "youtube", "linkedin")

# The already-published technical V85 FINAL has two editorial compatibility
# issues: a counted job metric ends with _PASS, and its reviewed description
# contains a URL and colons forbidden by the established Shorts policy.
# Restrict the projection to the exact immutable public receipt snapshot.
V85_TECHNICAL_REPORT = (
    "reports/assistant-results/history/PHASE03-SMOLTALK-V85-TECHNICAL-FINAL-001.json"
)
V85_FINAL_SOURCE = "112934faf1f85f9e3d4d1ceada92dca52c0ed87f"
V85_REPORT_SHA256 = "faeb95c7019f4454d3cd7eb4dc3814d59fa09f2a57212ec4e2aa1aeabe6308c8"
V85_EDITORIAL_BLOB = "4cc7f5b6d5607781a6f244085e29920b8115198c"
V85_JOB_COUNT = "V85_HOSTED_INTEGRATION_JOBS_PASS"


def required(step: str) -> bool:
    match = re.fullmatch(r"V([1-9][0-9]*)", step)
    if match is None:
        raise EditorialError("Invalid editorial step")
    return int(match.group(1)) >= 85


def committed_bytes(repo: Path, relative: str, commit: str) -> bytes:
    if (
        relative.startswith("/")
        or "\\" in relative
        or ".." in Path(relative).parts
        or not re.fullmatch(r"[a-f0-9]{40}", commit)
    ):
        raise EditorialError("Invalid editorial source reference")
    path = repo / relative
    if not path.is_file() or any(
        parent.is_symlink()
        for parent in (path, *path.parents)
        if parent != repo.parent
    ):
        raise EditorialError("Editorial source missing or unsafe")
    try:
        current = path.read_bytes()
        for ref in ("HEAD", commit):
            result = subprocess.run(
                ["git", "show", f"{ref}:{relative}"],
                cwd=repo, capture_output=True, check=False, timeout=30,
            )
            if result.returncode or result.stdout != current:
                raise EditorialError("Editorial source differs from committed FINAL snapshot")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise EditorialError("Unable to verify editorial source") from exc
    return current


def reviewed_fields(
    repo: Path, step: str, report_path: str, source_commit: str, report: dict
) -> dict:
    if not required(step):
        raise EditorialError("Reviewed editorial applies to V85 and later")
    if not re.fullmatch(
        rf"reports/assistant-results/history/PHASE03-SMOLTALK-{step}-.+\.json",
        report_path,
    ):
        raise EditorialError("Editorial report path mismatch")
    raw_report = committed_bytes(repo, report_path, source_commit)
    relative = f"automation/dev-flow/editorial/{step}-final.json"
    try:
        raw_editorial = committed_bytes(repo, relative, source_commit)
        record = json.loads(raw_editorial)
        actual_report = json.loads(raw_report)
    except (ValueError, UnicodeError) as exc:
        raise EditorialError("Invalid editorial or report JSON") from exc
    if actual_report != report:
        raise EditorialError("Editorial report data mismatch")
    expected = {"schema_version", "step", "report", "report_sha256", "evidence", *FIELDS}
    if not isinstance(record, dict) or set(record) != expected:
        raise EditorialError("Editorial record fields mismatch")
    if (
        type(record["schema_version"]) is not int
        or record["schema_version"] != 1
        or record["step"] != step
        or record["report"] != report_path
        or record["report_sha256"] != hashlib.sha256(raw_report).hexdigest()
    ):
        raise EditorialError("Editorial report identity mismatch")

    technical_v85 = step == "V85" and report_path == V85_TECHNICAL_REPORT
    if technical_v85 and (
        source_commit != V85_FINAL_SOURCE
        or hashlib.sha256(raw_report).hexdigest() != V85_REPORT_SHA256
        or hashlib.sha1(
            f"blob {len(raw_editorial)}\0".encode("ascii") + raw_editorial
        ).hexdigest() != V85_EDITORIAL_BLOB
        or report.get("closure_scope") != "TECHNICAL_ONLY"
        or report.get("scientific_execution_completed") is not False
    ):
        raise EditorialError("V85 technical FINAL immutable snapshot mismatch")

    evidence = record["evidence"]
    metrics = report.get("metrics")
    if not isinstance(metrics, dict) or not isinstance(evidence, dict) or not evidence:
        raise EditorialError("Editorial evidence missing")
    for key, value in evidence.items():
        if (
            not key.startswith(step + "_")
            or (key.endswith(("_PASS", "_BLIND_ACCESS"))
                and not (technical_v85 and key == V85_JOB_COUNT))
            or type(value) is not int
            or type(metrics.get(key)) is not int
            or metrics[key] != value
        ):
            raise EditorialError("Editorial evidence differs from FINAL report")

    # The existing Short schema validates every timeline and YouTube field.
    # Prose accuracy still requires review before committing the source.
    linkedin = record["linkedin"]
    if (
        not isinstance(linkedin, dict)
        or set(linkedin) != {"title", "text"}
        or not isinstance(linkedin["title"], str)
        or not linkedin["title"].strip()
        or len(linkedin["title"]) > 200
        or not isinstance(linkedin["text"], str)
        or not linkedin["text"].strip()
        or len(linkedin["text"]) > 2800
    ):
        raise EditorialError("Invalid reviewed LinkedIn metadata")
    if (
        not isinstance(record["youtube"], dict)
        or not isinstance(record["youtube"].get("description"), str)
        or linkedin["text"].strip() == record["youtube"]["description"].strip()
        or not isinstance(record["narration"], str)
        or not 80 <= len(record["narration"]) <= 900
        or not isinstance(record["timeline"], dict)
    ):
        raise EditorialError("Invalid or duplicated reviewed editorial content")
    # Validate the actual future LinkedIn transport envelope before deriving
    # a brief. Do not write the envelope into immutable reviewed prose.
    try:
        format_final_commentary(step, linkedin["text"])
    except LinkedInCommentaryError as exc:
        raise EditorialError(str(exc)) from exc
    fields = {key: record[key] for key in FIELDS}
    if technical_v85:
        # Keep the reviewed evidence and all other platform copy unchanged.
        # The source record remains immutable; only its YouTube description
        # is deterministically mapped to the established no-URL format.
        youtube = dict(fields["youtube"])
        description = youtube["description"]
        original = "Public technical evidence: https://github.com/Kusanagi8200/Mini-Kuzai/blob/main/" + V85_TECHNICAL_REPORT
        replacement = "Public technical evidence: GitHub repository Kusanagi8200/Mini-Kuzai, Discussion 38."
        if description.count(original) != 1:
            raise EditorialError("V85 technical evidence link mismatch")
        description = description.replace(original, replacement).replace(":", " → ")
        youtube["description"] = "\n".join(
            re.sub(r"[ \t]+", " ", line).strip()
            for line in description.splitlines()
        ).strip()
        fields["youtube"] = youtube
    return fields


def verify_brief_copy(brief: dict, expected: dict) -> None:
    if any(brief.get(key) != expected[key] for key in FIELDS):
        raise EditorialError("Brief copy differs from reviewed FINAL editorial")
