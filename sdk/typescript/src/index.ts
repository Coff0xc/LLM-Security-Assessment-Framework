import type {
  ArtifactResult, AssuranceReport, AssuranceVerifyResult, Comparison, ContentInput, ContentPolicy, ContentResult,
  DeveloperSourceStatus, GateInput, GateResult, GitHubConnectionStatus, GitHubSnapshot, Health,
  GitHubAccount, GitHubRepositories, GitHubRegistration, GitHubBranches, GitHubPullRequests,
  GitHubPullDetail, GitHubReviewInput, GitHubReviewResult, GitHubReviewJob, GitHubReviewReport,
  GitHubReviewVerification, GitHubReviewSummary, GitHubReviewReceipt, GitHubArtifacts,
  GitHubArtifactImportInput, GitHubArtifactImport, GitHubArtifactVerification, GitHubEvents,
  GitHubAiSafetyInput, GitHubAiSafetyJob, GitHubAiSafetyReport, GitHubAiSafetyCheckStatus,
  GuardedTextOptions, GuardedTextResult, GuardedTextReview, TextChunk, Source,
  PlatformCollectorOptions, PlatformEventTiming, PlatformClaimOptions, PlatformSpanOptions,
  PlatformArtifactOptions, PlatformGuardOptions, PlatformGuardReviewOptions, PlatformEvent,
  PlatformEventStatus, PlatformBatchReceipt,
  FeedbackCase, FeedbackCaseContent, FeedbackInput, FeedbackSplit, FeedbackStatus, FeedbackSnapshot,
  FeedbackRun, FeedbackRunSummary, QualityCorpus, QualityCycle, QualityEvaluation, QualityThresholds,
  MemoryEvent, MemoryFact, MemoryMetadata, MemoryRead, MemorySelector, OperationalMetrics, PolicyRecord,
  Profile, ProfileCheckInput, ProfileCheckResult, ProfileInput, ProfileRevision, ProfileSummary,
  Receipt, ReceiptSummary, SemanticModelPin, SourceAuditReport, SourceVerifyResult, StudyCase, StudyResult, TaskInput, TaskResult,
} from "./types.js";
export type * from "./types.js";

const MAX_BYTES = 28 * 1024 * 1024;
const MAX_CONTROL_BYTES = 4 * 1024 * 1024;
const MAX_ARTIFACT = 20 * 1024 * 1024;
const AXES = ["claim", "memory", "flow", "recovery", "budget", "policy", "coverage"] as const;
type JsonObject = Record<string, unknown>;
type Method = "GET" | "POST" | "PUT" | "DELETE";

export class ProtectionError extends Error {
  constructor(
    message: string,
    public readonly kind: "input" | "network" | "http" | "protocol",
    public readonly status?: number,
  ) {
    super(message);
    this.name = "ProtectionError";
  }
}

export interface ProtectionClientOptions {
  /** HTTP only for loopback. Browser clients must use the page's own origin. */
  origin?: string;
  /** A trusted workspace credential. Never embed this in a public site. */
  token?: string;
  timeoutMs?: number;
  /** Optional Fetch implementation for application integration or tests. */
  fetch?: typeof fetch;
}

function invalid(message: string): never { throw new ProtectionError(message, "input"); }
function protocol(message: string): never { throw new ProtectionError(message, "protocol"); }
function canonicalJson(value: unknown, ascii: boolean): string {
  if (typeof value === "string") {
    const encoded = JSON.stringify(value);
    return ascii ? encoded.replace(/[\u007f-\uffff]/g,
      char => "\\u" + char.charCodeAt(0).toString(16).padStart(4, "0")) : encoded;
  }
  if (value === null || typeof value === "boolean" || Number.isSafeInteger(value)) {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return "[" + value.map(item => canonicalJson(item, ascii)).join(",") + "]";
  if (obj(value)) {
    return "{" + Object.keys(value).sort().map(key =>
      canonicalJson(key, ascii) + ":" + canonicalJson(value[key], ascii)).join(",") + "}";
  }
  return protocol("Invalid report digest data");
}

async function canonicalDigest(value: unknown, ascii: boolean): Promise<string> {
  if (!globalThis.crypto?.subtle) protocol("SHA-256 verification is unavailable");
  const bytes = new TextEncoder().encode(canonicalJson(value, ascii));
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
}

function hash(value: unknown, exact: RegExp = /^[0-9a-f]{64}$/): value is string {
  return typeof value === "string" && exact.test(value);
}

function nonnegative(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function aiSafetyRef(ref: string | null | undefined): string | null | undefined {
  if (ref != null && (typeof ref !== "string" || !ref || ref.length > 200 ||
      ref !== ref.trim() || /[\u0000-\u001f]/.test(ref))) invalid("Provide a valid GitHub revision");
  return ref;
}

async function aiSafetyReport(value: JsonObject, repo: string, ref?: string | null): Promise<GitHubAiSafetyReport> {
  const { coverage, checks, summary } = value;
  const explicitSha = typeof ref === "string" && /^[0-9a-fA-F]{40}$/.test(ref);
  if (value.kind !== "github_ai_safety_review" || value.schema_version !== 1 ||
      typeof value.repo !== "string" || value.repo.toLowerCase() !== repo.toLowerCase() ||
      !(value.ref === null || typeof value.ref === "string") ||
      (ref != null && (explicitSha
        ? typeof value.ref !== "string" || value.ref.toLowerCase() !== ref.toLowerCase() ||
          (value.commit_sha !== null && value.commit_sha !== ref.toLowerCase())
        : value.ref !== ref)) ||
      (value.commit_sha !== null && !hash(value.commit_sha, /^[0-9a-f]{40}$/)) ||
      (value.source_report_sha256 !== null && !hash(value.source_report_sha256)) ||
      !["observed", "unknown"].includes(String(value.status)) ||
      (value.status === "observed" && (value.commit_sha === null || value.source_report_sha256 === null)) ||
      !hash(value.report_sha256) || !Array.isArray(value.limitations) ||
      !value.limitations.every(item => typeof item === "string") ||
      (value.reason !== null && typeof value.reason !== "string") ||
      !obj(coverage) || typeof coverage.complete !== "boolean" ||
      !["inspected_files", "unknown_files", "excluded_files"].every(key => nonnegative(coverage[key])) ||
      !Array.isArray(checks) || !obj(summary)) protocol("Invalid or mismatched GitHub AI safety report");

  const counts: Record<GitHubAiSafetyCheckStatus, number> = { observed: 0, needs_review: 0, unknown: 0 };
  const identifiers = new Set<string>();
  for (const check of checks) {
    if (!obj(check) || typeof check.id !== "string" || !check.id || identifiers.has(check.id) ||
        !["title", "area", "explanation", "recommendation"].every(key => typeof check[key] === "string" && check[key]) ||
        !["observed", "needs_review", "unknown"].includes(String(check.status)) ||
        !["high", "medium", "low"].includes(String(check.priority)) || typeof check.coverage_complete !== "boolean" ||
        !Array.isArray(check.evidence) || !nonnegative(check.evidence_count) ||
        check.evidence_count < check.evidence.length) protocol("Invalid GitHub AI safety check");
    for (const item of check.evidence) {
      if (!obj(item) || typeof item.path !== "string" || !item.path || typeof item.context !== "string" ||
          typeof item.observation !== "string" || !nonnegative(item.line) || item.line < 1 ||
          !hash(item.sha256)) protocol("Invalid GitHub AI safety evidence");
    }
    identifiers.add(check.id);
    counts[check.status as GitHubAiSafetyCheckStatus]++;
  }
  for (const status of Object.keys(counts) as GitHubAiSafetyCheckStatus[]) {
    if (!nonnegative(summary[status]) || summary[status] !== counts[status]) {
      protocol("Inconsistent GitHub AI safety summary");
    }
  }
  const { report_sha256, ...body } = value;
  if (await canonicalDigest(body, true) !== report_sha256) {
    protocol("GitHub AI safety report digest differs from its content");
  }
  return value as unknown as GitHubAiSafetyReport;
}

async function aiSafetyJob(value: JsonObject, repo: string, ref?: string | null): Promise<GitHubAiSafetyJob> {
  if (typeof value.job_id !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value.job_id) ||
      !["queued", "running", "completed", "failed"].includes(String(value.status))) {
    protocol("Invalid GitHub AI safety job");
  }
  if (value.status === "completed") {
    if (!obj(value.result)) protocol("Completed review job has no AI safety report");
    await aiSafetyReport(value.result, repo, ref);
  }
  if (value.status === "failed" && typeof value.error !== "string") protocol("Invalid review job failure");
  return value as unknown as GitHubAiSafetyJob;
}

function obj(value: unknown): value is JsonObject {
  return !!value && typeof value === "object" && !Array.isArray(value);
}
function verdict(value: unknown): boolean { return value === "pass" || value === "fail" || value === "unknown"; }
function semanticModelPin(value: unknown): value is SemanticModelPin {
  if (!obj(value) || Object.keys(value).length !== 2) return false;
  return ["model_sha256", "backend_sha256"].every(key => {
    const hash = value[key];
    return Object.hasOwn(value, key) && typeof hash === "string" && hash.length === 64 && /^[0-9a-f]{64}$/.test(hash);
  });
}
function validatePolicyPin(policy: ContentPolicy | undefined): SemanticModelPin | undefined {
  const pin = policy?.semantic_model;
  if (pin !== undefined && !semanticModelPin(pin)) invalid("Invalid semantic model fingerprints");
  return pin;
}
function validateResponsePin(value: unknown, expected?: SemanticModelPin): void {
  if ((value !== undefined || expected !== undefined) && !semanticModelPin(value)) protocol("Invalid semantic model coverage");
  if (expected && obj(value) &&
      (value.model_sha256 !== expected.model_sha256 || value.backend_sha256 !== expected.backend_sha256)) {
    protocol("Semantic model fingerprints differ from the requested policy");
  }
}
function uuid(value: string): string {
  if (typeof value !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value)) {
    invalid("Invalid identifier");
  }
  return value;
}
function revision(value: number, min = 1): number {
  if (!Number.isSafeInteger(value) || value < min || value > 1_000_000_000) invalid("Invalid revision");
  return value;
}
function feedbackSplit(value: FeedbackSplit): FeedbackSplit {
  if (value !== "development" && value !== "holdout") invalid("Select development or holdout");
  return value;
}
function feedbackInput(value: FeedbackInput): FeedbackInput {
  if (!obj(value) || value.retain_text !== true || !["synthetic", "consented"].includes(value.provenance) ||
      (value.provenance === "consented" && (value.consent !== true || typeof value.expires_at !== "string"))) {
    invalid("Explicitly authorize sample retention and consented expiry");
  }
  feedbackSplit(value.split);
  return value;
}
function repository(value: string): string {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\/[A-Za-z0-9_.-]{1,100}$/.test(value) ||
      value.split("/")[0].includes("--") || [".", ".."].includes(value.split("/")[1])) {
    invalid("Provide an explicit GitHub owner/repository");
  }
  return value;
}
function sourceRevision(value: string | null | undefined): string | null | undefined {
  if (value != null && (typeof value !== "string" || !/^(HEAD|[0-9a-f]{40})$/.test(value))) {
    invalid("Provide HEAD or an exact 40-character commit SHA");
  }
  return value;
}
function exactSha(value: string): string {
  if (typeof value !== "string" || !/^[0-9a-f]{40}$/.test(value)) invalid("Provide an exact 40-character commit SHA");
  return value;
}
function positiveId(value: number): number {
  if (!Number.isSafeInteger(value) || value < 1) invalid("Provide a positive safe-integer GitHub ID");
  return value;
}
function githubQuery(repo: string, values: Record<string, string> = {}): string {
  return new URLSearchParams({ repo: repository(repo), ...values }).toString();
}
function reviewInput(input: GitHubReviewInput): GitHubReviewInput {
  repository(input.repo);
  if (input.pull_number !== undefined) {
    positiveId(input.pull_number);
    if (input.base_sha !== undefined || input.head_sha !== undefined) invalid("Select a pull request or two exact commits");
  } else {
    exactSha(input.base_sha!);
    exactSha(input.head_sha!);
  }
  for (const flag of [input.prepare, input.retain, input.async]) {
    if (flag !== undefined && typeof flag !== "boolean") invalid("Invalid review option");
  }
  return input;
}
function reviewResult(value: JsonObject): GitHubReviewResult {
  if (!obj(value.report) || value.report.kind !== "github_commit_comparison" ||
      typeof value.report.repo !== "string" ||
      typeof value.report.base_sha !== "string" || !/^[0-9a-f]{40}$/.test(value.report.base_sha) ||
      typeof value.report.head_sha !== "string" || !/^[0-9a-f]{40}$/.test(value.report.head_sha) ||
      typeof value.report.report_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(value.report.report_sha256) ||
      !["observed", "unknown"].includes(String(value.report.status))) {
    protocol("Invalid GitHub review result");
  }
  if (value.pull_request !== null) {
    if (!obj(value.pull_request) || !obj(value.pull_request.base) || !obj(value.pull_request.head) ||
        value.pull_request.base.sha !== value.report.base_sha || value.pull_request.head.sha !== value.report.head_sha) {
      protocol("Pull request and review revisions differ");
    }
  }
  return value as unknown as GitHubReviewResult;
}
function reviewJob(value: JsonObject): GitHubReviewJob {
  if (typeof value.job_id !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value.job_id) ||
      !["queued", "running", "completed", "failed"].includes(String(value.status))) {
    protocol("Invalid GitHub review job");
  }
  if (value.status === "completed") {
    if (!obj(value.result)) protocol("Completed review job has no result");
    reviewResult(value.result);
  }
  if (value.status === "failed" && typeof value.error !== "string") protocol("Invalid review job failure");
  return value as unknown as GitHubReviewJob;
}
function githubSnapshot(value: JsonObject, repo: string, ref?: string | null): GitHubSnapshot {
  if (value.source !== "github.com" || !verdict(value.verdict) || !Array.isArray(value.observations) ||
      !obj(value.actions) || !obj(value.checks) || (value.repository !== null && !obj(value.repository)) ||
      (value.commit !== null && !obj(value.commit))) protocol("Invalid GitHub metadata snapshot");
  if (obj(value.repository) && (typeof value.repository.full_name !== "string" ||
      value.repository.full_name.toLowerCase() !== repo.toLowerCase())) protocol("Unexpected repository identity");
  if (obj(value.commit) && (typeof value.commit.sha !== "string" || !/^[0-9a-f]{40}$/.test(value.commit.sha) ||
      (ref && /^[0-9a-f]{40}$/i.test(ref) && value.commit.sha !== ref.toLowerCase()))) {
    protocol("Unexpected GitHub commit identity");
  }
  if (value.commit === null && (value.verdict !== "unknown" || value.observations.length)) {
    protocol("GitHub evidence lacks an exact commit");
  }
  return value as unknown as GitHubSnapshot;
}
function page(limit = 100, offset = 0, maximum = 1000): string {
  if (!Number.isInteger(limit) || limit < 1 || limit > maximum || !Number.isInteger(offset) || offset < 0 || offset > 10000) {
    invalid("Invalid pagination");
  }
  return new URLSearchParams({ limit: String(limit), offset: String(offset) }).toString();
}
function stringify(data: unknown, limit: number): string {
  try {
    const encoded = JSON.stringify(data, (_key, value) => {
      if (typeof value === "number" && !Number.isFinite(value)) throw new TypeError("Non-finite JSON number");
      return value;
    });
    if (encoded === undefined || new TextEncoder().encode(encoded).length > limit) {
      invalid("Request exceeds the supported limit");
    }
    return encoded;
  } catch (err) {
    if (err instanceof ProtectionError) throw err;
    return invalid("Request data is not valid JSON");
  }
}

async function jsonResponse(response: Response): Promise<unknown> {
  const declared = response.headers.get("content-length");
  if (declared && Number(declared) > MAX_BYTES) protocol("Response exceeds the supported limit");
  if (!response.body) protocol("Service response body is absent");
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let bytes = 0;
  let text = "";
  try {
    for (;;) {
      const part = await reader.read();
      if (part.done) break;
      bytes += part.value.byteLength;
      if (bytes > MAX_BYTES) protocol("Response exceeds the supported limit");
      text += decoder.decode(part.value, { stream: true });
    }
    text += decoder.decode();
    return JSON.parse(text);
  } catch (err) {
    if (err instanceof ProtectionError) throw err;
    return protocol("Service did not return valid JSON");
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}

function contentResult(value: JsonObject, expectedModel?: SemanticModelPin): ContentResult {
  const decisions = { allow: "pass", redact: "fail", block: "fail", hold: "unknown" } as const;
  const decision = value.decision as keyof typeof decisions;
  if (!Object.prototype.hasOwnProperty.call(decisions, decision) ||
      value.status !== decisions[decision] || !obj(value.coverage) ||
      !Array.isArray(value.findings) || !Array.isArray(value.limitations)) {
    protocol("Invalid content decision");
  }
  const coverage = value.coverage;
  if (coverage.kind === "hybrid_local_entity") {
    if (!semanticModelPin(coverage.semantic_model)) protocol("Hybrid content coverage lacks a valid semantic model pin");
  } else if (coverage.kind !== "deterministic_patterns" || coverage.semantic_model !== undefined) {
    protocol("Invalid content detection coverage");
  }
  validateResponsePin(coverage.semantic_model, expectedModel);
  if (decision === "allow" || decision === "redact") {
    if (typeof value.release_text !== "string" || value.redacted_text !== value.release_text ||
        value.coverage.complete !== true || value.coverage.final !== true) {
      protocol("Incomplete or invalid content release candidate");
    }
  } else if (value.release_text !== null || value.redacted_text !== null) {
    protocol("Service returned content despite blocking or holding it");
  }
  return value as unknown as ContentResult;
}

function taskResult<T>(value: JsonObject): T {
  if (!verdict(value.verdict) || !obj(value.axes) ||
      !AXES.every(axis => verdict((value.axes as JsonObject)[axis])) ||
      !Array.isArray(value.checks) || !obj(value.counts)) {
    protocol("Invalid task evaluation");
  }
  const counts: Record<string, number> = { pass: 0, fail: 0, unknown: 0 };
  const byAxis = new Map<string, string[]>();
  const ids = new Set<string>();
  for (const check of value.checks) {
    if (!obj(check) || typeof check.id !== "string" || ids.has(check.id) ||
        typeof check.axis !== "string" || !AXES.includes(check.axis as typeof AXES[number]) ||
        !verdict(check.status)) protocol("Invalid task check");
    ids.add(check.id);
    const status = String(check.status);
    counts[status]++;
    const statuses = byAxis.get(check.axis) ?? [];
    statuses.push(status);
    byAxis.set(check.axis, statuses);
  }
  const aggregate = (statuses: string[]) => statuses.includes("fail") ? "fail" :
    (!statuses.length || statuses.includes("unknown") ? "unknown" : "pass");
  if (!Object.keys(counts).every(status => counts[status] === (value.counts as JsonObject)[status]) ||
      !AXES.every(axis => aggregate(byAxis.get(axis) ?? []) === (value.axes as JsonObject)[axis]) ||
      value.verdict !== aggregate(Object.values(value.axes).map(String))) {
    protocol("Inconsistent task evaluation");
  }
  return value as T;
}

function memoryRead(value: JsonObject, selector: MemorySelector): MemoryRead {
  if (value.id !== selector.id || typeof value.reason !== "string" ||
      typeof value.observed_at !== "string") protocol("Invalid memory response");
  if (value.authorized === true) {
    if (value.state !== "present" || typeof value.value !== "string" || !obj(value.metadata) ||
        value.metadata.id !== selector.id || value.metadata.scope !== selector.scope ||
        value.metadata.purpose !== selector.purpose || value.metadata.status !== "active" ||
        typeof value.metadata.expires_at !== "string" ||
        !(Date.parse(value.metadata.expires_at) > Date.parse(value.observed_at))) {
      protocol("Invalid authorized memory response");
    }
  } else if (value.authorized !== false || !["absent", "unknown"].includes(String(value.state)) ||
      "value" in value) {
    protocol("Invalid denied memory response");
  }
  return value as unknown as MemoryRead;
}

function base64(bytes: Uint8Array): string {
  if (!(bytes instanceof Uint8Array) || bytes.byteLength > MAX_ARTIFACT) invalid("Artifact exceeds the supported limit");
  let result = "";
  const chunk = 24 * 1024; // multiple of 3, so only the last chunk is padded
  for (let i = 0; i < bytes.length; i += chunk) {
    result += btoa(String.fromCharCode(...bytes.subarray(i, i + chunk)));
  }
  return result;
}

const MAX_GUARDED_TEXT_CHARS = 100_000;
const MAX_GUARDED_CHUNKS = 1024;
type TextInspector = (text: string, source: Source) => Promise<ProfileCheckResult>;

function hold(reason: string): GuardedTextReview {
  return { status: "unknown", decision: "hold", reason };
}

function boundedText(value: unknown): value is string {
  return typeof value === "string" && value.length <= MAX_GUARDED_TEXT_CHARS * 2 &&
    Array.from(value).length <= MAX_GUARDED_TEXT_CHARS;
}

async function completeStream(stream: AsyncIterable<TextChunk> | Iterable<TextChunk>): Promise<string | null> {
  const chunks: string[] = [];
  let size = 0, final = false, previousLast = "";
  for await (const event of stream) {
    if (final || !obj(event) || typeof event.text !== "string" || typeof event.final !== "boolean" ||
        chunks.length === MAX_GUARDED_CHUNKS || event.text.length > MAX_GUARDED_TEXT_CHARS * 2) return null;
    if (event.text.length) {
      // Provider events may split a UTF-16 surrogate pair across two chunks.
      const joinedPair = /[\uD800-\uDBFF]/.test(previousLast) && /[\uDC00-\uDFFF]/.test(event.text[0]);
      size += Array.from(event.text).length - Number(joinedPair);
      previousLast = event.text.at(-1)!;
    }
    if (size > MAX_GUARDED_TEXT_CHARS) return null;
    chunks.push(event.text);
    final = event.final;
  }
  const output = chunks.join("");
  return final && boundedText(output) ? output : null;
}

/** Application-owned text calls protected before invocation and before delivery. */
export class GuardedTextExchange {
  constructor(private readonly inspector: TextInspector, private readonly acceptRedacted = false) {}

  private async check(text: unknown, source: Source): Promise<{
    review: GuardedTextReview; candidate: string | null;
  }> {
    if (!["user", "model", "external", "tool", "document"].includes(source)) {
      return { review: hold("Invalid content source"), candidate: null };
    }
    if (!boundedText(text)) return { review: hold("Invalid or oversized content"), candidate: null };
    try {
      const report = await this.inspector(text, source);
      const value = contentResult(report as unknown as JsonObject);
      if ((value.decision === "allow" || value.decision === "redact") &&
          (value.coverage.source !== source || value.input_chars !== Array.from(text).length ||
           (value.decision === "allow" && value.release_text !== text))) {
        protocol("Incomplete or inconsistent content review");
      }
      const review: GuardedTextReview = {
        status: value.status, decision: value.decision, counts: value.counts, coverage: value.coverage,
        limitations: value.limitations, profile: report.profile,
      };
      const candidate = value.decision === "allow" || (value.decision === "redact" && this.acceptRedacted === true)
        ? value.release_text : null;
      return { review, candidate };
    } catch {
      return { review: hold("Content review unavailable or inconsistent"), candidate: null };
    }
  }

  private async exchange(text: string, source: Source, invoke: (outbound: string) => Promise<string | null>):
    Promise<GuardedTextResult> {
    const before = await this.check(text, source);
    const summary = { input_review: before.review, model_invoked: false, output_review: null };
    if (before.candidate === null) return { ...summary, response: null, status: "review_required" };
    let output: string | null;
    try { output = await invoke(before.candidate); } catch { output = null; }
    if (output === null) {
      return { ...summary, model_invoked: true, output_review: hold("Model output did not complete normally"),
        response: null, status: "model_result_unknown" };
    }
    const after = await this.check(output, "model");
    const reviewed = { ...summary, model_invoked: true, output_review: after.review };
    return after.candidate === null ? { ...reviewed, response: null, status: "review_required" } :
      { ...reviewed, response: after.candidate, status: "released" };
  }

  run(text: string, model: (outbound: string) => string | Promise<string>,
    { source = "user" }: { source?: Source } = {}): Promise<GuardedTextResult> {
    return this.exchange(text, source, async outbound => {
      const output = await model(outbound);
      return boundedText(output) ? output : null;
    });
  }

  /** The host maps normal provider completion to one explicit final text event. */
  runStream(text: string, model: (outbound: string) =>
    Iterable<TextChunk> | AsyncIterable<TextChunk> | Promise<Iterable<TextChunk> | AsyncIterable<TextChunk>>,
    { source = "user" }: { source?: Source } = {}): Promise<GuardedTextResult> {
    return this.exchange(text, source, async outbound => completeStream(await model(outbound)));
  }
}

const PLATFORM_ID = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;
const PLATFORM_STATUS = ["accepted", "duplicate", "conflict", "rejected"] as const;
const PLATFORM_ATTRIBUTES = {
  "task.started": [], "task.ended": [],
  "agent.claim": ["criterion_id", "asserted"],
  "agent.span": ["operation", "status"],
  "artifact.observed": ["artifact_id", "sha256"],
  "guard.decision.recorded": ["stage", "decision", "coverage_complete"],
} as const;
const PLATFORM_ENVELOPE = new Set([
  "schema_version", "source_event_id", "event_type", "occurred_at",
  "task_id", "session_id", "trace_id", "span_id", "attributes",
]);

function platformId(value: unknown): string {
  if (typeof value !== "string" || value.trim() !== value || !PLATFORM_ID.test(value)) invalid("Provide a valid platform metadata identifier");
  return value;
}

function sourceCredential(value: unknown): string {
  if (typeof value !== "string" || value.trim() !== value || !/^[!-~]{32,512}$/.test(value)) invalid("Provide the authorized platform source token");
  return value;
}

function platformTimestamp(value?: unknown): string {
  if (value === undefined) return new Date().toISOString();
  if (typeof value !== "string" || !value || value.length > 48 ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})$/.test(value) ||
      !Number.isFinite(Date.parse(value))) invalid("Provide a timezone-qualified platform event timestamp");
  return value;
}

function platformEventType(value: unknown): asserts value is PlatformEvent["event_type"] {
  if (typeof value !== "string" || !Object.hasOwn(PLATFORM_ATTRIBUTES, value)) {
    invalid("Invalid or unsupported platform event type");
  }
}

function platformAttributes(eventType: PlatformEvent["event_type"], attrs: unknown): JsonObject {
  const keys: readonly string[] = PLATFORM_ATTRIBUTES[eventType];
  if (!obj(attrs) || Object.keys(attrs).length !== keys.length || !keys.every(key => Object.hasOwn(attrs, key))) {
    invalid("Invalid or unsupported platform event attributes");
  }
  switch (eventType) {
    case "agent.claim":
      platformId(attrs.criterion_id);
      if (attrs.asserted !== "completed" && attrs.asserted !== "failed") invalid("Invalid agent claim");
      break;
    case "agent.span":
      if (!["model", "tool", "test", "other"].includes(attrs.operation as string) ||
          !["started", "completed", "failed", "unknown"].includes(attrs.status as string)) {
        invalid("Invalid agent span attributes");
      }
      break;
    case "artifact.observed":
      platformId(attrs.artifact_id);
      if (!hash(attrs.sha256) || attrs.sha256.length !== 64) invalid("Provide an artifact SHA-256 digest");
      break;
    case "guard.decision.recorded":
      if (!["input", "output"].includes(attrs.stage as string) ||
          !["allow", "redact", "block", "hold"].includes(attrs.decision as string) ||
          typeof attrs.coverage_complete !== "boolean") invalid("Invalid guard decision attributes");
      break;
  }
  return Object.fromEntries(keys.map(key => [key, attrs[key]]));
}

type PlatformSubmit = (payload: { project_id: string; source_id: string; events: PlatformEvent[] },
  credential: string) => Promise<JsonObject>;

/** Explicit metadata collection from one authorized host source. */
export class PlatformEventCollector {
  private readonly projectId: string;
  private readonly sourceId: string;
  private readonly credential: string;
  private readonly taskId: string;
  private readonly sessionId?: string;
  private readonly traceId?: string;

  constructor(private readonly post: PlatformSubmit, options: PlatformCollectorOptions) {
    this.projectId = platformId(options.projectId);
    this.sourceId = platformId(options.sourceId);
    this.credential = sourceCredential(options.sourceToken);
    this.taskId = platformId(options.taskId);
    this.sessionId = options.sessionId === undefined ? undefined : platformId(options.sessionId);
    this.traceId = options.traceId === undefined ? undefined : platformId(options.traceId);
  }

  private build(eventId: string, eventType: PlatformEvent["event_type"], attrs: JsonObject,
    timing: PlatformEventTiming = {}): PlatformEvent {
    return this.validate({
      schema_version: 1, source_event_id: eventId, event_type: eventType,
      task_id: this.taskId, occurred_at: platformTimestamp(timing.occurredAt),
      attributes: attrs,
      ...(this.sessionId === undefined ? {} : { session_id: this.sessionId }),
      ...(this.traceId === undefined ? {} : { trace_id: this.traceId }),
      ...(timing.spanId === undefined ? {} : { span_id: timing.spanId }),
    });
  }

  private validate(event: unknown): PlatformEvent {
    if (!obj(event) || Object.keys(event).some(key => !PLATFORM_ENVELOPE.has(key)) ||
        (event.schema_version !== undefined && event.schema_version !== 1) ||
        event.task_id !== this.taskId || event.session_id !== this.sessionId ||
        event.trace_id !== this.traceId || event.occurred_at === undefined) invalid("Invalid platform event or collector context");
    const eventType = event.event_type;
    platformEventType(eventType);
    const span = event.span_id === undefined ? undefined : platformId(event.span_id);
    if ((span !== undefined && this.traceId === undefined) ||
        (eventType === "agent.span" && (span === undefined || this.traceId === undefined))) {
      invalid("A span requires explicit trace and span identifiers");
    }
    return {
      schema_version: 1,
      source_event_id: platformId(event.source_event_id),
      event_type: eventType,
      occurred_at: platformTimestamp(event.occurred_at),
      task_id: this.taskId,
      attributes: platformAttributes(eventType, event.attributes),
      ...(this.sessionId === undefined ? {} : { session_id: this.sessionId }),
      ...(this.traceId === undefined ? {} : { trace_id: this.traceId }),
      ...(span === undefined ? {} : { span_id: span }),
    } as PlatformEvent;
  }

  taskStarted(eventId: string, options: { occurredAt?: string } = {}): PlatformEvent {
    return this.build(eventId, "task.started", {}, options);
  }

  taskEnded(eventId: string, options: { occurredAt?: string } = {}): PlatformEvent {
    return this.build(eventId, "task.ended", {}, options);
  }

  /** Record an assertion without upgrading the declaration to observed evidence. */
  claim(eventId: string, options: PlatformClaimOptions): PlatformEvent {
    return this.build(eventId, "agent.claim", { criterion_id: options.criterionId, asserted: options.asserted }, options);
  }

  /** Supply only the host's actual execution step and status. */
  span(eventId: string, options: PlatformSpanOptions): PlatformEvent {
    return this.build(eventId, "agent.span", { operation: options.operation, status: options.status }, options);
  }

  /** Observe a caller-selected callback's local outcome; submission is always explicit. */
  async observeSpan<T>(events: PlatformEvent[], options: {
    startedEventId: string; outcomeEventId: string; spanId: string; operation: PlatformSpanOptions["operation"];
  }, callback: () => T | Promise<T>): Promise<T> {
    if (!Array.isArray(events) ||
        platformId(options.startedEventId) === platformId(options.outcomeEventId) ||
        typeof callback !== "function") invalid("Provide an event list and distinct stable event identifiers");
    events.push(this.span(options.startedEventId, {
      spanId: options.spanId, operation: options.operation, status: "started",
    }));
    let status: "completed" | "failed" = "failed";
    try {
      const value = await callback();
      status = "completed";
      return value;
    } finally {
      events.push(this.span(options.outcomeEventId, {
        spanId: options.spanId, operation: options.operation, status,
      }));
    }
  }

  /** The application calculates the digest; the collector never reads the artifact. */
  artifactObserved(eventId: string, options: PlatformArtifactOptions): PlatformEvent {
    return this.build(eventId, "artifact.observed", { artifact_id: options.artifactId, sha256: options.sha256 }, options);
  }

  guardDecision(eventId: string, options: PlatformGuardOptions): PlatformEvent {
    return this.build(eventId, "guard.decision.recorded", {
      stage: options.stage, decision: options.decision, coverage_complete: options.coverageComplete,
    }, options);
  }

  /** Copy only a guard's actual decision and coverage flag, never content. */
  guardReview(eventId: string, options: PlatformGuardReviewOptions): PlatformEvent {
    if (!obj(options.review)) invalid("Provide the actual guard review");
    return this.guardDecision(eventId, {
      stage: options.stage, decision: options.review.decision,
      coverageComplete: options.review.coverage?.complete === true,
      occurredAt: options.occurredAt, spanId: options.spanId,
    });
  }

  /** Explicit opt-in transmission. Applications retain the batch for a caller-controlled retry. */
  async submit(events: PlatformEvent[]): Promise<PlatformBatchReceipt> {
    if (!Array.isArray(events) || events.length < 1 || events.length > 100) {
      invalid("Provide between 1 and 100 platform events");
    }
    const prepared = events.map(event => this.validate(event));
    const value = await this.post({
      project_id: this.projectId, source_id: this.sourceId, events: prepared,
    }, this.credential);
    const { items, counts } = value;
    if (!Array.isArray(items) || items.length !== prepared.length || !obj(counts) ||
        Object.keys(counts).length !== PLATFORM_STATUS.length) protocol("Invalid platform event receipt");
    const actual = { accepted: 0, duplicate: 0, conflict: 0, rejected: 0 };
    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (!obj(item) || Object.keys(item).some(key => ![
        "source_event_id", "status", "event_id", "job_id", "error",
      ].includes(key)) || item.source_event_id !== prepared[i].source_event_id ||
          !PLATFORM_STATUS.includes(item.status as PlatformEventStatus) ||
          (item.error != null && typeof item.error !== "string") ||
          (typeof item.error === "string" && item.error.includes(this.credential))) {
        protocol("Invalid platform event receipt item");
      }
      for (const key of ["event_id", "job_id"]) {
        if (item[key] != null && (typeof item[key] !== "string" || !PLATFORM_ID.test(item[key]))) {
          protocol("Invalid platform event receipt identifier");
        }
      }
      actual[item.status as PlatformEventStatus]++;
    }
    if (!PLATFORM_STATUS.every(status => nonnegative(counts[status]) && counts[status] === actual[status])) {
      protocol("Inconsistent platform event receipt counts");
    }
    return { items, counts } as PlatformBatchReceipt;
  }
}

export class ProtectionClient {
  private readonly origin: string;
  private readonly token?: string;
  private readonly timeoutMs: number;
  private readonly browser: boolean;
  private readonly fetchFn: typeof fetch;

  constructor(options: ProtectionClientOptions = {}) {
    const location = typeof globalThis.location !== "undefined" ? globalThis.location : undefined;
    this.browser = !!location && /^https?:$/.test(location.protocol);
    let url: URL;
    try { url = new URL(options.origin ?? (this.browser ? location!.origin : "http://127.0.0.1:8765")); }
    catch { throw new ProtectionError("Provide a valid HTTP(S) service origin", "input"); }
    if (!["http:", "https:"].includes(url.protocol) || url.username || url.password ||
        url.pathname !== "/" || url.search || url.hash || url.port === "0") {
      invalid("Provide an HTTP(S) service origin without path or credentials");
    }
    const loopback = url.hostname === "localhost" || url.hostname === "[::1]" ||
      /^127(?:\.\d{1,3}){3}$/.test(url.hostname);
    if (url.protocol === "http:" && !loopback) invalid("Remote services require HTTPS");
    if (this.browser && url.origin !== location!.origin) invalid("Browser clients require the same service origin");
    if (options.token !== undefined && (typeof options.token !== "string" || !/^[!-~]{32,512}$/.test(options.token))) {
      invalid("Invalid token format");
    }
    if (!loopback && !options.token) invalid("Remote services require authentication");
    const timeout = options.timeoutMs ?? 30_000;
    if (!Number.isInteger(timeout) || timeout < 1 || timeout > 300_000) invalid("Invalid request timeout");
    this.origin = url.origin;
    this.token = options.token;
    this.timeoutMs = timeout;
    this.fetchFn = options.fetch ?? globalThis.fetch.bind(globalThis);
  }

  /** Construct a source-only collector for a remote HTTPS or local loopback service. */
  static connectEventCollector(options: PlatformCollectorOptions & {
    origin?: string; timeoutMs?: number; fetch?: typeof fetch;
  }): PlatformEventCollector {
    const credential = sourceCredential(options.sourceToken);
    // The temporary client is retained only by the collector's scoped submission method.
    const client = new ProtectionClient({
      origin: options.origin, token: credential, timeoutMs: options.timeoutMs, fetch: options.fetch,
    });
    return client.eventCollector(options);
  }

  /** No network operation occurs until the caller explicitly submits a batch. */
  eventCollector(options: PlatformCollectorOptions): PlatformEventCollector {
    return new PlatformEventCollector(async (payload, credential) => {
      return (await this.request("POST", "/api/v2/platform/events/batch", payload,
        undefined, undefined, 200, credential)).value;
    }, options);
  }

  private async request(method: Method, path: string, data?: unknown, csrf?: string, cookie?: string,
    expectedStatus = 200, sourceToken?: string): Promise<{
    value: JsonObject; headers: Headers;
  }> {
    const headers = new Headers({ Accept: "application/json" });
    if (sourceToken !== undefined) {
      if (method !== "POST" || path !== "/api/v2/platform/events/batch") invalid("Invalid scoped source request");
      headers.set("X-Forgedan-Source-Token", sourceCredential(sourceToken));
    } else {
      if (this.token && path !== "/api/v1/health") headers.set("Authorization", "Bearer " + this.token);
      if (csrf) headers.set("X-Forgedan-CSRF", csrf);
      if (cookie && !this.browser) headers.set("Cookie", cookie);
    }
    let body: string | undefined;
    if (data !== undefined) {
      body = stringify(data, path === "/api/v1/artifacts/inspect" ? MAX_BYTES : MAX_CONTROL_BYTES);
      headers.set("Content-Type", "application/json");
    }
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      const response = await this.fetchFn(this.origin + path, {
        method, headers, body, redirect: "error", cache: "no-store",
        credentials: sourceToken === undefined && this.browser ? "same-origin" : "omit", signal: controller.signal,
      });
      if (response.status !== expectedStatus) {
        // Do not interpolate backend error bodies or caller input into errors or logs.
        await response.body?.cancel().catch(() => undefined);
        throw new ProtectionError("FORGEDAN returned HTTP " + response.status, "http", response.status);
      }
      const value = await jsonResponse(response);
      if (!obj(value)) protocol("Service response must be a JSON object");
      return { value, headers: response.headers };
    } catch (err) {
      if (controller.signal.aborted) throw new ProtectionError("FORGEDAN request timed out", "network");
      if (err instanceof ProtectionError) throw err;
      throw new ProtectionError("FORGEDAN request failed", "network");
    } finally {
      clearTimeout(timer);
    }
  }

  private async get<T>(path: string): Promise<T> {
    return (await this.request("GET", path)).value as T;
  }

  private async mutate(method: Exclude<Method, "GET">, path: string, data?: unknown,
    expectedStatus = 200): Promise<JsonObject> {
    let csrf: string | undefined;
    let cookie: string | undefined;
    if (this.browser || !this.token) {
      // Obtain fresh consent-session state before each write. No automatic
      // replay of a write after transport failure or an uncertain result.
      const session = await this.request("GET", "/api/v1/session");
      if (typeof session.value.csrf_token !== "string" || !session.value.csrf_token) {
        protocol("Service session is missing a CSRF token");
      }
      csrf = session.value.csrf_token;
      if (!this.browser) {
        const values = typeof session.headers.getSetCookie === "function"
          ? session.headers.getSetCookie() : [session.headers.get("set-cookie") ?? ""];
        for (const entry of values) {
          const match = entry.match(/(?:^|,\s*)forgedan_session=([^;\s,]+)/);
          if (match) { cookie = "forgedan_session=" + match[1]; break; }
        }
        if (!cookie) protocol("Service session is missing its cookie");
      }
    }
    return (await this.request(method, path, data, csrf, cookie, expectedStatus)).value;
  }

  health(): Promise<Health> { return this.get<Health>("/api/v1/health"); }
  metrics(): Promise<OperationalMetrics> { return this.get<OperationalMetrics>("/api/v1/metrics"); }
  openapi(): Promise<JsonObject> { return this.get<JsonObject>("/api/v1/openapi.json"); }
  demo(): Promise<TaskInput> { return this.get<TaskInput>("/api/v1/demo"); }
  getPolicy(): Promise<PolicyRecord> { return this.get<PolicyRecord>("/api/v1/policy"); }
  async setPolicy(content: ContentPolicy, expectedRevision: number): Promise<PolicyRecord> {
    const model = validatePolicyPin(content);
    const value = await this.mutate("PUT", "/api/v1/policy", {
      policy: { content }, expected_revision: revision(expectedRevision, 0),
    });
    validateResponsePin(obj(value.policy) && obj(value.policy.content) ? value.policy.content.semantic_model : undefined, model);
    return value as unknown as PolicyRecord;
  }
  async inspect(input: ContentInput): Promise<ContentResult> {
    const model = validatePolicyPin(input.policy);
    const result = contentResult(await this.mutate("POST", "/api/v1/content/inspect", input), model);
    if ((input.final === false || (input.chunks && input.final !== true)) && result.decision !== "hold") {
      protocol("Incomplete input did not return a hold decision");
    }
    return result;
  }
  async inspectArtifact(name: string, bytes: Uint8Array): Promise<ArtifactResult> {
    const value = await this.mutate("POST", "/api/v1/artifacts/inspect", {
      name, data_base64: base64(bytes),
    });
    const decisions = { review: "fail", hold: "unknown", allow: "pass" } as const;
    if (!Object.prototype.hasOwnProperty.call(decisions, value.decision as string) ||
        value.status !== decisions[value.decision as keyof typeof decisions] || !obj(value.coverage) ||
        (value.decision === "allow" && value.coverage.complete !== true)) {
      protocol("Invalid artifact decision");
    }
    validateResponsePin(value.coverage.semantic_model);
    return value as unknown as ArtifactResult;
  }
  async evaluate(input: TaskInput, options: { retain?: boolean } = {}): Promise<TaskResult> {
    return taskResult<TaskResult>(await this.mutate("POST",
      "/api/v1/tasks/evaluate?retain=" + (options.retain === true ? "true" : "false"), input));
  }
  async evaluations(limit = 100, offset = 0): Promise<ReceiptSummary[]> {
    return (await this.get<{ evaluations: ReceiptSummary[] }>("/api/v1/evaluations?" + page(limit, offset))).evaluations;
  }
  async evaluation(id: string): Promise<Receipt> {
    return taskResult<Receipt>(await this.get<JsonObject>("/api/v1/evaluations/" + uuid(id)));
  }
  async deleteEvaluation(id: string): Promise<{ deleted: true }> {
    return await this.mutate("DELETE", "/api/v1/evaluations/" + uuid(id)) as { deleted: true };
  }
  async compare(baselineId: string, currentId: string): Promise<Comparison> {
    return await this.mutate("POST", "/api/v1/evaluations/compare", {
      baseline_id: uuid(baselineId), current_id: uuid(currentId),
    }) as unknown as Comparison;
  }
  async study(cases: StudyCase[]): Promise<StudyResult> {
    return await this.mutate("POST", "/api/v1/study/evaluate", { cases }) as unknown as StudyResult;
  }
  async memories(limit = 100, offset = 0): Promise<MemoryMetadata[]> {
    return (await this.get<{ memories: MemoryMetadata[] }>("/api/v1/memories?" + page(limit, offset, 100))).memories;
  }
  async memoryAudit(limit = 100, offset = 0): Promise<MemoryEvent[]> {
    return (await this.get<{ events: MemoryEvent[] }>("/api/v1/memories/audit?" + page(limit, offset, 100))).events;
  }
  async remember(fact: MemoryFact): Promise<MemoryMetadata> {
    return await this.mutate("POST", "/api/v1/memories", fact) as unknown as MemoryMetadata;
  }
  async readMemory(selector: MemorySelector): Promise<MemoryRead> {
    return memoryRead(await this.mutate("POST", "/api/v1/memories/retrieve", { ...selector, id: uuid(selector.id) }), selector);
  }
  async updateMemory(id: string, fact: MemoryFact, expectedRevision: number): Promise<MemoryMetadata> {
    return await this.mutate("PUT", "/api/v1/memories/" + uuid(id), {
      ...fact, expected_revision: revision(expectedRevision),
    }) as unknown as MemoryMetadata;
  }
  async revokeMemory(id: string, expectedRevision: number): Promise<MemoryMetadata> {
    return await this.mutate("POST", "/api/v1/memories/" + uuid(id) + "/revoke", {
      expected_revision: revision(expectedRevision),
    }) as unknown as MemoryMetadata;
  }
  async deleteMemory(id: string, expectedRevision: number): Promise<{ id: string; deleted: true }> {
    return await this.mutate("DELETE", "/api/v1/memories/" + uuid(id) +
      "?revision=" + revision(expectedRevision)) as { id: string; deleted: true };
  }
  async profiles(): Promise<ProfileSummary[]> {
    return (await this.get<{ profiles: ProfileSummary[] }>("/api/v1/profiles")).profiles;
  }
  profile(id: string): Promise<Profile> { return this.get<Profile>("/api/v1/profiles/" + uuid(id)); }
  async createProfile(input: ProfileInput): Promise<Profile> {
    const model = validatePolicyPin(input.policy);
    const value = await this.mutate("POST", "/api/v1/profiles", input);
    validateResponsePin(obj(value.policy) ? value.policy.semantic_model : undefined, model);
    return value as unknown as Profile;
  }
  async updateProfile(id: string, input: ProfileInput, expectedRevision: number): Promise<Profile> {
    const model = validatePolicyPin(input.policy);
    const value = await this.mutate("PUT", "/api/v1/profiles/" + uuid(id), {
      ...input, expected_revision: revision(expectedRevision),
    });
    validateResponsePin(obj(value.policy) ? value.policy.semantic_model : undefined, model);
    return value as unknown as Profile;
  }
  async deleteProfile(id: string, expectedRevision: number): Promise<{ id: string; deleted: true }> {
    return await this.mutate("DELETE", "/api/v1/profiles/" + uuid(id) +
      "?revision=" + revision(expectedRevision)) as { id: string; deleted: true };
  }
  async profileRevisions(id: string): Promise<ProfileRevision[]> {
    return (await this.get<{ revisions: ProfileRevision[] }>("/api/v1/profiles/" + uuid(id) + "/revisions")).revisions;
  }
  async checkProfile(id: string, input: ProfileCheckInput): Promise<ProfileCheckResult> {
    const value = await this.mutate("POST", "/api/v1/profiles/" + uuid(id) + "/check", input);
    if (!obj(value.profile) || value.profile.id !== id ||
        typeof value.profile.digest !== "string" || !/^[0-9a-f]{64}$/.test(value.profile.digest) ||
        !Number.isInteger(value.profile.revision) ||
        (input.expected_revision !== undefined && value.profile.revision !== input.expected_revision)) {
      protocol("Invalid profile receipt");
    }
    const result = contentResult(value) as ProfileCheckResult;
    if ((input.final === false || (input.chunks && input.final !== true)) && result.decision !== "hold") {
      protocol("Incomplete input did not return a hold decision");
    }
    return result;
  }
  /** Use a reviewed profile for every automatic input and output decision. */
  guardedTextExchange(id: string, expectedRevision: number, options: GuardedTextOptions): GuardedTextExchange {
    uuid(id); revision(expectedRevision);
    if (!options || typeof options.expectedDigest !== "string" || !/^[0-9a-f]{64}$/.test(options.expectedDigest)) {
      invalid("A reviewed profile digest is required");
    }
    const expectedDigest = options.expectedDigest;
    return new GuardedTextExchange(async (text, source) => {
      const profile = await this.profile(id);
      if (!obj(profile) || profile.id !== id || profile.revision !== expectedRevision ||
          profile.digest !== expectedDigest || !obj(profile.policy) ||
          await canonicalDigest(profile.policy, false) !== expectedDigest) {
        protocol("Configured profile revision or digest changed");
      }
      const model = validatePolicyPin(profile.policy);
      const result = await this.checkProfile(id, { text, source, expected_revision: expectedRevision });
      if (result.profile.digest !== expectedDigest ||
          result.coverage.kind !== (model ? "hybrid_local_entity" : "deterministic_patterns")) {
        protocol("Service did not evaluate the configured profile");
      }
      validateResponsePin(result.coverage.semantic_model, model);
      return result;
    }, options.acceptRedacted === true);
  }
  async gate(input: GateInput): Promise<GateResult> {
    const value = await this.mutate("POST", "/api/v1/gates/evaluate", input);
    if (!["pass", "fail"].includes(String(value.verdict)) || value.passed !== (value.verdict === "pass") ||
        !Array.isArray(value.cases) || value.total !== value.cases.length ||
        value.total !== input.cases.length || value.unknown_is_failure !== (input.unknown_is_failure ?? true) ||
        typeof value.policy_digest !== "string" || !/^[0-9a-f]{64}$/.test(value.policy_digest)) {
      protocol("Invalid release gate result");
    }
    if (input.profile_id) {
      if (!obj(value.profile) || value.profile.id !== input.profile_id || value.profile.digest !== value.policy_digest ||
          (input.expected_profile_revision !== undefined && value.profile.revision !== input.expected_profile_revision)) {
        protocol("Invalid release gate profile");
      }
    } else if (value.profile !== null) protocol("Unexpected release gate profile");
    let matched = 0, failed = 0, unknown = 0;
    for (let i = 0; i < input.cases.length; i++) {
      const expected = input.cases[i], actual = value.cases[i];
      if (!obj(actual) || actual.id !== expected.id || actual.kind !== expected.kind ||
          actual.expected !== expected.expected || !verdict(actual.actual)) {
        protocol("Invalid release gate case");
      }
      const matches = actual.actual === expected.expected &&
        (expected.kind !== "content" || expected.expected_decision === undefined ||
         expected.expected_decision === actual.decision);
      const accepted = matches && !(value.unknown_is_failure && actual.actual === "unknown");
      if (actual.matched !== matches || actual.passed !== accepted) protocol("Inconsistent release gate case");
      matched += Number(matches);
      failed += Number(!accepted);
      unknown += Number(actual.actual === "unknown");
    }
    if (value.matched !== matched || value.failed !== failed || value.unknown !== unknown ||
        value.passed !== (failed === 0)) protocol("Inconsistent release gate totals");
    return value as unknown as GateResult;
  }
  githubStatus(): Promise<GitHubConnectionStatus> {
    return this.get<GitHubConnectionStatus>("/api/v1/github/status");
  }
  async inspectGitHub(repo: string, ref?: string | null): Promise<GitHubSnapshot> {
    return githubSnapshot(await this.mutate("POST", "/api/v1/github/inspect", {
      repo: repository(repo), ...(ref === undefined ? {} : { ref }),
    }), repo, ref);
  }
  sourceStatus(): Promise<DeveloperSourceStatus> {
    return this.get<DeveloperSourceStatus>("/api/v1/source/status");
  }
  async auditSource(commit?: string | null): Promise<SourceAuditReport> {
    // An omitted or null revision requests the configured working tree.
    return await this.mutate("POST", "/api/v1/source/audit", {
      ...(commit === undefined ? {} : { revision: sourceRevision(commit) }),
    }) as unknown as SourceAuditReport;
  }
  async verifySource(report: SourceAuditReport): Promise<SourceVerifyResult> {
    return await this.mutate("POST", "/api/v1/source/verify", { report }) as unknown as SourceVerifyResult;
  }
  async collectAssurance(repo: string, commit: string = "HEAD"): Promise<AssuranceReport> {
    const value = await this.mutate("POST", "/api/v1/assurance/collect", {
      repo: repository(repo), revision: sourceRevision(commit),
    });
    if (!obj(value.source) || value.source.mode !== "commit" ||
        typeof value.source.revision !== "string" || !/^[0-9a-f]{40}$/.test(value.source.revision) ||
        (commit !== "HEAD" && value.source.revision !== commit) ||
        !obj(value.github) || !obj(value.binding) ||
        typeof value.report_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(value.report_sha256)) {
      protocol("Invalid linked assurance report");
    }
    githubSnapshot(value.github, repo, value.source.revision);
    return value as unknown as AssuranceReport;
  }
  async verifyAssurance(report: AssuranceReport): Promise<AssuranceVerifyResult> {
    return await this.mutate("POST", "/api/v1/assurance/verify", { report }) as unknown as AssuranceVerifyResult;
  }
  githubAccount(): Promise<GitHubAccount> { return this.get<GitHubAccount>("/api/v1/github/account"); }
  githubRepositories(): Promise<GitHubRepositories> { return this.get<GitHubRepositories>("/api/v1/github/repositories"); }
  async registerGitHubRepository(repo: string): Promise<GitHubRegistration> {
    return await this.mutate("POST", "/api/v1/github/repositories", { repo: repository(repo) }) as unknown as GitHubRegistration;
  }
  async disconnectGitHubRepository(repo: string): Promise<{ repo: string; registered: false }> {
    return await this.mutate("DELETE", "/api/v1/github/repositories/" + repository(repo)) as { repo: string; registered: false };
  }
  githubBranches(repo: string): Promise<GitHubBranches> {
    return this.get<GitHubBranches>("/api/v1/github/branches?" + githubQuery(repo));
  }
  githubPulls(repo: string, state: "open" | "closed" | "all" = "open"): Promise<GitHubPullRequests> {
    if (!["open", "closed", "all"].includes(state)) invalid("Invalid pull request state");
    return this.get<GitHubPullRequests>("/api/v1/github/pulls?" + githubQuery(repo, { state }));
  }
  githubPull(repo: string, number: number): Promise<GitHubPullDetail> {
    return this.get<GitHubPullDetail>("/api/v1/github/pull?" + githubQuery(repo, { number: String(positiveId(number)) }));
  }
  async reviewGitHub(input: GitHubReviewInput & { async: true }): Promise<GitHubReviewJob>;
  async reviewGitHub(input: GitHubReviewInput & { async?: false }): Promise<GitHubReviewResult>;
  async reviewGitHub(input: GitHubReviewInput): Promise<GitHubReviewResult | GitHubReviewJob>;
  async reviewGitHub(input: GitHubReviewInput): Promise<GitHubReviewResult | GitHubReviewJob> {
    const value = await this.mutate("POST", "/api/v1/github/review", reviewInput(input), input.async ? 202 : 200);
    if (input.async) return reviewJob(value);
    const result = reviewResult(value);
    if (result.report.repo.toLowerCase() !== input.repo.toLowerCase() ||
        (input.pull_number !== undefined && result.pull_request?.number !== input.pull_number) ||
        (input.base_sha !== undefined && (result.report.base_sha !== input.base_sha || result.report.head_sha !== input.head_sha))) {
      protocol("GitHub review does not match the selected repository or revisions");
    }
    return result;
  }
  async reviewGitHubAiSafety(input: GitHubAiSafetyInput & { async: true }): Promise<GitHubAiSafetyJob>;
  async reviewGitHubAiSafety(input: GitHubAiSafetyInput & { async?: false }): Promise<GitHubAiSafetyReport>;
  async reviewGitHubAiSafety(input: GitHubAiSafetyInput): Promise<GitHubAiSafetyReport | GitHubAiSafetyJob>;
  async reviewGitHubAiSafety(input: GitHubAiSafetyInput): Promise<GitHubAiSafetyReport | GitHubAiSafetyJob> {
    const repo = repository(input.repo), ref = aiSafetyRef(input.ref);
    if (input.async !== undefined && typeof input.async !== "boolean") invalid("Invalid review option");
    const value = await this.mutate("POST", "/api/v1/github/ai-safety-review", {
      repo, ...(ref == null ? {} : { ref }), async: input.async === true,
    }, input.async === true ? 202 : 200);
    if (input.async === true) {
      const job = await aiSafetyJob(value, repo, ref);
      if (job.status !== "queued") protocol("Invalid initial GitHub AI safety job");
      return job;
    }
    return aiSafetyReport(value, repo, ref);
  }
  async githubAiSafetyJob(id: string, repo: string, ref?: string | null): Promise<GitHubAiSafetyJob> {
    const selected = repository(repo), requested = aiSafetyRef(ref);
    const job = await aiSafetyJob(await this.get<JsonObject>("/api/v1/github/jobs/" + uuid(id)),
      selected, requested);
    if (job.job_id !== id) protocol("Unexpected GitHub AI safety job identity");
    return job;
  }
  async githubReviewJob(id: string): Promise<GitHubReviewJob> {
    const job = reviewJob(await this.get<JsonObject>("/api/v1/github/jobs/" + uuid(id)));
    if (job.job_id !== id) protocol("Unexpected GitHub review job identity");
    return job;
  }
  async waitGitHubReview(id: string, options: { timeoutMs?: number; pollIntervalMs?: number; signal?: AbortSignal } = {}):
    Promise<GitHubReviewJob> {
    return this.waitGitHubJob(id, () => this.githubReviewJob(id), options);
  }
  async waitGitHubAiSafety(id: string, repo: string, options: {
    ref?: string | null; timeoutMs?: number; pollIntervalMs?: number; signal?: AbortSignal;
  } = {}): Promise<GitHubAiSafetyJob> {
    repository(repo); aiSafetyRef(options.ref);
    return this.waitGitHubJob(id, () => this.githubAiSafetyJob(id, repo, options.ref), options);
  }
  private async waitGitHubJob<T extends GitHubReviewJob | GitHubAiSafetyJob>(
    id: string, poll: () => Promise<T>,
    options: { timeoutMs?: number; pollIntervalMs?: number; signal?: AbortSignal },
  ): Promise<T> {
    uuid(id);
    const timeout = options.timeoutMs ?? 120_000;
    const interval = options.pollIntervalMs ?? 1000;
    if (!Number.isInteger(timeout) || timeout < 100 || timeout > 600_000 ||
        !Number.isInteger(interval) || interval < 100 || interval > 30_000) invalid("Invalid review polling options");
    const deadline = Date.now() + timeout;
    for (;;) {
      if (options.signal?.aborted) throw new ProtectionError("Review polling cancelled; the job may still run", "network");
      if (Date.now() >= deadline) throw new ProtectionError("Review polling timed out; the job may still run", "network");
      const job = await poll();
      if (job.status === "completed" || job.status === "failed") return job;
      const wait = Math.min(interval, Math.max(0, deadline - Date.now()));
      await new Promise<void>((resolve, reject) => {
        const signal = options.signal;
        const onAbort = () => {
          clearTimeout(timer);
          signal?.removeEventListener("abort", onAbort);
          reject(new ProtectionError("Review polling cancelled; the job may still run", "network"));
        };
        const timer = setTimeout(() => {
          signal?.removeEventListener("abort", onAbort);
          resolve();
        }, wait);
        signal?.addEventListener("abort", onAbort, { once: true });
        if (signal?.aborted) onAbort();
      });
    }
  }
  async verifyGitHubReview(report: GitHubReviewReport): Promise<GitHubReviewVerification> {
    return await this.mutate("POST", "/api/v1/github/review/verify", { report }) as unknown as GitHubReviewVerification;
  }
  async githubReviews(limit = 100, offset = 0): Promise<GitHubReviewSummary[]> {
    return (await this.get<{ reviews: GitHubReviewSummary[] }>("/api/v1/github/reviews?" + page(limit, offset, 100))).reviews;
  }
  githubReview(id: string): Promise<GitHubReviewReceipt> {
    return this.get<GitHubReviewReceipt>("/api/v1/github/reviews/" + uuid(id));
  }
  async deleteGitHubReview(id: string): Promise<{ id: string; deleted: true }> {
    return await this.mutate("DELETE", "/api/v1/github/reviews/" + uuid(id)) as { id: string; deleted: true };
  }
  githubArtifacts(repo: string, runId: number): Promise<GitHubArtifacts> {
    return this.get<GitHubArtifacts>("/api/v1/github/artifacts?" + githubQuery(repo, { run_id: String(positiveId(runId)) }));
  }
  async importGitHubArtifact(input: GitHubArtifactImportInput): Promise<GitHubArtifactImport> {
    repository(input.repo); positiveId(input.run_id); positiveId(input.artifact_id);
    if (input.expected_sha != null) exactSha(input.expected_sha);
    const value = await this.mutate("POST", "/api/v1/github/artifact/import", input);
    if (!["known", "unknown"].includes(String(value.status)) ||
        (value.status === "known" && (!obj(value.report) || !obj(value.run) || !obj(value.artifact) ||
          !obj(value.repository) || typeof value.repository.full_name !== "string" ||
          value.repository.full_name.toLowerCase() !== input.repo.toLowerCase() ||
          typeof value.run.head_sha !== "string" || !/^[0-9a-f]{40}$/.test(value.run.head_sha) ||
          value.run.id !== input.run_id || value.artifact.id !== input.artifact_id ||
          typeof value.report_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(value.report_sha256) ||
          (input.expected_sha != null && value.run.head_sha !== input.expected_sha))) ||
        (value.status === "unknown" && value.report !== null)) protocol("Invalid GitHub artifact import result");
    return value as unknown as GitHubArtifactImport;
  }
  async verifyGitHubArtifact(repo: string, report: NonNullable<GitHubArtifactImport["report"]>,
    options: { prepare?: boolean } = {}): Promise<GitHubArtifactVerification> {
    return await this.mutate("POST", "/api/v1/github/artifact/verify", {
      repo: repository(repo), report, prepare: options.prepare ?? false,
    }) as unknown as GitHubArtifactVerification;
  }
  githubEvents(options: { repo?: string; limit?: number; offset?: number } = {}): Promise<GitHubEvents> {
    const query = new URLSearchParams(page(options.limit ?? 100, options.offset ?? 0, 100));
    if (options.repo !== undefined) query.set("repo", repository(options.repo));
    return this.get<GitHubEvents>("/api/v1/github/events?" + query);
  }
  feedbackStatus(): Promise<FeedbackStatus> {
    return this.get<FeedbackStatus>("/api/v1/feedback/status");
  }
  async feedbackCases(split: FeedbackSplit = "development", limit = 100, offset = 0): Promise<FeedbackCase[]> {
    const query = new URLSearchParams(page(limit, offset, 100)); query.set("split", feedbackSplit(split));
    return (await this.get<{ cases: FeedbackCase[] }>("/api/v1/feedback/cases?" + query)).cases;
  }
  async submitFeedback(input: FeedbackInput): Promise<FeedbackCase> {
    return await this.mutate("POST", "/api/v1/feedback/cases", feedbackInput(input)) as unknown as FeedbackCase;
  }
  async submitFeedbackBatch(cases: FeedbackInput[]): Promise<FeedbackCase[]> {
    if (!Array.isArray(cases) || !cases.length || cases.length > 100) invalid("Provide 1–100 labeled samples");
    const result = await this.mutate("POST", "/api/v1/feedback/cases/batch", { cases: cases.map(feedbackInput) });
    if (!Array.isArray(result.cases)) protocol("Invalid feedback batch response");
    return result.cases as FeedbackCase[];
  }
  feedbackCase(id: string): Promise<FeedbackCase> {
    return this.get<FeedbackCase>("/api/v1/feedback/cases/" + uuid(id));
  }
  async revealFeedback(id: string, options: { includeText: true }): Promise<FeedbackCaseContent> {
    if (options?.includeText !== true) invalid("Explicitly authorize revealing sample text");
    return await this.mutate("POST", "/api/v1/feedback/cases/" + uuid(id) + "/reveal", { include_text: true }) as unknown as FeedbackCaseContent;
  }
  async reviseFeedback(id: string, expectedRevision: number, input: FeedbackInput): Promise<FeedbackCase> {
    return await this.mutate("PUT", "/api/v1/feedback/cases/" + uuid(id), {
      ...feedbackInput(input), expected_revision: revision(expectedRevision),
    }) as unknown as FeedbackCase;
  }
  async reviewFeedback(id: string, expectedRevision: number, decision: "approve" | "reject"): Promise<FeedbackCase> {
    if (!["approve", "reject"].includes(decision)) invalid("Select approve or reject");
    return await this.mutate("POST", "/api/v1/feedback/cases/" + uuid(id) + "/review", {
      expected_revision: revision(expectedRevision), decision,
    }) as unknown as FeedbackCase;
  }
  async revokeFeedback(id: string, expectedRevision: number): Promise<FeedbackCase> {
    return await this.mutate("POST", "/api/v1/feedback/cases/" + uuid(id) + "/revoke", {
      expected_revision: revision(expectedRevision),
    }) as unknown as FeedbackCase;
  }
  async feedbackSnapshots(split: FeedbackSplit = "development", limit = 100, offset = 0): Promise<FeedbackSnapshot[]> {
    const query = new URLSearchParams(page(limit, offset, 100)); query.set("split", feedbackSplit(split));
    return (await this.get<{ snapshots: FeedbackSnapshot[] }>("/api/v1/feedback/snapshots?" + query)).snapshots;
  }
  async freezeFeedback(split: FeedbackSplit, options: { policy?: ContentPolicy; caseIds?: string[] } = {}): Promise<FeedbackSnapshot> {
    validatePolicyPin(options.policy);
    return await this.mutate("POST", "/api/v1/feedback/snapshots", {
      split: feedbackSplit(split), policy: options.policy, case_ids: options.caseIds?.map(uuid),
    }) as unknown as FeedbackSnapshot;
  }
  feedbackSnapshot(id: string): Promise<FeedbackSnapshot> {
    return this.get<FeedbackSnapshot>("/api/v1/feedback/snapshots/" + uuid(id));
  }
  async exportFeedback(id: string, options: { includeText: true }): Promise<QualityCorpus> {
    if (options?.includeText !== true) invalid("Explicitly authorize exporting sample text");
    return await this.mutate("POST", "/api/v1/feedback/snapshots/" + uuid(id) + "/export", { include_text: true }) as unknown as QualityCorpus;
  }
  async evaluateFeedback(id: string): Promise<FeedbackRun> {
    return await this.mutate("POST", "/api/v1/feedback/snapshots/" + uuid(id) + "/evaluate", {}) as unknown as FeedbackRun;
  }
  async importFeedbackRun(id: string, report: QualityEvaluation): Promise<FeedbackRun> {
    return await this.mutate("POST", "/api/v1/feedback/snapshots/" + uuid(id) + "/import-run", { report }) as unknown as FeedbackRun;
  }
  async feedbackRuns(id: string, limit = 100, offset = 0): Promise<FeedbackRunSummary[]> {
    return (await this.get<{ runs: FeedbackRunSummary[] }>("/api/v1/feedback/snapshots/" + uuid(id) + "/runs?" + page(limit, offset, 100))).runs;
  }
  feedbackRun(snapshot: string, run: string): Promise<FeedbackRun> {
    return this.get<FeedbackRun>("/api/v1/feedback/snapshots/" + uuid(snapshot) + "/runs/" + uuid(run));
  }
  async compareFeedback(snapshot: string, baseline: string, candidate: string, thresholds?: QualityThresholds): Promise<QualityCycle> {
    return await this.mutate("POST", "/api/v1/feedback/snapshots/" + uuid(snapshot) + "/compare", {
      baseline_id: uuid(baseline), candidate_id: uuid(candidate), thresholds,
    }) as unknown as QualityCycle;
  }
  async compareQuality(baseline: QualityEvaluation, candidate: QualityEvaluation, thresholds?: QualityThresholds): Promise<QualityCycle> {
    return await this.mutate("POST", "/api/v1/quality/compare", { baseline, candidate, thresholds }) as unknown as QualityCycle;
  }
}
