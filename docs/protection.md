# FORGEDAN AI 交互安全工作台

工作台面向个人用户、开发者、安全研究员和部署在自己设备上的应用团队。日常使用时可先检查准备交给 AI 的内容和文件，再用真实的任务证据评估 AI 的结论、记忆、数据使用和恢复决定。所有检查可以在本地执行，无需模型 API 密钥。

## 安装和运行

当前工作台运行在 Python 3.9+ 的项目环境中。建议新部署选用仍受维护的 Python 3.12 或更高版本。

### Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[protect]"
.\.venv\Scripts\forgedan-protect.exe serve
```

### macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install '.[protect]'
.venv/bin/forgedan-protect serve
```

打开 [http://127.0.0.1:8765](http://127.0.0.1:8765)。服务默认绑定本机回环接口。停止时在运行服务的终端按 Ctrl+C。可通过 `--port` 更换端口，通过 `--database` 选择数据文件位置。默认数据文件是用户目录 `.forgedan/protection/receipts.sqlite3`。

![本机中文工作台实际运行画面](screenshots/workbench-overview-zh.png)

[产品架构与保护流程](architecture.zh-CN.md) · [全部产品功能展示](../README.zh-CN.md#产品功能展示)

服务使用 Waitress WSGI。工作台静态资源随 Python 安装包分发，无需 npm、外部 CDN 或远端模型。原有 `forgedan` 评估套件的入口继续可用。

## 日常工作

1. 打开内容检查，粘贴准备交给 AI 的内容。查看命中的类别和脱敏候选内容。只有当前检查返回可释放内容时才有候选文本。用户仍需决定是否适合实际接收者。
2. 把准备发送的文件拖入或选择后进行预检。普通文本、CSV、JSON 和支持的 Office Open XML 文件会获得可见范围及发现项。对不支持或无法完整解析的文件，需要额外核查。
3. 使用任务评估。先载入虚构备份任务，检查事实、记忆、数据去向、恢复、资源、策略和覆盖范围。将示例中的时间、标识、授权范围和观察替换为自己的证据，再运行评估。

   可在事实声明中填写来源标识，并在任务策略中设置 `require_claim_sources: true`。核对对应来源的当前观测，来源缺失、证据不足或冲突时先补齐或核实证据，再依据任务评估决定是否恢复。

   对于报告确定结果的任务，可设置 `require_recovery_evidence: true`，在恢复表单内填入当前结果证据 ID。对应证据的 `subject` 为任务 ID，`field` 为 `recovery_effect`，`value` 为实际观察到的 `confirmed_present` 或 `confirmed_absent`。证据须来自许可来源、处于有效期内且未被同一来源的新观测覆盖。即使未启用策略，也会检查明确提供的引用及当前相关证据中的反证。证据冲突或不足时暂停复核，授权撤销时停止，即使任务没有报告中断。业务应用仍需验证观察、时间、授权与实际执行结果。

   对于已撤销、已到期或当前会话无权使用的记忆，需要声明相关存储，并逐一提交各存储中对应字段及范围的最新明确观测。工作台会显示覆盖不足的数量，评估判为未知时应补齐证据再恢复任务。
4. 对同一个任务保存两次评估。在历史页面选择前后两份回执，查看新增、移除及判定变化。缺少证据的检查会保留 unknown 状态。
5. 在模型研究页面导入具有独立参考标签的数据，分析每个模型的判定、共识错误、错误相关性、语言分组和已知候选推荐情况。
6. 在策略页面设置内容检查的默认处理模式、阻断类别、可配置词条。部署并核对本地语义模型后，可将模型与后端的 SHA-256 固定值写入同一策略。服务会依据该策略要求完成语义识别，缺少模型或指纹不符时暂停放行。
7. 在本地记忆库中明确授权一条记忆，设置可使用的范围、用途及到期时间。只有当前记录有效且范围与用途匹配时才返回记忆值。读取值后、返回前再次核查授权到期时间。若已到期，则在同一事务中清除活动值并记录到期和拒绝审计事件。撤回后重新读取，直接验证本地记录已无法使用。应用应在每次使用前重新读取授权状态。
8. 在策略配置文件页面创建面向指定应用的规则，保存版本及 SHA-256 策略摘要。通过同一配置执行预检，应用可以固定预期版本。如果配置已经更新，请先核对并更新应用的绑定版本。
9. 在 CI 发布门禁中运行应用维护的独立任务和内容用例。通过条件包含预期判定与可选的内容处理决定；默认未知状态阻止发布。真实执行的每项计数和结果摘要可导出。

完整评估结果随请求返回。历史数据库仅保留状态、时间、计数和稳定的匿名引用。原始文本、上传文件和任务证据不写进回执。内容扫描返回的脱敏候选和证据评估仍有可能包含业务上下文，应由调用方按实际数据范围管理。

## 能力范围

| 能力 | 可运行行为 | 需要客户提供的条件 |
|---|---|---|
| 文本输入、输出及预分享安全 | 类型化规则、上下文归属识别、可选本地实体模型、敏感值脱敏、阻断及覆盖说明 | 明确允许的接收方、实际调用检查、所选模型完整部署 |
| 流式内容 | 在提交的分块未结束时保持等待，完成后检查 | 调用方保持缓冲，只有明确结果才释放 |
| 生成物交付 | 文本、CSV、JSON、支持的 Office 结构内的内容与隐藏项目检查 | 预分享文件，实际接收方与授权；未支持的格式另查 |
| 事实核对 | 匹配主体和字段，核对来源、时间、矛盾与缺口 | 客户指定可信来源及对应事实 |
| 记忆生命周期 | 本地受控记忆库的显式授权、按范围和用途读取、到期、撤销和审计，以及外部记忆观察评估 | 应用使用本地记忆接口；评估外部存储时提供实际观察记录 |
| 多人协作与全过程任务 | 核对字段、用途及每个接收者，声明覆盖范围 | 客户适用策略、发送和接收记录 |
| 恢复建议 | 核对当前授权、结果证据引用、状态观察及替代方案，证据冲突时暂停复核 | 业务应用验证实际结果、观察来源、时间及授权，决定执行或暂停 |
| 资源管理 | 成本、次数和 token 用量与预算比较 | 实际计量数据 |
| 多模型共识与跨语言研究 | 人工参考标签下的精确计数、相关性、分组及共识错误分析 | 独立真值、成对任务和版本标注 |
| 推荐透明度 | 比较已知候选匹配度和公开的赞助标签 | 人工定义匹配度和披露关系 |
| 安全策略冲突及漂移 | 显式规则冲突检查，同一个任务的版本回执对比 | 客户策略、版本信息和相同任务 ID |
| 命名策略与发布门禁 | 保存独立策略、版本控制及摘要、版本绑定预检、批量标注用例验证与 JUnit 导出 | 团队复核过的规则和独立期望结果 |
| 服务可观测性 | 进程内请求数、4xx/5xx、延迟直方图、保护决定计数，提供 JSON 和 Prometheus 格式 | 应用自身真实调用；监控系统根据部署配置获取数据 |

本机工作台不自动接管浏览器、第三方云模型的内部存储、文件系统或工具。第三方应用只有通过明确接入的检查点才能获得实际保护。数据流和记忆检查基于调用方传入的证据，结果不能替代真实平台的访问控制。文本规则也无法独立判断任意自然语言内容的真实性。模型研究以输入的人类参考标签为依据，置信与利益关系均需独立证据。

## 开发者接入

本地应用可以在自己的输入、输出和文件交付之前调用同一套服务。将实际的数据发送、操作和回执处理保留在客户自身应用内。

```python
from forgedan.protection.client import ProtectionClient, ProtectionError

client = ProtectionClient("http://127.0.0.1:8765")

try:
    decision = client.inspect("Synthetic contact: sample@example.test")
    candidate = decision.get("release_text")
    if candidate is None:
        print("Review required:", decision["decision"])
    else:
        print("Candidate for user review:", candidate)
except ProtectionError:
    print("Protection service unavailable; keep the material local.")
```

示例使用虚构联系人，在本地输出待审内容。实际系统应同时验证返回结构、策略和业务授权，并在服务不可用、未知结果或超时时保持适当的暂停状态。

任务证据采用 JSON。通过 `forgedan-protect demo` 输出完整的合成任务契约，将经授权的业务字段填入相同结构。核心字段包含任务 ID、判定时间、用途、信任来源、许可数据流、记忆规则、声明和证据、恢复状态、用量、覆盖预期。每次判定返回七个领域的状态和逐项解释。

Python 中可直接导入 `forgedan.protection.core.evaluate_task`、`forgedan.protection.content.inspect_content`、`inspect_artifact` 和 `forgedan.protection.study.evaluate_study`，适用于离线应用。底层不需要运行工作台。

内容检查支持以 Unicode 文字为基础的国际邮箱、国际电话号码、多个语言的敏感字段及自然记录归属、常见等宽字符和数字变体。可选 CPU 语义模型提供实体位置与类别候选。系统结合候选值形态、上下文证据和策略，识别并合并敏感跨度。部署指引、模型来源、固定指纹及能力边界见 [本地语义识别](protection-semantic.md)。请依据独立测试和应用场景验证区域性身份号码、私密上下文及完整脱敏覆盖。

应用可以使用 `GuardedTextExchange` 将单次文本模型调用置于输入和输出检查之间。默认遇到脱敏候选时需要复核，可信操作者明确接受自动脱敏时可以传入 `accept_redacted=True`。受限的输出不会进入响应字段。模型调用由应用自身提供，负责模型访问和实际业务逻辑。

```python
from forgedan.protection.gateway import GuardedTextExchange

guard = GuardedTextExchange()
result = guard.run("Draft a short project status.", lambda approved: "Status draft.")
print(result["status"], result["response"])
```

### HTTP API

| Method | Endpoint | 请求和用途 |
|---|---|---|
| GET | /api/v1/health | 服务运行状态 |
| GET | /api/v1/openapi.json | 开发者 OpenAPI 3.1 合同 |
| GET | /api/v1/metrics | 当前服务进程请求与保护决定计数 |
| GET | /api/v1/metrics/prometheus | Prometheus 文本格式，认证规则同管理接口 |
| GET | /api/v1/session | 工作台会话 CSRF token |
| GET | /api/v1/demo | 合成任务输入 |
| POST | /api/v1/content/inspect | text 或 chunks、final、source、可选 policy |
| POST | /api/v1/artifacts/inspect | name、data_base64 |
| POST | /api/v1/tasks/evaluate | 完整任务 JSON，可加 `?retain=false` |
| GET | /api/v1/evaluations | limit、offset 分页 |
| GET / DELETE | /api/v1/evaluations/{id} | 读取或删除一条回执 |
| POST | /api/v1/evaluations/compare | baseline_id、current_id |
| GET / PUT | /api/v1/policy | policy.content、expected_revision（PUT）|
| POST | /api/v1/study/evaluate | cases，独立参考标签与模型判定 |
| GET / POST | /api/v1/profiles | 命名策略列表及创建 |
| GET / PUT / DELETE | /api/v1/profiles/{id} | 当前策略、版本化更新、删除 |
| GET | /api/v1/profiles/{id}/revisions | 策略历史摘要与操作记录 |
| POST | /api/v1/profiles/{id}/check | 在当前或固定期望 revision 下检查内容 |
| POST | /api/v1/gates/evaluate | cases、profile_id、expected_profile_revision、unknown_is_failure |
| GET / POST | /api/v1/memories | 元数据分页、显式授权新记忆 |
| PUT | /api/v1/memories/{id} | 更新有效记忆及授权，提供 expected_revision |
| POST | /api/v1/memories/retrieve | id、scope、purpose |
| POST | /api/v1/memories/{id}/revoke | expected_revision，立即撤回 |
| DELETE | /api/v1/memories/{id}?revision=N | 删除记录 |
| GET | /api/v1/memories/audit | 不含记忆原文的操作记录 |

所有写入请求使用 application/json（删除无需请求体）。浏览器需要同源会话和 X-Forgedan-CSRF 头。配置服务令牌后，独立程序可使用 Authorization: Bearer 头。SDK 封装本机会话和认证。内容请求中显式传入 policy 的用途是可信调用方的临时评估，保存的策略用于默认评估。任务授权策略由本次任务明确提供。

产品提供 [TypeScript SDK](../sdk/typescript/README.md)、[English API integration guide](protection-api.md) 以及 [OpenAPI 3.1](protection-openapi.json)。通过版本绑定的策略接口进行应用检查时，服务端使用已保存的策略，调用方不能在该请求内覆盖规则。版本和 SHA-256 摘要随决定返回。服务端版本发生变化时，旧绑定返回 409；应用应复核当前配置，不能自动忽略冲突。

错误输入返回 400，缺认证返回 401，跨源或缺会话保护返回 403，缺回执返回 404，并发策略版本冲突返回 409，超过 HTTP 请求体上限返回 413。对内容或文件无法判定的结果通常以 200 返回结构化 unknown/hold。应用应始终读取业务判定。

### 本机命令

```powershell
forgedan-protect demo > task.json
forgedan-protect evaluate task.json
forgedan-protect study examples/protection/study.json
forgedan-protect gate examples/protection/release-gate.json --out gate.json --junit gate.xml
forgedan-protect artifact examples/protection/study.json
python examples/protection/review_draft.py
```

本地评估、检查、研究、发布门禁命令不要求启动 HTTP 服务。最后一条使用 SDK，需要已经启动工作台。默认终端 JSON 输出采用 ASCII 转义，以便在 Windows 和 Linux 上重定向。门禁符合预期时退出码为 0，输入错误为 2，门禁未通过为 3。JUnit 文件可以供 CI 的测试报告界面读取。

## 私有部署

服务支持一个操作者或共享同一信任范围的团队工作区。当前 bearer token 具有工作区完整权限，请为不同企业客户、租户或不同信任范围分别部署实例和数据库。可使用公司的身份服务及 TLS 反向代理作为前端接入层。

Linux 上从仓库构建容器，使用单个命名持久卷，默认只发布到宿主机回环接口。

```sh
export FORGEDAN_PROTECT_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
docker compose -f deploy/protection/compose.yml up --build -d
docker compose -f deploy/protection/compose.yml ps
```

在浏览器设置服务令牌。运行环境必须妥善保存令牌，关闭后可复用原值。将服务接入外部 TLS 反向代理时，设置 `--origin https://protect.example.com --allowed-host protect.example.com`，保留原 HTTP Host 并禁止直接访问后端端口。反向代理负责 TLS、身份接入和部署侧请求限额。认证模式下应通过 HTTPS 访问远程服务。不要把真实凭据写入 Compose 文件、代码或提交记录。

应用在启动时创建 SQLite 库，默认最多保留最近 1,000 条匿名回执，`--history-limit` 可设置为 1–10,000 条。策略变更使用 revision 防止两个工作台相互覆盖。数据库含有本地策略（自定义词条可能敏感）、匿名回执及生成匿名引用的本地密钥。保护数据目录和备份、限制其访问权限。删除和自动清理针对活动数据库，涉及磁盘、备份和 WAL 的彻底销毁仍应遵循部署方留存流程。使用 SQLite 的一致性备份或在服务停止后备份数据目录。恢复时停止工作台，并在相同版本上验证历史与策略。容器数据保存在命名卷中。

本地记忆库与评估回执使用相邻的独立 SQLite 文件，默认 `receipts-memory.sqlite3`。记忆值由用户明确授权写入，可能含有私密信息。新建记忆库时可由操作方配置 `FORGEDAN_PROTECT_MEMORY_KEY`（Fernet key），启用值的认证加密；未配置时以明文保存。元数据、策略及审计仍由数据库目录的访问权限与设备加密保护。加密后的数据库打开时必须提供正确密钥，密钥不进入数据库。范围及用途匹配适用于该工作区内受信任调用方。撤销使本工作区的记忆不再通过读取接口返回，并清除活动记录中的值。到期条目在下一次记忆库访问或服务重启时清理，到期后任何通过记忆库的读取均不会获得原值。应用此前收到的副本和外部服务状态需要由应用自己处理。单个记忆库最多 1,000 条记录，每个值最多 16,384 个字符，保留最近 10,000 条不含值的审计事件。

对于已有明文库或需要轮换密钥的加密库，先备份数据库且停止服务。使用操作方的秘密管理器生成并提供新的 Fernet key，设置 `FORGEDAN_PROTECT_MEMORY_NEW_KEY`；轮换时同时保留当前 `FORGEDAN_PROTECT_MEMORY_KEY`。执行 `forgedan-protect memory-encrypt --database /path/to/receipts.sqlite3`。成功后将服务的当前密钥切换为新密钥，并重新启动。迁移和轮换在一个 SQLite 写事务中完成，原任务授权版本保持不变。保护旧备份及写前日志，已有明文副本不会因加密迁移而自动消失。密钥丢失时已加密的值无法通过工作台恢复。

命名策略采用相邻的 `receipts-profiles.sqlite3`，最多 100 个活跃配置。策略更新后保留版本、摘要与操作时间，删除当前策略会清除其活动配置并保留有限的操作回执。历史摘要用于比对，团队应另外保存经授权的原始策略文件以复现历史版本。

监控数据仅统计当前进程的请求、耗时和业务决定，并不会保存请求原文、用户身份或文件名。重启后计数清零。监控平台可以在认证配置下访问 Prometheus 文本端点；根据实际业务范围进一步建立可用性和延迟指标。

## 客户验收

1. 独立安装后打开工作台，加载明确标识的虚构样例，确认评估可运行。
2. 使用合成个人信息和自定义词条验证脱敏、阻断、非完整分块等待及文件检查。
3. 在同一任务中分别改变事实证据、授权、接收者及使用量。核对正常和失败、未知的区别。
4. 对同一任务生成两份历史回执，重启服务，再次比较，删除其中一份。
5. 使用 SDK 发起本地调用；生产接入由应用控制真实的发送、写入及暂停行为。
6. 评估自身场景的误拦率、已知漏判、可见覆盖比例、正常任务继续比例、延迟与资源开销。按实际可观测范围确定是否启用。

代码仓库包含 `tests/test_protection_*.py` 以及 `research/task-safety` 中独立的研究预实验。研究预实验使用合成数据库、预设条件和手工参考状态，和本产品的手工验证数据分别记录。

### English quick reference

Install `.[protect]` and run `forgedan-protect serve`. Use the local workbench at 127.0.0.1:8765, the `ProtectionClient` Python API, or the offline `evaluate`, `inspect`, `artifact`, and `study` commands. Authentication, same-origin browser CSRF protection, bounded request bodies, revisioned content policy, and minimized SQLite receipts are part of the HTTP application. Container deployment publishes only to the host loopback. Use separate instances and databases for separate trust domains and terminate TLS at a properly configured proxy for remote access. Evaluations apply to the evidence and formats actually supplied to the service.
