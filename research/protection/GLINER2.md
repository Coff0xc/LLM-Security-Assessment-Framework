# Experimental GLiNER2 PII evaluation

This research evaluator compares a local PII model with the same model combined
with the existing deterministic content collector. It reuses the workbench's
redaction, policy, quality and complete-span measurements. It is run as a
separate, short-lived Python process and does not configure a deployed service
or create a production release approval.

## Checkpoints and scope

The pinned companion model cards declare Apache-2.0 licensing and cover seven
European languages. The underlying multilingual encoder can be evaluated on
other languages, but published performance on such scripts is unestablished.
Evaluate supported and other locales separately.

| Candidate | Official immutable revision | Published weight SHA-256 |
| --- | --- | --- |
| [GLiNER2-PII](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi/tree/bb79244e189b0b5ae62b0abe00922b5931800864) | `bb79244e189b0b5ae62b0abe00922b5931800864` | `0280f6f39f6012da50b6640bad438d9b7e763a1b0102094115d1b710c4dd79b6` |
| [GLiNER2-Guardrails-PII-Multi](https://huggingface.co/fastino/GLiNER2-Guardrails-PII-Multi/tree/aad696b2f6815e3dfc2d95908129eea5ed598562) | `aad696b2f6815e3dfc2d95908129eea5ed598562` | `82ee0ed2483aa7eae3483e95b8622139f5bc7697de3294aec4d0d7088bdb7658` |

The [PII technical report](https://arxiv.org/abs/2605.09973) and
[GLiNER2 implementation](https://github.com/fastino-ai/GLiNER2) describe
schema-conditioned recognition. The evaluator requests the PII label subset
that maps to the six existing workbench privacy categories. The combined
checkpoint's prompt/response moderation capability requires separate evaluation
and is outside this PII benchmark.

## Prepare an offline CPU environment

Create a dedicated environment and install the local inference extra. The
following are the versions used for the Windows CPU research runs. They do not
change the workbench's production dependencies.

```powershell
python -m venv dist/model-study-r8/venv
dist/model-study-r8/venv/Scripts/python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.16.0+cpu
dist/model-study-r8/venv/Scripts/python.exe -m pip install "gliner2[local]==2.2.2" "transformers==5.27.1" "tokenizers==0.23.3" "safetensors==0.8.0" "huggingface_hub==2.8.0" "peft==0.22.0" "numpy==2.5.5"
```

Provision trusted local copies of these files from the corresponding pinned
publisher revision URL: `README.md`, `config.json`,
`encoder_config/config.json`, `model.safetensors`, `tokenizer.json`, and
`tokenizer_config.json`. Save
`https://huggingface.co/api/models/{publisher}/{model}/revision/{revision}?blobs=true`
as `upstream-model-metadata.json` in that directory. Preserve the model card
and [Apache 2.0 license text](https://www.apache.org/licenses/LICENSE-2.0.txt)
with the local evaluation evidence. Both checkpoint weight files are
1,228,421,964 bytes. The evaluator checks expected file sizes, publisher Git
blob or LFS digests, fixed artifact identities and each asset's SHA-256 before
loading. It explicitly requests offline local-only loading and checks the asset
manifest again after the run.

## Run a labeled corpus

Use a locally authorized synthetic corpus in the existing quality fixture
format and never use an independent holdout when choosing model configuration.

```powershell
dist/model-study-r8/venv/Scripts/python.exe research/protection/gliner2_eval.py examples/protection/quality-model-development-v8.json --model-dir dist/model-study-r8/gliner2-pii-run-bb79244 --checkpoint pii --mode both --threshold 0.5 --word-splitter whitespace --threads 4 --out dist/model-study-r8/pii-development-whitespace.json
```

The optional `script-aware` splitter uses the supplier's character splitter
for scripts that commonly omit spaces between words, and the supplier's
whitespace splitter otherwise. The evaluation passes original text to the
model, requires exact character offsets, and does not search for the model's
returned strings. It holds a record as unknown when the model fails, returns
invalid offsets, or exceeds the research limits of 4,096 characters, 192
input subword tokens, or 512 encoded tokens including the schema. It forces
strict preprocessing rather than the supplier's default malformed-record
fallback. The two checkpoints retain the vendor span architecture's
`max_width=8` word-splitter tokens; character segmentation can reduce the
effective width for scripts such as Chinese. Longer text requires a separately
tested windowing implementation.

For development-only calibration, `--development-grid` runs the two splitter
strategies with a fixed global inference floor of 0.5 and personal-field
confidence floors of 0.5, 0.75 and 0.85. It performs one raw inference pass per
splitter, sharing those predictions across confidence-floor comparisons.
Choose and freeze one configuration before reading any independent corpus.
For a single frozen configuration use `--personal-threshold` together with
`--word-splitter` and the original `--threshold`. Custom terms are rejected
because the research report must not retain private configured literals.

The report includes case IDs, mapped kinds, minimized finding spans and literal
leakage and complete-character-span statistics, without source texts or literal
values. The `raw_model_cases` section retains the model's original offsets,
numeric confidence, mapped categories and per-case completeness before
category confidence filtering or deterministic-span merging. It also includes
the effective research policy, immutable model
manifest, runtime versions, source and corpus digests, thresholds, and CPU
timing. Candidate-only and raw-model-plus-rules union are different research
collectors. The latter is not the production Horizon contextual hybrid; it
does not apply the production model's context qualification or repeat-expansion
step to candidate spans. The original case-level and complete-span requirements
remain unchanged. Different checkpoints and configurations have different
policies and therefore cannot substitute for a same-policy paired release gate.

The two collectors share one cache of model inference outcomes. Use the model
inference time for latency observations rather than comparing cached union and
candidate-only review timing as if both were independent service requests.
CPU measurements are sensitive to concurrent activity and memory pressure.

The Windows research run used a dedicated virtual environment with access to
pre-existing system site packages. The exact imported core library versions
are recorded in each report and the full local environment freeze is retained
with the evidence. A check of unrelated inherited packages can report
dependency conflicts; no production workbench package was upgraded or replaced.
For new deployment work, provision an isolated environment from the documented
runtime and test its dependency integrity separately.

Use `--verify-outcome path-to-prior-report.json` to rerun one identical
configuration. The deterministic outcome SHA-256 binds all source, model,
corpus, runtime, configuration, raw spans, category and coverage evidence
while excluding timing. The separate report SHA-256 also binds the observed
timing. Exact outcome replay mismatch is retained as a failure.

For machines where model loading is expensive, the separate
`gliner2_replay.py` driver performs two real inference passes in one process.
It clears the prediction, failure and timing cache between passes while
retaining the same loaded model, verifies pinned assets before and after the
two passes, and writes both complete reports and a receipt with the driver
hash and outcome equality. The same-loaded-model replay and the separate-process
replay option are both available.

```powershell
dist/model-study-r8/venv/Scripts/python.exe research/protection/gliner2_replay.py corpus.json --model-dir dist/model-study-r8/gliner2-pii-run-bb79244 --checkpoint pii --threshold 0.5 --personal-threshold 0.75 --word-splitter whitespace --threads 4 --out first.json --replay-out second.json --receipt-out replay-receipt.json
```

## Category-level fusion experiment

Capture original character offsets supplied by the deployed pinned Horizon backend. The fusion evaluator requires the accompanying baseline quality and span reports for the same corpus and model pin, and verifies that those offsets reproduce the original case and character-span outcomes. It then adds only raw GLiNER2 `secret` and `government_id` candidates. If either collector cannot complete a case, the experimental review holds it. Reports exclude the source values and preserve independent checkpoint, source, corpus and outcome identities.

The following example uses the retained round-eight development artifacts. The published development corpus at `examples/protection/quality-model-development-v8.json` has the same bytes as its local counterpart.

```powershell
python research/protection/horizon_span_capture.py examples/protection/quality-model-development-v8.json --model-dir dist/semantic-horizon-small-v1.1 --pin dist/flywheel/round7-integrity-fix/model-pin.json --out development-capture.json
python research/protection/credential_identity_ensemble.py examples/protection/quality-model-development-v8.json --horizon-capture development-capture.json --horizon-quality dist/flywheel/round8/development-horizon-hybrid-baseline-report.json --horizon-spans dist/flywheel/round8/development-horizon-hybrid-baseline-spans.json --model-report dist/model-study-r8/pii-development-grid-whitespace-p85.json --out development-fusion.json
```

For a new workspace, provision the pinned Horizon backend according to the [semantic deployment guide](../../docs/protection-semantic.md). Add its model pin to a copy of the corpus's content policy, run `forgedan-protect quality` and `span_coverage.py` on that pinned corpus, then use the original unpinned corpus as the input to the two commands above. The fusion report binds both baseline assessments and the GLiNER2 raw outcome. Cached span fusion has no independently measured service latency and is evaluated using the existing absolute thresholds. A separate integrated backend would need its own frozen policy and fresh paired release evaluation.

## 中文说明

该工具仅用于公开开发数据及独立合成留出集上的本地模型研究，固定模型权重、配置和 tokenizer
的摘要，并复用工作台既有案例级质量和完整跨度计量。使用开发集上的预设阈值网格进行配置选择，
冻结配置后才评估独立数据。原始模型候选仅保留字符偏移、类别和置信值，报告不保存源文本或标注字面值；
含自定义敏感词的策略被拒绝。超出模型研究容量或者模型处理失败的案例判为未知，原发布阈值不受影响。
同进程双次复验会清空模型预测缓存后重新执行推理，并保留两份结果及可比较的确定性证据摘要。

类别融合研究先捕获固定 Horizon 后端的原始字符偏移并复验实际生产评测，仅额外合并 GLiNER2 的凭据和政府身份候选。任何输入证据的语料、策略、源码、模型指纹或结果摘要不匹配均拒绝评测；检测阶段不完整则判为未知。源文本与标注值保留在授权评估数据集中，组合报告仅保留必要的实验结果。最终发布门禁及已部署策略保持原标准。
