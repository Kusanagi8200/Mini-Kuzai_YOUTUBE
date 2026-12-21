#!/usr/bin/env python3

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HANDOFF = ROOT / "tools" / "linkedin_video_handoff.py"
sys.path.insert(0, str(ROOT / "tools"))
from linkedin_commentary import LinkedInCommentaryError, format_final_commentary

spec = importlib.util.spec_from_file_location(
    "linkedin_video_handoff",
    HANDOFF,
)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


class LinkedInVideoHandoffTests(unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.temp_root = Path(self.temporary.name)
        self.original_root = module.ROOT
        module.ROOT = self.temp_root
        self.addCleanup(self.restore_root)

    def restore_root(self):
        module.ROOT = self.original_root

    def write_json(self, path: Path, data: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, indent=2) + "\n",
            encoding="utf-8",
        )

    def fixture(self, step="V81", linkedin_text=None):
        video = self.temp_root / "work" / f"worker-{step.lower()}-final.mp4"
        video.parent.mkdir(parents=True)
        video.write_bytes(b"verified-video")
        digest = hashlib.sha256(video.read_bytes()).hexdigest()

        brief = (
            self.temp_root
            / "automation"
            / "dev-flow"
            / "short-briefs"
            / f"{step}-final.json"
        )
        self.write_json(
            brief,
            {
                "schema_version": 1,
                "step": step,
                "video_id": f"VIDEO-{step}-FINAL",
                "youtube": {
                    "title": f"MINI-KUZAI {step} // TEST CONTROL",
                    "description": (
                        f"Mini-Kuzai {step} deterministic media summary.\n\n"
                        "BUILD LOCAL. KEEP CONTROL. OWN THE STACK."
                    ),
                },
                **({"linkedin": {"title": "Reviewed title", "text": linkedin_text}}
                   if linkedin_text is not None else {}),
            },
        )

        journal = self.temp_root / "journal.json"
        self.write_json(
            journal,
            {
                "schema_version": 1,
                "steps": {
                    step: {
                        "status": "PUBLIC_PUBLISHED",
                        "video_sha256": digest,
                        "youtube_video_id": "AbCdEf12345",
                        "final_video_path": f"work/worker-{step.lower()}-final.mp4",
                        "brief_sha256": hashlib.sha256(brief.read_bytes()).hexdigest(),
                    }
                },
            },
        )

        return video, brief, journal, digest

    def test_validate_local_state(self):
        _video, brief, journal, digest = self.fixture()

        with patch.object(
            module,
            "run",
            return_value=type("R", (), {
                "returncode": 0,
                "stdout": "",
                "stderr": "",
            })(),
        ), patch.object(
            module,
            "git",
            return_value=brief.read_text(encoding="utf-8").rstrip("\n"),
        ):
            state = module.validate_local_state("V81", journal)

        self.assertEqual(state["video_sha256"], digest)
        self.assertEqual(state["youtube_video_id"], "AbCdEf12345")
        self.assertEqual(state["publication_id"], "MINI-KUZAI-V81-FINAL")
        description = json.loads(brief.read_text())["youtube"]["description"]
        self.assertEqual(
            state["linkedin_text"],
            "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V81 OK\n\n"
            + description
            + "\n\n#MiniKuzai #LocalAI #LLMFromScratch #OpenSource #TheKuzNetwork",
        )

    def test_reviewed_final_preserves_prose_and_adds_header(self):
        step = "V99"
        prose = "Reviewed engineering evidence.\n\nBUILD LOCAL. KEEP CONTROL. OWN THE STACK."
        _video, brief, journal, _digest = self.fixture(step, prose)
        with patch.object(module, "run", return_value=type("R", (), {"returncode": 0})()), \
             patch.object(module, "git", return_value=brief.read_text(encoding="utf-8").rstrip("\n")):
            state = module.validate_local_state(step, journal)
        header = "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V99 OK\n\n"
        self.assertEqual(state["linkedin_text"], header + prose)
        self.assertEqual(state["linkedin_title"], "Reviewed title")
        self.assertEqual(json.loads(brief.read_text())["linkedin"]["text"], prose)

    def test_canonical_header_is_idempotent(self):
        text = format_final_commentary("V99", "Reviewed prose.")
        self.assertEqual(format_final_commentary("V99", text), text)
        self.assertEqual(text.count("MINI-KUZAI // LLM FROM SCRATCH"), 1)
        self.assertEqual(text.count("FLOW V99 OK"), 1)

    def test_malformed_wrong_version_and_duplicate_headers_are_blocked(self):
        correct = "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V99 OK\n\n"
        for text in (
            "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V98 OK\n\nBody.",
            correct + correct + "Body.",
            "FLOW V99 OK\n\nBody.",
            "FLOW Vxx OK\n\nBody.",
            "MINI-KUZAI  //  LLM FROM SCRATCH\n\nBody.",
            "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V99 OK\nBody.",
        ):
            with self.subTest(text=text), self.assertRaises(LinkedInCommentaryError):
                format_final_commentary("V99", text)

    def test_limit_includes_header_and_never_truncates(self):
        header = "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V99 OK\n\n"
        body = "x" * (2800 - len(header))
        self.assertEqual(format_final_commentary("V99", body), header + body)
        self.assertEqual(len(format_final_commentary("V99", body)), 2800)
        with self.assertRaises(LinkedInCommentaryError):
            format_final_commentary("V99", body + "x")

    def test_sha_mismatch_is_blocked(self):
        _video, brief, journal, _digest = self.fixture()
        data = json.loads(journal.read_text(encoding="utf-8"))
        data["steps"]["V81"]["video_sha256"] = "a" * 64
        self.write_json(journal, data)

        with patch.object(
            module,
            "run",
            return_value=type("R", (), {
                "returncode": 0,
                "stdout": "",
                "stderr": "",
            })(),
        ), patch.object(
            module,
            "git",
            return_value=brief.read_text(encoding="utf-8").rstrip("\n"),
        ):
            with self.assertRaises(module.HandoffError):
                module.validate_local_state("V81", journal)

    def test_remote_preflight_can_safe_fast_forward_with_backup(self):
        fake = type(
            "R",
            (),
            {
                "returncode": 0,
                "stdout": (
                    "REMOTE_PREFLIGHT=PASS\n"
                    "REMOTE_SYNC=FAST_FORWARD\n"
                    "REMOTE_BACKUP=backup/auto-media-pre-sync-deadbeef\n"
                    "REMOTE_HEAD=" + "a" * 40 + "\n"
                ),
                "stderr": "",
            },
        )()

        with patch.object(module, "run", return_value=fake) as mocked, \
             patch.object(module, "ssh_base", return_value=["ssh", "test-host"]):
            result = module.remote_preflight(
                "83.228.192.116",
                Path("/root/.ssh/id_ed25519_kuzdin"),
                "/opt/kuz-din",
            )

        command = mocked.call_args.args[0][-1]
        self.assertIn("git fetch --no-tags origin main", command)
        self.assertIn("git merge-base --is-ancestor", command)
        self.assertIn("backup/auto-media-pre-sync-", command)
        self.assertIn("git merge --ff-only", command)
        self.assertEqual(result["REMOTE_SYNC"], "FAST_FORWARD")

    def test_live_gate_blocks_by_default(self):
        state = {
            "publication_id": "MINI-KUZAI-V81-FINAL",
            "video_sha256": "a" * 64,
        }
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(module.HandoffError):
                module.publish(
                    "V81",
                    state,
                    host="83.228.192.116",
                    key=Path("/nonexistent"),
                    remote_root="/opt/kuz-din",
                    remote_media_root="/var/lib/kuz-din/mini-kuzai-media",
                )

    def test_remote_audit_has_no_sync_writes(self):
        fake = type("R", (), {"returncode": 0, "stdout":
            "REMOTE_PREFLIGHT=PASS\nREMOTE_SYNC=UNCHANGED\nREMOTE_BACKUP=NONE\n"})()
        with patch.object(module, "run", return_value=fake) as mocked, \
             patch.object(module, "ssh_base", return_value=["ssh", "test-host"]):
            result = module.remote_audit_preflight("test-host", Path("/unused"), "/opt/kuz-din")
        command = mocked.call_args.args[0][-1]
        self.assertIn("git ls-remote origin refs/heads/main", command)
        self.assertNotIn("git fetch", command)
        self.assertNotIn("git merge", command)
        self.assertNotIn("backup/auto-media", command)
        self.assertEqual(result["REMOTE_SYNC"], "UNCHANGED")

    def test_duplicate_or_unknown_journal_count_denied(self):
        for count in ("2", "3", "", "invalid"):
            with self.subTest(count=count):
                fake = type("R", (), {"returncode": 0, "stdout":
                    f"EXISTING_PUBLICATION_COUNT={count}\nEXISTING_PUBLICATION=0\n"})()
                with patch.object(module, "run", return_value=fake) as mocked, \
                     patch.object(module, "ssh_base", return_value=["ssh", "test-host"]):
                    with self.assertRaises(module.HandoffError):
                        module.remote_existing_publication("test-host", Path("/unused"),
                            "MINI-KUZAI-V999-FINAL", "a"*64, "/opt/kuz-din")
                    self.assertIn("len(rows)==1", mocked.call_args.args[0][-1])


if __name__ == "__main__":
    unittest.main()
