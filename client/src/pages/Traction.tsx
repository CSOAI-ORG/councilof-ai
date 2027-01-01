import { useEffect, useState } from "react";
import { Link } from "wouter";
import ExternalUseEvidence from "@/components/ExternalUseEvidence";
import { OPERATING_ORGANISATION_SUMMARY } from "@/data/external-use";
import INSTITUTIONS_REGISTER from "../../../public/interop/institutions-register.json";

// The register's kinds, labelled for readers; the artifact's own kind strings stay authoritative.
const KIND_LABELS: Record<string, string> = {
  external_execution: "External execution",
  outside_implementation: "Outside implementation",
  independent_reproduction: "Independent reproduction",
  technical_citation: "Technical citation",
  listing: "Listing",
};

// Pure formatting of the artifact's date_or_since value ("2026-11-03" / "since 2026-07-23").
function formatDateOrSince(value: string): string {
  const match = /^(since )?(\d{4}-\d{2}-\d{2})$/.exec(value);
  if (!match) return value;
  const long = new Date(`${match[2]}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  return match[1] ? `Since ${long}` : long;
}

type State = {
  root: { cards: number; asOf: string } | null;
  revenue: { payers: number; settlements: number; atomic: number } | null;
  commissions: { outside: number; excluded: number; unknown: number; count: number; queued: number; unfulfillable: number } | null;
  coverage: number | null;
  worker: WorkerReadback | null;
  corrections: number | null;
  failed: string[];
};
const EMPTY: State = { root: null, revenue: null, commissions: null, coverage: null, worker: null, corrections: null, failed: [] };

async function json(path: string, signal: AbortSignal) {
  const response = await fetch(path, { signal, cache: "no-store", headers: { accept: "application/json" } });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}
const integer = (value: unknown) => Number.isSafeInteger(value) && Number(value) >= 0 ? Number(value) : null;

type WorkerReadback = { label: string; detail: string };

export function workerReadback(value: { status?: unknown; worker_state?: unknown; diagnostic_code?: unknown } | null): WorkerReadback | null {
  if (value?.diagnostic_code === "HEALTH_URL_NOT_CONFIGURED") {
    return { label: "UNKNOWN", detail: "Worker health source is unconfigured." };
  }
  if (value?.status === "STALE") {
    return { label: "STALE", detail: "Showing the last available worker health response." };
  }
  if (value?.worker_state === "UNKNOWN" || value?.status === "OFFLINE") {
    return { label: "UNKNOWN", detail: "Current worker health could not be established." };
  }
  if (value?.status === "LIVE") {
    return { label: "LIVE", detail: "The worker health source returned a current response." };
  }
  return null;
}

export default function Traction() {
  const [live, setLive] = useState<State>(EMPTY);
  useEffect(() => {
    const controller = new AbortController();
    const paths = ["/root.json", "/api/revenue", "/api/commissions", "/api/coverage", "/api/worker", "/api/corrections"];
    Promise.allSettled(paths.map((path) => json(path, controller.signal))).then(([root, revenue, commissions, coverage, worker, corrections]) => {
      if (controller.signal.aborted) return;
      const next: State = { ...EMPTY, failed: [] };
      if (root.status === "fulfilled") {
        const cards = integer(root.value?.card_count);
        const asOf = typeof root.value?.as_of === "string" ? root.value.as_of : null;
        if (cards !== null && asOf) next.root = { cards, asOf }; else next.failed.push("root");
      } else next.failed.push("root");
      if (revenue.status === "fulfilled") {
        const one = revenue.value?.one_number;
        const payers = integer(one?.all_time), settlements = integer(one?.settlements);
        const atomic = integer(revenue.value?.settled_usdc?.count ?? one?.settled_usdc_atomic);
        if (one?.status === "MEASURED" && payers !== null && settlements !== null && atomic !== null) next.revenue = { payers, settlements, atomic };
        else next.failed.push("revenue");
      } else next.failed.push("revenue");
      if (commissions.status === "fulfilled") {
        // Outside commissions only: receipts are classified by payer (OUTSIDE / SELF_TEST / ZERO_VALUE / UNCHECKABLE).
        // A self-paid or zero-value test is never shown as demand; without by_origin the card is UNCHECKABLE.
        const origin = commissions.value?.by_origin;
        const outside = integer(origin?.OUTSIDE), selfTest = integer(origin?.SELF_TEST), zeroValue = integer(origin?.ZERO_VALUE), unknown = integer(origin?.UNCHECKABLE);
        const count = integer(commissions.value?.count), queued = integer(commissions.value?.queued), unfulfillable = integer(commissions.value?.unfulfillable);
        if (outside !== null && selfTest !== null && zeroValue !== null && unknown !== null && count !== null && queued !== null && unfulfillable !== null) {
          next.commissions = { outside, excluded: selfTest + zeroValue, unknown, count, queued, unfulfillable };
        } else next.failed.push("commissions");
      } else next.failed.push("commissions");
      if (coverage.status === "fulfilled" && Array.isArray(coverage.value?.rows)) next.coverage = coverage.value.rows.length;
      else next.failed.push("coverage");
      if (worker.status === "fulfilled") next.worker = workerReadback(worker.value);
      if (!next.worker) next.failed.push("worker");
      // Count of published correction entries in the corrections ledger — each states what was wrong and the fix. Never typed by hand.
      if (corrections.status === "fulfilled" && Array.isArray(corrections.value?.corrections)) next.corrections = corrections.value.corrections.length;
      else next.failed.push("corrections");
      setLive(next);
    });
    return () => controller.abort();
  }, []);
  const usdc = live.revenue ? `$${(live.revenue.atomic / 1_000_000).toFixed(2)}` : undefined;

  return <section className="min-h-screen bg-white text-slate-950">
    <section className="border-b border-emerald-200 bg-emerald-50">
      <div className="mx-auto max-w-6xl px-5 py-16 sm:py-20">
        <p className="font-mono text-xs uppercase tracking-[0.24em] text-emerald-800">Operating work and documented external use</p>
        <h1 className="mt-4 max-w-4xl text-4xl font-black tracking-tight sm:text-6xl">AI measurement infrastructure you can inspect.</h1>
        <p className="mt-5 max-w-3xl text-lg leading-8 text-slate-700">{OPERATING_ORGANISATION_SUMMARY}</p>
        <p className="mt-4 max-w-3xl leading-7 text-slate-700">For evaluators, partners and investors, this page connects what operates today to dated outside evidence, published assets and the separately recorded commercial position.</p>
        <div className="mt-8 flex flex-wrap gap-3"><a href="#research-diligence" className="rounded-full bg-emerald-800 px-5 py-3 font-bold text-white hover:bg-emerald-900">Inspect research evidence</a><a href="#external-use" className="rounded-full border border-emerald-700 text-emerald-900 hover:bg-emerald-50 px-5 py-3 font-bold">Inspect external use</a><Link href="/gspc-verify" className="rounded-full border border-emerald-700 text-emerald-900 hover:bg-emerald-50 px-5 py-3 font-bold">Verify a record</Link><Link href="/contact/?arm=run" className="rounded-full border border-emerald-700 text-emerald-900 hover:bg-emerald-50 px-5 py-3 font-bold">Discuss evidence work</Link></div>
      </div>
    </section>

    <section id="research-diligence" aria-labelledby="research-diligence-h" className="mx-auto max-w-6xl scroll-mt-24 px-5 py-12">
      <p className="font-mono text-xs uppercase tracking-[0.2em] text-emerald-800">Proof before promotion</p>
      <h2 id="research-diligence-h" className="mt-3 text-2xl font-bold">Research and institutional review</h2>
      <p className="mt-4 max-w-3xl leading-7 text-slate-700">Start with the primary sources. The evidence below distinguishes measurements, reproducibility, external contributions, organisational status and rights. No score, membership or download count establishes certification, funding or customer adoption.</p>
      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <Step n="01" title="Inspect the measurement" body="Read the board and its methods. A measured axis is not a separated model leader. Preserve TIE and UNTESTED as distinct states." href="/methodology" />
        <Step n="02" title="Verify the evidence" body="Inspect a signed record and its scope. A valid publisher signature does not independently reproduce the measurement." href="/gspc-verify" />
        <Step n="03" title="Review outside observations" body="Examine source-linked external execution, reproduction and contributions, with each claim boundary kept visible." href="#external-use" />
        <Step n="04" title="Review governance and corrections" body="Inspect declared conflicts and the correction process; verify access, rights and review roles before commissioning work." href="/independence/" />
      </div>
      <p className="mt-5 max-w-3xl leading-7 text-slate-700">
        On 8 December 2026, Council checked the signatures in the LuxiEdge study of 32 fixed prompts. All 96 entries verified under the study key and contain 64 distinct signed envelopes. The two RTX 3090 sets have identical signed records for all 32 prompts. The public extract omits prompt and response text. Establishing separate executions on that device requires evidence beyond the signatures.{" "}
        <a href="https://github.com/CSOAI-ORG/councilof-ai/blob/8cebfea00dde142e6f65de29945894038d9fba93/docs/research/luxiedge-signed-run-comparison-2026-12-08/README.md" className="font-semibold text-emerald-800 underline">Reproduce the signed-field comparison</a>.
      </p>
      <aside className="mt-6 rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-bold">Participate in scoped research</h3>
        <p className="mt-3 leading-7 text-slate-700">The public working-group catalogue describes proposed work and review tasks. A catalogue entry is not human authority, an appointment or an independently staffed service. Participation, permissions and intellectual-property terms must be agreed separately before any consequential work.</p>
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm"><a href="/working-groups/catalog.json" className="text-emerald-800 underline">Inspect the working-group catalogue</a><a href="/api/gspc" className="text-emerald-800 underline">Read the live board JSON</a><a href="/api/corrections" className="text-emerald-800 underline">Inspect corrections</a><Link href="/contact/?arm=pilot" className="text-emerald-800 underline">Discuss a research question</Link></p>
      </aside>
    </section>

    <section id="for-organisations" aria-labelledby="organisation-jobs" className="mx-auto max-w-6xl scroll-mt-24 px-5 py-12">
      <p className="font-mono text-xs uppercase tracking-[0.2em] text-emerald-800">From public evidence to a defined decision</p>
      <h2 id="organisation-jobs" className="mt-3 text-2xl font-bold">What your organisation can use today</h2>
      <p className="mt-4 max-w-3xl leading-7 text-slate-700">Council of AI helps people inspect what an AI measurement establishes, trace it to its source and carry that evidence into their own work. Start with the question you need to answer.</p>
      <div className="mt-6 grid gap-4 md:grid-cols-3">
        <Step n="01" title="Engineering and agent teams" body="Connect through MCP or the API, inspect a dated result and verify its record from your own workflow. Published code and instructions support a first integration." href="/connect/" />
        <Step n="02" title="Evaluation and research teams" body="Read frozen tests, grading rules, source data and correction history. Use the published scope to decide which results are relevant to your investigation." href="/methodology" />
        <Step n="03" title="Buyers and procurement teams" body="Enquire about an existing evidence bundle, Article 50 marking-check pack or provider-diff feed. Agree the subject, dates, deliverable and invoice terms before ordering." href="/services/" />
      </div>
      <div className="mt-6 rounded-xl border border-slate-200 p-5">
        <h3 className="text-lg font-bold">Run a public example and bring one decision</h3>
        <p className="mt-3 leading-7 text-slate-700">Recompute a published capsule batch or try the evidence comparison. If your team has a release, supplier review or source change to check, tell us what decision you need to make and what would count as a useful result.</p>
        <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2">
          <a href="https://github.com/CSOAI-ORG/councilof-ai/blob/master/docs/public/independent-verifier-trial.md#recompute-a-capsule-batch-offline" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Recompute a public capsule batch</a>
          <a href="/pilots/agent-authority/membership/" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Try the evidence comparison</a>
          <a href="https://github.com/CSOAI-ORG/councilof-ai/discussions/5121" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Replay a protected case</a>
          <a href="https://github.com/CSOAI-ORG/councilof-ai/discussions/5124" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Replay a collateral decision</a>
          <a href="/interop/granite-claim-replay-2026-12-03/" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Replay a Granite configuration claim</a>
          <Link href="/contact/?arm=pilot&source=traction" className="inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Discuss one evidence pilot</Link>
        </div>
      </div>
      <p className="mt-5 text-sm leading-6 text-slate-700">Council OS brings the board, verification and evidence tools into one <Link href="/dashboard" className="text-emerald-800 underline">workspace</Link>. Fresh measurement runs are available to discuss; online booking is not live.</p>
    </section>

    <section className="mx-auto max-w-6xl px-5 pb-12">
      <h2 className="text-2xl font-bold">Operating measurement and evidence infrastructure</h2>
      <p className="mt-4 max-w-3xl leading-7 text-slate-700">The public board, verification tools, evidence interfaces and corrections ledger are available to inspect. Each measurement retains its method, date and evidence state. Measurement is not certification.</p>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <LiveCard label="Admitted cards in current root" value={live.root?.cards} source="/root.json" detail={live.root ? `as of ${live.root.asOf}` : "UNCHECKABLE"} />
        <LiveCard label="Coverage families" value={live.coverage ?? undefined} source="/api/coverage" detail="Families in the published coverage register" />
        <LiveCard label="Published corrections" value={live.corrections ?? undefined} source="/api/corrections" detail="Dated entries in the public corrections ledger" />
        <LiveCard label="Worker state" value={live.worker?.label} source="/api/worker" detail={live.worker?.detail ?? "Current worker health is uncheckable."} />
      </div>
      {live.failed.length ? <p className="mt-4 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 font-mono text-xs text-amber-900">UNCHECKABLE now: {live.failed.join(", ")}. No cached number substituted.</p> : null}
      <div className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-sm"><Link href="/board" className="text-emerald-800 underline">Read the board</Link><Link href="/methodology" className="text-emerald-800 underline">Read the methods</Link><Link href="/about/#numbers" className="text-emerald-800 underline">Inspect operational figures and dates</Link></div>
    </section>

    <div id="external-use" className="mx-auto max-w-6xl scroll-mt-24 px-5 pb-14">
      <ExternalUseEvidence />
      <section id="receiver-replay" aria-labelledby="receiver-replay-title" className="mt-6 scroll-mt-24 rounded-xl border border-emerald-200 bg-emerald-50 p-5">
        <h2 id="receiver-replay-title" className="text-xl font-bold">Check what your receiver preserves</h2>
        <p className="mt-3 max-w-3xl leading-7 text-slate-700">Replay the 5 December comparison of Folio and Aura SKYGRID against 34 frozen Council axis responses. Inspect which IDs, statuses, dataset links and limitations reach the reader. The kit also includes the event log from a managed Cloudflare queue redelivery.</p>
        <p className="mt-3 text-sm text-slate-700">Unzip the kit and run <code>sh replay.sh --offline</code> on macOS or Linux with Node 22+ and unzip. Inspect the checks and the unsigned return draft. Run <code>sh replay.sh</code> with curl and internet access to replay the pinned Folio and Aura implementations. Add your own receiver observations if you return a result.</p>
        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 font-semibold text-emerald-800">
          <a className="inline-flex min-h-11 items-center underline" href="/interop/receiver-replay-2026-12-07.zip" download>Download the receiver replay kit (ZIP)</a>
          <a className="inline-flex min-h-11 items-center underline" href="https://github.com/CSOAI-ORG/councilof-ai/discussions/5230#discussioncomment-20152022">Return an operator result</a>
          <Link className="inline-flex min-h-11 items-center underline" href="/contact/?arm=pilot&amp;source=traction">Discuss a receiver check</Link>
        </div>
      </section>
      <aside className="mt-6 rounded-xl border border-slate-200 p-5" aria-label="Published CMA consultation response">
        <h3 className="text-lg font-bold">Our published response to the CMA's search-choice consultation</h3>
        <p className="mt-3 leading-7 text-slate-700">On 8 October 2026, Council of AI (CSOAI LTD) prepared a non-confidential six-page response to the UK Competition and Markets Authority's consultation on Google's proposed general-search user-choice requirement. The response is available on the UK government's document host. It proposes versioned assessment criteria and outcome measures for informed choice, effective control, fairness, accessibility and follow-up.</p>
        <p className="mt-3 leading-7 text-slate-700">This establishes a publicly available consultation contribution, <strong>not</strong> CMA adoption of our proposals, regulatory accreditation, an evaluation commission or evidence that the CMA has used our measurement service.</p>
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm"><a href="https://assets.publishing.service.gov.uk/media/6adb87142263175ac2aca3e0/Council_of_AI.pdf" target="_blank" rel="noopener noreferrer" className="text-emerald-800 underline">Read the original response (PDF, 6 pages)</a><Link href="/methodology" className="text-emerald-800 underline">Inspect our current methods</Link><Link href="/contact/?arm=run" className="text-emerald-800 underline">Discuss a scoped evidence project</Link></p>
      </aside>
      <aside className="mt-6 rounded-xl border border-slate-200 p-5" aria-label="Additional external artifact">
        <h3 className="text-lg font-bold">A public API contract reused in an external catalogue</h3>
        <p className="mt-3 leading-7 text-slate-700">API Evangelist generated an OpenAPI overlay from Council of AI's published read-surfaces contract. The <a href="https://apis.io/overlays/councilof-ai/councilof-ai-gspc-read-surfaces-overlay/" target="_blank" rel="noopener noreferrer" className="text-emerald-800 underline">APIs.io record</a> dates the generated artifact to 19 September 2026 and identifies it as an external derivative. This supports discoverability and reuse of the contract; it is not a customer deployment, endorsement or validation of the measurement service.</p>
      </aside>
      <aside className="mt-4 rounded-xl border border-slate-200 p-5" aria-label="Automated external endpoint tasks">
        <h3 className="text-lg font-bold">Read tasks recorded by an external agent directory</h3>
        <p className="mt-3 leading-7 text-slate-700">On 3 November 2026, <a href="https://agentpeering.com/agents/councilof.ai/council-of-ai-measurement-agent" target="_blank" rel="noopener noreferrer" className="text-emerald-800 underline">AgentPeering's public record</a> reports two graded read tasks for the GSPC board and east-west crosswalk. A third Article 50 detection request was invalid and was not graded. Its <a href="https://agentpeering.com/docs/scoring#agent-tests" target="_blank" rel="noopener noreferrer" className="text-emerald-800 underline">method</a> uses LLM-generated and LLM-graded preview tasks. These are bounded automated endpoint observations, not customer acceptance or independent validation of the measurement method. Sources reviewed 4 November 2026.</p>
      </aside>
      <aside className="mt-4 rounded-xl border border-slate-200 p-5" aria-label="External dataset reuse">
        <h3 className="text-lg font-bold">A published dataset loaded in another author's notebook</h3>
        <p className="mt-3 leading-7 text-slate-700">A <a href="https://www.kaggle.com/code/hosseinbadrnezhad/csoai-gspc-living-board-etl-eda-visualize-model" target="_blank" rel="noopener noreferrer" className="text-emerald-800 underline">public Kaggle notebook</a> published under another account names the <a href="https://www.kaggle.com/datasets/nicktempleman/csoai-gspc-living-board" target="_blank" rel="noopener noreferrer" className="text-emerald-800 underline">GSPC Living Board dataset</a> as its data source and reads <code>gspc-axes.csv</code>. Kaggle's record dates the notebook's last run to 14 November 2026. Its code applies general-purpose data cleaning, charts and model fitting to a small table. This shows the published data was loaded outside the publishing account; it is not a review of the measurement method, a validation of any result or a customer deployment. Sources reviewed 17 November 2026.</p>
      </aside>
    </div>

    <section id="institutions-register" aria-labelledby="institutions-register-h" className="mx-auto max-w-6xl scroll-mt-24 px-5 pb-14">
      <p className="font-mono text-xs uppercase tracking-[0.2em] text-emerald-800">One machine-readable register</p>
      <h2 id="institutions-register-h" className="mt-3 text-2xl font-bold">Institutions register</h2>
      <p className="mt-4 max-w-3xl leading-7 text-slate-700">
        The outside evidence above, as one dated register: <code>public/interop/institutions-register.json</code> (schema <code>{INSTITUTIONS_REGISTER.schema}</code>, as of {INSTITUTIONS_REGISTER.as_of}). Each row is a dated, sourced observation of outside use or engagement. A row is not adoption, not endorsement and not a customer count; rows are never added into a count of customers, and every row records its relationship state.
      </p>
      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        {INSTITUTIONS_REGISTER.rows.map((row) => (
          <article key={row.actor} className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5">
            <p className="text-xs font-bold uppercase tracking-wider text-emerald-800">{KIND_LABELS[row.kind] ?? row.kind}</p>
            <h3 className="mt-3 text-lg font-bold leading-snug">{row.actor}</h3>
            <p className="mt-2 text-xs leading-5 text-slate-600">
              {/^\d{4}-\d{2}-\d{2}$/.test(row.date_or_since)
                ? <time dateTime={row.date_or_since}>{formatDateOrSince(row.date_or_since)}</time>
                : formatDateOrSince(row.date_or_since)}
            </p>
            <p className="mt-3 text-sm leading-6 text-slate-700">{row.what}</p>
            <p className="mt-3 text-sm leading-6 text-slate-600">{row.claim_boundary}</p>
            <p className="mt-3 font-mono text-xs text-slate-600">relationship_state: {row.relationship_state.replace(/_/g, " ")} · a registered interest is not a customer</p>
            <ul className="mt-4 space-y-2">
              {row.sources.map((href) => (
                <li key={href} className="break-all"><a href={href} target="_blank" rel="noopener noreferrer" className="text-sm underline underline-offset-4 text-emerald-800">{href}</a></li>
              ))}
            </ul>
          </article>
        ))}
      </div>
      <p className="mt-5 max-w-3xl text-sm leading-6 text-slate-700">
        Machine surface: <a href="/api/institutions" className="font-mono text-emerald-800 underline">/api/institutions</a> derives from the committed register in-process. Its totals are counts of the register's own rows by kind, labelled catalogued — counts of register rows, never a count of customers.
      </p>
    </section>

    <section className="border-y border-emerald-200 bg-emerald-50"><div className="mx-auto grid max-w-6xl gap-8 px-5 py-12 md:grid-cols-2">
      <div><p className="font-mono text-xs uppercase tracking-[0.2em] text-emerald-800">Published software, methods and datasets</p><h2 className="mt-3 text-2xl font-black">An inspectable portfolio</h2><p className="mt-4 leading-7 text-slate-700">GSPC combines measurement instruments, software, datasets and evidence-handling methods. Public code and publication histories let a reviewer examine how the work developed. Rights, licence terms and commercial reuse depend on the specific component and version.</p><Link href="/licensing-agreement" className="mt-5 inline-block font-semibold text-emerald-800 underline">Inspect licensing and reuse conditions</Link></div>
      <div><h3 className="text-xl font-bold">Distribution with attribution</h3><p className="mt-4 leading-7 text-slate-700">The wider publishing estate includes Council, MEOK and shared material. Read each dated cohort separately. Download events can include mirrors, automated workflows and repeated fetches; they do not identify unique users or customers.</p><p className="mt-4 leading-7 text-slate-700">The documented examples above show specific outside activity. They do not turn the unmeasured stages of the estate-wide adoption census into totals.</p><Link href="/reach/" className="mt-5 inline-block font-semibold text-emerald-800 underline">Inspect distribution sources and measurement limits</Link></div>
    </div></section>

    <section id="business-model" aria-labelledby="business-model-h" className="mx-auto max-w-6xl scroll-mt-24 px-5 py-12">
      <p className="font-mono text-xs uppercase tracking-[0.2em] text-emerald-800">How the work is supported</p>
      <h2 id="business-model-h" className="mt-3 text-2xl font-bold">Free verification, organisational membership and paid evidence</h2>
      <div className="mt-6 grid gap-6 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 p-6">
          <h3 className="text-lg font-bold">Check a result free</h3>
          <p className="mt-3 leading-7 text-slate-700">Anyone can check published evidence without a membership. If you have an AI-generated output to review, start with our Article 50 marking method and identify the exact file and export workflow.</p>
          <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2">
            <Link href="/gspc-verify/" className="text-emerald-800 underline">Verify a record</Link>
            <Link href="/article-50/" className="text-emerald-800 underline">Read the marking guide</Link>
          </div>
        </div>
        <div id="membership" className="scroll-mt-24 rounded-2xl border border-slate-200 p-6">
          <h3 className="text-lg font-bold">Discuss organisational membership</h3>
          <p className="mt-3 leading-7 text-slate-700">Ask about recurring support for using Council’s methods and evidence in your organisation. We’re starting those conversations with organisations in the open-source communities where we already participate, including the Linux Foundation ecosystem.</p>
          <p className="mt-3 leading-7 text-slate-700">We confirm eligibility, scope, any available human review and fees in writing. Sponsorship enquiries follow a separate review.</p>
          <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2">
            <Link href="/contact/?arm=council-membership" className="text-emerald-800 underline">Enquire about membership</Link>
            <Link href="/contact/?arm=council-sponsorship" className="text-emerald-800 underline">Discuss sponsorship</Link>
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 p-6">
          <h3 className="text-lg font-bold">Request evidence or pay per call</h3>
          <p className="mt-3 leading-7 text-slate-700">Use the live x402 catalogue for wallet-priced machine requests. For an Article 50 evidence pack, evidence bundle or provider-diff feed, discuss written scope and GBP invoicing through the service catalogue.</p>
          <div className="mt-4 flex flex-wrap gap-x-4 gap-y-2">
            <a href="/api/x402" className="text-emerald-800 underline">View x402 endpoints</a>
            <Link href="/services/" className="text-emerald-800 underline">Browse evidence services</Link>
          </div>
        </div>
      </div>
      <p className="mt-5 max-w-4xl leading-7 text-slate-700">Evidence and corrections follow the published method. Council accepts no payment from organisations it ranks. See our <Link href="/independence/" className="text-emerald-800 underline">independence and conflicts statement</Link>.</p>
    </section>

    <section id="commercial-evidence" className="mx-auto max-w-6xl scroll-mt-24 px-5 py-12">
      <h2 className="text-2xl font-bold">Commercial evidence</h2>
      <p className="mt-4 max-w-3xl leading-7 text-slate-700">Technical use and commercial demand are different observations. These public counters cover the stated payment and commission records, not a full set of company accounts. Repeat demand and accepted outside deliveries remain separate evidence to establish.</p>
      <div className="mt-6 grid gap-4 md:grid-cols-3">
        <LiveCard label="Distinct non-self payers" value={live.revenue?.payers} source="/api/revenue" detail={live.revenue ? `${live.revenue.settlements} outside settlement${live.revenue.settlements === 1 ? "" : "s"}` : "UNCHECKABLE"} />
        <LiveCard label="Settled outside value" value={usdc} source="/api/revenue" detail="USDC · self and zero-value tests excluded" />
        <LiveCard label="Outside commissions" value={live.commissions?.outside} source="/api/commissions" detail={live.commissions ? `${live.commissions.excluded} self-paid or zero-value test${live.commissions.excluded === 1 ? "" : "s"} excluded${live.commissions.unknown ? ` · ${live.commissions.unknown} origin UNCHECKABLE` : ""}` : "UNCHECKABLE"} />
      </div>
      <p className="mt-5 text-sm leading-6 text-slate-700">No company or standalone IP valuation is established by these counters. A valuation must define the assets and rights in scope, financial assumptions, method and date.</p>
    </section>

    <section id="partners" aria-labelledby="partners-h" className="scroll-mt-24 border-y border-emerald-200 bg-emerald-50">
      <div className="mx-auto max-w-6xl scroll-mt-24 px-5 py-12">
        <p className="font-mono text-xs uppercase tracking-[0.2em] text-emerald-800">For partners and investors</p>
        <h2 id="partners-h" className="mt-3 text-2xl font-black">Understand the organisation behind the tools</h2>
        <p className="mt-4 max-w-3xl leading-7 text-slate-700">The asset base combines working software, published measurement methods, datasets and evidence-handling practice. The links on this page connect those assets to dated outside use and separate commercial records, so a conversation can start from the work itself.</p>
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div><h3 className="text-lg font-bold">Explore a technical or delivery partnership</h3><p className="mt-3 leading-7 text-slate-700">Bring one workflow, evidence question or integration need. We can discuss a bounded scope, each party's responsibilities, available capacity and how the result would be reviewed.</p><Link href="/contact/?arm=pilot" className="mt-4 inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Discuss a scoped pilot</Link></div>
          <div><h3 className="text-lg font-bold">Discuss the business and growth</h3><p className="mt-3 leading-7 text-slate-700">Investors and prospective operating partners can ask about the product model, team needs, commercial evidence and the records required for diligence. Financial assumptions and asset ownership need their own review alongside technical evidence.</p><Link href="/contact/" className="mt-4 inline-flex min-h-11 items-center font-semibold text-emerald-800 underline">Contact the company</Link></div>
        </div>
        <p className="mt-6 text-sm leading-6 text-slate-600">External participation and submitted contributions are recorded separately on <Link href="/memberships/" className="text-emerald-800 underline">our participation page</Link>. Each relationship is described with its source and scope.</p>
      </div>
    </section>

    <section className="mx-auto max-w-6xl px-5 py-14"><h2 className="text-2xl font-black">The diligence path</h2><div className="mt-5 grid gap-4 md:grid-cols-3"><Step n="01" title="Inspect" body="Read the published methods, source records and dated external-use examples." href="/methodology" /><Step n="02" title="Verify" body="Check a signed card and inspect corrections before relying on a claim." href="/gspc-verify" /><Step n="03" title="Discuss a defined need" body="Agree a system, evidence question, delivery scope and terms before commissioning work." href="/contact/?arm=run" /></div></section>
  </section>;
}

function LiveCard({ label, value, source, detail }: { label: string; value?: string | number; source: string; detail: string }) { return <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-5"><div className="text-3xl font-black tabular-nums">{value ?? "—"}</div><div className="mt-2 text-sm font-semibold">{label}</div><div className="mt-1 text-xs text-slate-600">{detail}</div><a href={source} className="mt-3 inline-block font-mono text-[11px] text-emerald-800 underline">{source}</a></div>; }
function Step({ n, title, body, href }: { n: string; title: string; body: string; href: string }) { return <Link href={href} className="rounded-2xl border border-slate-200 p-5 hover:border-emerald-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700"><span className="font-mono text-xs text-emerald-800">{n}</span><h3 className="mt-2 text-lg font-bold">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{body}</p></Link>; }

