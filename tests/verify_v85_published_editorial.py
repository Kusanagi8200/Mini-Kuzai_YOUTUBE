"""Publication-free check of the actual pinned V85 FINAL snapshot."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from generate_dev_flow_short_brief import validate_provenance
from linkedin_commentary import format_final_commentary
from reviewed_editorial import EditorialError, reviewed_fields
from validate_dev_flow_short_brief import validate_brief
from youtube_upload import normalize_description

mini = Path(sys.argv[1]).resolve()
receipt, request, report, commit = validate_provenance("V85", mini)
assert receipt["closure_scope"] == "TECHNICAL_ONLY"
assert receipt["scientific_execution_completed"] is False
record = json.loads((mini / "automation/dev-flow/editorial/V85-final.json").read_text())
assert record["evidence"]["V85_HOSTED_INTEGRATION_JOBS_PASS"] == 2

fields = reviewed_fields(mini, "V85", request["report"], commit, report)
for key in ("timeline", "narration", "linkedin"):
    assert fields[key] == record[key]
# Verify the future formatting contract against the real V85 copy without
# altering the already-published V85 brief, receipt or post.
header = "MINI-KUZAI // LLM FROM SCRATCH\nFLOW V85 OK\n\n"
assert format_final_commentary("V85", fields["linkedin"]["text"]) == header + record["linkedin"]["text"]
assert fields["youtube"]["title"] == record["youtube"]["title"]
assert fields["youtube"]["tags"] == record["youtube"]["tags"]
description = fields["youtube"]["description"]
assert normalize_description(description) == description
assert "https://" not in description and "http://" not in description
assert "Scientific execution → not executed." in description
assert "GitHub repository Kusanagi8200/Mini-Kuzai, Discussion 38." in description

try:
    reviewed_fields(mini, "V85", request["report"],
                    "f221e30bea02038f7e46ec3b023c9e9b4d1d73bf", report)
except EditorialError:
    pass
else:
    raise AssertionError("Wrong FINAL source commit must be rejected")

brief = {
    "schema_version": 1, "step": "V85", "video_id": "VIDEO-V85-FINAL",
    "source": {
        "final_receipt": "automation/dev-flow/receipts/V85-final.json",
        "gogit_report": request["report"], "source_commit": commit,
        "final_status": receipt["status"],
    },
    **fields,
}
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "V85-final.json"
    path.write_text(json.dumps(brief, ensure_ascii=False) + "\n", encoding="utf-8")
    result = validate_brief(path, mini)
    assert result["step"] == "V85"
    assert result["timeline_seconds"] == 60
print("V85_ACTUAL_FINAL_BRIEF_CONTRACT=PASS")
print("SCIENTIFIC_EXECUTION=0")
print("PUBLICATION_PERFORMED=0")
