import { useEffect, useState } from "react";
import { Helmet } from "react-helmet-async";
import { ZENODO_NOTICE, ZENODO_STATUS_PATH } from "@/lib/zenodoStatus";
import { Link } from "wouter";
import { claimScheduleLabel } from "@/lib/claimSchedule";
import seoHead from "../data/seo-head.json";

/**
 * /claim-maintenance — the category page.
 *
 * Claim maintenance is a named thing with a written specification, a live register and runnable
 * code. This page states the category, links all three, and says plainly what it does not do.
 *
 * NOTHING HERE IS TYPED. Every count on this page is read from GET /api/claims/register at
 * render time and labelled with that register's as_of. A number typed into a page is a number
 * nothing retires, and a register whose whole point is "we count what exists" would be the worst
 * possible place to start freezing one.
 */
const CANONICAL = "https://councilof.ai/claim-maintenance/";
const SPEC = "/spec/claim-maintenance/v0.1/";
const SPEC_MD = "/spec/claim-maintenance/v0.1/claim-maintenance-v0.1.md";
const SPEC_INDEX = "/spec/claim-maintenance/";
const SPEC_SCHEMA = "/spec/claim-maintenance/v0.1/schema/claim-artifact-v0.1.schema.json";
const REGISTER = "/api/claims/register";
const REGISTER_STATIC = "/spec/claim-maintenance/register.json";
const IMPL = "/spec/claim-maintenance/v0.2/reference/claim-capture.mjs";
const CORRECTIONS = "/api/corrections";
const CLAIM_EVENTS = "/api/claims/events";
const CLAIM_EVENTS_HEAD = "/api/claims/events/head";
const LIVE_STATE = "/api/state";
const PUBLIC_CLAIMS = "/claims-register";
/** The archival deposit. A DOI makes a document citable; it does not make it right. Since 29 Sep 2026
 *  the Zenodo record answers HTTP 410 (account blocked by Zenodo; no appeal on record), so the DOI is
 *  printed as an identifier and the served document of record (the same bytes) is linked instead. */
const DOI = "10.5281/zenodo.22901908";
const CONCEPT_DOI = "10.5281/zenodo.22901781";
const V01_URL = "https://councilof.ai/spec/claim-maintenance/v0.1/";
const V01_DOC = "/spec/claim-maintenance/v0.1/claim-maintenance-v0.1.md";

const PAGE_DESCRIPTION = seoHead.routes["/claim-maintenance"].description;

const STATES: Array<[string, string]> = [
  ["CLAIM_CAPTURED", "Read from its public source, recorded verbatim, hashed, dated and scheduled for re-reading. Nothing has been measured."],
  ["CLAIM_MEASURED", "A measurement against public evidence exists beside the claim, with its window, denominator, method and result. Not a verdict — the claim and the measurement sit side by side and the reader does the subtraction."],
  ["UNMEASURED", "In scope, settleable in principle by public evidence, and not yet measured. A first-class state, published as prominently as any other."],
  ["UNCHECKABLE", "No public evidence can settle it. A statement about the evidence available, never about the subject."],
];

const PAGE_LD = {
  "@context": "https://schema.org",
  "@type": "WebPage",
  name: "Claim maintenance",
  description: PAGE_DESCRIPTION,
  url: CANONICAL,
  inLanguage: "en",
  publisher: {
    "@type": "Organization",
    name: "CSOAI Ltd",
    url: "https://councilof.ai",
    identifier: "UK Companies House 16939677",
  },
  mainEntity: {
    "@type": "DefinedTerm",
    name: "claim maintenance",
    description:
      "The continuous, independent observation of the public claims an organisation makes about itself or its products: capturing each claim verbatim with its source and date, hashing and timestamping it so the record cannot be quietly rewritten, re-reading it on a schedule, recording every observed change without alleging anything, and measuring the claim against public evidence where and only where public evidence can settle it.",
    inDefinedTermSet: {
      "@type": "DefinedTermSet",
      name: "Claim Maintenance, version 0.1",
      url: "https://councilof.ai" + SPEC,
    },
    url: CANONICAL,
  },
  significantLink: [
    "https://councilof.ai" + SPEC,
    "https://councilof.ai" + REGISTER,
    IMPL,
    "https://councilof.ai" + CORRECTIONS,
    "https://councilof.ai" + CLAIM_EVENTS,
    "https://councilof.ai" + CLAIM_EVENTS_HEAD,
  ],
  license: "https://creativecommons.org/publicdomain/zero/1.0/",
  citation: {
    "@type": "CreativeWork",
    name: "Claim Maintenance, version 0.1",
    identifier: DOI,
    url: "https://councilof.ai/spec/claim-maintenance/v0.1/",
  },
};

type SubjectRow = {
  subject: string;
  identifier: string;
  source: string | null;
  claim_count: number;
  states: Record<string, number>;
  first_captured: string | null;
  last_read: string | null;
  next_scheduled_read: string | null;
  next_scheduled_read_state: string;
  registry_url: string;
  timestamp_state: string;
};
type Register = {
  as_of?: string;
  totals?: { subjects: number; claims: number; registries: number; by_state: Record<string, number> };
  subjects?: SubjectRow[];
  disclosures?: Array<{ registry_id: string; quoted: string; disclosure: string }>;
};
type StateFact<T = unknown> = { value?: T; source?: string; kind?: string; as_of?: string | null; note?: string };
type LedgerRow = { key?: string; count?: number | null; detail?: Record<string, unknown>; state?: string; last_update?: string | null };
type LiveState = {
  public_count?: StateFact<string>;
  claims_register?: { rows_total?: StateFact<number> };
  ledgers?: {
    corrections_in_this_deploy?: { count?: number; head_id?: string | null };
    claim_maintenance?: {
      state?: string;
      run_at?: string | null;
      counts?: Record<string, number> | null;
      checks?: Array<{ registry_id: string; check: string; due: string; outcome: string }>;
      source?: string;
      event_chain?: {
        authority?: string;
        verify?: string;
        as_of?: string | null;
        lines?: number | null;
        head_seq?: number | null;
        last_at?: string | null;
        bytes_sha256?: string | null;
        subjects?: number | null;
      };
    };
    ledgers?: LedgerRow[];
  };
};

const day = (iso: string | null | undefined) => (iso ? String(iso).slice(0, 10) : null);

function Code({ children }: { children: string }) {
  return (
    <pre tabIndex={0} className="mt-4 overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 px-4 py-3 text-xs leading-6 text-slate-100">
      <code>{children}</code>
    </pre>
  );
}

export default function ClaimMaintenance() {
  const [reg, setReg] = useState<Register | null | undefined>(undefined);
  const [liveState, setLiveState] = useState<LiveState | null>(null);

  useEffect(() => {
    const ac = new AbortController();
    const read = (u: string) =>
      fetch(u, { signal: ac.signal, headers: { accept: "application/json" } }).then((r) =>
        r.ok ? r.json() : Promise.reject(new Error(String(r.status))),
      );
    // The door first, then the static bytes it serves. They are the same bytes by construction
    // (functions/api/claims/register.ts imports this file), so the fallback cannot disagree with
    // the door — and the page still renders the register where Functions are not running, which
    // is how the prerendered snapshot a crawler reads gets the table rather than an error state.
    read(REGISTER)
      .catch(() => read(REGISTER_STATIC))
      .then((j) => setReg(j as Register))
      .catch(() => setReg(null));
    read(LIVE_STATE)
      .then((j) => setLiveState(j as LiveState))
      .catch(() => setLiveState(null));
    return () => ac.abort();
  }, []);

  const subjects = reg?.subjects ?? [];
  const asOf = day(reg?.as_of);
  const ledgerState = liveState?.ledgers;
  const correctionCount = ledgerState?.corrections_in_this_deploy?.count;
  const recheckCounts = ledgerState?.claim_maintenance?.counts ?? {};
  const eventChain = ledgerState?.claim_maintenance?.event_chain;
  const eventCount = eventChain?.lines;
  const registerHead = ledgerState?.ledgers?.find((row) => row.key === "claim-maintenance-register");
  const maintainedSubjects =
    typeof registerHead?.detail?.subjects === "number" ? registerHead.detail.subjects : reg?.totals?.subjects;

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <Helmet>
        <script type="application/ld+json">{JSON.stringify(PAGE_LD)}</script>
      </Helmet>

      <header className="surface-ink border-b border-[var(--ink-border)] text-slate-100">
        <div className="mx-auto max-w-4xl px-5 py-14">
          <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">Track public claims, their sources and changes over time</p>
          <h1 className="mt-3 text-3xl font-bold leading-tight sm:text-4xl">Claim maintenance</h1>
          <p className="mt-5 max-w-3xl text-base leading-7 text-slate-300 sm:text-lg sm:leading-8">
            Follow a public AI claim from its original wording to its latest recorded check. Each record keeps
            the source, date and observed changes together so a reader can review what changed and when.
          </p>
          <div className="mt-7 flex flex-wrap gap-3 text-sm font-semibold">
            <a className="rounded-lg bg-emerald-400 px-4 py-2.5 text-slate-950 hover:bg-emerald-300" href="#register">Inspect the public claim register</a>
            <a className="rounded-lg border border-slate-700 px-4 py-2.5 text-slate-200 hover:border-emerald-400 hover:text-emerald-300" href="mailto:contact@csoai.org?subject=Claim%20maintenance%20enquiry">Discuss a monitoring scope</a>
          </div>
          <p className="mt-4 max-w-3xl text-sm text-slate-400">
            For a scoped enquiry, share the public source, the claim your team relies on and when a change would matter for your decision.
            The register includes claims with and without scheduled checks.
          </p>
          <div className="mt-4 flex flex-wrap gap-4 text-sm">
            <a className="text-slate-200 underline underline-offset-4" href={SPEC}>Read the specification (v0.1)</a>
            <a className="text-slate-200 underline underline-offset-4" href={REGISTER}>Claim register (JSON)</a>
            <a className="text-slate-200 underline underline-offset-4" href={IMPL}>View the reference code</a>
          </div>
          <p className="mt-5 max-w-3xl text-sm text-slate-400">
            The specification defines claim maintenance as the continuous, independent observation of the public claims an organisation makes about itself or its products.
          </p>
          <p className="mt-5 text-sm text-slate-400">
            The specification is dedicated to the public domain under CC0 1.0 — adopt it, fork it or translate it
            without asking us. The reference implementation is MIT. Archived with a persistent identifier we do not
            control: {DOI} (all versions: {CONCEPT_DOI}). {ZENODO_NOTICE} The deposited document of record is served
            here byte for byte: <a className="underline" href={V01_DOC}>claim-maintenance-v0.1.md</a> (
            <a className="underline" href={ZENODO_STATUS_PATH}>status</a>). A DOI makes a document citable; it does not make
            it right.
          </p>
          <p className="mt-3 text-sm text-slate-400">
            Cite as: Council of AI. <em>Claim Maintenance, version 0.1.</em> CSOAI Ltd, 2026-09-22.{" "}
            <a className="underline" href={V01_URL}>{V01_URL}</a> (DOI {DOI}; {ZENODO_NOTICE})
          </p>
          <div className="mt-7 grid grid-cols-2 gap-2 sm:grid-cols-5" aria-label="Live claim register summary">
            {[
              ["Subjects", maintainedSubjects],
              ["Claims", reg?.totals?.claims],
              ["Measured", reg?.totals?.by_state?.CLAIM_MEASURED],
              ["Events", eventCount],
              ["Corrections", correctionCount],
            ].map(([label, value]) => (
              <div key={String(label)} className="rounded-xl border border-slate-700 bg-white/[0.035] px-3.5 py-3">
                <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">{label}</p>
                <p className="mt-1 text-2xl font-black tabular-nums text-white">{value == null ? "—" : String(value)}</p>
              </div>
            ))}
          </div>
        </div>
      </header>

      <section aria-labelledby="flywheel" className="mx-auto max-w-4xl px-5 py-12">
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-5 sm:p-6">
          <p className="font-mono text-[11px] font-bold uppercase tracking-[0.16em] text-emerald-800">How the records fit together</p>
          <h2 id="flywheel" className="mt-2 text-2xl font-bold">Capture → recheck → measure → correct → inspect</h2>
          <p className="mt-3 max-w-3xl leading-7 text-slate-700">
            This page brings together the claim register, records of scheduled rechecks, measurement results and corrections. Each keeps its own history; the links below let you inspect the source records.
          </p>
          <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {[
              ["1 · Capture", REGISTER, `${reg?.totals?.claims ?? "—"} claim rows`],
              ["2 · Recheck", CLAIM_EVENTS, `${recheckCounts.CHANGED_CONFIRMED ?? (ledgerState?.claim_maintenance?.counts == null ? "—" : 0)} changed · ${recheckCounts.FETCH_FAILED ?? (ledgerState?.claim_maintenance?.counts == null ? "—" : 0)} not read (FETCH_FAILED) · ${eventCount ?? "—"} chained events`],
              ["3 · Measure", "/api/gspc", liveState?.public_count?.value ?? "live board"],
              ["4 · Correct", CORRECTIONS, `${correctionCount ?? "—"} corrections`],
              ["5 · Inspect", LIVE_STATE, "Combined data from the source records"],
            ].map(([label, href, note]) => (
              <a key={String(label)} href={String(href)} className="rounded-xl border border-emerald-200 bg-white p-4 hover:border-emerald-400">
                <p className="font-mono text-[11px] font-bold uppercase tracking-[0.12em] text-emerald-800">{label}</p>
                <p className="mt-2 text-sm font-semibold text-slate-900">{note}</p>
              </a>
            ))}
          </div>
          <p className="mt-4 text-sm text-slate-600">
            Verify the event chain at <a className="font-semibold text-emerald-800 underline underline-offset-4" href={CLAIM_EVENTS_HEAD}>the signed summary record</a>. Our own material public capability claims remain a separate record type. <Link className="font-semibold text-emerald-800 underline underline-offset-4" href={PUBLIC_CLAIMS}>Open our claims register</Link>.
          </p>
        </div>
      </section>

      <section aria-labelledby="not" className="mx-auto max-w-4xl px-5 py-12">
        <h2 id="not" className="text-2xl font-bold">What this does not do</h2>
        <p className="mt-3 leading-7 text-slate-700">
          These limits explain how to interpret the records below.
        </p>
        <ul className="mt-5 space-y-3 text-slate-700">
          <li><strong className="text-slate-900">It is not fact-checking.</strong> No verdict is reached about any claim. Where public evidence exists, the claim and the measured value are published side by side; where it does not, that is said plainly.</li>
          <li><strong className="text-slate-900">It is not certification.</strong> No mark, badge, seal or grade arises from any state. There is nothing here to pass or fail, and nobody may display one.</li>
          <li><strong className="text-slate-900">It is not auditing.</strong> No engagement, no agreed scope, no access to non-public records, no opinion addressed to anyone.</li>
          <li><strong className="text-slate-900">It is not reputation scoring.</strong> No score, rank or index may be derived from the state counts. The states describe the evidence available, not the claimant.</li>
          <li><strong className="text-slate-900">It is not adversarial journalism.</strong> No theory of anyone's intent is held or implied. The subject-selection rule is published, because that is the one place an agenda can hide.</li>
          <li><strong className="text-slate-900">It asserts no falsity about anyone.</strong> Nothing published here states or implies that a claim is false, misleading or dishonest — and a listing is neither an endorsement nor an accusation.</li>
        </ul>
      </section>

      <section aria-labelledby="states" className="border-y border-slate-200 bg-slate-50">
        <div className="mx-auto max-w-4xl px-5 py-12">
          <h2 id="states" className="text-2xl font-bold">Four states, and only four</h2>
          <dl className="mt-6 space-y-5">
            {STATES.map(([name, meaning]) => (
              <div key={name}>
                <dt className="font-mono text-sm font-semibold text-emerald-800">{name}</dt>
                <dd className="mt-1 leading-7 text-slate-700">{meaning}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-6 leading-7 text-slate-700">
            The boundary that makes this honest is the one between an <em>observed change</em> and a <em>finding</em>.
            An observed change is: the bytes at this URL differ from the bytes recorded at the previous read. That is
            the whole statement. A finding is: a measurement was performed and produced this value, over this window,
            with this denominator, by this method. A record of the first is never written in the vocabulary of the
            second, and never in the vocabulary of motive.
          </p>
        </div>
      </section>

      <section aria-labelledby="register" className="mx-auto max-w-4xl px-5 py-12">
        <h2 id="register" className="text-2xl font-bold">Claims and their latest recorded checks</h2>
        <p className="mt-3 leading-7 text-slate-700">
          This table is generated from the published claim registers. It shows recorded checks and scheduled reads,
          where available; a listing does not mean a monitoring service has been commissioned.
          {asOf && <> This page is showing the register as of <span className="font-mono">{asOf}</span>.</>}
        </p>

        {reg === undefined && <p className="mt-5 text-sm text-slate-500">Reading the live register…</p>}
        {reg === null && (
          <p className="mt-5 text-sm text-amber-700">
            The register did not load in this browser. It is served directly at{" "}
            <a className="underline" href={REGISTER}>{REGISTER}</a> and as static bytes at{" "}
            <a className="underline" href={REGISTER_STATIC}>{REGISTER_STATIC}</a>.
          </p>
        )}

        {subjects.length > 0 && (
          <>
            <p className="mt-4 text-sm leading-6 text-slate-600">
              <code className="font-mono text-xs">UNSCHEDULED</code> means this registry has no next read currently scheduled. It does not mean a read failed, and being listed here does not mean a monitoring service was commissioned.
            </p>
            <div
              role="region"
              aria-labelledby="claim-maintenance-table-caption"
              tabIndex={0}
              className="mt-4 overflow-x-auto rounded-lg border border-slate-200"
            >
            <table className="w-full text-left text-sm">
              <caption id="claim-maintenance-table-caption" className="sr-only">
                Subjects under claim maintenance and their latest recorded checks
              </caption>
              <thead className="sticky top-0 z-10 bg-slate-100 text-xs uppercase tracking-wide text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-3">Subject</th>
                  <th scope="col" className="px-4 py-3">Claims</th>
                  <th scope="col" className="px-4 py-3">States</th>
                  <th scope="col" className="px-4 py-3">First captured</th>
                  <th scope="col" className="px-4 py-3">Last read</th>
                  <th scope="col" className="px-4 py-3">Next scheduled read</th>
                  <th scope="col" className="px-4 py-3">Registry</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {subjects.map((s) => (
                  <tr key={s.identifier + s.subject}>
                    <th scope="row" className="sticky left-0 bg-white px-4 py-3 font-medium text-slate-900">{s.subject}</th>
                    <td className="px-4 py-3 tabular-nums">{s.claim_count}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {Object.entries(s.states)
                        .filter(([, n]) => n > 0)
                        .map(([k, n]) => `${k} ${n}`)
                        .join(" · ")}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">{day(s.first_captured) ?? "—"}</td>
                    <td className="px-4 py-3 font-mono text-xs">{day(s.last_read) ?? "—"}</td>
                    <td className="px-4 py-3 font-mono text-xs">
                      {claimScheduleLabel(s)}
                    </td>
                    <td className="px-4 py-3">
                      <a className="underline decoration-emerald-600 underline-offset-4" href={s.registry_url}>View source record</a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </>
        )}

        {reg?.disclosures && reg.disclosures.length > 0 && (
          <div className="mt-6 rounded-lg border border-amber-300 bg-amber-50 px-4 py-4 text-sm text-amber-900">
            <p className="font-semibold">Disclosed about our own records</p>
            <ul className="mt-2 space-y-2">
              {reg.disclosures.map((d) => (
                <li key={d.registry_id}>
                  <span className="font-mono text-xs">{d.registry_id}</span> — quoted: “{d.quoted}”. {d.disclosure}
                </li>
              ))}
            </ul>
          </div>
        )}

        <p className="mt-6 text-sm text-slate-600">
          Machine-readable: <a className="underline" href={REGISTER}>{REGISTER}</a> ·{" "}
          <a className="underline" href={REGISTER_STATIC}>static bytes</a>. Filter with{" "}
          <code className="font-mono text-xs">?subject=</code> or <code className="font-mono text-xs">?state=</code>.
        </p>
      </section>

      <section aria-labelledby="run" className="border-y border-slate-200 bg-slate-50">
        <div className="mx-auto max-w-4xl px-5 py-12">
          <h2 id="run" className="text-2xl font-bold">Run it yourself — including against us</h2>
          <p className="mt-3 leading-7 text-slate-700">
            A specification with no runnable implementation is a manifesto. This one captures a claim from any public
            page, extracts the visible text by the rules in §6.3, computes the digests, writes a conforming artifact,
            and verifies one. It has no dependencies. The verifier rejects an artifact whose bytes have been altered
            after the digest was taken — including a rewritten evidence URL, which is the field that has historically
            sat outside the hash.
          </p>
          <Code>{`curl -fL https://councilof.ai/spec/claim-maintenance/v0.2/reference/claim-capture.mjs -o claim-capture.mjs

node claim-capture.mjs --url https://example.com/ \\
  --subject "Example Corp" --identifier example.com --identifier-kind domain \\
  --claim "market leader powering the majority of the sector" \\
  --plan "majority = >50%; capture weekly against the public breakdown" \\
  --out artifact.json

node claim-capture.mjs --verify artifact.json`}</Code>
          <p className="mt-4 leading-7 text-slate-700">
            Verification answers whether these bytes are internally consistent and conform to the state machine. It
            never answers whether a claim is true, and a sound signature over a measurement performed wrongly is a
            sound signature over a wrong number.
          </p>
          <p className="mt-4 text-sm text-slate-600">
            Artifact schema: <a className="underline" href={SPEC_SCHEMA}>claim-artifact-v0.1.schema.json</a> ·
            Specification as Markdown: <a className="underline" href={SPEC_MD}>claim-maintenance-v0.1.md</a> ·
            All versions: <a className="underline" href={SPEC_INDEX}>{SPEC_INDEX}</a>
          </p>
        </div>
      </section>

      <section aria-labelledby="engagements" className="mx-auto max-w-4xl px-5 py-12">
        <h2 id="engagements" className="text-2xl font-bold">Engagements</h2>
        <p className="mt-3"><a className="underline" href="/pilots/agent-authority/membership/">Explore Evidence Membership and try the charter comparison</a></p>
        <p className="mt-3 leading-7 text-slate-700">
          We are a RAS — receipts and evidence as a service. We run claim maintenance for organisations that have to keep their public claims defensible: AI labs,
          regulated firms, procurement teams and standards bodies. Three sizes, one rule.
        </p>
        <ul className="mt-5 space-y-3 text-slate-700">
          <li>
            <strong>Pilot</strong> — ten claims, one full cycle: capture, frozen baseline, one re-read, one signed pack
            and one adjudication. The cheapest way to see the record before committing to a cadence.
          </li>
          <li>
            <strong>Standard</strong> — thirty claims, re-read every month, a signed pack per cycle, and an adjudication
            note for every claim that changed.
          </li>
          <li>
            <strong>Assurance</strong> — one hundred claims, monthly re-read, a 48-hour change notice, and a quarterly
            standards pack suitable for a SAFE or RFC contribution that a human owns.
          </li>
        </ul>
        <h3 className="mt-10 text-xl font-semibold">The human step is part of the product</h3>
        <p className="mt-3 leading-7 text-slate-700">
          Machines fetch, hash, diff, sign and package. A named human adjudicates every material change, approves every
          correction and releases every pack. No automated path may publish a claim about a third party. That is why a
          standards contribution stays a human act: the service produces the evidence a person needs to make it
          defensibly, and never makes the act for them.
        </p>
        <p className="mt-4 leading-7 text-slate-700">
          Scope, cadence and price are agreed in writing per engagement; nothing here is a public price list. To discuss
          one, write to <a className="underline" href="mailto:contact@csoai.org?subject=Claim%20maintenance%20engagement">contact@csoai.org</a>{" "}
          with the claims you want followed and the source you would accept as authoritative.
        </p>
        <p className="mt-4 leading-7 text-slate-700">
          Agents do not need an engagement. Every artefact is purchasable per request over{" "}
          <a className="underline" href="/api/x402">x402</a> — issuance, assembly and cadence — and verification of every
          artefact stays free forever. Payment never creates a measured board cell and never buys a grade.
        </p>
      </section>

      <section aria-labelledby="elsewhere" className="mx-auto max-w-4xl px-5 py-12">
        <h2 id="elsewhere" className="text-2xl font-bold">Where the rest of the record lives</h2>
        <ul className="mt-5 space-y-3 text-slate-700">
          <li>
            <a className="underline decoration-emerald-600 underline-offset-4" href={CORRECTIONS}>The corrections ledger</a> — what we
            got wrong, how it was caught, and the fix, dated. A body that observes other people's claims and does not
            publish its own errors is asking to be trusted rather than checked.
          </li>
          <li>
            <Link href="/claims-register.json" className="underline decoration-emerald-600 underline-offset-4">Our own claims register</Link>{" "}
            — the claims <em>we</em> make about our own capabilities, with the status each has earned. A separate
            document from the register above, and deliberately so: one is what we say about ourselves, the other is
            what we observe about others.
          </li>
          <li>
            <Link href="/methodology" className="underline decoration-emerald-600 underline-offset-4">How we measure</Link> — the
            measurement discipline this specification borrows its vocabulary from. We measure; we do not certify.
          </li>
          <li>
            <Link href="/blog/keeping-ai-claims-current/" className="underline decoration-emerald-600 underline-offset-4">Keeping AI claims current: dates, missed reads and corrections</Link>{" "}
            — a reader's guide to observation dates, missed reads and the corrections trail.
          </li>
        </ul>
        <p className="mt-8 rounded-lg border border-slate-200 bg-slate-50 px-4 py-4 text-sm leading-6 text-slate-700">
          If a record here does not match what you can check, that is a defect and we want it. Write to{" "}
          <a className="underline" href="mailto:contact@csoai.org">contact@csoai.org</a>; corrections are published at{" "}
          <a className="underline" href={CORRECTIONS}>{CORRECTIONS}</a>, where anyone can read them.
        </p>
      </section>
    </div>
  );
}
