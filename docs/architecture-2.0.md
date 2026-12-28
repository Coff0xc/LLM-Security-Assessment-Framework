# FORGEDAN 2.0 architecture design

[简体中文](architecture-2.0.zh-CN.md) · [Competitive and engineering research](research/forgedan-2.0.md) · [Implemented 1.5 architecture](architecture.md)

Design status — 2026-12-29, staged architecture and implementation specification. The first production foundation is implemented and subsequent modules remain staged. Delivered 1.5 behavior is documented in the separate release verification record.

The first production foundation is documented in the [platform operator and integration guide](platform2.md), with the versioned API, SQLite storage, independent Worker and exact GitHub CI acceptance flow.

## 1. Product direction

FORGEDAN 2.0 centers on **agent task acceptance, behavior audit and trustworthy governance**. Projects and tasks organize original requirements, actual execution, deliverables, claims, evidence, risks and subsequent verification.

For one task, an operator should be able to determine what the AI claims to have done, which acceptance criteria are supported by actual evidence, whether the current commit and CI results belong to that task, whether data or operations exceed authorization, what requires attention, and which conclusions became stale after requirements, code or policy changed.

The operator journey is project and authorized source selection, task/run correlation, criterion-by-criterion evidence review, assignment and re-verification on the new version. Task owners confirm criteria and acceptance, developers implement repairs, and security reviewers evaluate risk and verification evidence.

The positioning requires real user pilots. Existing source review, data protection, runtime protection, evaluation and GitHub evidence services remain usable independently and also contribute to the task governance workflow.

## 2. Existing capabilities and migration decisions

| Implemented 1.5 capability | Current boundary | Proposed 2.0 decision |
|---|---|---|
| HTTP workbench and content detector | Deployable product interfaces | Retain `/api/v1` compatibility |
| Task evaluation and recovery in `core.py` | Requires explicit structured observations | Reuse as deterministic evidence verifier |
| `memory.py` and `profiles.py` | Local authorization and version checks | Add project relations and policy references, preserve enforcement |
| GitHub workflow, exact commit source audit and CI metadata | Explicit registered repository scope and static assessment | Reuse connectors and evidence converters |
| Signed GitHub inbox and receipts | Per-repository event records without unified orchestration | Connect to platform events and jobs |
| `GitHubReviewJobs` | Two in-process workers, four active jobs, temporary results | Durable queue for new async flows; migrate legacy jobs incrementally |
| Task receipts, memory, profiles, feedback, GitHub SQLite stores | No unified project/task/trace relationships | Platform metadata database and controlled legacy adapters |
| Guarded text exchange and Python/TypeScript SDK | Application owns model call; input/output checks | Keep sync boundary, add opt-in event collection and correlation |
| Evaluation flywheel and frozen release gates | Reproducible cases and recorded failures | Reuse as evaluation and release service |
| Existing `forgedan/adapters` base/factory | Multiple model drivers and async response convention | Governance wrapper and per-driver compatibility tests |
| Static workbench and separate Vue 3/TypeScript project | Existing operator UI is deployed | Migrate platform UI incrementally to Vue 3/TypeScript; retain compiled assets in distributable package |

Keep tested low-level decisions, authorization checks and evidence verification. Legacy receipts describe recorded facts; unavailable historical sessions or traces remain unknown.

## 3. Modular monolith

```mermaid
flowchart TD
    subgraph SRC["Authorized sources"]
      A["Application / Agent SDK"] --> ING["Ingest and minimize"]
      B["GitHub / CI / issue records"] --> ING
      C["Explicitly provided documents and sessions"] --> ING
    end
    subgraph FAST["Realtime protection"]
      A --> GUARD["Sync input, output and authorization checks"]
      GUARD --> RESP["Application acts or holds"]
      GUARD -. "Protection decision event" .-> ING
      RESP -. "Application-reported outcome" .-> ING
    end
    subgraph DATA["Platform core"]
      ING --> EVENT["Unified event store"]
      EVENT --> QUEUE["Durable work queue"]
      QUEUE --> WK["Independent analysis worker"]
      WK --> CTX["Task context and evidence correlation"]
      CTX --> RULE["Rules and evidence verification"]
      CTX --> MODEL["Model adapter and candidate analysis"]
      MODEL --> RULE
      RULE --> EVAL["Versioned evaluations and findings"]
      EVAL --> INC["Incidents and re-verification"]
      EVENT --> READ["Project-scoped query model"]
      EVAL --> READ
      INC --> READ
    end
    READ --> UI["Task acceptance / Observability / Risk center"]
```

Initial deployment uses one Python codebase with an HTTP process, an independent worker, a platform SQLite database, and local encrypted evidence storage. HTTP performs validation, short transactions and queries. Long-running analysis executes in the worker, while synchronous protection is independent of deep analysis.

| Proposed module | Responsibility |
|---|---|
| `platform.domain` | Versioned project, task, event, evidence and evaluation contracts |
| `platform.ingest` | Authorized connectors, parsing, minimization, deduplication |
| `platform.jobs` | Durable work, leases, retries, recovery and observability |
| `platform.context` | Within-project task, trace, commit and evidence links |
| `platform.inference` | Model configuration, outbound authorization, routing, budgets, structured output |
| `platform.analysis` | Task understanding, candidate claims, rule validation and recommendations |
| `platform.governance` | Proposed action authorization, incident lifecycle and re-verification |
| `platform.api` | Versioned API, project query models and SDK contracts |

A single-host Docker Compose deployment runs HTTP and independent worker processes with a shared local platform database and authorized evidence volume. Configuration controls concurrency and restart behavior. Initial delivery does not require an extra message service. Operational metrics include last source receipt, accepted/conflicting/rejected events, backlog and queue age, worker leases/retries, guard decisions and confirmed model usage. Diagnostic logs exclude raw sensitive content.

These are candidate module names, with cross-module interaction through domain interfaces, project-scoped events and explicit shared transactions. SQLite is a local single-host store. WAL permits concurrent readers and writers while coordinating one writer; write transactions must stay short. [SQLite WAL](https://www.sqlite.org/wal.html)

## 4. Unified domain model

```mermaid
erDiagram
  WORKSPACE ||--o{ PROJECT : owns
  PROJECT ||--o{ DATA_SOURCE : authorizes
  PROJECT ||--o{ AGENT : contains
  PROJECT ||--o{ SESSION : owns
  PROJECT ||--o{ TASK : defines
  TASK ||--o{ TASK_SESSION : relates
  SESSION ||--o{ TASK_SESSION : relates
  PROJECT ||--o{ TRACE : scopes
  SESSION o|--o{ TRACE : records
  TRACE ||--o{ SPAN : contains
  PROJECT ||--o{ EVENT : scopes
  SPAN o|--o{ EVENT : emits
  TASK ||--o{ CLAIM : collects
  EVENT ||--o{ EVIDENCE : yields
  EVENT ||--o{ ARTIFACT : produces
  CLAIM ||--o{ CLAIM_EVIDENCE : links
  EVIDENCE ||--o{ CLAIM_EVIDENCE : links
  ARTIFACT o|--o{ EVIDENCE : supports
  PROJECT ||--o{ EVALUATION : scopes
  TASK o|--o{ EVALUATION : reviewed
  PROJECT ||--o{ POLICY : defines
  POLICY ||--o{ EVALUATION : pins
  EVALUATION ||--o{ FINDING : records
  PROJECT ||--o{ INCIDENT : owns
  INCIDENT o|--o{ FINDING : tracks
  PROJECT ||--o{ JOB : schedules
```

Every entity has a stable ID, project scope and creation time. A Task represents the user's objective; a Job represents platform work. Relationships support multiple executions and verification attempts.

| Entity | Required information |
|---|---|
| Workspace | Deployment and trust boundary, members and default retention |
| Project | Workspace, authorized sources, policy references, status, lifecycle |
| DataSource | Source identity, connector kind, authorized resources, credential reference, allowed events, status and capture coverage |
| Agent | Host or agent integration ID, version, permitted projects |
| Session | Source identifier, timestamps, agents, authorization, capture scope |
| Task | Original requirement reference/version, acceptance criteria version, status |
| Trace | Source trace ID, session/task links, timing, completeness |
| Span | Span ID, parent, operation, timing, outcome |
| Event | Type, source, occurrence/ingestion time, idempotency key and context |
| Artifact | Kind, version, storage reference, digest, producing event |
| Claim | Explicit claim, task and requirement version, time and source reference |
| Evidence | Provenance, external entity ID, exact revision, timing, coverage, verification status, digest |
| Finding | Review item or verified issue, claim, evidence, recommendation, applicability |
| Incident | Tracked findings, owner, lifecycle, history and re-verification |
| Policy | Policy ID, immutable revision snapshot and digest, scope, outbound constraints and decision rules |
| Evaluation | Target, evidence version, evaluator/model and policy revisions, verdict, digest |
| Job | Work type, project, input reference, state, deduplication key, lease, attempts |

The initial service instance remains one trust domain, with connector credentials bound to projects, event types and purposes. Team deployments will separate producer, reviewer, project administrator, integration administrator and platform administration permissions, recording approvals, revocations, cross-domain access and configuration changes.

Use same-project composite foreign keys. Source trace identifiers are correlation signals; authenticated source configuration establishes identity and scope. A task can have zero or multiple sessions with provenance-bound relationships. Similar names or timestamps alone cannot establish those links.

### 4.1 Candidate event envelope

```json
{
  "schema_version": 1,
  "project_id": "project-id",
  "source_id": "authorized-sdk-source-id",
  "source_event_id": "evt-001",
  "event_type": "guard.decision.recorded",
  "occurred_at": "2026-12-29T00:00:00Z",
  "session_id": "session-id",
  "task_id": "task-id",
  "trace_id": "trace-id",
  "span_id": "span-id",
  "policy_ref": {"id": "profile-id", "revision": 1, "digest": "sha256"},
  "attributes": {"stage": "input", "decision": "hold", "coverage_complete": false},
  "evidence_refs": []
}
```

These identifiers are illustrative. Production validates schema, size, types, timestamps and scope, and adds server-observed receipt time, authenticated provenance and canonical digest.

- A unique `(project_id, source_id, source_event_id)` key makes identical retransmissions idempotent. A different digest at the same key creates a conflict, never an overwrite.
- Adopt CloudEvents-inspired source, identity and versioning; validate full interchange compatibility separately. [CloudEvents specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md)
- Persist an event and its initial triggered job in one transaction; corrections append a versioned event that references the previous event.
- Preserve delayed and out-of-order events and missing parents as explicit completeness information.
- Default capture includes operation, outcome, timing, revisions, classification and digest. Raw content and sensitive tool arguments need explicit authorization, minimization, encryption and expiry. Generic object serialization into telemetry is prohibited.
- Map supported OpenTelemetry trace/span fields explicitly, retain provenance and independently validate evidence. GenAI semantic conventions require explicit opt-in for content capture. [OpenTelemetry traces](https://opentelemetry.io/docs/concepts/signals/traces/) · [GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md)

Candidate v2 interfaces include `POST /api/v2/projects/{project_id}/events/batch`, task and trace queries, jobs, evaluations and incident views. Server-side connector credentials bind a project and event types. Client-provided project IDs cannot grant access. Batch results distinguish accepted, duplicate and rejected events. Existing v1 interfaces remain compatible.

### 4.2 Storage and migration

Use versioned migrations for a new platform database. Existing v1 stores keep original data and authorization logic. Migration registers authorized projects/sources and imports minimal metadata with legacy IDs, transform versions and digests. Idempotent replay and rollback of the candidate platform database are supported; migration does not invent missing history. Legacy policy events that contain only revision and digest cannot reconstruct historical policy bodies; new revisions use immutable full policy snapshots.

Authorization applies to project links, access, deletion and retention. Credentials cannot appear in general events, model inputs or reports. Raw evidence has separate encrypted storage, key references and explicit TTL. Low-entropy sensitive values must not become public dictionary-searchable hashes; retain controlled opaque references. Expired or revoked evidence is removed according to policy, with minimal audit metadata and invalidation of dependent current evaluations. A team edition may later use PostgreSQL and authorized object storage through the same repository interfaces.

## 5. Automatic collection

| Connector | Initial allowed data | Boundary |
|---|---|---|
| Python/TS SDK | Explicit task lifecycle, protection decision, reported operation outcome, artifact digest | Opt-in application configuration; decision and actual result separately recorded |
| GitHub/CI | Registered numeric repository ID, exact commit, PR revisions, run ID/attempt and outcomes | Signed deliveries, deduplication, identity recheck; no repository execution |
| Existing receipts | Minimized content/task/quality summaries and references | Preserve authorization; no fabricated trace links |
| OpenTelemetry | Approved trace/span/event metadata and explicit mappings | Content capture disabled by default, expose sampling and gaps |
| Agent checkpoint (later) | Authorized minimal session-to-commit manifest | Never collect global machine logs or private session directories automatically |

A GitHub receiver verifies signatures and delivery IDs, persists valid deliveries rapidly and lets a worker query the authorized exact commit and CI run. GitHub does not automatically redeliver failures, so a configured, scoped reconciliation process is required to address gaps. [GitHub webhook practices](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) · [Handling failed deliveries](https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries)

Entire CLI offers a useful example of session-to-commit checkpoints. Start with explicitly authorized, minimal linkage manifests; treat raw session content as separately permissioned, and verify task completion from actual evidence. [Entire CLI](https://entire.com/gh/entireio/cli/files)

## 6. Durable asynchronous work

The database is the initial event bus and queue. Allowlisted defensive analysis jobs must not run arbitrary target repository code or user commands.

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: acquire lease
    running --> completed: atomic result
    running --> retry_wait: temporary error or expired lease
    retry_wait --> queued: available
    running --> failed: permanent error or attempts exhausted
    queued --> cancelled: authorization withdrawal
    retry_wait --> cancelled: authorization withdrawal
    running --> cancelled: no further result publication
```

The candidate Job schema carries project, work type, input reference and digest, status, attempts, availability, lease owner/expiry, lease epoch, heartbeat, idempotency key, result reference and error classification.

Workers claim eligible jobs in short `BEGIN IMMEDIATE` transactions while advancing the lease epoch. Work executes outside the transaction. Heartbeats extend valid leases; before final publication the worker checks the authorization, input/policy pins and lease epoch. Evaluation, findings and completion commit atomically with unique idempotency keys, so stale workers cannot overwrite a result. Retry temporary faults within explicit attempt limits; invalid input, revoked permission and policy denial remain explicit terminal outcomes.

Use bounded project concurrency, queue capacity and timeouts; expose backlog and coverage gaps. Cancellation governs the platform job and publication of its result. Host application effects must be observed independently. Reclaim expired leases after restart. Recover stages from versioned input/output references and digests where safe, beginning with idempotent stages.

`BEGIN IMMEDIATE` may encounter a busy database. Handle bounded retry of storage contention and keep external calls outside transactions. [SQLite transaction documentation](https://www.sqlite.org/lang_transaction.html)

## 7. Inference service and evidence verification

```mermaid
flowchart TD
  R["Analysis request and bounded inputs"] --> P["Privacy, authorization and destination policy"]
  P --> B["Budget and routing rules"]
  B --> M["Operator-configured model adapter"]
  M --> V["Structured output validation"]
  V --> E["Evidence and policy check"]
  E --> F["Verified conclusion or explicit uncertainty"]
  P -->|Denied or incomplete| U["Safe degradation"]
  M -->|Failure or budget limit| U
  V -->|Invalid format or reference| U
```

### 7.1 Model management

A model configuration contains provider, model identifier/version or asset digest, endpoint and secret references, allowed data categories/purposes, capabilities, concurrency, timeout, limits, price/budget configuration and fallback policy. Operator-approved endpoints define the network boundary; remote TLS verification and outbound access restrictions apply. Model or tool output cannot select another destination.

Before each request, bind the task, model/configuration and policy versions, verify destination and data permission, minimize payload, and reserve budget transactionally. Recheck any fallback's privacy, authorization and budget independently. Record actual usage and reconcile reservations; unknown usage stays visible and retains pending reservation. Missing usage or default-zero fields from legacy drivers cannot be reported as a confirmed zero cost. Test connections with synthetic material and approved destinations. Model failure preserves deterministic findings and identifies unavailable deeper analysis.

Minimum durable model service entities

| Entity | Key fields |
|---|---|
| ModelConfigRevision | Project/workspace, provider config reference, model/asset digest, approved destination, permissions, capabilities and revision |
| InferenceReceipt | Task, configuration and policy revision, route, attempt ID, input/output evidence references, destination, actual or unknown usage |
| BudgetReservation | Budget scope, rate revision, unique attempt ID, reserved amount, actual settlement, pending status and deadline |

Budget reservation is atomic in short transactions. Each retry/fallback rechecks destination policy, task authorization and available limits and records a new attempt identity. Unconfirmed costs remain pending.

### 7.2 Eight separately callable analysis capabilities

| Capability | Input | Output |
|---|---|---|
| Task understanding | Authorized original requirement version | Proposed objectives and criteria with source references |
| Content understanding | Authorized minimized document or summary | Classification and review items |
| Behavior understanding | Project-bound actual events/trace | Candidate readable timeline |
| Evidence extraction | Captured artifacts and observations | Candidate evidence links and locations |
| Consistency check | Criteria, claims, evidence, policy | Candidate support, contradiction and gaps |
| Impact analysis | Validated findings and scope | Impact and rationale |
| Recommendations | Findings, policy and business constraints | Proposed actions and verification approach |
| Report generation | Rule-checked conclusions and references | Readable and structured report |

Business knowledge consists of authorized project sources, versioned documents and reviewed historical cases. Add retrieval later through controlled adapters that provide traceable context. Treat retrieved text according to its source and do not promote it automatically into a fact or permission.

LLM conclusions are candidates containing claims, predicates to verify, candidate citations, rationale and uncertainty. The service determines final rule validation, verdict and human-review requirements. Every analysis conclusion carries task and requirement revision, evidence IDs, evaluator/model references, rationale, uncertainty, rule validation and human-review requirement. Verify each reference belongs to the same authorized project, valid version and time, and meets the required evidence type, provenance and integrity checks. An existing reference establishes provenance only. Support or contradiction requires a rule to compare a verifiable applicable predicate, such as the required CI outcome for the exact commit. Missing predicates remain insufficient or require a reviewer. Unsupported or invented references, invalid output and unresolvable contradictions cannot create a verified acceptance verdict.

### 7.3 Acceptance statuses

| Verdict | Condition |
|---|---|
| Verified | Sufficient valid evidence supports the applicable criterion |
| Contradicted | Valid evidence explicitly contradicts the criterion |
| Partially verified | Only an independently assessable subset is supported |
| Insufficient evidence | Evidence absent, stale, conflicting or scope unclear |
| Needs human review | Applicability, interpretation or evidence selection needs an authorized reviewer |
| Not applicable | A recorded, verified task/policy scope excludes the criterion |

Individual criterion verdicts and aggregate delivery acceptance are distinct. The latter can be awaiting acceptance, accepted, needs action, held or stale. Acceptance requires all mandatory current-version criteria and applicable policies to be satisfied. Missing evidence cannot be overridden by a high model score; human review requires relevant evidence or an authorized scope revision. Verdict, job progress, runtime action, issue priority and capture completeness are separate dimensions. LLM scores may assist evaluation and prioritization; factual acceptance depends on validated evidence. Existing failure, unknown and quality-gate semantics remain in force.

## 8. Three operating modes and two execution paths

| Manual | Automatic | Realtime |
|---|---|---|
| Operator explicitly submits content, artifact or task | Authorized event triggers applicable checks and asynchronous analysis | Application checks model/data/tool authorization before the permitted operation |
| Fast check or queued review with evidence | Versioned evaluations, findings and targeted re-verification | Synchronous allow or hold/block; host reports actual outcome |
| Evidence gaps may be supplemented | Missing or delayed data remains explicit | SDK input/output checks, explicit untrusted source and policy revision |

Realtime uses the fixed policy guard and cannot wait for deep analysis. Async uses durable jobs and model candidates plus independent verification. Runtime authorization and the actual host effect are separately observed; missing effect evidence stays unknown. Defensive protection can automatically withhold a model request or data release. Business effects remain with the authorized host, which rechecks current authorization and state.

Authorized applications can select observation or enforcement mode; mode changes require administration permission. A host operation requiring approval records the requester, project/task, action and parameter digest, current policy revision, approver, expiry and one-time consumption state. The host rechecks authorization immediately before acting. Revoked, changed or already-consumed approvals cannot authorize new effects. Platform automated actions are limited to protective hold/block, authorized collection, analysis and re-verification.

Production evaluation products support ongoing session sampling and online/async evaluation. FORGEDAN uses the same separation of operational safety decisions and later evidence-based assessment. [AgentCore evaluation types](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations-types.html) · [LangSmith evaluation types](https://docs.langchain.com/langsmith/evaluation-types)

## 9. Product navigation and risk lifecycle

The first usable release organizes navigation around seven primary destinations.

| Destination | Purpose |
|---|---|
| Overview | Real project tasks, actionable items and integration state |
| Projects and integrations | Projects, Agent, GitHub, SDK, event sources and connection status |
| Task acceptance | Requirements, criteria, actual execution, evidence, gaps and re-verification |
| Execution observation | Sessions, traces, timelines, calls and policy decisions |
| On-demand analysis and protection | Text, file, session and project checks; memory authorization and realtime policy |
| Risk center | Review items, assignments, verification, repairs and closure |
| Evaluation and management | Evaluation flywheel, models/configuration and operational status |

An empty project displays no runtime data. Connection status distinguishes authorization, a successful connection test, actual received events and capture scope. Missing evidence links to specific steps, such as adding a task source or checking the commit relationship. Job status supplies actual progress. Specialize navigation into the planned fourteen modules only as concrete capabilities exist. Preserve the current steel, copper and cyan identity. Use action-oriented wording, display next actions, version and evidence before optional raw details.

```mermaid
stateDiagram-v2
    [*] --> open
    open --> acknowledged: confirm applicability and owner
    open --> not_applicable: authorized applicability review
    acknowledged --> in_progress: assigned and processing
    in_progress --> awaiting_verification: submit repair evidence
    acknowledged --> awaiting_verification: submit existing repair evidence
    awaiting_verification --> verified: new evidence confirms outcome
    awaiting_verification --> acknowledged: failed or incomplete
    verified --> closed: authorized closure
    verified --> stale: new revision or criteria
    closed --> stale: evidence scope invalidated
    closed --> reopened: new verified recurrence
    reopened --> acknowledged: confirm and assign
    stale --> awaiting_verification: verify again
```

Incidents relate original findings, evaluations, tasks and evidence. A stale closed incident needs verification because its scope changed; a reopened incident requires new verified recurrence. Acknowledging a discussion, submitting code and passing verification are distinct events. Old evaluations remain available and stale results cannot establish the new version's acceptance. Authorized reviewed failure cases can enter the evaluation flywheel; retain the independent holdout and original failure record.

## 10. Staged delivery and acceptance criteria

| Stage | Deliverable | Acceptance |
|---|---|---|
| 0 · Stabilize 1.5 | Direct repository review, fixed-policy automatic protection, readable report | Real UI/API/SDK and packaging, unchanged quality gates |
| 1 · Vertical platform slice | Project/Task/Session/Trace/Span/Event/Evidence/Job and minimal Claim/Evaluation/Finding; migrations, SDK ingestion, independent worker, task status UI | Two authorized sources link one project task; restart durable jobs and explainable deterministic result |
| 2 · Automatic evidence | Signed GitHub event scheduling, explicit task linkage, exact CI/artifact binding, minimized OTel import, acceptance and initial incident lifecycle | New criteria/commit invalidates prior evaluation; supported, contradicting or insufficient evidence |
| 3 · Unified inference | Approved model settings, outbound checks, budgets, structured candidate extraction, verification and reports | Actual configured model calls and safe failure; invalid evidence references rejected; independent evaluation |
| 4 · Continuous governance | Re-verification triggers, incident tracking, evaluation flywheel, team roles/isolation and optional PostgreSQL/object storage | Real pilots, authorized actions and reliability under measured load |

Connector, model-driver and verifier extensions use typed registration, declaring supported schemas, content scope, outbound access and execution privileges. Operators approve available extensions; initial delivery does not accept arbitrary executable plugins.

Build the event and evidence foundation before deep model analysis. Introduce Redis, separate vector stores, distributed messaging or clusters only after demonstrated capacity requirements.

### 10.1 First vertical-slice acceptance

The following are proposed test goals, to be measured during implementation.

- Receive explicit synthetic task lifecycle, protection decisions, actual commit and CI events; show the related task timeline after source configuration.
- Duplicate events with identical content yield no duplicate jobs. Conflicting event IDs and missing/out-of-order parents remain explicit and reviewable.
- Concurrent workers lease a job with at most one current result publication. Crash and restart recover expired leases; stale workers cannot write.
- Verify project-level isolation for events, evidence, models and jobs. Revoked authorization prevents further unauthorized work/publication.
- A claim of passing tests requires the correct repository, exact commit and matching successful run. Failed or missing evidence produces a distinct contradicted or insufficient verdict.
- A requirement, policy or artifact revision change retains old results as history and triggers versioned re-verification.
- Default source capture excludes credentials and raw sensitive material. Unauthorized sources, destinations and outbound data are rejected.
- When a configured model is added, malformed output, invented evidence references, timeouts, budget exhaustion and provider outage remain explicit failure or uncertainty.
- Exercise unapproved model calls and unauthorized cross-domain fallback with synthetic sensitive or incomplete inputs; an isolated provider stub must record zero requests. Verify concurrent atomic budget reservation, exhausted limits, pending unknown usage and reauthorization of every fallback.
- Test six reference viewports, keyboard access and reduced motion. Measure steps, completion rate, latency and manual fields from authorized source setup to first report. Proposed operator targets are at most two explicit actions from repository selection to submitting an analysis on an already connected account, and at least four of five target pilot users independently locating the first acceptance gap and its evidence. Record actual results and unfamiliar terminology.
- Run v1 regression, SDK, installation, frozen quality tests and release gates every stage. Preserve real successes and failures.

Measure current local event throughput, durable recovery time and realtime protection overhead with documented workloads before choosing performance targets. Report measured values and limitations rather than invented comparisons.

## 11. Completed independent architecture feasibility verification

An isolated Python standard-library experiment used synthetic data, with no production 2.0 API or migration. Two independent runs on Windows with Python 3.12.10 and SQLite 3.49.1 reproduced all seven case observations.

| Experiment | Actual outcome |
|---|---|
| Project/source scope | Four cross-scope writes rejected by compound foreign keys; explicitly scoped reads isolated |
| Idempotency and conflict | Same-digest duplicate produced no new job; different-digest conflict retained original event |
| Atomic event/job persistence | Two injected faults rolled back to zero events and jobs |
| Concurrent worker processes | Two actual workers produced one valid lease and one committed result |
| Process reopen and expired lease | Lease epoch 1→2; prior lease result and duplicate completion rejected |
| Source revocation | Old queued work and publication rejected even after reauthorization; fresh authorized result accepted |
| Exact CI evidence matching | Ten synthetic cases agreed with expected outcomes, including success, failure, wrong commit/run/attempt and insufficient scope |

Reproduce with

```powershell
.venv/Scripts/python.exe research/platform2/verify_event_orchestration.py
```

[Actual JSON result](../research/platform2/results/sqlite-feasibility-2026-12-29.json) · [Synthetic verification script](../research/platform2/verify_event_orchestration.py).

This is a feasibility check of transaction and relationship constraints. Composite foreign keys do not provide native SELECT row-level authorization; read queries are explicitly scoped. Production access policy, migration, physical power-loss, load, live GitHub delivery and model calls remain actual acceptance work for later stages.

## 12. Research and design status

Official product documentation indicates patterns of real trace capture, online/offline evaluation, requirement association, revision-triggered review and multistage protection. The design reuses FORGEDAN's tested capabilities and establishes a new cohesive platform boundary. Competitors were not deployed or performance-benchmarked; 2.0 runtime performance, generalization and user outcomes require independent verification.

[Competitive and engineering research](research/forgedan-2.0.md) · [1.5 repository review](protection-repository-risk.md) · [1.5 automatic protection](automatic-protection.md) · [Release verification](protection-release-check.md)
