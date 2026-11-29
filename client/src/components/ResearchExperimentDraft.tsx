import { useEffect, useRef, useState } from "react";
import { createResearchDraft, validateResearchProjection } from "@/lib/research-experiment-draft.mjs";
import { createPrivateRevision, decodePrivateRevision, MAX_REVISION_BYTES, previewPairedForecast, reopenPrivateRevision, revisionDraftInput } from "@/lib/research-experiment-revision.mjs";

const field = "mt-1 min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:ring-2 focus:ring-emerald-700";
const initial = { role: "researcher", question: "", baseline: "", candidate: "", metric: "recall", direction: "at_least", threshold: "0.95", sampleSize: "30" };

export default function ResearchExperimentDraft() {
  const [projection, setProjection] = useState<unknown>(null);
  const [state, setState] = useState<"loading" | "ready" | "held">("loading");
  const [repository, setRepository] = useState("");
  const [input, setInput] = useState(initial);
  const [message, setMessage] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [benchmarkText, setBenchmarkText] = useState("");
  const [revision, setRevision] = useState<Awaited<ReturnType<typeof reopenPrivateRevision>> | null>(null);
  const [predecessor, setPredecessor] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  useEffect(() => {
    const controller = new AbortController();
    let alive = true;
    generation.current++; setBusy(false);
    setProjection(null); setRepository(""); setMessage(""); setState("loading");
    const timer = window.setTimeout(() => controller.abort(), 10000);
    (async () => {
      try {
        const response = await fetch("/api/research-commons", {
          method: "GET", credentials: "omit", signal: controller.signal,
          redirect: "error", headers: { accept: "application/json" },
        });
        if (!response.ok) throw Error("Research source unavailable");
        const raw = await response.text();
        if (raw.length > 100000) throw Error("Oversized source projection");
        const value: unknown = JSON.parse(raw);
        validateResearchProjection(value);
        if (alive) { setProjection(value); setState("ready"); }
      } catch {
        if (alive) setState("held");
      } finally { window.clearTimeout(timer); }
    })();
    return () => { alive = false; generation.current++; window.clearTimeout(timer); controller.abort(); };
  }, [attempt]);
  let source: ReturnType<typeof validateResearchProjection> | null = null;
  if (state === "ready") {
    try { source = validateResearchProjection(projection); } catch { /* expired or invalid; hold */ }
  }
  const selected = source?.candidates.find((r) => r.repository === repository);
  const paired = input.metric === "paired_brier";
  let preview: ReturnType<typeof previewPairedForecast> | null = null;
  let previewError = "";
  if (paired && benchmarkText) {
    try {
      preview = previewPairedForecast(benchmarkText);
      if (preview.question !== input.question) previewError = "The JSON question must exactly match the research question.";
    } catch (error) { previewError = error instanceof Error ? error.message : "Check the forecast JSON."; }
  }
  const invalidate = () => {
    generation.current++; setRevision(null); setMessage(""); setBusy(false);
  };
  const change = (name: keyof typeof initial, value: string) => {
    invalidate();
    setInput((old) => name === "metric" && value === "paired_brier"
      ? { ...old, metric: value, direction: "at_most", threshold: "0.25" }
      : { ...old, [name]: value });
  };
  function downloadText(text: string, filename: string) {
    const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function plannedInput() {
    if (!input.threshold.trim() || (!paired && !input.sampleSize.trim())) throw Error("Enter threshold and sample size.");
    if (paired && (!preview || previewError)) throw Error(previewError || "Supply forecast JSON and check the preview.");
    return { ...input, threshold: Number(input.threshold), sampleSize: paired ? preview!.total : Number(input.sampleSize) };
  }
  function download() {
    try {
      const draft = createResearchDraft(projection, repository, plannedInput());
      downloadText(JSON.stringify(draft, null, 2) + "\n", "csoai-private-experiment-draft.json");
      setMessage("Local draft download requested. No experiment or submission was executed.");
    } catch { setMessage("Draft not created. Check the required fields, source freshness, threshold and planned sample size."); }
  }
  async function saveRevision() {
    if (revision) {
      downloadText(revision.fileText, "csoai-private-revision-" + revision.sha256.slice(0, 12) + ".json");
      setMessage("The unchanged saved revision download was requested."); return;
    }
    const ticket = ++generation.current; setBusy(true);
    try {
      const saved = await createPrivateRevision(projection, repository, plannedInput(), paired ? benchmarkText : null, predecessor);
      if (ticket !== generation.current) return;
      setRevision(saved); setPredecessor(saved.sha256);
      downloadText(saved.fileText, "csoai-private-revision-" + saved.sha256.slice(0, 12) + ".json");
      setMessage("Local revision download requested. Keep this file to reopen it; edits create a successor.");
    } catch (error) {
      if (ticket === generation.current) setMessage(error instanceof Error ? error.message : "Revision could not be saved.");
    } finally { if (ticket === generation.current) setBusy(false); }
  }
  async function reopen(file: File) {
    const ticket = ++generation.current; setBusy(true);
    try {
      if (file.size > MAX_REVISION_BYTES) throw Error("Private revision file is too large (maximum 2,162,688 bytes).");
      const loaded = await reopenPrivateRevision(decodePrivateRevision(await file.arrayBuffer()));
      if (ticket !== generation.current) return;
      // Only a fully checked import replaces the current draft and cached file.
      setInput(revisionDraftInput(loaded)); setRepository(loaded.payload.draft.source.repository);
      setBenchmarkText(loaded.payload.benchmark_input_text ?? "");
      setRevision(loaded); setPredecessor(loaded.sha256);
      setMessage("Local revision reopened. Its digest checks file consistency; source authenticity and approval remain unverified.");
    } catch (error) {
      if (ticket === generation.current) setMessage(error instanceof Error ? error.message : "Revision could not be reopened. Your current draft is unchanged.");
    } finally { if (ticket === generation.current) setBusy(false); }
  }
  return (
    <section aria-labelledby="research-experiment-heading" className="mt-6 rounded-2xl border border-emerald-800/20 bg-white p-5 shadow-sm">
      <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">Research to action · private draft</p>
      <h3 id="research-experiment-heading" className="mt-1 text-lg font-semibold text-slate-950">Plan your own AI experiment</h3>
      <p className="mt-2 text-sm leading-relaxed text-slate-700">Choose a research source, define a comparison and download a local draft or revision file. Reopen a saved revision below. Files stay in this tab and your downloads; this form does not upload, run or sign them. Do not enter personal data, confidential material or credentials.</p>
      <div className="mt-4 rounded-lg border border-slate-200 p-3">
        <label className="block text-sm font-medium">Reopen private revision JSON
          <input className="mt-2 block max-w-full text-sm" type="file" accept=".json,application/json" onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ""; if (file) void reopen(file); }} />
        </label>
        <p className="mt-2 text-xs text-slate-600">A saved revision includes a digest. Older plan-only downloads have no digest and cannot be reopened here. Historical metadata can be viewed offline; a changed revision requires a current eligible source.</p>
        {revision && <div className="mt-3 min-w-0 text-sm text-slate-700">
          <p className="font-medium">Saved question: {revision.payload.draft.question}</p>
          <p>Saved baseline: {revision.payload.draft.baseline}</p>
          <p>Saved candidate: {revision.payload.draft.candidate}</p>
          <p>Saved metric: {revision.payload.draft.metric.replaceAll("_", " ")} · {revision.payload.draft.direction.replaceAll("_", " ")} {revision.payload.draft.threshold} · planned cases {revision.payload.draft.planned_sample_size}</p>
          {revision.preview && <p>Saved forecast: {revision.preview.total} cases · {revision.preview.paired} complete pairs · {revision.preview.excluded} excluded for missing values.</p>}
          <p className="break-all text-xs">Revision digest: {revision.sha256}</p>
          <p className="break-all text-xs">Saved source: {revision.payload.draft.source.repository} at {revision.payload.draft.source.revision}, observed {revision.payload.draft.source.observed_at}. Historical metadata, not a new source check.</p>
          <p className="break-all text-xs">Predecessor: {revision.payload.predecessor_sha256 ?? "First local revision"}</p>
          <button type="button" disabled={busy} className="mt-2 min-h-11 font-semibold text-emerald-900 underline" onClick={() => void saveRevision()}>Download unchanged revision</button>
        </div>}
        <p role="status" aria-live="polite" className="mt-2 text-sm text-slate-700">{busy ? "Checking local revision…" : message}</p>
      </div>
      {state === "loading" && <p role="status" className="mt-4 text-sm text-slate-600">Checking research source…</p>}
      {state !== "loading" && !source && <div className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-950" role="status">
        Research source unavailable, stale or invalid. No draft can be generated from an uncheckable source.
        <button type="button" className="ml-2 min-h-11 font-semibold underline" onClick={() => setAttempt((n) => n + 1)}>Retry source read</button>
      </div>}
      {source && <>
        <p className="mt-3 text-xs text-slate-600">{source.candidates.length} observed source revisions · {source.uncheckable} uncheckable · observed {source.observedAt}. Source metadata only; rights and independent verification are not established.</p>
        {source.candidates.length === 0 ? <p role="status" className="mt-3 text-sm text-slate-700">No observed source revision is available for a draft.</p> : <form className="mt-4 grid gap-4" onSubmit={(e) => { e.preventDefault(); download(); }}>
          <label className="text-sm font-medium">Source revision
            <select className={field} required value={repository} onChange={(e) => { invalidate(); setRepository(e.target.value); }}>
              <option value="">Select a source</option>
              {source.candidates.map((r) => <option key={r.repository} value={r.repository}>{r.repository}</option>)}
            </select>
          </label>
          {selected && <div className="min-w-0 rounded-lg bg-emerald-50 p-3 text-xs text-emerald-950">
            <p className="break-all">Revision: {selected.revision}</p><p>Suggested research: {selected.proposal.replaceAll("_", " ").toLowerCase()}</p><p>Declared licence: {selected.declaredLicense ?? "Unknown"} · review required</p>
          </div>}
          <label className="text-sm font-medium">Your role<select className={field} value={input.role} onChange={(e) => change("role", e.target.value)}>
            <option value="researcher">Researcher</option><option value="public">Member of the public</option><option value="sme">SME / AI deployer</option><option value="regulator">Regulator</option><option value="developer">Developer / agent operator</option><option value="reviewer">Human reviewer</option>
          </select></label>
          <label className="text-sm font-medium">Research question<textarea className={field} rows={2} maxLength={1000} required value={input.question} onChange={(e) => change("question", e.target.value)} /></label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm font-medium">Baseline<textarea className={field} rows={2} maxLength={1000} required value={input.baseline} onChange={(e) => change("baseline", e.target.value)} /></label>
            <label className="text-sm font-medium">Candidate<textarea className={field} rows={2} maxLength={1000} required value={input.candidate} onChange={(e) => change("candidate", e.target.value)} /></label>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-sm font-medium">Metric<select className={field} value={input.metric} onChange={(e) => change("metric", e.target.value)}>
              <option value="recall">Recall (0–1)</option><option value="accuracy">Accuracy (0–1)</option><option value="false_positive_rate">False positive rate (0–1)</option><option value="latency_ms">Latency (ms)</option><option value="review_time_ms">Review time (ms)</option><option value="paired_brier">Paired forecast · Brier loss (0–1)</option>
            </select></label>
            <label className="text-sm font-medium">Direction<select className={field} disabled={paired} value={input.direction} onChange={(e) => change("direction", e.target.value)}><option value="at_least">At least</option><option value="at_most">At most</option></select></label>
            <label className="text-sm font-medium">Threshold<input className={field} type="number" min="0" max={["recall","accuracy","false_positive_rate","paired_brier"].includes(input.metric)?1:undefined} step="any" required value={input.threshold} onChange={(e) => change("threshold", e.target.value)} /></label>
            {!paired && <label className="text-sm font-medium">Planned sample size<input className={field} type="number" min="1" max="10000" step="1" required value={input.sampleSize} onChange={(e) => change("sampleSize", e.target.value)} /></label>}
          </div>
          {paired && <div className="min-w-0 rounded-lg border border-emerald-800/20 p-3">
            <h4 className="font-semibold">Paired forecast template</h4>
            <p className="mt-1 text-sm text-slate-700">Use the same question as above. Each case needs an exact text ID, source, outcome (0 or 1), and reference and candidate probabilities (0–1). Use null for missing values. Both forecasts use only complete pairs. Zero complete pairs remains visible. Maximum 512 KiB and 1,000 cases.</p>
            <button type="button" className="my-2 min-h-11 text-sm font-semibold text-emerald-900 underline" onClick={() => { invalidate(); setBenchmarkText(JSON.stringify({ question: input.question, cases: [{ id: "case-1", source: "SYNTHETIC EXAMPLE — replace with your permitted source", outcome: null, reference: 0.5, candidate: 0.5 }] }, null, 2)); }}>Replace JSON with a one-case template</button>
            <label className="block text-sm font-medium">Forecast JSON<textarea className={field + " font-mono"} rows={8} maxLength={524288} spellCheck={false} value={benchmarkText} onChange={(e) => { invalidate(); setBenchmarkText(e.target.value); }} /></label>
            {previewError && <p role="alert" className="mt-2 text-sm text-amber-950">{previewError}</p>}
            {preview && <>
              <p className="mt-2 text-sm">{preview.total} cases · {preview.paired} complete pairs · {preview.excluded} excluded for missing values. Preview shows the first {preview.rows.length} IDs. IDs are preserved exactly.</p>
              <ul className="mt-2 max-h-60 overflow-auto text-xs text-slate-700">{preview.rows.map((row) => <li key={row.id} className="break-all py-1"><span className="font-mono">{row.id.length > 120 ? row.id.slice(0, 120) + "… (display shortened)" : row.id}</span> — outcome {row.outcome === null ? "missing" : row.outcome}; {row.missing.length ? "missing: " + row.missing.join(", ") : "complete pair"}</li>)}</ul>
            </>}
            <div className="mt-2 flex flex-wrap items-center gap-4 text-sm">
              <button type="button" disabled={!preview || !!previewError} className="min-h-11 font-semibold text-emerald-900 underline disabled:opacity-50" onClick={() => { downloadText(benchmarkText, "csoai-private-forecast-input.json"); setMessage("Exact forecast input download requested. Open Forecast Replay and paste its contents to run the comparison."); }}>Download comparison JSON</button>
              <a href="/benchmarks/forecast-replay/" target="_blank" rel="noopener noreferrer" className="font-semibold text-emerald-900 underline">Open Forecast Replay</a>
            </div>
            <p className="mt-2 text-xs text-slate-600">This preview does not calculate a score. Forecast Replay checks the input and exports its own result receipt.</p>
          </div>}
          <div className="flex flex-wrap gap-3">
            <button type="submit" disabled={!selected || busy || (paired && (!preview || !!previewError))} className="min-h-11 rounded-lg bg-emerald-800 px-4 py-3 font-semibold text-white disabled:opacity-50">Download private experiment draft</button>
            <button type="button" disabled={busy || (!revision && (!selected || (paired && (!preview || !!previewError))))} className="min-h-11 rounded-lg border border-emerald-800 px-4 py-3 font-semibold text-emerald-900 disabled:opacity-50" onClick={() => void saveRevision()}>{revision ? "Download saved revision" : predecessor ? "Save successor revision" : "Save private revision"}</button>
          </div>
        </form>}
      </>}
      <div className="mt-4 flex flex-wrap gap-4 text-sm">
        <a href="/him" className="font-semibold text-emerald-900 underline underline-offset-4">Discuss scope with H.I.M.</a>
        <a href="/methodology" className="font-semibold text-emerald-900 underline underline-offset-4">Read the measurement methodology</a>
      </div>
    </section>
  );
}
