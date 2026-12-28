# FORGEDAN

**保护敏感信息，验证 AI 辅助任务的真实结果。**

[English](README.md) · [产品架构](docs/architecture.zh-CN.md) · [2.0 架构设计](docs/architecture-2.0.zh-CN.md) · [使用文档](#使用文档)

[![开源协议](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/workflows/ci.yml/badge.svg)](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/workflows/ci.yml)
[![防护工作台](https://img.shields.io/badge/workbench-1.5.0-blue.svg)](CHANGELOG.md)

FORGEDAN 是一款可在本地部署的 AI 安全工作台，面向开发者、安全研究员和应用团队。它帮助用户检查 AI 接收或生成的信息，依据证据评估 AI 辅助任务，控制长期记忆的使用，并在部署前验证防护质量。

![FORGEDAN 任务验收工作台](docs/screenshots/platform2/task-acceptance-zh.png)

2.0 首批生产基础围绕项目、授权来源接入、任务验收和执行观测组织首页。独立防护工具提供文本与文件检查、记忆管理和任务安全评估，同一工作台保留仓库导入与高级工具。

## 三条实际使用路径

- **任务验收与执行观测** — 创建项目并接入授权仓库和 Agent 来源，为任务选择实际 CI 运行。独立 Worker 根据观察证据核对固定验收条件，保存当前结论及关联证据。SDK 提交结构化执行元数据。
- **仓库安全分析** — 从已授权 GitHub 账户选择项目并发起分析。工作台读取指定版本的静态 AI 防护控制证据，按已观察、需要确认和证据不足展示检查结果、能够定位的文件与行号，以及建议的修复动作。
- **应用自动防护** — 在工作台使用当前安全策略创建或选择应用配置，将固定版本的配置接入 Python 或 TypeScript SDK。宿主应用通过防护适配器执行已有的模型调用，输入未获放行时停止请求，输出未获放行时暂停交付。当策略版本或证据不符合要求时，流程暂停交付。

[任务验收指南](docs/platform2.zh-CN.md) · [仓库 AI 安全分析指南](docs/protection-repository-risk.md) · [自动防护接入指南](docs/automatic-protection.md) · [实际工作台截图](docs/screenshots/ai-safety-review/README.md)。

| 仓库 AI 安全分析 | 接入自动防护 |
| --- | --- |
| [![仓库分析报告](docs/screenshots/ai-safety-review/ai-safety-report-zh.png)](docs/screenshots/ai-safety-review/ai-safety-report-zh.png) | [![自动防护配置](docs/screenshots/ai-safety-review/ai-safety-integration-zh.png)](docs/screenshots/ai-safety-review/ai-safety-integration-zh.png) |

## 解决什么问题

| 问题 | FORGEDAN 的解决方式 |
| --- | --- |
| AI 接收或输出了私人信息 | 在分享前检查文本和支持的文件结构。文本检查可给出脱敏候选或阻断决定，文件检查会标记需关注的发现。 |
| AI 声称任务成功，实际缺少充分证据 | 将结论与提交的观测记录进行核对，可要求明确来源归属，并标记矛盾或证据不足的问题。 |
| 个人记忆超出授权范围被保存或使用 | 在本地保存经授权的记忆，管理使用目的、范围、有效期及撤销，并在返回记忆值前再次核对到期时间。任务恢复前逐一核查已声明的相关存储是否提供受限记忆的最新观测。 |
| 信息发送至未经批准的接收方或被用于未授权目的 | 依据允许的接收方、字段及用途，核查提供的数据流向观测记录。 |
| AI 任务中断后无法安全继续 | 核对当前授权和任务状态，可要求明确引用最新的操作结果证据，并依据观测结果提出恢复建议。 |
| 多个模型的共同结论可能掩盖错误 | 将模型判定与独立参考标注进行比较，衡量共识及共同错误。 |
| 防护更新可能引入新的识别错误 | 运行独立标注的测试样本，比较不同版本，发布前记录漏判、泄漏和误报情况。 |
| 安全发现难以追查和验证 | 支持 GitHub 仓库与 Pull Request 审查、Actions 证据导入，以及保存的源码审查和评估报告复验。 |

## 产品功能展示

工作台采用锻钢黑、铜橙色操作控件和冷青色证据提示。任务审查将编辑器、实时证据索引及按风险优先展示的结果整合在同一个流程中。请求处理、进度、判定及状态变化均提供专门的动效及无障碍反馈。

| 任务安全审查 | 内容安全预检 |
| --- | --- |
| [![任务审查](docs/screenshots/operator-workflows/operator-task-demo.png)](docs/screenshots/operator-workflows/operator-task-demo.png) | [![内容预检](docs/screenshots/operator-workflows/operator-privacy-demo.png)](docs/screenshots/operator-workflows/operator-privacy-demo.png) |

检查自己的仓库时，选择「从 GitHub 导入仓库」，按名称筛选已授权账户可访问的仓库，点击「导入并使用」，即可检查默认分支。失败的工作流和检查项可直接跳转到 GitHub 对应记录。服务通过部署方在服务主机配置的 GitHub 账户建立授权。

[操作流程截图及验证](docs/screenshots/operator-workflows/README.md) · [锻造与淬火视觉设计验证及动效录制](docs/screenshots/foundry-quench/README.md)。

以下为既往版本的功能展示截图，来自当时实际运行的工作台，使用合成样例和公开仓库的真实证据。相关测试保留于[原截图验证记录](docs/screenshots/workbench-verification.md)。

### 检查与保护信息

| 文本保护 | 文件检查 |
| --- | --- |
| [![文本保护](docs/screenshots/workbench-content.png)](docs/screenshots/workbench-content.png) | [![文件检查](docs/screenshots/workbench-artifact.png)](docs/screenshots/workbench-artifact.png) |
| 识别敏感信息，查看脱敏结果及放行决定。 | 检查支持的文件结构，查看发现项及检查范围。 |

| 本地记忆 | 授权撤销 |
| --- | --- |
| [![记忆管理](docs/screenshots/workbench-memory.png)](docs/screenshots/workbench-memory.png) | [![授权撤销](docs/screenshots/workbench-memory-revoked.png)](docs/screenshots/workbench-memory-revoked.png) |
| 授予并核查本地记忆的使用授权。 | 撤销授权，并验证访问已被拒绝。 |

| 防护策略 | 应用策略 |
| --- | --- |
| [![防护策略](docs/screenshots/workbench-policy.png)](docs/screenshots/workbench-policy.png) | [![应用策略](docs/screenshots/workbench-profiles.png)](docs/screenshots/workbench-profiles.png) |
| 配置敏感信息类别、自定义词条及可选本地识别要求。 | 为不同应用维护独立且可追溯版本的防护策略。 |

### 评估 AI 辅助任务

| 任务评估 | 评估历史 |
| --- | --- |
| [![任务评估](docs/screenshots/workbench-task-zh.png)](docs/screenshots/workbench-task-zh.png) | [![评估历史](docs/screenshots/workbench-history.png)](docs/screenshots/workbench-history.png) |
| 根据提供的观测记录，核查事实、记忆使用、数据去向、任务恢复、预算及覆盖范围。 | 查看保存的评估摘要，并比较不同时间的判定变化。 |

| 模型研究 |
| --- |
| [![模型研究](docs/screenshots/workbench-study.png)](docs/screenshots/workbench-study.png) |
| 根据人工参考标注比较模型判定，并识别共同错误。 |

### 部署前验证防护质量

| 发布检查 | 质量反馈 |
| --- | --- |
| [![发布检查](docs/screenshots/workbench-gate.png)](docs/screenshots/workbench-gate.png) | [![质量反馈](docs/screenshots/workbench-feedback.png)](docs/screenshots/workbench-feedback.png) |
| 执行具有明确预期结果的测试，依据发布要求查看判定。 | 审查标注样本、保存固定评估数据集，并比较防护版本。 |

| 质量评估报告 | 版本比较 |
| --- | --- |
| [![质量评估报告](docs/screenshots/workbench-feedback-report.png)](docs/screenshots/workbench-feedback-report.png) | [![版本比较](docs/screenshots/workbench-feedback-comparison.png)](docs/screenshots/workbench-feedback-comparison.png) |
| 查看实测检测质量及不同语言的评估结果。 | 对同一组样本比较版本，明确未通过的发布条件。 |

| GitHub 工作台 | Actions 结果 |
| --- | --- |
| [![GitHub 工作台](docs/screenshots/workbench-github.png)](docs/screenshots/workbench-github.png) | [![Actions 结果](docs/screenshots/workbench-github-actions.png)](docs/screenshots/workbench-github-actions.png) |
| 使用现有授权的 GitHub 账户选择仓库。 | 查看所选版本已经记录的 CI 结果。 |

| 源码审查 | 证据校验 |
| --- | --- |
| [![源码审查](docs/screenshots/workbench-source.png)](docs/screenshots/workbench-source.png) | [![证据校验](docs/screenshots/workbench-source-verify.png)](docs/screenshots/workbench-source-verify.png) |
| 查看与仓库具体版本对应的源码证据。 | 重新执行审查，并校验导出报告。 |

| Pull Request 审查 | 审查报告复验 |
| --- | --- |
| [![Pull Request 审查](docs/screenshots/workbench-github-pr.png)](docs/screenshots/workbench-github-pr.png) | [![审查报告复验](docs/screenshots/workbench-github-pr-verification.png)](docs/screenshots/workbench-github-pr-verification.png) |
| 比较 Pull Request 两个明确版本的源码证据。 | 重新执行所选审查并校验报告。 |

| Actions 产物 | 导入报告校验 |
| --- | --- |
| [![Actions 产物](docs/screenshots/workbench-github-artifacts.png)](docs/screenshots/workbench-github-artifacts.png) | [![导入报告校验](docs/screenshots/workbench-github-import.png)](docs/screenshots/workbench-github-import.png) |
| 查看所选 Actions 运行中发布的可用证据。 | 导入历史报告并校验归档、数据结构及内部一致性。 |

| 集成与证据 |
| --- |
| [![集成与证据](docs/screenshots/workbench-integration.png)](docs/screenshots/workbench-integration.png) |
| 查看服务连接信息和可用的应用接口。 |

## 产品架构与保护流程

```mermaid
flowchart TD
    A[用户或应用] --> B[工作台或应用接口]
    B --> C["选择审查对象<br/>文本或文件 · 任务 · 记忆"]
    C --> D["本地防护检查<br/>内容识别与策略<br/>任务证据与恢复<br/>授权范围及有效期"]
    D --> E["返回审查结果<br/>文本：允许、脱敏、暂停或阻断<br/>文件：检查发现<br/>任务：通过、失败或未知<br/>记忆：允许或拒绝访问"]
    E --> F["应用执行<br/>防护决定"]
    E --> G["保存允许留存的<br/>评估摘要"]
    H["标注评估样本与<br/>授权 GitHub 证据"] --> I["复验报告与<br/>发布质量检查"]
    G --> I
```

工作台运行在部署者控制的设备或基础设施上，提供浏览器界面、应用接口、命令行和开发者工具。实际应用负责提供可信的任务观测记录，并将防护决定应用于信息读取、发送和操作执行等检查点。

[查看详细产品架构与保护流程](docs/architecture.zh-CN.md)，了解数据路径、策略检查、本地存储、可选识别模型、恢复决定及证据复验的边界。

## 快速开始

建议使用 Python 3.12。在终端运行以下命令。

```sh
git clone https://github.com/Coff0xc/LLM-Security-Assessment-Framework.git
cd LLM-Security-Assessment-Framework
python -m pip install ".[protect]"
forgedan-protect serve
```

访问 [http://127.0.0.1:8765](http://127.0.0.1:8765)。工作台内置合成样例，无需提交私人数据或配置外部 AI 服务即可体验各项功能。

可选多语言本地识别模型的安装方法见[模型安装与验证指南](docs/protection-semantic.md)。应用开发者可使用 [Python 与 HTTP API 指南](docs/protection-api.md) 或 [TypeScript SDK](sdk/typescript/README.md)。其他部署方式见[部署与使用手册](docs/protection.md)。

FORGEDAN 2.0 首批生产基础加入授权 CI 证据及 Agent 元数据的持久化任务验收。使用 `forgedan-protect platform-worker` 启动独立 Worker，参阅[平台操作与接入指南](docs/platform2.zh-CN.md)。

## 质量与能力边界

2.0 首批生产基础最新开发验证包括 642 项生产 Python 测试、47 项研究与跨度诊断测试、23 项 TypeScript 测试（含真实 HTTP 与授权 GitHub 接入）、64 个现有 v1 API 路径、10 个 v2 平台路径及九种界面语言。历史评估库已归档，保留 998 个合成样本、17 个固定数据集及 66 份报告。当前版本工作区已录入 384 项样本、8 个固定数据集、8 份生产策略评测报告，并保留独立的模型实验及复验证据。

**最新独立内容防护评测尚未达到发布要求。** 在覆盖 16 种语言、96 项此前未参与开发调优的合成样本中，当前固定 Horizon 混合检测结果如下。

| 指标 | 实测结果 |
| --- | ---: |
| 敏感样本识别率（召回率） | 68.75% |
| 判为敏感的样本中真正敏感的比例（精确率） | 94.29% |
| 评估覆盖率 | 100% |
| 未识别的敏感样本 | 15 项 |
| 输出中仍出现的标注敏感值 | 38 项 |
| 返回放行文本的样本中未覆盖的标注字符 | 1,658 个 |

覆盖率表示样本是否已完成评估。同一独立数据集上，冻结的 Horizon、GLiNER2 和 PII-Tracer 实验类别融合测得 72.92% 召回率、94.59% 精确率、97.92% 覆盖率，仍有 26 项字面值泄漏。识别了 12/16 项政府身份及 2/16 项凭据案例，21 个凭据类别的长标注仍均无法完整覆盖，候选未通过发布门禁。上述评测使用合成数据。FORGEDAN 检查调用方明确提供的信息和证据，实际应用负责执行授权和防护决定。不支持或证据不足的检查可能需要人工复核后才能放行。

[质量评测](docs/protection-quality.md)、[评估与反馈流程](docs/protection-flywheel.md)及[验证报告](docs/protection-release-check.md)记录了实际失败情况、测试条件和复验方法。

## 使用文档

| 文档 | 内容 |
| --- | --- |
| [产品架构](docs/architecture.zh-CN.md) | 详细系统组成、数据路径与保护流程 |
| [2.0 任务验收](docs/platform2.zh-CN.md) · [事件 SDK](docs/platform2-sdk.md) · [平台 API](docs/platform2-openapi.json) | 持久验收条件、授权 CI 证据、Agent 元数据和 Worker 部署 |
| [部署与使用](docs/protection.md) | 安装、工作台操作和部署方案 |
| [开发者 API](docs/protection-api.md) · [API 规范](docs/protection-openapi.json) | 应用接入及请求、响应契约 |
| [本地识别模型](docs/protection-semantic.md) | 模型安装、验证和检测范围 |
| [模型研究评测](research/protection/GLINER2.md) | 固定模型离线比较、置信校准与真实推理复验 |
| [GitHub 集成](docs/protection-github.md) | 授权仓库接入与可复验审查 |
| [质量评测](docs/protection-quality.md) · [质量反馈](docs/protection-flywheel.md) | 评估数据、实测质量和发布要求 |
| [安全评估报告样例](docs/sample-report-pack/ready-for-handoff/README.md) | 可验证的报告及交付记录 |
| [多语言支持](docs/protection-locales.md) · [更新日志](CHANGELOG.md) | 支持的语言及产品版本记录 |

## 参与贡献与开源协议

请参阅[贡献指南](CONTRIBUTING.md)及[安全问题报告规范](SECURITY.md)。测试时请使用合成数据或已获得授权的数据。FORGEDAN 采用 [MIT 开源协议](LICENSE)。
