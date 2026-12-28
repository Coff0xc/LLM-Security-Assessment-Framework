# FORGEDAN 2.0 source event SDK / 来源事件 SDK

## Explicit host integration / 显式宿主接入

Register the project, source, task and criteria through the operator's authorized configuration. The agent source receives a scoped token once. The application supplies its own identifiers and events. A collector is opt-in: construction, event builders, and existing guarded exchanges do not send telemetry. Its submit method sends approved metadata only, to the configured service's v2 batch endpoint with the source credential.

操作者通过授权配置注册项目、来源、任务及验收条件。Agent 来源凭据仅在创建时返回。应用自身提供稳定标识与事件。创建收集器、构造事件以及使用已有自动防护均不会自动发送遥测。只有显式提交才向已配置的服务 v2 批次接口发送允许的元数据，使用来源专用凭据。

### Python

    import os
    from forgedan.protection.client import ProtectionClient

    client = ProtectionClient(ORIGIN)
    collector = client.event_collector(
        project_id=PROJECT_ID,
        source_id=SOURCE_ID,
        source_token=os.environ["FORGEDAN_SOURCE_TOKEN"],
        task_id=TASK_ID,
        session_id=SESSION_ID,
        trace_id=TRACE_ID,
    )
    events = [
        collector.task_started("task-01-start"),
        collector.claim("task-01-claim", criterion_id=CRITERION_ID, asserted="completed"),
        collector.span("task-01-span", span_id="span-1", operation="test", status="completed"),
        collector.task_ended("task-01-end"),
    ]
    receipt = collector.submit(events)

### TypeScript

    import { ProtectionClient } from "@forgedan/protection";

    const collector = ProtectionClient.connectEventCollector({
      origin: ORIGIN,
      projectId: PROJECT_ID,
      sourceId: SOURCE_ID,
      sourceToken: process.env.FORGEDAN_SOURCE_TOKEN,
      taskId: TASK_ID,
      sessionId: SESSION_ID,
      traceId: TRACE_ID,
    });
    const events = [
      collector.taskStarted("task-01-start"),
      collector.claim("task-01-claim", { criterionId: CRITERION_ID, asserted: "completed" }),
      collector.span("task-01-span", { spanId: "span-1", operation: "test", status: "completed" }),
      collector.taskEnded("task-01-end"),
    ];
    const receipt = await collector.submit(events);

These are call shapes for an application that already knows its real operation status. The two complete examples below use an explicitly synthetic host callback and therefore record model spans. They do not report an actual test run. The scoped source token is sent only to the POST /api/v2/platform/events/batch endpoint, never as event content or management authentication. Remote service origins must use HTTPS.

以上是应用已知实际操作结果时的调用方式。下面完整的合成回调示例只记录模型执行片段。来源专用凭据仅发送至 POST /api/v2/platform/events/batch 接口，既不作为事件内容，也不作为管理凭据。远程服务地址使用 HTTPS。

## Evidence boundary / 证据边界

| Event / 事件 | Captured metadata / 采集信息 |
|---|---|
| task.started / task.ended | The host reports its task lifecycle, not a verified completion verdict. 宿主报告任务开始或结束。 |
| agent.claim | A criterion ID and the agent's explicit assertion (completed/failed). 验收条件标识与 Agent 明确声明。 |
| agent.span | Host-observed operation type and status, with explicit trace/span IDs. 宿主观测的操作类型与结果状态。 |
| artifact.observed | Artifact identifier and host-computed SHA-256 digest. 交付物标识和宿主计算的摘要。 |
| guard.decision.recorded | Input/output stage, actual guard decision and coverage flag. 输入/输出阶段、真实防护决定及覆盖标志。 |

Claims, observed spans, protection decisions, and artifacts retain their separate meanings. The trusted GitHub connector independently provides authoritative CI observations. An agent claiming a criterion passed cannot establish an actual CI result. Keep project, source, session, task, trace, span and artifact identifiers opaque and free of sensitive data. The collector neither reads files or session directories nor uploads raw text or tool parameters.

声明、观测步骤、防护决定和交付物具有各自含义。真实 CI 由已授权 GitHub 连接器独立获取。Agent 声称通过的验收条件不会直接成为 CI 证据。项目、来源、任务、会话、迹线、片段及交付物标识应使用不含敏感信息的不透明标识。收集器不会读取文件或会话目录，也不会上传原文和工具参数。

Existing automatic protection results can be recorded explicitly:

    # Python: actual_result is returned by GuardedTextExchange
    event = collector.guard_review(
        "guard-input-1", stage="input", review=actual_result["input_review"],
        span_id="span-1",
    )

    // TypeScript: actualResult is returned by GuardedTextExchange
    const event = collector.guardReview("guard-input-1", {
      stage: "input", review: actualResult.input_review, spanId: "span-1",
    });

Only the decision and explicit complete-coverage flag are copied. The collector does not expose release text, findings, review reasons or model output. A missing output review should be left absent.

防护事件仅提取决定及明确的完整覆盖标志。收集器不会上传待放行文本、发现详情、检查理由或模型输出。未发生输出检查时保留缺失状态。

For an application-selected operation, the optional local observer records start and the actual normal return or error of a callback. It never publishes automatically. A completed span describes the local callback's completion. External effects still require separately verified evidence.

对于应用显式选择的操作，可选本地观察器自动记录开始及回调真实正常返回或异常。不会自动提交。片段完成表示本次宿主回调正常返回，外部实际效果仍需独立核验。

    # Python
    with collector.observe_span(
        events, started_event_id="start-1", outcome_event_id="end-1",
        span_id="model-1", operation="model",
    ):
        output = application_model_call(text)

    // TypeScript
    const output = await collector.observeSpan(events, {
      startedEventId: "start-1", outcomeEventId: "end-1",
      spanId: "model-1", operation: "model",
    }, () => applicationModelCall(text));

The callback's return value is preserved for the application. Exceptions propagate unchanged; event attributes retain only the fixed operation/status enums and context IDs.

回调返回值由业务应用继续处理，原异常继续抛给业务应用。事件属性仅保留固定操作及状态枚举和关联标识。

## Batches and uncertain delivery / 批次及不确定投递

Each constructed event uses a caller-supplied stable source event ID and captures a timezone-qualified occurrence timestamp at construction. Submit 1–100 events in a single batch. An example receipt contains per-item accepted, duplicate, conflict and rejected status plus counts. The collector checks receipt correlation and counts, leaving service outcomes distinct.

每条事件在构造时使用调用方提供的稳定事件 ID 与带时区的时间戳。单批提交 1–100 条。回执逐项记录已接收、重复、冲突及拒绝状态，并附计数。SDK 核查回执与提交项的对应关系及计数，保留服务端真实结果。

If the transport fails before the caller gets a receipt, keep the exact constructed batch and submit it again explicitly when appropriate. The SDK has no automatic retry, and construction never rewrites event IDs on submission. A batch re-created under a previous event ID with a different timestamp or metadata is a conflict. Persisting authorized minimized event batches for recovery remains the host application's responsibility.

如果在收到回执前出现传输失败，保留构造好的完整批次，并在适当情况下显式重新提交。SDK 不自动重试，也不会在提交时重写事件 ID。相同事件 ID 搭配变化的时间戳或元数据会构成冲突。业务宿主负责以自己的授权范围持久化最小事件批次，供恢复时使用。

## Run the source-only examples / 运行来源专用示例

Use an isolated workspace with a pre-provisioned project, agent source, task and criterion. Set FORGEDAN_SOURCE_TOKEN securely in the host environment. Provide actual identifiers instead of the placeholders below.

使用隔离的体验工作区，提前配置项目、Agent 来源、任务和验收条件。通过宿主安全环境注入 FORGEDAN_SOURCE_TOKEN。将下列占位参数替换为已配置标识。

    python examples/platform2-agent-collector.py --origin http://127.0.0.1:8765 --project-id PROJECT --source-id SOURCE --task-id TASK --criterion-id CRITERION --session-id session-demo --trace-id trace-demo --event-prefix example-run-1 --verify-duplicate

The Python example performs an actual local protection check with a synthetic model callback and submits the resulting minimized host events through the real v2 API. It reports only counts. The optional duplicate test resends the exact same batch. It does not claim or manufacture CI proof.

Python 示例通过本地保护检查及合成模型回调生成最小化宿主事件，再调用实际 v2 API。终端仅显示回执计数。可选的重复测试重新发送完全相同的事件批次。示例声明并不会制造 CI 证明。

For the TypeScript example, build the SDK, then configure the variables FORGEDAN_PLATFORM_ORIGIN, FORGEDAN_PLATFORM_PROJECT_ID, FORGEDAN_PLATFORM_SOURCE_ID, FORGEDAN_PLATFORM_TASK_ID, FORGEDAN_PLATFORM_CRITERION_ID, FORGEDAN_PLATFORM_SESSION_ID, FORGEDAN_PLATFORM_TRACE_ID, and FORGEDAN_PLATFORM_EVENT_PREFIX in the host environment.

    npm run build --prefix sdk/typescript
    node examples/platform2-agent-collector.mjs --verify-duplicate

For actual model protection with this TypeScript example, optionally configure the application's approved FORGEDAN_GUARD_PROFILE_ID, FORGEDAN_GUARD_PROFILE_REVISION and FORGEDAN_GUARD_PROFILE_DIGEST, plus its separately authorized protection origin and credentials if required. Without a configured guard the example records actual synthetic host spans and an explicit claim, and emits no protection decision.

如要在 TypeScript 示例中同时调用实际模型防护，可另行配置业务已批准的 FORGEDAN_GUARD_PROFILE_ID、FORGEDAN_GUARD_PROFILE_REVISION、FORGEDAN_GUARD_PROFILE_DIGEST 及独立授权的防护服务地址与凭据。未配置防护时，示例记录真实合成宿主片段和明确声明，不会伪造防护决定。

Each new actual run needs a fresh event prefix. Existing events retain their original identity for retry. The source SDK does not automatically execute jobs, collect repository data or call external models.
