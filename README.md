# FORGEDAN

**Protect sensitive data and verify AI-assisted work.**

[简体中文](README.zh-CN.md) · [Architecture](docs/architecture.md) · [2.0 Architecture Design](docs/architecture-2.0.md) · [Documentation](#documentation)

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/workflows/ci.yml/badge.svg)](https://github.com/Coff0xc/LLM-Security-Assessment-Framework/actions/workflows/ci.yml)
[![Protection workbench](https://img.shields.io/badge/workbench-1.5.0-blue.svg)](CHANGELOG.md)

FORGEDAN is a locally deployable AI safety workbench for developers, security researchers and application teams. It helps you check what information reaches AI systems, assess whether AI-assisted tasks are supported by evidence, control stored memory, and verify the quality of protection before deployment.

![FORGEDAN task acceptance workbench](docs/screenshots/platform2/task-acceptance-en.png)

The 2.0 foundation organizes the home page around projects, authorized source connections, task acceptance and execution observation. The independent protection tools provide text and file review, memory controls and task safety evaluation. Repository import and specialist controls are available from the same workbench.

## Three practical workflows

- **Task acceptance and execution observation** — Create a project, connect its authorized repository and Agent source, and select the actual CI execution for a task. The independent Worker checks each fixed acceptance criterion against observed evidence and records a current verdict with links to its proof. The SDK supplies structured execution metadata.
- **Repository safety review** — Select a project from an authorized GitHub account and start the review. The workbench inspects static AI protection control evidence for the selected revision, groups observed controls, review items and insufficient evidence, and includes available file and line references with recommended actions.
- **Automatic application protection** — Select or create a fixed application policy profile in the workbench and connect it to the Python or TypeScript SDK. The application supplies its existing model call; the guard checks input before that call and checks output before release. If the pinned profile or evidence requirements cannot be met, the exchange is held.

[Task acceptance guide](docs/platform2.md) · [Repository AI safety review guide](docs/protection-repository-risk.md) · [Automatic protection integration guide](docs/automatic-protection.md) · [Actual workbench screenshots](docs/screenshots/ai-safety-review/README.md).

## What FORGEDAN solves

| Problem | How FORGEDAN helps |
| --- | --- |
| AI receives or returns private information | Checks text and supported file structures before sharing. Text review can propose a redacted candidate or block release, and file review identifies findings that need attention. |
| An AI claims a task succeeded without sufficient evidence | Compares claims against supplied observations, can require precise source attribution, and marks contradictory or incomplete evidence for review. |
| Personal memory is retained or used beyond consent | Stores authorized memory locally with purpose, scope and expiry controls, including revocation and an expiry check immediately before returning values. Reviews restricted memory against fresh observations for every declared relevant store before task recovery. |
| Information reaches an unapproved recipient or purpose | Evaluates supplied data-flow observations against permitted recipients, fields and purposes. |
| A disrupted AI task cannot safely continue | Reviews current authorization and task state, can require an explicit reference to fresh effect evidence, and provides recovery recommendations based on the observed results. |
| Model agreement hides common errors | Compares model judgments with independently labeled references and measures agreement and shared errors. |
| Protection changes introduce new mistakes | Runs independently labeled evaluation cases, compares versions, and reports missed detections, disclosures and false positives before release. |
| Security findings are difficult to trace and verify | Supports GitHub repository and pull request review, evidence import from Actions and reproduction of saved source and assessment reports. |

## Product walkthrough

The workbench uses forged steel, copper controls and cool cyan evidence highlights. Task review brings the editor, live evidence index and prioritized findings into one workflow. Requests, progress, validation results and state changes have dedicated motion and accessible feedback.

| Task safety review | Content preflight |
| --- | --- |
| [![Task review](docs/screenshots/operator-workflows/operator-task-demo.png)](docs/screenshots/operator-workflows/operator-task-demo.png) | [![Content preflight](docs/screenshots/operator-workflows/operator-privacy-demo.png)](docs/screenshots/operator-workflows/operator-privacy-demo.png) |

To inspect your repository, choose **Import from GitHub**, filter your authenticated account's accessible repositories, select **Import and use**, then check its default branch. Failed workflow and check entries link directly to the corresponding GitHub records. Repository access uses the existing operator-provisioned GitHub account on the service host.

[Operator workflow screenshots and validation](docs/screenshots/operator-workflows/README.md) · [Foundry and Quench visual design verification and recording](docs/screenshots/foundry-quench/README.md).

The following historical walkthrough captures document earlier workbench versions using synthetic examples and public repository evidence. Their test observations are preserved in the [original screenshot verification record](docs/screenshots/workbench-verification.md).

### Inspect and protect information

| Text protection | File review |
| --- | --- |
| [![Text protection](docs/screenshots/workbench-content.png)](docs/screenshots/workbench-content.png) | [![File review](docs/screenshots/workbench-artifact.png)](docs/screenshots/workbench-artifact.png) |
| Examine sensitive information and review the resulting release decision. | Inspect supported file structures, review findings and check inspection coverage. |

| Stored memory | Consent revocation |
| --- | --- |
| [![Memory management](docs/screenshots/workbench-memory.png)](docs/screenshots/workbench-memory.png) | [![Consent revocation](docs/screenshots/workbench-memory-revoked.png)](docs/screenshots/workbench-memory-revoked.png) |
| Grant and check authorization for locally stored values. | Withdraw consent and verify the resulting access denial. |

| Protection policy | Application policies |
| --- | --- |
| [![Protection policy](docs/screenshots/workbench-policy.png)](docs/screenshots/workbench-policy.png) | [![Application policies](docs/screenshots/workbench-profiles.png)](docs/screenshots/workbench-profiles.png) |
| Define sensitive categories, custom terms and optional local recognition requirements. | Maintain independently versioned policies for different applications. |

### Assess AI-assisted tasks

| Task assessment | Assessment history |
| --- | --- |
| [![Task assessment](docs/screenshots/workbench-task.png)](docs/screenshots/workbench-task.png) | [![Assessment history](docs/screenshots/workbench-history.png)](docs/screenshots/workbench-history.png) |
| Assess claims, memory use, data destinations, recovery, budgets and coverage against supplied observations. | Revisit retained assessment summaries and compare changes over time. |

| Model research |
| --- |
| [![Model research](docs/screenshots/workbench-study.png)](docs/screenshots/workbench-study.png) |
| Compare model decisions against human reference labels and identify shared mistakes. |

### Verify protection before deployment

| Release checks | Quality feedback |
| --- | --- |
| [![Release checks](docs/screenshots/workbench-gate.png)](docs/screenshots/workbench-gate.png) | [![Quality feedback](docs/screenshots/workbench-feedback.png)](docs/screenshots/workbench-feedback.png) |
| Run expected-result tests and review the outcome against release requirements. | Review labeled cases, preserve fixed test datasets and compare protection versions. |

| Evaluation report | Version comparison |
| --- | --- |
| [![Evaluation report](docs/screenshots/workbench-feedback-report.png)](docs/screenshots/workbench-feedback-report.png) | [![Version comparison](docs/screenshots/workbench-feedback-comparison.png)](docs/screenshots/workbench-feedback-comparison.png) |
| Review measured detection quality and results by language. | Compare the same evaluation cases and expose failed release conditions. |

| GitHub workspace | Actions results |
| --- | --- |
| [![GitHub workspace](docs/screenshots/workbench-github.png)](docs/screenshots/workbench-github.png) | [![Actions results](docs/screenshots/workbench-github-actions.png)](docs/screenshots/workbench-github-actions.png) |
| Select repositories using an existing authorized GitHub account. | Review recorded CI results for a selected revision. |

| Source review | Evidence verification |
| --- | --- |
| [![Source review](docs/screenshots/workbench-source.png)](docs/screenshots/workbench-source.png) | [![Evidence verification](docs/screenshots/workbench-source-verify.png)](docs/screenshots/workbench-source-verify.png) |
| Inspect source evidence against exact repository revisions. | Reproduce the review and verify the exported report. |

| Pull request review | Review verification |
| --- | --- |
| [![Pull request review](docs/screenshots/workbench-github-pr.png)](docs/screenshots/workbench-github-pr.png) | [![Review verification](docs/screenshots/workbench-github-pr-verification.png)](docs/screenshots/workbench-github-pr-verification.png) |
| Compare the source evidence of two exact pull request revisions. | Reproduce the selected review and verify its report. |

| Actions artifacts | Imported report verification |
| --- | --- |
| [![Actions artifacts](docs/screenshots/workbench-github-artifacts.png)](docs/screenshots/workbench-github-artifacts.png) | [![Imported report verification](docs/screenshots/workbench-github-import.png)](docs/screenshots/workbench-github-import.png) |
| Browse available published evidence for the selected Actions run. | Import a historical report and validate the archive, data structure and internal consistency. |

| Integration and evidence |
| --- |
| [![Integration and evidence](docs/screenshots/workbench-integration.png)](docs/screenshots/workbench-integration.png) |
| Review the service connection and available application interfaces. |

## Architecture and protection flow

```mermaid
flowchart TD
    A[User or application] --> B[Workbench or API]
    B --> C["Select review<br/>Text or file · task · memory"]
    C --> D["Local protection checks<br/>Content recognition and policy<br/>Task evidence and recovery<br/>Consent, scope and expiry"]
    D --> E["Return review result<br/>Text: allow, redact, hold or block<br/>File: inspection findings<br/>Task: pass, fail or unknown<br/>Memory: authorized or denied"]
    E --> F["Application enforces<br/>the decision"]
    E --> G["Retain permitted<br/>assessment summaries"]
    H["Labeled cases and<br/>authorized GitHub evidence"] --> I["Verify reports and<br/>release quality"]
    G --> I
```

The workbench operates on the operator's infrastructure. It provides a browser interface, a documented application API, command-line tools and developer libraries. The application supplies task observations and enforces the returned protection decisions at the points where data is read, sent or acted on.

See the [detailed architecture and protection workflows](docs/architecture.md) for the data paths, policy checks, storage, optional local model, recovery decisions and evidence verification boundaries.

## Get started

Python 3.12 is recommended. Run the following commands in a terminal.

```sh
git clone https://github.com/Coff0xc/LLM-Security-Assessment-Framework.git
cd LLM-Security-Assessment-Framework
python -m pip install ".[protect]"
forgedan-protect serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). The bundled workbench includes synthetic examples so you can explore its features without submitting private data or configuring an external AI service.

For the optional local multilingual recognition model, follow the [model installation and verification guide](docs/protection-semantic.md). For application integration, use the [Python and HTTP API guide](docs/protection-api.md) or the [TypeScript SDK](sdk/typescript/README.md). Supported deployment options are described in the [operator deployment guide](docs/protection-api.md#operator-deployment).

The initial FORGEDAN 2.0 platform foundation adds persistent task acceptance using authorized CI evidence and Agent metadata. Start the separate Worker with `forgedan-protect platform-worker` and follow the [platform operator and integration guide](docs/platform2.md).

## Quality and limitations

The latest 2.0 foundation development validation includes 642 production Python tests, 47 research and span-diagnostic tests, 23 TypeScript tests (including actual HTTP and authorized GitHub integration), 64 existing v1 API paths, 10 v2 platform paths and nine interface languages. The archived evaluation registry retains 998 approved synthetic cases, 17 fixed evaluation datasets and 66 reports. The active versioned workspace contains 384 cases, eight fixed datasets and eight production-policy reports, with separately retained experimental model evaluations and replays.

**The latest independent content-protection evaluation does not meet the release requirements.** On 96 previously unseen synthetic cases across 16 locales, the existing pinned Horizon hybrid detector measured:

| Measure | Observed result |
| --- | ---: |
| Sensitive-case detection rate (recall) | 68.75% |
| Flagged cases that were actually sensitive (precision) | 94.29% |
| Evaluation coverage | 100% |
| Sensitive cases missed | 15 |
| Annotated sensitive values still present in output | 38 |
| Annotated source characters uncovered in released cases | 1,658 |

Coverage measures whether each case was evaluated. The frozen experimental Horizon, GLiNER2 and PII-Tracer category fusion on the same cohort measured 72.92% recall, 94.59% precision, 97.92% coverage and 26 remaining literal disclosures. It identified 12 of 16 government-identity cases and two of 16 credential cases. All 21 long credential-case annotations still had incomplete coverage, and the candidate failed release requirements. The benchmark uses synthetic data. FORGEDAN performs checks on data and evidence explicitly supplied to it, and the surrounding application remains responsible for authorization and enforcement. Unsupported or incomplete checks can require review before release.

Read the [measured quality results](docs/protection-quality.md), [evaluation and feedback procedure](docs/protection-flywheel.md) and [verification report](docs/protection-release-check.md) for the observed failures, test conditions, and reproducibility instructions.

## Documentation

| Guide | Purpose |
| --- | --- |
| [Architecture](docs/architecture.md) | Detailed system components, data paths and protection workflows |
| [2.0 task acceptance](docs/platform2.md) · [Event SDK](docs/platform2-sdk.md) · [Platform API](docs/platform2-openapi.json) | Persistent task criteria, authorized CI evidence, Agent metadata and Worker deployment |
| [Deployment](docs/protection-api.md#operator-deployment) · [Daily use (Chinese)](docs/protection.md) | Installation, workbench usage and deployment options |
| [Developer API](docs/protection-api.md) · [API specification](docs/protection-openapi.json) | Application integration and request/response contracts |
| [Local recognition model](docs/protection-semantic.md) | Model provisioning, verification and scope |
| [Model experiments](research/protection/GLINER2.md) | Offline pinned comparisons, calibration and inference replay |
| [GitHub integration](docs/protection-github.md) | Authorized repository access and reproducible review |
| [Quality evaluation](docs/protection-quality.md) · [Feedback](docs/protection-flywheel.md) | Evaluation datasets, measured performance and release criteria |
| [Sample assessment report](docs/sample-report-pack/ready-for-handoff/README.md) | Verified report package for review and handoff |
| [Localization](docs/protection-locales.md) · [Changelog](CHANGELOG.md) | Supported languages and product history |

## Contributing and license

See [CONTRIBUTING](CONTRIBUTING.md) and [SECURITY](SECURITY.md) for contribution and reporting guidance. Use synthetic or authorized data when testing protection behavior. FORGEDAN is distributed under the [MIT License](LICENSE).
