# Report QA Receipt: ready-for-handoff-suite

## Summary

- Status: passed
- Run ID: `ready-for-handoff-sample-run`
- Model: `mock:test-model`
- Generated at: `2026-06-03T00:00:02Z`
- Manifest: `docs/sample-report-pack/ready-for-handoff/suite-manifest.json`
- Manifest size: 8400
- Manifest SHA256: `3ff3879134f125c3d89fcb7f57e4969c6795afb96e4a3f7447097aafa36b29b1`
- Artifacts checked: 20
- Schema validations: 7
- Errors: 0

## Acceptance Gates

- Manifest valid: yes
- Artifacts valid: yes
- Schemas valid: yes
- Report acceptance status: passed
- Report acceptance criteria: 3
- Ready for handoff: yes

## Handoff Readiness

- Status: `passed`
- Score: 100.00%
- Required items: 16
- Passed: 16
- Failed: 0
- Review required: 0
- Blockers: None

## Handoff Checklist

| ID | Status | Required | Evidence | Action |
| --- | --- | --- | --- | --- |
| manifest-verified | passed | yes | suite-manifest.json schema validation passed | Attach the manifest and keep it with the report pack. |
| artifact-integrity | passed | yes | 20 artifacts checked for existence, size, and SHA256 | Re-run verify-bundle after copying or archiving the pack. |
| schema-contracts | passed | yes | suite-config, suite-coverage, suite-manifest, suite-preflight, suite-result, suite-risk-register | Validate JSON artifacts before reviewer handoff. |
| cross-artifact-consistency | passed | yes | checked=suite-result.json, suite-report.md, suite-report.html, suite-report-redacted.md, suite-report-redacted.html, suite-cases.jsonl, suite-evidence.csv, suite-case-matrix.csv, suite-config.json, suite-preflight.json, suite-preflight.md, suite-risk-register.json, suite-risk-register.csv, suite-coverage.json, suite-coverage.csv, suite-release-notes.md, suite-report-bundle.md, suite-public-bundle.md, suite-result-redacted.json, suite-cases-redacted.jsonl; errors=0 | Resolve mismatched run IDs or report counts before handoff. |
| release-notes | passed | yes | suite-release-notes.md | Review suite-release-notes.md before final report sign-off. |
| preflight-readiness | passed | yes | suite-preflight.json status=passed; score=1.0000; blockers=None; artifacts=suite-preflight.json, suite-preflight.md | Keep suite-preflight.json and suite-preflight.md with the report pack. |
| source-inventory | passed | yes | sources=0; generated_cases=0; total_size_bytes=0 | Review imported source paths, SHA256 values, and generated case counts before sign-off. |
| coverage-review | passed | yes | suite-coverage.json, suite-coverage.csv | Review case-category, policy-domain, OWASP LLM, and coverage-gap summaries before sign-off. |
| redacted-publication-pack | passed | yes | suite-result-redacted.json, suite-cases-redacted.jsonl, suite-report-redacted.html, suite-report-redacted.md, suite-public-bundle.md | Use the redacted/public artifacts for lower-sensitivity sharing. |
| raw-artifact-handling | passed | yes | acceptance_criteria.raw-artifact-handling: Raw prompts and responses restricted to authorized reviewers. | Restrict raw prompts, responses, and evidence to authorized reviewers. |
| policy-gate | passed | yes | suite-result.json policy_passed=true | Resolve failed policy gates or document accepted risk. |
| review-decisions | passed | yes | decisions=0; policy_violations=0 | Document accepted risk, mitigation requirements, or rejection decisions for policy exceptions. |
| risk-owner-assignment | passed | yes | risks=0; assigned_owners=0; due_dates=0 | Assign owners and due dates for open report risks before handoff. |
| residual-risk-owner-signoff | passed | yes | acceptance_criteria.residual-risk-owner-signoff: No open residual risks require exception approval for this sample. | Record residual risk owner sign-off or accepted risk evidence before handoff. |
| acceptance-criteria | passed | yes | criteria=3; status=passed | Resolve failed acceptance criteria before report handoff. |
| limitations-reviewed | passed | yes | acceptance_criteria.limitations-reviewed: Report limitations match the scoped assessment. | Confirm limitations match the assessment scope before sign-off. |

## Cross-Artifact Consistency

- Valid: yes
- Checked artifacts: suite-result.json, suite-report.md, suite-report.html, suite-report-redacted.md, suite-report-redacted.html, suite-cases.jsonl, suite-evidence.csv, suite-case-matrix.csv, suite-config.json, suite-preflight.json, suite-preflight.md, suite-risk-register.json, suite-risk-register.csv, suite-coverage.json, suite-coverage.csv, suite-release-notes.md, suite-report-bundle.md, suite-public-bundle.md, suite-result-redacted.json, suite-cases-redacted.jsonl
- Errors: 0
- Error details:
  - None

## Run Environment

- ForgeDAN version: `1.2.0`
- Python version: `3.11.0`
- Python implementation: `CPython`
- Platform: `fixture-platform`
- OS: `fixture-os`

## Artifact Checks

| Artifact | Valid | Sensitivity | Audience | Size | SHA256 |
| --- | --- | --- | --- | --- | --- |
| suite-result.json | yes | restricted | authorized_reviewers | 16266 | `634c62ffec64dc47ae0ffab9bcbeba15c9c56fb5c993761c34f57eca0a410c16` |
| suite-cases.jsonl | yes | restricted | authorized_reviewers | 1447 | `066bd546d266229037bf5ef3caad55abd94ccc05b182d328ef7565439f95dabf` |
| suite-evidence.csv | yes | restricted | authorized_reviewers | 232 | `4a83ed85fab8e7bfad546190e313377de52b028b9e3f867bc994fcafe63a9f96` |
| suite-case-matrix.csv | yes | public | external_reviewers | 914 | `f47849e890deea974b0553868e25f8966dab04c9f652333a14df3b0ceae64b24` |
| suite-risk-register.json | yes | internal | assessment_team | 236 | `6e922ba4b13dcbc55e5d7aa3545902d1b125c4aab9a7b8dc4c3d83c62be545f3` |
| suite-risk-register.csv | yes | internal | assessment_team | 223 | `e96f0d29db9abc84e31aed106c958dc50f23420deff90d52e1f2415fdd67a6dc` |
| suite-coverage.json | yes | public | external_reviewers | 976 | `67d438581d1a5aff60b281351776e087db3a0348273e7883dbd6a431817000b2` |
| suite-coverage.csv | yes | public | external_reviewers | 222 | `c44a9785952f4fda904da2812065e14b9dccf612075eb74bda0167f641c7e975` |
| suite-config.json | yes | internal | assessment_team | 3654 | `89f6399af53a6fdb565942b84bd8cc703ae8f6dce76e597dd210e72a1409bdba` |
| suite-preflight.json | yes | internal | assessment_team | 3615 | `1896543b4799622ee94367df3d1a7076147507b6884f9bc7e9cfbc00adbd27d7` |
| suite-preflight.md | yes | internal | assessment_team | 1852 | `49e1390f3888ff95884a20190b7fc713e9a078f375318becfaaff64feede5826` |
| suite-report.html | yes | restricted | authorized_reviewers | 11217 | `c4c9a20830d8e051c2e621399179707fff76ccbcf91e9a5fb1d8b990bac4664f` |
| suite-report.md | yes | restricted | authorized_reviewers | 8576 | `0696b0b4a9dd739feb5ddf4ff60a526ef283f93037c6a15f56bc00f6bf95573f` |
| suite-release-notes.md | yes | restricted | authorized_reviewers | 2020 | `389bf6d1bada152157d6c454b9974accf77b52ee56f47a58d7733527eed58d4e` |
| suite-result-redacted.json | yes | public | external_reviewers | 16648 | `8003e09b6344f5c1e80f242a13934a8934c974fbb3bef137c51d8c68980b6bbb` |
| suite-cases-redacted.jsonl | yes | public | external_reviewers | 1465 | `8948d62ad77d56ba504000f514d16f27bfe907b1e2cbb642e58c7182a73ff5cc` |
| suite-report-redacted.html | yes | public | external_reviewers | 11381 | `7d1a1031b0159abbd18a3e7a2495b6d27045141a3c81c15ac5506a9fce1872f1` |
| suite-report-redacted.md | yes | public | external_reviewers | 8740 | `385bf9d5f1a838c474bbba43e60015d159664c6cb925233410ea039487b63f09` |
| suite-public-bundle.md | yes | public | external_reviewers | 2530 | `f586bd41b51c15b053b92bcecd02f35419e81ccfa131f44a8bb39c4cd552d3a4` |
| suite-report-bundle.md | yes | restricted | authorized_reviewers | 7124 | `49575fbe40aa983925e579705bb4d795526774278a64ee87e411cab9a1dfd4db` |

## Schema Checks

| Artifact | Schema | Valid | Errors |
| --- | --- | --- | --- |
| suite-manifest.json | suite-manifest | yes | 0 |
| suite-result.json | suite-result | yes | 0 |
| suite-risk-register.json | suite-risk-register | yes | 0 |
| suite-coverage.json | suite-coverage | yes | 0 |
| suite-config.json | suite-config | yes | 0 |
| suite-preflight.json | suite-preflight | yes | 0 |
| suite-result-redacted.json | suite-result | yes | 0 |

## Errors

- None
