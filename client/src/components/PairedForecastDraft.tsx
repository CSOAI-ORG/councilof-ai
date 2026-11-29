import { useEffect, useMemo, useRef, useState } from "react";
import {
  FORECAST_LIMITS,
  SYNTHETIC_FORECAST_TEMPLATE,
  createForecastRevision,
  exportForecastReceipt,
  exportForecastRevision,
  importForecastRevisionBytes,
  inspectForecastInput,
  reviseForecastRevision,
  runForecastRevision,
} from "@/lib/paired-forecast-revision.mjs";

type SourcePin = {
  repository: string;
  revision: string;
  snapshot_sha256: string;
  observed_at: string;
};

type Revision = Awaited<ReturnType<typeof createForecastRevision>>;
type Receipt = Awaited<ReturnType<typeof runForecastRevision>>;

const field = "mt-1 min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:ring-2 focus:ring-emerald-700";
const primaryButton = "min-h-11 rounded-lg bg-emerald-800 px-4 py-3 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50";
const secondaryButton = "min-h-11 rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50";

function requestDownload(text: string, filename: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function messageFrom(error: unknown) {
  return error instanceof Error ? error.message : "The operation could not be completed. Check the file and try again.";
}

function scoreLabel(score: number | null) {
  return score === null ? "Unavailable" : score.toFixed(4);
}

export default function PairedForecastDraft({ sourcePin, readFreshSourcePin }: {
  sourcePin: SourcePin | null;
  readFreshSourcePin: () => SourcePin;
}) {
  const [inputText, setInputText] = useState<string>(SYNTHETIC_FORECAST_TEMPLATE);
  const [revision, setRevision] = useState<Revision | null>(null);
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [actionError, setActionError] = useState("");
  const operation = useRef(0);
  const pending = useRef(false);

  useEffect(() => () => { operation.current += 1; pending.current = false; }, []);

  const inspection = useMemo(() => {
    try { return { preview: inspectForecastInput(inputText), error: "" }; }
    catch (error) { return { preview: null, error: messageFrom(error) }; }
  }, [inputText]);
  const changed = revision !== null && revision.input_text !== inputText;
  const currentRevision = revision !== null && !changed;
  const pinnedSource = revision?.source ?? sourcePin;

  function cancelPendingOperation() {
    operation.current += 1;
    pending.current = false;
    setBusy(false);
  }

  function beginOperation() {
    if (pending.current) return null;
    pending.current = true;
    setBusy(true);
    setStatus("");
    setActionError("");
    return ++operation.current;
  }

  function finishOperation(token: number) {
    if (operation.current === token) {
      pending.current = false;
      setBusy(false);
    }
  }

  function edit(value: string) {
    cancelPendingOperation();
    setInputText(value);
    setReceipt(null);
    setStatus("");
    setActionError("");
  }

  async function downloadRevision() {
    const token = beginOperation();
    if (token === null) return;
    try {
      const next = revision
        ? changed ? await reviseForecastRevision(revision, inputText) : revision
        : await createForecastRevision(inputText, readFreshSourcePin());
      const serialized = await exportForecastRevision(next);
      if (operation.current !== token) return;
      requestDownload(serialized, `csoai-private-forecast-r${next.revision_number}-${next.revision_sha256.slice(0, 12)}.json`);
      setRevision(next);
      if (!revision || changed) setReceipt(null);
      setStatus(`Revision ${next.revision_number} is ready and its download was requested. Keep the file to reopen it after leaving this page.`);
    } catch (error) {
      if (operation.current === token) setActionError(messageFrom(error));
    } finally {
      finishOperation(token);
    }
  }

  async function openRevision(file: File) {
    const token = beginOperation();
    if (token === null) return;
    try {
      if (file.size > FORECAST_LIMITS.importBytes) {
        throw Error(`Choose a revision file no larger than ${FORECAST_LIMITS.importBytes / 1024} KiB.`);
      }
      const opened = await importForecastRevisionBytes(await file.arrayBuffer());
      if (operation.current !== token) return;
      setRevision(opened);
      setInputText(opened.input_text);
      setReceipt(null);
      setStatus(`Revision ${opened.revision_number} reopened. Its input and revision digests match. Source authenticity and current freshness have not been verified.`);
    } catch (error) {
      if (operation.current === token) setActionError(`Revision not opened. ${messageFrom(error)} Your current editor is unchanged.`);
    } finally {
      finishOperation(token);
    }
  }

  async function runComparison() {
    if (!revision || !currentRevision) return;
    const token = beginOperation();
    if (token === null) return;
    try {
      const result = await runForecastRevision(revision);
      if (operation.current !== token) return;
      setReceipt(result);
      setStatus("Local comparison complete. The saved plan remains unchanged; the result is a separate replay receipt.");
    } catch (error) {
      if (operation.current === token) {
        setReceipt(null);
        setActionError(messageFrom(error));
      }
    } finally {
      finishOperation(token);
    }
  }

  async function downloadReceipt() {
    if (!receipt || !revision || !currentRevision) return;
    const token = beginOperation();
    if (token === null) return;
    try {
      const serialized = await exportForecastReceipt(receipt);
      if (operation.current !== token) return;
      requestDownload(serialized, `forecast-replay-r${revision.revision_number}.json`);
      setStatus("Replay receipt download requested. Reopen it in Forecast Replay to check the exact input and recomputed result.");
    } catch (error) {
      if (operation.current === token) setActionError(messageFrom(error));
    } finally {
      finishOperation(token);
    }
  }

  function startAnother() {
    cancelPendingOperation();
    setRevision(null);
    setReceipt(null);
    setActionError("");
    setStatus("New benchmark chain started with the editor text retained. Choose the source above, then download its first revision.");
  }

  return (
    <section aria-labelledby="paired-forecast-heading" className="mt-6 min-w-0 rounded-xl border border-emerald-800/20 bg-slate-50 p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">Paired forecast · private benchmark</p>
          <h4 id="paired-forecast-heading" className="mt-1 text-lg font-semibold text-slate-950">Create, reopen and compare a forecast</h4>
        </div>
        <span className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700">Local file workflow</span>
      </div>
      <p className="mt-2 text-sm leading-relaxed text-slate-700">
        Start with the synthetic example or edit your permitted, non-sensitive cases. Download a private revision, reopen it, then run a local comparison.
        This calculation scores supplied probabilities and outcomes; it does not query a model or authenticate those outcomes.
      </p>
      <p className="mt-2 text-xs leading-relaxed text-slate-600">
        Files are read in this page and are not uploaded or kept in browser storage. Keep downloaded copies before leaving.
        Source-use review and human review remain open; these files grant no execution, publication or GSPC admission authority.
      </p>

      <label className="mt-4 block text-sm font-semibold text-slate-900">
        Open a saved benchmark revision (.json)
        <input
          type="file"
          accept=".json,application/json"
          disabled={busy}
          className={field + " cursor-pointer file:mr-3 file:rounded file:border-0 file:bg-emerald-50 file:px-3 file:py-1 file:text-emerald-900"}
          aria-describedby="forecast-file-help"
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            if (file) void openRevision(file);
          }}
        />
      </label>
      <p id="forecast-file-help" className="mt-1 text-xs text-slate-600">
        Open an exported Studio forecast revision, up to {FORECAST_LIMITS.importBytes / 1024} KiB. Its digests and private review flags are checked before the editor changes.
      </p>

      <div className="mt-4 min-w-0 rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700">
        {pinnedSource ? <>
          <p className="font-semibold text-slate-900">{revision ? "Source retained in this revision" : "Source for the first revision"}</p>
          <p className="mt-1 break-all">{pinnedSource.repository} · {pinnedSource.revision}</p>
          <p className="mt-1">Metadata observed {pinnedSource.observed_at}. Source-use review required.</p>
          {revision && <p className="mt-1">Reopening retains this original snapshot; it does not establish current source freshness.</p>}
        </> : <p>Choose an observed source revision above to create a new benchmark. An existing revision can still be reopened while source discovery is unavailable.</p>}
      </div>

      <label className="mt-4 block text-sm font-semibold text-slate-900" htmlFor="paired-forecast-json">Benchmark JSON</label>
      <textarea
        id="paired-forecast-json"
        className={field + " min-h-64 font-mono text-xs leading-relaxed"}
        rows={13}
        maxLength={FORECAST_LIMITS.inputBytes}
        spellCheck={false}
        disabled={busy}
        value={inputText}
        onChange={(event) => edit(event.target.value)}
        aria-describedby="forecast-input-help forecast-input-state"
        aria-invalid={!!inspection.error}
      />
      <p id="forecast-input-help" className="mt-2 text-xs leading-relaxed text-slate-600">
        Metric: paired Brier loss, lower is better. Each case needs a unique text ID, source, an outcome of 0, 1 or null, and reference/candidate probabilities from 0 to 1 or null.
        A null in any of these three values excludes both losses while retaining the case. Limits: {FORECAST_LIMITS.cases} cases and {FORECAST_LIMITS.inputBytes / 1024} KiB of UTF-8 input.
        Exact input formatting and IDs are preserved.
      </p>
      <div id="forecast-input-state" className="mt-3" aria-live="polite">
        {inspection.preview ? <p className="text-sm text-slate-700">
          <strong>{inspection.preview.total}</strong> total cases · <strong>{inspection.preview.paired}</strong> complete pairs · <strong>{inspection.preview.missingRows}</strong> excluded for missing values.
          {inspection.preview.paired === 0 && " Both scores will be unavailable; missing values are not scored as zero."}
        </p> : <p className="text-sm text-rose-800">{inspection.error}</p>}
      </div>

      {revision && <div className="mt-4 min-w-0 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950">
        <p className="font-semibold">Revision {revision.revision_number}{changed ? " · edited input needs a successor revision" : " · unchanged input"}</p>
        <p className="mt-1 break-all">Revision digest: {revision.revision_sha256}</p>
        {revision.predecessor_id && <p className="mt-1 break-all">Predecessor: {revision.predecessor_id}</p>}
        <p className="mt-1">The revision is a private plan marked NOT_RUN, with human review unassigned. A local result is exported separately.</p>
      </div>}

      <div className="mt-4 flex flex-wrap gap-3">
        <button type="button" className={primaryButton} disabled={busy || !inspection.preview || (!revision && !sourcePin)} onClick={() => void downloadRevision()}>
          {revision ? changed ? "Download successor revision" : "Download revision again" : "Download private revision"}
        </button>
        <button type="button" className={secondaryButton} disabled={busy || !currentRevision} onClick={() => void runComparison()}>Run current revision</button>
        {revision && <button type="button" className={secondaryButton} disabled={busy} onClick={startAnother}>Start another benchmark</button>}
      </div>
      {changed && <p className="mt-2 text-xs text-slate-600">Download the successor revision before running the edited input. The previous revision file remains unchanged.</p>}
      {busy && <p role="status" className="mt-3 text-sm text-slate-600">Checking the local file and its digests…</p>}
      {actionError && <p role="alert" className="mt-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-900">{actionError}</p>}
      {status && <p role="status" className="mt-3 text-sm text-slate-700">{status}</p>}

      {receipt && <section aria-labelledby="forecast-local-result" className="mt-5 rounded-lg border border-slate-200 bg-white p-4">
        <h5 id="forecast-local-result" className="font-semibold text-slate-950">Local comparison</h5>
        <p className="mt-1 text-sm text-slate-600">{receipt.result.paired} / {receipt.result.total} complete pairs. User-supplied outcomes; source authenticity and independent acceptance are not established.</p>
        <dl className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="rounded-lg bg-slate-50 p-3"><dt className="text-xs font-medium text-slate-600">Reference Brier loss</dt><dd className="mt-1 text-xl font-semibold tabular-nums text-slate-950">{scoreLabel(receipt.result.reference)}</dd></div>
          <div className="rounded-lg bg-slate-50 p-3"><dt className="text-xs font-medium text-slate-600">Candidate Brier loss</dt><dd className="mt-1 text-xl font-semibold tabular-nums text-slate-950">{scoreLabel(receipt.result.candidate)}</dd></div>
        </dl>
        {receipt.result.paired === 0 && <p className="mt-3 text-sm text-amber-950">No complete pairs. Both scores remain unavailable.</p>}
        <details className="mt-3 text-sm">
          <summary className="min-h-11 cursor-pointer py-3 font-semibold text-slate-800">Inspect case outcomes and missing values</summary>
          <div className="max-h-80 overflow-auto">
            <table className="w-full min-w-96 table-fixed border-collapse text-left text-xs">
              <caption className="sr-only">Per-case Brier losses; excluded cases preserve their missing fields</caption>
              <thead><tr className="border-b border-slate-200"><th scope="col" className="w-1/3 p-2">Case ID</th><th scope="col" className="p-2">Missing</th><th scope="col" className="p-2">Reference</th><th scope="col" className="p-2">Candidate</th></tr></thead>
              <tbody>{receipt.result.rows.map((row) => <tr key={row.id} className="border-b border-slate-100 align-top">
                <th scope="row" className="break-all p-2 font-medium">{row.id}</th>
                <td className="break-words p-2">{row.missing.length ? row.missing.join(", ") : "None"}</td>
                <td className="p-2 tabular-nums">{scoreLabel(row.reference_loss)}</td>
                <td className="p-2 tabular-nums">{scoreLabel(row.candidate_loss)}</td>
              </tr>)}</tbody>
            </table>
          </div>
        </details>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <button type="button" className={secondaryButton} disabled={busy || !currentRevision} onClick={() => void downloadReceipt()}>Download replay receipt</button>
          <a href="/benchmarks/forecast-replay/" className="inline-flex min-h-11 items-center text-sm font-semibold text-emerald-900 underline underline-offset-4">Open Forecast Replay</a>
        </div>
        <p className="mt-2 text-xs text-slate-600">Paste the downloaded receipt into Forecast Replay to recompute it. A matching receipt establishes consistency with its exact inputs, not independent validation of the outcomes.</p>
      </section>}
    </section>
  );
}
