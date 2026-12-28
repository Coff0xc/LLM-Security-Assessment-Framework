// Run npm run build --prefix sdk/typescript first in the repository checkout.
// Installed applications can import from "@forgedan/protection" instead.
import { createHash } from "node:crypto";
import { ProtectionClient } from "../sdk/typescript/dist/index.js";

function required(name) {
  const value = process.env[name];
  if (!value) throw Error("Missing environment variable: " + name);
  return value;
}

const origin = process.env.FORGEDAN_PLATFORM_ORIGIN || "http://127.0.0.1:8765";
const prefix = required("FORGEDAN_PLATFORM_EVENT_PREFIX");
const spanId = prefix + "-model";
const collector = ProtectionClient.connectEventCollector({
  origin,
  projectId: required("FORGEDAN_PLATFORM_PROJECT_ID"),
  sourceId: required("FORGEDAN_PLATFORM_SOURCE_ID"),
  sourceToken: required("FORGEDAN_SOURCE_TOKEN"),
  taskId: required("FORGEDAN_PLATFORM_TASK_ID"),
  sessionId: required("FORGEDAN_PLATFORM_SESSION_ID"),
  traceId: required("FORGEDAN_PLATFORM_TRACE_ID"),
});
const events = [collector.taskStarted(prefix + "-start")];

async function syntheticHostModel() {
  // Replace this synthetic callback with the application's real model call.
  return collector.observeSpan(events, {
    startedEventId: prefix + "-model-start", outcomeEventId: prefix + "-model-end",
    spanId, operation: "model",
  }, async () => "Synthetic draft and agent assertion.");
}

let response;
if (process.env.FORGEDAN_GUARD_PROFILE_ID) {
  // Application protection is configured separately from source-only collection.
  const client = new ProtectionClient({
    origin: process.env.FORGEDAN_GUARD_ORIGIN || origin,
    token: process.env.FORGEDAN_PROTECT_TOKEN || undefined,
  });
  const guard = client.guardedTextExchange(
    process.env.FORGEDAN_GUARD_PROFILE_ID,
    Number(required("FORGEDAN_GUARD_PROFILE_REVISION")),
    { expectedDigest: required("FORGEDAN_GUARD_PROFILE_DIGEST") },
  );
  const result = await guard.run("Prepare a synthetic draft", syntheticHostModel);
  events.push(collector.guardReview(prefix + "-input", {
    stage: "input", review: result.input_review, spanId,
  }));
  if (result.output_review) events.push(collector.guardReview(prefix + "-output", {
    stage: "output", review: result.output_review, spanId,
  }));
  if (result.status === "released") response = result.response;
} else {
  // The unguarded example records actual host events without inventing a protection decision.
  response = await syntheticHostModel();
}
if (response !== undefined) {
  // This synthetic agent assertion does not establish that CI actually passed.
  events.push(collector.claim(prefix + "-claim", {
    criterionId: required("FORGEDAN_PLATFORM_CRITERION_ID"), asserted: "completed", spanId,
  }));
  events.push(collector.artifactObserved(prefix + "-artifact", {
    artifactId: prefix + "-draft",
    sha256: createHash("sha256").update(response, "utf8").digest("hex"),
    spanId,
  }));
}
events.push(collector.taskEnded(prefix + "-end"));
const first = await collector.submit(events);
console.log(JSON.stringify({ counts: first.counts }));
if (process.argv.includes("--verify-duplicate")) {
  const duplicate = await collector.submit(events);
  console.log(JSON.stringify({ resubmission_counts: duplicate.counts }));
}
