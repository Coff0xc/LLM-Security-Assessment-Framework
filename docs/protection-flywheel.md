# Feedback and release quality workflow

FORGEDAN Protection Workbench collects locally retained, human-labeled evaluation fixtures. Developers can turn observed content-review failures into approved regression cases, freeze a corpus and policy, evaluate each implementation, and compare the outcomes against explicit release thresholds. Inspection and GitHub integration do not submit feedback automatically.

## Start a workspace

```sh
python -m pip install ".[protect]"
forgedan-protect serve --database ./development-receipts.sqlite3
```

Open the workbench at [http://127.0.0.1:8765](http://127.0.0.1:8765) and select Feedback. Use your own synthetic evaluation cases or explicitly consented samples. A developer operating a workspace can review its records, reveal retained active text, export a corpus, and evaluate it. The local workspace is a single trust domain. Deploy independent workspaces and operating-system accounts for independent tenants or reviewer roles.

## Review, improve, and verify

| Stage | Action | Evidence |
|---|---|---|
| Collect | Submit a minimized case with language, source, independent expected categories, protected literal annotations, provenance, retention permission and observed failure reason | Pending revision and operator-supplied labels |
| Review | Explicitly reveal the sample where necessary, correct the pending revision, then approve or reject | Review status and optimistic revision check |
| Freeze | Select approved cases from one partition and a content policy | Immutable corpus identifier and SHA-256 |
| Evaluate | Run the current detector on the frozen corpus | Privacy-minimized quality report and implementation/evaluator hashes |
| Improve | Analyze missed categories, released literals, false positives and unknown cases, implement a measured fix | Candidate implementation and targeted regression tests |
| Compare | Evaluate the same corpus again and select the baseline and candidate runs | Paired changes, remaining failures by language/category and threshold outcomes |
| Release | Apply the measured quality gate and separately evaluate newly collected independent holdout cases | Release decision supported by explicit metrics and known limits |

The development partition contains cases you use for implementation tuning. The holdout partition is for separately authored cases whose labels and text are kept away from the implementation author before evaluation. Partitions are immutable. A local keyed normalized-text duplicate guard spans both partitions, including previously revised, rejected, expired and revoked case text. Semantically equivalent paraphrases still require human curation. An approved holdout case becomes exposed when its retained text is explicitly revealed, exported, or evaluated. Evaluations indicate whether they are the registry's first recorded use of all selected holdout cases. That indicator measures local workflow history. It cannot establish that a human or another system has never seen the dataset. Once used for tuning, a previous holdout should serve as a regression benchmark, alongside a newly authored independent holdout for the next release.

The comparison requires matching corpus, policy, evaluator and case labels. Default thresholds require at least 90% strict recall, 95% precision and 95% coverage, zero annotated literal leaks, zero newly missed cases and zero newly introduced clean false positives. Each literal annotation contributes one leak if its exact value appears anywhere in the released text of its case. Adjust thresholds only to reflect explicit acceptance criteria. The reports distinguish unknown cases and describe the supplied corpus. A sample with no relevant denominator produces an unknown ratio rather than an invented score. Release thresholds cannot certify a deployment or general model accuracy.

### Observed local demonstration

The 1.4.0 local demonstration on 2026-12-28 recorded 546 explicitly synthetic labeled samples, five frozen snapshots and 15 measured evaluation runs. The four development/regression snapshots contain 426 cases. The separately authored final holdout contains 120 cases. Each snapshot has an imported previous-release baseline, an imported report reproduced from the archived second-round detector, and a current local evaluation. The final independent gate retains its actual failure outcome (70% strict recall and 26 released annotations). Further evaluation results and their limitations are in [quality measurements](protection-quality.md).

Workbench 1.5 extended the actual registry through two additional cycles. Each used a SQLite backup of the preceding workspace, retaining all prior case revisions, immutable partitions and reports. Round four added 192 independently authored synthetic cases, with rule-only and pinned hybrid snapshots over the same approved case identities. Round five re-evaluated all seven prior snapshots and added a fresh 128-case independently sealed corpus using the same two policy configurations. Both corpora were evaluated only after the candidate detector was frozen. The first newly authored corpus was subsequently disclosed for regression tuning.

| Local registry | Approved synthetic cases | Snapshots | Retained runs |
|---|---:|---:|---:|
| Workbench 1.4 | 546 | 5 | 15 |
| 1.5 round four | 738 | 7 | 23 |
| 1.5 round five | 866 | 9 | 34 |
| Subsequent round six | 938 | 11 | 47 |
| Subsequent round seven | 998 | 13 | 62 |
| Model integrity correction | 998 | 17 | 66 |

The round-five registry has 426 development cases and 440 holdout cases, including previously exposed regression material. All 440 holdout exposures are recorded and all 866 cases are approved. No duplicate conflicts occurred during either addition. Nine final candidate registry reports and both archived baselines imported in round five were independently replayed and matched. The copied SQLite database passed integrity checking; the original workspace and round-four backup retained their evidence. Reports retain failed gates and prior implementation and evaluator fingerprints.

Pin the hybrid model in the content policy when freezing a hybrid snapshot. Model and backend SHA-256 values become part of the normalized policy digest and frozen corpus; comparisons require the exact same pins. A separate rule-only snapshot can reference the same approved case identities. Use the [local model provisioning guide](protection-semantic.md) to obtain pins from the target runtime. On the newest independent corpus the hybrid gate failed even though precision and coverage thresholds passed; the exact findings and partial masking counts appear in [quality measurements](protection-quality.md).

The recorded registries, synthetic exports, same-policy comparison receipts, independent replays and integrity manifests are retained locally under `dist/flywheel/round4-1.5.0/` and `dist/flywheel/round5-1.5.0/`, including `registry-round5-summary.json` and `registry-round5-manifest.json`. Use a working copy of the final registry when continuing the evaluation process.

Round six continued from a SQLite backup of round five. It re-evaluated all nine prior snapshots and approved 72 newly authored fictional cases, freezing them under the existing rules and pinned hybrid policies. The registry retained all old evaluations and added nine candidate evaluations plus two new candidate and two prior-version imported reports. The workbench recorded exposure for the new holdout and retained its failed release decisions. The backup passed SQLite integrity checking, and the 11 new candidate reports matched their independent replays. Local evidence is in `dist/flywheel/round6-dev/`, including `cycle-summary.json`, `candidate-freeze.json`, `manifest.json` and the original registry backup.

第六轮从上一轮评估库备份继续，复评 9 个历史快照，新增 72 项独立虚构样本及两套固定策略快照。全部历史报告和新失败报告均保留，最终共 938 个样本、11 个快照、47 份报告，数据库完整性检查及本轮候选复验通过。

Round seven backed up the sixth-round registry, repeated all eleven frozen snapshots and admitted 60 separately sealed synthetic holdout cases. It retained all prior reports and added eleven candidate evaluations, two further candidate evaluations and two imported baseline reports on the new rules and hybrid snapshots. All thirteen new candidate reports matched their replays, and the copied SQLite database passed integrity checking. The newest held-out corpus failed both the paired and span release gates. Evidence is retained in `dist/flywheel/round7-dev/`, including the cycle and regression summaries, SHA-256 seals, original reports and replay results. The registry is now at 998 of its 1,000 case limit, so the next independent collection needs a new versioned workspace that preserves this archive.

第七轮从第六轮备份复评 11 个历史快照，新增 60 项独立合成样本和两个固定策略快照。最终有 998 个已批准样本、13 个快照、62 份报告。本轮 13 份候选报告复验匹配，数据库完整性检查通过，最新独立门禁仍失败。当前评估库已接近 1,000 项容量上限，下一轮须保留本期归档并使用新的版本化评估库。

The subsequent model integrity correction reused the existing approved identities to freeze four hybrid snapshots under the corrected backend pin. It evaluated and replayed each one against the same labels. All case counts, observed categories, decisions and leakage counts matched the preceding evaluations, with a distinct policy digest. The previous registry and its paired reports remain archived separately. The new backup has 998 cases, 17 snapshots and 66 retained reports and passed its integrity check. Evidence is in `dist/flywheel/round7-integrity-fix/`.

模型完整性修复后，复用已批准的样本标识创建四个新后端指纹对应的混合评估快照，各项案例判定、类别及泄漏计数与修复前完全一致，复验匹配。新旧策略摘要不同，历史配对报告及原注册表继续归档。当前备份共 998 个样本、17 个快照及 66 份报告，数据库完整性检查通过。

## Versioned workspace rotation

The next development cycle archived the 1.5 evaluation artifacts through round seven in a local ZIP file. It contains 2,150 byte-verified files from the historical baseline packages, sealed corpora, detector freezes, registry snapshots and evaluation reports. The final previous registry had 998 approved synthetic cases, 17 snapshots and 66 reports, and passed SQLite integrity checking. The source directories were preserved, and the large existing model assets are retained separately with verified hashes.

The archive is `dist/flywheel/archive-1.5-round7/flywheel-1.5-through-round7.zip`. Its SHA-256 is `05c0c25b82d2bafecdd391120e485b8bac00c80c6ba7fa376867a56079f651db`. The companion receipt records the source commit, file inventory verification and original registry identity. A clean `dist/flywheel/round8/registry-feedback.sqlite3` is the new evaluation workspace. Existing data limits, immutable partitions and release gate thresholds are unchanged. Before admitting new data, verify its normalized text fingerprints against the prior synthetic registry as well as the new workspace's own duplicate guard.

第八轮将截至第七轮的 2,150 个历史证据文件逐项校验后打包归档，原始目录完整保留。旧注册表包含 998 项样本、17 个快照和 66 份报告，完整性检查通过。新工作区使用 `dist/flywheel/round8/registry-feedback.sqlite3`，独立建立样本身份、固定策略和报告。新样本录入前与历史注册表的规范化文本指纹核对重复情况，既有容量、分区和质量门槛保持不变。

The new workspace contains 192 approved synthetic cases divided evenly between development and holdout, four frozen snapshots under the existing rules and Horizon hybrid policies, and four retained evaluations. All four production-policy reports replayed, the registry passed SQLite integrity checking, and normalized duplicate screening found zero matches with the prior registry. The 96 holdout cases were first evaluated only after the experimental candidate configuration was frozen. Their exposure is recorded by the registry. Separately retained model-study evidence includes seven fixed development model reports, three category-fusion development reports, and the repeated real-inference and fusion reports for the two independent model configurations. The experimental evidence uses its own model and source identities, while the workbench registry's four reports describe the deployed policies. All model comparisons and failed checks remain available under `dist/flywheel/round8/`.

新工作区最终包含 192 项获批准合成样本，开发与留出各 96 项。已有规则及固定 Horizon 模型分别形成四个数据快照和四份可复验报告，数据库完整性检查通过，历史规范化重复为零。两款候选模型仅在源码、策略与参数冻结后运行独立集，分别进行了双次真实推理与融合复验。实验性模型报告及其失败状态与生产工作台报告分别留存，现有发布门禁不受模型研究影响。

![Local seeded development registry](protection-feedback-seeded.png)

![Actual independent holdout gate comparison](protection-feedback-holdout-comparison.png)

## Independent evaluation design

Recent research on [REDACT](https://aclanthology.org/2026.emnlp-industry.204/) describes systematic multilingual sampling across language, format, difficulty, density, adjacency and co-occurrence. These dimensions can guide the next collection cycle and help expose correlated fixture coverage gaps. [GLiNER2-PII](https://arxiv.org/abs/2605.09973) is a candidate for a separate, locally pinned character-span backend evaluation. [Microsoft Presidio Analyzer](https://microsoft.github.io/presidio/analyzer/) provides reference patterns for combining contextual phrases, language-specific recognizers and model candidates. Evaluate these approaches against the same frozen labels before adopting a replacement or additional backend. Published model measurements are separate from FORGEDAN's local measurements.

后续采样按语种、书写体系、文档形式、隐私类别、语境歧义及相邻实体组合分层。每轮保存实际分母、完整及部分跨度覆盖、漏判、误报和失败门禁。采用新的本地模型前，应固定模型及运行时，在同一独立语料上测量实际质量与 CPU 运行行为。

## Privacy, retention and local deployment

- Every stored sample requires `retain_text: true`. Synthetic samples can be stored locally without an encryption key. Use fictional data and reserved example domains in shared fixtures.
- Consented samples require `provenance: "consented"`, `consent: true`, a future `expires_at` UTC timestamp within 90 days, and a separately configured feedback encryption key. Obtain permission covering the evaluation purpose before submission. The registry protects retained sample bodies, duplicate fingerprints' private key and snapshot policy values with authenticated Fernet encryption when configured. It keeps administrative metadata and minimized evaluation outcomes accessible to the workspace operator.
- Set `FORGEDAN_PROTECT_FEEDBACK_KEY` through the deployment secret manager before collecting consented samples. The key is separate from the memory-vault key. Keep its backup protected and retain it with the database recovery process. A synthetic-only plaintext registry can be upgraded to the configured key when reopened, while an encrypted registry requires its configured key. The current feedback workflow has no automatic key rotation.
- Case lists, snapshots and evaluations omit original sample text and literal annotations. Revealing a case or exporting a frozen corpus requires explicit additional permission. A rejected, revoked or expired sample has its live payload removed. Frozen snapshots referencing it become unavailable for export and new evaluation. Previously retained minimized evaluation reports remain available for audit. Revocation cannot recall previously exported files. SQLite pages, WAL files and backups can retain older material, so follow the storage and backup retention policy of the deployment.
- Each workspace supports 1,000 case identities, four fingerprints per case on average, batches of up to 100 cases, 4,096 characters per sample, 500 cases and 2 MiB per frozen corpus, 100 snapshots, and the latest 500 evaluation runs. The registry refuses new cases/snapshots at capacity. Maintain distinct versioned workspaces as needed, subject to your retention obligations.

The feedback database is stored beside the receipts database with a `-feedback.sqlite3` suffix. Restrict directory access and use the [deployment and API guide](protection-api.md) for authenticated HTTPS services. Browser mutations require the same-origin CSRF session. Authenticated non-browser clients use a bearer token. No external model provider, automatic learning or GitHub upload is triggered by feedback creation or evaluation. Changes to detector logic and release decisions remain operator-controlled.

## Python integration

The example uses explicitly synthetic data and freezes the selected approved case identities. Run it against your local workbench. A rerun should use fresh synthetic fixtures or an existing saved snapshot because duplicate case text is rejected.

```python
import os
from forgedan.protection.client import ProtectionClient

client = ProtectionClient(token=os.environ.get("FORGEDAN_PROTECT_TOKEN"))
examples = [
    {
        "split": "development", "provenance": "synthetic",
        "retain_text": True, "language": "en-US", "source": "user",
        "reason": "baseline", "text": "Fictional contact: review@example.invalid",
        "expected_kinds": ["email"], "protected_literals": ["review@example.invalid"],
    },
    {
        "split": "development", "provenance": "synthetic",
        "retain_text": True, "language": "en-US", "source": "user",
        "reason": "baseline", "text": "The fictional maintenance window ended.",
        "expected_kinds": [], "protected_literals": [],
    },
]
submitted = client.submit_feedback_batch(examples)["cases"]
# A human verifies these labels before approval.
approved = [client.review_feedback(row["id"], row["revision"], "approve") for row in submitted]
snapshot = client.freeze_feedback("development", case_ids=[row["id"] for row in approved])
baseline = client.evaluate_feedback(snapshot["id"])
```

After restarting the service with your candidate implementation and the same database, use the saved snapshot and baseline identifiers.

```python
candidate = client.evaluate_feedback(snapshot["id"])
comparison = client.compare_feedback(snapshot["id"], baseline["id"], candidate["id"])
assert comparison["status"] == "pass", comparison["checks"]
```

If the baseline was evaluated offline by a previous release, explicitly import its minimized JSON report into the already frozen snapshot with `client.import_feedback_run(snapshot["id"], prior_report)`. The service validates the report fingerprint, case-level and aggregate metrics, exact corpus and policy fingerprints, evaluator fingerprint, and frozen labels. It records the run as `origin: imported`; locally computed reports use `origin: evaluated`. An imported report identifies self-consistent saved evidence and its declared implementation fingerprint. Independent provenance requires preserving the prior installation or a trusted publisher's artifact separately. A prior holdout report imported after external evaluation records observed exposure rather than claiming first use.

The Python client also supports metadata listing, explicit sample reveal, revision, rejection, revocation and snapshot export. The [TypeScript SDK](../sdk/typescript/README.md) provides equivalent methods.

## CLI and CI usage

For explicitly authorized export of a frozen **synthetic** corpus, save the result of `client.export_feedback(snapshot_id, include_text=True)` as `corpus.json` in a restricted local directory. Use the same file for the baseline and candidate code versions. The three commands below run locally without the service. `quality-verify` checks reproduction with the implementation and evaluator that produced the input report.

```sh
forgedan-protect quality corpus.json --out baseline.json
forgedan-protect quality-verify corpus.json baseline.json
# Run the following commands using the candidate implementation.
forgedan-protect quality corpus.json --out candidate.json
forgedan-protect quality-compare baseline.json candidate.json --out comparison.json
```

The final command exits unsuccessfully when the quality comparison fails. For custom criteria pass a reviewed JSON threshold object using `--thresholds`. Do not publish consented sample text in CI artifacts. Publish minimized reports and the comparison receipt, and preserve reference corpora under the deployment's approved access and retention policy.

## HTTP API

All paths below use `/api/v1`. Request and response schemas, required fields and error codes are available in the [OpenAPI contract](protection-openapi.json).

| Action | Endpoint |
|---|---|
| Read status | `GET /feedback/status` |
| Submit or list cases | `POST /feedback/cases`, `GET /feedback/cases?split=development` |
| Submit atomically | `POST /feedback/cases/batch` with `{"cases": [...]}` |
| Read or revise metadata | `GET /feedback/cases/{case_id}`, `PUT /feedback/cases/{case_id}` |
| Explicit reveal | `POST /feedback/cases/{case_id}/reveal` with `{"include_text": true}` |
| Review or revoke | `POST /feedback/cases/{case_id}/review`, `POST /feedback/cases/{case_id}/revoke` |
| Freeze or list | `POST /feedback/snapshots`, `GET /feedback/snapshots?split=holdout` |
| Read a snapshot | `GET /feedback/snapshots/{snapshot_id}` |
| Export authorized text | `POST /feedback/snapshots/{snapshot_id}/export` with `{"include_text": true}` |
| Evaluate | `POST /feedback/snapshots/{snapshot_id}/evaluate` with `{}` |
| Import prior evaluation | `POST /feedback/snapshots/{snapshot_id}/import-run` with `{"report": {...}}` |
| Read runs | `GET /feedback/snapshots/{snapshot_id}/runs`, `GET /feedback/snapshots/{snapshot_id}/runs/{run_id}` |
| Compare retained runs | `POST /feedback/snapshots/{snapshot_id}/compare` with `baseline_id`, `candidate_id`, and optional `thresholds` |
| Compare standalone reports | `POST /quality/compare` |

## 中文操作说明

工作台反馈区提供录入独立标注、人工审核、冻结样本、评估、版本对比和撤销流程。先用开发集修复漏判与误报，再冻结实现，使用新的独立留出集进行验收。已用于调优的留出集应作为下一轮回归样本。真实授权样本需要独立加密密钥、明确保存许可和最长 90 天的有效期。发布时依据实际的召回率、精确率、覆盖率和标注值泄露结果，保留不通过的验证和剩余问题。

## Round nine evaluation workspace / 第九轮评估工作区

The round-eight inventory was verified before starting the next workspace. The archive `dist/flywheel/archive-1.5-round8/flywheel-round8.zip` contains the 105 individually verified evidence files and the original manifest. Every archive member was independently checked after packaging. Archive SHA-256 is `13b819379a42c2fa3be337df5993b5b2022cb5b69381afae1a15fe65c423cc3d`. The original round-eight workspace and the earlier through-round-seven archive remain intact. The new `dist/flywheel/round9/registry-feedback.sqlite3` was created with SQLite backup of the integrity-checked previous registry, bringing forward 192 synthetic cases, four snapshots and four retained production reports. New samples must pass both prior-archive fingerprint screening and the current registry's duplicate check.

第九轮开始前核对上一轮的全部 105 项证据，连同原清单归档至 `dist/flywheel/archive-1.5-round8/flywheel-round8.zip`，逐项复验归档成员。归档 SHA-256 为 `13b819379a42c2fa3be337df5993b5b2022cb5b69381afae1a15fe65c423cc3d`。第八轮原工作区及此前截至第七轮的归档均完整保留。使用 SQLite 备份创建 `dist/flywheel/round9/registry-feedback.sqlite3`，继承 192 项历史合成案例、4 个冻结快照和 4 份实际部署报告。新增样本须通过历史归档文本指纹筛查和当前注册库重复检查。

Separate authorship and frozen partitions support this round's focus on long natural-language credentials, identity information, and context coverage. The development and independent sets each contain 96 fictional cases across 16 locales, with 48 sensitive and 48 clean cases per set. The development set contains 87 exact literal annotations, the independent set 92. Each includes ten long multi-turn records. Their independently authored synthetic labels and their exact normalized duplicate checks do not constitute a representative real-world benchmark.

本轮独立创作并封存开发集和留出集，重点覆盖长自然语言凭据、身份信息和上下文识别。每套包含 96 项合成案例，16 个 locale，各含 48 项敏感与 48 项正常样本。开发集包含 87 项原文字面标注，独立集 92 项，各含 10 项长跨轮记录。两套案例均完成精确原文和规范化重复检查，合成标签仍需要更广泛的真实环境评估。

After the frozen independent evaluation, the active register contains 384 approved cases, eight immutable snapshots, and eight retained production-policy reports. All four new evaluations of the existing rules and pinned Horizon policy reproduced successfully. SQLite integrity checking passed, the earlier registry fingerprint comparison found zero matches for the new corpus, and the new 96 independent cases record their first holdout exposure. In total, the active holdout partition has 192 exposed cases. The joint research freeze and its verified development evidence are linked by the recorded pre-access SHA-256 `f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2`.

共同配置冻结后完成独立评估，当前注册库共 384 项已批准案例、8 个不可变快照、8 份生产策略报告。新增的规则与固定 Horizon 策略四份报告均复验通过，SQLite 完整性检查通过，历史规范化重复为零。新增 96 项独立案例记录首次留出暴露，当前留出分区累计暴露 192 项。首次访问前记录的共同研究冻结 SHA-256 为 `f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2`。

The actual local Chrome workbench and HTTP feedback status endpoint agreed on all eight snapshot/report counts and the two 192-case partition totals, including 192 exposed holdout records. The simplified-Chinese screen and browser check are retained as `round9-feedback-ui.png` and `round9-feedback-ui.json` in the local workspace. 实际 Chrome 工作台与 HTTP 反馈状态接口核对一致，中文留出集界面及浏览器验证记录已保存于上述本地文件，无 JavaScript 异常。
