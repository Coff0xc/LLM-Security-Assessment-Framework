# PII-Tracer local research candidate / PII-Tracer 本地研究候选

## Research rationale / 研究依据

The [PII-TRACE research paper](https://arxiv.org/abs/2609.22200) studies recurring PII mentions across conversational turns and languages. The authors release a 0.6B bidirectional token classifier with a constrained BIOES decoder and a 4,096-token context window. In comparison, our earlier GLiNER2 checkpoint limits each entity to eight word-splitter tokens. BIOES predictions can extend across many contiguous tokens. This makes PII-Tracer a candidate for evaluating longer credentials, repeated mentions, and complete spans. Its reported span scores are not calibrated probabilities.

[PII-TRACE 论文](https://arxiv.org/abs/2609.22200) 研究跨对话轮次、跨语言的敏感信息重复出现问题。作者发布了采用 BIOES 约束解码的 0.6B 双向 token 分类器，支持 4,096 token 上下文。此前 GLiNER2 模型的候选实体宽度限制为八个词切分 token。BIOES 可沿连续 token 形成更长实体，因此 PII-Tracer 适合作为长凭据、重复实体和完整跨度识别的研究候选。其原生跨度分数尚未经校准。

An alternative is the [OpenAI Privacy Filter](https://github.com/openai/privacy-filter), which also uses a long-context token classifier with constrained decoding. PII-Tracer was chosen for this CPU study because its 0.6B checkpoint is smaller and its research targets recurring conversational PII directly. The official [model card and repository](https://huggingface.co/perplexity-ai/PII-Tracer/tree/d25c16f2e57e321f6d2527715c01df9112f956f5) provide the checkpoint, tokenizer, architecture and MIT license at a fixed revision.

另一候选是采用长上下文 token 分类和约束解码的 [OpenAI Privacy Filter](https://github.com/openai/privacy-filter)。本轮优先研究较小的 PII-Tracer 0.6B 模型，并关注其跨轮次的识别能力。官方[模型仓库及说明](https://huggingface.co/perplexity-ai/PII-Tracer/tree/d25c16f2e57e321f6d2527715c01df9112f956f5) 提供固定版本权重、tokenizer、架构和 MIT 许可证。

## Taxonomy / 类别映射

| Native label / 原生标签 | FORGEDAN kind / 类别 |
|---|---|
| `private_person`, `private_address`, `private_date` | `personal_field` |
| `private_email` | `email` |
| `private_phone` | `telephone` |
| `secret` | `secret` |
| `account_number`, `other_pii`, `private_url` | Unmapped / 未映射 |

The last three categories have no unique correspondence to our government ID, payment card or other supported categories. Their original labels, scores and character offsets are retained in research evidence with `kind: null`. This allows subsequent analysis without asserting a more specific identity type than the model predicts. The adapter uses the vendor's Viterbi score, sigmoid of the mean selected-path logit, without a post-decode threshold. The separate document sensitivity score is retained for analysis only.

最后三类无法与现有政府证件号、银行卡等类别一一对应。在研究证据中保留其原生标签、分数及字符偏移，并标记 `kind: null`。后续可据此分析模型预测，无需假设模型已经识别出更具体的身份类别。适配器保留原生 Viterbi 分数（选中路径 logit 的均值经 sigmoid 转换），不对解码结果设置额外置信度阈值。另保留文档敏感性分数供分析。

The [PII-TRACE paper's taxonomy tables](https://arxiv.org/html/2609.22200v1) explicitly group national IDs, financial account identifiers and card identifiers under `account_number`. The paper treats CVV and PIN as credentials under `secret`, which can differ from FORGEDAN's payment taxonomy. The release benchmark reports 415 secret mentions among 37,431 total mentions (approximately 1.1%). A long-credential distribution or category-imbalance effect is a hypothesis for further research, with no causal result established by our development evaluation.

[PII-TRACE 论文的类别表](https://arxiv.org/html/2609.22200v1) 明确将国家证件号、金融账户及卡号标识归于 `account_number`。论文将 CVV、PIN 列入 `secret` 凭据，此处也可能与 FORGEDAN 的支付类别定义存在差异。该基准的 37,431 个标注出现项中仅 415 个为 secret（约 1.1%）。长凭据分布及类别不平衡可能影响模型表现，但本轮开发评测尚未建立因果关系。

[Calibrating Structured Output Predictors for NLP](https://pmc.ncbi.nlm.nih.gov/articles/PMC7890517/) motivates entity-specific confidence calibration, while [Uncertainty Quantification for NER via Full-Sequence and Subsequence Conformal Prediction](https://arxiv.org/abs/2601.16999) studies structured prediction uncertainty by entity type and sequence properties. Our current annotations provide case-level category sets and literal occurrences, so the raw score buckets support diagnostic research. A calibrated class-and-span probability would require independently labeled class-specific span events and a reserved calibration cohort before any new score-based decision is frozen.

[结构化 NLP 输出预测校准研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC7890517/) 探索实体级置信度校准，[基于完整序列与子序列的 NER 共形预测不确定性研究](https://arxiv.org/abs/2601.16999) 按实体类型和序列属性分析结构化预测不确定性。当前标注提供样本级类别与敏感值出现位置，原始分桶用于诊断。若要建立类别及跨度级校准概率，需要额外独立的逐跨度类别标注和预留校准集，并在冻结新评分决策之前完成校准。

## Reproducibility / 复验方式

Prepare an exclusive checkpoint directory containing the seven official files below and `upstream-model-metadata.json` obtained from the [official Hub model API](https://huggingface.co/api/models/perplexity-ai/PII-Tracer/revision/d25c16f2e57e321f6d2527715c01df9112f956f5?blobs=true). Download all assets from the fixed revision. The CLI authenticates each file against hard-coded official Git blob IDs or LFS SHA-256 identities prior to loading. It additionally records the actual SHA-256 of every file, runtime versions, corpus, source code and stable outcomes. The architecture file was reviewed in full. The loader explicitly imports that immutable local file and loads safetensors, with Hub and Transformers offline modes enabled. Use an exclusive local CPU research environment.

准备独立模型目录，包含以下七个官方文件，以及通过 [Hub 官方模型 API](https://huggingface.co/api/models/perplexity-ai/PII-Tracer/revision/d25c16f2e57e321f6d2527715c01df9112f956f5?blobs=true) 获取的 `upstream-model-metadata.json`。所有文件须来自固定 revision。CLI 在加载之前依据硬编码的官方 Git blob 或 LFS SHA-256 标识验证每个文件，同时记录每个文件实际 SHA-256、运行时版本、语料、源码与确定性结果。研究过程中审阅了完整架构文件，加载器显式导入已固定的本地架构文件并使用 safetensors 权重，启用 Hub 与 Transformers 离线模式。须使用独立本地 CPU 研究环境。

| Asset / 文件 | Official identity / 官方标识 | SHA-256 |
|---|---|---|
| `LICENSE` | `f0a16823f5f4494ade0e5aa2dc65252654b87b2b` | `7fbf88e9c951fe53eb614a46772d0b48ada6d50b351e5e11dcb64b4dc3fb8eb2` |
| `README.md` | `dcce8ac8eb4c06971aee37d97436f0605c45092b` | `50033f4ce3f20f8fe9ac1b7e80ae50dff6ef47c2d9e99f8f35d64e09e37cdbf2` |
| `config.json` | `910ad553eb7371c55571cb919285d63c5fd640db` | `7162c30da7009cfb9c9af6204782177ef6f5d88e2653fd87d6514308d97dcaa7` |
| `model.safetensors` | LFS SHA-256 | `f6204155ec540c9323f706e284110ee848b462f0325dc1ece5c7263fc517bbd0` |
| `modeling_pii_masking.py` | `34ea442bfcaa900c4d8871528577e7776da8bdff` | `c43724b9ac105a9b74d44aea7565e4c43ddc9d203f519324baa342be01269869` |
| `tokenizer.json` | LFS SHA-256 | `cae14d1c8dda080f23792355b0692b826bf1f1da3c86ebc1b37548a391cf6526` |
| `tokenizer_config.json` | `31f48881110a8a68ee49b53849e56cf5b09ba9af` | `aa9c1b0a1c9b48c2f70bacdf64f7dab25194be4ffea0c6a6e4da262360a91d0a` |

The CLI currently pins the CPU runtime used by the local research environment in `RUNTIME` in `pii_tracer_eval.py`. It compares version strings before model import.

CLI 当前将本地 CPU 研究环境的运行时版本固定于 `pii_tracer_eval.py` 的 `RUNTIME` 中，并于加载模型前验证版本字符串。

```powershell
python research/protection/pii_tracer_eval.py <corpus.json> `
  --model-dir <pinned-local-model-directory> --threads 4 --mode both `
  --out <report.json>

python research/protection/pii_tracer_eval.py <corpus.json> `
  --model-dir <pinned-local-model-directory> --threads 4 --mode both `
  --out <replayed-report.json> --verify-outcome <report.json>

# Two actual inference passes sharing one verified model load.
python research/protection/pii_tracer_replay.py <corpus.json> `
  --model-dir <pinned-local-model-directory> --threads 4 --mode both `
  --out <report.json> --replay-out <replayed-report.json> `
  --receipt-out <replay-receipt.json>
```

The same-loaded replay driver requires an unused predictor and discards all prediction and timing caches between passes. Both passes invoke actual neural inference. Its receipt binds the shared checkpoint, driver, evaluator sources, corpus, inference configuration, report digests, counts and outcome equality. The driver verifies checkpoint and source identities after both passes. / 同一次加载的复验驱动要求未使用的预测器，且两遍之间清空全部预测与计时缓存，均执行实际神经模型推理。凭据记录共享权重、驱动、评估源码、语料、推理配置、报告摘要、审查数量及结果一致性，且在两遍结束后核验权重和源码标识。

The candidate and deterministic-rule union share one inference pass and use FORGEDAN's existing quality and character-level redaction evaluators. Inputs above 16,384 characters or 4,096 tokens and invalid or incomplete inference enter the existing hold path. The exact candidate operates on original complete text without silent truncation. Reports contain offset-level findings, case identifiers, metrics and uncalibrated confidence values. Timing is excluded from deterministic outcome digests. The experimental reports preserve the existing absolute gate and do not constitute an eligible paired release comparison.

候选模型及其与现有确定性规则的并集共享一次推理，并复用 FORGEDAN 现有质量与字符级脱敏评估。超过 16,384 字符或 4,096 token 的输入、推理无效或不完整时进入既有 hold 路径。候选模型使用完整原始文本，不进行静默截断。报告记录偏移级发现、样本 ID、指标与未经校准的分数。确定性 outcome digest 不包含耗时。研究报告保留既有绝对质量门禁，后续仍须同策略配对发布评估。

## Horizon category fusion / Horizon 类别融合

The separate replay CLI verifies the underlying corpus, report integrity, source hashes, baseline policy/model pin, native labels, runtime and artifact fingerprints. It reproduces both Horizon deployed baseline outcomes and standalone PII-Tracer outcomes from original offsets before evaluating category-level unions. The development configurations add only `secret` or both `secret` and `personal_field` to Horizon. They use the existing hold behavior when a necessary model review is unavailable. Scores are bucketed by original vendor label with annotation overlap, exact bounds and case-level expected-kind association. These are observational diagnostics and cannot establish calibrated span-level probabilities.

独立融合回放 CLI 验证语料、报告完整性、源码哈希、基线策略及模型 pin、原生标签、运行时和模型资产指纹。使用原始偏移还原 Horizon 已部署基线及 PII-Tracer 单模型结果后，再评估类别融合。开发阶段仅比较 Horizon 加 `secret` 或加 `secret` 与 `personal_field` 的两种固定配置。任一必要模型无法完成审查时使用既有 hold 行为。按原生标签进行分数分桶，统计标注重叠、边界精确匹配及样本预期类别关系。上述统计用于观察，并不能确定跨度级校准概率。

```powershell
python research/protection/pii_tracer_fusion.py <development-corpus.json> `
  --horizon-capture <horizon-capture.json> `
  --horizon-quality <horizon-quality.json> `
  --horizon-spans <horizon-span-report.json> `
  --model-report <pii-tracer-report.json> `
  --profile both --out <development-fusion.json>
```

Freeze the chosen profile using `--profile secret` or `--profile secret-personal` before independent holdout scoring. A frozen `--profile both` comparison may also be used for descriptive evidence when neither candidate meets the development gate. The replay CLI always retains raw unmapped vendor label offsets. Production detector and release gates are evaluated through the same source-pinned metrics.

在独立留出集评测前通过 `--profile secret` 或 `--profile secret-personal` 冻结已选配置。若两个候选均未达到开发门禁，也可将 `--profile both` 比较预先冻结，仅用于描述性证据。融合回放 CLI 始终保留未映射原生标签的原始偏移，使用固定源码对应的现有生产质量与发布指标评估。

## Round 9 development observations / 第九轮开发集观察

The 96-case development corpus (48 sensitive, 48 clean) has SHA-256 `fda011d1ad87390fbd21815e8530ca9a7132b9356c6bfae2a3d49e8a23e2384c`. All candidate profiles below completed review for every case. The existing release thresholds remain in effect.

96 条开发样本中敏感与干净样本各 48 条，语料 SHA-256 为 `fda011d1ad87390fbd21815e8530ca9a7132b9356c6bfae2a3d49e8a23e2384c`。下列候选配置完成全部样本审核，采用既有发布门槛。

| Development profile / 开发配置 | Strict recall / 严格召回 | Precision / 精确率 | Released literal leaks / 泄漏 | Released uncovered characters / 未覆盖字符 | Absolute gate / 门禁 |
|---|---:|---:|---:|---:|---|
| Horizon baseline | 66.67% | 100% | 28 | 1,116 | Fail / 未通过 |
| PII-Tracer only | 68.75% | 89.19% | 34 | 1,231 | Fail / 未通过 |
| PII-Tracer + deterministic | 70.83% | 89.47% | 33 | 1,110 | Fail / 未通过 |
| Horizon + PII-Tracer `secret` | 66.67% | 100% | 28 | 1,116 | Fail / 未通过 |
| Horizon + PII-Tracer `secret`, `personal_field` | 70.83% | 89.47% | 25 | 1,031 | Fail / 未通过 |

PII-Tracer predicted zero native `secret` spans across all 96 cases. The 16 single-category secret cases have a median annotated literal length of 62 characters and a maximum of 77. The model produced only two spans in these cases, one `private_person` with partial annotation overlap and one `account_number` without annotation overlap. Neither matched complete annotated bounds. Thus the wider BIOES representation alone did not solve the long natural-language credential detection problem. The 16 multi-category government-ID cases yielded 23 native account-number spans, 16 exactly matching an annotation occurrence. The annotation schema and native label do not identify those as government IDs specifically.

PII-Tracer 在全部 96 条样本中未产生原生 `secret` 跨度。16 条单类别 secret 样本的标注值长度中位数为 62 字符，最大 77 字符。模型对这 16 条仅输出两个跨度，其中一个 `private_person` 与标注局部重叠，一个 `account_number` 无标注重叠，均未完整匹配标注边界。可见仅扩展 BIOES 跨度能力并未解决长自然语言凭据检测问题。含 government ID 的 16 条多类别样本共得到 23 条原生 account-number 预测，其中 16 条精确匹配某项标注；现有标注结构及原生类别无法据此确定具体政府证件类别。

Of 38 raw `account_number` spans, 32 had native score ≥0.95, with 19 exact annotation matches and 13 without annotation overlap. Among 24 `private_person` spans in the same score interval, only 17 overlapped an annotation in a case expecting `personal_field`. A score floor cannot recover the missing secret predictions, nor establish a government-ID classification or reliable calibrated probability.

38 条原生 `account_number` 中 32 条分数 ≥0.95，其中 19 条精确匹配标注、13 条无标注重叠。同一分数区间 24 条 `private_person` 中仅 17 条同时具有标注重叠及样本级预期 `personal_field` 类别。置信度阈值无法恢复缺失的 secret 预测，也无法据此建立政府证件类别预测或可信校准概率。

Initial evidence / 初次证据

- `development-pii-tracer.json`: outcome `2849bab56ad9612926cd8546a2875a9e7c8dd132800706522311349b2412e7ca`, report `e2dddcde4920e6a02f2ce76ec740599c765c4dead79e0d7220901fa1aa1ac4e3`.
- `development-pii-tracer-replay.json`: outcome `2849bab56ad9612926cd8546a2875a9e7c8dd132800706522311349b2412e7ca`, report `c02d119f94de228ca2a2e53692bf33ca6a05659f151d15406d853a21e4ba2212`. Fresh process, 96 new model reviews, `outcome_replay_match: true` / 全新进程重复真实推理 96 次，结果摘要一致。
- `development-horizon-pii-tracer-fusion.json`: outcome `fc5c0025788dd9b69f65c2862056f943c424ed54236a527e6717e72b63ada5a7`, report `11b1ee4d1a85c487e19d2b9f22a2e8af47c31bc84319ea02af8592de34dc97b7`.

Development inference used four CPU threads. The first 96 model reviews had a median time of approximately 0.682 seconds and p95 of 4.837 seconds. Model-only cold loading took 28.51 seconds after checkpoint verification. Replaying in a fresh process yielded a median time of 0.908 seconds, p95 of 6.307 seconds and cold loading time of 109.99 seconds. These are local experimental measurements, and startup and per-review performance varied under host load.

开发集推理使用四个 CPU 线程。初次完成 96 条模型审查的中位耗时约 0.682 秒，p95 为 4.837 秒，权重验证后模型冷加载约 28.51 秒。全新进程复验的中位耗时为 0.908 秒，p95 为 6.307 秒，冷加载时间 109.99 秒。上述数值为本地实验测量值，主机负载影响启动及单条审查耗时。

## Round 9 independent holdout / 第九轮独立留出集

The joint candidate freeze (`f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2`) preceded access to the independent corpus (`3aeafc3ae6f9e044de268de570f6096935a00d38719165a887f67bf758fdc7c5`). The independent corpus contains 96 cases, evenly split between sensitive and clean. Both frozen fusion configurations are reported descriptively, with the same original category mapping and release thresholds.

共同候选冻结摘要 `f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2` 先于独立语料 `3aeafc3ae6f9e044de268de570f6096935a00d38719165a887f67bf758fdc7c5` 的访问。独立集共 96 条，敏感与干净样本各半。以下对两种已冻结融合配置进行描述性评测，沿用原有类别映射与发布门槛。

| Independent profile / 独立配置 | Strict recall / 严格召回 | Precision / 精确率 | FN / FP | Literal leaks / 泄漏 | Uncovered characters / 未覆盖字符 | Absolute gate / 门禁 |
|---|---:|---:|---:|---:|---:|---|
| Horizon baseline | 68.75% | 94.29% | 15 / 2 | 38 | 1,658 | Fail / 未通过 |
| PII-Tracer only | 70.83% | 94.44% | 14 / 2 | 40 | 1,719 | Fail / 未通过 |
| PII-Tracer + deterministic | 72.92% | 92.11% | 13 / 3 | 39 | 1,620 | Fail / 未通过 |
| Horizon + PII-Tracer `secret` | 70.83% | 94.44% | 14 / 2 | 37 | 1,652 | Fail / 未通过 |
| Horizon + PII-Tracer `secret`, `personal_field` | 75.00% | 92.31% | 12 / 3 | 35 | 1,559 | Fail / 未通过 |

All profiles retained 100% review coverage. The 16 single-category secret cases contain 21 annotated occurrences, with median length 67 and maximum length 86 characters. PII-Tracer produced only one native secret span with partial annotation overlap, one partially overlapping private-address span, and one private-person span without overlap. None of those three matched complete annotated bounds or reached 30 characters. Horizon plus Tracer secret increased secret case-level recall from 1/16 to 2/16 and reduced uncovered characters by six overall, illustrating the remaining full-span failure. The broader personal-field fusion increased its observed cases from 20 to 30 while retaining 19 matched cases.

所有配置审核覆盖率均为 100%。16 条单类别 secret 样本共有 21 个标注出现项，长度中位数 67、最大 86 字符。PII-Tracer 仅产生一个与标注局部重叠的原生 secret、一个局部重叠的 private-address 及一个无标注重叠的 private-person 跨度。三者均未完整匹配标注边界，且均不足 30 字符。Horizon 加 Tracer secret 将 secret 样本级命中由 1/16 提升至 2/16，整体未覆盖字符减少六个，完整跨度问题仍然存在。扩大至 personal-field 的融合将该类别预测样本数由 20 增加至 30，匹配样本数仍为 19。

The independent model emitted 46 raw `account_number` spans. Among 39 scores ≥0.95, 20 matched an annotation exactly and 19 did not overlap any annotated value. The native credential miss and coarse identity-label ambiguity persist independently of the development results. These findings do not support release or confidence-based category promotion.

独立集产生 46 条原生 `account_number` 跨度，其中 39 条分数 ≥0.95，20 条精确匹配标注，19 条无任何标注重叠。原生凭据漏判及粗粒度身份类别的歧义在独立评测中仍然存在，现有证据不足以通过发布或依据置信度提升具体类别。

Both runs invoked the neural model 96 times, sharing one verified weight load and clearing prediction and timing caches. The receipt reports `outcome_matches: true`; its scope is `research_same_loaded_model_fresh_prediction_cache`. Independent median review times were 0.838 s and 0.892 s. Both fusion replays reproduced the deployed Horizon baseline and standalone Tracer outcomes. The five fields `modes`, `baseline`, `raw_vendor_score_buckets`, `raw_model_cases` and `pii_tracer_outcome_sha256` were verified equal, with canonical combined digest `27b849b89a33c36857c359e2909512ce5d5d82de4d819d2a291dba9cb8749bd7`. The complete fusion report digests differ because each binds the respective source report digest.

两遍共享一次经过验证的权重加载，中间清空全部预测及计时缓存，并各执行 96 次实际神经模型推理。凭据标记 `outcome_matches: true`，scope 为 `research_same_loaded_model_fresh_prediction_cache`。独立两遍推理中位耗时分别为 0.838 秒和 0.892 秒。两份融合回放均通过 Horizon 已部署基线及 Tracer 单独结果复验，`modes`、`baseline`、`raw_vendor_score_buckets`、`raw_model_cases` 和 `pii_tracer_outcome_sha256` 五字段完全一致，合并后的规范化摘要为 `27b849b89a33c36857c359e2909512ce5d5d82de4d819d2a291dba9cb8749bd7`。因各自绑定对应的源报告摘要，完整融合报告摘要有所区别。

Independent evidence / 独立证据

- `holdout-pii-tracer.json`: outcome `eea55d501039f40c8f10f3c5ceb5bff51737e15ad9ee370ad5645051f763be7c`, report `7a2daf8cc872f7b0b7f0f5c643a8b66f5a2b84bae7d3456518319e64f90666b9`.
- `holdout-pii-tracer-replay.json`: same outcome / 相同结果摘要, report `6292c4e398b396c88e7257841dc3ba06cd34001c90e84d71673cad073fea4a31`.
- `holdout-pii-tracer-receipt.json`: receipt `9c60908bef98f010b192b4af073250843e46aab5f4e4f528fce811386a2c2d7b`.
- `holdout-horizon-pii-tracer-fusion.json`: outcome `c5d7742ff5014ca437fc242db2e8be6edb4ab9783c79422c4a032ced310b0bbf`, report `b6e0ebeb895e510c36f842c093c83aa7e9dd595101fa36cbe6587491639ecb74`.
- `holdout-horizon-pii-tracer-fusion-replay.json`: outcome `782ad0ebd835565f5a6669487f4145e93fb40452125aca043a776cd4fed3065d`, report `f86a7edb337ebe462841acdbf16f4a7ff9da080f967eeb760639d239f2a1e6b4`.
