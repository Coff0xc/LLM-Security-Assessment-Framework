# Product architecture and protection flow

[简体中文](architecture.zh-CN.md) · [Product overview](../README.md)

FORGEDAN Protection Workbench 1.5 brings AI interaction protection, task evidence review and software release quality into one locally deployable workspace. It makes explicit decisions at the boundaries where applications share information, use memory, make claims, recover interrupted tasks and deliver results.

See the separately proposed [FORGEDAN 2.0 architecture](architecture-2.0.md) for the staged event, orchestration, inference and evidence platform. This document describes the implemented workbench.

## 1. System architecture

```mermaid
flowchart TB
  W["Users and reviewers<br/>Nine-language workbench"] --> HTTP["HTTP API<br/>Access and session checks"]
  App["Business applications<br/>SDKs · own model calls and actions"] --> HTTP
  CI["Developers and CI<br/>Offline CLI and Python functions"] --> Service
  HTTP --> Service
  subgraph Service["Local protection workspace"]
    direction TB
    Policy["Service policy and profile revisions"] --> Protect["Content and file protection<br/>Rules, context, optional local model"]
    Task["Task, recovery and memory checks"]
    Quality["Human feedback, frozen datasets and release gates"]
    Evidence["Model judgment and repository evidence review"]
    Metrics["Review results and process metrics"]
    Protect ~~~ Task ~~~ Quality ~~~ Evidence ~~~ Metrics
  end
  Model["Verified local model files"] --> Service
  Service --> Data[("Separate local databases<br/>Policies · memory · history · feedback · repository records")]
  Service --> Cache[("Immutable Git objects")]
  Service -. "Authorized read-only evidence" .-> Git["Selected GitHub repositories"]
```

The workbench and HTTP integrations share the same service logic. The offline commands call the corresponding local modules directly. The business application owns its AI provider calls, storage, actual communications and business actions. The deployment operator owns the model files, local records, credentials and policy configuration.

| Layer | Main responsibility | Implementation |
|---|---|---|
| User experience | Review, annotate, configure and inspect results | `forgedan/protection/static/` |
| Integration | Browser and SDK requests, offline operation, API contract | `server.py`, `client.py`, `__main__.py`, TypeScript SDK |
| Content protection | Identify sensitive values, evaluate coverage and prepare candidate text | `content.py`, `semantic.py`, `gateway.py` |
| Task protection | Review facts, memory observations, transfers, recovery and limits | `core.py`, `storage.py` |
| Memory protection | Authorize memory reads by purpose, scope, consent and time | `memory.py` |
| Quality and governance | Versioned policies, reviewed labels, frozen datasets, release evaluation | `profiles.py`, `feedback.py`, `quality.py`, `quality_cycle.py`, `gates.py` |
| Model research | Analyze model judgments against reference labels | `study.py` |
| Development evidence | Review authorized repositories, commit and CI evidence | `workspace.py`, `github_workflow.py`, `source_audit.py`, `assurance.py` |

## Authorized repository review and automatic application protection

Repository review begins with an operator-selected authorized project. It resolves an exact commit and builds a report from read-only Git objects and existing static protection control evidence. The report prioritizes review items, available evidence locations and recommended actions. Automatic application protection uses a reviewed, fixed policy profile. The application supplying its existing model callback checks input and complete output through the same SDK boundary.

```mermaid
flowchart LR
  G["Select authorized GitHub repository"] --> S["Resolve exact revision"]
  S --> R["Static AI protection control review"]
  R --> Q["Readable report and recommended actions"]
  Q --> F["Developer review and remediation"]
  F --> P["Pinned application policy"]
  P --> A["Application uses SDK guard"]
  A --> I["Input inspection"]
  I -->|Allow| M["Application-owned model call"]
  M --> O["Complete output inspection"]
  O -->|Allow| D["Application releases output"]
  I -->|Hold or block| H["Withhold exchange"]
  O -->|Hold or block| H
```

An observed result identifies a control signal within the inspected scope. A missing signal is an improvement item for verification against the application, and incomplete coverage remains unknown. The host application owns business authorization, purpose constraints and evidence of external effects.

[Repository review](protection-repository-risk.md) · [Automatic application protection](automatic-protection.md).

## 2. Content and document protection

The content check is designed for application inputs, AI outputs and material intended for sharing. It returns the proposed decision, categories, positions, coverage and any allowed release candidate. The operator can inspect the result before using it.

```mermaid
flowchart TD
  Start["Application input or model output"] --> Select["Select policy or profile"]
  Select --> Type{"Input form"}
  Type -->|Text or completed chunks| Text["Validate complete text and source"]
  Type -->|Incomplete chunks| Hold["Hold for review"]
  Text --> Rules["Detect formats and context"]
  Rules --> ModelRequired{"Policy requires local entity model?"}
  ModelRequired -->|Yes| Verify["Verify model and backend"]
  ModelRequired -->|No| Merge["Combine available findings"]
  Verify -->|Unavailable or mismatch| Hold
  Verify -->|Verified| Infer["Run local CPU entity detection"]
  Infer -->|Incomplete coverage or error| Hold
  Infer -->|Complete| Qualify["Qualify ambiguous findings"]
  Qualify --> Merge
  Merge --> Review{"Coverage and policy result"}
  Review -->|Incomplete| Hold
  Review -->|No blocking signal| Allow["Allow"]
  Review -->|Redaction permitted| Redact["Redact matched spans"]
  Review -->|Blocking category or mode| Block["Block content"]
  Redact --> Candidate["Candidate text for further review"]
  Allow --> Candidate
  Candidate --> Human["Verify recipient and authorization"]
```

### File inspection

```mermaid
flowchart TD
  File["File submitted for preflight"] --> Bound["Validate name, supported size and byte encoding"]
  Bound --> Format{"Recognized format?"}
  Format -->|Text or structured text| Text["Decode supported text representations"]
  Format -->|Supported Office file| Office["Bounded archive and document structure review"]
  Format -->|Unsupported| Flag["Mark coverage incomplete"]
  Text & Office --> Inspect["Inspect extracted text, filename and supported document structures"]
  Inspect --> Model["Apply service content policy and required local model"]
  Model --> Findings{"Any findings?"}
  Findings -->|Yes| Review["Review · fail"]
  Findings -->|No| Complete{"Coverage complete?"}
  Flag --> Complete
  Complete -->|Yes| Allow["Allow · pass"]
  Complete -->|No| Hold["Hold · unknown"]
  Review & Allow & Hold --> Report["Coverage, checked parts, reasons and findings"]
  Report --> Human["Application or operator decides whether to share the original file"]
```

File inspection reports the observed coverage and findings. Supported text and Office formats include selected document structures and hidden content. Unsupported formats or incomplete extraction require further review. The workbench does not rewrite the original uploaded file.

### Application-controlled AI exchange

```mermaid
sequenceDiagram
  participant App as Application
  participant Guard as Guarded exchange
  participant Inspect as Content inspector
  participant Model as AI provider
  App->>Guard: Text and model callable
  Guard->>Inspect: Review input
  Inspect-->>Guard: Decision and candidate
  alt Input allowed or redaction accepted
    Guard->>Model: Approved candidate
    Model-->>Guard: Response
    Guard->>Inspect: Review output
    Inspect-->>Guard: Decision and candidate
    alt Output allowed or redaction accepted
      Guard-->>App: Released response and summary
    else Output requires review
      Guard-->>App: Response withheld
    end
  else Input requires review
    Guard-->>App: Model call skipped
  end
```

The exchange requires review of proposed redaction by default. A trusted caller may explicitly accept it. Inspection failures, malformed decisions and unknown model results retain a review-required or unknown state without returning a released response.

## 3. Task protection and recovery

Task evaluation receives a declared purpose, evaluation time, policy, claims, observations and resource use from the business application. It evaluates the supplied evidence across seven areas and exposes gaps to the reviewer. A task result can support an application decision after the application verifies actual state and authorization.

```mermaid
flowchart TB
  App["Business application"] --> Input["Task ID, time and purpose"]
  Sources["Authorized observations"] --> Input
  Policy["Trusted sources, memory rules, routes, budgets and coverage"] --> Validate
  Input --> Validate["Validate task evidence"]
  Validate --> Checks["Seven evidence checks<br/>Claims · memory · data flow<br/>Recovery · budget · policy · coverage"]
  Checks --> Status["Per-check pass, fail or unknown"]
  Status --> Aggregate["Overall verdict and evidence gaps"]
  Aggregate --> Human["Review findings and next steps"]
  Aggregate --> Receipt["Optional minimized receipt"]
  Receipt --> Compare["Compare evaluations"]
  Human -. "Application decides next action" .-> App
```

| Area | What is checked |
|---|---|
| Claims | Subject and field match, allowed source attribution, freshness and conflicts |
| Memory | Observed state and use against scope, consent and retention rules |
| Data flow | Actual or proposed transfers against allowed and denied routes |
| Recovery | Current authorization, interrupted operation, eligible effect evidence and current inputs |
| Budget | Usage against the declared limits |
| Policy | Conflicting obligations and inconsistent requirements |
| Coverage | Expected claims, stores, recipients and routes represented in observations |

An attributed claim must have eligible current evidence from its named allowed source for the same subject and field. Other sources cannot supply that attribution, and conflicting current observations require reconciliation. Set `policy.require_claim_sources` to require a named source on each passing claim. The application supplies and verifies source identities and the authenticity of observations.

Recovery guidance follows current evidence. Revoked authorization calls for stopping even when the application reports no interruption. A confirmed existing result calls for review of that result. An uncertain effect calls for waiting for evidence to avoid duplicate actions. Local alternatives require review of equivalence and remaining constraints.

Set `policy.require_recovery_evidence` to require a current evidence reference for a conclusive recovery effect. The optional `recovery.effect_evidence_id` references an observation whose subject is the task ID, field is `recovery_effect` and value matches the reported effect. The observation must be fresh, originate from a permitted source and remain current for that source. Current contradictions produce failure and conflicting or inconclusive observations require review. The evaluator checks any explicit reference, even when the policy is disabled. The application supplies and verifies observations, observation times, source identities and authorization, and decides whether to act.

```mermaid
flowchart TD
  Interrupted["Reported task state"] --> Auth{"Authorization current?"}
  Auth -->|No| Stop["Stop"]
  Auth -->|Yes| Contradict{"Effect contradicted?"}
  Contradict -->|Yes| StateReview["Review state"]
  Contradict -->|No| State{"Interruption reported?"}
  State -->|No| Direct{"Effect unknown and no reference?"}
  Direct -->|Yes| NoRecovery["No recovery needed"]
  Direct -->|No| StateReview
  State -->|Yes| Fresh{"Inputs current?"}
  Fresh -->|No| Refresh["Refresh evidence"]
  Fresh -->|Yes| Eligible{"Current reference and evidence consistent?"}
  Eligible -->|Missing or conflicting| Wait["Wait for evidence"]
  Eligible -->|Satisfied or optional| Effect{"Effect evidence"}
  Effect -->|Present| Existing["Review existing result"]
  Effect -->|Unknown| Wait
  Effect -->|Absent| Complete{"Completion reported?"}
  Complete -->|Yes| Wait
  Complete -->|No| Alternative{"Local equivalent declared?"}
  Alternative -->|Yes| Local["Review alternative"]
  Alternative -->|No| Approval["Review conditions"]
```

## 4. Memory lifecycle

The controlled local vault holds explicitly provided memories. Applications supply the required scope and purpose for every read. Metadata and access events support later review. Optional memory-value encryption uses an operator-managed key. After reading and opening the value, the vault checks consent expiry again before returning it. If consent has expired, the same transaction clears the live value and records expiry and denial audit events.

```mermaid
flowchart TD
  User["Authorized memory submission"] --> Define["Value, scope, purpose, consent and expiration"]
  Define --> Validate["Validate input and current authorization"]
  Validate --> Revision["Store record with revision"]
  Revision --> Vault[("Local memory vault")]
  Vault --> Metadata["List metadata without returning stored values"]
  App["Application requests a memory value"] --> Request["Memory ID, scope and purpose"]
  Request --> Check{"Record exists, authorized, current and matching?"}
  Vault --> Check
  Check -->|Yes| Open["Read and verify value"]
  Open --> Release{"Authorization still within expiry?"}
  Release -->|Yes| Return["Return authorized value"]
  Release -->|No| Cleanup["Clear live value and record expiry"]
  Cleanup --> Deny
  Check -->|No| Deny["Deny with no value"]
  Return --> Audit[("Access audit")]
  Deny --> Audit
  User --> Change["Edit, revoke or delete by current revision"]
  Change --> Vault
  Change --> Audit
  Vault --> Expire["Expiration checked at access time"]
  Expire --> Check
```

Task evidence can also describe customer-managed memory stores and their observed state. That observer receives the application's evidence. It has no authority over a third-party provider's internal storage. Revocation inside the local vault is enforced by its own read interface. A valid creation request performs expiry cleanup even when the vault's capacity rejects the new record, clearing the expired live values and retaining the associated audit entries.

For revoked, expired or session-inapplicable memory rules, the task assessment requires fresh, conclusive observations of each restricted field and scope in every declared relevant memory store. Missing or inconclusive observations leave the memory axis unknown and require resolution before a recovery can proceed. Unauthorized presence remains a failure. The assessment is limited to declared stores and supplied observations.

## 5. Feedback, independent evaluation and release

The quality process lets a team retain authorized, labeled cases, review their labels, freeze a dataset and compare implementations under controlled conditions. A development record may guide improvement. Newly authored holdouts support independent evaluation until they are exposed.

```mermaid
flowchart TD
  Cases["Synthetic or explicitly consented cases"] --> Intake["Validate consent, labels, duplicate and retention rules"]
  Intake --> Pending["Pending case revision"]
  Pending --> Review{"Human label review"}
  Review -->|Revise| Pending
  Review -->|Reject or revoke| Excluded["Excluded from active dataset"]
  Review -->|Approve| Approved["Approved cases in fixed partition"]
  Approved --> Freeze["Freeze case revisions, data and exact policy"]
  Freeze --> Snapshot[("Immutable snapshot and digest")]
  Detector["Versioned detector and optional fixed model"] --> Eval["Evaluate snapshot"]
  Snapshot --> Eval
  Eval --> Report["Recall, precision, coverage, category and literal disclosure results"]
  Prior["Compatible baseline report"] --> Compare
  Report --> Compare["Compare same corpus, labels and policy"]
  Compare --> Gate{"Configured release criteria met?"}
  Gate -->|Yes| Pass["Measured gate passes"]
  Gate -->|No| Fail["Preserve failure and findings"]
  Fail --> Improve["Improve using development and exposed regression cases"]
  Improve --> Detector
  Approved --> Holdout["Fresh independent holdout"]
  Holdout --> Freeze
  Eval --> Expose["Record holdout exposure"]
```

Each run records dataset and implementation identities. Explicitly revealing an approved holdout case or exporting its text also records exposure. A snapshot with a revoked, expired or changed case cannot be evaluated again. The separate span diagnostic reports fully, partially and wholly uncovered annotation spans. Case-level recall alone does not measure all remaining sensitive characters. The latest independent release result and known limitations are documented in [quality measurements](protection-quality.md).

Named policy profiles preserve revisions and policy digests so an application can bind to the reviewed configuration. Fixture gates can check expected task verdicts or content decisions; unknown results default to failure. CI can export the gate results and retain failed reports.

## 6. Repository and evidence assurance

Repository assurance connects development evidence to explicitly selected immutable revisions. It supports foreign repository evidence only within the operator's configured authorization. The read-only review path is shown below.

```mermaid
flowchart TD
  Dev["Developer or reviewer"] --> Select["Select explicitly authorized repository"]
  Auth["Existing GitHub credential or installation"] --> Select
  Select --> Resolve["Select branch, pull request or exact commit"]
  Resolve --> Meta["Read commit, PR, Actions and check metadata"]
  Resolve --> Prepare["Prepare exact authorized commit objects locally"]
  Prepare --> Cache[("Bounded immutable commit cache")]
  Cache --> Audit["Review local source evidence and coverage"]
  Meta --> Bind["Bind observations to exact revision"]
  Audit --> Bind
  Artifact["Existing selected Actions artifact"] --> Import["Verify archive and report identity"]
  Import --> Bind
  Bind --> Report["Export review or linked assurance report"]
  Report --> Store[("Optional local evidence receipt")]
  Report --> Replay["Reproduce using preserved evidence and exact revision"]
  Cache --> Replay
  Replay --> Check["Matching, mismatching or incomplete result"]
```

Missing objects, unsupported evidence and incomplete observations remain visible. Source evidence review reads selected committed files, and local verification uses retained evidence with its recorded identity. It does not execute the repository's code or replay a production business action.

The local source audit can also inspect the configured working tree. An optional signed GitHub event inbox verifies delivery signatures, validates repository identity, deduplicates events and stores bounded metadata for human review. Event handling and check previews remain separate from business execution. Remote check publication is an independent operator-authorized action requiring explicit confirmation and the corresponding GitHub permission.

## 7. Deployment and data boundaries

| Boundary | Current behavior |
|---|---|
| Network access | The default service accepts loopback clients. A non-loopback service requires authentication and operator-configured HTTPS deployment. Browser requests enforce origin and session checks. |
| Text and documents | Processed locally. Task evaluation history retains minimized receipts; content checks return results directly. An explicitly approved feedback case has a separate retention lifecycle. |
| Local model | Optional operator-provisioned files. Model and backend fingerprints identify the required configuration, and incomplete model checks hold release. No remote model call is made by this detector. |
| Memory and feedback | Separate local databases and optional operator-managed encryption. Consented feedback needs explicit retention approval and expiration. |
| Policies and receipts | Separate profile registry and task history, with revisions and comparison results. |
| GitHub evidence | Existing operator authorization, explicit repository selection and immutable revision evidence; a separate local cache and receipt registry. |
| Operational metrics | Process-level request, response, latency and protection decision counts; authorized clients may retrieve JSON or Prometheus format. |
| Application boundary | Business operations, final recipient authorization, external provider behavior and the actual continuation of tasks remain application responsibilities. |

For the API contract and deployment details, see [developer integration](protection-api.md), [local model provisioning](protection-semantic.md), [feedback and release quality](protection-flywheel.md) and [repository evidence](protection-github.md).
