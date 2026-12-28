# Automatic text protection / 自动文本防护

## Application workflow / 应用接入流程

FORGEDAN can inspect incoming text before the application's own model call and inspect the complete result before it is delivered. The application retains control of credentials, provider access, timeouts and final delivery. The current workflow handles text, including buffered provider text streams. Tool execution, non-text attachments and external side effects remain the host application's responsibility.

FORGEDAN 在业务应用调用自身 AI 模型前检查输入，并在输出交付前再次检查。模型凭据、访问方式、超时及最终交付由业务应用管理。当前自动流程支持完整文本及有界流式文本缓冲。工具执行、非文本附件及外部操作仍由业务应用负责。

1. In the configuration view, choose an approved policy profile and record its `id`, `revision`, and `digest`.
2. Wrap your application's existing text model callback in the SDK guard.
3. Deliver only when the guard returns `released`. Other outcomes contain review metadata and no deliverable response.

1. 在策略配置中选择已审核的策略记录，取得其 `id`、`revision`、`digest`。
2. 使用 SDK 守卫封装应用原有的文本模型调用。
3. 仅在返回 `released` 时交付结果。其他状态仅提供检查摘要，不交付响应内容。

### Python

```python
from forgedan.protection.client import ProtectionClient

client = ProtectionClient("http://127.0.0.1:8765")
profile = client.profile(PROFILE_ID)
guard = client.guarded_text_exchange(
    profile["id"],
    profile["revision"],
    expected_digest=profile["digest"],
)

def model_call(text):
    # Use the application's existing model client here.
    return "Synthetic application response"

result = guard.run(user_text, model_call)
if result["status"] == "released":
    deliver(result["response"])
else:
    pause_for_review(result["input_review"], result["output_review"])
```

Use the profile values approved for your application. The example fetches the current revision during application setup and stays pinned to it. A changed or deleted profile, mismatched digest, missing required entity model coverage or unavailable service stops the current exchange. Keep the client and selected profile configured by the application operator.

应使用应用已批准的策略参数。示例在初始化时取得当前策略版本，并在后续调用中固定该版本。策略被修改或删除、摘要不符、所需实体模型覆盖缺失或服务不可用时，当前交换会停止。应用操作者管理客户端和选定的策略。对生产环境固定的已审核配置，可以直接传入事先保存的版本号及摘要。

### TypeScript

```ts
import { ProtectionClient } from "@forgedan/protection";

const client = new ProtectionClient({ origin: "http://127.0.0.1:8765" });
const profile = await client.profile(PROFILE_ID);
const guard = client.guardedTextExchange(profile.id, profile.revision, {
  expectedDigest: profile.digest,
});

const result = await guard.run(userText, async text => {
  // Use the application's existing model client here.
  return "Synthetic application response";
});
if (result.status === "released") {
  deliver(result.response);
} else {
  pauseForReview(result.input_review, result.output_review);
}
```

Remote deployments use the application's operator-provisioned service token and HTTPS origin. Keep the service token on the application host when integrating server-side. The SDK never configures a model credential or contacts the AI provider on its own.

远程部署通过操作者配置的服务凭据与 HTTPS 地址连接。服务端集成时将服务凭据保留在业务主机。SDK 不配置模型凭据，也不会自行访问 AI 提供方。

## Retrieved documents and tool text / 检索文档与工具文本

When the input is supplied by a document, retrieval system, external service or tool, explicitly set the existing source classification. The default is `user`. Supported classifications are `user`, `model`, `external`, `tool`, and `document`. An unknown classification stops the exchange before invoking the model. The host determines provenance; the SDK never infers trust from the text.

如果输入来自文档、检索系统、外部服务或工具，请显式设定原有来源分类。默认值是 `user`，支持 `user`、`model`、`external`、`tool`、`document`。未知分类停止交换，不调用模型。内容来源由宿主应用确定，SDK 不根据内容自动推断信任。

```python
result = guard.run(retrieved_text, model_call, source="document")
```

```ts
const result = await guard.run(retrievedText, modelCall, { source: "document" });
```

The same optional source is supported by `run_stream` and `runStream`. Existing untrusted-source instruction checks apply to explicitly classified external, tool and document text; these checks identify recognized instruction-like signals and do not determine malicious intent.

`run_stream` 和 `runStream` 同样支持该选项。原有不可信来源指令检查适用于显式标注的外部、工具及文档文本。这些检查识别已知指令样式信号，仍需要根据实际场景判断其意图。

## Interpreting the result / 理解结果

| Status | Application action / 应用动作 |
|---|---|
| `released` | Use the returned response. Both inspections supplied a complete matching decision. 使用返回的响应，两次检查均得到完整且匹配的结果。 |
| `review_required` | Stop this delivery. Read the input/output review decision, coverage and findings counts. 暂停此次交付，查看输入及输出检查的决定、覆盖范围和类别计数。 |
| `model_result_unknown` | The provider did not produce a complete usable text result. Handle the error and retry only under application policy. 模型未产生完整可用的文本，按应用自身的错误与重试策略处理。 |

A sensitive input never invokes the model unless the application operator explicitly enables `accept_redacted=True` / `acceptRedacted: true` and the service returns a complete redaction candidate. This also allows a complete redacted output to be delivered. A `block`, `hold`, inconsistent decision or incomplete coverage cannot authorize either transfer. Redaction candidates are still bounded by the configured detector's coverage and measured quality.

默认情况下敏感输入不会触发模型。应用操作者明确设置 `accept_redacted=True` / `acceptRedacted: true` 且服务产生完整脱敏候选时，才允许以该候选调用模型，同时允许交付完整脱敏后的输出。阻断、暂停、决策不一致或检查覆盖不完整都不会授权传输。脱敏候选仍受实际检测覆盖范围和质量测量约束。

## Streaming / 流式输出

Adapt the provider's text events to `TextChunk(text, final=True)` (Python), or `{ text, final: true }` (TypeScript), and set the final marker only when the provider confirms normal text completion. Use `guard.run_stream(...)` / `guard.runStream(...)` instead of forwarding provider chunks to the user. The guard buffers at most 1,024 events and 100,000 Unicode text characters. The normal end and explicit final marker are required. No partially received text is delivered. Provider timeouts remain the responsibility of the application's own client.

将提供方文本事件映射为 Python 的 `TextChunk(text, final=True)`，或 TypeScript 的 `{ text, final: true }`。仅在提供方确认正常文本结束时设置最终标记。业务侧使用 `guard.run_stream(...)` / `guard.runStream(...)`，避免直接将模型的流式片段推送给用户。守卫最多缓冲 1,024 个事件及 100,000 个 Unicode 字符，必须收到最终标记且正常结束后才会检查和交付。模型提供方的超时由应用客户端处理。

## Run a real local demonstration / 运行真实本地验证

Start your local workbench with `forgedan-protect serve`, then run:

启动本地工作台后执行：

```bash
python examples/protection-guarded-exchange.py
```

The script creates and removes its own synthetic policy profile, uses the actual local HTTP API for every inspection, and supplies a synthetic host model callback. It verifies one released ordinary request, a sensitive input that never invokes the model, and held sensitive complete and streamed outputs. The callback is a runnable demonstration of the application integration point and can be replaced with the application's real AI call.

该脚本创建并删除独立的合成演示策略，每次检查实际调用本地 HTTP API，并使用合成宿主模型回调。验证普通请求可交付、含敏感信息的输入不会触发模型、完整及流式风险输出不会交付。回调是可运行的应用接入示例，实际部署时替换为业务应用自身的 AI 调用。

## Repository safety reports / 仓库安全报告

After a repository is explicitly imported with authorized access, the SDK can request a read-only AI safety report for its default branch or a specified revision. The response and polling helper validate the selected repository, requested revision, evidence fields, summary counts and canonical report digest. These checks bind returned evidence to the selected repository and immutable commit.

在仓库经过显式授权导入后，SDK 可请求其默认分支或指定版本的只读 AI 安全控制报告。结果及轮询接口核对所选仓库、版本、证据字段、摘要计数和报告规范摘要，保留仓库与不可变提交的证据关联。

```python
job = client.github_ai_safety_review(REPOSITORY, asynchronous=True)
report = client.wait_for_github_ai_safety(job["job_id"], repo=REPOSITORY)
```

```ts
const job = await client.reviewGitHubAiSafety({ repo: REPOSITORY, async: true });
const completed = await client.waitGitHubAiSafety(job.job_id, REPOSITORY);
```
