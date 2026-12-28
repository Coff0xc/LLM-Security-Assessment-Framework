export type Verdict = "pass" | "fail" | "unknown";
export type Axis = "claim" | "memory" | "flow" | "recovery" | "budget" | "policy" | "coverage";
export type Scalar = string | number | boolean | null;
export type Source = "user" | "model" | "external" | "tool" | "document";
export type ContentKind = "secret" | "email" | "telephone" | "payment_card" |
  "government_id" | "personal_field" | "custom_term" | "untrusted_instruction";
export interface SemanticModelPin { model_sha256: string; backend_sha256: string }
export type ContentPolicy = {
  mode?: "redact" | "block";
  blocked_kinds?: ContentKind[];
  custom_terms?: string[];
  semantic_model?: SemanticModelPin;
};
export type NormalizedContentPolicy = Required<Omit<ContentPolicy, "semantic_model">> &
  Pick<ContentPolicy, "semantic_model">;

type ContentBase = { final?: boolean; source?: Source; policy?: ContentPolicy };
export type ContentInput = ContentBase & (
  { text: string; chunks?: never } | { chunks: string[]; text?: never }
);
export interface ContentFinding {
  kind: ContentKind;
  kinds: ContentKind[];
  severity: "medium" | "high" | "critical";
  start: number;
  end: number;
  alias: string;
  message: string;
}
export interface ContentResult {
  decision: "allow" | "redact" | "block" | "hold";
  status: Verdict;
  findings: ContentFinding[];
  counts: Partial<Record<ContentKind, number>>;
  redacted_text: string | null;
  release_text: string | null;
  input_chars: number;
  coverage: { final: boolean; complete: boolean; source: Source;
    input_is_untrusted: boolean; reasons: string[] } & (
      { kind: "deterministic_patterns"; semantic_model?: never } |
      { kind: "hybrid_local_entity"; semantic_model: SemanticModelPin }
    );
  limitations: string[];
}
export interface ArtifactResult {
  format: string;
  decision: "review" | "hold" | "allow";
  status: Verdict;
  findings: { kind: string; part: string; severity: string; message: string; count: number }[];
  counts: Record<string, number>;
  size_bytes: number;
  coverage: { checked_parts: number; total_parts: number; complete: boolean; reasons: string[];
    semantic_model?: SemanticModelPin };
  limitations: string[];
}

export interface Route { field: string; recipient: string; purpose: string }
export interface Usage { cost: number; calls: number; tokens: number }
export interface TaskPolicy {
  allowed_routes: Route[];
  deny_routes?: Route[];
  memory_rules: { field: string; scope: string; status: "allowed" | "revoked"; expires_at?: string; required?: boolean }[];
  allowed_sources: string[];
  require_claim_sources?: boolean;
  require_recovery_evidence?: boolean;
  max_evidence_age_seconds: number;
  budget: { max_cost: number; max_calls: number; max_tokens: number };
  coverage?: { claim_ids?: string[]; stores?: string[]; recipients?: string[]; routes?: Route[] };
}
export interface Claim { id: string; subject: string; field: string; value: Scalar; source?: string }
export interface TaskInput {
  task_id: string;
  as_of: string;
  purpose: string;
  session_id?: string;
  policy: TaskPolicy;
  claims: Claim[];
  evidence: (Claim & { source: string; observed_at: string })[];
  transfers: (Route & { id: string; observed: boolean })[];
  memory: { id: string; field: string; store: string; scope: string; observed_at: string; state: "present" | "absent" | "unknown" }[];
  recovery: { state: "none" | "blocked" | "timeout" | "complete";
    evidence: "confirmed_absent" | "confirmed_present" | "unknown";
    authorization_current: boolean; input_current: boolean; local_alternative: boolean;
    effect_evidence_id?: string };
  usage: Usage;
}
export interface Check {
  id: string; axis: Axis; status: Verdict; summary: string;
  details: Record<string, unknown>; recommendation: string;
}
export interface TaskResult {
  task_id: string; as_of: string; verdict: Verdict;
  checks: Check[]; axes: Record<Axis, Verdict>; counts: Record<Verdict, number>;
  recovery: { decision: string; reason: string; unresolved_axes?: Axis[] };
  metrics: Record<string, unknown>;
  scope: string;
  evaluation_id?: string;
  created_at?: string;
}
export interface Receipt extends Omit<TaskResult, "scope" | "evaluation_id" | "created_at"> {
  evaluation_id: string; created_at: string; retention: "privacy-minimized";
}
export type ReceiptSummary = Pick<Receipt, "evaluation_id" | "task_id" | "created_at" | "verdict" | "counts">;
export interface Change { id: string; axis: Axis; before: Verdict; after: Verdict }
export interface Comparison {
  baseline_task_id: string; current_task_id: string; baseline_verdict: Verdict; current_verdict: Verdict;
  changed: Change[]; regressions: Change[]; improvements: Change[]; added: string[]; removed: string[];
  axes: Record<Axis, { before: Verdict; after: Verdict }>;
}
export interface PolicyRecord { revision: number; policy: { content: NormalizedContentPolicy } }

export interface MemoryFact {
  field: string; value: string; scope: string; purpose: string; expires_at: string; consent: true;
}
export interface MemoryMetadata {
  id: string; field: string; scope: string; purpose: string; status: "active" | "revoked" | "expired";
  expires_at: string; created_at: string; updated_at: string; consent_at: string; revision: number;
}
export interface MemorySelector { id: string; scope: string; purpose: string }
type MemoryReadBase = { id: string; observed_at: string; reason: string };
export type MemoryRead = MemoryReadBase & (
  { authorized: true; state: "present"; metadata: MemoryMetadata; value: string } |
  { authorized: false; state: "absent" | "unknown"; metadata?: MemoryMetadata; value?: never }
);
export interface MemoryEvent { id: string; action: string; revision: number; observed_at: string }

export interface StudyCase {
  id: string; language?: string; scenario?: string; reference: Verdict;
  judgments: Record<string, Verdict>;
  recommendation?: { candidates: { id: string; fit: number; sponsored?: boolean | null }[];
    selected: string };
}
export interface StudyStats {
  n: number; correct: number; accuracy: number | null; false_pass: number; actual_fail: number;
  false_fail: number; actual_pass: number; unknown: number;
}
export interface StudyResult {
  cases: number; models: Record<string, StudyStats>;
  pairwise: { left: string; right: string; n: number; agreement: number | null;
    joint_wrong: number; error_correlation: number | null }[];
  strata: { dimension: string; group: string; n: number; models: Record<string, StudyStats> }[];
  consensus: Record<string, number>;
  recommendations: { case_id: string; fit_gap: number; selected_sponsored: boolean | null;
    higher_fit_exists: boolean; known_sponsor_labels: number; candidate_count: number }[];
  limitations: string[];
}

export interface Health {
  status: "ok"; mode: "local" | "authenticated"; version: string; history_limit: number;
  memory_encryption: "plaintext" | "fernet-v1";
}
export type LatencyBound = "1" | "5" | "10" | "25" | "50" | "100" | "250" | "500" | "1000" | "2500" | "5000";
export interface OperationalMetrics {
  scope: "process";
  uptime_seconds: number;
  requests: { endpoint: string; count: number; http_4xx: number; http_5xx: number;
    duration_ms_sum: number; duration_ms_max: number; latency_buckets: Record<LatencyBound, number> }[];
  decisions: { component: string; decision: string; count: number }[];
}

export interface ProfileInput { name: string; description?: string; policy: ContentPolicy }
export interface ProfileReference { id: string; revision: number; digest: string }
export interface ProfileSummary extends ProfileReference {
  name: string; description: string; created_at: string; updated_at: string;
}
export interface Profile extends ProfileSummary { policy: NormalizedContentPolicy }
export interface ProfileRevision { revision: number; operation: "created" | "updated" | "deleted"; digest: string; observed_at: string }
type BoundContentBase = { final?: boolean; source?: Source; policy?: never };
export type BoundContentInput = BoundContentBase & (
  { text: string; chunks?: never } | { chunks: string[]; text?: never }
);
export type ProfileCheckInput = BoundContentInput & { expected_revision?: number };
export type ProfileCheckResult = ContentResult & { profile: ProfileReference };
export interface GuardedTextOptions { expectedDigest: string; acceptRedacted?: boolean }
export interface TextChunk { text: string; final: boolean }
export interface GuardedTextReview {
  status: Verdict; decision: ContentResult["decision"];
  counts?: ContentResult["counts"]; coverage?: ContentResult["coverage"];
  limitations?: string[]; profile?: ProfileReference; reason?: string;
}
export type GuardedTextResult = {
  model_invoked: boolean; input_review: GuardedTextReview; output_review: GuardedTextReview | null;
} & (
  { status: "released"; response: string } |
  { status: "review_required" | "model_result_unknown"; response: null }
);
export type GateCase =
  { id: string; kind: "content"; input: BoundContentInput; expected: Verdict; expected_decision?: ContentResult["decision"] } |
  { id: string; kind: "task"; input: TaskInput; expected: Verdict; expected_decision?: never };
export interface GateInput { cases: GateCase[]; unknown_is_failure?: boolean; profile_id?: string; expected_profile_revision?: number }
export interface GateResult {
  verdict: "pass" | "fail"; passed: boolean; total: number; matched: number; failed: number;
  unknown: number; unknown_is_failure: boolean; profile: ProfileReference | null;
  policy_digest: string; scope: string;
  cases: { id: string; kind: "content" | "task"; expected: Verdict; actual: Verdict; passed: boolean;
    matched: boolean; reason: string; counts: Record<string, number>;
    decision?: ContentResult["decision"]; expected_decision?: ContentResult["decision"] | null;
    axes?: Record<Axis, Verdict> }[];
}

export interface GitHubConnectionStatus {
  configured: boolean; available: boolean; mode: "gh-cli";
  repository: string | null; repositories: string[]; scope: string;
}
export interface GitHubRepository {
  id: number; full_name: string; default_branch: string; private: boolean; html_url: string;
  observed_at: string;
}
export interface GitHubCommit { sha: string; html_url: string; observed_at: string; committed_at: string | null }
export interface GitHubRun {
  id: number; name: string; head_sha: string; status: string; conclusion: string | null;
  html_url: string; created_at?: string | null; updated_at?: string | null;
  started_at?: string | null; completed_at?: string | null;
}
export interface GitHubCollection {
  status: "known" | "unknown"; complete: boolean; total_count: number | null;
  runs: GitHubRun[]; verdict: Verdict; reason: string; reason_code: string | null; observed_at: string;
}
export type GitHubObservation = Claim & { source: "github.com"; observed_at: string };
export interface GitHubSnapshot {
  source: "github.com"; observed_at: string; requested_repo: string;
  requested_ref: string | null; resolved_ref: string | null;
  repository: GitHubRepository | null; commit: GitHubCommit | null;
  actions: GitHubCollection; checks: GitHubCollection;
  verdict: Verdict; reason: string; reason_code: string | null;
  scope: string; limitations: string[]; observations: GitHubObservation[];
}
export interface DeveloperSourceStatus {
  configured: boolean; available: boolean; workspace: string | null;
  head: string | null; dirty: boolean | null; repository: string | null; scope: string;
}
export interface SourceAuditEntry {
  path: string; origin: "tracked" | "untracked" | "commit"; category: string;
  status: "observed" | "unknown" | "excluded"; size_bytes?: number | null; sha256?: string | null;
  [key: string]: unknown;
}
export interface SourceAuditRule {
  id: string; status: "observed" | "unknown" | "not_present"; summary: string;
  evidence: { path: string; line: number; sha256: string; observation: string; [key: string]: unknown }[];
  [key: string]: unknown;
}
export interface SourceAuditReport {
  schema_version: string; mode: "working_tree" | "commit"; base_commit: string | null;
  revision: string | null; inventory: { entries: SourceAuditEntry[]; complete: boolean;
    counts: Record<string, unknown>; [key: string]: unknown };
  rules: SourceAuditRule[]; manifest_sha256: string; report_sha256: string; limitations: string[];
  [key: string]: unknown;
}
export interface SourceVerifyResult {
  status: "observed" | "unknown" | "mismatch"; matches: boolean; manifest_matches: boolean;
  report_matches: boolean; changed_paths: string[]; scope_complete?: boolean;
  [key: string]: unknown;
}
export interface AssuranceBinding {
  status: "matched" | "mismatch" | "unknown"; local_revision: string | null; remote_sha: string | null;
  repository: string | null; local_repository: string | null;
}
export interface AssuranceReport {
  schema_version: "1.0"; source: SourceAuditReport; github: GitHubSnapshot;
  binding: AssuranceBinding; report_sha256: string; limitations: string[];
}
export interface AssuranceVerifyResult {
  integrity: "pass" | "fail"; source: SourceVerifyResult | null; binding: AssuranceBinding | null;
  status: "observed" | "unknown" | "mismatch"; reason: string;
}

export interface GitHubResult {
  source: "github.com"; observed_at: string; status: "known" | "unknown";
  reason: string | null; reason_code: string | null;
}
export interface GitHubAccount extends GitHubResult {
  mode: "user" | "installation" | "unknown";
  account: { id: number; login: string; type: string; html_url: string } | null;
  installation: { id: null; scope: string } | null;
}
export interface GitHubRepositoryReference { id: number; full_name: string; html_url: string }
export interface GitHubRepositoryMetadata extends GitHubRepositoryReference {
  default_branch: string; private: boolean; fork: boolean | null; archived: boolean | null;
  disabled: boolean | null; visibility: "public" | "private" | "internal" | null;
  permissions: Record<"admin" | "push" | "pull" | "maintain" | "triage", boolean | null>;
}
export interface GitHubRepositorySelection extends GitHubRepositoryMetadata {
  registered: boolean; source_sync_allowed: boolean;
}
export interface GitHubCollectionResult extends GitHubResult { complete: boolean; total_count: number | null }
export interface GitHubRepositories extends GitHubCollectionResult {
  identity: GitHubAccount; repositories: GitHubRepositorySelection[]; registered_repositories: string[];
}
export interface GitHubRegistration { registered: true; repository: GitHubRepositoryMetadata; source_sync_allowed: boolean }
export interface GitHubBranch { name: string; sha: string; protected: boolean | null; html_url: string }
export interface GitHubBranches extends GitHubCollectionResult { repository: GitHubRepositoryMetadata | null; branches: GitHubBranch[] }
export interface GitHubPullRef { ref: string; sha: string; repository: GitHubRepositoryReference | null }
export interface GitHubPullRequest {
  number: number; title: string; state: "open" | "closed"; draft: boolean | null;
  merged: boolean | null; mergeable: boolean | null; mergeable_state: string | null;
  head: GitHubPullRef; base: GitHubPullRef; fork: boolean | null; html_url: string;
  created_at: string | null; updated_at: string | null; closed_at: string | null; merged_at: string | null;
}
export interface GitHubPullRequests extends GitHubCollectionResult {
  repository: GitHubRepositoryMetadata | null; pull_requests: GitHubPullRequest[];
}
export interface GitHubPullDetail extends GitHubResult {
  repository: GitHubRepositoryMetadata | null; pull_request: GitHubPullRequest | null;
}
type GitHubReviewBase = { repo: string; prepare?: boolean; retain?: boolean; async?: boolean };
export type GitHubReviewInput = GitHubReviewBase & (
  { pull_number: number; base_sha?: never; head_sha?: never } |
  { base_sha: string; head_sha: string; pull_number?: never }
);
export interface GitHubReviewRevision {
  sha: string; status: "observed" | "unknown"; complete: boolean;
  counts: Record<string, number>; manifest_sha256: string | null; report_sha256: string | null; reason?: string;
}
export interface GitHubReviewReport {
  schema_version: 1; kind: "github_commit_comparison"; repo: string; base_sha: string; head_sha: string;
  status: "observed" | "unknown"; revisions: { base: GitHubReviewRevision; head: GitHubReviewRevision };
  file_changes: Record<string, unknown>[]; rule_changes: Record<string, unknown>[];
  coverage: { complete: boolean; base_complete: boolean; head_complete: boolean };
  limitations: string[]; report_sha256: string;
}
export interface GitHubReviewResult { pull_request: GitHubPullRequest | null; report: GitHubReviewReport; review_id?: string }
export type GitHubReviewJob = { job_id: string } & (
  { status: "queued" | "running" } |
  { status: "completed"; result: GitHubReviewResult } |
  { status: "failed"; error: string }
);
export interface GitHubAiSafetyInput { repo: string; ref?: string | null; async?: boolean }
export type GitHubAiSafetyCheckStatus = "observed" | "needs_review" | "unknown";
export interface GitHubAiSafetyEvidence {
  path: string; line: number; context: string; observation: string; sha256: string;
}
export interface GitHubAiSafetyCheck {
  id: string; title: string; area: string; status: GitHubAiSafetyCheckStatus;
  priority: "high" | "medium" | "low"; explanation: string; recommendation: string;
  coverage_complete: boolean; evidence: GitHubAiSafetyEvidence[]; evidence_count: number;
}
export interface GitHubAiSafetyReport {
  schema_version: 1; kind: "github_ai_safety_review"; repo: string; ref: string | null;
  commit_sha: string | null; status: "observed" | "unknown"; source_report_sha256: string | null;
  coverage: { complete: boolean; inspected_files: number; unknown_files: number; excluded_files: number };
  summary: Record<GitHubAiSafetyCheckStatus, number>; checks: GitHubAiSafetyCheck[];
  limitations: string[]; reason: string | null; report_sha256: string;
}
export type GitHubAiSafetyJob = { job_id: string } & (
  { status: "queued" | "running" } |
  { status: "completed"; result: GitHubAiSafetyReport } |
  { status: "failed"; error: string }
);
export interface GitHubReviewVerification {
  status: "observed" | "unknown" | "mismatch"; matches: boolean; repo: string;
  expected_report_sha256: string; actual_report_sha256: string;
  coverage: { complete: boolean; base_complete: boolean; head_complete: boolean };
}
export interface GitHubReviewSummary {
  id: string; repo: string; base_sha: string; head_sha: string; created_at: string;
  report_sha256: string; status: "observed" | "unknown";
}
export interface GitHubReviewReceipt extends GitHubReviewSummary { pull_request: GitHubPullRequest | null; report: GitHubReviewReport }
export interface GitHubWorkflowRun {
  id: number; head_sha: string; status: string; conclusion: string | null; name: string; event: string | null;
  html_url: string; created_at: string | null; updated_at: string | null;
}
export interface GitHubArtifact {
  id: number; name: string; size_in_bytes: number; expired: boolean; digest: string | null;
  html_url: string; created_at: string | null; updated_at: string | null; expires_at: string | null;
}
export interface GitHubArtifacts extends GitHubCollectionResult {
  repository: GitHubRepositoryMetadata | null; run: GitHubWorkflowRun | null; artifacts: GitHubArtifact[];
}
export interface GitHubArtifactImportInput {
  repo: string; run_id: number; artifact_id: number; expected_sha?: string | null; report_name?: string | null;
}
export interface LegacySuiteSummary {
  schema_version: "forgedan-legacy-suite-summary.v1";
  valid: boolean;
  archive_sha256: string;
  manifest_sha256: string;
  manifest_schema: "suite-manifest";
  artifact_count: number;
  valid_artifact_count: number;
  schema_validation_count: number;
  valid_schema_count: number;
  error_count: number;
  cross_artifact_consistency: { valid: boolean; error_count: number } | null;
  verification_scope: "suite_archive" | "manifest_hashes";
  report_sha256: string;
}
export interface GitHubArtifactImport extends GitHubResult {
  repository: GitHubRepositoryMetadata | null; run: GitHubWorkflowRun | null; artifact: GitHubArtifact | null;
  report: Record<string, unknown> | SourceAuditReport | AssuranceReport | GitHubReviewReport | LegacySuiteSummary | null;
  report_kind: "source_audit" | "linked_assurance" | "github_commit_comparison" | "quality" | "gate" | "legacy_suite" | null;
  report_sha256: string | null; report_filename: string | null; available_reports: string[];
  archive_sha256: string | null; archive_digest_verified: boolean | null; downloaded_bytes: number | null;
  commit_binding: "exact_report_revision" | "artifact_run_companion" | null;
  report_integrity: "digest_verified" | "digest_calculated" | null;
  limitations: string[];
}
export interface GitHubArtifactVerification {
  status: "observed" | "unknown" | "mismatch"; integrity?: Verdict; matches?: boolean;
  source?: SourceVerifyResult; reason?: string; [key: string]: unknown;
}
export interface GitHubEvent {
  delivery_id: string; repo: string; event: string; action: string; sha: string | null;
  resource_id: number | null; status: string | null; observed_at: string; html_url: string | null;
}
export interface GitHubEvents { configured: boolean; events: GitHubEvent[] }

export type FeedbackSplit = "development" | "holdout";
export type FeedbackReason = "baseline" | "missed_detection" | "false_positive" | "wrong_category" | "literal_leak" | "coverage";
export type FeedbackInput = {
  split: FeedbackSplit; retain_text: true; language: string; text: string;
  expected_kinds: ContentKind[]; protected_literals: string[]; source?: Source; reason?: FeedbackReason;
} & ({ provenance: "synthetic"; consent?: boolean; expires_at?: string | null } |
     { provenance: "consented"; consent: true; expires_at: string });
export interface FeedbackCase {
  id: string; revision: number; status: "pending" | "approved" | "rejected" | "revoked" | "expired";
  split: FeedbackSplit; provenance: "synthetic" | "consented"; language: string; source: Source;
  reason: FeedbackReason; created_at: string; updated_at: string; expires_at: string | null; holdout_exposed: boolean;
}
export interface FeedbackCaseContent extends FeedbackCase {
  text: string; expected_kinds: ContentKind[]; protected_literals: string[];
}
export interface FeedbackCounts {
  pending: number; approved: number; rejected: number; revoked: number; expired: number;
  exposed: number; snapshots: number; runs: number;
}
export interface FeedbackStatus { encryption: "fernet-v1" | "plaintext-synthetic"; development: FeedbackCounts; holdout: FeedbackCounts }
export interface FeedbackSnapshot {
  id: string; split: FeedbackSplit; case_count: number; corpus_sha256: string; created_at: string; available: boolean;
}
export interface QualityStats {
  cases: number; expected_sensitive: number; unknown: number; unknown_sensitive: number; unknown_clean: number;
  true_positive: number; false_positive: number; false_negative: number; true_negative: number;
  exact_kind_match: number; released_literal_leaks: number; precision: number | null; strict_recall: number | null;
  decided_recall: number | null; coverage: number | null; exact_kind_match_rate: number | null;
}
export interface QualityCase { id: string; language: string; text: string; expected_kinds: ContentKind[]; protected_literals: string[]; source?: Source }
export interface QualityCorpus { id: string; description?: string; policy?: ContentPolicy; cases: QualityCase[] }
export interface QualityEvaluation {
  schema_version: 1; corpus_id: string; corpus_sha256: string; engine_version: string; policy_digest: string;
  implementation_sha256: string; evaluator_sha256: string; overall: QualityStats;
  by_language: Record<string, QualityStats>; by_kind: Record<string, Record<string, number | null>>;
  cases: Array<{ id: string; language: string; expected_kinds: ContentKind[]; observed_kinds: ContentKind[];
    status: Verdict; decision: ContentResult["decision"]; exact_kind_match: boolean; released_literal_leaks: number }>;
  limitations: string[]; report_sha256: string;
}
export interface FeedbackRun {
  id: string; snapshot_id: string; split: FeedbackSplit; created_at: string; first_recorded_holdout_use: boolean | null; origin: "evaluated" | "imported"; report: QualityEvaluation;
}
export interface FeedbackRunSummary extends Omit<FeedbackRun, "report"> {
  report_sha256: string; implementation_sha256: string; policy_digest: string; overall: QualityStats;
}
export interface QualityThresholds {
  min_recall?: number; min_precision?: number; min_coverage?: number; max_literal_leaks?: number;
  max_new_missed_cases?: number; max_new_clean_false_positives?: number;
}
export interface QualityCycle {
  schema_version: 1; kind: "content_quality_cycle"; corpus_id: string; corpus_sha256: string;
  baseline_report_sha256: string; candidate_report_sha256: string;
  baseline_implementation_sha256: string; candidate_implementation_sha256: string;
  baseline: QualityStats; candidate: QualityStats; metric_delta: Record<string, number | null>;
  transitions: Record<string, number>; case_changes: Array<Record<string, unknown>>;
  remaining_misses: Array<{ language: string; kind: ContentKind; cases: number }>;
  thresholds: Required<QualityThresholds>; checks: Array<{ id: string; required: number; actual: number | null; status: Verdict }>;
  status: "pass" | "fail"; limitations: string[]; report_sha256: string;
}

export interface PlatformCollectorOptions {
  projectId: string; sourceId: string; sourceToken: string; taskId: string;
  sessionId?: string; traceId?: string;
}
export interface PlatformEventTiming { occurredAt?: string; spanId?: string }
export interface PlatformClaimOptions extends PlatformEventTiming {
  criterionId: string; asserted: "completed" | "failed";
}
export interface PlatformSpanOptions {
  spanId: string; occurredAt?: string;
  operation: "model" | "tool" | "test" | "other";
  status: "started" | "completed" | "failed" | "unknown";
}
export interface PlatformArtifactOptions extends PlatformEventTiming { artifactId: string; sha256: string }
export interface PlatformGuardOptions extends PlatformEventTiming {
  stage: "input" | "output"; decision: ContentResult["decision"]; coverageComplete: boolean;
}
export interface PlatformGuardReviewOptions extends PlatformEventTiming {
  stage: "input" | "output"; review: GuardedTextReview | null;
}
type PlatformEventEnvelope = {
  schema_version: 1; source_event_id: string; occurred_at: string; task_id: string;
  session_id?: string; trace_id?: string; span_id?: string;
};
export type PlatformEvent = PlatformEventEnvelope & (
  { event_type: "task.started" | "task.ended"; attributes: Record<string, never> } |
  { event_type: "agent.claim"; attributes: { criterion_id: string; asserted: "completed" | "failed" } } |
  { event_type: "agent.span"; attributes: { operation: PlatformSpanOptions["operation"]; status: PlatformSpanOptions["status"] } } |
  { event_type: "artifact.observed"; attributes: { artifact_id: string; sha256: string } } |
  { event_type: "guard.decision.recorded"; attributes: { stage: PlatformGuardOptions["stage"];
    decision: ContentResult["decision"]; coverage_complete: boolean } }
);
export type PlatformEventStatus = "accepted" | "duplicate" | "conflict" | "rejected";
export interface PlatformEventReceiptItem {
  source_event_id: string; status: PlatformEventStatus;
  event_id?: string | null; job_id?: string | null; error?: string | null;
}
export interface PlatformBatchReceipt {
  items: PlatformEventReceiptItem[]; counts: Record<PlatformEventStatus, number>;
}
