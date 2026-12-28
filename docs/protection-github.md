# GitHub workspace and reproducible source assurance

FORGEDAN Protection Workbench 1.3 connects an operator's GitHub account or installation, explicitly selected repositories, immutable source commits, Actions observations, and local evidence receipts. Developers can review multiple repositories through one workspace, compare the source evidence of a pull request, and verify a saved report from locally cached commit objects.

## Connect your account and select repositories

Install Git and [GitHub CLI](https://cli.github.com/), then authenticate the CLI independently of FORGEDAN.

```sh
gh auth status
forgedan-protect serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765), enter **GitHub**, and refresh the account and repository inventory. The inventory lists repositories accessible to the authenticated account or installation within the connector's pagination limits. Select and register each repository you want to work with. Account discovery alone cannot authorize source preparation.

Registration verifies repository identity and account access. Source preparation additionally requires verified owner, maintenance, push or installation access, or explicit startup configuration by the operator. Read-only metadata registration remains available when the account's source-review permission is insufficient. Repository identity and permissions are checked again before remote source preparation.

For a private repository's Git object transfer, configure a trusted Git credential helper yourself. GitHub CLI can configure its helper on your workstation or in an isolated CI environment.

```sh
gh auth setup-git
```

FORGEDAN uses existing supported system/global credential helper declarations. It does not extract their credential values or change the operator's authentication configuration. The workbench API token is distinct from a GitHub credential.

To bind the workbench to an existing authorized checkout, start it with an explicit source root. Startup-configured repository names can be repeated.

```sh
forgedan-protect serve --source-root /absolute/authorized/checkout \
  --github-repo your-org/first-project --github-repo your-org/second-project
```

The configured checkout supports working-tree inspection. Other selected repositories use the immutable Git object cache. Dynamic registrations and retained reviews are stored in the workspace's local GitHub registry. Disconnecting a dynamic registration removes its local authorization. Previously retained receipts and cached objects remain subject to the operator's retention policy.

## Direct AI safety assessment

The repository view now supports a direct static AI protection control assessment of an explicitly selected authorized repository. It resolves the target commit, presents a prioritized operator report and provides available evidence locations and recommended control improvements. See the [repository AI safety review guide](protection-repository-risk.md).

## Developer workflow

| Step | Developer action | Evidence produced |
|---|---|---|
| Select | Choose a registered repository | Verified repository name and identity |
| Browse | Inspect branches, pull requests and exact revisions, including closed PRs | Branch and PR head/base SHAs |
| Inspect | Refresh commit metadata, Actions runs and checks | Timestamped observations with coverage |
| Review | Select a PR or two exact commit SHAs, choose whether to prepare missing objects | Source comparison with file and rule changes |
| Verify | Replay the exported comparison using cached objects | Matching or mismatching report digest |
| Retain | Choose whether to retain the review locally | Review receipt, exact revisions and report |
| Import | Choose an existing Actions run and artifact | Validated report or historical suite summary, archive digest and run association |

### Branch and pull request review

Use the branch listing to select exact SHAs, or choose a PR from the open, closed or all states. A PR review resolves its reported base and head SHAs. The cache uses HTTPS to the selected base repository, fetches only the explicitly requested commits, validates their object identities and never checks out a worktree. A fork PR head is available only if the selected base repository exposes that exact object. Unavailable objects and incomplete source coverage remain unknown.

The comparison contains source inventory and report digests for both commits, changed files and before/after SHA-256 values, rule transitions, application, test, example and library contexts, and bounded evidence previews with relative paths and line numbers. The audit does not execute repository code, CI or tests.

The browser uses background review jobs for longer operations. Poll the same job to recover its result. Job state is process-local and completed jobs expire. Choose explicit retention to keep the completed report across service restarts. Reopening a retained report and verifying it uses cached objects without another fetch.

## Reproduce from the CLI

The CLI accepts an explicit repository scope. Use the same database and cache paths for review, replay and check preview, or the default workspace storage paths.

```sh
forgedan-protect github-inspect your-org/your-repo --ref main --out github-snapshot.json
forgedan-protect github-review --repo your-org/your-repo --pr 1 --prepare --retain --out pr-proof.json
forgedan-protect github-review-verify pr-proof.json --repo your-org/your-repo --out pr-replay.json
forgedan-protect github-check pr-proof.json --repo your-org/your-repo --out check-preview.json
```

Use `--base-sha` and `--head-sha` with full 40-character commit IDs instead of `--pr` for a branch comparison. Omitting `--prepare` limits the source operation to cached objects. For a private repository, establish its authorized Git helper before preparing source. Incomplete reproduction remains visible in the returned structured result.

Your own checkout can still use the original source and linked-assurance commands.

```sh
forgedan-protect source-audit --root . --revision HEAD --out source.json
forgedan-protect source-verify source.json --root . --out source-replay.json
forgedan-protect assurance-collect --root . --repo your-org/your-repo --revision HEAD --out linked.json
forgedan-protect assurance-verify linked.json --root . --out linked-replay.json
```

Use `source-audit --root .` without a revision to review tracked and eligible nonignored working-tree source. Store reports outside the inspected scope or in an ignored artifact directory. The `--require-rule <id>` and `--require-application-rule <id>` options require observed declarations and exit with status 3 when the requested evidence is absent or unknown. `source-verify --allow-incomplete` accepts a matching replay marked unknown for workflows that separately review coverage. Mismatches remain failures.

Linked-assurance replay checks the saved GitHub snapshot digest and local immutable source. Explicitly collect a new snapshot for current remote status.

## Import existing CI evidence

Open a registered repository's commit metadata, choose an observed Actions run, and list its artifacts. Import an exact artifact from the selected run. The service verifies artifact membership, run head SHA and archive digest when GitHub provides SHA-256 metadata. It computes an archive digest and validates supported report data within bounded ZIP inspection. Archive traversal, arbitrary filesystem extraction and execution are excluded.

Supported report filenames include `linked.json`, `source.json`, `pr-proof.json`, `github-review.json`, `comparison.json`, `quality.json`, `quality-holdout.json` and `gate.json`, including supported `assurance-reports/` locations. New source and PR reports record exact commit evidence. Gate and quality reports require a validated companion for their run association and need independent fixture/policy replay to establish their own results.

Historical FORGEDAN suite artifacts with supported `suite-manifest.json` or `handoff.zip` locations can be imported as a privacy-bounded suite summary. This records manifest and archive hashes, validated artifact counts, schema checks, errors and verification scope. Where safe archive verification is available it also records cross-artifact consistency. Older archives with unsupported semantics retain the narrower manifest/hash verification scope. The summary omits original case prompts, answers and sensitive report contents.

Keep the evidence relationships distinct.

| Evidence | What the result establishes |
|---|---|
| GitHub run association | The selected artifact belongs to the observed workflow run and its reported head SHA. |
| Archive/report integrity | Downloaded bytes and supported report digests match applicable metadata. |
| Exact source replay | The selected cached commit objects reproduce the source or PR comparison report. |
| Historical suite verification | Supported archive or manifest checks within the reported scope. Historical artifacts carry run association without new commit-bound source evidence. |

Digests identify recorded bytes. Independent attestation requires separate publisher identity, trusted artifact retention and, where needed, organizational signing.

## Signed GitHub event inbox

Deployment operators can enable a webhook inbox by providing `FORGEDAN_PROTECT_GITHUB_WEBHOOK_SECRET`, a separate random 32–512-character visible ASCII secret, through their secret manager. Without this setting the endpoint is disabled.

Expose an operator-administered HTTPS origin through the reverse proxy and configure GitHub's webhook for `/api/v1/github/webhook`. Select the intended registered repository and supported events (pull request, workflow run, check run and push; ping is also accepted). GitHub sends the delivery ID, event header, raw body and `X-Hub-Signature-256`. The inbox verifies HMAC-SHA256 over the exact request body, validates repository identity, deduplicates deliveries and retains bounded event metadata.

Open the workbench inbox or use `GET /api/v1/github/events` to review delivery metadata. The inbox is observational. It does not automatically start reviews, publish checks, trigger pipelines, fetch source or mutate GitHub. The operator selects any subsequent action.

## GitHub Actions and optional check publication

The local [protection workflow](../.github/workflows/protection.yml) includes a source-assurance job that builds immutable source reports, verifies them, evaluates labeled release gates, measures development and holdout content quality, and binds evidence to the repository commit. For PR executions it prepares the selected exact base/head commits and replays their comparison. It writes a bounded job summary and uploads evidence artifacts in `forgedan-source-assurance`.

The workflow uses read-only repository, Actions, Checks and pull-request permissions. In its isolated runner environment, the explicit `gh auth setup-git` step uses the ephemeral workflow credential for authorized object reads.

`github-check` is a dry-run preview unless the operator independently chooses `--publish`. A matching complete replay yields a success conclusion limited to source evidence reproduction, a mismatch yields failure, and incomplete evidence yields neutral. A future deployment may explicitly publish the prepared check with authorized Checks write permission.

```sh
# Preview only.
forgedan-protect github-check pr-proof.json --repo your-org/your-repo

# Optional deployment operation. Requires an explicit decision and Checks write permission.
# forgedan-protect github-check pr-proof.json --repo your-org/your-repo --publish
```

Publication is a separate remote mutation. Verify the destination and existing check state if a previous publication attempt had an uncertain transport outcome.

- [GitHub API workflow runs](https://docs.github.com/en/rest/actions/workflow-runs)
- [GitHub API artifact endpoints](https://docs.github.com/en/rest/actions/artifacts)
- [Validating webhook deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- [GitHub Checks API](https://docs.github.com/en/rest/checks/runs)
- [GitHub CLI authentication setup for Git](https://cli.github.com/manual/gh_auth_setup-git)

## Deployment and operational limits

The Docker image includes Git and GitHub CLI. Provision a repository-scoped credential in your deployment's secret manager and keep the workbench credential separate. For source reads, provision a supported Git credential helper within the same service identity.

```sh
export FORGEDAN_PROTECT_GITHUB_REPOS="your-org/first-project,your-org/second-project"
# Supply FORGEDAN_PROTECT_GITHUB_TOKEN and FORGEDAN_PROTECT_TOKEN through the secret manager.
docker compose -f deploy/protection/compose.yml up --build -d
```

To inspect a local checkout in the container, mount the explicit authorized path read-only.

```sh
export FORGEDAN_SOURCE_CHECKOUT=/absolute/authorized/checkout
docker compose -f deploy/protection/compose.yml -f deploy/protection/compose.source.yml up --build -d
```

Use `--github-cache` or `FORGEDAN_PROTECT_GITHUB_CACHE` to place cached Git objects in operator-restricted storage. Cache files include private repository object data. Do not place them in a public web directory or a shared untrusted location. The default service keeps the cache beside its SQLite database, with separate directories per canonical repository. The Docker configuration persists the cache under `/data`.

Current limits include 100 registrations, 100 retained reviews, two job workers, four active review jobs, a 256 MiB per-repository object cache and 1 GiB workspace cache, a 90-second fetch bound, 512 inspected commit source files, 2 MiB per inspected file, and 96 MiB total source bytes. Artifact downloads are capped at 20 MiB with additional archive-member, expanded-size and report limits. Unknown or overlimit work remains explicit. The operator is responsible for storage maintenance and workspace isolation.

See [private deployment](protection.md), [developer API](protection-api.md), and [OpenAPI](protection-openapi.json).

## Observed verification

During local integration verification on 2026-12-27, the authenticated account exposed 43 accessible repositories within the observed inventory. FORGEDAN reviewed the closed [PR #1](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/pull/1) in the project's authorized repository.

| Evidence | Observed result |
|---|---|
| Base commit | `d9f9c3741aedbd478b0a6dd402e541e6812795c3` |
| Head commit | `8d1369d25d4e7f3e8a8721380800c1cba406d227` |
| Source comparison | 6 file changes, 0 rule-status changes |
| Report SHA-256 | `f1d4bf131defe5a1f54e7722310f8261d03f411edf369ddb1a56adec46757ea0` |
| Cached replay | Matching report |
| Historical [Actions run 51282482671](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/runs/51282482671) | Four existing artifacts observed |
| Historical suite import and reimport | 20/20 artifact checks, 7/7 schema checks, cross-artifact consistency confirmed, GitHub archive digest verified, identical summary digest |

![Exact GitHub PR review and replay](screenshots/workbench-github-pr-verification.png)

![Imported historical Actions suite verification](screenshots/workbench-github-import.png)

This verification used read-only GitHub access. No remote repository changes, live webhook delivery or custom check publication were performed. The workflow changes described above are local configuration for subsequent authorized deployment.

## 中文操作指南

安装 Git 和 GitHub CLI，确认本机已有合法授权。运行 `forgedan-protect serve`，打开 GitHub 工作台并刷新账户与仓库列表。逐个选择并注册你有权访问的仓库。注册后可以查看分支、提交、打开及关闭的 PR、Actions 运行和检查情况。拥有可验证的源码审查权限时，才能明确选择准备对应的不可变提交。私有仓库的 Git 对象读取使用操作者已配置的凭据助手。

选择 PR 或两个完整提交 SHA 后，工作台比较源码文件哈希、规则证据以及生产应用、测试、示例等不同上下文。异步作业可在后台运行，显式保留的报告能够跨服务重启查看。再次复验使用本地 Git 对象缓存，无需重复联网。对超出覆盖范围或缺少提交对象的情况保留未知判定。

在 Actions 产物区域选择指定运行和现有证据包。新版源码报告或 PR 报告可核对准确提交和报告摘要。旧版套件产物可导入经过边界检查的归档和清单摘要；历史运行关联、归档完整性和准确提交源码复现属于不同的证据层级。

如需接收 GitHub 事件，部署者可自行配置独立签名密钥、HTTPS 入口以及 GitHub webhook。收件箱记录经过签名核验的有限事件信息，由操作者决定后续动作。默认检查预览保持只读，只有明确使用 `--publish` 且拥有对应 Checks 写权限时才会提交远程检查。本次真实仓库验证保持只读.
