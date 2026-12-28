# FORGEDAN 2.0 competitive and engineering research / 竞品与工程依据

2026-12-29 · [Architecture](../architecture-2.0.md) · [中文版架构](../architecture-2.0.zh-CN.md)

The review covers twenty products and frameworks named in the operator's research, plus Entire CLI and relevant standards. Each entry refers to official documentation or its official repository; the proposed FORGEDAN design is an engineering inference. Competitors were not installed or benchmarked against each other.

本轮核对用户调研清单中的二十款产品与框架、Entire CLI 及相关标准，依据各产品官方资料或官方开源仓库。FORGEDAN 的落地方案属于工程判断，未部署竞品或开展性能横评。

## 1. Product landscape / 产品能力对照

| Product | Documented mechanism / 官方资料中的机制 | Proposed adoption / 候选落地 |
|---|---|---|
| LangSmith | Online/offline evaluation and sampling of production traces / 生产追踪采样与线上线下评测。[Evaluation types](https://docs.langchain.com/langsmith/evaluation-types) | Versioned evaluators, reference/production dataset separation and explicit coverage / 评测器版本、离线与真实生产证据区分、覆盖范围。 |
| Langfuse | Observation, trace and session models; evaluation annotations / 观察、轨迹、会话与标注。[Data model](https://langfuse.com/docs/observability/data-model) · [Annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues) | Unified linked execution records and reviewed feedback into datasets / 统一执行关联与经过人工复核的数据飞轮。 |
| Arize Phoenix | Tracing, annotations and experiments / 轨迹、标注与对照实验。[Phoenix documentation](https://arize.com/docs/phoenix) · [Trace annotations](https://arize.com/docs/phoenix/tracing/llm-traces/how-to-annotate-traces) | Evidence-linked observation review and controlled experimental datasets / 证据级观测复核及受控对比评测。 |
| Braintrust | Background scoring of traces to detect recurring regressions / 后台运行评分与回退检测。[Online scoring](https://docs.braintrust.dev/online-scoring-quickstart) | Release and production checks reuse versioned evaluators with their own coverage / 版本化评测器与真实覆盖口径。 |
| Galileo | Trace logging, evaluation, experiments and integrations / 轨迹采集、评测、实验与集成。[Overview](https://docs.galileo.ai/what-is-galileo) | Operational integration and evidence-centered quality metrics / 业务接入及证据可追溯的质量指标。 |
| AgentOps | Session capture and execution event visualization / 会话采集及运行事件可视化。[Introduction](https://docs.agentops.ai/v2/introduction) | Task timeline and drill-down into actual operation results / 任务时间线与操作结果定位。 |
| LangWatch | Online evaluation, guardrails and experiments / 在线评测、护栏与实验。[Evaluation overview](https://langwatch.ai/docs/evaluations/overview) | Distinguish realtime decisions, automatic evaluation and reviewed cases / 分开实时判定、自动分析和人工确认案例。 |
| MLflow | Production tracing, async logging and sampling / 生产追踪、异步记录及采样。[Production tracing](https://mlflow.org/docs/latest/genai/tracing/prod-tracing/) | Minimal background telemetry and explicit lost/sampled coverage / 最小化后台遥测，明确采样与缺失。 |
| DeepEval | Model-assisted task completion evaluation of execution traces / 利用执行轨迹分析任务目标与结果。[Task completion](https://deepeval.com/docs/metrics-task-completion) | Candidate criteria and claims, independently verified by evidence / 候选验收项及声明经过独立证据核验。 |
| Ragas | Agent goal accuracy and tool-call metrics / 智能体目标准确性和工具调用指标。[Agent metrics](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/agents/) | Evaluate outcome, operation and evidence separately / 分别评估结果、行为和证据。 |
| AgentEvals | Deterministic and model-assisted trajectory evaluators / 确定性及模型辅助轨迹评测。[Official repository](https://github.com/langchain-ai/agentevals) | Versioned evaluator contracts; no model score automatically establishes task completion / 版本化评测契约，任务必须有实际证据。 |
| LiteLLM | Model deployments, routing, retry/fallback and reliability controls / 模型组、路由、重试与回退。[Router concepts](https://docs.litellm.ai/docs/router/learn/concepts) · [Reliability](https://docs.litellm.ai/docs/router/learn/reliability) | Versioned provider registry, destination re-authorization for every attempt and durable budgets / 版本化模型目录，逐次出域核查及持久化预算。 |
| Portkey | Reusable gateway configurations and deterministic request guard checks / 可复用配置及确定性请求校验。[Configurations](https://portkey.ai/docs/aigw/product/ai-gateway/configs) | Separate model/route configuration from pinned protection policy / 分离模型配置与固定防护策略。 |
| NVIDIA NeMo Guardrails | Multi-stage application and external-system protection / 输入、检索、执行及输出等分阶段治理。[Architecture](https://docs.nvidia.com/nemo/guardrails/latest/about-nemo-guardrails-library/how-it-works) | Explicit source and stage decisions, context-aware runtime authorization / 显式来源、阶段判定及上下文授权。 |
| Cloudflare AI Gateway | Prompt/response evaluation with configured actions and logging / 请求与响应检查、动作配置与日志。[Guardrails](https://developers.cloudflare.com/ai-gateway/features/guardrails/) · [Logging](https://developers.cloudflare.com/ai-gateway/observability/logging/) | Guard input/output before release, capture minimal decision records, test actual streaming guarantees / 双向检查、最小决策事件及实际流式完整性验证。 |
| Amazon Bedrock AgentCore | Tool boundary policies and online/on-demand/batch evaluation / 工具授权边界和多模式评测。[Policy concepts](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-core-concepts.html) · [Evaluation types](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations-types.html) | Split realtime enforcement from sampled asynchronous deep analysis / 实时策略执行与抽样深度分析分流。 |
| Invariant Guardrails | Public product materials describe contextual restrictions on tools and data flow / 公开产品资料描述工具与数据流上下文规则。[Official overview](https://invariantlabs.ai/guardrails) | Bind allowed operations to current project, task, scope and authorization / 操作与项目任务、范围和实时授权绑定。 |
| CodeRabbit | Issue tracker and PR validation with successive review / 工单、PR 验证及后续提交审查。[PR validation](https://docs.coderabbit.ai/issues/pr-validation) | Relate requirements to actual commits and re-verify stale results / 需求与准确提交关联、结论失效与复验。 |
| Qodo | Review using linked ticket context and actionable results / 工单上下文与可操作审查结果。[Ticket integrations](https://docs.qodo.ai/integrations/ticketing-integrations) | Criteria-level evidence matrix and prioritized suggestions / 验收逐项证据矩阵及修复优先级。 |
| Greptile | Repository-context review and event-triggered workflows / 仓库上下文审查及事件触发。[Introduction](https://www.greptile.com/docs/introduction) · [Quickstart](https://www.greptile.com/docs/quickstart) | Authorized repository selection and version-bound automatic analysis / 授权项目选择及版本绑定的自动分析。 |
| Entire CLI | Session-to-commit checkpoint links / 会话与提交 checkpoint 关系。[Overview](https://entire.com/gh/entireio/cli/files) | Import an explicitly authorized minimal manifest to associate task and delivery / 显式授权的最小清单，将任务过程和交付物关联。 |

## 2. Engineering and evaluation basis / 工程与评测依据

| Source / 来源 | Design implication / 设计结论 |
|---|---|
| [OpenTelemetry trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) · [OTLP](https://opentelemetry.io/docs/specs/otlp/) | Preserve trace/span identity and event relationships; validate ingestion completeness. / 保留轨迹及父子关系，明确采集完整性。 |
| [OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md) | Use opt-in content capture and explicit fields instead of logging entire client objects. / 原文需显式授权，拒绝任意对象序列化。 |
| [CloudEvents specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md) | Use explicit source and event identity with schema version; project authorization remains a distinct concern. / 使用明确来源、事件标识和版本，独立核查项目授权。 |
| [SQLite WAL](https://www.sqlite.org/wal.html) · [Transactions](https://www.sqlite.org/lang_transaction.html) | Local single-host durable queues need short writes, contention handling and transaction boundaries. / 同机 SQLite 持久化、短写事务以及争用处理。 |
| [GitHub webhooks](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) · [Failed delivery handling](https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries) | Signed bounded ingress, idempotent scheduling and explicit authorized gap recovery. / 签名接入、幂等调度和授权范围内的缺失补偿。 |
| [Judging LLM-as-a-Judge](https://arxiv.org/abs/2306.05685) · [Position bias study](https://arxiv.org/abs/2406.07791) | Published judge studies identify evaluation biases. Require evidence-linked validation, independent references and uncertainty instead of treating scores as proof. / 研究记录评判偏差，采用证据引用、独立参考和不确定性。 |
| [SWE-bench](https://arxiv.org/abs/2310.06770) | Real issue/PR tasks provide a reference for task-specific engineering evaluation. FORGEDAN must verify each declared acceptance condition with the relevant evidence rather than infer completion from a generic score. / 从真实需求与交付物构造任务验收，以相关证据核对逐项要求。 |

All product mechanisms above were derived from public official materials. Their adoption in FORGEDAN is conditional on implementation tests, deployment privacy boundaries and pilot results.

上述来源用于架构选择。FORGEDAN 实际功能、覆盖、模型判定以及性能必须在独立测试和真实试点中验证。

## 3. Three detailed parallel studies / 三项并行专题

- [Unified event model and persistent orchestration / 统一事件与持久化编排](forgedan-2.0-notes/event-data-and-orchestration.md) — Project/task/trace relationships, authorized capture, SQLite leases, idempotency, recovery, exact GitHub/CI evidence and staged migration.
- [Inference and runtime governance / 统一模型中心与运行时治理](forgedan-2.0-notes/inference-and-runtime.md) — provider contracts, destination checks, budget reservation, synchronous and asynchronous paths, structured claims, and verification.
- [Operator product and UX / 操作人员产品体验与信息结构](forgedan-2.0-notes/operator-product-and-ux.md) — user roles, task acceptance, lifecycle and staged navigation, with pilot verification criteria.

The detailed Chinese research notes retain source-specific reasoning and candidate specifications. The bilingual architecture integrates the common decisions.

详细中文研究记录保留官方资料及各专题的候选设计。统一本轮决定以中英文总体架构规格为准。

## 4. Design experiment / 架构设计实验

The isolated SQLite feasibility check reproduced seven passing cases twice, including actual competing processes, recovery with lease fencing and ten synthetic exact-CI identity conditions. It is a design validation result; production services were not changed by the experiment.

独立 SQLite 合成实验两次复验七项观察一致，覆盖实际 Worker 进程竞争、租约恢复及十个精确 CI 证据场景。实验属于架构设计验证，生产服务未因实验改动。

[Script / 复验脚本](../../research/platform2/verify_event_orchestration.py) · [Actual result / 真实结果](../../research/platform2/results/sqlite-feasibility-2026-12-29.json)。
