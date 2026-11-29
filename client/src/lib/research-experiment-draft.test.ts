// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { webcrypto } from "node:crypto";
import { Blob as NodeBlob } from "node:buffer";
import { TextDecoder, TextEncoder } from "node:util";
import ResearchExperimentDraft from "../components/ResearchExperimentDraft";
import { createResearchDraft, validateResearchProjection } from "./research-experiment-draft.mjs";
import { createPrivateRevision, MAX_REVISION_BYTES } from "./research-experiment-revision.mjs";

const clock = Date.parse("2026-11-25T02:30:00Z");
function fixture() {
  return {
    schema: "csoai.councilos-eat-research-commons/0.1", state: "FREE_DISCOVERY_ONLY",
    source: { url: "https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/auto-eat-feed/public/interop/auto-eat/research-commons.json",
      branch_isolate: "auto-eat-feed", observed_at: "2026-11-25T02:28:03Z", read_at: "2026-11-25T02:29:00Z",
      freshness: "FRESH", signature_verification: "NOT_PERFORMED", independent_source_verification: false, source_sha256: "a".repeat(64) },
    coverage: { full_global_coverage: false, repositories_checked: 2, repositories_observed: 1, repositories_uncheckable: 1 },
    pathways: { independent_human_approval_issued: false, model_or_tool_execution_performed: false, endorsement_or_certification: false, source_evidence_copies_redistributed: false, fee_for_this_read: 0 },
    repositories: [
      { repository: "open-policy-agent/opa", observed_source_revision: "b".repeat(40), source_declared_license: "Apache-2.0", status: "SOURCE_METADATA_OBSERVED", project_role: "policy_engine", candidate_experiment: "DENY_EXPIRY", licence_review: "REQUIRED", human_reviewer_state: "UNASSIGNED", independent_validation: "NOT_PERFORMED" },
      { repository: "example/unknown", observed_source_revision: null, source_declared_license: null, status: "SOURCE_UNCHECKABLE", project_role: "evaluation", candidate_experiment: "REPLAY", licence_review: "REQUIRED", human_reviewer_state: "UNASSIGNED", independent_validation: "NOT_PERFORMED" }
    ]
  };
}
const input = { role:"researcher", question:"Does revocation fail closed?", baseline:"Existing policy", candidate:"Pinned candidate policy", metric:"recall", direction:"at_least", threshold:0.95, sampleSize:30 };
describe("private experiment draft from research commons", () => {
  it("retains observed candidates and unknown denominator", () => {
    const result=validateResearchProjection(fixture(),clock);
    expect(result.candidates).toHaveLength(1); expect(result.uncheckable).toBe(1);
  });
  it("binds the draft to source bytes, revision and explicit non-authority", () => {
    const draft=createResearchDraft(fixture(),"open-policy-agent/opa",input,clock);
    expect(draft.source.revision).toBe("b".repeat(40)); expect(draft.source.snapshot_sha256).toBe("a".repeat(64));
    expect(draft).toMatchObject({visibility:"private",classification:"PROPOSED",test_state:"NOT_RUN",method:"NOT_FROZEN",human_review:"UNASSIGNED",execute_authorized:false,publication_authorized:false,gspc_admitted:false,independently_verified:false,planned_sample_size:30});
  });
  it("refuses drafting from unknown or unlisted source", () => {
    for (const name of ["example/unknown","unlisted/repo"]) expect(()=>createResearchDraft(fixture(),name,input,clock)).toThrow();
  });
  const invalids: [string,(p:ReturnType<typeof fixture>)=>void][] = [
    ["held",p=>p.state="UNCHECKABLE"],["signature",p=>p.source.signature_verification="VALID"],
    ["stale",p=>p.source.observed_at="2020-01-01T00:00:00Z"],["future",p=>p.source.read_at="2099-01-01T00:00:00Z"],
    ["digest",p=>p.source.source_sha256="fake"],["origin",p=>p.source.url="https://example.com"],
    ["coverage",p=>p.coverage.repositories_observed++],["human",p=>p.pathways.independent_human_approval_issued=true],
    ["execution",p=>p.pathways.model_or_tool_execution_performed=true],["fee",p=>p.pathways.fee_for_this_read=1],
    ["duplicate",p=>p.repositories[1]=p.repositories[0]],["revision",p=>p.repositories[0].observed_source_revision="fake"],
    ["path",p=>p.repositories[0].repository="evil/../test"],["review",p=>p.repositories[0].human_reviewer_state="APPROVED"],
    ["unknown claims revision",p=>p.repositories[0].status="SOURCE_UNCHECKABLE"]
  ];
  for(const [name,mutate] of invalids) it("rejects "+name,()=>{const p=fixture();mutate(p);expect(()=>validateResearchProjection(p,clock)).toThrow()});
  for(const [name,patch] of Object.entries({authority:{execute_authorized:true},threshold:{threshold:1.1},sample:{sampleSize:0},empty:{question:""},role:{role:"owner"},direction:{direction:"unknown"}}))
    it("rejects draft "+name,()=>expect(()=>createResearchDraft(fixture(),"open-policy-agent/opa",{...input,...patch},clock)).toThrow());
  it("rechecks freshness at export time",()=>expect(()=>createResearchDraft(fixture(),"open-policy-agent/opa",input,clock+3*86400000)).toThrow());
});

// Constructed boundary controls only, never empirical observations.
it("accepts the 25-source projection and holds a 26th source",()=>{
  const p=fixture();
  p.repositories=Array.from({length:25},(_,i)=>({...p.repositories[0],repository:"example/repo"+i}));
  p.coverage.repositories_checked=25;p.coverage.repositories_observed=25;p.coverage.repositories_uncheckable=0;
  expect(validateResearchProjection(p,clock).candidates).toHaveLength(25);
  p.repositories.push({...p.repositories[0],repository:"example/repo25"});
  p.coverage.repositories_checked=26;p.coverage.repositories_observed=26;
  expect(()=>validateResearchProjection(p,clock)).toThrow();
});

describe("private revision file journey", () => {
  let container: HTMLDivElement, root: Root, downloads: NodeBlob[], pending: Promise<ArrayBuffer>[];
  async function settle() {
    for (let i = 0; i < 4; i++) { await Promise.resolve(); await Promise.all(pending); }
  }
  function control(labelText: string) {
    const label = Array.from(container.querySelectorAll("label")).find(el => el.textContent?.startsWith(labelText));
    const element = label?.querySelector("input,textarea,select");
    if (!element) throw Error("Missing control: " + labelText);
    return element as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
  }
  async function setControl(label: string, value: string) {
    const element = control(label), proto = element instanceof HTMLSelectElement ? HTMLSelectElement.prototype : element instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    await act(async () => {
      Object.getOwnPropertyDescriptor(proto, "value")!.set!.call(element, value);
      element.dispatchEvent(new Event(element instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
      await settle();
    });
  }
  function button(text: string) {
    const element = Array.from(container.querySelectorAll("button")).find(el => el.textContent === text);
    if (!element) throw Error("Missing button: " + text);
    return element;
  }
  async function click(text: string) { await act(async () => { button(text).click(); await settle(); }); }
  async function fillPlan() {
    await setControl("Source revision", "open-policy-agent/opa");
    await setControl("Research question", input.question);
    await setControl("Baseline", input.baseline);
    await setControl("Candidate", input.candidate);
  }
  async function importFile(file: { size: number; type?: string; arrayBuffer: () => Promise<ArrayBuffer> }) {
    const element = control("Reopen private revision JSON");
    Object.defineProperty(element, "files", { configurable: true, value: [file] });
    await act(async () => { element.dispatchEvent(new Event("change", { bubbles: true })); await settle(); });
  }
  beforeEach(async () => {
    vi.useFakeTimers(); vi.setSystemTime(clock);
    downloads = []; pending = [];
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    vi.stubGlobal("TextEncoder", TextEncoder); vi.stubGlobal("TextDecoder", TextDecoder); vi.stubGlobal("Blob", NodeBlob);
    vi.stubGlobal("crypto", { subtle: { digest: vi.fn((algorithm: any, data: any) => { const result = webcrypto.subtle.digest(algorithm, data); pending.push(result); return result; }) } });
    vi.stubGlobal("URL", { createObjectURL: (blob: NodeBlob) => { downloads.push(blob); return "blob:synthetic-local-download"; }, revokeObjectURL: vi.fn() });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, text: async () => JSON.stringify(fixture()) })));
    container = document.createElement("div"); document.body.appendChild(container); root = createRoot(container);
    await act(async () => { root.render(createElement(ResearchExperimentDraft)); await settle(); });
  });
  afterEach(async () => {
    await act(async () => { root.unmount(); vi.runOnlyPendingTimers(); });
    container.remove(); vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers();
  });
  it("saves a revision and invalidates its cache when the user edits", async () => {
    await fillPlan(); await click("Save private revision");
    expect(downloads).toHaveLength(1); const original = await downloads[0].text();
    const first = JSON.parse(original); expect(button("Download unchanged revision")).toBeTruthy();
    await setControl("Candidate", "Edited candidate");
    expect(container.textContent).not.toContain("Download unchanged revision");
    await click("Save successor revision");
    const second = JSON.parse(await downloads[1].text());
    expect(JSON.parse(second.revision_text).predecessor_sha256).toBe(first.revision_sha256);
    expect(second.revision_sha256).not.toBe(first.revision_sha256); expect(await downloads[0].text()).toBe(original);
  });
  it("does not resurrect a stale save after an edit during hashing", async () => {
    await fillPlan(); let release!: (value: ArrayBuffer) => void;
    (globalThis.crypto.subtle.digest as any).mockImplementationOnce(() => new Promise<ArrayBuffer>(resolve => { release = resolve; }));
    await click("Save private revision"); await setControl("Candidate", "Newer edit");
    await act(async () => { release(new Uint8Array(32).buffer); await settle(); });
    expect(downloads).toHaveLength(0); expect(container.textContent).not.toContain("Download unchanged revision");
    expect(control("Candidate").value).toBe("Newer edit");
  });
  it("leaves the existing form and saved revision intact after an invalid import", async () => {
    await fillPlan(); await click("Save private revision"); const original = await downloads[0].text();
    await importFile({ size: 8, type: "application/json", arrayBuffer: async () => new TextEncoder().encode("not json").buffer });
    expect(control("Research question").value).toBe(input.question); expect(control("Source revision").value).toBe("open-policy-agent/opa");
    await click("Download unchanged revision"); expect(await downloads[1].text()).toBe(original);
  });
  it("checks file size before reading bytes and preserves the current draft on refusal", async () => {
    await fillPlan(); const read = vi.fn(async () => new ArrayBuffer(0));
    await importFile({ size: MAX_REVISION_BYTES + 1, arrayBuffer: read });
    expect(read).not.toHaveBeenCalled(); expect(control("Research question").value).toBe(input.question); expect(container.textContent).toContain("too large");
  });
  it("keeps an edit made while an older file import is pending", async () => {
    await fillPlan(); const saved = await createPrivateRevision(fixture(), "open-policy-agent/opa", input, null, null, clock);
    let release!: (value: ArrayBuffer) => void;
    await importFile({ size: saved.fileText.length, arrayBuffer: () => new Promise(resolve => { release = resolve; }) });
    await setControl("Candidate", "Edit after import started");
    await act(async () => { release(new TextEncoder().encode(saved.fileText).buffer); await settle(); });
    expect(control("Candidate").value).toBe("Edit after import started"); expect(container.textContent).not.toContain("Download unchanged revision");
  });
  it("reopens historical forecasts while source is unavailable and preserves exact BOM bytes", async () => {
    const pairedInput = { ...input, question: "Synthetic historical question?", metric: "paired_brier", direction: "at_most", threshold: 0.25, sampleSize: 1 };
    const raw = JSON.stringify({ question: pairedInput.question, cases: [{ id: "historical-case", source: "synthetic:fixture", outcome: null, reference: 0.5, candidate: 0.5 }] });
    const saved = await createPrivateRevision(fixture(), "open-policy-agent/opa", pairedInput, raw, null, clock);
    await act(async () => { root.unmount(); });
    root = createRoot(container); vi.setSystemTime(clock + 7 * 86400000); vi.mocked(fetch).mockRejectedValue(new Error("Synthetic unavailable source"));
    await act(async () => { root.render(createElement(ResearchExperimentDraft)); await settle(); });
    const original = "\uFEFF" + saved.fileText, buffer = new TextEncoder().encode(original);
    await importFile({ size: buffer.byteLength, type: "image/png", arrayBuffer: async () => buffer.buffer });
    expect(container.textContent).toContain("Saved baseline: " + input.baseline); expect(container.textContent).toContain("Saved candidate: " + input.candidate);
    expect(container.textContent).toContain("Saved metric: paired brier"); expect(container.textContent).toContain("1 cases · 0 complete pairs · 1 excluded");
    expect(container.textContent).toContain("Research source unavailable"); expect(container.querySelector("form")).toBeNull();
    await click("Download unchanged revision"); expect(await downloads[0].text()).toBe(original);
  });
});
