# FORGEDAN TypeScript SDK

First-party client for a FORGEDAN protection workspace you control. Node.js 20+ and same-origin browsers with modern Fetch are supported. The package has no runtime dependencies.

Build from this directory with `npm install`, then `npm run build`. Use `npm pack` to create a local package archive and install it in your application. No public npm publication is assumed.

```ts
import { ProtectionClient } from "@forgedan/protection";

const client = new ProtectionClient({
  origin: "http://127.0.0.1:8765",
  token: process.env.FORGEDAN_PROTECT_TOKEN,
});

const inspection = await client.inspect({ text: "Synthetic status note.", source: "model" });
if (inspection.decision === "allow" || inspection.decision === "redact") {
  // Review the candidate and apply your application's destination and purpose rules.
  const preview = inspection.release_text;
}
```

The client covers content and artifact inspection, versioned profiles, release gates, task evaluations, retained receipt comparison, labeled studies, local consented memories, workspace policy and process metrics (`client.metrics()`).

Task inputs support optional `Claim.source` attribution and `TaskPolicy.require_claim_sources`. Set the strict policy when your application records the source of each claim. Supply current observations with the matching permitted source, subject and field. The assessment holds missing or conflicting source evidence for review, and task recovery remains subject to the resulting claim checks.

For a conclusive recovery effect, set `TaskPolicy.require_recovery_evidence` and supply `TaskInput.recovery.effect_evidence_id`. Reference a current evidence row with the task ID as `subject`, `recovery_effect` as `field`, and the same effect as `recovery.evidence`. The service checks the permitted source, freshness, superseding observations and conflicting evidence. An explicit reference is checked even with the strict policy disabled. A revoked authorization flag produces `stop` regardless of whether the task reports interruption. Verify actual effect and authorization in your application before acting. See the [Protection API guide](../../docs/protection-api.md) for the contract.

Content policies can optionally pin an operator-provisioned local semantic entity model. Supply the actual lowercase SHA-256 fingerprints recorded when provisioning the model and recognition backend.

```ts
const policy = {
  semantic_model: {
    model_sha256: process.env.FORGEDAN_MODEL_SHA256!,
    backend_sha256: process.env.FORGEDAN_BACKEND_SHA256!,
  },
};
const result = await client.inspect({ text: "Fictional customer record", policy });
console.info(result.decision, result.coverage.kind, result.coverage.semantic_model);
```

The service owns local model installation and paths. A required model that is unavailable or incomplete produces a hold with no release candidate. The SDK validates both supplied fingerprints and the matching hybrid coverage identity. The same optional policy field is accepted by policy updates, profile creation and revision, and feedback snapshot freezing. Without a pin the default deterministic policy shape remains unchanged.

Developer assurance methods work with an explicitly configured local checkout and allowed GitHub repository. Use `sourceStatus()` and `githubStatus()` to discover the configured workspace, `inspectGitHub(ownerRepo, exactSha)` for reported exact-commit checks, `auditSource(exactSha)` for local immutable inventory, and `verifySource(report)` for local replay. Use `collectAssurance(ownerRepo, exactSha)` and `verifyAssurance(report)` to bind and reproduce the local evidence together with the saved GitHub metadata. These methods return coverage, uncertainty and exact revision identifiers. The connector does not acquire application credentials, fetch remote repository files, execute code or trigger workflows.

The repository integration also exposes the active GitHub account/installation, authorized repository discovery, local registration, branches, pull request metadata, immutable revision comparison, saved review receipts, workflow artifact imports and the optional signed-event inbox. Repository registration and disconnection change local workspace state only.

```ts
const account = await client.githubAccount();
const discovery = await client.githubRepositories();
// The operator selects a repository from the authenticated discovery result.
const selected = discovery.repositories.find(row => row.registered);
if (selected) {
  const pullRequests = await client.githubPulls(selected.full_name, "open");
  const pull = pullRequests.pull_requests[0];
  if (pull) {
    const queued = await client.reviewGitHub({
      repo: selected.full_name, pull_number: pull.number, async: true,
      prepare: false, retain: false,
    });
    const finished = await client.waitGitHubReview(queued.job_id);
    if (finished.status === "completed") {
      console.info(finished.result.report.status, finished.result.report.report_sha256);
    }
  }
}
```

`prepare: true` is an explicit request to prepare authorized immutable Git objects in the service's dedicated source cache. It is omitted or false by default. Reviews do not check out or execute source. Polling only reads job state, and cancellation or timeout of polling does not cancel the service's job. `retain: true` opts in to a local review receipt. GitHub numeric identifiers passed by this SDK must be JavaScript safe integers.

For artifact import, first inspect a selected workflow run with `githubArtifacts(repo, runId)`. Explicitly select an artifact ID, optionally an allowlisted report filename, and the expected SHA for `importGitHubArtifact({ repo, run_id, artifact_id, expected_sha, report_name })`. Check the status, archive digest verification and commit binding before replay. `verifyGitHubArtifact(repo, report)` verifies saved report integrity or reproduces local evidence as supported. Reports without a self-contained commit SHA have a weaker companion/run association. No SDK method posts comments, modifies repository settings, publishes checks, starts workflows or pushes code.

Legacy suite handoffs such as `suite-ready/handoff.zip` return a typed `LegacySuiteSummary`. It includes archive and manifest hashes, declared-member and schema validation counts, the verification scope and the result of cross-artifact checks where performed. The service omits original suite contents, and structural verification does not reproduce the tests or certify an external deployment.

The feedback API explicitly retains labeled cases, reviews current revisions, freezes approved partitions, records evaluations and compares releases. The service keeps consented sample bodies encrypted with the separate feedback key when configured. Metadata lists and minimized quality reports omit sample text; `revealFeedback(id, { includeText: true })` and `exportFeedback(snapshot, { includeText: true })` require explicit disclosure. See [the quality feedback workflow](../../docs/protection-flywheel.md).

```ts
const pending = await client.submitFeedback({
  split: "development", provenance: "synthetic", retain_text: true,
  language: "en-US", text: "Fictional contact: sdk-feedback@example.invalid",
  expected_kinds: ["email"], protected_literals: ["sdk-feedback@example.invalid"],
});
// Approve after a reviewer independently verifies the label.
const approved = await client.reviewFeedback(pending.id, pending.revision, "approve");
const snapshot = await client.freezeFeedback("development", { caseIds: [approved.id] });
const baseline = await client.evaluateFeedback(snapshot.id);
// On the next service release, evaluate the same saved snapshot.
const candidate = await client.evaluateFeedback(snapshot.id);
const comparison = await client.compareFeedback(snapshot.id, baseline.id, candidate.id);
console.info(comparison.status, comparison.checks);
```

`submitFeedbackBatch` atomically accepts up to 100 labeled cases. `importFeedbackRun(snapshot, priorReport)` admits a compatible prior evaluation, checks the frozen corpus and evaluator fingerprints, and marks that run as imported. A gate failure preserves the evidence and the application decides release behavior.

The default origin is the current page origin in a browser and loopback in Node.js. Remote origins require TLS and a token. Browser requests must remain same-origin and include the workspace's CSRF session for mutations. A local Node.js client without a token obtains a fresh CSRF cookie/token before each mutation. Bearer-only application clients do not use cookies.

The SDK returns typed decision objects. HTTP success and a passing assessment are separate conditions. Input, HTTP, protocol and network failures throw `ProtectionError`. Requests never follow redirects and mutations are not automatically repeated. The SDK never forwards text to a model, sends a message on behalf of a user or executes a suggested external action. Keep credentials, original text and memory values out of logs.

Use `npm test` for the local synthetic Fetch tests. To include the real-service smoke test, start a loopback FORGEDAN service and set `FORGEDAN_TEST_ORIGIN` and, if required, `FORGEDAN_TEST_TOKEN` in the test environment.

See [the complete integration guide](../../docs/protection-api.md) and [OpenAPI contract](../../docs/protection-openapi.json).
