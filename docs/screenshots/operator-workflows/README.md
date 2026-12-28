# Operator workflows / 操作人员工作流程

The workbench home presents everyday actions and keeps specialist tools in an expandable navigation group. Screenshots use the built-in synthetic examples and the public project repository, captured in the running local workbench.

新版首页直接展示日常操作目标，高级功能可通过折叠菜单进入。以下截图来自实际运行的工作台，内容采用内置合成样例和公开项目仓库。

![中文首页](operator-home-zh.png)

[English home](operator-home-en.png) · [Mobile home / 移动首页](operator-mobile-home.png)

| Workflow / 工作流程 | Screenshot / 截图 |
|---|---|
| One-click privacy check / 一键隐私检测 | [Actual result](operator-privacy-demo.png) |
| One-click task evidence review / 一键任务审查 | [Actual result](operator-task-demo.png) |
| GitHub repository imported and selected / 仓库导入及选中 | [Imported repository](operator-github-imported.png) |
| Real CI conclusions / 真实 CI 判定和失败记录 | [Repository evidence](operator-github-result.png) |

## Verified behavior / 验证

- Home demonstrations invoke the existing local inspection and task-review APIs. The synthetic text produces email and phone findings with a redacted candidate; the task example produces 19 evidence checks.
- The browser imported the project's public repository from an authenticated GitHub account into a fresh local database, checked its default branch, showed the actual failed Actions and commit-check records, and recovered the imported selection after reload.
- Desktop and mobile Chromium checks passed, including the expandable navigation, the chooser, filtering, selection, and nine-language switching. Private repository inventory is visible only in the authenticated local interface; public screenshots contain the public project alone.
- The existing APIs, SDKs, model decisions, and quality requirements are unchanged.

- 首页样例调用现有本地检测及任务审查 API。合成文本产生邮箱及电话号码发现项和脱敏候选，任务样例产生 19 个证据检查结果。
- 浏览器在空白本地数据库中从已经授权的 GitHub 账户导入本项目公开仓库，检查默认分支，显示实际返回的失败工作流和提交检查记录，刷新后恢复导入的仓库选择。
- 桌面和移动 Chromium 验证通过，覆盖折叠导航、选择器、筛选、选择及九种语言切换。私人仓库列表仅显示于已授权的本地界面，公开截图仅包含本项目公开仓库。
- 现有 API、SDK、模型判定和质量要求沿用原实现。

See the [release verification](../../protection-release-check.md) for software-test details. 软件测试情况见[发布验证](../../protection-release-check.md)。
