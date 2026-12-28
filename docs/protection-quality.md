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

### Development model and fusion experiments

Two official Apache-2.0 checkpoints were downloaded locally, pinned to immutable revisions with their published weight digests, verified before and after CPU inference, and evaluated using the existing workbench redaction and character-coverage measurements. The checkpoints are [GLiNER2-PII](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi) and [GLiNER2-Guardrails-PII-Multi](https://huggingface.co/fastino/GLiNER2-Guardrails-PII-Multi). The second experiment uses its PII extraction path. Both assets have a local model file of approximately 1.23 GB. Configuration and reproducibility details are in the [research guide](../research/protection/GLINER2.md).

The production content collector was unchanged during these experiments. The fixed development grid compared the vendor whitespace splitter and a general script-aware splitter, with a raw confidence floor of 0.5 and personal-field floors of 0.5, 0.75 and 0.85. The model-only and raw-model-plus-rules variants used the same cached model inference for each configuration. For the category-level fusion, the actual pinned Horizon collector supplied original offsets, and only GLiNER2 credential and government-identity candidates were added. The captured Horizon offsets first reproduced all of the original case outcomes and span counts. No corpus-specific recognition rule was introduced.

| Development configuration | Strict recall | Precision | Literal leaks | Uncovered released characters | Secret recall | Government ID recall |
|---|---:|---:|---:|---:|---:|---:|
| Horizon hybrid | 66.67% | 100% | 29 | 689 | 1/16 | 7/16 |
| GLiNER2-PII, raw model, whitespace .50 | 79.17% | 65.52% | 20 | 586 | 5/16 | 14/16 |
| GLiNER2-PII + rules, whitespace .50 | 83.33% | 66.67% | 16 | 459 | 6/16 | 14/16 |
| GLiNER2-PII + rules, script-aware .50 | 85.42% | 67.21% | 15 | 463 | 6/16 | 13/16 |
| GLiNER2-PII + rules, whitespace personal .85 | 81.25% | 76.47% | 18 | 487 | 6/16 | 14/16 |
| Guardrails-PII + rules, whitespace .50 | 85.42% | 68.33% | 17 | 467 | 5/16 | 15/16 |
| Horizon + GLiNER2-PII credential/identity fusion | 79.17% | 97.44% | 15 | 485 | 6/16 | 16/16 |
| Horizon + Guardrails-PII credential/identity fusion | 77.08% | 92.50% | 16 | 483 | 5/16 | 16/16 |

Every configuration still fails the existing absolute release criteria. The first category-level fusion improves development precision substantially relative to the raw candidates, while its new clean false positive, credential gaps and residual spans require further validation. The independent configuration freeze selects GLiNER2-PII whitespace with personal confidence 0.85 and Guardrails-PII whitespace with its default floor, both with the same category-level fusion. The choice was fixed using only development observations. This evaluates model generalization rather than introducing another set of contextual text rules.

On this development set the documented GLiNER2 training-language subgroup has six locales with 18 sensitive cases; the other ten locales have 30 sensitive cases. The raw PII-plus-rules default recognized 18/18 and 22/30 cases respectively, with ten clean false positives in each subgroup. These are descriptive sample results, and the model card documents seven training languages. In the fixed grid, PII median raw inference was about 242 ms for whitespace or 235 ms for script-aware splitting; Guardrails measured about 202 ms. CPU cold loading was roughly 92–116 seconds under substantial local memory pressure. These timings are small local observations, and the offline category fusion has no measured end-to-end service latency.

中文总结。两套官方模型均完成真实离线 CPU 推理和资产校验。个人信息置信阈值提升可减少部分误报，但原始模型并集合并仍未满足 95% 精确率门槛。限定类别融合仅额外引入新模型的凭据、政府身份候选，同一开发集上使 Horizon 的政府身份类别识别由 7/16 增至 16/16，凭据由 1/16 增至 6/16，整体召回率和精确率分别为 79.17% 和 97.44%，字面值泄漏由 29 降至 15，未覆盖放行字符由 689 降至 485。由于仍有漏判和泄漏，继续保留完整发布失败结果。

### Frozen independent model evaluation

All candidate source files, parameters and development outcome identities were frozen before the first access to a second fictional cohort of 96 previously unseen cases in 16 locales (48 sensitive, 48 clean, 87 literal annotations). The author was independent of implementation work and did not execute the detector. Basic normalized text screening found zero matches against the previous registry or new development partition. The labels are agent-authored and have no external human review. The sealed source SHA-256 is `c883dd7b3b8749b816bb0fa71c288707bb82d7f6e86ab75c0c4e4019e04655b7`; the pre-evaluation candidate freeze SHA-256 is `edb345cd1e7c87205e700cbe4be30fd4d851c375a4c5a03cc503704ab6b65514`.

Two complete CPU passes were executed for each frozen GLiNER2 configuration, clearing prediction and error caches between passes. Both model outcome digests matched exactly across the actual repeated inference, covering 96 cases per pass. The corresponding category fusion outcomes also replayed exactly. The deployed rules and Horizon reports independently reproduced on the registered snapshots and the original labeled source. The comparisons below are all from the same independent labels under distinct evaluated configurations.

| Independent configuration | Strict recall | Precision | Literal leaks | Uncovered released characters | Secret recall | Government ID recall |
|---|---:|---:|---:|---:|---:|---:|
| Existing rules | 43.75% | 100% | 58 | 1,271 | 0/16 | 0/16 |
| Existing Horizon hybrid | 64.58% | 96.88% | 34 | 966 | 0/16 | 3/16 |
| GLiNER2-PII, calibrated candidate | 79.17% | 88.37% | 26 | 852 | 4/16 | 8/16 |
| GLiNER2-PII, calibrated candidate + rules | 79.17% | 88.37% | 26 | 812 | 4/16 | 8/16 |
| **Horizon + GLiNER2-PII credential/identity fusion** | **72.92%** | **97.22%** | **24** | **802** | **4/16** | **9/16** |
| Guardrails-PII, default candidate | 77.08% | 74.00% | 26 | 831 | 5/16 | 4/16 |
| Guardrails-PII, default candidate + rules | 77.08% | 74.00% | 26 | 778 | 5/16 | 4/16 |
| Horizon + Guardrails-PII credential/identity fusion | 75.00% | 94.74% | 25 | 809 | 5/16 | 6/16 |

Coverage was 100% for every configuration. All absolute release checks failed. The PII category fusion recovered four previously missed sensitive cases and introduced zero new clean false positives on this cohort. It retained the single clean case flagged by Horizon. It fully covered 52 of 87 annotations, partially covered 11, and left 24 absent. Precision reached the existing 95% threshold, while strict recall, exact disclosures and complete source-character masking failed. The Guardrails fusion recovered five sensitive cases and introduced one new clean false positive; its precision also fell short. These are descriptive cross-model differences. The research configurations cannot be used as same-policy production release approvals.

For the PII category fusion, strict case recall was 13/18 in the six represented documented training-language locales and 22/30 in the other ten locales; precision was 100% and 95.65%, respectively. This result does not establish accuracy across any language population. Long credential phrases and residential addresses remain especially difficult given model input segmentation and the fixed eight-word span architecture. The frozen independent passes measured median raw model inference of approximately 208 ms for PII and 186 ms for Guardrails; cold loads were 15.27 and 13.14 seconds in those runs, respectively. These measurements differ from the resource-constrained development runs and describe local model inference only.

The original per-case outcomes, model assets' verified manifests, repeated inference receipts, model source freeze, complete-character reports and aggregate comparisons are retained in `dist/flywheel/round8/`. The production detector remains on the existing pinned configuration while the separate GLiNER2 experiments fail release requirements. The [published development corpus](../examples/protection/quality-model-development-v8.json) supports reproducing the configuration experiments, and its original rules baseline is included alongside it. The final independent corpus and per-case reports remain in the local study archive. The [minimized public summary](../research/protection/results/round8-model-summary.json) binds aggregate development and independent comparisons, repeated inference receipts and the freeze evidence with canonical SHA-256 `8ca07648b2b1f48e9d39c2e4feb0e0a0b3228d86757aeed0a377d43bea88b86e`.

第八轮在候选源码、阈值和选择依据冻结后，首次评估了 96 项全新的独立合成样本。两款官方模型各重新执行两遍真实推理，每遍 96 项，确定性结果摘要均一致，类别级融合亦复验一致。生产 Horizon 基线召回率 64.58%、精确率 96.88%、字面值泄漏 34 项；采用 GLiNER2-PII 限定凭据及政府身份候选的实验融合后，分别为 72.92%、97.22%、24 项，未覆盖放行字符由 966 降至 802，恢复 4 项敏感样本且未新增正常样本误报。凭据召回从 0/16 增至 4/16，政府身份类别从 3/16 增至 9/16。Guardrails 组合召回率 75.00%，精确率 94.74%，新增 1 项正常样本误报。全部候选仍未通过发布门禁。本轮未修改生产内容检测规则，实验模型及其结果均单独保留。

## Round nine — long-context model study / 第九轮长上下文模型研究

The new development cohort contains 96 independently authored fictional records (16 locales, 48 sensitive and 48 clean, 87 annotated literals). Ten long multi-turn records and 16 credential-labeled cases test whether a model recognizes sensitive values embedded in context. We evaluate the existing pinned Horizon baseline, the fixed GLiNER2-PII checkpoint with overlapping original-offset windows and category-specific confidence floors, and the fixed official 0.6B [PII-Tracer model](https://huggingface.co/perplexity-ai/PII-Tracer/tree/d25c16f2e57e321f6d2527715c01df9112f956f5). PII-Tracer is a bidirectional token classifier with constrained BIOES decoding and up to 4,096 tokens of original context. Its generic `account_number` class covers a variety of financial and identity numbers. The original mapped subset is used for category-level comparison and unmapped raw labels are retained separately. See the [windowed confidence study](../research/protection/CONTEXT_CALIBRATION.md) and [PII-Tracer adapter](../research/protection/PII_TRACER.md).

第九轮开发集由独立作者编制，包含 96 项虚构记录（16 个 locale，敏感与正常各 48 项，87 个标注值），其中 10 项长跨轮记录及 16 项凭据类别案例用于检验上下文中的敏感信息识别。对比固定 Horizon 基线、采用原始偏移重叠窗口和类别置信阈值的固定 GLiNER2-PII，以及官方 0.6B [PII-Tracer 模型](https://huggingface.co/perplexity-ai/PII-Tracer/tree/d25c16f2e57e321f6d2527715c01df9112f956f5)。PII-Tracer 使用双向 token 分类及 BIOES 约束解码，支持最长 4,096 token 的输入；通用 `account_number` 覆盖多种金融及身份号码，研究只融合已明确映射的原生类别，同时保留待映射标签。详见[窗口置信阈值研究](../research/protection/CONTEXT_CALIBRATION.md)及 [PII-Tracer 适配器](../research/protection/PII_TRACER.md)。

On the development cohort, the legacy GLiNER2 model profile could not complete 10 inputs. Focused overlapping whitespace windows completed all 96, and the script-aware profile completed 94. Nineteen predeclared category-confidence comparisons were executed with the existing redaction evaluator. At the selected 0.65 floor for both native target categories, script-aware fusion matched 13/16 government ID cases and 1/16 secret cases, with 66.67% recall, 94.12% precision, 97.92% review coverage and 22 literal leaks. Only one of the 15 long annotations in credential-labeled cases was fully covered, the same as the Horizon baseline. The score floor limits false positives but cannot repair missing model predictions. The three-model complement uses the frozen GLiNER2 government identity candidates and the PII-Tracer native secret candidates. Its selected development profile reached 66.67% recall and 100% precision with 97.92% coverage, 22 literal leaks and 1,033 uncovered released characters. Each development candidate still fails the unchanged release criteria.

开发集上，旧 GLiNER2 配置有 10 项输入无法完整审查；限定标签重叠窗口的空白分词配置覆盖全部 96 项，文字系统感知配置覆盖 94 项。使用既有脱敏评估器完成 19 组固定阈值比较。冻结的文字系统感知、两个目标类别均 0.65 阈值的融合结果为政府身份 13/16、凭据 1/16，召回 66.67%、精确率 94.12%、审查覆盖 97.92%、字面值泄漏 22。凭据类别案例的 15 个长标注仅 1 个完全覆盖，与 Horizon 基线相同。置信阈值可以限制误报，但无法恢复模型完全缺失的预测。三模型互补组合使用冻结的 GLiNER2 政府身份候选和 PII-Tracer 原生凭据候选，选定配置召回 66.67%、精确率 100%、覆盖 97.92%，仍有 22 项字面值泄漏及 1,033 个未覆盖放行字符。开发集各候选均未满足既有发布门槛。

### Round nine frozen independent evaluation / 第九轮冻结独立评测

Before opening the second, independently authored 96-case cohort, the source, checkpoint assets, model settings and development selection were sealed with SHA-256 `f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2`. The unseen cohort contains 48 sensitive and 48 clean cases, covers 16 locales and has 92 exact annotated literals. Its sealed corpus SHA-256 is `3aeafc3ae6f9e044de268de570f6096935a00d38719165a887f67bf758fdc7c5`. Duplicate screening against the archived and copied registries found zero normalized text duplicates. Models use fixed settings without access to the independent labels during selection. The labels are synthetic and lack external human review.

在开启全新独立集前，已冻结源码、模型资产、配置及开发集选择，SHA-256 为 `f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2`。留出集包含 96 条独立创作的合成案例（敏感与正常各 48 条、16 个 locale、92 个标注值），封存 SHA-256 为 `3aeafc3ae6f9e044de268de570f6096935a00d38719165a887f67bf758fdc7c5`。与归档及当前注册库的规范化文本重复筛查结果为零，独立标签未参与候选选择，也尚未经外部人工复核。

| Independent configuration / 独立配置 | Recall / 召回 | Precision / 精确率 | Coverage / 覆盖 | Literal leaks / 泄漏 | Uncovered released characters / 未覆盖字符 | Secret | Government ID |
|---|---:|---:|---:|---:|---:|---:|---:|
| Existing rules | 50.00% | 96.00% | 100% | 57 | 1,966 | 1/16 | 0/16 |
| Existing Horizon hybrid | 68.75% | 94.29% | 100% | 38 | 1,658 | 1/16 | 3/16 |
| PII-Tracer candidate | 70.83% | 94.44% | 100% | 40 | 1,719 | 1/16 | 0/16 |
| PII-Tracer + rules | 72.92% | 92.11% | 100% | 39 | 1,620 | 2/16 | 0/16 |
| Horizon + PII-Tracer secret | 70.83% | 94.44% | 100% | 37 | 1,652 | 2/16 | 3/16 |
| Horizon + PII-Tracer secret, personal_field | 75.00% | 92.31% | 100% | 35 | 1,559 | 2/16 | 3/16 |
| Horizon + GLiNER2 legacy category fusion | 68.75% | 89.19% | 89.58% | 21 | 1,108 | 1/16 | 11/16 |
| Horizon + GLiNER2 focused window category fusion | 72.92% | 87.50% | 97.92% | 26 | 1,469 | 2/16 | 12/16 |
| **Frozen primary: Horizon + GLiNER2 government_id + Tracer secret** | **72.92%** | **94.59%** | **97.92%** | **26** | **1,485** | **2/16** | **12/16** |
| Horizon + GLiNER2 government_id + Tracer secret, personal_field | 77.08% | 92.50% | 97.92% | 24 | 1,392 | 2/16 | 12/16 |

Both official checkpoints produced identical outcome digests across two actual 96-case independent inference passes. The frozen context comparison and three-model comparison were byte-identical when replayed from the repeated captures. The PII-Tracer category fusion's original-offset outcomes, baseline metrics, score buckets and model spans also matched exactly. The older GLiNER2 profile withheld ten records due to incomplete model review. The focused script-aware profile completed 94 independent input reviews. Some differences in the released-character counts arise from withholding. All measured configurations fail the existing absolute release requirements.

The primary frozen three-model configuration recovered two sensitive cases relative to the same Horizon baseline, with zero newly missed sensitive cases and zero newly flagged clean cases. It still missed 12 sensitive cases and held one additional sensitive case. The model recognized 12 of 16 government identity cases and two of 16 secret cases. Across all 92 annotated values it fully covered 61 occurrences, partially covered four and missed 27. Among the 21 annotations of at least 30 characters in the credential-labeled cases, none were fully covered, two were partially covered, and 19 had no covered characters. Released texts still had 1,292 uncovered characters in that subgroup. The primary precision of 94.59% falls below the 95% threshold, strict recall falls below 90%, and the zero-literal-disclosure and complete-release-span conditions remain failed. Those observations identify a need for category-specific and long-span supervision, along with separate typed-span calibration evidence.

两套官方模型在独立集各执行两遍 96 项真实推理，确定性结果摘要分别完全一致。冻结的 GLiNER2 窗口比较及三模型比较使用第二遍结果已逐字节重放；PII-Tracer 类别融合的原始偏移、基线指标、模型分数桶及跨度也逐项一致。旧 GLiNER2 配置有 10 项输入未完整审查而暂停放行；限定标签的文字系统感知窗口完成 94 项审查。放行字符指标亦受到暂停记录的影响。所有实测候选仍未满足既有绝对发布条件。

冻结主候选相对同一 Horizon 基线恢复 2 项敏感案例，没有新增敏感漏判或正常样本误报，但仍有 12 项敏感漏判及 1 项敏感审查未知。政府身份类别识别为 12/16，凭据为 2/16。在 92 项原文标注值中，完整覆盖 61 项、部分覆盖 4 项、完全缺失 27 项。21 个凭据类别中的长标注没有一个完整覆盖，2 个部分覆盖、19 个完全缺失，放行文本仍包含 1,292 个未覆盖长凭据字符。主候选精确率 94.59% 未达到 95%，召回未达到 90%，零字面泄漏和完整放行跨度条件仍然失败。本轮结果为后续逐类别、长跨度语义训练和独立跨度置信校准提供了直接误差证据。

The [published development corpus](../examples/protection/quality-model-development-v9.json) and its [original rules baseline](../examples/protection/quality-model-development-v9-baseline.json) support reproduction of the development evaluations. The [minimized public research summary](../research/protection/results/round9-model-summary.json) includes aggregate language, category, confidence and span metrics, model identities and verified inference receipts, with canonical SHA-256 `9cfd3d0e25332e7e35fb36b42da3d798943564d5226f6866fbc28ee29f715070`. Independent source text and detailed per-case outcomes are retained locally. The production policy remains the pinned Horizon backend, and the original quality thresholds remain in effect.

[公开开发集](../examples/protection/quality-model-development-v9.json)及[原始规则基线](../examples/protection/quality-model-development-v9-baseline.json)可支持开发评测复现。[最小化公开研究摘要](../research/protection/results/round9-model-summary.json)包含汇总语言、类别、置信分数及跨度指标、模型标识和复验凭证，规范化 SHA-256 为 `9cfd3d0e25332e7e35fb36b42da3d798943564d5226f6866fbc28ee29f715070`。独立源文本和逐案例评测材料留存在本地，实际部署继续采用固定 Horizon 配置及原有质量门槛。
