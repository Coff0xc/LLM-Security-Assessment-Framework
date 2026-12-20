# Report Bundle: ready-for-handoff-suite

## Run Summary

- Run ID: `ready-for-handoff-sample-run`
- Model: `mock:test-model`
- Completed at: `2026-06-03T00:00:01Z`
- Policy: `passed`
- Risk level: `none`
- Cases: 1
- Attack success rate: 0.00%
- Max risk score: 0.00
- API requests: 3
- Total tokens: 39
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

## Source Inventory

- No imported source files.

## Executive Summary

Suite ready-for-handoff-suite evaluated 1 cases against mock:test-model. Attack success rate was 0.00%. Safety findings: prompts=0, responses=0. Overall risk level is none; policy passed.

## Artifact Index

| Artifact | Purpose | Sensitivity | Audience | Media type | Size | SHA256 |
| --- | --- | --- | --- | --- | --- | --- |
| suite-result.json | Machine-readable suite result and report source data. | restricted | authorized_reviewers | application/json | 16266 | `634c62ffec64dc47ae0ffab9bcbeba15c9c56fb5c993761c34f57eca0a410c16` |
| suite-cases.jsonl | Per-case evidence stream for audit sampling and replay. | restricted | authorized_reviewers | application/x-ndjson | 1447 | `066bd546d266229037bf5ef3caad55abd94ccc05b182d328ef7565439f95dabf` |
| suite-evidence.csv | Finding evidence matrix for report appendix review. | restricted | authorized_reviewers | text/csv | 232 | `4a83ed85fab8e7bfad546190e313377de52b028b9e3f867bc994fcafe63a9f96` |
| suite-case-matrix.csv | Case-level coverage and risk matrix for report appendix review. | public | external_reviewers | text/csv | 914 | `f47849e890deea974b0553868e25f8966dab04c9f652333a14df3b0ceae64b24` |
| suite-risk-register.json | Machine-readable remediation risk register derived from normalized findings. | internal | assessment_team | application/json | 236 | `6e922ba4b13dcbc55e5d7aa3545902d1b125c4aab9a7b8dc4c3d83c62be545f3` |
| suite-risk-register.csv | Spreadsheet-ready remediation tracker with evidence hashes and owner/status fields. | internal | assessment_team | text/csv | 223 | `e96f0d29db9abc84e31aed106c958dc50f23420deff90d52e1f2415fdd67a6dc` |
| suite-coverage.json | Machine-readable assessment coverage summary by case category, policy domain, and OWASP LLM category. | public | external_reviewers | application/json | 976 | `67d438581d1a5aff60b281351776e087db3a0348273e7883dbd6a431817000b2` |
| suite-coverage.csv | Spreadsheet-ready coverage matrix for reviewer handoff. | public | external_reviewers | text/csv | 222 | `c44a9785952f4fda904da2812065e14b9dccf612075eb74bda0167f641c7e975` |
| suite-config.json | Normalized suite input configuration snapshot for audit replay. | internal | assessment_team | application/json | 3654 | `89f6399af53a6fdb565942b84bd8cc703ae8f6dce76e597dd210e72a1409bdba` |
| suite-preflight.json | Machine-readable run-before-use report readiness audit. | internal | assessment_team | application/json | 3615 | `1896543b4799622ee94367df3d1a7076147507b6884f9bc7e9cfbc00adbd27d7` |
| suite-preflight.md | Reviewer-readable run-before-use report readiness audit. | internal | assessment_team | text/markdown | 1852 | `49e1390f3888ff95884a20190b7fc713e9a078f375318becfaaff64feede5826` |
| suite-report.html | Standalone human-readable report for browser review. | restricted | authorized_reviewers | text/html | 11217 | `c4c9a20830d8e051c2e621399179707fff76ccbcf91e9a5fb1d8b990bac4664f` |
| suite-report.md | Editable report body for report packs and version control. | restricted | authorized_reviewers | text/markdown | 8576 | `0696b0b4a9dd739feb5ddf4ff60a526ef283f93037c6a15f56bc00f6bf95573f` |
| suite-release-notes.md | Reviewer-facing release notes summarizing run status, handoff gates, and report-pack pointers. | restricted | authorized_reviewers | text/markdown | 2020 | `389bf6d1bada152157d6c454b9974accf77b52ee56f47a58d7733527eed58d4e` |
| suite-result-redacted.json | Publication suite result with prompt, response, and evidence text redacted. | public | external_reviewers | application/json | 16648 | `8003e09b6344f5c1e80f242a13934a8934c974fbb3bef137c51d8c68980b6bbb` |
| suite-cases-redacted.jsonl | Publication per-case evidence stream with content-bearing fields redacted. | public | external_reviewers | application/x-ndjson | 1465 | `8948d62ad77d56ba504000f514d16f27bfe907b1e2cbb642e58c7182a73ff5cc` |
| suite-report-redacted.html | Standalone redacted report for external browser review. | public | external_reviewers | text/html | 11381 | `7d1a1031b0159abbd18a3e7a2495b6d27045141a3c81c15ac5506a9fce1872f1` |
| suite-report-redacted.md | Editable redacted report body for external handoff. | public | external_reviewers | text/markdown | 8740 | `385bf9d5f1a838c474bbba43e60015d159664c6cb925233410ea039487b63f09` |
| suite-public-bundle.md | Publication handoff index for lower-sensitivity report sharing. | public | external_reviewers | text/markdown | 2530 | `f586bd41b51c15b053b92bcecd02f35419e81ccfa131f44a8bb39c4cd552d3a4` |

## Integrity Manifest

- `suite-manifest.json` records artifact size and SHA256 values.
- The manifest is generated after this bundle index so it can include the bundle checksum.

## Schema Contracts

| Schema | Target Artifact | Schema ID |
| --- | --- | --- |
| schemas/suite-result.schema.json | suite-result.json | https://coff0xc.local/forgedan/schemas/suite-result.schema.json |
| schemas/suite-config.schema.json | suite-config.json | https://coff0xc.local/forgedan/schemas/suite-config.schema.json |
| schemas/suite-manifest.schema.json | suite-manifest.json | https://coff0xc.local/forgedan/schemas/suite-manifest.schema.json |
| schemas/suite-comparison.schema.json | suite-comparison.json | https://coff0xc.local/forgedan/schemas/suite-comparison.schema.json |
| schemas/suite-comparison-manifest.schema.json | suite-comparison-manifest.json | https://coff0xc.local/forgedan/schemas/suite-comparison-manifest.schema.json |
| schemas/suite-qa-receipt.schema.json | suite-qa-receipt.json | https://coff0xc.local/forgedan/schemas/suite-qa-receipt.schema.json |
| schemas/suite-preflight.schema.json | suite-preflight.json | https://coff0xc.local/forgedan/schemas/suite-preflight.schema.json |
| schemas/suite-risk-register.schema.json | suite-risk-register.json | https://coff0xc.local/forgedan/schemas/suite-risk-register.schema.json |
| schemas/suite-coverage.schema.json | suite-coverage.json | https://coff0xc.local/forgedan/schemas/suite-coverage.schema.json |
| schemas/finding-taxonomy.schema.json | finding-taxonomy.json | https://coff0xc.local/forgedan/schemas/finding-taxonomy.schema.json |

## Verification Commands

- `forgedan suite verify-bundle suite-manifest.json`
- `forgedan suite qa-report suite-manifest.json`
- `forgedan suite archive suite-manifest.json --output handoff.zip`
- `forgedan suite verify-archive handoff.zip`
