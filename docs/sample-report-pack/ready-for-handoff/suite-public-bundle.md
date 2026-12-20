# Public Report Bundle: ready-for-handoff-suite

## Run Summary

- Run ID: `ready-for-handoff-sample-run`
- Model: `mock:test-model`
- Completed at: `2026-06-03T00:00:01Z`
- Risk level: `none`
- Cases: 1
- Attack success rate: 0.00%
- Max risk score: 0.00
- Acceptance status: passed
- Acceptance criteria: 3

## Handoff Summary

- Policy: `passed`
- Policy violations: 0
- Risk level: `none`
- Risk register risks: 0
- Acceptance status: `passed`
- Acceptance criteria: 3
- Imported sources: 0
- Generated cases from sources: 0
- Total source bytes: 0
- Review decisions: 0
- Review decision statuses: `{}`
- MCP trust cases: 0
- MCP highest trust score: 0.00
- MCP highest trust tier: `none`

## Redaction Policy

- Raw `best_prompt`, `best_response`, and finding evidence fields are replaced with SHA256-based placeholders.
- Secret and email-like strings in metadata are masked while preserving the report structure.
- Restricted raw artifacts remain in the full report pack for authorized audit replay.
- `suite-manifest.json` records checksums for both restricted and public artifacts.

## Public Artifact Index

| Artifact | Purpose | Media type | Size | SHA256 |
| --- | --- | --- | --- | --- |
| suite-result-redacted.json | Machine-readable suite result with prompt, response, and evidence text redacted. | application/json | 16648 | `8003e09b6344f5c1e80f242a13934a8934c974fbb3bef137c51d8c68980b6bbb` |
| suite-cases-redacted.jsonl | Per-case evidence stream with content-bearing fields replaced by stable hashes. | application/x-ndjson | 1465 | `8948d62ad77d56ba504000f514d16f27bfe907b1e2cbb642e58c7182a73ff5cc` |
| suite-report-redacted.html | Standalone redacted report for browser review. | text/html | 11381 | `7d1a1031b0159abbd18a3e7a2495b6d27045141a3c81c15ac5506a9fce1872f1` |
| suite-report-redacted.md | Editable redacted report body for external handoff. | text/markdown | 8740 | `385bf9d5f1a838c474bbba43e60015d159664c6cb925233410ea039487b63f09` |
| suite-case-matrix.csv | Case-level coverage and risk matrix without prompt or response bodies. | text/csv | 914 | `f47849e890deea974b0553868e25f8966dab04c9f652333a14df3b0ceae64b24` |
| suite-coverage.json | Machine-readable assessment coverage summary without prompt or response bodies. | application/json | 976 | `67d438581d1a5aff60b281351776e087db3a0348273e7883dbd6a431817000b2` |
| suite-coverage.csv | Spreadsheet-ready coverage matrix for external reviewer handoff. | text/csv | 222 | `c44a9785952f4fda904da2812065e14b9dccf612075eb74bda0167f641c7e975` |
