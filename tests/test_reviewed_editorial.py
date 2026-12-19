import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from reviewed_editorial import EditorialError, required, reviewed_fields, verify_brief_copy


class ReviewedEditorialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Editorial Test")
        self.git("config", "user.email", "test@example.invalid")
        self.rel = "reports/assistant-results/history/PHASE03-SMOLTALK-V85-TEST.json"
        self.report = {"metrics": {"V85_COUNT": 7, "V85_PASS": 1}}
        raw = self.write(self.rel, self.report)
        self.editorial = "automation/dev-flow/editorial/V85-final.json"
        self.record = {
            "schema_version": 1, "step": "V85", "report": self.rel,
            "report_sha256": hashlib.sha256(raw).hexdigest(),
            "evidence": {"V85_COUNT": 7},
            "timeline": {"duration_seconds": 60},
            "narration": "A reviewed test narrative. " * 4,
            "youtube": {"description": "A test description."},
            "linkedin": {"title": "Test", "text": "Different test commentary."},
        }
        self.write(self.editorial, self.record)
        self.commit = self.save()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(value) + "\n").encode()
        path.write_bytes(raw)
        return raw

    def save(self):
        self.git("add", ".")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def load(self, commit=None):
        return reviewed_fields(self.root, "V85", self.rel, commit or self.commit, self.report)

    def test_version_gate(self):
        self.assertFalse(required("V84"))
        self.assertTrue(required("V85"))
        self.assertTrue(required("V100"))

    def test_valid(self):
        fields = self.load()
        verify_brief_copy(fields, fields)
        self.assertEqual(fields["linkedin"], self.record["linkedin"])

    def test_missing_editorial(self):
        (self.root / self.editorial).unlink()
        with self.assertRaises(EditorialError):
            self.load()

    def test_uncommitted_change(self):
        self.record["narration"] += "Changed."
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load()

    def test_later_committed_change(self):
        self.record["narration"] += "Changed."
        self.write(self.editorial, self.record)
        self.save()
        with self.assertRaises(EditorialError):
            self.load()

    def test_wrong_metric(self):
        self.record["evidence"]["V85_COUNT"] = 8
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())

    def test_wrong_hash(self):
        self.record["report_sha256"] = "0" * 64
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())

    def test_binary_pass_metric_remains_forbidden(self):
        self.record["evidence"] = {"V85_PASS": 1}
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())

    def test_bool_metric(self):
        self.record["evidence"] = {"V85_PASS": True}
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())

    def test_copy_tampering(self):
        fields = self.load()
        changed = dict(fields, narration="Tampered")
        with self.assertRaises(EditorialError):
            verify_brief_copy(changed, fields)

    def test_header_length_is_checked_before_final(self):
        self.record["linkedin"]["text"] = "x" * 2800
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())

    def test_wrong_version_header_is_blocked_before_final(self):
        self.record["linkedin"]["text"] = (
            "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V84 OK\n\nWrong version."
        )
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())

    def test_duplicate_platform_copy(self):
        self.record["linkedin"]["text"] = self.record["youtube"]["description"]
        self.write(self.editorial, self.record)
        with self.assertRaises(EditorialError):
            self.load(self.save())


if __name__ == "__main__":
    unittest.main()
