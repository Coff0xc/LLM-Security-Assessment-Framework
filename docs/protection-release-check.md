# FORGEDAN protection workbench · 本地交付验证

## FORGEDAN 2.0 首批生产基础 · 2026-12-29

完成统一项目、来源、固定验收条件、事件、会话/轨迹/跨度、声明、证据、作业、评估数据结构与持久化 Worker。现有 1.5 接口及冻结内容防护要求继续适用。

| 验证项目 | 实际结果 |
|---|---|
| 公共 GitHub 实际 CI | [CI run 52372823477](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52372823477)，仓库 ID `1121525555`，提交 `8d3e2277d15f1118fe658d1d18c9fbc9ab3d7c46`，执行次数 1，已完成，成功 |
| 任务验收闭环 | 使用实际 SDK 回环提交 5 条元数据，复投 5 条均幂等识别；独立 Worker 处理 6 个持久作业，精确条件获通过，错误 SHA 条件为证据不足。通过结果关联实际 CI 观察事件 ID，同一上下文仅保留一次验收评估 |
| 工程回归 | 642 项 Python、23 项 TypeScript（含实际授权 GitHub、真实 HTTP、v2 来源提交）及 47 项研究测试通过；Black 与 Flake8 通过。首批、第二批常规 GitHub CI、Windows/macOS/Linux 安装及容器 smoke 全部通过 |
| 浏览器工作台 | 15 项真实操作验证，包括授权仓库来源绑定、CI 条件创建、Agent 声明证据不足、同步后验收通过、证据跳转、撤销后旧验收过期、九语言切换；桌面 17 页和移动端 8 页无横向溢出，JavaScript 异常 0；[浏览器验证记录](research/platform2-ui-verification.json) |
| 独立安装 | 全新 target 使用实际 wheel 加载源码外包资源，平台测试 16/16 通过；两份 OpenAPI 和五项静态资源与源码逐字节一致，安装后的 Worker 对证据不足及 CI 支持的任务给出预期结果 |
| 发布门禁连续性 | 重构前 [52372823515](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52372823515) 与首批 [52376892850](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52376892850) 的 v2–v7 六组候选报告摘要、跨度报告摘要和门禁检查全部一致 |

| 冻结回归集 | 重构前后门禁 | 实际字面值泄漏 | 未覆盖放行字符 |
| --- | --- | ---: | ---: |
| v2–v4 | 通过 | 0 | 0 |
| v5 | 失败 | 3 | 22 |
| v6 | 失败 | 10 | 131 |
| v7 | 失败（召回率 88.89%，要求至少 90%） | 12 | 152 |

公开最小化证据见 [真实 CI 验收记录](research/platform2-ci-verification.json)（仓库 LF 文件 SHA-256 `99dac9a5640ae6c58b98cd6dd7c304fee5a4b0c4dd6a0890b47071d4cb0375c2`）和[六组冻结回归比较](research/platform2-quality-continuity.json)。本地原始 GitHub 报告、复验脚本、首次测试及复验结果保留于 `dist/platform2-verification/`。最终独立安装包 SHA-256 `25fdb50f656c344c67ef7d9cf2a07eb19709023d95f41344f3e58b482595e7b4`，安装证据位于 `dist/platform2-verification/installed-wheel-check/final-lf-readme/`。

English summary. The first platform foundation records task criteria, typed execution metadata and authorized CI observations in a persistent database. In the actual GitHub test the exact successful run supported the task, a mismatched commit produced insufficient evidence, five Agent events were accepted and five retries were deduplicated. Six durable jobs were processed by a separate Worker; identical evaluations were reused. Local engineering verification passed 642 Python, 23 TypeScript and 47 research tests, and actual browser checks covered the new and existing pages. The pre-rebuild and first implementation GitHub Actions artifacts show identical candidate quality-report and span-report digests and checks across all six frozen regression cohorts. V5–V7 retain their observed disclosure and recall failures.

## 授权仓库 AI 安全分析与自动防护 · 2026-12-29

工作台支持从已授权 GitHub 账户直接导入并分析仓库，按 12 项静态 AI 安全控制输出已观察、需要核实及证据不足状态。报告包含已解析的提交、覆盖范围、定位证据和修复建议。SDK 在宿主实际模型调用前后采用固定策略配置，校验配置 ID、版本、摘要及处置结果；支持显式来源和完整流缓冲，不能交付未经检查的响应。

| 验证项目 | 实际结果 |
|---|---|
| 真实公开项目 | 提交 `315c8de8fb861850e7176edbc1bcdcefc7367735`，295 文件已检查、164 排除、0 文件未知；5 项已观察、7 项需要核实，非已证实漏洞 |
| 精确复验 | 首次成功分析 30.36 秒，复验 24.23 秒；相同提交的源码报告摘要及检查完全一致，Python/TypeScript 均复算报告摘要 |
| 修复旧问题 | Windows 深路径下原真实分析返回 fetch_unavailable；仅补充专用 Git 命令的长路径配置后成功获取对象并复验 |
| 自动防护 | 独立真实 HTTP 和合成模型回调验证安全交换、敏感输入暂停、敏感输出暂停、分块及不完整流、明确授权脱敏、版本变化、文档来源与未知来源处理 |
| 浏览器与软件 | 625 项 Python、19 项 TypeScript（含真实 HTTP 与授权公开仓库）、47 项研究测试通过；84 个视口组合无横向溢出，桌面和移动端真实分析、中文报告复制、固定配置代码生成验证通过 |
| 独立安装 | 7 个界面资源逐字节一致，64 个 OpenAPI 路径；未登记仓库请求实际被拒绝 |

首次成功报告 SHA-256 `d1952970cbaa0cf878aecf1e889a77bbbb48c39e933b838d7d90862744686b2f`，源码报告摘要 `a456b478d5fd22e881faf8441ab8baa8c95d75fdca55851aa98041d0986ce213`。安装包 SHA-256 `204bb383f23cbf404d9c997669d2a89d5ec86e1ad5844e47f5f96fe016674e85`。真实公开截图见[AI 安全分析与自动防护](screenshots/ai-safety-review/README.md)，原始失败报告、复验及 SDK/浏览器日志保留于 `dist/frontend-craft-v3/ai-safety-delivery/`。模型检测判定及发布质量门禁沿用原要求。

English summary. The direct repository review inspected 295 files on the selected public commit and reported five observed controls and seven controls to verify. The immutable-commit replay reproduces the source digest and checks. The Windows long-path cache failure was reproduced before repair. Both SDKs check fixed profiles and complete input/output before release, with explicit input-source support and no premature streamed output. All 625 Python, 19 TypeScript and 47 research tests passed. The installed wheel serves seven matching workbench assets and exposes 64 API paths.


## 面向操作人员的工作流程 · 2026-12-29

新版首页提供真实的一键隐私检测和任务审查样例，日常功能直接进入，专业配置通过高级工具展开。GitHub 支持从已授权账号筛选仓库、显式导入、选中仓库并检查实际默认分支，失败的工作流及提交检查记录可直接打开原始 GitHub 页面。

| 验证项目 | 实际结果 |
|---|---|
| 浏览器操作 | 桌面 7 组检查及移动端 1 组组合检查通过，包括真实隐私及任务样例、空白数据库仓库导入、实际 CI 结论、刷新后保留记录、键盘导航及九语言切换 |
| 布局 | 14 个视图 × 6 种 Chromium 模拟视口，共 84 个组合，无横向溢出或 JavaScript 异常 |
| 策略 | 单独的真实请求核验确认隐私样例使用当前服务策略 |
| 软件测试 | 614 项 Python、15 项 TypeScript（含实际 HTTP 和已授权公共仓库联动）、47 项研究测试通过 |
| 独立安装 | 候选 wheel 的 7 个界面资源与源码逐字节一致；OpenAPI 63 个路径 |

独立安装包 SHA-256 为 `ea46c9c598e8c49412451376cef113f950e16bdba99881cae9d38581a3138b98`。证据见[操作流程截图及验证](screenshots/operator-workflows/README.md)。原始浏览器、布局与安装验证记录保留于 `dist/frontend-craft-v3/operator-verification/`。仓库清单仅用于已授权的本地界面，公开截图只展示本项目公共仓库。模型判定、独立数据及质量门禁保持原有要求。

English summary. The operator home provides one-click local privacy and task reviews. Authenticated repository discovery, explicit import, persistence, and default-branch CI evidence were verified through a fresh workspace using the public project repository. All 84 view and viewport checks, 614 Python tests, 15 TypeScript tests and 47 research tests passed. The installed wheel serves seven interface assets byte-for-byte and the OpenAPI document describes 63 paths. The current service policy and release quality thresholds still apply.

## 工作台视觉与交互升级 · 2026-12-28

| 验证项目 | 实际结果 |
|---|---|
| 浏览器布局 | 14 个视图 × 6 种视口，共 84 次检查，另有 60 张下方内容截图；无横向页面溢出或 JavaScript 异常 |
| 真实交互 | 桌面、平板和移动视口各通过 5 组检查，含证据跳转、真实请求进度、判定分布、结果过期及重新评估 |
| 无障碍与语言 | 九种语言切换、减少动效选项、键盘 Escape 与焦点恢复 |
| 软件测试 | 614 项 Python、15 项 TypeScript、47 项研究测试通过；界面 JavaScript 语法检查通过 |
| 隔离安装 | wheel 独立安装提供 7 个与源码逐字节一致的界面资源，OpenAPI 包含 63 个路径 |

工作台安装包 SHA-256 为 `121e893bb52eca6950dd33520458e9f207ff885e2a406550a290a4c365562b5f`（本地候选 wheel，软件包版本 1.2.0）。截图、真实交互录制和检查范围见[新版工作台验证记录](screenshots/foundry-quench/README.md)。浏览器原始记录与安装校验保留于 `dist/frontend-craft-v3/implementation/`。本轮未变更防护判定、独立数据或发布质量门禁。

English summary. The redesigned workbench passed all 84 view and viewport checks, 15 interaction groups and the nine-locale and reduced-motion checks. All 614 Python, 15 TypeScript and 47 research tests passed. The isolated wheel serves the updated interface assets byte-for-byte and exposes the 63 OpenAPI paths. The existing protection decision logic, independent datasets and quality thresholds are unchanged.


## 第九轮长上下文及多模型融合研究 · 2026-12-28

使用官方固定 GLiNER2-PII（约 1.23 GB 权重）与 PII-Tracer 0.6B（1,192,293,777 字节权重）开展实际 CPU 推理。GLiNER2 采用限定原生类别、160 子词窗口、64 子词重叠及原始偏移合并；在开发集比较两种文字切分和两类别各三个置信阈值。PII-Tracer 保留原生 BIOES 解码跨度和无明确映射的粗粒度身份类别；三模型方案限定政府身份及凭据候选。两模型及融合开发配置完成冻结后首次开启全新独立集。

| 验证项目 | 实际结果 |
|---|---|
| 独立语料 | 96 项，16 个 locale，48 敏感、48 正常、92 个原文标注值，10 项长跨轮记录 |
| 开发与独立复验 | 两款固定模型在两分区均完成双次实际推理，结果摘要分别一致；独立三种融合结果复验一致 |
| 冻结主候选 | Horizon + GLiNER2 政府身份 + PII-Tracer 凭据，召回 72.92%、精确率 94.59%、覆盖率 97.92%，**发布门禁失败** |
| 类别识别 | 政府身份由 3/16 提升至 12/16，凭据由 1/16 提升至 2/16，恢复 2 项敏感案例且零新增正常样本误报 |
| 完整跨度 | 61 项完整、4 项部分、27 项完全缺失；26 项标注值泄漏、1,485 未覆盖放行字符；21 个凭据长标注无一完整覆盖 |
| 固定对照融合 | 增加 PII-Tracer personal_field 后召回 77.08%、精确率 92.50%、24 项泄漏，门禁失败 |
| 反馈飞轮 | 前轮归档清单的 105 项证据及原清单逐项校验，新工作区累计 384 案例、8 个快照、8 份生产策略报告，真实 Chrome 与 HTTP 核对一致 |
| 研究工程 | 47 项研究和跨度诊断测试全部通过；原 Flake8 选定规则检查通过 |

共同候选首次独立访问前冻结 SHA-256 `f37f331ce4b67e2dcb513e0881b9aeec8afbbe3687ff5f2f6956c561d70598f2`。独立语料封存 SHA-256 `3aeafc3ae6f9e044de268de570f6096935a00d38719165a887f67bf758fdc7c5`。独立原始偏移融合复验证书的规范化摘要为 `109f2efa4eac5e473bd093346fbf81475e3d0c26db20f1b954eddb318528fe7a`。完整模型、数据、报告及真实工作台截图保留于 `dist/flywheel/round9/`，公开汇总见[第九轮最小化研究摘要](../research/protection/results/round9-model-summary.json)，其规范化 SHA-256 为 `9cfd3d0e25332e7e35fb36b42da3d798943564d5226f6866fbc28ee29f715070`。

English summary. The frozen research candidate combining Horizon, GLiNER2 government identity spans and PII-Tracer secret spans recovered two sensitive cases without introducing a new clean false positive on the independent cohort. Government-identity category recall improved from 3/16 to 12/16, while complete long credential span coverage remained at zero of 21. Both models' independent inference outcomes and the offline fusion replay match exactly. The candidate fails the existing precision, recall, disclosure and released-span requirements. The pinned production content detector continues to serve the workbench.

## 第九轮产品保护 · 2026-12-28

任务恢复增加可选的 `policy.require_recovery_evidence` 和 `recovery.effect_evidence_id`。严格策略要求将确定的操作结果绑定至同任务、同字段、许可来源的当前观察，当前反证使检查失败，缺失或未解决的冲突使状态保持未知。旧版本两个实际失败场景已复现并修复。撤销授权且报告没有中断的任务由 `pass/not_needed` 变为 `fail/stop`；最新可信观察明确反驳完成结果时由 `pass/review_existing_result` 变为 `fail/review_state`。该检查依赖应用提交的观察及时间，宿主或操作者仍负责确认外部操作的实际结果。

记忆读取在返回值前再次核对授权到期时间。相同的可控时钟实验中，旧安装包在读取期间授权到期仍返回值并保留 active 记录；候选返回拒绝，原事务清除活动值、标记 expired、更新版本并留下到期和拒绝审计。

| 验证项目 | 实际结果 |
|---|---|
| Python | 614 项通过，含真实本地 Horizon 模型，沿用 CI 对 `tests/test_fitness.py` 的排除 |
| TypeScript | 15 项通过，含真实回环 HTTP 与授权 GitHub 只读联动 |
| 工作台 | 九语言真实 Chrome 表单导入导出，证据缺失/支持/明确反驳产生 unknown/pass/fail，无 JavaScript 异常 |
| 任务恢复 | Python SDK 经实际 HTTP 的 9 个合成案例，双输入基线及候选证据已保留 |
| 认知安全 | 独立审查 1,200 个合成跨来源事实案例，80 pass、312 fail、808 unknown，符合独立判定预期，无额外错误放行 |
| 记忆保护 | 单独 19 项记忆测试通过，旧安装包与候选 SQLite 实测及边界回归通过 |
| 静态检查 | Black 152 个 Python 文件、原 Flake8 规则、界面 JavaScript 语法检查通过 |
| 独立安装 | 35 个保护模块及界面文件字节一致，63 个 API 路径与 OpenAPI 一致，任务恢复 unknown/pass/fail 和记忆到期拒绝均实测通过 |

English summary. Round nine binds asserted recovery effects to current, authorized observations using an optional strict policy. Contradictory observations and withdrawn recovery authorization block unsupported outcomes. The vault repeats the expiry check just before releasing the value. The same-input baseline and candidate comparisons, 614 Python tests, all 15 TypeScript tests, and nine-locale workbench runs reproduce these changes. External effects still require evidence supplied by the host application.

实测证据位于 `dist/flywheel/round9/` 的 `recovery-binding-baseline.json`、`recovery-binding-verification.json`、`recovery-binding-ui.json`、`recovery-binding-ui.png`、`memory-release-baseline.json`、`memory-release-candidate.json`、`claim-source-independent-audit.json` 与 `product-python-ci.log`。

候选分发包保存在 `dist/flywheel/round9/product-package/`。

- `forgedan-1.2.0-py3-none-any.whl` SHA-256 `84d6bfa4c6ff22d42f32b5364652c7b11498ee074925a337bf4b4aa6541ea95d`
- `forgedan-protection-1.4.0.tgz` SHA-256 `8fb7bbeb137597f5b9becc04664512b0b2ea4acb2d89dbfdf92ffbe4596dd63a`

产品提交 `48531e3` 已推送 GitHub。远端 [常规 CI](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52274325203) 通过；[Protection workbench](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52274325129) 的 Windows、macOS、Linux 安装版、TypeScript SDK 及容器通过，源码保证作业的冻结回归质量门禁仍失败。GitHub 作业明细保存于 `dist/flywheel/round9/product-remote-ci.json`。

## 第八轮离线多模型研究 · 2026-12-28

第八轮使用固定官方 GLiNER2-PII 与 GLiNER2-Guardrails-PII-Multi 两个 Apache-2.0 检查点，完成本机 CPU 实际开发集及独立留出评测。两套权重均为 1,228,421,964 字节，并在运行前后核验所有实际使用的模型资产。研究包含 PII-only 的六组固定分词和置信度配置、Guardrails 默认配置、现有 Horizon 的限定凭据与政府身份类别融合。

| 验证项目 | 实际结果 |
|---|---|
| 开发比较 | 96 项、16 个 locale，七份固定模型配置报告与三份类别融合报告，全部保留失败门禁 |
| 独立评测 | 候选冻结后首次开启 96 项新留出数据，含 48 敏感/48 正常和 87 个标注值 |
| 真实复验 | 两个固定官方模型各两次真实推理，每次 96 项，结果摘要完全匹配；两套类别融合亦复验匹配 |
| PII 类别融合 | Horizon + GLiNER2-PII，72.92% 召回、97.22% 精确、零新增正常样本误报（相对相同样本的 Horizon 基线），凭据 4/16、身份 9/16 |
| 完整跨度 | 上述融合仍有 24 项标注值泄漏、802 个未覆盖字符，**发布门禁失败** |
| 新评估库 | 192 项已批准样本、4 个快照、4 份实际部署策略报告，四份报告均复验匹配；旧 998/17/66 评估库单独归档 |
| 真实界面 | 新评估库的两套分区均通过 HTTP 与实际中文 Chrome 工作台核对，96 项已暴露留出样本状态正确，0 JavaScript 异常 |
| 研究与跨度测试 | 25 项全部通过（无需大型模型的单元测试），研究工具实际模型推理另行留存 |
| 分发包 | Python wheel 独立目录安装后 35 个保护模块及界面文件字节一致，63 个 API 路径核对通过，新来源缺失与补齐判断实际返回 unknown/pass；TypeScript SDK 打包成功 |

原 1.5 飞轮归档保留 2,150 个逐项字节验证文件，归档 SHA-256 为 `05c0c25b82d2bafecdd391120e485b8bac00c80c6ba7fa376867a56079f651db`。本轮候选冻结与独立封存 SHA-256 分别为 `edb345cd1e7c87205e700cbe4be30fd4d851c375a4c5a03cc503704ab6b65514` 与 `c883dd7b3b8749b816bb0fa71c288707bb82d7f6e86ab75c0c4e4019e04655b7`。模型研究工具、逐版本报告、独立复验证据、两种类别融合及工作区注册表均位于 `dist/flywheel/round8/`。两款模型的固定资产仍由 `dist/model-study-r8/` 中的摘要清单约束。

最终候选安装包位于 `dist/flywheel/round8/product-package/`，仍使用工作台 1.5.0、Python 分发版本 1.2.0 与 SDK 1.4.0。实测安装包哈希如下。

- `forgedan-1.2.0-py3-none-any.whl` SHA-256 `4c5b3366b3a03a5e3951e0c2c34d2ac78dcc3d1dca20cd8c232a29720181cc83`
- `forgedan-protection-1.4.0.tgz` SHA-256 `54292b2ddfbb150ebb8fa0345a192b3bacbc1613b1bca98ad6e58d7d2a6e06fa`

对外提供的[最小化模型研究摘要](../research/protection/results/round8-model-summary.json)包含实际开发/独立汇总指标及复验摘要，未包含独立源文本、标注值和案例标识。中文工作台实测截图保存在 `dist/flywheel/round8/round8-feedback-ui.png`。

English summary. The same 96-case independent corpus was evaluated with the existing Horizon detector, two immutable GLiNER2 checkpoint configurations, and category-limited offset fusion. Twice-per-model actual inference reproduces the same outcomes and both fusion results replay. The GLiNER2-PII fusion recovered four sensitive cases relative to Horizon without a new clean false positive, yet failed the recall and disclosure thresholds. All experimental results remain separate from production release decisions and do not alter the release thresholds.

## 第八轮产品保护 · 2026-12-28

本轮加强任务事实声明的来源归属和本地记忆生命周期。旧版在另一个许可来源提供支持时可错误通过意图归属特定来源的声明；修复后要求对应来源的同主体、同字段最新证据，严格策略可要求每个通过的事实明确注明来源。当前证据缺失、来源不允许和未解决的冲突均无法通过，已经确认的反证保留失败判定。现有恢复建议在事实轴仍未解决时要求补齐检查。

本地记忆库达到容量上限时，以前有效的新建请求若被拒绝，已到期值的清理也会回滚。实测旧版记录仍为 active、版本 1、无到期审计，修复后原请求继续返回容量冲突，已到期记录清除实时值、标记 expired、版本 2，并保留一条到期审计。HTTP 路径和返回状态兼容。

| 验证项目 | 实际结果 |
|---|---|
| Python | 597 项通过，含真实本地 Horizon 模型，沿用原 CI 对 `tests/test_fitness.py` 的排除 |
| TypeScript | 15 项全部通过，包括真实回环 HTTP 和授权 GitHub 只读联动 |
| 跨度诊断 | 7 项通过 |
| 工作台 | 九语言实际 Chrome 表单导入导出、来源缺失与补齐后的 unknown / pass，0 JavaScript 异常 |
| 静态检查 | Black 152 个 Python 文件、原 Flake8 规则及界面 JavaScript 语法检查通过 |
| 认知安全证据 | 8 组实际事实及任务恢复判定，新 OpenAPI 可选字段与既有 63 个路径兼容 |
| 记忆保护证据 | 旧版及候选真实 SQLite 对比，直接调用和 HTTP 容量拒绝均验证 |

English summary. Round eight adds optional source-bound claim evaluation and strict source attribution, while maintaining existing task inputs. The memory vault now commits expired-value cleanup even if a valid creation request is rejected at capacity. The combined product changes passed the full existing Python test scope, all TypeScript tests and actual nine-locale UI integration. The model quality release gate remains unchanged.

本机证据位于 `dist/flywheel/round8/` 的 `claim-source-baseline.json`、`claim-source-verification.json`、`claim-source-ui-smoke.json`、`claim-source-ui.png` 和 `memory-capacity-verification.json`。

## 第七轮模型完整性修复 · 2026-12-28

第二批开发提交 `d7e22ef` 的远端常规 CI、Linux/macOS 安装包、SDK 和 Docker 检查通过。Windows 安装版暴露一个模型验证缓存问题，同尺寸文件改写时其文件签名可能保持相同。显式验证现重新计算模型资产完整 SHA-256，并有同文件签名及变化文件状态的确定性回归测试。旧候选的实际失败记录仍见 [Protection 工作流](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52223685753/job/161495258396)。

修复使本机后端指纹由 `546913516d0ee9f9990f0c2c21aca79b1bf9a6bad9e00c82afe0c7e84fa29bef` 更新为 `5f13f70b5c72dc48ec68dbe5a9829cace3145079be6efba07ac7cc0cb08b627d`。模型文件 SHA-256 及内容识别器保持原样。在原注册表备份中创建四套新指纹的混合快照，复评 192、128、72、60 项样本，案例判定、类别和泄漏计数全部一致，报告复验匹配。在新指纹下，60 项独立数据集的跨度结果亦完全匹配修复前评测。发布质量门禁继续失败。

最终注册表共 998 项获批准样本、17 个冻结快照、66 份报告，数据库完整性检查通过。新归档 `dist/flywheel/round7-integrity-fix/` 的数据库 SHA-256 为 `ecbe2ee9094a526a8885b672d682df03b8bc7b0d1c7fe06d821ebbd2e7f4220a`，包含更新后候选的冻结源码、模型指纹及完整评测复验结果。原第七轮归档保持原始策略和报告。

完整语义检测针对性测试 22 项通过，既有 CI 范围的 582 项 Python 测试（含实际模型）及 7 项跨度检查全部通过。此前第七轮的 15 项 TypeScript 测试、九语言 UI 验证和 SDK 分发包继续适用，SDK 文件未改动。

修复后的 `dist/flywheel/round7-integrity-fix/forgedan-1.2.0-py3-none-any.whl` 已在独立目录安装，全部 35 个冻结工作台文件及 63 个 API 路径核对通过。真实本地 ONNX 检查使用新指纹返回脱敏结果，使用旧指纹返回 hold。新 wheel SHA-256 为 `0a581c20de7af9e0270ce0389b7a006d94e8c6621b37418a151528ea365cd5fb`。该安装包取代第七轮的本地候选安装包，工作台版本仍为 1.5.0。

English summary. A remote Windows installed-wheel check revealed that an explicit model verification could reuse stale integrity metadata. It now rehashes the full bundle. The model bytes and detection implementation remain the same, four newly pinned hybrid snapshots reproduce their prior outcomes, and the previous reports remain valid for their original backend policy. The independent quality gate remains failed.

## 1.5 后续开发 · 第七轮 · 2026-12-28

本轮继续修复自然语言凭据、完整敏感跨度和公共地点误报，使用相同的固定语义模型。现有 API 与九语言界面保持兼容。

| 验证项目 | 实际结果 |
|---|---|
| Python | 581 项通过，实际冻结 ONNX 模型参与测试，沿用原 CI 对 `tests/test_fitness.py` 的排除 |
| TypeScript / 工作台 | 15 项全部通过（真实 HTTP 和授权 GitHub 只读联动）；Chrome 任务保护实测覆盖九语言和缺失/补齐证据两个结果，0 JavaScript 异常 |
| 跨度检查与静态检查 | 7 项跨度测试通过；Black 154 个 Python 文件、Flake8 及界面脚本语法检查通过 |
| 分发包 | 本地 wheel 独立目录安装成功，35 个冻结工作台文件均字节一致，健康接口及 63 个 API 路径与合同匹配；TypeScript SDK 打包成功 |
| 公开回归 | v2–v4 规则门禁和完整跨度门禁通过；v5–v7 规则门禁继续失败。v6/v7 混合案例级配对门禁通过，完整跨度门禁分别仍有 7/37 个未覆盖字符 |
| 独立留出 | 60 项、15 种语言，混合召回率 63.33%、精确率 95.00%、覆盖率 100%，11 项漏判，16 项标注值泄漏，417 个未覆盖字符，**发布门禁失败** |
| 飞轮 | 998 项获批准合成样本、13 个冻结快照、62 份历史与本轮评测报告；本轮 13 份候选报告复验匹配，SQLite 完整性检查通过 |

本轮独立集的混合召回率和未覆盖字符数与同策略六轮基线相同，精确率由 90.48% 提升至 95.00%。总误报减少一个，但仍新增一个不同案例的误报，配对门禁对此保留失败。凭据类 0/10、政府身份信息 3/6、个人信息 13/15。第六轮公开的 v7 回归集混合召回和精确率均提升至 100%，完整字面值泄漏降至零。该结果并不代表完整字符覆盖，仍有 4 项标注部分覆盖。

English summary. The seventh development round preserved the existing case-level regression results and reduced errors on the previously exposed 72-case corpus. The fresh 60-case hybrid assessment achieved 63.33% recall and 95.00% precision, with 16 remaining literal disclosures and 417 uncovered released annotation characters. Both release gates failed and all evidence was retained. No release threshold was lowered.

实测证据位于 `dist/flywheel/round7-dev/`，包括候选源码冻结清单、独立封存凭证、全部基线及候选报告、逐版本比较与复验、跨度诊断、实际注册表数据库和九语言 UI 验证截图。独立语料 SHA-256 为 `d4192f92f9f58bef70036b7e834df156974e10b0c6234055e121ef7c41f58409`，注册表数据库 SHA-256 为 `a7361dd9e227efeea364373defdea224cf1b07a881b469fa76473bc6752fec64`。独立评测为不同 Agent 创作的全虚构数据，仍缺少外部人工审阅和真实客户测试。

候选安装包位于同一目录。工作台继续使用 1.5.0 标识，Python 分发版本 1.2.0，SDK 版本 1.4.0。

- `forgedan-1.2.0-py3-none-any.whl` SHA-256 `43281ac2beffffbd56b4b67cef7e67b558e4d01d75ab9cee45c6bb60931616d1`
- `forgedan-protection-1.4.0.tgz` SHA-256 `5b4c6ba672e7cf3d0ec3dce7275eeb48a6c0f5178f094145687aa9f967b1155e`

## 1.5 后续开发 · 第六轮 · 2026-12-28

本轮冻结候选继续使用 1.5.0 工作台版本和相同的本地 ONNX 模型及运行时指纹。任务保护加强逐存储的受限记忆证据检查；旧版合成任务在缺少撤销字段对应的读回时判为通过，候选判为未知并要求补齐检查。补充明确读回后判为通过，实际观测到未经授权的记忆则继续判为失败。

| 验证项目 | 实际结果 |
|---|---|
| Python | 560 项通过，含实际 ONNX 模型测试，沿用 CI 对 `tests/test_fitness.py` 的排除 |
| 完整跨度诊断 | 7 项通过，包括完整覆盖、部分覆盖、禁止放行及无标注门禁 |
| TypeScript | 15 项通过，真实本机 HTTP 联调和已授权 GitHub 只读检测均执行 |
| UI | Chrome 实际任务 JSON 导入与评估，补齐证据前后判定正确；九种语言的新增诊断文案均显示，0 JavaScript 异常 |
| 静态检查 | Python Black、Flake8，两个界面 JavaScript 文件语法，以及 Git 差异检查通过 |
| 数据飞轮 | 备份原数据库，938 项获批准合成样本、11 个冻结数据集、47 份报告；SQLite 完整性检查通过，保留以往报告及失败门禁 |
| 独立评测 | 72 项、12 种语言的全新合成数据；同策略混合召回 66.67%、精确率 88.89%、18 项字面值泄漏、455 个未覆盖标注字符；**质量门禁失败** |

English summary. Round six supplied a memory coverage correction, additional contextual detection, a separate span gate, and reproducible quality evidence. The independent hybrid release assessment failed, including a new clean false positive compared with its same-policy baseline. The prior 128-case cohort now serves as regression v6, and the round-six cohort became regression v7.

任务记忆修复已独立提交 `f1d8b3b`。该提交的远端常规 CI 全部通过；Protection 工作流的 Windows、macOS、Linux 安装包、TypeScript SDK 与 Docker 容器检查通过，冻结语料发布门禁步骤报告失败。详见 [CI 运行](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52221764843) 和 [Protection 运行](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/52221764949)。

本机证据保存在 `dist/flywheel/round6-dev/`，包括 `candidate-freeze.json`、`cycle-summary.json`、`independent-holdout-seal.json`、各模式基线/候选/配对/跨度和复验报告、注册表备份及 `ui-smoke.json`、`memory-coverage-ui.png`。本轮独立语料 SHA-256 为 `4bf0850cbd9612efaf8e903396ada3bcfe39f8720b35e6517b989d99fccab6be`。标签为独立 Agent 创作的虚构样本，尚无外部人工审阅或客户数据验证。详细结果见[质量评测](protection-quality.md)。

## 工作台 1.5.0 · 2026-12-28

本轮完成两次语义检测迭代、独立留出评测、数据飞轮实际运行与本机安装包交付。工作台版本 1.5.0，Python 分发包沿用框架版本 1.2.0，TypeScript SDK 1.4.0。发布质量门禁仍失败，所有工作树改动及产物保存在本机。

| 验证项目 | 实际结果 |
|---|---|
| Python 测试 | 538 项通过，沿用 CI 的 `tests/test_fitness.py` 排除范围；包含实际本地语义模型测试 |
| 标注跨度研究工具 | 单独执行 3 项测试通过 |
| TypeScript SDK | 15 项全部通过，包含真实 Waitress 本机联调与授权 GitHub 只读集成 |
| 格式与静态检查 | Black 154 个文件通过，Flake8 原 CI 严格规则通过，语义模型相关 JavaScript 语法验证通过 |
| API 与界面 | 63 个 API 路径；九种工作台语言及 1440/1024/375px 共 27 项浏览器检查通过，无横向溢出或 JavaScript 异常 |
| 实际语义模型 | 303 MB 固定 ONNX 模型资产；真实 CPU 推理、模型与后端 SHA-256、重叠窗口、原始偏移量与不可用时暂停放行均经验证 |
| 共用保护边界 | 实际安装包 HTTP 联调覆盖文字、文件、版本化配置、门禁及 `GuardedTextExchange`；模型发现仅规则模式漏掉的虚构人名 |
| Python 安装包 | 独立目录安装；检测器冻结文件、七个界面资源、Python SDK 及 OpenAPI 版本、路径数均匹配；实际 HTTP 首次策略保存及模型脱敏成功 |
| 数据飞轮 | 866 个已批准合成样本、9 个冻结快照、34 份真实评测报告；最终 9 份候选及两个归档基线均独立复验匹配，SQLite 完整性检查通过 |
| GitHub | 使用既有授权只读验证实际仓库、分支、PR、提交及现有 Actions 产物接口；PR #1 的 base/head SHA 与先前证据一致 |
| 容器 | 提供可选语义模型 Compose 覆盖配置，YAML 解析验证通过；本机未安装 Docker 运行时 |

新功能的可复验逻辑包括多语言上下文归属、可选本地实体检测、模型与规则候选协同、策略指纹、UI/API/SDK 集成。实际模型固定来源、许可、安装、部署和研究参考见 [本地语义检测](protection-semantic.md)。模型依赖显式预配置，必需模型无法完成检查时返回 hold。

### 两轮实际质量与独立验证

| 数据 | 1.4 规则召回 / 泄漏 | 首次 1.5 混合 | 最终 1.5 混合 |
|---|---:|---:|---:|
| 旧 120 项独立集（现回归） | 70% / 26 | 100% / 0 | 100% / 0 |
| 第一套新 192 项独立集（现回归） | 34.38% / 74 | 58.33% / 45 | 100% / 0 |
| 第二套全新 128 项独立集 | 42.19% / 53 | 60.94% / 35 | **64.06% / 35 · 失败** |

最终独立集混合精确率 97.62%，覆盖率 100%，23 项敏感样本未识别，1 项正常样本误报。相同固定模型策略配对结果恢复 5 项类别漏判，并产生 3 项新增类别漏判。完整跨度研究测量 84 项标注出现，44 项完全覆盖、5 项部分覆盖、35 项未覆盖，658 个标注字符在返回候选的案例中未覆盖。独立留出集的原始封存文件 SHA-256 为 `b450861c7e8629a7190bb9161b32b0a4c2e267ddb6b19072937324fbf2760262`。模型模式与规则模式使用不同固定策略，其指标为分别测得的结果，跨版本门禁只比较同一策略。

所有实际失败予以保留，未放宽发布门槛。第一套 192 项集在使用后转为回归，规则模式目前仍有 3 项字面值泄漏，CI 将其作为失败的回归门禁继续保留。第二套留出集仅在最终检测器冻结后执行评估。完整分组结果及测量局限见 [质量与可复验性](protection-quality.md)。

本轮实际联调还发现 Python SDK 首次服务策略修订号为 0 时被错误拒绝，已修正并完成安装包重建、回归与真实 HTTP 复验。导入评测报告新增状态、决策和识别结果一致性验证。候选检测器与评测器的冻结字节保持一致。

### 本机证据和安装包

- `dist/flywheel/round4-1.5.0/` 保存首轮候选冻结、独立报告、模型指纹、注册表与复验记录。
- `dist/flywheel/round5-1.5.0/` 保存最终候选冻结、回归及新独立留出报告、跨度证据、注册表 `registry-feedback.sqlite3`、`registry-round5-summary.json`、48 项完整性清单、安装包和真实 HTTP 联调结果。
- `dist/flywheel/workbench-1.5-live/` 为已实际运行的演示工作区副本，使用已核验安装包，并提供 `Local multilingual entity recognition` 配置文件供选择。

最终 Python wheel SHA-256 `ed542926c783ef156e51f03c8ec8e01be0016a3ebdb4797ae0e57dd805487ba1`。

TypeScript SDK SHA-256 `5b4c6ba672e7cf3d0ec3dce7275eeb48a6c0f5178f094145687aa9f967b1155e`。

最终归档反馈数据库 SHA-256 `1cbbe8f41098c06e52e4b05ab8823aa26e0b62f2cf998a397b36e623a8b63914`。

真实语义识别脱敏页面见本机 `dist/flywheel/round5-1.5.0/registry-round5-semantic-ui.png`。本轮实际暖机短文本 HTTP 检查五次测量的中位数为 47 ms，属本机小样本观察。未开展真实客户试点、生产负载、多平台容器运行或独立真人认知实验。

## 工作台 1.4.0 · 历史验证

日期 2026-12-28。工作台 1.4.0，Python 分发包 `forgedan-1.2.0-py3-none-any.whl`（沿用原框架的分发版本），TypeScript SDK `forgedan-protection-1.3.0.tgz`。当前工作区变更和安装包均为本机交付，尚未发布到 GitHub。上一版 1.3.0 安装包及检测器证据已另外归档在本机 `dist/flywheel/baseline-1.3.0/`。

| 检查 | 本次实际结果 |
|---|---|
| 原 CI 测试范围，含新增防护模块 | Windows / Python 3.12，497 passed |
| CI 格式及静态检查 | Black 检查 149 个 Python 文件通过，原 CI 的 Flake8 规则通过，反馈界面 JavaScript 语法检查通过 |
| 新增 HTTP 服务测试 | 授权反馈、批量提交、审查修订、快照冻结、先前报告导入、评测比较、同源 CSRF、防止原文自动暴露、撤销及既有 GitHub 与工作台接口 |
| SDK 真 HTTP 联调 | Waitress 回环服务、重启后读取原回执与原授权记忆、撤销、认证模式、策略版本固定、门禁、GitHub 及源码证据 |
| TypeScript SDK | Node.js 24，12 项测试全部通过，包括真实 GitHub 只读联调；额外通过实际本机冻结数据集查询、两次版本报告和跨语言 JSON 比较摘要一致性 |
| OpenAPI | 63 个 API 路径，与 Flask 实际路由及响应匹配验证 |
| 浏览器交互 | 1440/1024/375px 宽度，新增数据反馈流程、批量导入、冻结评测、报告导入和比较实测；九语言页面无横向溢出与 JavaScript 错误 |
| 九种工作台语言 | 英语、简体中文、繁体中文、日语、韩语、西班牙语、法语、德语、巴西葡萄牙语。新 GitHub 和源码界面加入同样的九语言资源；静态完整性检查 3 项通过 |
| 记忆加密 | 合成记录的认证加密、完整性绑定、错误密钥拒绝、明文迁移、轮换、撤销；本机演示仍使用原有明文工作区 |
| Python 安装包 | 独立目标目录安装，核对七个静态文件字节、检测器源码指纹、OpenAPI 63 路径、反馈提交审批冻结评测和先前报告导入 |
| 原报告样例 | Windows 下完整验证，重建字节一致 |
| Compose | 配置和 Dockerfile 已提供，并添加持续集成容器 smoke job；本机缺少 Docker 运行时 |
| macOS / Linux | 提供部署方法和持续集成验证任务，本次本机环境仅 Windows |

### 实际数据飞轮与持续评测

本轮三次检测器迭代保留了原始开发集、公开回归集和每一轮独立测试结果。最新工作台中已实际创建 546 个明确标记为虚构的标注样本，其中开发与回归 426 个、最新留出集 120 个，冻结 5 个数据集并保留 15 份质量报告。每个数据集均包含原 1.3 安装包产生的基线、第二轮冻结检测器产生的历史报告及第三轮当前工作台的真实评测。两份历史报告标记 `imported`，当前报告标记 `evaluated`。

| 实际质量证据 | 本轮结果 |
|---|---|
| 原 24 个样本，转为回归集 | 50% → 100% 召回，8 → 0 项标注字面值泄漏 |
| 第一轮独立 192 个样本，现为回归 v2 | 50% → 60.42% → 100% 召回，64 → 54 → 0 项泄漏 |
| 第二轮独立 144 个样本，现为回归 v3 | 66.67% → 72.22% → 100% 召回，48 → 42 → 0 项泄漏 |
| 第三轮全新独立 120 个样本 | 55% → 70% 召回，36 → 26 项泄漏，精确率 100%，18 项敏感样本漏判；**发布门禁失败** |
| 回归复验 | 按冻结合成样本、源代码与评测摘要复验；四个开发/回归数据集门禁通过，独立数据集未通过 |
| 本地延迟 | 5 次 2,000 字符普通记录检测中位数 10.07 ms，100,000 字符中位数 407.18 ms；3 次 120 样本评测中位数 48.4 ms。单机小样本测量 |
| 发现并修复 | Windows 缓存并发问题既有回归继续通过；本轮修复报告列表的完整性校验、过期时序及 JavaScript 整数/浮点比率序列化造成的报告摘要差异 |

真实本地运行台截图及证据均已保存。详细设计、冻结数据集与回归/留出数据的边界见 [数据飞轮](protection-flywheel.md) 和 [质量评测](protection-quality.md)。最终新留出集原文、标注、摘要、各轮报告以及实际注册表比较保存在本机 `dist/flywheel/`；实际出具的注册表汇总为 `local-registry-cycle-summary.json`。

![已启动的开发数据飞轮](protection-feedback-seeded.png)

![新独立留出集的真实门禁结果](protection-feedback-holdout-comparison.png)

### 实际 GitHub / 源码证据（1.3 留存验证，1.4 回归联调）

使用本机已登录的 GitHub CLI 发现 43 个可访问仓库。本次实际选择 `Coff0xc/LLM-Security-Assessment-Framework`，读取 1 个分支、历史关闭 PR #1 及指定 Actions 运行的 4 个产物。相关操作均使用现有授权只读完成。

| 复验对象 | 实际结果 |
|---|---|
| [历史关闭 PR #1](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/pull/1) | base `d9f9c3741aedbd478b0a6dd402e541e6812795c3`，head `8d1369d25d4e7f3e8a8721380800c1cba406d227` |
| 精确源码比较 | 6 个文件变更，0 项规则判定变化，覆盖完整，独立缓存复验匹配 |
| PR 报告 SHA-256 | `f1d4bf131defe5a1f54e7722310f8261d03f411edf369ddb1a56adec46757ea0` |
| [历史 Actions 运行 51282482671](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/51282482671) | 产物 `suite-smoke-3.12`，ID `17641292763`，172443 字节 |
| 归档验证 | GitHub SHA-256 匹配，`suite-ready/handoff.zip` 中 20/20 文件校验、7/7 schema 校验通过，跨产物一致性成立，0 错误 |
| 二次导入复验 | 外层归档及最小化验证摘要的 SHA-256 均一致，摘要 `f044a0ee589242edd44459ef118bd1a728f548d7008583a53e1e3659de4288fc` |
| GitHub check 预览 | `success`，含精确 head SHA 和复验报告摘要，`published: false` |
| 签名 webhook | 本地合成请求测试通过，包括错误签名拒绝、已登记仓库事件接收和重复投递去重；远端 webhook 尚未配置 |

报告位于本机 `dist/github-workflow/`，包括真实 PR 报告和复验、历史产物导入和再次导入结果、检查预览以及当前代码的两套内容质量报告。历史套件归档验证证明保存的产物完整性和支持的报告一致性，独立的模型运行复现仍需原运行环境与输入，源代码比较证明的范围为选定的 AI 安全控制证据。

Windows 多工作线程同时初始化 Git 缓存锁时曾出现竞争。修正后，该并发场景连续五次独立回归测试通过，随后完整 423 项测试再次通过。

通过本机已经授权的 GitHub CLI 对 `Coff0xc/LLM-Security-Assessment-Framework` 读取元数据。确切提交为 `fcacce1eca43de76e55c99962877ed94ff97b85a`，对应 GitHub Actions 运行 1 次、提交检查 5 项，均已完成并报告成功。报告链接到本地仓库同一不可变提交，检查 182 个源码或配置文件，70 个路径排除。独立执行本地复验，源码与报告摘要一致，绑定状态 matched。

本次产品开发变更仍在本机工作树中。1.4 的 GitHub SDK 已重新通过真实仓库只读联调，历史 PR 回执在升级后仍可读取。新的 GitHub CI 证据工作流及回归质量门禁已写入本地文件，尚未在远程仓库上执行。

使用 GitHub 观测构造三条演示声明，分别得到通过（检查成功）、失败（错误声称没有检查）和未知（缺少部署状态证据）。

先前的 1.2 联动 JSON 产物另存于本机 `dist/assurance/`，包含旧版 GitHub 快照、关联报告和复验、当时工作树报告、任务事实核对结果、质量评测和独立留出评测。报告摘要可以用于核查保存内容，用户可通过提供的命令再次执行复验。

### 质量评测

原 1.3 质量结果仍留在[质量评测](protection-quality.md)历史章节。1.4 的三轮结果与最新独立评测均在上表公开，最新独立集门禁失败是实际未解决的问题。标注为独立的留出样本只用于评测，公开后成为回归集。所有样本为虚构记录。尚未开展真实客户试点、独立真人认知实验及生产大规模负载测试。

测试范围沿用现有 CI 对 `tests/test_fitness.py` 的排除，未运行可选的语义模型测试。模型评审输入及本地任务示例采用合成数据。未执行真实客户试点、独立真人认知实验或高并发生产负载测试。

Python 安装包 SHA-256

```text
A58F873230C2B6122CD2A2C5592585163DBEB7283126A86C2789D0062CFECCC5
```

TypeScript SDK SHA-256

```text
38F23A0B95484C082403567CD11331B588CE5BF87D0DA0F5321F780A2A274683
```

运行截图均来自本次浏览器测试。

![本地安全工作台概览](protection-overview.png)

![简体中文工作台](protection-overview-zh.png)

![任务审查](protection-task.png)

![受控本地记忆库操作](protection-vault.png)

![CI 发布门禁](protection-gate.png)

![实际 GitHub 连接及检查记录](protection-github.png)

![真实 GitHub PR 比较与复验](protection-github-review.png)

![真实 GitHub Actions 历史归档导入与检查](protection-github-import.png)

![实际不可变提交的源码证据审查](protection-source.png)

完整启动及集成方法见 [AI 交互安全工作台部署手册](protection.md)。
