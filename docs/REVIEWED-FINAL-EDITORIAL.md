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
- linkedin: title (max 200 characters), platform-specific text (max 2800 characters including the canonical FINAL header)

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

## Immutable V85 technical FINAL compatibility

V85 is an engineering closure, not a scientific execution. The published
source snapshot remains immutable. Its integration-job count (2) is not a
binary PASS flag, despite its legacy metric suffix. The exact pinned V85
snapshot permits that single count and projects only the YouTube description
into the existing no-URL, arrow-normalized format. The public evidence link
remains in LinkedIn and the GitHub Discussion; YouTube names the repository
and Discussion 38 instead. All evidence, narration, timeline, title, tags,
LinkedIn copy and receipt provenance remain unchanged. Other versions retain
the original rules. CI verifies the actual published metadata snapshot and
validates the resulting Short without training, BLIND access or publication.

## Canonical LinkedIn FINAL header

All FINAL-DEV-FLOW LinkedIn native video posts use the exact two-line header,
followed by a blank line and the reviewed editorial body:

```text
MINI-KUZAI // LLM FROM SCRATCH
FLOW Vxx OK

[Reviewed editorial body]
```

The shared publication-free formatter validates the version, prepends the
header when absent, accepts an existing exact header once, and rejects
malformed, duplicated or wrong-version reserved header lines. The 2800-character
limit includes the full header and blank line; never truncate the reviewed body.
The editorial preflight checks the final transport length and the LinkedIn
handoff applies the formatter. The immutable editorial and Short brief remain
unchanged. Existing published posts and publication receipts are not rewritten,
and no publication is triggered by this maintenance or its tests.

---

##### **`THE KUZ NETWORK - KUSANAGI8200 - @2026`**
