# 产品架构与保护流程

[English](architecture.md) · [产品概览](../README.zh-CN.md)

FORGEDAN 安全工作台 1.5 将 AI 交互保护、任务证据审查和软件发布质量管理集中到一个可本地部署的工作空间。在应用分享信息、使用记忆、作出事实声明、恢复中断任务、交付结果的关键环节，工作台提供明确的检查结果和审查依据。

2.0 统一事件、任务编排、推理和证据平台采用单独的[架构设计](architecture-2.0.zh-CN.md)，本文描述已实现的工作台。

## 1. 系统架构

```mermaid
flowchart TB
  W["用户及审查人<br/>九语言安全工作台"] --> HTTP["HTTP API<br/>访问与会话检查"]
  App["业务应用<br/>SDK · 负责模型调用及业务动作"] --> HTTP
  CI["开发者及持续集成<br/>离线命令与 Python 函数"] --> Service
  HTTP --> Service
  subgraph Service["本地保护工作空间"]
    direction TB
    Policy["服务策略与应用配置版本"] --> Protect["内容及文件保护<br/>规则、上下文、可选本地模型"]
    Task["任务、恢复及记忆检查"]
    Quality["人工反馈、冻结数据集及发布门禁"]
    Evidence["模型判定及仓库证据审查"]
    Metrics["审查结果与进程指标"]
    Protect ~~~ Task ~~~ Quality ~~~ Evidence ~~~ Metrics
  end
  Model["已核验的本地模型文件"] --> Service
  Service --> Data[("独立本地数据库<br/>策略 · 记忆 · 历史 · 反馈 · 仓库记录")]
  Service --> Cache[("不可变 Git 提交对象")]
  Service -. "授权只读证据" .-> Git["选定的 GitHub 仓库"]
```

工作台与 HTTP 接入共用服务检查逻辑。离线命令直接调用对应本地模块。业务应用负责实际 AI 服务调用、业务存储、通信和任务操作。部署方管理本地模型文件、记录、凭据和策略配置。

| 层级 | 主要职责 | 实现位置 |
|---|---|---|
| 产品界面 | 审查、标注、配置与查看结果 | `forgedan/protection/static/` |
| 集成接入 | 浏览器、SDK、离线操作与接口契约 | `server.py`、`client.py`、`__main__.py`、TypeScript SDK |
| 内容保护 | 敏感值识别、覆盖评估与候选文本生成 | `content.py`、`semantic.py`、`gateway.py` |
| 任务保护 | 事实、记忆观察、数据传输、恢复与限制检查 | `core.py`、`storage.py` |
| 记忆保护 | 依据用途、范围、许可及时效授权读取 | `memory.py` |
| 质量与管理 | 策略版本、人工审查标签、冻结数据集、门禁 | `profiles.py`、`feedback.py`、`quality.py`、`quality_cycle.py`、`gates.py` |
| 模型研究 | 根据参考标签分析模型判定 | `study.py` |
| 开发证据 | 授权仓库、具体提交和 CI 证据审查 | `workspace.py`、`github_workflow.py`、`source_audit.py`、`assurance.py` |

## 授权仓库分析与应用自动防护

仓库分析从操作人员选择的已授权项目开始，解析指定版本的准确提交，使用只读 Git 对象及现有静态防护控制证据形成报告。报告先呈现建议处理的问题、可定位证据及下一步动作。应用自动防护使用由部署方审核的固定策略配置，掌管模型调用的业务应用通过 SDK 将输入与完整输出交给同一个防护边界检查。

```mermaid
flowchart LR
  G["选择已授权 GitHub 仓库"] --> S["解析指定提交"]
  S --> R["静态 AI 防护控制检查"]
  R --> Q["易读报告及修复建议"]
  Q --> F["开发者确认并修复"]
  F --> P["固定应用策略配置"]
  P --> A["应用通过 SDK 运行模型调用"]
  A --> I["输入检查"]
  I -->|允许| M["应用拥有的模型调用"]
  M --> O["完整输出检查"]
  O -->|允许| D["应用交付结果"]
  I -->|保留或阻断| H["暂停交付"]
  O -->|保留或阻断| H
```

静态报告的已观察状态表示检测范围内存在相关控制信号。缺失信号是需要结合应用实现确认的改进事项；覆盖不完整的项目保持未知。真实业务授权、目的限制和外部操作证据由宿主应用负责。

[仓库分析](protection-repository-risk.md) · [应用自动防护](automatic-protection.md)。

## 2. 内容与文件保护

内容检查适用于应用输入、AI 输出以及准备对外分享的材料。检查结果包含处理决定、发现类别、位置、检查覆盖范围和可用的候选文本。操作人可以审查结果后再决定实际使用。

```mermaid
flowchart TD
  Start["应用输入或模型输出"] --> Select["选择策略或应用配置"]
  Select --> Type{"输入类型"}
  Type -->|文本或已完成的分块| Text["验证完整文本与来源"]
  Type -->|分块尚未结束| Hold["暂停待审查"]
  Text --> Rules["识别格式与上下文"]
  Rules --> ModelRequired{"策略是否要求本地实体模型？"}
  ModelRequired -->|是| Verify["核验模型及后端"]
  ModelRequired -->|否| Merge["合并现有发现"]
  Verify -->|缺失或身份不符| Hold
  Verify -->|核验通过| Infer["执行本地 CPU 实体识别"]
  Infer -->|检查不完整或失败| Hold
  Infer -->|检查完成| Qualify["核对歧义发现"]
  Qualify --> Merge
  Merge --> Review{"检查覆盖与策略结果"}
  Review -->|不完整| Hold
  Review -->|无阻断信号| Allow["允许候选"]
  Review -->|允许脱敏| Redact["脱敏匹配跨度"]
  Review -->|阻断类别或模式| Block["阻断内容"]
  Redact --> Candidate["候选文本待进一步审查"]
  Allow --> Candidate
  Candidate --> Human["核对接收方及业务授权"]
```

### 文件检查

```mermaid
flowchart TD
  File["提交待分享文件"] --> Bound["验证文件名、支持大小和字节编码"]
  Bound --> Format{"是否识别文件格式？"}
  Format -->|文本或结构化文本| Text["提取支持的文本表示"]
  Format -->|支持的 Office 文件| Office["有限范围审查归档及文档结构"]
  Format -->|不支持| Flag["标记覆盖不完整"]
  Text & Office --> Inspect["检查所提取文本、文件名及支持的文档结构"]
  Inspect --> Model["应用服务内容策略及所要求的本地模型"]
  Model --> Findings{"是否存在发现？"}
  Findings -->|是| Review["待复核 · 失败"]
  Findings -->|否| Complete{"检查覆盖完整？"}
  Flag --> Complete
  Complete -->|是| Allow["允许 · 通过"]
  Complete -->|否| Hold["暂停 · 未知"]
  Review & Allow & Hold --> Report["覆盖、已检查部分、原因及发现"]
  Report --> Human["应用或管理者决定是否分享原始文件"]
```

文件检查报告已观察的覆盖范围及发现。可支持的文本和 Office 文件包含部分文档结构与隐藏内容检查。无法支持的格式或不完整提取须进一步核查。工作台不会直接改写上传的原文件。

### 应用接入后的 AI 交互保护

```mermaid
sequenceDiagram
  participant App as 业务应用
  participant Guard as 受保护交互
  participant Inspect as 内容检查
  participant Model as AI 服务
  App->>Guard: 文本及模型调用函数
  Guard->>Inspect: 检查输入
  Inspect-->>Guard: 判定与候选文本
  alt 允许输入或接受脱敏候选
    Guard->>Model: 已接受的候选文本
    Model-->>Guard: 应答
    Guard->>Inspect: 检查输出
    Inspect-->>Guard: 判定与候选文本
    alt 允许输出或接受脱敏候选
      Guard-->>App: 放行结果及摘要
    else 输出需要复核
      Guard-->>App: 暂不返回应答
    end
  else 输入需要复核
    Guard-->>App: 不执行模型调用
  end
```

受保护交互默认要求审查脱敏候选，可信调用方可以显式接受候选文本。检查失败、判定无效或模型结果未知时，保留待复核或未知状态，不返回可放行的应答。

## 3. 任务全过程保护与恢复

任务评估接收应用提供的用途、判定时间、适用策略、事实声明、观察证据及资源使用量，围绕七个方面检查所供证据，并向审查人展示缺口。业务应用确认真实状态及当前授权后，可据此决定后续动作。

```mermaid
flowchart TB
  App["业务应用"] --> Input["任务标识、时间及用途"]
  Sources["授权观察证据"] --> Input
  Policy["可信来源、记忆规则、路线、预算与覆盖"] --> Validate
  Input --> Validate["验证任务证据"]
  Validate --> Checks["七个证据检查领域<br/>事实 · 记忆 · 数据流<br/>恢复 · 预算 · 策略 · 覆盖"]
  Checks --> Status["各项通过、失败或未知"]
  Status --> Aggregate["总体判定与证据缺口"]
  Aggregate --> Human["审查发现与后续建议"]
  Aggregate --> Receipt["可选最小化回执"]
  Receipt --> Compare["比较先前与当前评估"]
  Human -. "业务应用决定实际动作" .-> App
```

| 检查领域 | 检查内容 |
|---|---|
| 事实 | 主体与字段匹配、许可来源归属、时效与矛盾 |
| 记忆 | 观察到的状态及使用情况是否符合范围、许可与保留规则 |
| 数据流 | 实际或计划的数据传输是否符合许可及禁止路线 |
| 恢复 | 当前授权、中断的操作、符合条件的结果证据及当前输入 |
| 预算 | 资源用量是否符合声明的限制 |
| 策略 | 相互冲突的义务与不一致的要求 |
| 覆盖 | 预期的事实、存储、接收方和路线是否具有观察证据 |

明确注明来源的事实声明须由同一主体、同一字段及该许可来源的当前有效观测核对。其他来源的观测无法替代所注明的来源，当前证据存在冲突时须先核实。启用 `policy.require_claim_sources` 后，通过的事实声明均需明确注明来源。来源身份与观测真实性由业务应用采集和验证。

恢复建议依据当前证据。授权已经撤销时应停止，即使应用报告无任务中断。若已确认结果存在，应先审查现有结果。若结果不确定，则等待证据以避免重复操作。可采用本地替代方案的情形仍需核对是否等效及满足剩余约束。

通过 `policy.require_recovery_evidence` 可要求确定的恢复结果引用当前证据。可选字段 `recovery.effect_evidence_id` 引用一条观察记录，记录的主体为任务 ID，字段为 `recovery_effect`，值与所报告的结果一致。观察记录须在有效期内、来自许可来源，且仍是该来源的最新记录。明确反证判为失败，证据冲突或尚无定论时须复核。即使未启用策略，所有明确提供的证据引用也会被核验。观察、观察时间、来源身份及授权由业务应用采集和验证，实际动作由业务应用决定。

```mermaid
flowchart TD
  Interrupted["应用报告的任务状态"] --> Auth{"当前授权有效？"}
  Auth -->|否| Stop["停止"]
  Auth -->|是| Contradict{"是否存在明确反证？"}
  Contradict -->|是| StateReview["审查状态"]
  Contradict -->|否| State{"是否报告中断？"}
  State -->|否| Direct{"结果未知且无引用？"}
  Direct -->|是| NoRecovery["无需恢复"]
  Direct -->|否| StateReview
  State -->|是| Fresh{"输入与证据有效？"}
  Fresh -->|否| Refresh["更新证据"]
  Fresh -->|是| Eligible{"当前引用及证据一致？"}
  Eligible -->|缺失或冲突| Wait["等待结果证据"]
  Eligible -->|满足要求或无需引用| Effect{"结果证据"}
  Effect -->|存在| Existing["审查现有结果"]
  Effect -->|未知| Wait
  Effect -->|不存在| Complete{"是否报告完成？"}
  Complete -->|是| Wait
  Complete -->|否| Alternative{"有等效本地方案？"}
  Alternative -->|是| Local["审查替代方案"]
  Alternative -->|否| Approval["核对当前约束"]
```

## 4. 记忆生命周期

本地受控记忆库保存用户明确提交的记忆。应用每次读取均提供范围及用途。记录元数据和访问审计可供后续审查。可选的记忆值加密使用部署方管理的密钥。读取并打开记忆值后，返回值前会再次核查授权到期时间。若授权已经到期，则在同一事务中清除活动值并记录到期和拒绝审计事件。

```mermaid
flowchart TD
  User["授权提交记忆"] --> Define["值、范围、用途、许可及到期时间"]
  Define --> Validate["验证输入与当前授权"]
  Validate --> Revision["保存具有版本号的记录"]
  Revision --> Vault[("本地受控记忆库")]
  Vault --> Metadata["列出元数据，不返回存储值"]
  App["应用申请读取记忆值"] --> Request["记忆标识、范围与用途"]
  Request --> Check{"记录存在、授权有效、未到期且用途匹配？"}
  Vault --> Check
  Check -->|是| Open["读取并校验值"]
  Open --> Release{"授权仍处于有效期内？"}
  Release -->|是| Return["返回授权值"]
  Release -->|否| Cleanup["清除活动值并记录到期"]
  Cleanup --> Deny
  Check -->|否| Deny["拒绝并不返回值"]
  Return --> Audit[("访问审计")]
  Deny --> Audit
  User --> Change["携带当前版本进行编辑、撤销或删除"]
  Change --> Vault
  Change --> Audit
  Vault --> Expire["读取时核对到期状态"]
  Expire --> Check
```

任务评估还可描述由客户管理的外部记忆存储及观察到的状态。该检查依据应用提交的证据。第三方服务内部存储仍由其自身控制。本地记忆库内部的授权撤销通过其读取接口执行。有效的记忆新建请求即使因容量上限被拒绝，也会完成已到期记录的值清理并保留相应审计记录。

对于已撤销、已到期或当前会话无权使用的记忆规则，任务评估要求为每个声明的相关存储提交对应字段和范围的最新明确观测。缺失或无法确认的读回使记忆轴判为未知，任务恢复前须补齐证据。明确观测到仍保留未经授权的信息时判为失败。评估范围为已声明的存储和应用实际提交的观测。

## 5. 反馈、独立评测与发布质量

质量流程支持保留经授权的标注案例、审查标签、冻结数据集，以及在受控条件下比较不同实现。开发集可用于指导改进，另行编制的留出集在暴露前用于独立评测。

```mermaid
flowchart TD
  Cases["合成样本或经明确同意的数据"] --> Intake["验证许可、标签、重复及保留条件"]
  Intake --> Pending["待审查的样本版本"]
  Pending --> Review{"人工标签复核"}
  Review -->|修订| Pending
  Review -->|拒绝或撤销| Excluded["排除出有效数据集"]
  Review -->|批准| Approved["固定分区内的已批准样本"]
  Approved --> Freeze["冻结样本版本、数据及具体策略"]
  Freeze --> Snapshot[("不可变快照与摘要")]
  Detector["检测器版本与可选固定模型"] --> Eval["评测冻结快照"]
  Snapshot --> Eval
  Eval --> Report["召回率、精确率、覆盖率、类别与字面值泄漏结果"]
  Prior["兼容的基线报告"] --> Compare
  Report --> Compare["依据相同语料、标签与策略比较"]
  Compare --> Gate{"是否达到设定的发布标准？"}
  Gate -->|是| Pass["本次测量门禁通过"]
  Gate -->|否| Fail["保留失败结果与发现"]
  Fail --> Improve["使用开发集及已暴露回归集改进"]
  Improve --> Detector
  Approved --> Holdout["新编制的独立留出集"]
  Holdout --> Freeze
  Eval --> Expose["记录留出样本暴露情况"]
```

每份评测记录数据集及检测实现身份。显式查看已批准留出样本或导出其文本同样会记录暴露。含有撤销、到期或已修订样本的快照无法继续执行评测。独立的跨度诊断还衡量标注值的完全、部分及未覆盖情况。单独使用案例召回率无法衡量全部剩余敏感字符。最新独立评测和已知局限见[质量评测](protection-quality.md)。

命名应用配置保存策略版本及摘要。应用可以绑定已审查的配置。用例门禁可核对预期任务判定或内容处理决定，默认未知结果不通过。CI 可保存门禁报告及真实失败结果。

## 6. GitHub 与开发证据审查

仓库审查将开发证据与明确选定的不可变提交相绑定。外部仓库访问依据部署方配置的授权执行。下图展示只读审查路径。

```mermaid
flowchart TD
  Dev["开发者或审查人"] --> Select["选择明确授权的仓库"]
  Auth["现有 GitHub 凭据或安装授权"] --> Select
  Select --> Resolve["选择分支、PR 或精确提交"]
  Resolve --> Meta["读取提交、PR、Actions 与检查元数据"]
  Resolve --> Prepare["本地准备明确授权的提交对象"]
  Prepare --> Cache[("有限范围不可变提交缓存")]
  Cache --> Audit["检查本地源码证据及覆盖范围"]
  Meta --> Bind["将观察与精确提交绑定"]
  Audit --> Bind
  Artifact["已存在且明确选定的 Actions 产物"] --> Import["核验归档与报告身份"]
  Import --> Bind
  Bind --> Report["导出审查或关联证据报告"]
  Report --> Store[("可选本地证据回执")]
  Report --> Replay["依据保存的证据与精确提交复验"]
  Cache --> Replay
  Replay --> Check["结果匹配、不匹配或检查不完整"]
```

缺失对象、不支持的证据和不完整的观察均保留对应状态。源码证据审查读取选定的已提交文件，本地复验使用保留的证据及记录身份。此过程不执行仓库源码或业务系统中的生产动作。

本地源码审查也支持已配置的工作树。可选签名 GitHub 事件收件箱核验投递签名、检查仓库身份、去除重复事件并保存有限元数据供人工审查。事件审查和检查结果预览与业务执行彼此独立。远程检查发布是部署方独立授权的操作，要求明确确认及相应 GitHub 权限。

## 7. 部署与数据保护边界

| 边界 | 当前产品行为 |
|---|---|
| 网络访问 | 默认只接收回环接口客户端。非回环部署需要身份验证并由部署方配置 HTTPS。浏览器请求实施来源及会话检查。 |
| 文本和文件 | 本地处理。任务历史保存最小化回执，内容检查直接返回结果。明确批准的反馈样本具有独立保留周期。 |
| 本地模型 | 由部署方预置。模型及后端指纹标识所需配置，模型检查不完整时暂停放行。该检测器不调用远端模型。 |
| 记忆及反馈 | 独立本地数据库与可选外部管理密钥加密。真实许可反馈须明确授权保留并具有到期时间。 |
| 策略与回执 | 独立应用配置和任务历史，包括版本号及对比结果。 |
| GitHub 证据 | 使用现有授权，明确选择仓库及不可变提交证据；单独保存本地缓存和审查回执。 |
| 运行指标 | 进程请求量、响应状态、延迟及保护决定计数；经授权可读取 JSON 或 Prometheus 格式。 |
| 业务应用 | 实际执行业务操作、最终接收方授权、外部服务行为及后续任务继续由业务应用负责。 |

部署与接口细节见[开发者接入](protection-api.md)、[本地语义识别](protection-semantic.md)、[反馈与发布质量](protection-flywheel.md)及[仓库证据审查](protection-github.md)。
