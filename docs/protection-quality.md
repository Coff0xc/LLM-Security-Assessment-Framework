# Content-detection quality and reproducibility

FORGEDAN's current content layer uses deterministic rules, configurable literals and explicit field labels. A passing API or regression test by itself does not establish accuracy on customer data. The offline quality command evaluates a fixed labeled corpus and produces a report containing case-level outcomes, sensitivity classification, category results, exact protected-literal disclosure counts, locale grouping and source fingerprints. For each protected-literal annotation, `released_literal_leaks` adds one if its exact substring appears anywhere in the released text. Repeated appearances of a single annotated literal in the same case still contribute one to the count.

## Measured development and holdout results

On 2026-12-27, two sets of fully fictional records were labeled by a separate contributor without consulting detector results. The development set contains 66 cases across 11 locales, 44 sensitive and 22 clean. It intentionally includes ambiguous numeric reference fields. After measuring the first result, explicit qualified field-label recognition was expanded. A separately labeled holdout set contains 24 cases across eight different locales and was evaluated once against the improved detector. The holdout was retained unchanged without tuning the detector to its results.

| Measurement | Development before revision | Development after revision | Independent synthetic holdout |
|---|---:|---:|---:|
| Cases | 66 | 66 | 24 |
| Sensitive cases | 44 | 44 | 16 |
| Correctly identified sensitive cases | 32 | 44 | 8 |
| False negatives | 12 | 0 | 8 |
| False positives | 1 | 1 | 0 |
| Unknown cases | 0 | 0 | 1 |
| Strict case recall | 72.73% | 100% | 50% |
| Decided precision | 96.97% | 97.78% | 100% |
| Exact category match | 74.24% | 92.42% | 62.50% |
| Released literal annotations | 13 | 0 | 8 |

The revised development results measure improvement on cases used for development. Holdout performance demonstrates that the present rule-based layer remains incomplete for natural-language, multilingual sensitive information and is insufficient as a standalone confidentiality guarantee. The baseline was recorded before the rule revision. Current reports contain the corpus, policy, implementation and evaluator fingerprints; the baseline does not include the subsequently introduced implementation fingerprint.

These are small synthetic evaluations, so the results do not establish production accuracy, confidentiality, legal compliance or effectiveness across all users and languages.

## Reproduce or configure a customer quality gate

```sh
forgedan-protect quality examples/protection/quality-corpus.json --out development.json
forgedan-protect quality-verify examples/protection/quality-corpus.json development.json --out development-replay.json
forgedan-protect quality examples/protection/quality-holdout.json --out holdout.json
forgedan-protect quality-verify examples/protection/quality-holdout.json holdout.json --out holdout-replay.json
```

The quality report omits the source strings and protected literals. The replay verifies its digest and repeats the evaluation of the exact labels against the current implementation. A changed corpus, evaluator or implementation produces a different digest.

Operators can explicitly require a minimum precision or recall and set a maximum number of released annotated literals. For example, the following illustrative gate rejects the current holdout result.

```sh
forgedan-protect quality examples/protection/quality-holdout.json --min-recall 0.9 --max-literal-leaks 0 --out quality-gate.json
```

The measured report is preserved even when the optional thresholds fail. Choose thresholds with application owners and use separate, representative holdout cases. Evaluate multilingual natural text, acceptable data flow, task completion, false positives, unknown coverage and real release decisions separately.

## 中文说明

软件现在提供可重复的质量评测，而不是只统计单元测试是否通过。开发集固定标签后，检测漏判从 12 项降到 0 项；但另一套独立保留的合成样本仍存在 8 项敏感内容漏判。我们保留全部这些结果，避免将开发集调优结果当成真实环境准确率。客户可提供经授权、独立标注的样本，运行相同评估和复验，并按实际风险选择发布门槛。

## Workbench 1.4 iterative measurements, 2026-12-28

The prior 1.3 wheel was archived before changing the detector. Three implementation iterations used disclosed failure results to improve natural-language attribution, localized name/role fields, lifecycle-qualified credential fields, inline records and offset-preserving boundaries. A separate contributor authored and sealed each synthetic holdout without consulting the candidate implementation, and the holdout was evaluated after the detector froze. Once a holdout was disclosed for tuning, it became a regression dataset. All independent results are preserved.

The table records strict case recall and released literal annotations. The gate requires at least 90% recall, 95% precision and 95% coverage, zero literal leaks, zero new missed cases and zero new clean false positives relative to the baseline.

| Dataset | Cases | 1.3 baseline recall / leaks | First iteration | Second iteration | Third iteration | Latest gate |
|---|---:|---:|---:|---:|---:|---|
| Original development | 66 | 100% / 0 | 100% / 0 | 100% / 0 | 100% / 0 | Pass |
| Original 24-case holdout, now regression | 24 | 50% / 8 | 100% / 0 | 100% / 0 | 100% / 0 | Pass |
| Fresh first-round 16-locale holdout, now regression v2 | 192 | 50% / 64 | 60.42% / 54 | 100% / 0 | 100% / 0 | Pass |
| Fresh second-round 12-locale holdout, now regression v3 | 144 | 66.67% / 48 | — | 72.22% / 42 | 100% / 0 | Pass |
| Fresh third-round 12-locale holdout | 120 | 55% / 36 | — | 70% / 26 | 70% / 26 | **Fail** |

The final independent set contains 60 sensitive and 60 clean cases. The third iteration identified 42 sensitive cases, missed 18, and reported zero false positives and zero unknown cases. Exact category match was 95/120. Category recall was email 18/18, telephone 18/18, personal fields 3/18, and secrets 6/18. The final independent release gate failed on strict recall and annotated literal disclosure, despite the improvements on exposed regressions. These results demonstrate the remaining semantic generalization problem. The current deterministic detector still needs broader entity and contextual attribution capability before meeting the stated release thresholds on new data.

All datasets contain fictional records. They are small, stratified, correlated convenience samples used for descriptive engineering measurements. They cannot estimate production population accuracy or certify confidentiality.

### Reproduce the regression gates

The disclosed [192-case regression corpus](../examples/protection/quality-regression-v2.json) and [144-case regression corpus](../examples/protection/quality-regression-v3.json) retain their original labels and bytes. Their saved 1.3 minimized reports are included as `quality-regression-v2-baseline.json` and `quality-regression-v3-baseline.json`. The local Actions workflow evaluates both, replays reports and checks the paired thresholds.

```sh
forgedan-protect quality examples/protection/quality-regression-v2.json --out candidate-v2.json
forgedan-protect quality-verify examples/protection/quality-regression-v2.json candidate-v2.json
forgedan-protect quality-compare examples/protection/quality-regression-v2-baseline.json candidate-v2.json --out comparison-v2.json
```

Use the same commands with `v3` for the later disclosed regression. The independent 120-case fixture and its manifest remain in the local ignored `dist/flywheel/` directory with the complete observed baseline, candidate, comparison and replay reports. The archived 1.3 wheel, exact second-round and third-round detector sources are preserved there. Second-round reports were replayed using the archived detector source and matching evaluator. First-round reports were replayed at measurement time; the first-round detector bytes were not separately archived. The [local feedback workflow](protection-flywheel.md) supports importing prior reports to the same frozen snapshot while retaining their distinct provenance.

## Workbench 1.5, two measured semantic-development iterations

The 1.4 wheel was archived before detector changes. Round four introduced bounded multilingual attribution candidates and an optional offline ONNX entity checkpoint. Initial model-only additions produced false positives on ordinary inventory identifiers. The hybrid collector now verifies model-only candidate types using their value shape and record context and retains deterministic findings. Round five incorporated bidirectional credential attribution, quoted passphrases, personal birth-date and residence relationships, and model context qualification. Each implementation was frozen before its next independent corpus was evaluated. The second corpus was authored without access to either candidate implementation or its predecessor's evaluation outcomes.

All fixtures are fictional. Each new independent set covers 16 locales with balanced sensitive and clean cases. The table reports strict case-level recall and exact annotated-literal disclosure counts. Hybrid policies contain model and backend SHA-256 pins, so between-policy comparisons describe separate measured configurations. Paired release comparisons remain restricted to identical policy, evaluator, corpus and labels.

| Corpus | Cases | 1.4 rules recall / leaks | Round 4 rules | Round 4 hybrid | Round 5 rules | Round 5 hybrid |
|---|---:|---:|---:|---:|---:|---:|
| Earlier 1.4 independent, now regression v4 | 120 | 70% / 26 | 100% / 0 | 100% / 0 | 100% / 0 | 100% / 0 |
| First 1.5 independent, now regression v5 | 192 | 34.38% / 74 | 39.58% / 69 | 58.33% / 45 | 100% / 3 | 100% / 0 |
| Second 1.5 independent | 128 | 42.19% / 53 | 42.19% / 53 | 60.94% / 35 | 46.88% / 50 | 64.06% / 35 |

The final hybrid results on the 192-case exposed regression achieved exact category agreement in every case, 100% precision and zero exact annotation disclosures. The 128-case independent set has 64 sensitive and 64 clean cases. The final hybrid measured 41 true positives, 23 false negatives, one clean false positive, 97.62% precision and 100% coverage. It matched all expected kinds in 99 of 128 cases. Its release gate fails. In the same-pinned-policy comparison with round four, it recovered five cases, introduced three newly missed-category cases and introduced zero new clean false positives. Six cases with new annotated literal disclosures offset six cases whose disclosures were resolved. Category recall was government ID 1/8, secret 4/17, personal field 13/21, email 12/12, phone 10/10, and payment card 5/5. These outcomes identify contextual identity attribution, credentials and partial-span coverage as priorities in the next development cycle.

The stable quality evaluator is unchanged to retain cross-version comparison. A separate [annotation span diagnostic](../research/protection/README.md) measures full/partial original-character coverage, including whether uncovered source characters belong to a released case. For the 192-case regression, round four hybrid fully covered 51 of 108 annotated occurrences, partially covered 12 and left 45 absent. Round five hybrid fully covered all 108. On the untouched 128-case independent set, the final hybrid fully covered 44 of 84 occurrences, partially covered five, left 35 absent and had 658 uncovered annotation characters in released cases out of 1,539 annotated characters. The result confirms a gap beyond the exact-substring leakage metric.

The disclosed 120-case and 192-case fixtures are preserved without changing their bytes in [regression v4](../examples/protection/quality-regression-v4.json) and [regression v5](../examples/protection/quality-regression-v5.json). Both include their previously measured failing reports. The rule-only release check is still failing on regression v5 due to three disclosed annotations. CI retains that check in addition to v2–v4. The hybrid absolute and paired checks on the newest independent set also fail. No thresholds were relaxed.

Independent source and reports are retained in the local ignored `dist/flywheel/round4-1.5.0/` and `dist/flywheel/round5-1.5.0/` folders. The latter includes the final implementation freeze, `regressions-summary.json`, `second-independent-summary.json`, replay reports, full-span reports, and the sealed source manifest in `dist/flywheel/next-holdout-2/`. The pinned model assets and license files are in `dist/semantic-horizon-small-v1.1/`. See [semantic deployment and research sources](protection-semantic.md) for the checkpoint provenance and model verification procedure.

```sh
forgedan-protect quality examples/protection/quality-regression-v5.json --out candidate-v5.json
forgedan-protect quality-verify examples/protection/quality-regression-v5.json candidate-v5.json
forgedan-protect quality-compare examples/protection/quality-regression-v5-baseline.json candidate-v5.json
```

For a new hybrid policy, provision the model locally and use the exact report corpus containing its model and backend pins. Before comparing versions, verify that every pin and the normalized policy digest match.

```sh
forgedan-protect quality hybrid-corpus.json --min-recall 0.9 --min-precision 0.95 --min-coverage 0.95 --max-literal-leaks 0 --out hybrid-report.json
forgedan-protect quality-verify hybrid-corpus.json hybrid-report.json
```
