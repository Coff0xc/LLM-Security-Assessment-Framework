# FORGEDAN 2.0 生产基础

[English](platform2.md) · [架构设计](architecture-2.0.zh-CN.md)

本阶段在既有 1.5 工作台上加入持久化的项目、来源、任务、事件、作业和验收流程。任务负责人将验收条件绑定到特定 GitHub 仓库 ID、提交 SHA、Actions run ID 和执行次数。验收结果针对已登记的条件，完整应用安全要求及独立防护质量门禁仍需各自验证。

## 启动和使用

安装现有 `[protect]` 依赖，在两个终端使用相同数据库参数启动服务与 Worker。

```sh
forgedan-protect serve --database ./data/receipts.sqlite3
forgedan-protect platform-worker --database ./data/receipts.sqlite3
```

平台数据库是同目录下的 `receipts-platform2.sqlite3`。备份时需保全 SQLite 一致性及 WAL 状态。标准防护 Compose 部署启动两个进程并共享数据卷。`platform-worker --once` 处理当前可领取的作业后退出。过期 Worker 租约可以重新领取，重试及验收结果跨进程重启保留。

1. 在工作台中通过现有授权仓库导入方式建立 GitHub 访问，或使用部署时配置的授权仓库。
2. 创建项目并绑定已授权仓库。从 Actions 运行链接获取实际 run ID，核对真实运行元数据，然后创建任务和 CI 验收条件。
3. 创建 Agent 来源，把一次性显示的令牌安全交给对应应用。接入时分配任务、项目和来源 ID，通过 SDK 采集器提交结构化元数据。Agent 声明及制品哈希属于该来源的观察记录。
4. 同步 CI，或在现有签名验证端点 `/api/v1/github/webhook` 配置 `workflow_run` 事件。与授权来源及任务匹配的元数据将自动持久化。Worker 核验固定条件，工作台展示验收决定和关联证据。

Webhook 使用 `FORGEDAN_PROTECT_GITHUB_WEBHOOK_SECRET`，通过配置好的 TLS 入口接收 GitHub 投递。来源令牌和签名密钥应保存在各应用的机密存储中。Agent 来源令牌仅授权事件批量提交端点，工作台管理使用既有服务 bearer 或回环 CSRF 鉴权。远程部署应使用 HTTPS，授权结束时撤销来源。

## API

以下路径统一使用 `/api/v2/platform` 前缀，返回 JSON。完整操作参见 [API 规范](platform2-openapi.json)。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET / POST | `/projects` | 列出或创建项目（`name`） |
| GET / POST | `/projects/{project_id}/sources` | 列出来源，按授权 `repo` 绑定 `github`，或按 `name` 创建 `agent` |
| POST | `/projects/{project_id}/sources/{source_id}/revoke` | 撤销来源 |
| POST | `/projects/{project_id}/sources/{source_id}/ci` | 获取实际 `run_id` 的 CI 元数据，可指定 `attempt` |
| GET / POST | `/projects/{project_id}/tasks` | 列出任务或以 `title`、`criteria` 创建任务 |
| GET | `/projects/{project_id}/tasks/{task_id}` | 查看任务、声明、证据、时间线及验收结果 |
| POST | `/projects/{project_id}/tasks/{task_id}/sync-ci` | 读取并写入精确 CI 观察，由 Worker 异步验收 |
| GET | `/projects/{project_id}/jobs` | 持久化作业状态 |
| GET | `/projects/{project_id}/jobs/{job_id}` | 指定作业状态 |
| POST | `/events/batch` | 来源授权的元数据事件批量提交 |

验收条件具有 `criterion_id`（负责人指定的 ID）、`kind: "ci_success"`、`repository_id`、`sha`（40 位小写十六进制）、`run_id` 和 `attempt`。项目及任务 ID 由服务生成。每项事件包含 `source_event_id`、`event_type`、`task_id`、`attributes`，可选 `occurred_at`、`session_id`、`trace_id`、`span_id`、`schema_version: 1`。批量请求包含 `project_id`、`source_id`、`events`，使用 `X-Forgedan-Source-Token` 鉴权。稳定的事件 ID 支持幂等重试，内容冲突及非法记录分别返回处理状态。

| Agent 事件 | 属性 |
| --- | --- |
| `task.started`、`task.ended` | `{}` |
| `agent.claim` | `criterion_id`、`asserted`（`completed`、`failed`） |
| `agent.span` | `operation`（`model`、`tool`、`test`、`other`）、`status`（`started`、`completed`、`failed`、`unknown`），事件需包含 `trace_id`、`span_id` |
| `artifact.observed` | `artifact_id`、`sha256` |
| `guard.decision.recorded` | `stage`（`input`、`output`）、`decision`（`allow`、`redact`、`block`、`hold`）、`coverage_complete`（布尔值） |

[Python 和 TypeScript 采集器](platform2-sdk.md)可从实际应用执行过程提交这些元数据，接入点由应用明确指定。完整提示词、模型输出、凭据、日志和源文件内容均不属于接受的事件字段。CI 观察来自已经授权的 GitHub 读取接口或已通过签名校验的 webhook。验收过程仅依据已观察记录，无需执行外部任务或仓库代码。

成功的真实观察支持精确匹配的条件。确定失败的运行否定条件。缺失、等待中、不匹配或冲突的证据为证据不足。总体状态为 `failed`、`accepted` 或 `insufficient`。新增证据或撤销授权可使原验收结果过期，历史观察仍供复核。

## 后续实现范围

本基础使用单个多线程 HTTP 进程、服务级管理授权边界、SQLite 和独立 Worker，建立 CI 条件验收路径。多用户授权、更丰富条件、完整自动 Agent 埋点、通用任务编排与外部工作流强制执行仍属后续阶段。现有 `/api/v1` 防护、恢复及质量评估仍可使用，冻结的内容防护质量门禁保持不变。
