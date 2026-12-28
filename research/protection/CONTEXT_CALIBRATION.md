# Context windows and category confidence / 上下文窗口与类别置信度

## Research method / 研究方法

The [GLiNER2 multilingual PII checkpoint](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi/tree/bb79244e189b0b5ae62b0abe00922b5931800864) is evaluated using its pinned model and tokenizer assets with the original native labels. Its fixed entity span width is eight word-splitter tokens. To test context and label conditioning independently of new recognition rules, this study compares three input representations.

使用固定的 [GLiNER2 多语言 PII 检查点](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi/tree/bb79244e189b0b5ae62b0abe00922b5931800864) 及 tokenizer 资产，沿用原生标签。该模型的单个实体跨度限制为八个词切分 token。本研究通过三种输入表示比较上下文和标签条件的影响。

| Configuration / 配置 | Method / 方法 |
|---|---|
| `legacy` | Full schema, 192-subword input cap, 0.50 confidence floor / 全标签、192 子词限制、0.50 置信分数阈值 |
| `windowed-whitespace` | Existing credential and government identity labels only, 160-subword windows, 64-subword overlap, 0.25 capture floor / 仅凭据及政府身份原生标签，160 子词窗口，64 子词重叠，0.25 捕获下限 |
| `windowed-script-aware` | Same focused schema and windows with the existing script-aware splitter / 相同标签和窗口，使用既有文字系统感知切分 |

The [tokenizers alignment interface](https://huggingface.co/docs/tokenizers/api/encoding) provides the original Unicode character offsets for planning the windows. Every original character must be covered by at least one planned window. Each vendor span is verified against the exact supplied substring and projected back to its original coordinates. Exact duplicate spans retain the highest observed score and both their supporting and covering window counts. Any incomplete window makes the entire mandatory research review unknown. Overlap permits an entity to appear in more than one window. The model's native span-width limit still applies.

[tokenizers 对齐接口](https://huggingface.co/docs/tokenizers/api/encoding) 提供原始 Unicode 字符偏移以规划窗口。每个原始字符至少由一个窗口覆盖。模型输出的跨度逐项与原文对应，恢复至原始坐标。完全重复的跨度保留最大分数、提供该预测的窗口数量及覆盖该跨度的窗口数量。任一窗口无法完整审查时，整个必要研究审查返回未知。重叠窗口可让实体在多个窗口出现，原模型的跨度宽度限制仍然适用。

## Confidence and independent evaluation / 置信度与独立评测

The raw capture floor is 0.25 for the focused profiles. A predeclared development grid considers 0.35, 0.50 and 0.65 for each of the two native target categories independently. The 19 comparisons include the legacy configuration. Each combination uses an offset union with the existing, pinned Horizon detector and the original quality/redaction evaluator. Loss of required detector coverage holds the input. The selection procedure prioritizes the existing precision and coverage requirements and zero newly flagged clean cases, then strict recall and disclosure measurements. If no configuration meets those constraints it reports the best precision-first research candidate, whose gate can still fail. Exact annotation and overlap rates are recorded in score bins as a diagnostic; the scores have no probability calibration. Overlap in a multi-category case is a coarse diagnostic based on the case's expected category and intersection with any annotated literal.

限定标签配置以 0.25 为原始捕获下限。开发阶段预定义两种目标类别各使用 0.35、0.50、0.65 三个阈值，含旧配置共 19 组比较。各组合与固定 Horizon 检测器的原始偏移取并集，复用既有质量和脱敏评估。必要检测覆盖不完整时暂停输入。选择顺序首先满足既有精确率和覆盖率门槛及零新增正常样本标记，再比较严格召回和泄漏指标。若没有满足这些约束的配置，则保留精确率优先的研究候选及实际门禁失败。按原始分数分桶记录与标注完全一致及重叠的诊断指标，这些分数未进行概率校准；多类别样本中的重叠诊断依据案例预期类别以及与任一标注跨度的交集。

For span diagnostics, a long literal contains at least 30 Unicode characters. Long literals in a credential-labeled case are measured separately, along with repeated literals and multiline records. These groups describe original-character coverage and are not additional release thresholds. The independent run must reuse the frozen selection and source/model identities. The pre-existing quality thresholds remain authoritative.

跨度诊断将至少 30 个 Unicode 字符的标注值归为长跨度，单独统计凭据类别案例中的长标注、重复值及跨行记录。这些指标用于描述原始字符覆盖。独立评测必须复用已冻结的配置、源码及模型标识，沿用既有发布门槛。

## Reproduction / 复验

Use the existing isolated GLiNER2 research environment and verified checkpoint directory. See the [previous study](../../docs/protection-quality.md) for acquisition and baseline reproduction. The commands below require a sealed development corpus and its matching pinned Horizon quality, span and offset reports.

使用既有隔离 GLiNER2 研究环境与已验证模型目录。模型准备和生产基线复现参见[前轮研究](../../docs/protection-quality.md)。下列命令需要已封存的开发语料和相应固定 Horizon 质量、跨度及偏移报告。

```powershell
python -m research.protection.gliner2_context_study <development.json> `
  --model-dir <pinned-pii-directory> --out <capture.json> `
  --replay-out <capture-replay.json> --receipt-out <receipt.json>

python -m research.protection.context_calibration <development.json> `
  --horizon <horizon-capture.json> --baseline-quality <quality.json> `
  --baseline-span <span.json> --model <capture.json> `
  --out <comparison.json> --freeze-out <frozen.json>
```

For independent evaluation, capture `legacy` and the selected profile using `--profiles`, then run `context_calibration` with `--frozen <frozen.json>` and the independent corpus and matching production baseline reports. A second actual inference run must reproduce the same outcome digest. The offline comparison validates that the original captured Horizon offsets reproduce its original deployed outcomes before applying the research fusion.

独立评测通过 `--profiles` 捕获旧配置及冻结选定配置，以 `--frozen <frozen.json>` 调用比较程序并提供独立语料及对应生产基线报告。第二次实际推理应得到一致的结果摘要。离线融合前核对 Horizon 的原始偏移已完整复现原部署判定。

## Complementary model comparison / 多模型类别互补

The [PII-Tracer study](PII_TRACER.md) provides a separate, bidirectional native BIOES span model. The three-model comparison preserves the existing Horizon spans, accepts only government-identity candidates from the frozen GLiNER2 profile and evaluates two fixed PII-Tracer mappings (`secret` and `secret` with `personal_field`). The original model confidence floor for the government identity category is reused. Unmapped native labels stay unclassified. A required incomplete review holds the record. The candidate is selected on development data using the same ranking and then frozen, and both fixed mappings can be independently compared with the existing product at the unchanged gate.

[PII-Tracer 研究](PII_TRACER.md) 提供独立的双向 BIOES 原生跨度模型。三模型比较保留 Horizon 原始跨度，仅从冻结的 GLiNER2 配置中接受政府身份类别，并评估 PII-Tracer 的两种固定映射（`secret`，以及 `secret` 加 `personal_field`）。政府身份类别沿用冻结置信阈值。无映射的原生标签保留原状，任何必要审查不完整时暂停记录。候选在开发集使用同一选择方法确定后冻结，两种固定映射均可在独立评测中与现有产品按既有门槛比较。

```powershell
python -m research.protection.multimodel_context_fusion <development.json> `
  --horizon <horizon-capture.json> --baseline-quality <quality.json> `
  --baseline-span <span.json> --gliner-report <capture.json> `
  --tracer-report <tracer-capture.json> --context-freeze <frozen.json> `
  --out <triple-comparison.json> --freeze-out <triple-frozen.json>
```

Use `--frozen <triple-frozen.json>` for the independent comparison and provide the corresponding independent captures. The adapter separately verifies the original PII-Tracer standalone outcomes and Horizon baseline before adding any model spans.

独立比较使用 `--frozen <triple-frozen.json>` 及对应独立捕获结果。适配器先独立复验 PII-Tracer 单模型结果和 Horizon 基线，再纳入额外模型的原始跨度。
