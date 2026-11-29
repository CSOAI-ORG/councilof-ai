import assert from "node:assert/strict";
import { describe, it } from "vitest";
import { createPrivateRevision, decodePrivateRevision, MAX_BENCHMARK_BYTES, MAX_REVISION_BYTES, PAIRED_METHOD, previewPairedForecast, reopenPrivateRevision, sha256Text } from "./research-experiment-revision.mjs";

const now = Date.parse("2026-11-25T02:30:00Z");
function projection() {
  return {
    schema: "csoai.councilos-eat-research-commons/0.1", state: "FREE_DISCOVERY_ONLY",
    source: { url: "https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/auto-eat-feed/public/interop/auto-eat/research-commons.json", branch_isolate: "auto-eat-feed", observed_at: "2026-11-25T02:28:03Z", read_at: "2026-11-25T02:29:00Z", freshness: "FRESH", signature_verification: "NOT_PERFORMED", independent_source_verification: false, source_sha256: "a".repeat(64) },
    coverage: { full_global_coverage: false, repositories_checked: 1, repositories_observed: 1, repositories_uncheckable: 0 },
    pathways: { independent_human_approval_issued: false, model_or_tool_execution_performed: false, endorsement_or_certification: false, source_evidence_copies_redistributed: false, fee_for_this_read: 0 },
    repositories: [{ repository: "example/research", observed_source_revision: "b".repeat(40), source_declared_license: null, status: "SOURCE_METADATA_OBSERVED", project_role: "evaluation", candidate_experiment: "REPLAY", licence_review: "REQUIRED", human_reviewer_state: "UNASSIGNED", independent_validation: "NOT_PERFORMED" }],
  };
}
const input = { role: "researcher", question: "Synthetic yes/no question?", baseline: "Fixed reference", candidate: "Synthetic candidate", metric: "paired_brier", direction: "at_most", threshold: 0.25, sampleSize: 1 };
const dataset = (): any => ({ question: input.question, cases: [{ id: "case-1", source: "synthetic:fixture", outcome: 1, reference: 0.5, candidate: 0.75 }] });
const make = (raw: string | null = JSON.stringify(dataset()), changes: Record<string, unknown> = {}, predecessor: string | null = null, clock = now) => createPrivateRevision(projection(), "example/research", { ...input, ...changes }, raw, predecessor, clock);
async function rewrite(fileText: string, mutate: (payload: any) => void) {
  const file = JSON.parse(fileText), payload = JSON.parse(file.revision_text);
  mutate(payload); file.revision_text = JSON.stringify(payload); file.revision_sha256 = await sha256Text(file.revision_text);
  return JSON.stringify(file);
}

describe("local experiment revision integrity", () => {
  it("binds method, source, comparators and exact forecast text while retaining false authority", async () => {
    const raw = JSON.stringify(dataset(), null, 2) + "\n", saved = await make(raw);
    assert.equal(saved.payload.benchmark_input_text, raw);
    assert.deepEqual(saved.payload.method, PAIRED_METHOD);
    assert.equal(saved.payload.draft.schema, "csoai.experiment-studio-draft/0.2");
    assert.equal(saved.payload.draft.source.revision, "b".repeat(40));
    for (const key of ["execute_authorized", "publication_authorized", "gspc_admitted", "independently_verified"]) assert.equal(saved.payload.draft[key], false);
    assert.equal(saved.sha256, await sha256Text(saved.revisionText));
  });
  it("reopens and redownloads its exact original UTF-8 file bytes", async () => {
    const saved = await make(), reopened = await reopenPrivateRevision(saved.fileText);
    assert.equal(reopened.fileText, saved.fileText); assert.equal(reopened.sha256, saved.sha256);
    assert.deepEqual(reopened.payload, saved.payload);
  });
  it("retains reformatted outer file bytes without rewriting its digest-bound payload", async () => {
    const saved = await make(), file = JSON.parse(saved.fileText);
    const text = JSON.stringify({ revision_sha256: file.revision_sha256, revision_text: file.revision_text, schema: file.schema }, null, 4) + "\r\n";
    assert.equal((await reopenPrivateRevision(text)).fileText, text);
  });
  it("creates a successor while the prior revision and caller input remain unchanged", async () => {
    const first = await make(), original = first.fileText, before = JSON.stringify(input);
    const second = await make(JSON.stringify(dataset()), { candidate: "Amended candidate" }, first.sha256);
    assert.equal(second.payload.predecessor_sha256, first.sha256); assert.notEqual(second.sha256, first.sha256);
    assert.equal(first.fileText, original); assert.equal(JSON.stringify(input), before);
    assert.equal((await reopenPrivateRevision(original)).sha256, first.sha256);
  });
  it("reopens historical metadata but requires a fresh eligible source for a successor", async () => {
    const saved = await make(); assert.equal((await reopenPrivateRevision(saved.fileText)).payload.draft.source.observed_at, "2026-11-25T02:28:03Z");
    await assert.rejects(make(JSON.stringify(dataset()), {}, saved.sha256, now + 3 * 86400000), /freshness/);
    await assert.rejects(createPrivateRevision(projection(), "unlisted/repo", input, JSON.stringify(dataset()), saved.sha256, now), /observed source/);
  });
  it("holds a changed payload under the original digest", async () => {
    const file = JSON.parse((await make()).fileText); file.revision_text = file.revision_text.replace("Synthetic candidate", "Changed candidate");
    await assert.rejects(reopenPrivateRevision(JSON.stringify(file)), /digest mismatch/);
  });
  it("holds a changed digest", async () => {
    const file = JSON.parse((await make()).fileText); file.revision_sha256 = "0".repeat(64);
    await assert.rejects(reopenPrivateRevision(JSON.stringify(file)), /digest mismatch/);
  });
  for (const key of ["execute_authorized", "publication_authorized", "gspc_admitted", "independently_verified"]) {
    it("rejects rehashed authority field " + key, async () => {
      await assert.rejects(reopenPrivateRevision(await rewrite((await make()).fileText, p => { p.draft[key] = true; })), /authority/);
    });
  }
  for (const [name, mutate] of [
    ["claimed reviewer", p => { p.draft.human_review = "APPROVED"; }],
    ["altered method", p => { p.method.metric = "other"; }],
    ["missing method", p => { p.method = null; }],
    ["changed source pin", p => { p.method.scorer_sha256 = "c".repeat(64); }],
    ["source URL", p => { p.draft.source.url = "javascript:alert(1)"; }],
    ["result field", p => { p.result = { candidate: 0 }; }],
    ["changed gates", p => { p.draft.gates = []; }],
    ["invalid predecessor", p => { p.predecessor_sha256 = "not-a-digest"; }],
  ] as Array<[string, (payload: any) => void]>) {
    it("rejects rehashed " + name, async () => { await assert.rejects(reopenPrivateRevision(await rewrite((await make()).fileText, mutate))); });
  }
  it("rejects an unknown outer field", async () => {
    const file = JSON.parse((await make()).fileText); file.approved = true;
    await assert.rejects(reopenPrivateRevision(JSON.stringify(file)), /saved private revision/);
  });
  it("keeps ordinary plan schema and fields compatible", async () => {
    const saved = await make(null, { metric: "recall", direction: "at_least", threshold: 0.95, sampleSize: 30 });
    assert.equal(saved.payload.draft.schema, "csoai.experiment-studio-draft/0.1");
    assert.equal(saved.payload.draft.planned_sample_size, 30);
    assert.equal(saved.payload.method, null); assert.equal(saved.payload.benchmark_input_text, null);
    assert.equal((await reopenPrivateRevision(saved.fileText)).fileText, saved.fileText);
  });
  it("requires exact question and case-count agreement with the saved plan", async () => {
    await assert.rejects(make(JSON.stringify({ ...dataset(), question: "A different question?" })), /exactly match/);
    await assert.rejects(make(JSON.stringify(dataset()), { sampleSize: 2 }), /case count/);
  });
  it("shows zero complete pairs and missing fields without manufacturing a score", () => {
    const data = dataset(); data.cases[0] = { ...data.cases[0], outcome: null, candidate: null };
    const result = previewPairedForecast(JSON.stringify(data));
    assert.equal(result.total, 1); assert.equal(result.paired, 0); assert.equal(result.excluded, 1);
    assert.deepEqual(result.rows[0].missing, ["outcome", "candidate"]); assert.equal(Object.hasOwn(result, "score"), false);
  });
  it("preserves raw case IDs and rejects only exact duplicate IDs", () => {
    const data = dataset(); data.cases = ["A", " A ", "a", "é", "e\u0301"].map(id => ({ ...data.cases[0], id }));
    assert.deepEqual(previewPairedForecast(JSON.stringify(data)).rows.map(r => r.id), ["A", " A ", "a", "é", "e\u0301"]);
    data.cases.push(data.cases[0]); assert.throws(() => previewPairedForecast(JSON.stringify(data)), /unique text ID/);
  });
  it("rejects omitted, Boolean and numeric-string values while explicit null remains admissible", () => {
    for (const value of [undefined, true, "0.5", -0.1, 1.1]) {
      const data = dataset(); data.cases[0].candidate = value;
      assert.throws(() => previewPairedForecast(JSON.stringify(data)), /probabilities/);
    }
    const data = dataset(); data.cases[0].outcome = false;
    assert.throws(() => previewPairedForecast(JSON.stringify(data)), /outcome/);
  });
  it("accepts 1,000 cases with a 20-row preview and rejects a 1,001st", () => {
    const data = dataset(); data.cases = Array.from({ length: 1000 }, (_, i) => ({ ...data.cases[0], id: "synthetic-" + i }));
    const preview = previewPairedForecast(JSON.stringify(data)); assert.equal(preview.total, 1000); assert.equal(preview.rows.length, 20);
    data.cases.push({ ...data.cases[0], id: "one-too-many" }); assert.throws(() => previewPairedForecast(JSON.stringify(data)), /1,000/);
  });
  it("enforces the input bound in UTF-8 bytes rather than UTF-16 length", () => {
    const text = JSON.stringify({ ...dataset(), notes: "😀".repeat(MAX_BENCHMARK_BYTES / 4) });
    assert.ok(text.length < MAX_BENCHMARK_BYTES); assert.throws(() => previewPairedForecast(text), /512 KiB/);
  });
  it("reimports a maximum-size input even after two layers of JSON escaping", async () => {
    const base = { ...dataset(), notes: "" }, budget = MAX_BENCHMARK_BYTES - new TextEncoder().encode(JSON.stringify(base)).length;
    base.notes = "\\".repeat(Math.floor(budget / 2)) + (budget % 2 ? "x" : "");
    const text = JSON.stringify(base); assert.equal(new TextEncoder().encode(text).length, MAX_BENCHMARK_BYTES);
    const saved = await make(text); assert.ok(new TextEncoder().encode(saved.fileText).length <= MAX_REVISION_BYTES);
    assert.equal((await reopenPrivateRevision(saved.fileText)).payload.benchmark_input_text, text);
    assert.throws(() => previewPairedForecast(text + " "), /512 KiB/);
  });
  it("bounds whole revision bytes before parsing and refuses invalid UTF-8", async () => {
    await assert.rejects(reopenPrivateRevision("x".repeat(MAX_REVISION_BYTES + 1)), /too large/);
    assert.throws(() => decodePrivateRevision(new Uint8Array(MAX_REVISION_BYTES + 1)), /too large/);
    assert.throws(() => decodePrivateRevision(new Uint8Array([0xc3, 0x28])), /valid UTF-8/);
    const saved = await make(); assert.equal(decodePrivateRevision(new TextEncoder().encode(saved.fileText)), saved.fileText);
  });
  it("retains a UTF-8 BOM and all original file bytes on accepted reopen", async () => {
    const original = "\uFEFF" + (await make()).fileText;
    const decoded = decodePrivateRevision(new TextEncoder().encode(original));
    assert.equal(decoded, original);
    const reopened = await reopenPrivateRevision(decoded);
    assert.deepEqual(new TextEncoder().encode(reopened.fileText), new TextEncoder().encode(original));
  });
  it("rejects lone surrogate text before hashing rather than hashing replacement bytes", async () => {
    for (const text of ["\uD800", "\uD801", "\uDC00", "prefix\uD800suffix"]) await assert.rejects(sha256Text(text), /well-formed Unicode/);
    assert.equal((await sha256Text("valid 😀 Unicode")).length, 64);
    const file = JSON.parse((await make()).fileText); file.revision_text += "\uD800";
    await assert.rejects(reopenPrivateRevision(JSON.stringify(file)), /well-formed Unicode/);
    await assert.rejects(make(JSON.stringify(dataset()), { candidate: "bad\uD800" }), /well-formed Unicode/);
    const data = dataset(); data.cases[0].id = "\uD800";
    assert.throws(() => previewPairedForecast(JSON.stringify(data)), /well-formed Unicode/);
  });
});
