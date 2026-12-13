#!/usr/bin/env python3
"""Bind reviewed editorial copy to the immutable scientific FINAL snapshot."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path


class EditorialError(RuntimeError):
    pass


FIELDS = ("timeline", "narration", "youtube", "linkedin")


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
        record = json.loads(committed_bytes(repo, relative, source_commit))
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

    evidence = record["evidence"]
    metrics = report.get("metrics")
    if not isinstance(metrics, dict) or not isinstance(evidence, dict) or not evidence:
        raise EditorialError("Editorial evidence missing")
    for key, value in evidence.items():
        if (
            not key.startswith(step + "_")
            or key.endswith(("_PASS", "_BLIND_ACCESS"))
            or type(value) is not int
            or type(metrics.get(key)) is not int
            or metrics[key] != value
        ):
            raise EditorialError("Editorial evidence differs from scientific report")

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
    return {key: record[key] for key in FIELDS}


def verify_brief_copy(brief: dict, expected: dict) -> None:
    if any(brief.get(key) != expected[key] for key in FIELDS):
        raise EditorialError("Brief copy differs from reviewed FINAL editorial")
