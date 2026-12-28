import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash, randomUUID } from "node:crypto";
import { ProtectionClient, ProtectionError } from "../dist/index.js";

const sourceToken = "source-token-synthetic-authorized-only-001";
const operatorToken = "b".repeat(48);
const at = "2026-12-27T10:00:00+00:00";
const json = value => new Response(JSON.stringify(value), { status: 200 });
const config = {
  projectId: "project-a", sourceId: "source-a", sourceToken,
  taskId: "task-a", sessionId: "session-a", traceId: "trace-a",
};

function response(events, status = "accepted") {
  const counts = { accepted: 0, duplicate: 0, conflict: 0, rejected: 0 };
  counts[status] = events.length;
  return {
    counts,
    items: events.map((event, index) => ({
      source_event_id: event.source_event_id, status, event_id: "event-" + index, job_id: null,
    })),
  };
}

test("platform collector submits only explicit minimal metadata with a source-bound credential", async () => {
  const calls = [];
  const client = new ProtectionClient({
    token: operatorToken,
    fetch: async (url, options) => {
      const headers = new Headers(options.headers);
      assert.equal(new URL(url).pathname, "/api/v2/platform/events/batch");
      assert.equal(options.method, "POST");
      assert.equal(headers.get("X-Forgedan-Source-Token"), sourceToken);
      assert.equal(headers.get("Authorization"), null);
      assert.equal(headers.get("Cookie"), null);
      assert.equal(options.credentials, "omit");
      const data = JSON.parse(options.body);
      calls.push(data);
      return json(response(data.events, calls.length === 1 ? "accepted" : "duplicate"));
    },
  });
  const collector = client.eventCollector(config);
  const events = [
    collector.taskStarted("start", { occurredAt: at }),
    collector.claim("claim", { criterionId: "ci", asserted: "completed" }),
    collector.span("span", { spanId: "span-a", operation: "model", status: "completed" }),
    collector.artifactObserved("artifact", { artifactId: "draft-a", sha256: "a".repeat(64) }),
    collector.guardReview("guard", {
      stage: "input", spanId: "span-a",
      review: {
        decision: "hold", coverage: { complete: false, reason: "uncollected private text" },
        release_text: "uncollected private text",
      },
    }),
    collector.taskEnded("end"),
  ];
  assert.equal(calls.length, 0);
  assert.deepEqual(events[4].attributes, { stage: "input", decision: "hold", coverage_complete: false });
  assert.equal((await collector.submit(events)).counts.accepted, 6);
  assert.equal((await collector.submit(events)).counts.duplicate, 6);
  assert.deepEqual(calls[0], calls[1]);
  assert.ok(!JSON.stringify(calls[0]).includes("uncollected private text"));
  assert.ok(!JSON.stringify(calls[0]).includes(sourceToken));
  assert.deepEqual([calls[0].project_id, calls[0].source_id], [config.projectId, config.sourceId]);
  for (const invalid of [
    { ...events[0], task_id: "different" },
    { ...events[0], session_id: "different" },
    { ...events[0], raw: "uncollected private text" },
    { ...events[0], attributes: { raw: "uncollected private text" } },
  ]) await assert.rejects(collector.submit([invalid]), { kind: "input" });
  assert.throws(() => collector.taskStarted("bad\n"), { kind: "input" });
  assert.throws(() => collector.taskStarted("bad-date", { occurredAt: "2026-12-27T10:00:00" }), { kind: "input" });
  assert.equal(calls.length, 2);
});

test("remote source collector never retries uncertain delivery or accepts inconsistent receipts", async () => {
  let shouldFail = true;
  const submissions = [];
  const collector = ProtectionClient.connectEventCollector({
    ...config, origin: "https://platform.example.invalid", fetch: async (url, options) => {
      const headers = new Headers(options.headers);
      assert.equal(headers.get("Authorization"), null);
      assert.equal(headers.get("X-Forgedan-Source-Token"), sourceToken);
      submissions.push(JSON.parse(options.body));
      if (shouldFail) throw Error("Synthetic connection failure");
      return json({ ...response(submissions[0].events), counts: { accepted: 1 } });
    },
  });
  const event = collector.taskStarted("start");
  await assert.rejects(collector.submit([event]), { kind: "network" });
  assert.equal(submissions.length, 1);
  shouldFail = false;
  await assert.rejects(collector.submit([event]), { kind: "protocol" });
  assert.equal(submissions.length, 2);
  assert.deepEqual(submissions[0], submissions[1]);
});


test("explicit span observer captures real callback outcomes without sending anything", async () => {
  const source = ProtectionClient.connectEventCollector({
    ...config, fetch: async () => { throw Error("No network request expected"); },
  });
  const events = [];
  const actual = await source.observeSpan(events, {
    startedEventId: "start-1", outcomeEventId: "end-1", spanId: "model-1", operation: "model",
  }, async () => "Local result");
  assert.equal(actual, "Local result");
  await assert.rejects(source.observeSpan(events, {
    startedEventId: "start-2", outcomeEventId: "end-2", spanId: "model-2", operation: "model",
  }, async () => { throw Error("private failure"); }), /private failure/);
  assert.deepEqual(events.map(event => event.attributes.status), ["started", "completed", "started", "failed"]);
  assert.ok(!JSON.stringify(events).includes("private failure"));
});


const provisioned = {
  origin: process.env.FORGEDAN_TEST_PLATFORM_ORIGIN,
  projectId: process.env.FORGEDAN_TEST_PLATFORM_PROJECT_ID,
  sourceId: process.env.FORGEDAN_TEST_PLATFORM_SOURCE_ID,
  sourceToken: process.env.FORGEDAN_TEST_PLATFORM_SOURCE_TOKEN,
  taskId: process.env.FORGEDAN_TEST_PLATFORM_TASK_ID,
};
const provisionedCriterion = process.env.FORGEDAN_TEST_PLATFORM_CRITERION_ID;
test("optional real source-only v2 HTTP platform integration", {
  skip: !Object.values(provisioned).every(Boolean) || !provisionedCriterion,
}, async () => {
  const prefix = "sdk-" + randomUUID();
  const host = ProtectionClient.connectEventCollector({
    ...provisioned, sessionId: prefix + "-session", traceId: prefix + "-trace",
  });
  const events = [host.taskStarted(prefix + "-start")];
  const output = await host.observeSpan(events, {
    startedEventId: prefix + "-model-start", outcomeEventId: prefix + "-model-end",
    spanId: prefix + "-span", operation: "model",
  }, async () => "Actual synthetic host output");
  // A declared success is not independent evidence of the configured CI run.
  const claim = host.claim(prefix + "-claim", {
    criterionId: provisionedCriterion, asserted: "completed",
  });
  events.push(claim, host.artifactObserved(prefix + "-artifact", {
    artifactId: prefix + "-draft", sha256: createHash("sha256").update(output).digest("hex"),
  }), host.taskEnded(prefix + "-end"));
  assert.equal((await host.submit(events)).counts.accepted, events.length);
  assert.equal((await host.submit(events)).counts.duplicate, events.length);
  const changed = host.claim(prefix + "-claim", {
    criterionId: provisionedCriterion, asserted: "failed", occurredAt: claim.occurred_at,
  });
  assert.equal((await host.submit([changed])).counts.conflict, 1);
  const unknown = ProtectionClient.connectEventCollector({
    ...provisioned, taskId: prefix + "-unknown-task",
  });
  assert.equal((await unknown.submit([unknown.taskStarted(prefix + "-unknown")])).counts.rejected, 1);
  const denied = ProtectionClient.connectEventCollector({
    ...provisioned, sourceToken: "synthetic-invalid-source-token-000000000000",
  });
  await assert.rejects(denied.submit([denied.taskStarted(prefix + "-denied")]), { kind: "http" });
});
