# FORGEDAN 2.0 · 统一事件、执行上下文与任务编排研究

**状态：架构候选方案，尚未实现。**
**范围：单机模块化单体、授权自动采集、持久化任务、证据及 GitHub/CI 关联。**

本记录依据当前 FORGEDAN 源码和产品方官方资料。未部署竞品进行性能横评，未读取私人 Agent 会话、其他账户信息及未授权的代码，不修改当前产品代码。外部产品事实与本项目候选设计分别描述。

## 1. 建议先交付的主链路

~~~mermaid
flowchart TD
  S["项目与来源授权"] --> A["SDK / 显式文件导入 / GitHub webhook"]
  A --> I["校验、最小化、来源归属"]
  I --> X["统一事件与持久 Job · 同一事务"]
  X --> W["独立 Worker"]
  W --> C["任务、轨迹、提交及证据关联"]
  C --> E["规则核验 / 可选 AI 候选提取"]
  E --> F["版本化 Evaluation、Finding、Incident"]
  F --> V["可复验验收报告"]
  G["业务模型请求"] --> H["快速同步保护"]
  H --> D["允许 / 脱敏 / 暂停 / 拒绝"]
  H -. "最小化保护决定事件" .-> X
~~~

- 同一主机的 SQLite 是首期真实事件和任务队列。事件、作业和必要的领域投影经短事务原子提交；独立 Worker 领取持久化 Job。用户任务 Task 与机器作业 Job 生命周期分开。
- 实时模型请求继续使用当前同步防护引擎，不等待后台仓库收集、推理或报告生成。异步评估附加证据和建议，不回溯改变已经发生的业务动作。
- Project、Session、Task、Trace、Span、Event、Evidence、Claim 以带项目范围的明确关联构建时间线，保留来源、授权、覆盖、版本及未关联状态。
- GitHub 通知只触发后续采集。用户任务验收以获授权并与确切仓库身份、提交、检查运行及尝试次数相符的事实为依据。
- 优先使用现有 Flask 与保护引擎。SQLite 同机部署与短写事务符合首期目标，验证实际负载后再决定 PostgreSQL、通知通道等扩容。暂不引入分布式消息总线或多服务拆分。

## 2. 1.5 已有能力与架构缺口

以下基线来自当前源码，包括正在交付的 1.5 仓库风险与自动防护批次。2.0 设计并不是当前已上线功能。

| 现有代码与机制 | 可复用 | 待补齐 |
|---|---|---|
| [server.py](../../../forgedan/protection/server.py) Flask 路由、本机/服务级授权、Bearer/CSRF、现有业务 API | 入口校验和已有 API 的兼容 | Project 级身份授权、来源凭据绑定、统一事件 API |
| [storage.py](../../../forgedan/protection/storage.py) SQLite ReceiptStore、任务/检查别名、回执摘要、策略 CAS | 最小化审查结果、版本冲突保护 | 以新领域模型关联评估和已授权证据；旧回执不能反向还原原始输入 |
| [profiles.py](../../../forgedan/protection/profiles.py) 配置 revision、digest 和策略变更事件 | 策略版本校验 | 完整不可变的新版本策略快照。旧历史事件只保存 revision/digest 等元数据 |
| [core.py](../../../forgedan/protection/core.py) 按提交 observations/policy 验证事实、时效、来源、记忆、恢复、预算和覆盖 | 确定性核验器 | 将多源真实观察安全规范化后构造现有核验输入，保持未知判定 |
| [github_events.py](../../../forgedan/protection/github_events.py) 1 MiB payload 限制、原始 body 签名、事件/action 筛选、注册仓库数字身份检查、最小字段 | Webhook 安全入口 | 来源/项目归属、内容冲突记录及与 Job 的原子入队 |
| [github_registry.py](../../../forgedan/protection/github_registry.py) 仓库授权、可保存审查回执、delivery ID 去重收件箱 | 仓库身份及事件线索 | 持久队列、自动触发、补偿和项目作用域 |
| [github_review.py](../../../forgedan/protection/github_review.py) 精确提交缓存与源码证据、当前仓库风险报告 | 限界只读获取、证据摘要/复验 | repository ID + exact SHA 关联 Evidence、Evaluation 和业务 Task |
| [gateway.py](../../../forgedan/protection/gateway.py) 及 Python/TS SDK 模型调用前后保护，包括有限流式检查 | 宿主主动执行的同步防护 | 用户授权的最小事件发射器和生产时间线 |
| [feedback.py](../../../forgedan/protection/feedback.py) 和现有冻结评测 | 授权标注、评测结果和发布门禁 | 生产发现经授权、去标识、人工核验后加入候选样例；独立留出集继续隔离 |

**源码核实的工程局限：**

1. 服务启动时对回执/配置、记忆、应用配置、反馈及 GitHub 注册表分别建立 SQLite 文件。目前不存在跨业务模块的统一事务或关联键。
2. GitHubRegistry 收件箱以 delivery_id 为主键，保存有限仓库/事件/action/SHA/resource_id/status/服务观察时间/URL，保留最近 1,000 条。收件箱没有自动 Job，删除旧行后不能依赖旧表实现历史窗口外的永久去重。
3. GitHubReviewJobs 使用进程内 ThreadPoolExecutor，两个执行线程、最多四个活跃 Job、完成/失败结果约 30 分钟清理，另有数量上限。进程结束会丢失未完成状态，显式保存的完成回执另存数据库。
4. ReceiptStore 有意将 task 与 check 标识换成带密钥别名，保存状态、统计和轴，移除原始声明、主体、输入、证据和值。迁移能够保留回执和已存在别名，但不可能补出原始会话、目标或证据。
5. 当前服务身份控制以本机或服务级 bearer 为主。项目/来源级权限需要新建，不能以现有单一服务密钥推论多租户隔离已经实现。

## 3. 官方架构参照

| 产品/规范 | 已核实事实 | FORGEDAN 采用的候选设计 |
|---|---|---|
| OpenTelemetry | Trace/Span 标识、父子关系、Links；上下文传播与遥测导出分别处理；OTLP 有接收和部分拒绝语义 | 使用标准 Trace/Span 外部标识及受限属性，关联跨服务行为；采样/丢失/未解析父链记录 coverage。遥测本身不足以证明外部业务效果。[Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) · [OTLP](https://opentelemetry.io/docs/specs/otlp/) |
| CloudEvents | 以来源和事件 ID 的组合区分事件和重发 | 采用 source/id/type/version 等封装思想；另行验证 Project scope、来源身份及审计语义。首期可用受限内部 envelope，完整协议兼容留到独立验证。[CloudEvents Specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md) |
| Langfuse | observation 属于 trace，session 可聚合多个 trace；评价记录能挂接轨迹/观察/会话；可在导出前遮蔽敏感属性 | 沿用结构化观察与评价关系，但增加显式业务 Task、Claim、Evidence。结合发送前数据最小化，避免把日志、评价分数或模型响应视为安全结论。[Data Model](https://langfuse.com/docs/observability/data-model) · [Scores](https://langfuse.com/docs/evaluation/scores/data-model) · [Masking](https://langfuse.com/docs/observability/features/masking) |
| LangSmith | 在线评估支持运行数据的过滤、抽样、回填和候选失败样本整理；Agent Server 的数据层区分持久保存与 Worker 临时通信 | 为 evaluator 定义触发规则、预算、版本和样本选择依据。重要保护决策和任务验收证据不能因性能遥测采样而静默丢失。未来通知总线只提示有作业，真正状态仍由权威存储保存。[Evaluation Types](https://docs.langchain.com/langsmith/evaluation-types) · [Online Evaluators](https://docs.langchain.com/langsmith/online-evaluations-llm-as-judge) · [Data Plane](https://docs.langchain.com/langsmith/data-plane) |
| Arize Phoenix | 应用执行可使用 instrumentors/exporters 表达模型、工具、检索步骤并组织到项目和会话；可对观察对象标注，形成失败运行样本 | 借鉴自动采集、人工复核和评测候选链路，人工标注与模型评价分别留有来源；生产失败样本须经授权最小化后才能进入评测候选集。[Instrumentation](https://arize.com/docs/phoenix/tracing/how-to-tracing/setup-tracing) · [Annotations](https://arize.com/docs/phoenix/tracing/llm-traces/how-to-annotate-traces) · [Phoenix](https://arize.com/docs/phoenix) |
| Entire CLI | 通过 checkpoint 标识和 Git commit trailer 关联会话与代码提交；checkpoint 持久化可能使用专用 refs/branch；官方有共享、内容保留与历史删除的隐私说明 | 借鉴稳定 checkpoint 与交付关联。只接受用户显式授权项目中的最小 manifest；使用授权 GitHub 证据核对准确 SHA。首期不自动读取私人 agent transcript、不安装 hooks 或推送记录。[FAQ](https://docs.entire.com/faq) · [Sessions and Checkpoints](https://github.com/entireio/cli/blob/main/docs/architecture/sessions-and-checkpoints.md) · [Security and Privacy](https://github.com/entireio/cli/blob/main/docs/security-and-privacy.md) |
| SQLite 与事务消息模式 | SQLite 可以并发读，但只有一个活跃写事务；WAL 适用同一主机上的进程。事务发件箱解决状态提交与通知的原子边界，重复消费仍须幂等 | 单一权威 SQLite 事件/作业表，让事务提交确认与入队一致。未来接入外部队列时添加 outbox/idempotent consumer，不在两个系统之间无保护双写。[SQLite Transactions](https://www.sqlite.org/lang_transaction.html) · [WAL](https://sqlite.org/wal.html) · [Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) |

以上不是竞品性能横评。其机制可以启发本项目架构，但部署成本、当前版本功能支持、采集覆盖、数据生命周期和实际用户价值仍须实测。遥测模型可以为证据关联提供结构，却不能代替独立来源、当前授权、业务验收条件及确切交付物。

## 4. 模块化单体首期边界

| 模块 | 职责与依赖 |
|---|---|
| Project & Access | 项目/工作空间、角色或服务身份、采集源注册、绑定仓库及环境，访问规则统一执行 |
| Ingestion | SDK/self-hosted adapter、GitHub webhook、显式导入。校验、最小化、原子入库和调度，不执行耗时模型分析 |
| Timeline | Session/Task/Trace/Span/Event 投影、来源关系、时序及 coverage |
| Orchestration | 类型化 Job、Lease、重试、checkpoint、结果及执行审计 |
| Evidence & Verification | Evidence、Artifact、Claim、Evaluation、可复验绑定和来源校验，调用已有 core 与 GitHub 能力 |
| Analysis | 受控模型候选任务提取和解释、结构验证及确定性核验 |
| Findings & Incidents | 问题发现、稳定指纹聚合、分派、状态迁移、关闭和复验 |
| Runtime Gateway | 同步快速护栏，经过最小化的保护决定记录到事件链 |

Flask API 与独立 Python Worker 共用本机 SQLite 逻辑数据库，同一部署边界内模块通过领域服务和仓储接口协作。工作进程的本地通知只是唤醒机制，真实任务状态在 DB 中。同步模型保护路径只经过必要的快速策略检查，后台数据关联和深度分析不阻塞业务请求。

对安全审计要求强确认的业务，宿主可选策略要求快速保护事件取得持久化确认；若无法记录则显式表示治理证据缺失或按策略暂停。普通诊断遥测可异步发射并记录 dropped/coverage。后台工作完成后不能修改已经发生的同步动作或补写虚假的执行记录。

## 5. 统一 Project / Session / Task / Trace / Event 模型

~~~mermaid
erDiagram
  WORKSPACE ||--o{ PROJECT : owns
  PROJECT ||--o{ DATA_SOURCE : authorizes
  PROJECT ||--o{ AGENT : registers
  PROJECT ||--o{ SESSION : groups
  PROJECT ||--o{ TASK : defines
  SESSION }o--o{ TASK : covers
  TASK }o--o{ TRACE : relates
  TRACE ||--o{ SPAN : contains
  PROJECT ||--o{ EVENT : receives
  EVENT }o--o| SPAN : observed_on
  EVENT ||--o{ EVIDENCE : yields
  EVENT }o--o{ ARTIFACT : references
  TASK ||--o{ CLAIM : states
  TASK ||--o{ REQUIREMENT_VERSION : requires
  CLAIM }o--o{ EVALUATION : checked_by
  EVALUATION }o--o{ EVIDENCE : cites
  EVALUATION }o--|| POLICY_VERSION : pins
  EVALUATION ||--o{ FINDING : records
  INCIDENT }o--o{ FINDING : groups
~~~

此图为逻辑关系，首期用链接表表示 Task/Session、Task/Trace、Claim/Evaluation、Evaluation/Evidence、Incident/Finding，避免仅依据交互会话同名、时间相近或文本相似制造确定关联。Event 可没有会话、轨迹或任务；允许后续解析，缺失时明确显示未关联。

| 对象 | 候选字段 | 身份/时态约束 |
|---|---|---|
| Workspace / Project | scope IDs、名称、状态、保留配置和策略引用 | 服务端分配 scope，权限来源独立 |
| DataSource | source id、project id、kind、外部来源绑定、允许事件类型、授权修订、撤销状态 | SDK key 或 GitHub installation/account/repository 数字身份独立 |
| Agent | 项目内 Agent id、别名、类型、部署与版本 | 显示名称可变，不作全局身份 |
| Session | 项目内 session id、来源、外部 ID 别名、开始/结束/捕获范围 | 不知结束则保持开放，不能以闲置时间证明成功 |
| Task / RequirementVersion | task id、业务发起人、需求摘要或受控引用、需求及验收标准版本、状态 | AI 提取先标候选；批准、修改后形成新版本并触发适用性重新核对 |
| Trace | 内部 trace key、source id、OTel TraceId、开始/结束、覆盖范围 | 外部标识在项目/来源内使用，跨项目同 ID 无关联意义 |
| Span | trace key、SpanId、parent ref、kind、开始/结束、状态及最小 attributes | 父链可晚到或缺失，Links 只记录因果线索、不合并 trace |
| Event | event id、schema version、来源 event key、type、发生与接收时间、认证归属、规范化摘要、可选 task/trace/span 引用、最小 data | 追加事实；重复返回既有结果，冲突保留待确认；内容删除受保留策略约束 |
| Artifact | artifact id、来源事件/版本、确切内容摘要、大小、受控存储引用、访问规则 | 文件名不是内容身份；不自动执行、解压或上传任意数据 |
| Claim | claim id、task/requirement version、声明主体、谓词规范表达或受控引用、来源、声明时间、上下文 | 待验证陈述不自动成为事实 |
| Evidence | evidence id、观察类型、source event/artifact/trace links、subject/field及可比较值、等级、observed/verified时刻、coverage、适用版本与摘要 | 签名/摘要保全记录，不等于实际授权或事实证明；来源能力、时效和版本限定适用性 |
| PolicyVersion | policy id、revision、不可变规范配置和摘要、批准记录 | 每轮 Evaluation 固定版本；实时执行另校验当前授权 |
| Evaluation | evaluation id、task/claim、evaluator kind/version、policy version、输入快照摘要、evidence 集、as_of、coverage、结论解释 | 区分对照输入、候选理解和实际验证结果，可复验 |
| Finding | finding id、评估、规则、适用对象、待确认状态、优先级和证据链接 | 每轮评估保存版本，可聚合同类问题，不覆盖历史 |
| Incident | incident id、项目、关联发现、负责人、状态/版本、整改及复验引用 | open/acknowledged/remediating/resolved/reopened 等受控迁移；关闭有版本匹配证据与权限审核 |

**身份与事实的纪律：**

- 所有业务关联使用 workspace_id/project_id 复合范围。建议内部 project_id 为全局唯一的服务端分配 ID，表间同时校验其所属工作空间外键；如果具体实现不提供全局唯一的 project_id，主键、唯一键和索引中的项目范围需包含 workspace_id。DB 外键、授权仓储、任务领取与查询、导出和界面共同落实隔离。不能仅靠浏览器筛选。
- 外部 source/repository/Agent session ID、GitHub delivery 和 run ID、OTel TraceId/SpanId 不授予访问权。服务端把已绑定来源映射到内部 opaque ID。不同项目出现相同外部标识不能自动关联。
- Event 的 occurred_at、received_at 分开记录；服务接收顺序可提供持久化入库序号，来源序列作为额外线索，不假设跨进程时钟完全准确。
- Evidence 记录 observed_at、verified_at、有效期、授权修订及适用 commit/资源版本。新证据允许重评和失效旧结论，但不覆盖历史观察。
- 来源等级例如 self_reported、collector_observed、verified_external、operator_attested。工具被调用和实际操作效果发生是不同事实，均需按具体判定范围核对。模型结论、遥测、静态源码与真实运行时观察的可信度也须区分。
- Statement/value 使用受限的安全规范标量或项目/用途/键版本一致的带密钥比较值。不默认保存原文或把普通哈希视作匿名化。没有可准确比较的值就保持未知。
- 领域判定采用已证实、已否定、部分证实、证据不足、待人工复核、不适用等明确状态。同时分别记 coverage 和 job state。采集成功、模型评分以及流水线单个绿色状态不自动提升为验收通过。

## 6. Event Envelope 与授权采集

候选版本 schema_version=1 的示意内容（以下为合成记录，当前尚无此接口）。

~~~json
{
  "schema_version": 1,
  "source_event_id": "example-01",
  "type": "task.claim.declared",
  "occurred_at": "2026-12-29T08:00:00Z",
  "correlation": {
    "task_external_id": "request-7",
    "session_external_id": "session-example"
  },
  "data": {
    "subject_alias": "build-result",
    "predicate": "tests_passed",
    "claimed_value": true
  }
}
~~~

服务独立验证并绑定 project/source principal、授权修订、接收时间、内部 event id、来源认证状态、去重键和规范化摘要。请求内的名称、project/source/authority 字段不能自行授予访问。来源合法但关联身份尚未解析，先保留等待关联状态。

### 6.1 首期事件与最小字段

| 事件 | 最小载荷 | 数据边界 |
|---|---|---|
| task.requested / task.revised | 用户批准的需求摘要或受控引用、版本、主体别名 | AI 提取目标须标候选，不默认存原稿 |
| agent.session.opened/closed | 授权采集来源、会话别名、Agent、时间及捕获状态 | 未知结束状态保持 open |
| trace/span observed | trace/span/parent ID、时间、kind、状态、耗时、token 计数等白名单字段 | 记录采样、丢失或父链缺失的覆盖限制 |
| model.protection.decision | 规则版本、阶段、真实决定、覆盖、发现分类计数、耗时及关联 | 无提示词、响应正文和秘密值 |
| tool.outcome.observed | 工具别名、操作类、授权范围、状态、结果摘要或证据引用 | 工具自报成功不等于外部效果证实 |
| task.claim.declared | Claim 主体字段、规范值、关联任务及版本 | 仅表示声明，待独立验证 |
| git.commit.observed / git.task.linked | 仓库数字 ID、exact SHA、授权 checkpoint/task manifest 来源及声明者 | 关系附 explicit/verified/proposed 等来源状态 |
| github.event.received / ci.run.observed | delivery、仓库数字 ID、SHA、event/action、run/resource ID、attempt、状态及观察时间 | webhook 后续授权复核 |
| artifact.created / artifact.inspected | 摘要、类型、保护结果、版本/提交、存储策略 | 原件需明确许可才保留 |
| evaluation.finished / incident.transitioned | 版本、来源摘要、判定及证据、操作主体 | 状态变化须保留审计，不能凭模型评分自动通过 |

### 6.2 候选 HTTP 契约

路由名称仅为设计草案。老版 /api/v1 路由照常兼容；新 API 在版本化契约冻结后实现及测试。Project 和来源的项目级角色检查须由服务端执行，路径参数只是资源选择条件。

| 候选操作 | 输入/输出约束 |
|---|---|
| POST /api/v2/projects/{project_id}/sources | 项目操作员注册授权来源、capture policy、允许事件类型；返回来源标识及明确权限范围。长期服务凭据单列生命周期 |
| POST /api/v2/projects/{project_id}/events/batch | 项目范围的授权 SDK 或 adapter 提交有限数量结构化 Event；响应逐条 accepted/duplicate/rejected、event_id、已创建的 Job 引用与受限错误分类。只在事务持久化后确认 |
| POST /api/v2/projects/{project_id}/tasks | 建立任务、显式验收条件或待确认提取候选、需求版本及关联来源 |
| GET /api/v2/projects/{project_id}/tasks/{task_id}/timeline | 返回按范围分页的已关联事件/Span/Evidence、来源、覆盖和未解析关系摘要 |
| GET /api/v2/projects/{project_id}/jobs/{job_id} | 可持久查询作业状态、阶段、attempt、有限错误分类、可授权读取的结果引用 |
| GET /api/v2/projects/{project_id}/tasks/{task_id}/acceptance | 按目标版本/交付版本返回任务验收结论、具体 Claim/Evidence、未知与矛盾状态 |
| POST /api/v2/projects/{project_id}/evaluations/{evaluation_id}/replay | 授权选择已有不可变输入和规则版本复验；如改用新版本则生成不同评估，不覆盖原结果 |

对同 source_event_id 同摘要返回 duplicate，不生成新 Job。身份、项目/来源授权及同键不同摘要的错误分别有明确状态；队列容量、暂时性存储争用、不可重试格式错误分别提供可解释响应。批接受语义需显式，SDK 对未确认事件按相同来源 ID 重发并处理被拒绝的条目。若未来声明 OTLP 兼容，另使用其标准协议和部分接受语义，避免混用本内部 endpoint 契约。

### 6.3 数据接入阶段

**首期：** 以 SDK/宿主应用发射轻量业务事件和现有 webhook 为主要入口。支持用户明确选择的项目内最小任务/会话 manifest 导入，由授权来源绑定项目。自动采集以部署方已明确注册的资产、数据类别、时间与目的为准，无需用户重复填写格式。

**后续标准追踪适配：** 优先从受明确授权的 exporter 或本地 Collector 收取 OTel 跨服务轨迹。映射标准 trace/span/parent/link，不复制所有第三方 span attributes。OTel 官方 GenAI 语义字段明确可能包含敏感输入与输出，安全说明也明确采集者负责最小化与获得必要授权。因此限制字段类型、长度、内容和捕获政策修订，并保留丢失/采样/失败范围。真正的 OTLP endpoint 要遵循标准成功、部分接受和重试语义；首期自有事件 endpoint 只能称为内部事件 API。[Gen AI Attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/) · [Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/) · [OTLP](https://opentelemetry.io/docs/specs/otlp/)

**Agent/Coding 导入：** 借鉴 Entire 稳定 checkpoint 与 Git 交付关联。仅接纳授权项目中显式导出的 checkpoint/会话 ID 别名、exact commit SHA、事件时刻、批准摘要与 artifact hashes。通过已授权仓库核对 commit 真实归属。首期不遍历用户机器中私人 Codex/Claude/Cursor 历史、全局日志或其他项目，也不自动安装 Git hooks、修改 Agent 配置、推送 session/checkpoint 或上传原始对话。Entire 官方隐私说明指出共享 checkpoint 及历史残留应由操作者管理，该经验应落实为最小化、独立保留权限和明确删除策略。[Entire Security and Privacy](https://github.com/entireio/cli/blob/main/docs/security-and-privacy.md)

## 7. 持久化任务编排

### 7.1 SQLite 首期存储

新建版本化 v2 业务 SQLite 文件。Event、核心投影、Job、StepResult、Evaluation/Finding/Incident 和连接器 cursors 处于同一逻辑 DB，以短事务保证事实和任务一致。经授权保留的独立加密文件对象先安全暂存，事务最终引用，由专门的孤儿清理与恢复机制管理。旧 1.5 独立存储通过兼容接口或显式迁移使用，不把跨文件双写当作原子事务。

SQLite 使用本机文件系统、候选 WAL 模式、每连接外键开启、明确 busy 等待及退避；需要审计持久化承诺时，建议 FULL 同步设置经断电/进程故障测试验证。写事务内只做短时本地 SQL 操作，不等待模型、GitHub、下载或大型哈希。不把 WAL 数据库部署到跨主机共享网络文件系统，因为 WAL 要求同机共享状态且 SQLite 同时只有一个活跃写事务。[SQLite Transactions](https://www.sqlite.org/lang_transaction.html) · [WAL](https://sqlite.org/wal.html)

候选表及主要约束（是设计规格，不是已执行 DDL）：

| 表 | 主键、唯一键、重点索引 |
|---|---|
| events | (project_id,event_id)；(project_id,source_id,source_event_id) 唯一；规范 digest；(project_id,received_at,event_id) |
| event_tombstones | 项目/来源及去重摘要、接收标记、保留期；不保存原文 |
| tasks/traces/spans | 项目复合外键；(project_id,source_id,external_id) 作用域映射；未解析关系队列 |
| jobs | (project_id,job_id)；(project_id,idempotency_key) 唯一；(state,available_at,priority,project_id)、(state,lease_expires_at) |
| job_attempts | (project_id,job_id,fence)；owner、开始/结束、error_code、恢复原因 |
| job_step_results | (project_id,job_id,step_key,input_digest) 唯一；结果引用、完成时间 |
| evidence | (project_id,evidence_id)；来源、仓库/commit、subject/field 及观察时刻索引 |
| evaluations | (project_id,evaluation_id)；逻辑评估输入摘要/evaluator version/policy version 唯一 |
| incident_transitions | (project_id,incident_id,transition_sequence)；操作主体、依据、新目标评估 |
| connector_cursors | (project_id,source_id,stream_key)；授权修订、游标和补偿窗口 |
| schema_migrations | migration version、checksum、applied_at、工具版本 |

初期可启动独立 Worker 进程，实际执行并发按 DB 配额配置。进程内通知仅提示有工作，掉线后依赖 DB 扫描与租约进行恢复。未来根据写竞争、负载和多主机部署需要迁移 PostgreSQL 或引入通知系统，仍保留领域幂等键、事件模型和证据绑定。

### 7.2 事务入队与去重

接收后首先完成数据大小、签名、来源/项目授权和 schema 验证，规范化最小 data，计算有版本且以项目隔离的摘要/去重键。随后执行：

~~~text
BEGIN IMMEDIATE
  若来源事件键不存在：
      INSERT event
      INSERT job (dedupe from project + event + trigger_type + trigger_version)
  若已存在且规范摘要相同：
      返回已有接受结果
  若已存在但规范摘要不同：
      不覆盖旧事件，留下来源冲突及最小审计记录
COMMIT
~~~

HTTP 接收成功确认在提交后发出。响应丢失时重发原 ID，得到相同接收结果。事件过期后在明确期限内保留最小去重 tombstone，不能声称无限期防重复。初期只使用 DB 内任务队列；如果后续需要外部通知，新增事务 outbox 行并在事务外派发，消费者仍按幂等键处理。[Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

### 7.3 领取、租约和 fencing

~~~mermaid
stateDiagram-v2
  [*] --> queued
  queued --> leased
  leased --> succeeded
  leased --> retry_wait
  retry_wait --> queued
  leased --> dead_letter
  queued --> cancelled
  leased --> cancelled
  retry_wait --> cancelled
  dead_letter --> queued: 显式授权重跑
~~~

用户 Task 与 Job 独立，一个业务任务可能经历多次收集、评估和复验。现有 1.5 的 queued/running/completed/failed 可以提供兼容投影，新内部状态保留等待重试、许可失效、死信和取消。

Job 至少保存 kind、schema_version、项目、触发事件、授权修订、幂等键、不可变参数引用、priority、available_at、created_at、attempt/max_attempts、lease_owner、lease_expires_at、heartbeat_at、单调递增的 fence、checkpoint refs、结果引用及受限 error code。队列不得保留原始凭据、提示词、模型输出或用户文件。

**领取伪代码**

~~~text
BEGIN IMMEDIATE
  选出已到 available_at 且满足项目/全局并发约束的 queued job
  条件更新：
      state=leased
      lease_owner=worker_id
      fence=fence+1
      attempt=attempt+1
      lease_expires_at=deadline
  WHERE project/job 匹配 AND state=queued AND available_at<=now
  INSERT 对应 attempt 记录
COMMIT
~~~

成功取得 lease 后才开始事务外 I/O。长操作用短 CAS 心跳续租，必须匹配 project/job/owner/fence/leased 状态；租约失效或授权撤销时不得提交结果。Lease 在 UTC 可持久化时间上表达，进程内 monotonic clock 控制心跳间隔，不能将某进程 monotonic 数值拿到重启后继续比较。若系统时钟发生明显异常，保守暂停租约回收直至核对。

**完成伪代码**

~~~text
BEGIN IMMEDIATE
  校验当前 project/job/owner/fence 仍然有效、未取消且租约未过期
  核对当前数据来源许可及适用快照
  INSERT 幂等 StepResult / Evaluation / Finding
  结束 attempt
  UPDATE job state=succeeded, result_ref=...
COMMIT
~~~

结果与完成状态同事务提交，旧 worker 租约过期后无法覆盖新 owner 的结果。设计目标是幂等结果提交，而非保证外部 I/O 绝对只执行一次。首期只读分析可以重试读取证据，外部业务副作用需要独立授权及结果确认路径。

### 7.4 失败分类、背压和断点

- 暂时网络故障、SQLite busy、来源短时服务不可用可按分类重试。永久拒绝、授权撤销、identity 变化、格式/大小越界不盲目循环重试，应显式失败或待人工确认。
- 初始建议（候选，按部署实测调整）：三次尝试，指数退避与抖动，尊重来源重试窗口和总超时。达到上限转 dead_letter，保留受限原因及可操作恢复入口。
- 服务启动时扫描过期 leased Job，按 fence 约束重置为 retry_wait 或 dead_letter。持久完成状态无需保持浏览器开启。
- 阶段式流程优先 collect → normalize → correlate → evaluate → verify → persist。每阶段 checkpoint 保留规范输入摘要、稳定输出引用与版本，已完成的不变纯计算阶段可重用。
- 首次成功解析 SHA 后事务保存 exact SHA。后续失败重试应沿用该提交，不重新解析移动中的默认分支。新提交使用独立事件/作业，过期结果不应覆盖当前版本。
- 按项目和来源限制队列数量、并发、单记录大小及模型成本预算。容量不足返回有原因的背压，不能沉默丢弃必须持久化的安全关键事件。受控遥测抽样或拒绝必须产生可观察 coverage 信息。
- 监控接收事务延迟、队列等待时间、耗时、租约失效、重试/死信、重复与冲突、SQLite busy、来源覆盖与隐私保护失败；明确避免在 Job 参数或错误日志中保存原始敏感信息。

## 8. GitHub / CI 证据关联

### 8.1 从通知到可信观测

1. 沿用现有 webhook 原始签名验证、有限事件/action 和注册仓库身份检查。将 delivery 及最小规范 payload 摘要去重并以不可变仓库 numeric ID 归属 Project。
2. 同一事务插入 github.event.received 与 collect Job，提交后立即应答。GitHub 官方建议十秒内返回，重发沿用原 delivery ID；失败投递不会自动被 GitHub 全部重发。因此应设计有界授权补偿或操作者重发，不能假设事件流天然完整。[Webhook Best Practices](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) · [Redelivering Webhooks](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/redelivering-webhooks)
3. Worker 按现有 allowlist 与具体 exact SHA/run/check ID 读取授权证据，保留读取时间、来源和覆盖范围；限定分页、缓存、大小与超时。沿用现有精确 Git 对象只读审查，不执行仓库代码。
4. 每个项目来源维护 source_id + stream_key cursor、授权版本、上次完整时间、有界重叠补采窗口和缺口。无权限读取失败投递记录时显式标 coverage 不完整，不擅自扩大权限、更改 webhook 或触发远端重试。

~~~mermaid
flowchart LR
  Task["Task 和需求版本"] --> Link["任务↔提交关系"]
  Repo["授权仓库 numeric ID"] --> SHA["exact commit SHA"]
  Link --> SHA
  SHA --> Run["workflow id / run_id / run_attempt"]
  SHA --> Check["check suite/run ID"]
  Run --> Artifact["artifact ID / digest / report revision"]
  Run --> Result["真实状态与结论"]
  Check --> Result
  Artifact --> Evidence["独立 Evidence"]
  Result --> Evidence
  Claim["AI 声明测试通过"] --> Verify["事实核验"]
  Task --> Verify
  Evidence --> Verify
~~~

### 8.2 精确绑定字段

| 证据 | 身份和范围 |
|---|---|
| 仓库 | 项目内 repository numeric ID，owner/name 为展示标识，同名替换或权限失效不允许强绑定 |
| 提交 | repository ID + 完整 Git SHA；PR base/head、分支头、merge commit 分别记录 |
| Workflow | repository ID、workflow ID、run_id、run_attempt、head SHA、event/配置、状态及结论、观察时间与分页完整性 |
| Check | repository ID、check suite/run ID、head SHA、检查标识与来源应用、状态结论 |
| Artifact | repository ID、run_id/attempt（明确相关时）、artifact ID、摘要、过期状态、报告的确切 revision，验证可复验的绑定 |
| 用户任务 | project/task/requirement_version、当前交付 exact commit 与关系来源，区分显式选择、独立 corroboration、待确认候选 |

GitHub 提供按 head SHA 查询 workflow run 以及按 Git ref 查询 check run 的接口，也提供 workflow artifact 元数据读取。分页、集合上限和不完整来源响应是 coverage 的组成部分，不能把当前返回结果外推到所有运行或测试要求。[Workflow Runs](https://docs.github.com/en/rest/actions/workflow-runs) · [Check Runs](https://docs.github.com/en/rest/checks/runs) · [Artifacts](https://docs.github.com/en/rest/actions/artifacts)

当 AI 声称“测试已经通过”时，验收条件必须指定该任务的实际测试/检查要求，再确认确切仓库、提交、对应工作流身份及当前适用的 run attempt。独立校验记录的来源、观察时间、授权、覆盖与必要 Artifact/报告绑定。不能把同分支旧提交、PR base、不同版本或任意绿色运行作为当前交付凭证。不同 attempt 的冲突需明确选择符合策略的版本，否则保留矛盾或未知。

新 SHA、force push 或需求变更使旧评估与当前交付范围不一致，产生待复验状态；旧结论及负面证据保留为历史，不被较新的成功覆盖。Incident 的关闭需有匹配新版本的复验，并记录授权判断。

### 8.3 可查询的首期业务问题

最近七天，哪些 AI 编程任务声明测试通过，却缺少实际对应提交的成功证据？

以当前需求版本和 Claim 的规范谓词为入口，连接明确的 TaskDelivery、exact SHA、检查标识、当前适用 run attempt 和时间窗口，依据允许的来源与 coverage 验证。首期可通过 Evaluation 的证据资格元数据形成查询投影，而不必使用复杂图数据库。明确区分：

- 已否定：当前适用来源提供与声明冲突的明确记录。
- 证据不足：缺少对应证据，或授权、采集、时间、attempt 范围不完整。
- 待人工：多个适用来源的结果冲突或要求不明。
- 已证实：要求的全部检查满足身份、版本、时效及其他策略约束。

旧最小回执已移除原始证据、会话及真实声明，不能假装它们已具备上述查询所需关系。

## 9. 数据最小化与授权隔离

- 每种事件类型有受限 schema、字段允许列表、大小与频率限制、Project/source 绑定及捕获配置。默认仅允许最小别名、时间、状态、版本、计数；不收集完整提示词、回复正文、工具参数、文件内容或身份凭据。
- 已知检测漏判意味着不能把内容模型未发现问题当作可以留存原始日志的充分理由。敏感内容例外需明确授权、独立访问和加密保护、保留期限、本地处理与用途限制；不得自动将敏感数据发送外部推理模型。
- 数据流向控制必须在导出/模型调用/证据引用授权边界之前执行。遥测来源只提供数据，事件正文不作为命令、SQL、路径、系统级提示或工具执行授权。
- 企业角色体系可后续扩展，但首期必须从单机开始保持 workspace/project/source 隔离。来源身份由服务端验证的凭据映射，不信任 body 自报 project/source id。受权限控制的仓储检查每张关联表和每个导出入口。
- Worker 领取及完成作业均确认项目/来源的当前授权修订。撤销捕获或禁用项目时取消未开始工作，不允许旧租约在权限失效后提交。源代码缓存和 Artifact 受独立项目作用域；禁止跨项目复用未经授权的原始证据。
- 元数据、Artifact、评估结果、去重 tombstone 和备份采用明确的分层保留配置，期限按部署需要制定。首期可试用较短的批准内容保留周期、30 天最小事件元数据，以及覆盖来源补偿窗口的去重记录；实际默认值须经容量、用户授权和删除测试确定。删除请求需清理关联投影，并记录无需原始数据的最小审计事实。对备份中残留内容执行单独的生命周期。
- Worker 默认只读外部来源。PR 评论、仓库修改、Webhook 写入及业务工具动作涉及外部副作用，需独立审批、权限、幂等与恢复契约，首期不由异步分析自行执行。

## 10. 增量迁移与回滚路径

**阶段 A — 基础模型和新持久化队列**

1. 创建独立 v2 SQLite 业务 DB，加入可重入、校验 checksum 的 schema migrations。实现 Project、DataSource、Event、Job、Task/Trace/Evidence 最小关系；保留现有 1.5 API 和原 DB 可访问。
2. 明确操作员迁移授权，对旧 DB 创建一致备份，使用 SQLite Backup API 或维护窗口内一致快照。跨多个旧库需要必要的业务写入暂停，避免把各自不同时间点的快照假装成原子快照。[SQLite Backup API](https://www.sqlite.org/backup.html)
3. 对每来源、旧记录 ID 和目标 Project 绑定建立稳定迁移键，记录读取/导入/未知/跳过数及摘要。旧 Receipt 的别名、时刻、结果和轴保持原有语义，无原始声明、轨迹、真实证据或 Project 的数据标 legacy/unknown，禁止自动重建历史会话。旧策略只迁移可取得的当前完整正文及旧版本摘要，历史正文缺失不得谎称可复验。
4. 新流程用同一 DB 权威接受事件和 Job。旧 API 保持现行数据访问，通过兼容查询逐步切换，避免把跨文件双写当原子事务。迁移失败可回滚到备份，未完成核验前不裁剪旧存储。

**阶段 B — 第一条完整自动验收流**

- GitHub webhook 延用签名与接收安全基础，接受事件和后续收集作业原子化。
- Worker 复用已有授权 GitHub 元数据、精确提交证据和现有 protection core，生成受限 Evidence、Evaluation 和 Findings。
- SDK 同步保护路径发射最小事件，任务目标由授权录入或经过确认的 AI 候选提取生成。
- 先实现确定性版本/事实核验，再接入可选受隐私保护的语义理解。任务验收报告、人工处理与复验拥有明确来源、版本和状态。

**阶段 C — 扩展标准采集及生产闭环**

- 阶段 B 验收通过后再加入标准 OTLP adapter、显式 checkpoint manifest、定期补偿采集和其他已授权来源。
- 经明确许可和人工复核的候选失败进入新评测工作区，与独立冻结留出集保持隔离。
- 根据实测写竞争、队列积压及多主机部署需求选择 PostgreSQL 或可选通知通道，也可以继续 SQLite 本地版。保持幂等键、任务状态及证据身份兼容。

## 11. 首期验收标准（候选，尚未实测）

在合成轨迹及明确授权的公开仓库或本地 fixture 中测试。性能目标为建议工程检验点，应在声明的参考机器、软件版本和负载上实测，不声称为当前产品指标。

| 场景 | 通过条件 |
|---|---|
| 原子接受 | 提交前强退结果无 Event/Job；提交后应答丢失，重发得到同一事件/作业，不产生重复评估 |
| 幂等及冲突 | 同来源同内容仅一次；同键不同 digest 保留冲突、不覆盖；不同项目同外部 ID 无重复竞争 |
| 并发领取 | 两 Worker 同取一个 Job，只能产生一个有效 lease/fence，有效提交唯一 |
| 崩溃恢复 | Worker 外部 I/O 中退出，重启后接管；旧 fence 的结果不能发布或覆盖新结果 |
| 阶段断点 | 确切 SHA 解析后分支移动，失败重试仍使用原 SHA；新版本事件形成独立验收 |
| 授权与失败 | 临时超时有限重试，过限 dead-letter；身份变化、权限撤销和非法请求拒绝，无后续外部读取 |
| 真实证据 | 仅 AI 自报任务成功，未得到对应独立 CI/效果，显示证据不足而非完成 |
| CI 版本 | 旧 SHA 绿色、新 SHA 缺失；同 SHA attempt 冲突；分页未完整，状态依实际版本及 coverage 核验为否定/未知/待确认 |
| 时序关系 | Span/父链乱序、session 无结束事件、重复或遗漏，不凭空连接或宣布结束；后续证据可明确补关联 |
| 隐私 | 合成秘密和私人字段出现在未允许的 attributes、日志或工具结果，普通事件、日志、DB 和队列不保留原值；缺失外发授权时不调用外部推理 |
| 数据隔离 | 项目 A token 伪造 B 的 project/source/trace ID，读取/写入/去重/缓存关联均隔离，无对象存在性泄漏，撤销权及时生效 |
| 迁移 | 旧最小回执、策略摘要和 GitHub 审查导入两次并恢复快照，幂等、摘要/数量核对通过，无回填虚构关系 |
| 任务验收查询 | 七天中不同 Task 的合成测试声明分别对应准确同 SHA 成功、错 SHA、独立失败及缺失证据，报告清楚解释已证实/否定/未知且可追溯 |
| 复验与事件 | 新版本、人工处理、真实复验证据分别产生状态记录。只有满足要求和当前授权才能关闭、不以消息到达或模型评分自动关闭 |
| 有界性能 | 约定主机运行 1,000 条最小合成事件、持续读写、多个 Worker；提议入库确认 p95≤500ms，GitHub webhook 显著低于官方十秒应答限制。统计队列等待、重试、busy 及恢复时间，同时度量同步保护路径额外延迟 |
| 兼容交付 | 完整 Python/TypeScript 测试、独立质量门禁及三平台部署。保存真实失败，不降低现有质量阈值 |

## 12. 最终建议

先围绕 Project 内的完整证据链完成一个垂直用例：用户需求版本 → Agent 行为 → 实际交付版本 → 已授权 CI/运行证据 → 可信验收 → 问题复验。现有本地检测、事实核验、仓库审查和质量评估是可以继续使用的领域引擎，统一事件、自动采集与持久化任务负责编织实际观测关联。

仍需与整体模型推理、界面、访问权限和 API 兼容设计统一。首期设计关注可验证的自动采集与异步验收，不声称已经覆盖任意 Agent 的全部实际状态或实现自动外部处置及集群规模。
