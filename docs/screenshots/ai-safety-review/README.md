# AI safety review and automatic protection / AI 安全分析与自动防护

The running workbench imported the public FORGEDAN repository, collected read-only evidence from commit `315c8de8fb861850e7176edbc1bcdcefc7367735`, and showed five observed controls and seven review items over 295 inspected files. This is a static control assessment, with recommendations and bounded location references.

实际工作台导入 FORGEDAN 公开仓库，对提交 `315c8de8fb861850e7176edbc1bcdcefc7367735` 进行了只读检查，覆盖 295 个文件，显示 5 项已观察防护、7 项需要核实。报告基于静态控制信号，附修复建议和有限证据位置。

| Workflow / 流程 | Actual screenshot / 实际截图 |
|---|---|
| Home and quick entry / 首页快速入口 | [View](ai-safety-home-zh.png) |
| Completed repository review / 实际仓库分析结果 | [View](ai-safety-report-zh.png) |
| Prioritized findings with recommendations / 优先核实项与建议 | [View](ai-safety-priority-findings.png) |
| Application guard configuration / 应用自动防护接入 | [View](ai-safety-integration-zh.png) |
| Mobile report / 移动端报告 | [View](ai-safety-mobile-report.png) |

The profile IDs, digest and local endpoint displayed in the integration screenshot belong to an isolated synthetic verification workspace. Public screenshots include only the public project and synthetic configuration. No model API credential or private repository inventory is included.

接入截图中的配置及地址来自隔离合成验证环境。公开截图仅包含本公开项目及合成配置，不包含模型访问凭据或私人仓库清单。

[Release verification / 发布验证](../../protection-release-check.md)
