#!/usr/bin/env python3
"""Generate one deterministic Mini-Kuzai FINAL media brief.

This tool is intentionally publication-free. It derives a Short brief only
from committed Mini-Kuzai FINAL provenance:

FINAL receipt -> FINAL request -> immutable GOGIT report -> validated brief.

It never starts training, never accesses BLIND data, and never publishes to
YouTube, LinkedIn, or GitHub Discussions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MINI_KUZAI = Path("/root/GitHub-Mini-Kuzai/Mini-Kuzai")
BRIEF_DIR = ROOT / "automation" / "dev-flow" / "short-briefs"
VALIDATOR = ROOT / "tools" / "validate_dev_flow_short_brief.py"
NARRATOR = ROOT / "app" / "generate_narration.py"
PYTHON = ROOT / ".venv" / "bin" / "python"
VOICE_SOURCE_MIN_SECONDS = 45.0
VOICE_SOURCE_MAX_SECONDS = 55.0
NARRATION_MAX_CHARS = 900
NARRATION_EXTENSION_SENTENCES = (
    " The check remains bounded to the published aggregate evidence.",
    " No additional model behavior is inferred beyond these recorded measurements.",
    " The comparison remains inside the same frozen evaluation boundary.",
)

sys.path.insert(0, str(ROOT / "app"))
from youtube_upload import normalize_description  # noqa: E402
from reviewed_editorial import EditorialError, required, reviewed_fields

STEP_RE = re.compile(r"V([0-9]+)\Z")
REPORT_RE = re.compile(
    r"reports/assistant-results/history/"
    r"PHASE03-SMOLTALK-(V[0-9]+)-.+\.json\Z"
)

SAFETY_KEYS = {
    "SEMANTIC_VALIDATION_COMPLETE",
    "TRAINING_AUTHORIZED",
    "TRAINING_STARTED",
}

PRIORITY_TERMS = (
    "PRED_CHANGED",
    "SIGN_CHANGED",
    "CORRECT",
    "PREFIXES",
    "COUNT",
    "TOTAL",
    "MEAN",
    "MAX",
    "MIN",
    "RATIO",
    "SHARE",
)


class BriefGeneratorError(RuntimeError):
    pass


def fail(message: str) -> None:
    raise BriefGeneratorError(message)


def run(
    args: list[str],
    *,
    cwd: Path,
    timeout: int = 60,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            args,
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise BriefGeneratorError(
            f"Command failed to execute: {args[0]}"
        ) from exc


def git(repo: Path, *args: str) -> str:
    result = run(["git", *args], cwd=repo)
    if result.returncode != 0:
        fail(f"Git command failed in {repo.name}")
    return result.stdout.strip()


def verify_repo(repo: Path) -> str:
    if repo.is_symlink() or not repo.is_dir() or not (repo / ".git").is_dir():
        fail(f"Repository unavailable or unsafe: {repo}")

    if git(repo, "branch", "--show-current") != "main":
        fail(f"{repo.name} must be on main")

    if git(repo, "status", "--porcelain"):
        fail(f"{repo.name} worktree must be clean")

    fetch = run(
        ["git", "fetch", "--no-tags", "origin", "main"],
        cwd=repo,
        timeout=90,
    )
    if fetch.returncode != 0:
        fail(f"{repo.name} fetch failed")

    local = git(repo, "rev-parse", "HEAD")
    remote = git(repo, "rev-parse", "origin/main")

    if local != remote:
        fail(f"{repo.name} must be synchronized with origin/main")

    return local


def read_committed(repo: Path, relative: str, label: str) -> tuple[dict, str]:
    if (
        relative.startswith("/")
        or "\\" in relative
        or ".." in Path(relative).parts
    ):
        fail(f"Unsafe {label} path")

    path = repo / relative
    if path.is_symlink() or not path.is_file():
        fail(f"{label} missing or unsafe")

    tracked = run(
        ["git", "ls-files", "--error-unmatch", "--", relative],
        cwd=repo,
    )
    if tracked.returncode != 0:
        fail(f"{label} is not committed")

    text = path.read_text(encoding="utf-8")
    committed = git(repo, "show", f"HEAD:{relative}")

    if text.rstrip("\n") != committed:
        fail(f"{label} differs from committed HEAD")

    try:
        data = json.loads(text)
    except (OSError, ValueError) as exc:
        raise BriefGeneratorError(f"{label} is invalid JSON") from exc

    if not isinstance(data, dict):
        fail(f"{label} must be a JSON object")

    return data, text


def verify_snapshot(
    repo: Path,
    commit: str,
    relative: str,
    current_text: str,
    label: str,
) -> None:
    check = run(
        ["git", "cat-file", "-e", f"{commit}^{{commit}}"],
        cwd=repo,
    )
    if check.returncode != 0:
        fail("FINAL source commit does not exist")

    result = run(
        ["git", "show", f"{commit}:{relative}"],
        cwd=repo,
    )
    if result.returncode != 0:
        fail(f"{label} absent from FINAL source commit")

    if result.stdout.rstrip("\n") != current_text.rstrip("\n"):
        fail(f"{label} changed after FINAL source commit")


def validate_provenance(
    step: str,
    mini_root: Path,
) -> tuple[dict, dict, dict, str]:
    receipt_rel = f"automation/dev-flow/receipts/{step}-final.json"
    request_rel = f"automation/dev-flow/requests/{step}-final.json"

    receipt, receipt_text = read_committed(
        mini_root,
        receipt_rel,
        "FINAL receipt",
    )
    request, request_text = read_committed(
        mini_root,
        request_rel,
        "FINAL request",
    )

    if receipt.get("schema_version") != 1:
        fail("Unsupported FINAL receipt schema")
    if receipt.get("command") != "FINAL-DEV-FLOW":
        fail("Receipt is not FINAL-DEV-FLOW")
    if receipt.get("step") != step:
        fail("FINAL receipt step mismatch")
    if receipt.get("status") != "PUBLISHED":
        fail("FINAL receipt is not PUBLISHED")

    if request.get("schema_version") != 1:
        fail("Unsupported FINAL request schema")
    if request.get("command") != "FINAL-DEV-FLOW":
        fail("Request is not FINAL-DEV-FLOW")
    if request.get("step") != step:
        fail("FINAL request step mismatch")

    report_rel = request.get("report")
    if not isinstance(report_rel, str):
        fail("FINAL request has no GOGIT report")

    match = REPORT_RE.fullmatch(report_rel)
    if match is None or match.group(1) != step:
        fail("FINAL request GOGIT report path is invalid")

    request_digest = hashlib.sha256(
        request_text.encode("utf-8")
    ).hexdigest()
    if receipt.get("request_sha256") != request_digest:
        fail("FINAL request SHA256 does not match receipt")

    report, report_text = read_committed(
        mini_root,
        report_rel,
        "GOGIT report",
    )

    if report.get("project") != "Mini-Kuzai":
        fail("Unexpected GOGIT project")
    if report.get("phase") != "03":
        fail("Unexpected GOGIT phase")
    if report.get("status") != "PUBLIC_AGGREGATE_REVIEW_ONLY":
        fail("Unexpected GOGIT report status")
    if report.get("private_conversation_data_included") is not False:
        fail("GOGIT privacy invariant failed")
    if report.get("semantic_validation_complete") is not False:
        fail("Unexpected semantic-validation metadata")

    step_id = report.get("step_id")
    if (
        not isinstance(step_id, str)
        or not step_id.startswith(f"PHASE03-SMOLTALK-{step}-")
    ):
        fail("GOGIT step ID does not match FINAL step")

    metrics = report.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        fail("GOGIT metrics missing")
    if any(type(value) is not int or value < 0 for value in metrics.values()):
        fail("GOGIT metrics must be nonnegative integers")
    pass_metrics = [
        value
        for name, value in metrics.items()
        if name.startswith(step + "_") and name.endswith("_PASS")
    ]
    if not pass_metrics or not any(value == 1 for value in pass_metrics):
        fail(f"{step} PASS metric is not 1")
    if metrics.get("SEMANTIC_VALIDATION_COMPLETE") != 0:
        fail("Semantic validation safety invariant failed")
    if metrics.get("TRAINING_AUTHORIZED") != 0:
        fail("Training authorization must remain disabled")

    training_started = metrics.get("TRAINING_STARTED")
    if training_started not in {0, 1}:
        fail("Training started metric is invalid")
    if training_started == 1:
        closed = [
            value
            for name, value in metrics.items()
            if name.startswith(step + "_")
            and name.endswith("_WINDOW_CLOSED")
        ]
        further_authorized = [
            value
            for name, value in metrics.items()
            if name.startswith(step + "_")
            and name.endswith("_FURTHER_TRAINING_AUTHORIZED")
        ]
        if not closed or not any(value == 1 for value in closed):
            fail("Completed training FINAL requires a closed training window")
        if (
            not further_authorized
            or any(value != 0 for value in further_authorized)
        ):
            fail(
                "Completed training FINAL must explicitly disable further training"
            )

    blind = [
        value
        for name, value in metrics.items()
        if name.endswith("_BLIND_ACCESS")
    ]
    if not blind or any(value != 0 for value in blind):
        fail("BLIND access safety invariant failed")

    source_commit = receipt.get("source_commit")
    if not isinstance(source_commit, str) or not re.fullmatch(
        r"[a-f0-9]{40}",
        source_commit,
    ):
        fail("Invalid FINAL source commit")

    verify_snapshot(
        mini_root,
        source_commit,
        request_rel,
        request_text,
        "FINAL request",
    )
    verify_snapshot(
        mini_root,
        source_commit,
        report_rel,
        report_text,
        "GOGIT report",
    )

    return receipt, request, report, source_commit


def clip(text: str, limit: int) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= limit:
        return clean
    if limit <= 3:
        return clean[:limit]
    return clean[: limit - 3].rstrip() + "..."


def subject_from_report(step: str, report: dict) -> str:
    source = report.get("source")
    if not isinstance(source, str) or not source.strip():
        fail("GOGIT report source is missing")

    subject = re.sub(
        rf"^Mini-Kuzai\s+{re.escape(step)}\s*",
        "",
        source.strip(),
        flags=re.IGNORECASE,
    )
    subject = re.sub(r"\s+", " ", subject).strip(" -:")
    if not subject:
        subject = "scientific control"

    return subject


def metric_score(name: str) -> tuple[int, str]:
    score = 0
    for index, term in enumerate(PRIORITY_TERMS):
        if term in name:
            score += len(PRIORITY_TERMS) - index
    return (-score, name)


def selected_metrics(step: str, metrics: dict[str, int]) -> list[tuple[str, int]]:
    excluded = {
        *SAFETY_KEYS,
    }

    candidates = [
        (name, value)
        for name, value in metrics.items()
        if name.startswith(step + "_")
        and name not in excluded
        and not name.endswith("_PASS")
        and not name.endswith("_BLIND_ACCESS")
    ]

    candidates.sort(key=lambda item: metric_score(item[0]))

    if len(candidates) < 3:
        fallback = [
            (name, value)
            for name, value in metrics.items()
            if name not in excluded
            and not name.endswith("_BLIND_ACCESS")
            and (name, value) not in candidates
        ]
        fallback.sort(key=lambda item: item[0])
        candidates.extend(fallback)

    return candidates[:3]


def metric_label(step: str, name: str) -> str:
    prefix = step + "_"
    if name.startswith(prefix):
        name = name[len(prefix):]
    return name.replace("_", " ").strip()


def build_brief(
    step: str,
    receipt: dict,
    request: dict,
    report: dict,
    source_commit: str,
) -> dict:
    subject = subject_from_report(step, report)
    subject_upper = clip(subject.upper(), 96)

    chosen = selected_metrics(step, report["metrics"])

    segments: list[dict] = [
        {
            "duration_seconds": 12,
            "badge": step,
            "headline": "FINAL VERIFIED",
            "body": subject_upper,
        }
    ]

    for name, value in chosen:
        segments.append(
            {
                "duration_seconds": 12,
                "badge": step,
                "headline": clip(metric_label(step, name).upper(), 64),
                "body": clip(f"MEASURED VALUE: {value:,}", 96),
            }
        )

    while len(segments) < 4:
        segments.append(
            {
                "duration_seconds": 12,
                "badge": step,
                "headline": "GOGIT VERIFIED",
                "body": "IMMUTABLE PUBLIC AGGREGATE REPORT PASSED",
            }
        )

    segments.append(
        {
            "duration_seconds": 12,
            "badge": step,
            "headline": "SAFETY BOUNDARY",
            "body": "NO NEW TRAINING / BLIND CLOSED / NO SEMANTIC CLAIM",
        }
    )

    narration_metrics = "; ".join(
        f"{metric_label(step, name).lower()} {value:,}"
        for name, value in chosen
    )
    if not narration_metrics:
        narration_metrics = "the immutable aggregate verification passed"

    training_context = ""
    diagnostic_context = ""
    if report["metrics"].get("TRAINING_STARTED") == 1:
        training_context = (
            "The bounded training continuation resumed from its frozen "
            "checkpoint and completed within the authorized exposure budget. "
            "The training window is now closed, the final checkpoint state is "
            "recorded, and no additional cycle or continuation is authorized "
            "without a new protocol and explicit approval. "
        )
    else:
        diagnostic_context = (
            "For this read-only control, the same frozen validation positions "
            "and the same diagnostic coordinate were reused after the previous "
            "validated stage. The comparison asks only whether the observed "
            "effect changed in scale. The result is a controlled numerical "
            "observation, not a semantic evaluation of the model. This keeps "
            "the comparison anchored to the same frozen experimental frame. "
        )

    narration = (
        f"Mini-Kuzai {step} has completed the {subject}. "
        "The FINAL DEV-FLOW receipt is published and the immutable GOGIT "
        f"report passed. Key measurements include {narration_metrics}. "
        f"{training_context}"
        f"{diagnostic_context}"
        "This media summary does not authorize new training, does not open "
        "BLIND evaluation, and does not claim semantic competence or reasoning."
    )
    narration = clip(narration, 900)

    title = clip(
        f"MINI-KUZAI {step} // {subject.upper()}",
        100,
    )

    description = (
        f"Mini-Kuzai {step} FINAL media summary for {subject}.\n\n"
        f"Verified immutable report: {report['step_id']}\n"
        "No new training. BLIND evaluation remains closed. "
        "This publication does not claim semantic competence.\n\n"
        "BUILD LOCAL. KEEP CONTROL. OWN THE STACK."
    )
    description = normalize_description(description)

    return {
        "schema_version": 1,
        "step": step,
        "video_id": f"VIDEO-{step}-FINAL",
        "source": {
            "final_receipt": (
                f"automation/dev-flow/receipts/{step}-final.json"
            ),
            "gogit_report": request["report"],
            "source_commit": source_commit,
            "final_status": receipt["status"],
        },
        "timeline": {
            "duration_seconds": 60,
            "segments": segments,
        },
        "narration": narration,
        "youtube": {
            "title": title,
            "description": description,
            "tags": [
                "Mini-Kuzai",
                "THE KUZ NETWORK",
                "LLM From Scratch",
                "Local AI",
                step,
            ],
            "publication_mode": "public",
        },
    }


def parse_results(output: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in output.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            values[key] = value.strip()
    return values


def measure_narration_seconds(text: str) -> float:
    if not PYTHON.is_file() or not NARRATOR.is_file():
        fail("Narration timing dependency unavailable")

    with tempfile.TemporaryDirectory(prefix="brief-narration-") as tmp:
        root = Path(tmp)
        text_path = root / "narration.txt"
        wav_path = root / "narration.wav"
        text_path.write_text(text.strip() + "\n", encoding="utf-8")

        result = run(
            [
                str(PYTHON),
                str(NARRATOR),
                "--text-file",
                str(text_path),
                "--output",
                str(wav_path),
            ],
            cwd=ROOT,
            timeout=180,
        )

    if result.returncode != 0:
        fail("Piper narration timing check failed")

    values = parse_results(result.stdout)
    raw = values.get("DURATION_SECONDS", "")
    try:
        duration = float(raw)
    except ValueError as exc:
        raise BriefGeneratorError(
            "Piper narration timing result is invalid"
        ) from exc

    if duration <= 0:
        fail("Piper narration timing result is invalid")
    return duration


def fit_narration_to_voice_window(brief: dict) -> float:
    narration = brief.get("narration")
    if not isinstance(narration, str) or not narration.strip():
        fail("Generated narration is missing")

    duration = measure_narration_seconds(narration)
    if VOICE_SOURCE_MIN_SECONDS <= duration <= VOICE_SOURCE_MAX_SECONDS:
        return duration
    if duration > VOICE_SOURCE_MAX_SECONDS:
        fail(
            "Generated narration exceeds the canonical voice timing window"
        )

    for sentence in NARRATION_EXTENSION_SENTENCES:
        candidate = narration.rstrip() + sentence
        if len(candidate) > NARRATION_MAX_CHARS:
            break
        narration = candidate
        brief["narration"] = narration
        duration = measure_narration_seconds(narration)
        if VOICE_SOURCE_MIN_SECONDS <= duration <= VOICE_SOURCE_MAX_SECONDS:
            return duration
        if duration > VOICE_SOURCE_MAX_SECONDS:
            fail(
                "Automatic narration extension exceeded the voice timing window"
            )

    fail("Unable to fit generated narration into the canonical voice timing window")


def write_brief(path: Path, brief: dict) -> None:
    if path.exists() or path.is_symlink():
        fail(f"Output already exists: {path}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            brief,
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )


def validate_generated(path: Path, mini_root: Path) -> None:
    if not PYTHON.is_file():
        fail("Project Python environment unavailable")
    if VALIDATOR.is_symlink() or not VALIDATOR.is_file():
        fail("Brief validator unavailable")

    result = run(
        [
            str(PYTHON),
            str(VALIDATOR),
            "--brief",
            str(path),
            "--mini-kuzai-root",
            str(mini_root),
        ],
        cwd=ROOT,
        timeout=120,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        try:
            path.unlink()
        except OSError:
            pass
        fail(
            "Generated brief failed validation"
            + (f": {detail}" if detail else "")
        )

    if "BRIEF_VALIDATION=PASS" not in result.stdout.splitlines():
        try:
            path.unlink()
        except OSError:
            pass
        fail("Brief validator did not report PASS")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", required=True)
    parser.add_argument(
        "--mini-kuzai-root",
        type=Path,
        default=DEFAULT_MINI_KUZAI,
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help=(
            "Output path. Defaults to "
            "automation/dev-flow/short-briefs/Vxx-final.json"
        ),
    )
    args = parser.parse_args()

    if STEP_RE.fullmatch(args.step) is None:
        fail("Invalid step")

    verify_repo(ROOT)
    verify_repo(args.mini_kuzai_root)

    receipt, request, report, source_commit = validate_provenance(
        args.step,
        args.mini_kuzai_root,
    )

    if required(args.step):
        brief = {
            "schema_version": 1,
            "step": args.step,
            "video_id": f"VIDEO-{args.step}-FINAL",
            "source": {
                "final_receipt": f"automation/dev-flow/receipts/{args.step}-final.json",
                "gogit_report": request["report"],
                "source_commit": source_commit,
                "final_status": receipt["status"],
            },
            **reviewed_fields(
                args.mini_kuzai_root, args.step, request["report"],
                source_commit, report,
            ),
        }
        narration_seconds = measure_narration_seconds(brief["narration"])
        if not VOICE_SOURCE_MIN_SECONDS <= narration_seconds <= VOICE_SOURCE_MAX_SECONDS:
            fail("Reviewed narration outside canonical voice timing window")
    else:
        brief = build_brief(
            args.step, receipt, request, report, source_commit,
        )
        narration_seconds = fit_narration_to_voice_window(brief)

    output = (
        args.output.resolve()
        if args.output is not None
        else BRIEF_DIR / f"{args.step}-final.json"
    )

    write_brief(output, brief)
    validate_generated(output, args.mini_kuzai_root)

    try:
        relative_output = output.relative_to(ROOT).as_posix()
    except ValueError:
        relative_output = str(output)

    print("##### SECTION RESULTS FOR ASSISTANT ######")
    print("BRIEF_GENERATOR=PASS")
    print(f"STEP={args.step}")
    print(f"OUTPUT={relative_output}")
    print(f"SOURCE_COMMIT={source_commit}")
    print(f"REPORT_STEP_ID={report['step_id']}")
    print("SEGMENT_COUNT=5")
    print("TIMELINE_SECONDS=60")
    print(f"NARRATION_SOURCE_SECONDS={narration_seconds:.3f}")
    print("NARRATION_TIMING=PASS")
    print("TRAINING_ALLOWED=0")
    print("BLIND_ACCESS=0")
    print("PUBLICATION_PERFORMED=0")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (BriefGeneratorError, EditorialError) as exc:
        print("##### SECTION RESULTS FOR ASSISTANT ######")
        print("BRIEF_GENERATOR=BLOCKED")
        print(f"ERROR={exc}")
        raise SystemExit(1)
