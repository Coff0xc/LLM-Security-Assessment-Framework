# Local semantic content detection

The optional semantic content layer uses a fixed, locally provisioned, multilingual token-classification checkpoint in conjunction with the FORGEDAN detector. The model produces candidate character spans for private fields, identifiers, contact details and credentials. The shared collector qualifies ambiguous model-only labels using record context and value shape, retains deterministic detections, merges overlaps and applies aliases and release decisions. A required semantic review with unavailable, mismatched or incomplete model coverage holds the content for review.

## Provision the verified model

The backend uses [Horizon-Labs/pii-redactor-small](https://huggingface.co/Horizon-Labs/pii-redactor-small), the quantized v1.1 ONNX artifact at immutable repository revision `d68e6d89698de9bd91c1dadc49d16479024b7213`. The publisher provides an Apache-2.0 license, attribution notice, source code and model measurements. Retain the [license](https://huggingface.co/Horizon-Labs/pii-redactor-small/blob/d68e6d89698de9bd91c1dadc49d16479024b7213/LICENSE) and [notice](https://huggingface.co/Horizon-Labs/pii-redactor-small/blob/d68e6d89698de9bd91c1dadc49d16479024b7213/NOTICE) alongside the checkpoint.

The initial local verification used Python 3.12.10, NumPy 2.5.5, ONNX Runtime 1.32.0 and Tokenizers 0.23.3. Install the optional runtime in the same Python environment running the workbench.

```sh
python -m pip install '.[protect,protect-semantic]'
```

Provision the following files in a directory owned and controlled by the deployed application operator. The model file is downloaded from the `onnx/` subdirectory of the pinned revision and stored directly in the local directory. Its total inference artifact footprint is about 303 MB.

| Local file | SHA-256 |
|---|---|
| `config.json` | `9dcc63e7feee779caf79932f9e400b22aab11dcbd4d173453071a139b2603a62` |
| `tokenizer.json` | `ac6fc8196d1db9ef82e68f6088e8d77d711b8c6f07589cec7d9d59c4adfc9a1e` |
| `model_quantized.onnx` | `0866ce86f352b1a1149049e87511aa68b1cb87958a3a4fa5ef5f63536d94ffa0` |

For example, the following explicit provisioning script downloads only the fixed inference assets and attribution files from the published revision. Run it in your deployment preparation environment; a running workbench can operate offline using the resulting directory.

```python
from pathlib import Path
from urllib.request import urlretrieve

directory = Path("semantic-model")
directory.mkdir(exist_ok=True)
source = (
    "https://huggingface.co/Horizon-Labs/pii-redactor-small/resolve/"
    "d68e6d89698de9bd91c1dadc49d16479024b7213/"
)
for file in ("config.json", "tokenizer.json", "onnx/model_quantized.onnx", "LICENSE", "NOTICE"):
    urlretrieve(source + file, directory / Path(file).name)
```

Verify the files and obtain the model and backend pins.

```sh
python -m forgedan.protection.semantic semantic-model
```

The model SHA-256 `3cd7783fa9bd469d0d0474098c5432dc388602b165cd5c6c84d45a8017f40db2` binds the exact artifact manifest, model identity and source revision. The backend SHA-256 additionally binds the detector implementation, Python, NumPy, ONNX Runtime, Tokenizers, operating system, architecture and CPU provider. Generate the backend pin in the target deployment after significant runtime or code changes. Keep model assets and their attribution files with the deployment evidence under controlled access. The workbench obtains the model directory from `FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR`; content inspection requests use hashes only.

The corresponding policy configuration can be constructed in Python from the verified deployment bundle.

```python
from forgedan.protection.semantic import verify_model, backend_fingerprint

directory = "semantic-model"
model_sha256 = verify_model(directory)
policy = {
    "mode": "redact",
    "semantic_model": {
        "model_sha256": model_sha256,
        "backend_sha256": backend_fingerprint(directory, model_sha256),
    },
}
```

Set `FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR` before starting the HTTP workbench. The workbench Policy and Profiles screens accept both pins; the content preflight also accepts a temporary pin. An omitted pin preserves the deployment's existing rule-only policies. Configure the service with the Python SDK when needed.

```python
from forgedan.protection.client import ProtectionClient

client = ProtectionClient()
revision = client.policy()["revision"]
client.set_policy(policy, revision)
result = client.inspect("Fictional test record", policy=policy)
assert result["coverage"]["semantic_model"] == policy["semantic_model"]
```

For a container, use an absolute model directory on the host. The semantic Compose override installs the optional runtime and mounts the verified model files read-only. Derive the backend pin from inside that container because the runtime and platform contribute to its fingerprint.

```sh
export FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR=/absolute/semantic-model
docker compose -f deploy/protection/compose.yml -f deploy/protection/compose.semantic.yml up --build -d
docker compose -f deploy/protection/compose.yml -f deploy/protection/compose.semantic.yml exec forgedan python -m forgedan.protection.semantic /model
```

The explicit `verify_model` operation rehashes the full bundle every time, including when filesystem metadata appears unchanged. Serving requests check file hashes before first use and file state on subsequent requests. The inference session receives verified model bytes. Operators should make the model directory read-only for the serving account and recreate the runtime process after updating its deployment assets. The backend performs CPU inference with no network calls and keeps original text in process memory while it computes offsets. It produces only bounded spans for the common FORGEDAN detector to consume.

The 1.5.0 development integrity correction changes the backend source fingerprint. Provisioned model bytes and their model SHA-256 remain identical. Generate the new backend pin in the target runtime and save it in the relevant policy or profile. Existing frozen reports remain tied to their original policy and backend, and locally retained archived packages can replay them. Use a newly frozen policy for the corrected backend.

本次完整性修复使显式模型验证每次重新核对文件全部字节，推理请求仍使用已验证模型及文件状态检查。后端源代码指纹随之改变，模型资产及其 SHA-256 保持一致。部署时重新生成后端指纹并保存到相关配置，历史冻结报告保留原模型策略和原归档实现。

## Scope and measured behavior

The backend maps detected people, street addresses, birth dates, account identifiers and similar individual record fields to `personal_field`; credentials to `secret`; email and phone to `email` and `telephone`; card and CVV spans to `payment_card`; government identity, passport, driving license, tax and license identifiers to `government_id`. Generic date, location, organization, age, URL, coordinate, IP and MAC labels are excluded from this model mapping. Their privacy treatment depends on the available contextual policy and deterministic rules.

Input is limited to 100,000 characters, 8,192 tokenizer tokens and 2,048 semantic findings. The detector evaluates overlapping 512-token model windows, including the tail of the input, with 128 tokens of overlap. It uses the most central prediction in each overlap and decodes BIO token spans with a fixed 0.5 mean-confidence cutoff. Offsets must refer to the original Python character sequence, and uncovered non-whitespace characters or malformed token results cause incomplete review. Long documents can therefore require smaller application-owned review units or operator review.

The initial CPU smoke test recognized fictional names in English, Japanese, Chinese, Korean and French and detected a synthetic email and telephone number. A warm short request took about 22–42 ms in that run, after approximately 12.5 seconds of cold model initialization. A separate sample containing a fictional credential-like value was only partially and incorrectly classified by the semantic model. Independent corpus evaluation, category-specific errors, false positives and literal disclosure counts remain necessary before enabling a model-backed release policy in production.

An explicit local integration test checks the verified checkpoint, multilingual name spans and an email appearing beyond the first model window. In PowerShell, run the following from the repository root after provisioning the model.

```powershell
$env:FORGEDAN_TEST_SEMANTIC_MODEL_DIR = (Resolve-Path .\semantic-model).Path
python -m pytest -q tests/test_protection_semantic.py
```

## Research basis and evaluation design

Round eight evaluated the two fixed GLiNER2 PII checkpoints using the same labeled corpora as the existing Horizon policy. The experimental confidence-calibrated and category-limited fusion configurations are measured in the [quality report](protection-quality.md) and reproduced using the [separate offline research tools](../research/protection/GLINER2.md). The independent PII fusion improves credential and government-identity recognition and preserves high precision on that cohort, while recall and complete-span release criteria still fail. The deployed semantic policy continues to use the verified Horizon model and its existing backend pin.

第八轮使用与 Horizon 相同的固定标签，对两款官方 GLiNER2-PII 检查点开展本地离线评测、置信度校准和限定类别融合实验。独立融合评测的凭据、政府身份识别有所改善，仍未通过召回和完整跨度门禁。研究程序与复验记录单独保留，已部署策略继续使用经核验的 Horizon 模型。

Round nine extends the research to [overlapping original-offset windows and fixed category confidence selection](../research/protection/CONTEXT_CALIBRATION.md) and the official [PII-Tracer long-context BIOES checkpoint](../research/protection/PII_TRACER.md). The original eight-token GLiNER2 span limit and the native PII-Tracer taxonomy are preserved in the experiments. The research compares the two architectures and complementary category fusion on sealed development data before independent evaluation. The original deployment continues to use the verified Horizon model.

第九轮增加[原始偏移重叠窗口与类别置信阈值选择](../research/protection/CONTEXT_CALIBRATION.md)，以及官方 [PII-Tracer 长上下文 BIOES 检查点](../research/protection/PII_TRACER.md)。研究保留 GLiNER2 的八 token 实体宽度限制和 PII-Tracer 的原生类别，比较两种架构及互补类别融合，先使用封存开发数据确定候选，再完成独立评测。原部署继续使用经核验的 Horizon 模型。

- Vats et al., EMNLP 2026, evaluated a controlled benchmark of 13,427 records spanning 25 languages, 51 entity types and nine scripts. Their REDACT benchmark varies domain, format, code-switching, co-occurrence and sensitivity. These axes can guide fresh independent evaluation and help diagnose the limitations of rule-only coverage. [REDACT paper](https://aclanthology.org/2026.emnlp-industry.204/)
- OpenAI Privacy Filter is another Apache-2.0 local bidirectional span model, with 1.5 billion parameters and 50 million active per token. Its model card reports 0.926 span F1 on its baseline PII-Masking-300K benchmark and varying recall across languages and contextual tasks. Its training taxonomy and computed metrics differ from the current FORGEDAN gate. [Model card](https://arxiv.org/abs/2608.18274)
- GLiNER uses a bidirectional encoder to recognize arbitrary labeled entities. The multilingual `gliner_multi-v2.1` checkpoint has an Apache-2.0 license and 209 million parameters. It is a candidate for contextual entity extraction with organization-defined labels. [Paper](https://arxiv.org/abs/2311.08526), [model card](https://huggingface.co/urchade/gliner_multi-v2.1)
- GLiNER2-PII provides a newer PII-specific extraction approach with 42 entity classes and character-level boundaries across seven languages. Compare it as a separately pinned candidate using the same frozen labels and measure model load, CPU latency and full-span coverage locally. [Paper](https://arxiv.org/abs/2605.09973), [model card](https://huggingface.co/fastino/gliner2-privacy-filter-PII-multi)
- PII-TRACE evaluates recurring identifiers across multi-turn conversations with span and entity-cluster labels in 13 languages. A future authorized conversation assessment can measure coverage of all mentions within the supplied context window, retaining the existing consent and retention controls. [Preprint](https://arxiv.org/abs/2609.22200)
- Horizon Labs' 141-million-parameter checkpoint supports 29 entity types and more than 30 languages. Its provider reports average redaction F1 of 0.883 on four external Arabic, French, Korean and Turkish datasets for the small v1.1 model; FORGEDAN must measure this artifact using its own independent data and release criteria. [Model card and limitations](https://huggingface.co/Horizon-Labs/pii-redactor-small)
- Presidio's modular recognizers combine language-specific context with detection and normalization. Its language configuration documents the distinct recognizer and NLP-engine capabilities required across locales. [Presidio multilingual design](https://github.com/data-privacy-stack/presidio/blob/main/docs/analyzer/languages.md)
- The OpenPII 1.5M dataset contains 1,636,375 synthetic examples, 19 labels and 30 languages under CC-BY-4.0. It is one training source for the selected model, and can be used as an attributed development resource. Independent evaluation requires samples outside known training and tuning data. [OpenPII dataset](https://huggingface.co/datasets/ai4privacy/pii-masking-openpii-1.5m)
- PIIMB evaluates source-character masking as well as exact entity span/type results. FORGEDAN's separate span diagnostic now reports source-character coverage alongside the frozen case-level report and provides a strict complete-release gate. [PIIMB benchmark](https://huggingface.co/datasets/piimb/pii-masking-benchmark), [local diagnostic](../research/protection/README.md)
