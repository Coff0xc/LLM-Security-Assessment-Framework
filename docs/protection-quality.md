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

### Complete annotated spans

Once a holdout is disclosed for implementation work, retain its source bytes and actual prior report as a regression benchmark. [Regression v6](../examples/protection/quality-regression-v6.json) preserves the second 1.5 independent corpus and its final rule-only report. The original 1.5 implementation independently reproduced that report before it was added to CI.

The CI regression workflow also runs the annotation span diagnostic with an additional strict release criterion. A released case must have zero uncovered annotated source characters. A corpus without annotated occurrences fails this check. The diagnostic writes its report even on a failed gate, so the existing quality report, paired comparison and character-level evidence remain available together.

```sh
python research/protection/span_coverage.py examples/protection/quality-regression-v6.json --require-complete-release --out span-regression-v6.json
```

The span gate uses original source-character coverage and does not infer semantic disclosure or establish accuracy on unannotated text. The schema and evaluator of the original case-level report remain compatible with retained historical results.

### 完整跨度检查

第二个 1.5 独立留出集现已公开用于回归。v6 数据集与规则模式的原始基线报告保留原始字节，加入 CI 前已使用归档的 1.5 实现复验匹配。新增跨度门禁要求返回放行文本的样本中，未覆盖的标注敏感字符为零，无标注样本集则不能通过该门禁。失败时仍保留跨度报告、案例级评测报告和配对比较。该指标以合成样本的标注字符为依据，语义泄漏及未标注内容仍需独立评估。

## Workbench 1.5 development, round six

The candidate expanded contextual identity and authentication-code recognition, multilingual personal attribution, and the handling of complete sensitive spans. The pinned semantic backend and original case-level quality evaluator stayed the same. The 128-case disclosed regression v6 rose from 64.06% to 100% hybrid strict recall, with 98.46% precision and zero exact annotated-literal disclosures. The span diagnostic still found one partial annotation with seven uncovered released characters (83/84 fully covered). Rules-only recall rose from 46.88% to 98.44%, with ten remaining literal disclosures. Earlier v2–v4 rules gates passed, and v5 retained three rules-only disclosures and zero hybrid disclosures.

A new authoring agent independently sealed 72 fictional cases in 12 locales (36 sensitive, 36 clean, 57 annotations). The detector author had no access to the new fixtures before the candidate freeze. The labels have no external human review. On this new corpus, the sixth-round candidate made only limited generalization improvements.

| Mode | 1.5 baseline recall / precision / leaks | Round six recall / precision / leaks | Uncovered released annotation characters (baseline → candidate) |
|---|---:|---:|---:|
| Rules | 52.78% / 100% / 31 | 52.78% / 100% / 30 | 599 → 570 |
| Hybrid | 66.67% / 92.31% / 20 | 66.67% / 88.89% / 18 | 471 → 455 |

The hybrid candidate detected 24 of 36 sensitive cases, missed 12 and flagged three clean cases, including one new clean false positive relative to its same-policy baseline. Of 57 annotated occurrences, it fully covered 35, partially covered four and left 18 absent. Personal-field recall was 19/22 and credential recall was 1/12. The paired hybrid release and complete-span gates both failed. The 72-case corpus was therefore disclosed for subsequent implementation work and preserved as [regression v7](../examples/protection/quality-regression-v7.json) with its original sixth-round rules report. These improvements on exposed data do not establish accuracy on another independent cohort.

第六轮在公开的 128 项 v6 回归集上获得混合召回率 100%、精确率 98.46% 和零完整标注值泄漏。跨度检查仍发现 1 项部分覆盖（83/84 项完整覆盖），有 7 个标注字符未覆盖。但全新的独立合成集仅有 66.67% 混合召回率，精确率从同一数据集基线的 92.31% 降至 88.89%，仍有 18 项字面值泄漏及 455 个未覆盖的放行字符。凭据类仅识别 1/12 项，新增 1 项正常样本误报。保留所有失败结果，门禁继续失败。该独立集现转为 v7 回归集。

## Workbench 1.5 development, round seven

The seventh-round candidate addressed the disclosed regression by recognizing nearby natural-language credential assignments and private-address relationships, and by requiring stronger personal context or identifying details for ambiguous model street-address candidates. The model and backend pins remained unchanged. On regression v7 the hybrid detector correctly classified all 72 cases, up from 55/72 exact-category matches, and reduced exact literal disclosures from 18 to zero. The character diagnostic still found four partial annotations and 37 uncovered released characters. Rules-only recall increased to 88.89%, with 12 literal disclosures. The 12 credential cases in v7 had their annotated credentials detected. Earlier v2–v6 paired results were maintained. The rule-only v5–v7 paired and span gates and the v6–v7 hybrid span checks still fail.

The candidate was frozen before evaluating a second newly sealed cohort of 60 fictional cases across 15 locales, with 30 sensitive and 30 clean cases and 47 literal annotations. The independent author had no access to the candidate or sixth-round case outcomes and did not run either detector. The labels have no external human review. Results below use the same pinned policy for each baseline and candidate pair.

| Mode | Round six baseline recall / precision / leaks | Round seven recall / precision / leaks | Uncovered released annotation characters (baseline → candidate) |
|---|---:|---:|---:|
| Rules | 46.67% / 100% / 28 | 46.67% / 100% / 28 | 549 → 549 |
| Hybrid | 63.33% / 90.48% / 16 | 63.33% / 95.00% / 16 | 417 → 417 |

The hybrid candidate had 19 true positives, 11 false negatives and one clean false positive. Total clean false positives fell from two to one, while the new false positive on a different case violates the paired no-new-false-positive requirement. The case-level recall threshold and the exact-literal and complete-span gates also failed. Of 47 annotations, 27 were fully covered, four partially covered and 16 absent. Hybrid credential recall was 0/10, government identity recall 3/6, personal-field recall 13/15 and email, telephone and payment-card recall 5/5, 4/4 and 2/2, respectively. Both independent rounds show that stronger regression scores and extra contextual rules have not yet delivered adequate generalization to new credential formulations.

All previous and new reports remain retained. Round seven evidence is in `dist/flywheel/round7-dev/`, including `candidate-freeze.json`, `cycle-summary.json`, `regressions-summary.json`, `independent-holdout-seal.json` and the registry backup. The independent corpus is sealed under SHA-256 `d4192f92f9f58bef70036b7e834df156974e10b0c6234055e121ef7c41f58409` and remains separate from the published regressions.

第七轮对第六轮已曝光的 v7 回归集完善了自然语言凭据赋值、私人住址检测和公共地点误报判定。混合召回、精确率均达 100%，字面值泄漏为零；完整跨度检查仍发现 4 项部分覆盖、37 个未覆盖的放行字符。规则召回率为 88.89%，仍有 12 项字面值泄漏。既有 v2–v6 回归水平保持不变。随后在 15 种语言、60 项全新独立合成样本上，混合召回率为 63.33%、精确率为 95.00%，较同一数据基线减少一个总体误报，但另有一个新增误报。仍有 11 个敏感案例漏判、16 项字面值泄漏、417 个未覆盖的标注字符；凭据类 0/10、政府身份信息 3/6、个人信息 13/15。配对和完整跨度门禁均未通过，需进一步评估不同语义模型及新的上下文识别方法。

### Model integrity correction

The round-seven remote Windows installed-wheel test exposed that a same-size modification can have an unchanged file signature. Explicit model verification now hashes the complete bundle again. The runtime backend pin changed, while the checkpoint and content detector bytes remained identical. Four hybrid corpora (192, 128, 72 and 60 cases) were re-frozen on a copy of the registry using the new pin. Every case outcome, category result and literal disclosure count matched its original evaluation, and the reports replayed. A separate replay of the latest 60-case corpus also matched every span count, including 417 uncovered characters. This checks outcome equivalence across different policies; the original same-policy paired assessments remain archived and the release gate remains failed.

远端 Windows 安装版测试发现同尺寸文件快速修改后可能具有相同文件签名。本轮补丁让显式模型验证重新核对全部资产字节。新后端指纹对应四个混合快照重新评测、复验匹配，所有案例判定、类别、泄漏计数和最新 60 项独立集的跨度数据均与修复前一致。历史报告仍使用原策略及模型后端归档。该修复不改变识别结果或发布结论。

## Round eight model comparison

The new workspace uses a separately authored development set and an independently sealed holdout. The development set contains 96 fictional cases (48 sensitive and 48 clean) in 16 locales and 81 exact annotations. The previous released-content detector and pinned Horizon hybrid backend were evaluated before the experimental model comparison. Across the archived and new registries, duplicate screening found zero normalized matches for this corpus. The original case and span reports were replayed.

| Existing detector | Strict recall | Precision | Literal leaks | Released uncovered characters |
|---|---:|---:|---:|---:|
| Rules | 41.67% | 100% | 52 | 937 |
| Pinned Horizon hybrid | 66.67% | 100% | 29 | 689 |

Both fail the existing release criteria. Hybrid credential recall remains 1/16 and government identity recall 7/16 on these development fixtures. The next experimental comparison evaluates new model candidates using the same labels and disclosure metrics, without adding corpus-specific production rules. Separate policy or model configurations cannot substitute for the same-policy paired release gate.

第八轮先用 96 项独立创作的开发样本建立旧检测器基线。规则模式召回 41.67%、精确率 100%、字面值泄漏 52 项；固定 Horizon 混合模式召回 66.67%、精确率 100%、字面值泄漏 29 项，放行文本仍有 689 个标注字符未覆盖。混合凭据类别召回 1/16，政府身份信息 7/16。两种配置均未通过门禁。本轮使用同一标注比较其他语义模型，独立留出集在候选冻结前保持封存。
