# FORGEDAN Protection API v1 · workbench 1.5

This guide is for developers integrating a workspace they operate into an AI chat application, a local tool or an internal service. The HTTP API accepts explicit task evidence, evaluates content and files, manages local consented memory, checks labeled release fixtures, and links registered GitHub repositories to reproducible source reviews and Actions evidence. Your application remains responsible for authenticating its end users, collecting trustworthy observations and enforcing the decisions.

The quality feedback API supports explicit sample retention, reviewer decisions, frozen datasets, retained evaluations and cross-version comparisons. Read [the feedback workflow](protection-flywheel.md) for the review lifecycle, separate encryption key, exposure semantics and release thresholds.

The versioned [OpenAPI 3.1 document](protection-openapi.json) describes every request, response and endpoint, including schemas for task policy, evidence, memory and release gates. The running service also exposes the contract at `GET /api/v1/openapi.json`.

For an operator-oriented repository assessment, use the [repository AI safety review](protection-repository-risk.md). To apply fixed content policy to actual application-owned model calls, follow the [automatic protection integration guide](automatic-protection.md).

## Start a development workspace

From the repository root, with supported Python installed:

```sh
python -m pip install ".[protect]"
forgedan-protect serve --database ./development-receipts.sqlite3
```

The default listener is `http://127.0.0.1:8765`. Its browser workbench and API share the same origin. The startup command uses a production WSGI server, so the local integration does not depend on Flask's development server.

For a token-authenticated workspace, generate and set a random bearer credential in the service environment. The token must contain 32–512 visible ASCII characters. Keep it in environment variables or a secret manager. The following PowerShell example creates a new token for this development session and starts the service.

```powershell
$env:FORGEDAN_PROTECT_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(48))"
forgedan-protect serve --database ./development-receipts.sqlite3
```

For a temporary test workspace, use fictional or otherwise authorized data. The bundled demo is synthetic.

## Authentication and browser sessions

| Client | Authentication and session |
|---|---|
| Local workbench or local integration with no token configured | Loopback access only. Obtain `GET /api/v1/session`, retain its `forgedan_session` cookie, and include its `csrf_token` in `X-Forgedan-CSRF` for each mutation. |
| Non-browser application with a configured token | Add `Authorization: Bearer <token>` to API requests. A bearer-only application request does not need a CSRF cookie. |
| Browser application using a configured token | Same-origin calls need the bearer credential and the CSRF session for mutations. Preserve the browser-managed cookie; do not place server credentials in public web assets or persistent browser storage. |
| Health monitor | `GET /api/v1/health` reports service status without a bearer credential. Local-only deployments still restrict the network peer to loopback. |

A mutation is a POST, PUT or DELETE request. Cross-origin requests are rejected. After a process restart, old CSRF sessions become invalid. Obtain a fresh session before a new authorized mutation. If the transport outcome for a mutation is uncertain, establish the current workspace state before attempting it again.

The bearer credential grants access to the entire configured workspace. Deploy separate instances and storage per independent trust domain. Application-specific authorization and tenant separation belong at the surrounding application boundary.

The optional GitHub webhook inbox is a separate inbound trust boundary. It requires the operator's configured independent HMAC secret, a registered repository and GitHub's signed delivery headers. The webhook route keeps the service's network and host restrictions. All workbench event-list and review endpoints retain normal workspace authentication.

## TypeScript integration

The first-party package lives at [sdk/typescript](../sdk/typescript). It uses modern Fetch with Node.js 20+ or same-origin browser environments, includes TypeScript declarations, and has no runtime dependencies.

Build and install locally from your application directory:

```sh
cd /path/to/FORGEDAN/sdk/typescript
npm install
npm run build
npm pack
cd /path/to/your-app
npm install /path/to/FORGEDAN/sdk/typescript/forgedan-protection-1.2.0.tgz
```

```ts
import { ProtectionClient, ProtectionError } from "@forgedan/protection";

const protection = new ProtectionClient({
  origin: "http://127.0.0.1:8765",
  token: process.env.FORGEDAN_PROTECT_TOKEN,
});

const health = await protection.health();
if (health.status !== "ok") throw new Error("Protection service unavailable");

const screening = await protection.inspect({
  text: "Support prefers a short status update.",
  source: "user",
});

if (screening.decision === "hold" || screening.decision === "block") {
  // Present the local review reason and withhold the input.
  console.info("Input needs review");
} else {
  // The result is a candidate under the configured pattern checks.
  // Apply the application's approval, destination and purpose checks here.
  const localPreview = screening.release_text;
  console.info("A local preview is available", localPreview !== null);
}
```

Avoid logging original inputs, memory values, bearer credentials or redacted content previews. The SDK reports failures using `ProtectionError.kind` and, when available, `ProtectionError.status`, without embedding the request body or server error body. It uses a configurable timeout, rejects remote plain HTTP and redirects, and makes no model or tool calls.

## Decision semantics

An HTTP 200 indicates successful handling. Always inspect the returned domain status.

| Value | Interpretation |
|---|---|
| `pass` | Supplied observations satisfy the evaluated condition, or configured inspection found no signal within its supported coverage. |
| `fail` | An observed condition conflicts with evidence or policy, or a configured content signal was found. |
| `unknown` | Evidence, input completeness or inspection coverage is insufficient. |

Text inspection returns a separate release decision. An `allow` or `redact` result can provide a `release_text` candidate. For `block` or `hold`, the service returns no release text. A redacted candidate can have `status: "fail"` because the supplied input originally contained a detected signal. Apply any remaining context, recipient, consent and task rules before an authorized release.

An optional content policy property, `semantic_model`, contains the verified `model_sha256` and `backend_sha256` values from the offline model provisioning command. The server resolves model assets exclusively through its operator-configured `FORGEDAN_PROTECT_SEMANTIC_MODEL_DIR`. Requests contain pins and never a model path. When the property is present, `coverage.kind` is `hybrid_local_entity` and `coverage.semantic_model` identifies the requested pins. Failure to complete the required semantic stage produces `hold`, even when the deterministic detector did not identify a finding. Artifact coverage echoes the configured pin; incomplete artifact coverage requires delivery review. Profile checks, release gates and feedback snapshots use the exact stored policy. See [local semantic deployment](protection-semantic.md).

Artifact inspection returns `allow`, `review` or `hold`. It leaves original bytes untouched. A task evaluation also provides the status of each of seven axes. Its recovery decision is advisory and does not repeat or execute the external task.

Task assessments include a `memory-restricted:coverage` check when the policy has revoked, expired or session-inapplicable memory rules. Declare relevant stores in `policy.coverage.stores` and supply a current observation for every restricted field and scope in each store. The existing check details expose `expected`, `observed` and `missing_count`. Incomplete evidence produces an unknown memory result, while fresh observations of unauthorized presence produce a failure.

For streamed text submit the accumulated chunks, with `final: false` until complete. Interim responses hold release. The completed call evaluates the accumulated input as a unit, including cross-chunk patterns.

```ts
const chunks = ["A synthetic ", "status message."];
const pending = await protection.inspect({ chunks: [chunks[0]], final: false, source: "model" });
const complete = await protection.inspect({ chunks, final: true, source: "model" });
// Buffer output on the caller side until the applicable approval and release checks succeed.
```

## Versioned application profiles

The workspace's default content policy is managed at `/api/v1/policy`. For repeatable integrations create a named profile and pin its current revision. This avoids supplying a different content policy in every request.

```ts
const profile = await protection.createProfile({
  name: "support-draft",
  description: "Pattern inspection for support drafts",
  policy: { mode: "redact", blocked_kinds: ["secret"], custom_terms: [] },
});

const checked = await protection.checkProfile(profile.id, {
  text: "A synthetic case has been queued.",
  source: "model",
  expected_revision: profile.revision,
});
console.info(checked.status, checked.profile.revision, checked.profile.digest);
```

The returned SHA-256 digest identifies the normalized content policy applied to that request. Use the expected revision when invoking a profile to detect concurrent changes. Profile mutation also checks the expected revision. HTTP 409 requires re-reading current state and making a fresh decision. Profile revision events preserve metadata and the digest, while the service stores only the current profile body. Profile events are bounded to 5,000 and the workspace holds up to 100 active profiles.

## Task evidence, history and comparison

```ts
const sample = await protection.demo();
const assessment = await protection.evaluate(sample, { retain: false });

for (const check of assessment.checks) {
  console.info(check.axis, check.status);
}
```

Populate the task with your own observed facts. Set an explicit task ID, purpose and time. Declare permitted routes (field, recipient and purpose), permitted memory scopes and source identifiers. Provide current observations from the systems you control, including relevant claim subject, field, value, origin and time. Supply evidence coverage expectations, the current resource budget and any reported recovery state. User-facing strings and timestamps are caller-supplied observations. Use independent application state and receipts to establish their accuracy.

Set the optional `claims[].source` to identify the source to which a claim is attributed. The assessment requires eligible current evidence from the same allowed source, subject and field. Conflicting eligible evidence still requires reconciliation. To require attribution for every passing claim, set `policy.require_claim_sources` to `true`. Existing tasks may omit both fields. Current contradictions produce failure, and an unresolved claim axis requires resolution before recovery. The Python client accepts these fields in the task dictionary; the TypeScript SDK exposes the optional fields in `Claim` and `TaskPolicy`.

For a reported conclusive recovery effect, set `policy.require_recovery_evidence` to `true` and supply `recovery.effect_evidence_id` with the ID of a row in `evidence`. The row must use the current task ID as `subject`, `recovery_effect` as `field`, and the same effect as `recovery.evidence` (`confirmed_present` or `confirmed_absent`). Its source must appear in `policy.allowed_sources`, it must satisfy `max_evidence_age_seconds` at `as_of`, and a newer observation from that source supersedes it.

The policy defaults to false. Any explicit reference is checked, regardless of that policy. A definite contradiction in current effect observations produces a recovery failure. Missing, superseded, conflicting or inconclusive observations require review. Revoked authorization produces `stop` and a failed recovery check even when `recovery.state` is `none`. The `recovery:decision` check exposes eligible evidence IDs, counts of supporting, contradicting and inconclusive observations, and evidence-reference eligibility when the binding check applies. The Python SDK accepts the optional fields in its task dictionary, and the TypeScript SDK exposes them in `TaskPolicy` and `TaskInput.recovery`. The caller verifies the underlying observations, timestamps and authorization before acting on the assessment.

The server's HTTP endpoint retains an evaluation by default. The Python and TypeScript clients default to `retain: false`. Opt in only when you need comparison or history. A retained receipt records aliased task/check identifiers, axis/status/count information and timestamps. Detailed evidence, original content and claim values are excluded. Comparison requires two retained receipts from the same task identifier. Pseudonyms are workspace-specific, and the alias key is stored with the receipt database.

```ts
const baseline = await protection.evaluate(sample, { retain: true });
const current = await protection.evaluate(sample, { retain: true });
const diff = await protection.compare(baseline.evaluation_id!, current.evaluation_id!);
```

## Local consented memory

The vault is part of the controlled workspace. Create a value only when the user has explicitly agreed to its purpose, scope and time window.

```ts
const expires = new Date(Date.now() + 3600_000).toISOString();
const memory = await protection.remember({
  field: "preferred_language",
  value: "English",
  scope: "support-demo",
  purpose: "draft-reply",
  expires_at: expires,
  consent: true,
});
const read = await protection.readMemory({
  id: memory.id, scope: memory.scope, purpose: memory.purpose,
});
if (read.authorized) {
  // Use read.value only within the agreed scope and purpose.
}
await protection.revokeMemory(memory.id, memory.revision);
```

List results contain metadata only. A retrieval is authorized only if it matches the active stored scope and purpose and the consent remains valid at the point of release. The vault checks expiry again after reading and opening the stored value and before returning it. If consent has expired, the same transaction clears the live value and records expiry and denial audit events. A denied read may return HTTP 200 with `authorized: false` and no value. On expiry, the next operation clears the live value, records effective status and advances the revision. Revocation and deletion check the expected revision. Audit events record IDs, action, revision and time. Scope and purpose are declared by the trusted application, so establish the caller's own permission before querying the vault.

The vault supports up to 1,000 entries, values up to 16,384 characters, and up to 10,000 audit events. Consent expiry must be in the future and at most ten years away. The local database stores descriptive metadata and authorized values. For deployment where authorized values may be sensitive, provision a Fernet key in `FORGEDAN_PROTECT_MEMORY_KEY` before creating the vault. The health endpoint reports `memory_encryption` as `plaintext` or `fernet-v1`. Keep the key separately from database backups. An existing vault can be migrated or rotated by stopping the service and using the `memory-encrypt` command with `FORGEDAN_PROTECT_MEMORY_NEW_KEY`, plus the existing key in `FORGEDAN_PROTECT_MEMORY_KEY` when rotating. Consult `forgedan-protect memory-encrypt --help` for the exact database argument.

Revocation, deletion and expiry apply to the local vault's live state. The operator must manage operating-system access, old unencrypted backups, SQLite sidecar files, retained export copies and any external system that previously received the value.

## CI release gates

Prepare a set of reviewed expected outcomes. A content fixture with an expected block may pass the gate when that outcome is correctly observed. Unknown outcomes fail the gate by default. Gate results include only fixture IDs, counts, actual and expected statuses, and the policy digest. They do not retain or transmit fixture input to a model.

```ts
const result = await protection.gate({
  profile_id: profile.id,
  expected_profile_revision: profile.revision,
  cases: [
    { id: "ordinary-note", kind: "content", input: { text: "Status update." },
      expected: "pass", expected_decision: "allow" },
    { id: "incomplete-stream", kind: "content", input: { chunks: ["partial"] },
      expected: "unknown", expected_decision: "hold" },
  ],
  unknown_is_failure: false, // explicit allowance for this expected incomplete-stream fixture
});
if (!result.passed) {
  process.exitCode = 1;
}
```

Keep production release gates strict unless a reviewed test explicitly expects an unknown outcome. Pin the profile revision to detect concurrent policy changes. Compare actual outcomes with independently prepared labels. The separate study endpoint computes descriptive accuracy, agreement, error dependence, language/scenario strata and recommendation statistics from human-labeled records.

## Link a developer workspace and GitHub

The GitHub connector uses the operator's authenticated GitHub CLI to discover accessible repositories and verify the identity of explicitly selected registrations. Configure an optional local Git checkout for working-tree audits. A local checkout is not required for immutable review of an authorized repository. Manage GitHub authentication and any private-repository Git credential helper separately from FORGEDAN.

```sh
forgedan-protect serve --source-root /path/to/your/checkout --github-repo your-owner/your-repository
```

The local checkout must be explicitly configured at service startup. Repository metadata review is limited to registered or startup-configured repositories, which can also include the checkout's GitHub origin. Source preparation requires verified permission. Request full commit SHAs for immutable comparisons.

### Discover, register and review a pull request

The Python and TypeScript clients expose the same operator-driven workflow. In this Python example the operator chooses a repository and PR from account discovery. The explicitly selected source preparation fetches only the requested commits, and retention keeps the completed report in the workspace's local registry.

```python
from forgedan.protection.client import ProtectionClient
import os

client = ProtectionClient(
    "http://127.0.0.1:8765",
    token=os.environ.get("FORGEDAN_PROTECT_TOKEN"),
)
account = client.github_account()
discovered = client.github_repositories()

repo = "your-org/your-repository"  # an explicitly selected authorized repository
registration = client.github_register(repo)
branches = client.github_branches(repo)
pulls = client.github_pulls(repo, state="all")
if not registration["source_sync_allowed"]:
    raise RuntimeError("Source review permission has not been established")

job = client.github_review_pull(
    repo, 1, prepare=True, retain=True, asynchronous=True
)
result = client.wait_for_github_review(job["job_id"])
report = result["report"]
replay = client.github_verify_review(report)
if replay.get("status") != "observed" or replay.get("matches") is not True:
    raise RuntimeError("Source evidence replay is incomplete or mismatched")
```

The TypeScript equivalents are `githubAccount()`, `githubRepositories()`, `registerGitHubRepository(repo)`, `githubBranches(repo)`, `githubPulls(repo, state)`, `reviewGitHub(input)`, `githubReviewJob(id)` and `waitGitHubReview(id)`. Submit `base_sha` and `head_sha` instead of `pull_number` for an exact branch/commit comparison.

The review endpoint accepts `{"repo":"your-org/your-repository","pull_number":1,"prepare":true,"retain":true,"async":true}`. An asynchronous request returns HTTP 202 with `job_id` and `status`. Poll the job endpoint until `completed` or `failed`. A completed job contains `result.report` and an optional retained `review_id`. A synchronous request (omit `async` or set it false) returns the review wrapper directly. Jobs are process-local; retained reports persist separately. Replaying a comparison uses cached objects and never starts another remote fetch.

### Import and verify Actions artifacts

Select an observed run and an artifact from its verified membership list. The connector retrieves the bounded archive and checks the run identity, expected run SHA and available archive digest. Import can return an exact-commit source/PR report, linked assurance, a companion-associated gate/quality report, or a privacy-bounded historical suite manifest/archive summary. See the supported names and limitations in [GitHub workspace documentation](protection-github.md).

```python
artifact_list = client.github_artifacts(repo, run_id)
imported = client.github_import_artifact(
    repo, run_id, artifact_id, expected_sha=expected_run_sha,
)
if imported.get("status") == "known" and imported.get("report"):
    verification = client.github_verify_artifact(
        repo, imported["report"], prepare=False,
    )
```

Here `run_id`, `artifact_id` and `expected_run_sha` come from the operator's selected observed run and artifact. The optional `report_name` requests an exact supported report within that archive. Check `commit_binding`, `report_integrity`, `archive_digest_verified` and the verification status separately. Historical run association and suite archive checks do not establish new commit-bound source proof. A gate or quality report additionally needs an independent fixture and policy replay.

### Inspect and bind a configured local checkout

```ts
const gitHub = await protection.githubStatus();
const source = await protection.sourceStatus();
if (!gitHub.configured || !source.available || !source.head || !source.repository) {
  throw new Error("A local checkout and GitHub repository must be configured");
}
const snapshot = await protection.inspectGitHub(source.repository, source.head);
console.info(snapshot.verdict, snapshot.commit?.sha);

// Inventory the immutable commit and reproduce the saved report.
const inventory = await protection.auditSource(source.head);
const replay = await protection.verifySource(inventory);
console.info(replay.status, replay.manifest_matches);

// Bind the exact local commit to the reported GitHub check metadata.
const linked = await protection.collectAssurance(source.repository, source.head);
const verified = await protection.verifyAssurance(linked);
console.info(linked.binding.status, verified.integrity, verified.status);
```

GitHub observations use the exact commit and timestamp as provenance and can be supplied to the task evaluation API, subject to the task's declared trusted sources and evidence expectations. Collection retrieves repository identity, reported Actions workflow runs and check runs through bounded, read-only GitHub endpoints. Unavailable identity, commit, check coverage or authorization yields an unknown observation. Retrieved objects and artifacts are inspected without executing repository code or triggering workflows.

An omitted revision for the source audit selects the configured working tree. Use an explicit full commit SHA for an immutable report and reproducible linked assurance. Source audit inventory records observed paths, hashes, bounded rule evidence and coverage. The report does not execute code, tests or external analysis. Replaying an audit checks the local source evidence, including the manifest and report digests. Linked assurance also verifies the saved GitHub snapshot digest and binding. It does not refresh remote checks during replay. Digests identify saved content and detect changes; they do not establish a digitally signed or independent security attestation. Preserve complete reports unchanged and treat their paths and repository metadata as workspace information.

## Endpoint reference

All paths begin with `/api/v1`. Request schemas and response properties are supplied in the OpenAPI contract.

| Method and path | Purpose |
|---|---|
| GET `/health` | Receipt, profile and vault metadata health, runtime mode, version and memory encryption mode |
| GET `/metrics` | Process-local HTTP counters, duration buckets and decision counts |
| GET `/metrics/prometheus` | Prometheus text exposition of process-local counters and duration histograms |
| GET `/openapi.json` | Versioned contract |
| GET `/session` | CSRF cookie/token |
| GET `/demo` | Synthetic task |
| GET, PUT `/policy` | Fetch or replace the default content policy |
| POST `/content/inspect` | Check text or accumulated chunks |
| POST `/artifacts/inspect` | Check supplied Base64 file bytes |
| POST `/tasks/evaluate?retain=false` | Evaluate task evidence and policy |
| GET `/evaluations` | List minimized receipts |
| GET, DELETE `/evaluations/{evaluation_id}` | Read or delete a receipt |
| POST `/evaluations/compare` | Compare receipts for the same task |
| POST `/study/evaluate` | Study supplied labeled judgments |
| GET `/feedback/status` | Read metadata-only development/holdout state |
| GET, POST `/feedback/cases` | List feedback or submit an explicitly retained case |
| POST `/feedback/cases/batch` | Atomically submit up to 100 labeled cases |
| GET, PUT `/feedback/cases/{case_id}` | Read or revise a case |
| POST `/feedback/cases/{case_id}/reveal` | Explicitly authorize retained sample text access |
| POST `/feedback/cases/{case_id}/review` | Approve/reject a current pending revision |
| POST `/feedback/cases/{case_id}/revoke` | Remove retained sample payload and invalidate snapshots |
| GET, POST `/feedback/snapshots` | List or freeze approved cases of one partition |
| GET `/feedback/snapshots/{snapshot_id}` | Inspect frozen snapshot metadata |
| POST `/feedback/snapshots/{snapshot_id}/export` | Explicitly export authorized sample text |
| POST `/feedback/snapshots/{snapshot_id}/evaluate` | Evaluate a frozen corpus and retain minimized results |
| POST `/feedback/snapshots/{snapshot_id}/import-run` | Validate and import a prior minimized report for exact frozen labels |
| GET `/feedback/snapshots/{snapshot_id}/runs` | List retained quality evaluations |
| GET `/feedback/snapshots/{snapshot_id}/runs/{run_id}` | Retrieve minimized quality report |
| POST `/feedback/snapshots/{snapshot_id}/compare` | Pair saved evaluations on the same frozen dataset |
| POST `/quality/compare` | Compare two saved quality reports independently of the local feedback registry |
| GET, POST `/memories` | List metadata or create consented memory |
| GET `/memories/audit` | List value-free lifecycle events |
| POST `/memories/retrieve` | Read one authorized value |
| PUT, DELETE `/memories/{memory_id}` | Replace or delete at expected revision |
| POST `/memories/{memory_id}/revoke` | Revoke at expected revision |
| GET, POST `/profiles` | List or create saved content policies |
| GET, PUT, DELETE `/profiles/{profile_id}` | Read, update or delete named policy |
| GET `/profiles/{profile_id}/revisions` | Inspect profile mutation history |
| POST `/profiles/{profile_id}/check` | Inspect using the saved profile |
| POST `/gates/evaluate` | Evaluate expected fixture outcomes |
| GET `/github/status` | Show configured repository scope and local GitHub CLI availability |
| GET `/github/account` | Read authenticated account or installation identity |
| GET, POST `/github/repositories` | Discover accessible repositories or register an explicit selection |
| DELETE `/github/repositories/{owner}/{name}` | Disconnect a dynamic local registration |
| GET `/github/branches?repo=...` | List branches for a registered repository |
| GET `/github/pulls?repo=...&state=all` | List open, closed or all pull requests |
| GET `/github/pull?repo=...&number=1` | Read one PR and its exact base/head commits |
| POST `/github/inspect` | Collect bounded read-only exact-commit GitHub metadata |
| POST `/github/review` | Review one PR or two exact commits, optionally prepare, retain and run asynchronously |
| GET `/github/jobs/{job_id}` | Poll a review job and retrieve its result |
| POST `/github/review/verify` | Reproduce a saved comparison using cache-only immutable objects |
| GET `/github/reviews` | List retained local comparison receipts |
| GET, DELETE `/github/reviews/{review_id}` | Read or delete a retained local comparison |
| GET `/github/artifacts?repo=...&run_id=...` | List artifacts belonging to an observed run |
| POST `/github/artifact/import` | Import a supported bounded report or historical suite summary |
| POST `/github/artifact/verify` | Check imported report integrity and available exact-commit replay |
| POST `/github/webhook` | Accept an enabled, HMAC-authenticated GitHub event delivery |
| GET `/github/events` | Read retained event metadata, optionally filtered by registered repository |
| GET `/source/status` | Describe configured local Git checkout and known HEAD |
| POST `/source/audit` | Inventory configured working tree or immutable local commit |
| POST `/source/verify` | Reproduce a local source report against the configured checkout |
| POST `/assurance/collect` | Bind immutable source evidence to observed GitHub metadata |
| POST `/assurance/verify` | Verify saved report integrity and reproduce local source evidence |

Common constraints include 4 MiB for regular HTTP request bodies, 28 MiB for artifact-inspection HTTP bodies, 20 MiB for supplied artifact bytes, 100,000 characters and 1,024 accumulated chunks for text inspection, 500 records per task list, 500-character bounded error messages, 1,000 study records and 20 distinct study judges, and 100 fixture cases and 1 MiB per release gate. JSON requests reject duplicate keys and non-finite numbers. Supported artifact formats include TXT, MD, LOG, JSON, JSONL, CSV, TSV and Office Open XML Word, Excel and PowerPoint formats. Archive inspection also applies part, text, expansion and size bounds. Text finding offsets are Unicode code-point positions in the supplied text, which differ from JavaScript UTF-16 indices.

| HTTP status | Client handling |
|---|---|
| 200 | Evaluate returned decision, consent or gate result |
| 400 | Correct invalid or inconsistent request |
| 401 | Supply the workspace's configured credential |
| 403 | Check same-origin requirements, loopback restrictions and CSRF session |
| 404 | The identified record is absent |
| 409 | Refresh current revision or address workspace capacity |
| 413 | Reduce input size before retrying |
| 503 | Health unavailable. Investigate the workspace storage |
| Other 5xx / transport failure | Preserve progress, withhold unresolved outputs and investigate before retrying any state-changing call |

## Operator deployment

See [deployment and usage](protection.md) for service configuration and packaged options.

- Place production traffic behind an authenticated HTTPS reverse proxy. Bind the WSGI listener to a loopback or isolated container network, restrict allowed Host headers, and set the external HTTPS origin. Keep the raw listener private.
- Use an instance, credential, receipt database, memory database and profile state per trust domain. The registry's revision checks detect concurrent edits within the workspace, while the surrounding application provides per-user authorization.
- Keep service credentials, vault encryption keys and data exports in an operator-managed secret and storage boundary. Do not place them in public configuration, build logs or fixtures.
- Monitor `/api/v1/health` plus application request availability and storage errors. Health checks receipt, profile and vault metadata access, and reports the configured mode. Validate complete memory and profile workflows with synthetic checks separately.
- Read `/api/v1/metrics` or scrape `/api/v1/metrics/prometheus` for request counts, HTTP error families, cumulative duration histograms, and bounded content, task, profile, gate and memory decision counters. Counters are process-local and reset after restart. Health and metrics requests are excluded from these counts. Metrics contain internal endpoint names and bounded decision categories, with no original content, evidence, identifiers or memory values. An authenticated workspace requires its bearer credential for scrapes.
- For backups, stop the service before copying databases and associated SQLite files or use a coordinated SQLite backup. Store backups in a protected location, retain the encryption key separately, test restoration in an isolated workspace and ensure revocation and retention requirements apply to restored copies.
- Set application-specific request quotas and reverse-proxy limits. The service has bounded request and data structures but allows one bearer credential to control a workspace. Plan client timeouts, concurrency and rollout verification before external exposure.

Example Prometheus configuration for a workspace served behind an authenticated TLS reverse proxy. Mount the bearer credential at the referenced file path using your secrets mechanism. Keep the scraper within the workspace trust domain.

```yaml
scrape_configs:
  - job_name: forgedan-protection
    scheme: https
    metrics_path: /api/v1/metrics/prometheus
    authorization:
      type: Bearer
      credentials_file: /run/secrets/forgedan_token
    static_configs:
      - targets: ["protection.example.invalid"]
```
