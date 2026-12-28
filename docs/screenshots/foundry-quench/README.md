# FORGEDAN · Foundry and Quench / 锻造与淬火

The redesigned protection workbench uses steel surfaces, copper actions and cyan evidence cues. Controls and status signals respond to real application activity. All images and the animation below are drawn from the running local workbench, using synthetic examples and public repository metadata.

新版防护工作台以锻钢质感、铜橙操作色及冷青证据色构建视觉体系。控件与状态提示响应实际应用活动。以下图片及动效录制均来自真实运行的本地工作台，使用合成样例与公开仓库元数据。

![English overview](overview.png)

[中文概览](overview-zh.png) · [English task review](task.png) · [中文任务审查](task-zh.png) · [Content preflight / 内容预检](content.png)

## Interaction / 交互

![Recorded workbench interaction](interaction-preview.gif)

The recording captures loading the built-in task example, moving between evidence groups and submitting a review through the real local HTTP API. An isolated browser added a short request delay so that the pending state could be recorded. The displayed verdict counts come from the returned application response.

录制包含载入内置任务样例、在证据分组间跳转及向实际本地 HTTP API 提交审查。隔离浏览器添加了短暂的请求延迟，以完整捕获处理中状态。结果中的各类判定数量来自应用真实响应。

## Complete view gallery / 全部视图

| View / 视图 | Screenshot / 实机截图 |
|---|---|
| Overview / 概览 | [View](views/overview.png) |
| Task safety / 任务安全 | [View](views/task.png) |
| Content preflight / 内容预检 | [View](views/content.png) |
| Artifact preflight / 文件预检 | [View](views/artifact.png) |
| GitHub evidence / GitHub 证据 | [View](views/github.png) |
| Source assurance / 源码验证 | [View](views/source.png) |
| History / 评估记录 | [View](views/history.png) |
| Model study / 模型研究 | [View](views/study.png) |
| Quality feedback / 质量反馈 | [View](views/feedback.png) |
| Release gate / 发布门禁 | [View](views/gate.png) |
| Memory vault / 本地记忆 | [View](views/vault.png) |
| Policy / 安全策略 | [View](views/policy.png) |
| Profiles / 策略配置 | [View](views/profiles.png) |
| Integration / 应用接入 | [View](views/integration.png) |

[Mobile task review / 移动任务审查](mobile-task.png) · [Tablet task review / 平板任务审查](tablet-task.png)

## Verification / 验证

The browser verification ran in Chromium on Windows with six simulated viewport sizes: 375×812, 390×844, 768×1024, 1366×768, 1440×900 and 1920×1080. All 84 view/viewport combinations were checked and the 60 additional below-fold captures reviewed. There was no horizontal page overflow or recorded JavaScript error.

浏览器验证在 Windows Chromium 中进行，使用上述六种模拟视口。全部 84 个视图与视口组合均已检查，另人工查看 60 张下方内容截图。没有横向页面溢出或记录到的 JavaScript 异常。

| Actual interaction / 实际交互 | Desktop / 桌面 | Tablet / 平板 | Mobile / 移动 |
|---|---|---|---|
| Demo, live evidence counts, edit and focus / 样例、实时证据计数、编辑与焦点 | Pass | Pass | Pass |
| Busy button and pending request, real verdict meter / 按钮加载、实际请求及判定分布 | Pass | Pass | Pass |
| Stale result and real review refresh / 结果过期与重新审查 | Pass | Pass | Pass |
| Content preflight via the local API / 实际内容预检 | Pass | Pass | Pass |
| Touch navigation, Escape and restored focus / 触控导航、Escape 关闭及焦点恢复 | — | Pass | Pass |
| Nine locales and reduced-motion preference / 九语言与减少动效 | Pass | — | — |

The browser report contains 15 passing interaction groups. Physical mobile devices and browser engines other than Chromium were outside this visual verification. The frontend changes do not modify detector decisions or quality requirements. See the [release verification record](../../protection-release-check.md) for the test and distribution package results.

浏览器记录包含 15 组通过的交互检查。本次视觉验证未覆盖物理移动设备和 Chromium 以外的浏览器引擎。模型防护判定及质量要求沿用现有实现。软件测试与安装包结果见[发布验证记录](../../protection-release-check.md)。
