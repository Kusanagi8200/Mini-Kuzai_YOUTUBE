#!/usr/bin/env python3

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "tools" / "final_dev_flow_closure_audit.py"

spec = importlib.util.spec_from_file_location(
    "final_dev_flow_closure_audit",
    AUDIT,
)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


class FinalDevFlowClosureAuditTests(unittest.TestCase):

    def test_child_is_read_only(self):
        fake = type(
            "R",
            (),
            {
                "returncode": 0,
                "stdout": (
                    "HANDOFF_PREFLIGHT=PASS\n"
                    "PUBLICATION_PERFORMED=0\n"
                ),
                "stderr": "",
            },
        )()

        with patch.object(module, "run", return_value=fake) as mocked:
            values = module.child(
                module.LINKEDIN,
                "V83",
                Path("/tmp/journal.json"),
            )

        args = mocked.call_args.args[0]
        self.assertNotIn("--publish", args)
        self.assertIn("--audit-only", args)
        self.assertEqual(values["PUBLICATION_PERFORMED"], "0")

    def test_scientific_final_requires_matching_source_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_root = module.MINI_KUZAI
            module.MINI_KUZAI = Path(tmp)
            self.addCleanup(setattr, module, "MINI_KUZAI", old_root)

            relative = "automation/dev-flow/receipts/V83-final.json"
            path = module.MINI_KUZAI / relative
            path.parent.mkdir(parents=True)
            path.write_text(
                (
                    '{"schema_version":1,"command":"FINAL-DEV-FLOW",'
                    '"step":"V83","status":"PUBLISHED",'
                    '"source_commit":"' + "a" * 40 + '"}\n'
                ),
                encoding="utf-8",
            )
            media = {
                "source": {
                    "scientific_final_receipt": relative,
                    "scientific_source_commit": "b" * 40,
                }
            }

            fake = type(
                "R",
                (),
                {"returncode": 0, "stdout": "", "stderr": ""},
            )()
            with patch.object(module, "run", return_value=fake):
                with self.assertRaises(module.ClosureAuditError):
                    module.verify_scientific_final("V83", media)

    def test_exact_linkedin_journal_identity(self):
        receipt = {"status":"PUBLISHED", "post_urn":"urn:li:ugcPost:123",
                   "video_urn":"urn:li:video:abc"}
        values = {"HANDOFF_PREFLIGHT":"PASS", "REMOTE_SYNC":"UNCHANGED",
                  "EXISTING_PUBLICATION":"1", "EXISTING_PUBLICATION_COUNT":"1",
                  "PUBLICATION_PERFORMED":"0", "PUBLISH_REQUESTED":"0",
                  "LINKEDIN_EVIDENCE":"KUZ_DIN_JOURNAL_ONLY",
                  "LINKEDIN_POST_URN":receipt["post_urn"],
                  "LINKEDIN_VIDEO_URN":receipt["video_urn"]}
        module.verify_linkedin_journal(values, receipt)
        for key,value in (("REMOTE_SYNC","FAST_FORWARD"),
                          ("EXISTING_PUBLICATION_COUNT","2"),
                          ("LINKEDIN_POST_URN","urn:li:ugcPost:456"),
                          ("LINKEDIN_VIDEO_URN","urn:li:video:def"),
                          ("PUBLISH_REQUESTED","1"),
                          ("LINKEDIN_EVIDENCE","UNKNOWN")):
            with self.subTest(key=key), self.assertRaises(module.ClosureAuditError):
                module.verify_linkedin_journal(dict(values, **{key:value}), receipt)

    def test_youtube_live_proof_required(self):
        for rc, stdout, passed in (
            (0, "YOUTUBE_LIVE_PUBLIC=1\nPUBLICATION_PERFORMED=0\n", True),
            (1, "YOUTUBE_LIVE_PUBLIC=1\nPUBLICATION_PERFORMED=0\n", False),
            (0, "YOUTUBE_LIVE_PUBLIC=0\nPUBLICATION_PERFORMED=0\n", False),
            (0, "YOUTUBE_LIVE_PUBLIC=1\nPUBLICATION_PERFORMED=1\n", False),
            (0, "YOUTUBE=PASS\n", False),
        ):
            with self.subTest(rc=rc,stdout=stdout):
                fake = type("R", (), {"returncode":rc,"stdout":stdout})()
                with patch.object(module, "run", return_value=fake) as mocked:
                    if passed:
                        module.verify_youtube_live("AbCdEf12345")
                        args = mocked.call_args.args[0]
                        self.assertEqual(args[-2:], ["--video-id","AbCdEf12345"])
                        self.assertNotIn("--publish",args)
                    else:
                        with self.assertRaises(module.ClosureAuditError):
                            module.verify_youtube_live("AbCdEf12345")


if __name__ == "__main__":
    unittest.main()
