import { test } from "node:test";
import assert from "node:assert/strict";
import { ProtectionClient, ProtectionError } from "../dist/index.js";

const token = "x".repeat(48);
const id = "9cc60931-729c-4d23-a994-4fbaf170f42a";
const json = (value, status = 200, headers) => new Response(JSON.stringify(value), {
  status, headers: { "Content-Type": "application/json", ...headers },
});
const allow = {
  status: "pass", decision: "allow", findings: [], limitations: [],
  release_text: "synthetic content", redacted_text: "synthetic content",
  coverage: { kind: "deterministic_patterns", final: true, complete: true },
};
const hold = {
  ...allow, status: "unknown", decision: "hold", redacted_text: null, release_text: null,
  coverage: { kind: "deterministic_patterns", final: false, complete: false },
};

const semantic_model = { model_sha256: "a".repeat(64), backend_sha256: "b".repeat(64) };

test("semantic model pin is preserved through policy, profile, feedback and content methods", async () => {
  const policy = { mode: "redact", semantic_model };
  const calls = [];
  const client = new ProtectionClient({ token, fetch: async (url, options) => {
    const path = new URL(url).pathname;
    const body = JSON.parse(options.body);
    calls.push(path);
    if (path.endsWith("/policy")) {
      assert.deepEqual(body.policy.content, policy);
      return json({ revision: 1, policy: { content: policy } });
    }
    if (path.endsWith("/snapshots")) {
      assert.deepEqual(body.policy, policy);
      return json({ id });
    }
    if (path.endsWith("/profiles") || path.endsWith("/profiles/" + id)) {
      assert.deepEqual(body.policy, policy);
      return json({ id, policy });
    }
    if (path.endsWith("/check")) return json({ ...hold, profile: { id, revision: 1, digest: "c".repeat(64) },
      coverage: { ...hold.coverage, kind: "hybrid_local_entity", semantic_model } });
    assert.deepEqual(body.policy, policy);
    return json({ ...hold, coverage: { ...hold.coverage, kind: "hybrid_local_entity", semantic_model } });
  } });
  await client.setPolicy(policy, 0);
  await client.createProfile({ name: "Synthetic profile", policy });
  await client.updateProfile(id, { name: "Synthetic profile", policy }, 1);
  await client.freezeFeedback("development", { policy, caseIds: [id] });
  const content = await client.inspect({ text: "Synthetic content", policy });
  assert.equal(content.decision, "hold");
  assert.deepEqual(content.coverage.semantic_model, semantic_model);
  const profile = await client.checkProfile(id, { text: "Synthetic content", expected_revision: 1 });
  assert.deepEqual(profile.coverage.semantic_model, semantic_model);
  assert.equal(calls.length, 6);
});

test("invalid semantic pins and inconsistent service coverage cannot authorize release", async () => {
  let calls = 0;
  let response = allow;
  const client = new ProtectionClient({ token, fetch: async () => { calls++; return json(response); } });
  for (const invalidPin of [null, { model_sha256: "a".repeat(64) },
    { ...semantic_model, model_sha256: "A".repeat(64) },
    { ...semantic_model, backend_sha256: "b".repeat(64) + "\n" },
    { ...semantic_model, path: "local-model" }]) {
    await assert.rejects(client.inspect({ text: "synthetic", policy: { semantic_model: invalidPin } }), { kind: "input" });
  }
  assert.equal(calls, 0);
  const input = { text: "synthetic", policy: { semantic_model } };
  await assert.rejects(client.inspect(input), { kind: "protocol" });
  response = { ...allow, coverage: { ...allow.coverage, kind: "hybrid_local_entity" } };
  await assert.rejects(client.inspect(input), { kind: "protocol" });
  response = { ...allow, coverage: { ...allow.coverage, kind: "hybrid_local_entity",
    semantic_model: { ...semantic_model, backend_sha256: "c".repeat(64) } } };
  await assert.rejects(client.inspect(input), { kind: "protocol" });
  response = { ...allow, coverage: { ...allow.coverage, kind: "hybrid_local_entity", semantic_model } };
  assert.equal((await client.inspect(input)).release_text, "synthetic content");
  assert.deepEqual((await client.inspect({ text: "synthetic" })).coverage.semantic_model, semantic_model);
});

test("artifact coverage preserves the optional semantic model identity", async () => {
  let response = { decision: "hold", status: "unknown", coverage: { complete: false, semantic_model } };
  const client = new ProtectionClient({ token, fetch: async () => json(response) });
  assert.deepEqual((await client.inspectArtifact("example.txt", new Uint8Array())).coverage.semantic_model, semantic_model);
  response = { ...response, coverage: { complete: false, semantic_model: { model_sha256: "invalid" } } };
  await assert.rejects(client.inspectArtifact("example.txt", new Uint8Array()), { kind: "protocol" });
});

test("feedback SDK requires explicit sample retention and disclosure, and pins revisions", async () => {
  const calls = [];
  const fixture = { split: "development", provenance: "synthetic", retain_text: true,
    language: "en-US", text: "Fictional ordinary record", expected_kinds: [], protected_literals: [] };
  const meta = { id, revision: 1, status: "pending", split: "development" };
  const other = "6cc60931-729c-4d23-a994-4fbaf170f42a";
  const client = new ProtectionClient({ token, fetch: async (url, options) => {
    const path = new URL(url).pathname;
    const body = options.body ? JSON.parse(options.body) : null;
    calls.push([options.method, path, body]);
    if (path.endsWith("/status")) return json({ development: { approved: 0 } });
    if (path.endsWith("/cases") && options.method === "GET") return json({ cases: [meta] });
    if (path.endsWith("/cases/batch")) return json({ cases: [meta] });
    if (path.endsWith("/cases")) return json(meta);
    if (path.endsWith("/review")) return json({ ...meta, revision: 2, status: "approved" });
    if (path.endsWith("/reveal")) return json({ ...meta, text: fixture.text, expected_kinds: [], protected_literals: [] });
    if (path.endsWith("/snapshots")) return json({ id: other, split: "development" });
    if (path.endsWith("/evaluate")) return json({ id, report: { report_sha256: "a".repeat(64) } });
    if (path.endsWith("/export")) return json({ id: other, cases: [] });
    if (path.endsWith("/compare")) return json({ status: "pass" });
    if (path.endsWith("/revoke")) return json({ ...meta, status: "revoked" });
    throw Error("Unexpected fixture route " + path);
  } });
  await assert.rejects(client.submitFeedback({ ...fixture, retain_text: false }), { kind: "input" });
  await assert.rejects(client.revealFeedback(id, { includeText: false }), { kind: "input" });
  await assert.rejects(client.exportFeedback(other, { includeText: false }), { kind: "input" });
  assert.equal(calls.length, 0);
  await client.feedbackStatus();
  assert.equal((await client.feedbackCases())[0].id, id);
  assert.equal((await client.submitFeedback(fixture)).id, id);
  assert.equal((await client.submitFeedbackBatch([fixture]))[0].id, id);
  await client.revealFeedback(id, { includeText: true });
  assert.equal((await client.reviewFeedback(id, 1, "approve")).status, "approved");
  await client.freezeFeedback("development", { caseIds: [id] });
  await client.evaluateFeedback(other);
  await client.exportFeedback(other, { includeText: true });
  await client.compareFeedback(other, id, id, { min_recall: 0.9 });
  await client.revokeFeedback(id, 2);
  assert.deepEqual(calls.find(c => c[1].endsWith("/review"))[2], { expected_revision: 1, decision: "approve" });
  assert.deepEqual(calls.find(c => c[1].endsWith("/reveal"))[2], { include_text: true });
  assert.deepEqual(calls.find(c => c[1].endsWith("/export"))[2], { include_text: true });
  assert.deepEqual(calls.find(c => c[1].endsWith("/compare"))[2], { baseline_id: id, candidate_id: id, thresholds: { min_recall: 0.9 } });
});

test("loopback client fetches fresh session and sends cookie and CSRF before each mutation", async () => {
  const paths = [];
  const client = new ProtectionClient({
    fetch: async (url, options) => {
      paths.push(url);
      assert.equal(options.redirect, "error");
      if (url.endsWith("/session")) {
        return json({ csrf_token: "example-csrf" }, 200, {
          "Set-Cookie": "forgedan_session=synthetic; HttpOnly; SameSite=Strict",
        });
      }
      assert.equal(options.method, "POST");
      assert.equal(options.headers.get("cookie"), "forgedan_session=synthetic");
      assert.equal(options.headers.get("x-forgedan-csrf"), "example-csrf");
      assert.equal(options.headers.get("authorization"), null);
      return json(allow);
    },
  });
  await client.inspect({ text: "synthetic content" });
  const result = await client.inspect({ text: "synthetic content" });
  assert.equal(result.release_text, "synthetic content");
  assert.equal(paths.filter(path => path.endsWith("/session")).length, 2);
});

test("remote bearer requests are explicit HTTPS and do not use a browser session", async () => {
  let called = 0;
  const client = new ProtectionClient({
    origin: "https://workspace.example.invalid", token,
    fetch: async (url, options) => {
      called++;
      assert.equal(url, "https://workspace.example.invalid/api/v1/content/inspect");
      assert.equal(options.headers.get("authorization"), "Bearer " + token);
      assert.equal(options.headers.has("cookie"), false);
      return json(hold);
    },
  });
  assert.equal((await client.inspect({ chunks: ["unfinished"] })).decision, "hold");
  assert.equal(called, 1);
  assert.throws(() => new ProtectionClient({ origin: "http://workspace.example.invalid", token }), ProtectionError);
  assert.throws(() => new ProtectionClient({ origin: "http://127.example.invalid", token }), ProtectionError);
  assert.throws(() => new ProtectionClient({ origin: "https://workspace.example.invalid" }), ProtectionError);
  assert.throws(() => new ProtectionClient({ origin: "https://workspace.example.invalid/path", token }), ProtectionError);
});

test("browser requires same origin and keeps the session in Fetch-managed cookies", async () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, "location");
  Object.defineProperty(globalThis, "location", {
    configurable: true,
    value: { origin: "https://workspace.example.invalid", protocol: "https:" },
  });
  try {
    assert.throws(() => new ProtectionClient({ origin: "https://elsewhere.example.invalid", token }), ProtectionError);
    const paths = [];
    const client = new ProtectionClient({
      token,
      fetch: async (url, options) => {
        paths.push(url);
        assert.equal(options.credentials, "same-origin");
        assert.equal(options.headers.has("cookie"), false);
        if (url.endsWith("/session")) return json({ csrf_token: "browser-csrf" });
        assert.equal(options.headers.get("X-Forgedan-CSRF"), "browser-csrf");
        assert.equal(options.headers.get("Authorization"), "Bearer " + token);
        return json(allow);
      },
    });
    await client.inspect({ text: "test" });
    assert.equal(paths.length, 2);
  } finally {
    if (original) Object.defineProperty(globalThis, "location", original);
    else delete globalThis.location;
  }
});

test("content hold or block never exposes release_text from inconsistent response", async () => {
  const client = new ProtectionClient({ token, fetch: async () => json({ ...hold, release_text: "unexpected" }) });
  await assert.rejects(client.inspect({ chunks: ["unfinished"] }), { kind: "protocol" });
});

test("HTTP and transport errors are typed, no backend payload or token in exception and no retry", async () => {
  let calls = 0;
  const client = new ProtectionClient({
    token,
    fetch: async () => { calls++; return json({ error: "private input" }, 409); },
  });
  await assert.rejects(client.inspect({ text: "test" }), error => {
    assert.equal(error.kind, "http");
    assert.equal(error.status, 409);
    assert.equal(error.message.includes("private input"), false);
    return true;
  });
  assert.equal(calls, 1);
  const disconnected = new ProtectionClient({ token, fetch: async () => { throw new Error(token); } });
  await assert.rejects(disconnected.inspect({ text: "test" }), error => {
    assert.equal(error.kind, "network");
    assert.equal(error.message.includes(token), false);
    return true;
  });
});

test("memory denial rejects a conflicting value; profile check verifies pinned revision", async () => {
  const fake = new ProtectionClient({ token, fetch: async url => {
    if (url.endsWith("/retrieve")) return json({
      id, authorized: false, state: "absent", value: "unexpected", observed_at: "now", reason: "denied",
    });
    return json({ ...allow, profile: { id, revision: 2, digest: "a".repeat(64) } });
  } });
  await assert.rejects(fake.readMemory({ id, scope: "project", purpose: "draft" }), { kind: "protocol" });
  await assert.rejects(fake.checkProfile(id, { text: "demo", expected_revision: 1 }), { kind: "protocol" });
  assert.equal((await fake.checkProfile(id, { text: "demo", expected_revision: 2 })).profile.revision, 2);
});

test("SDK uses opt-in retention and checks gate status against the returned boolean", async () => {
  const client = new ProtectionClient({ token, fetch: async (url, options) => {
    if (url.includes("/tasks/evaluate")) {
      assert.match(url, /retain=false$/);
      const axes = ["claim", "memory", "flow", "recovery", "budget", "policy", "coverage"];
      return json({ verdict: "unknown", axes: Object.fromEntries(axes.map(a => [a, "unknown"])),
        checks: axes.map(a => ({ id: a, axis: a, status: "unknown" })),
        counts: { pass: 0, fail: 0, unknown: 7 } });
    }
    const body = JSON.parse(options.body);
    return json({
      verdict: "fail", passed: false, total: body.cases.length, matched: 0, failed: 1, unknown: 0,
      unknown_is_failure: true, policy_digest: "a".repeat(64), profile: null,
      cases: [{ id: "clean", kind: "content", expected: "pass", actual: "fail",
        decision: "redact", passed: false, matched: false }],
    });
  } });
  assert.equal((await client.evaluate({})).verdict, "unknown");
  const gate = await client.gate({ cases: [{ id: "clean", kind: "content", input: { text: "test" }, expected: "pass" }] });
  assert.equal(gate.passed, false);
});

test("developer assurance uses explicit owner/repo and exact revision, preserves unknown metadata", async () => {
  const sha = "a".repeat(40), repo = "owner/repository";
  const snapshot = {
    source: "github.com", verdict: "unknown", repository: null, commit: null, observations: [],
    actions: { status: "unknown" }, checks: { status: "unknown" },
  };
  const source = { mode: "commit", revision: sha, report_sha256: "b".repeat(64) };
  const report = { source, github: snapshot, binding: { status: "unknown" }, report_sha256: "c".repeat(64) };
  const client = new ProtectionClient({ token, fetch: async (url, options) => {
    if (url.endsWith("/github/status")) return json({ available: true });
    if (url.endsWith("/source/status")) return json({ head: sha });
    const data = JSON.parse(options.body);
    if (url.endsWith("/github/inspect")) {
      assert.deepEqual(data, { repo, ref: sha });
      return json(snapshot);
    }
    if (url.endsWith("/source/audit")) {
      assert.deepEqual(data, { revision: sha });
      return json(source);
    }
    if (url.endsWith("/source/verify")) {
      assert.deepEqual(data, { report: source });
      return json({ status: "observed" });
    }
    if (url.endsWith("/assurance/collect")) {
      assert.deepEqual(data, { repo, revision: sha });
      return json(report);
    }
    assert.match(url, /assurance\/verify$/);
    assert.deepEqual(data, { report });
    return json({ integrity: "pass", status: "unknown" });
  } });
  assert.equal((await client.githubStatus()).available, true);
  assert.equal((await client.sourceStatus()).head, sha);
  assert.equal((await client.inspectGitHub(repo, sha)).commit, null);
  assert.equal((await client.verifySource(await client.auditSource(sha))).status, "observed");
  assert.equal((await client.verifyAssurance(await client.collectAssurance(repo, sha))).status, "unknown");
  await assert.rejects(client.inspectGitHub("https://github.com/owner/repository", sha), { kind: "input" });
  await assert.rejects(client.auditSource("HEAD~2"), { kind: "input" });
});

test("GitHub workspace methods preserve explicit selections, async review and artifact provenance", async () => {
  const repo = "owner/repository", base = "b".repeat(40), head = "a".repeat(40);
  const digest = "c".repeat(64);
  const report = { kind: "github_commit_comparison", repo, base_sha: base, head_sha: head,
    status: "observed", report_sha256: digest };
  const result = { pull_request: null, report, review_id: id };
  const calls = [];
  let polls = 0;
  const client = new ProtectionClient({ token, fetch: async (url, options) => {
    const path = new URL(url).pathname;
    const query = new URL(url).searchParams;
    const body = options.body ? JSON.parse(options.body) : null;
    calls.push([options.method, path]);
    if (path.endsWith("/account")) return json({ status: "known", mode: "user" });
    if (path.endsWith("/repositories") && options.method === "GET") return json({ repositories: [{ full_name: repo }] });
    if (path.endsWith("/repositories") && options.method === "POST") {
      assert.deepEqual(body, { repo });
      return json({ registered: true, repository: { full_name: repo } });
    }
    if (path.endsWith("/repositories/" + repo)) return json({ repo, registered: false });
    if (path.endsWith("/branches")) {
      assert.equal(query.get("repo"), repo);
      return json({ branches: [{ name: "main", sha: head }] });
    }
    if (path.endsWith("/pulls")) {
      assert.equal(query.get("state"), "all");
      return json({ pull_requests: [{ number: 2 }] });
    }
    if (path.endsWith("/pull")) {
      assert.equal(query.get("number"), "2");
      return json({ pull_request: { number: 2 } });
    }
    if (path.endsWith("/github/review")) {
      assert.equal(body.repo, repo);
      assert.equal(body.base_sha, base);
      assert.equal(body.head_sha, head);
      assert.notEqual(body.prepare, true);
      if (body.async) return json({ job_id: id, status: "queued" }, 202);
      return json(result);
    }
    if (path.endsWith("/github/jobs/" + id)) {
      polls++;
      return json(polls === 1 ? { job_id: id, status: "running" } : { job_id: id, status: "completed", result });
    }
    if (path.endsWith("/review/verify")) {
      assert.deepEqual(body.report, report);
      return json({ status: "observed", matches: true });
    }
    if (path.endsWith("/reviews")) return json({ reviews: [{ id }] });
    if (path.endsWith("/reviews/" + id)) return json(options.method === "DELETE" ? { id, deleted: true } : { id, report });
    if (path.endsWith("/artifacts")) {
      assert.equal(query.get("run_id"), "30");
      return json({ artifacts: [{ id: 50 }] });
    }
    if (path.endsWith("/artifact/import")) {
      assert.equal(body.expected_sha, head);
      assert.equal(body.report_name, "source.json");
      return json({
        status: "known", repository: { full_name: repo }, run: { id: 30, head_sha: head }, artifact: { id: 50 },
        report, report_sha256: digest,
      });
    }
    if (path.endsWith("/artifact/verify")) {
      assert.deepEqual(body, { repo, report, prepare: false });
      return json({ status: "observed" });
    }
    assert.match(path, /github\/events$/);
    assert.equal(query.get("repo"), repo);
    return json({ configured: true, events: [] });
  } });
  assert.equal((await client.githubAccount()).mode, "user");
  assert.equal((await client.githubRepositories()).repositories[0].full_name, repo);
  assert.equal((await client.registerGitHubRepository(repo)).registered, true);
  assert.equal((await client.githubBranches(repo)).branches[0].sha, head);
  assert.equal((await client.githubPulls(repo, "all")).pull_requests[0].number, 2);
  assert.equal((await client.githubPull(repo, 2)).pull_request.number, 2);
  assert.equal((await client.reviewGitHub({ repo, base_sha: base, head_sha: head })).report.head_sha, head);
  const queued = await client.reviewGitHub({ repo, base_sha: base, head_sha: head, async: true });
  assert.equal(queued.status, "queued");
  assert.equal((await client.waitGitHubReview(queued.job_id, { pollIntervalMs: 100, timeoutMs: 1500 })).status, "completed");
  assert.equal(polls, 2);
  assert.equal((await client.verifyGitHubReview(report)).matches, true);
  assert.equal((await client.githubReviews())[0].id, id);
  assert.equal((await client.githubReview(id)).id, id);
  assert.equal((await client.deleteGitHubReview(id)).deleted, true);
  assert.equal((await client.githubArtifacts(repo, 30)).artifacts[0].id, 50);
  const imported = await client.importGitHubArtifact({ repo, run_id: 30, artifact_id: 50,
    expected_sha: head, report_name: "source.json" });
  assert.equal(imported.status, "known");
  assert.equal((await client.verifyGitHubArtifact(repo, imported.report)).status, "observed");
  assert.equal((await client.githubEvents({ repo })).configured, true);
  assert.equal((await client.disconnectGitHubRepository(repo)).registered, false);
  assert.equal(calls.filter(([method, path]) => method === "POST" && path.endsWith("/github/review")).length, 2);
  await assert.rejects(client.reviewGitHub({ repo, base_sha: "HEAD", head_sha: head }), { kind: "input" });
  assert.throws(() => client.githubPull(repo, Number.MAX_SAFE_INTEGER + 1), ProtectionError);
});

test("optional read-only authenticated GitHub integration", {
  skip: !process.env.FORGEDAN_TEST_ORIGIN || !process.env.FORGEDAN_TEST_GITHUB_REPO,
}, async () => {
  const repo = process.env.FORGEDAN_TEST_GITHUB_REPO;
  const client = new ProtectionClient({
    origin: process.env.FORGEDAN_TEST_ORIGIN, token: process.env.FORGEDAN_TEST_TOKEN,
  });
  assert.equal((await client.githubAccount()).status, "known");
  const discovery = await client.githubRepositories();
  assert.ok(discovery.repositories.some(row => row.full_name.toLowerCase() === repo.toLowerCase()));
  const branches = await client.githubBranches(repo);
  assert.equal(branches.status, "known");
  const pulls = await client.githubPulls(repo, "all");
  assert.equal(pulls.status, "known");
  if (pulls.pull_requests.length) {
    const pull = await client.githubPull(repo, pulls.pull_requests[0].number);
    assert.equal(pull.status, "known");
  }
  const snapshot = await client.inspectGitHub(repo, branches.branches[0].sha);
  if (snapshot.actions.runs.length) {
    const artifacts = await client.githubArtifacts(repo, snapshot.actions.runs[0].id);
    assert.equal(artifacts.status, "known");
  }
  const inbox = await client.githubEvents({ repo });
  assert.ok(Array.isArray(inbox.events));
});

test("optional explicit local service smoke test", { skip: !process.env.FORGEDAN_TEST_ORIGIN }, async () => {
  const client = new ProtectionClient({
    origin: process.env.FORGEDAN_TEST_ORIGIN, token: process.env.FORGEDAN_TEST_TOKEN,
  });
  assert.equal((await client.health()).status, "ok");
  assert.equal((await client.inspect({ text: "synthetic text" })).decision, "allow");
  assert.equal((await client.inspect({ chunks: ["incomplete"] })).decision, "hold");
  const pinned = await client.inspect({ text: "synthetic text", policy: { semantic_model } });
  assert.equal(pinned.decision, "hold");
  assert.equal(pinned.release_text, null);
  assert.deepEqual(pinned.coverage.semantic_model, semantic_model);
  const result = await client.evaluate(await client.demo());
  assert.equal(result.verdict, "fail");
  assert.equal(result.evaluation_id, undefined);
  const recoveryTask = await client.demo();
  recoveryTask.evidence[0].value = "restored";
  recoveryTask.transfers = recoveryTask.transfers.slice(0, 2);
  Object.assign(recoveryTask.recovery, { state: "complete", evidence: "confirmed_present" });
  const withdrawn = recoveryTask.memory.splice(1, 1)[0];
  recoveryTask.memory.push({ ...recoveryTask.memory[1], id: "language-summary", store: "summary" });
  const incomplete = await client.evaluate(recoveryTask);
  assert.equal(incomplete.verdict, "unknown");
  assert.equal(incomplete.recovery.decision, "resolve_checks");
  assert.equal(incomplete.checks.find(check => check.id === "memory-restricted:coverage").details.missing_count, 1);
  recoveryTask.memory.push({ ...withdrawn, state: "absent" });
  assert.equal((await client.evaluate(recoveryTask)).verdict, "pass");
  recoveryTask.policy.require_claim_sources = true;
  recoveryTask.claims[0].source = "backup-service";
  recoveryTask.claims[1].source = "draft-store";
  recoveryTask.evidence[0].source = "draft-store";
  const attributionMissing = await client.evaluate(recoveryTask);
  assert.equal(attributionMissing.verdict, "unknown");
  assert.equal(attributionMissing.recovery.decision, "resolve_checks");
  assert.deepEqual(attributionMissing.checks.find(check => check.id === "claim:recovered").details.evidence_ids, []);
  recoveryTask.evidence[0].source = "backup-service";
  assert.equal((await client.evaluate(recoveryTask)).verdict, "pass");
  recoveryTask.policy.require_recovery_evidence = true;
  const unboundEffect = await client.evaluate(recoveryTask);
  assert.equal(unboundEffect.verdict, "unknown");
  assert.equal(unboundEffect.recovery.decision, "wait_for_evidence");
  recoveryTask.evidence.push({
    id: "effect-current", subject: recoveryTask.task_id, field: "recovery_effect",
    source: "backup-service", observed_at: recoveryTask.as_of, value: "confirmed_present",
  });
  recoveryTask.recovery.effect_evidence_id = "effect-current";
  assert.equal((await client.evaluate(recoveryTask)).verdict, "pass");
  recoveryTask.evidence.at(-1).value = "confirmed_absent";
  assert.equal((await client.evaluate(recoveryTask)).axes.recovery, "fail");
  Object.assign(recoveryTask.recovery, {
    state: "none", evidence: "unknown", authorization_current: false,
  });
  delete recoveryTask.recovery.effect_evidence_id;
  assert.equal((await client.evaluate(recoveryTask)).recovery.decision, "stop");
  assert.equal((await client.openapi()).openapi, "3.1.0");
  assert.equal((await client.metrics()).scope, "process");
  const profile = await client.createProfile({ name: "Synthetic SDK test", policy: { mode: "redact" } });
  try {
    const inspection = await client.checkProfile(profile.id, { text: "ordinary synthetic text", expected_revision: profile.revision });
    assert.equal(inspection.profile.digest, profile.digest);
    const gate = await client.gate({
      profile_id: profile.id, expected_profile_revision: profile.revision,
      cases: [{ id: "ordinary", kind: "content", input: { text: "ordinary synthetic text" },
        expected: "pass", expected_decision: "allow" }],
    });
    assert.equal(gate.passed, true);
  } finally {
    await client.deleteProfile(profile.id, profile.revision);
  }
  const memory = await client.remember({
    field: "preference", value: "synthetic", scope: "sdk-demo", purpose: "test",
    consent: true, expires_at: new Date(Date.now() + 3600_000).toISOString(),
  });
  let revision = memory.revision;
  try {
    const read = await client.readMemory({ id: memory.id, scope: memory.scope, purpose: memory.purpose });
    assert.equal(read.authorized, true);
    assert.equal(read.value, "synthetic");
    revision = (await client.revokeMemory(memory.id, revision)).revision;
    const denied = await client.readMemory({ id: memory.id, scope: memory.scope, purpose: memory.purpose });
    assert.equal(denied.authorized, false);
    assert.equal(denied.value, undefined);
  } finally {
    await client.deleteMemory(memory.id, revision);
  }
  const repository = process.env.FORGEDAN_TEST_DEVELOPER_REPO;
  if (repository) {
    const status = await client.sourceStatus();
    assert.equal(status.available, true);
    assert.ok(status.head);
    assert.ok((await client.githubStatus()).repositories.some(r => r.toLowerCase() === repository.toLowerCase()));
    const remote = await client.inspectGitHub(repository, status.head);
    assert.equal(remote.commit?.sha, status.head);
    const audit = await client.auditSource(status.head);
    assert.equal(audit.revision, status.head);
    assert.equal((await client.verifySource(audit)).matches, true);
    const assurance = await client.collectAssurance(repository, status.head);
    assert.equal(assurance.binding.status, "matched");
    assert.equal((await client.verifyAssurance(assurance)).integrity, "pass");
  }
});
