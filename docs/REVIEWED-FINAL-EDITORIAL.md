# Reviewed FINAL editorial - V85 and later

The scientific GOGIT report and GitHub scientific FINAL remain authoritative.
ChatGPT drafts the English editorial after reviewing the immutable report and the
scientific protocol. Review every claim, metric, denominator, interpretation and
limitation before approval. Do not equate aggregate PASS with semantic competence.

Before publishing FINAL, commit `automation/dev-flow/editorial/Vxx-final.json`
to Mini-Kuzai main through the reviewed PR workflow. The FINAL request source
commit must already include this record. No additional runtime LLM or API key is
needed. Missing or changed editorial content blocks V85+ media generation.

Required JSON fields:

- schema_version: 1
- step: the exact Vxx
- report: the immutable scientific GOGIT report path
- report_sha256: SHA-256 of the exact committed report bytes
- evidence: object of scientifically relevant step-prefixed metric names and exact integer values
- timeline: five 12-second segments, canonical Short schema
- narration: 80 to 900 characters, measured with Piper before FINAL (45 to 55 seconds)
- youtube: title, description, tags, publication_mode public, canonical Short schema
- linkedin: title (max 200 characters), platform-specific text (max 2800 characters)

Use the canonical Short schema for the three existing content fields. The
LinkedIn text must not be a copy of the YouTube description. Include concrete
scientific context, measurements, limitations and a link to the public evidence.
Preserve the 60-second video, existing safety gates and publication deduplication.
Do not invent model capabilities or expose private inputs or infrastructure.
Review the narration with Piper before FINAL. The generator does not alter or
extend reviewed prose; out-of-window narration blocks publication.

The validator checks exact equality with the reviewed source snapshot, including
the narration, scenes and both platforms' metadata. The evidence map verifies
numeric equality; it does not automatically verify the meaning of free prose.
The GitHub media fallback remains a link-only downstream receipt; the canonical
scientific Discussion is not replaced. Historic V81-V84 records remain unchanged.

CPU tests: python -m unittest discover -s tests -p test_reviewed_editorial.py -v
No external publication or training is needed for these tests.
