# Repository AI safety review / 仓库 AI 安全分析

## 操作人员快速开始

1. 启动 FORGEDAN，进入 GitHub 仓库页面。
2. 从已经授权的 GitHub 账户选择并导入自己的项目，选择分析操作。默认使用仓库的默认分支，也可以指定版本。
3. 查看工作台的分析摘要，优先处理标为需要确认的控制项；按报告提供的文件、行号及建议核查应用实现。
4. 完成实际修复后重新分析新提交，并在应用接入页面选择固定策略配置，以 [自动防护 SDK](automatic-protection.md) 接入真实业务模型调用。

结果以静态控制证据为依据，包含所检查的具体提交和范围。已观察表示在支持的源码或配置语法中找到相关信号。需要确认表示在已检查范围内没有观察到所需控制信号，应由开发者验证应用是否以其他方式实现。未知表示未能收集充分证据。只有宿主应用及部署环境的实际观测才能确认运行时保护效果。

仓库访问沿用 [GitHub 授权和缓存机制](protection-github.md)。用户明确选择项目后才允许准备授权提交的只读 Git 对象。私有仓库的访问由服务主机配置的授权 Git 凭据负责，分析结果按明确选定的提交关联并包含报告摘要。不会执行所获取的源码。

## Operator quick start

1. Open FORGEDAN and select the GitHub repository view.
2. Choose and import a project accessible to your authorized GitHub account, then start the analysis. It uses the default branch unless a specific revision is selected.
3. Review the summary. Prioritize controls that need confirmation, follow the available file and line references, and verify or implement the recommended protection in your application.
4. Review the new commit after implementing the fixes, then select a pinned application policy in the integration view and use the [automatic protection SDK](automatic-protection.md) around the real model callback your application owns.

The assessment records static control evidence, the exact inspected revision and the available coverage. Observed identifies a signal in supported source or configuration syntax. Needs review means the applicable control signal was absent within the inspected scope and the application should be checked for equivalent protection. Unknown means insufficient evidence was available. Runtime enforcement requires observations from the host application and deployment.

The existing [GitHub authorization and cache mechanism](protection-github.md) governs repository access and read-only preparation of explicitly selected commits. Private repository transfers require authorized Git credentials on the service host. The report binds evidence to the resolved commit and has a content digest. Repository source is never executed.

## API / 应用接口

`POST /api/v1/github/ai-safety-review` accepts the registered repository name, an optional ref and an optional asynchronous flag. With `async: true`, poll the returned job ID through `GET /api/v1/github/jobs/{job_id}`; the completed job's result contains the static assessment report, coverage, checks, available evidence and recommendations. The report is temporary unless the operator explicitly copies or retains it through the application's own evidence workflow.

请求字段为已登记的仓库名称、可选版本及可选异步标志。设置 `async: true` 后使用返回的作业标识轮询 `GET /api/v1/github/jobs/{job_id}`。已完成作业的结果包含检查摘要、覆盖范围、具体检查结果、可用证据位置及修复建议。

```json
{
  "repo": "your-org/your-project",
  "async": true
}
```

The [OpenAPI document](protection-openapi.json) describes the complete response schema. Keep repository reports within the authorized workspace; use the exact commit and report digest when recording a finding or comparing assessments.

完整字段以 [OpenAPI 规范](protection-openapi.json) 为准。记录检查结果与比较不同版本时保留具体提交及报告摘要。
