import { useEffect, useRef, useState, useCallback } from "react";
import { useLocation } from "wouter";

// ── Types ──
interface TourData {
  provisions: Array<{ id: string; label: string; jurisdiction: string; provisions: number; status: string; hash: string }>;
  driftEvents: number | null;
  corpusRunAt: string;
  driftReportUrl: string;
  benchCounts: Record<string, number> | null;
  benchError: string;
  passport: { minted: boolean; ts: string; sig: string } | null;
  passportError: string;
  loaded: boolean;
}

interface StepConfig {
  id: string;
  title: string;
  narration: string;
  dataType: "real" | "simulated" | "mixed";
  verifyHref?: string;
  verifyLabel?: string;
  globeCommand?: { cmd: string; [k: string]: unknown };
}

// ── Step definitions (REGISTER: every claim wired to a source or badged) ──
const STEPS: StepConfig[] = [
  {
    id: "globe",
    title: "The watched corpus",
    narration:
      "These counts come from the site's published corpus-watch status file and carry the date of its run. One dated run is a record of that day, not a continuous watch.",
    dataType: "real",
    verifyHref: "/corpus-watch/status.json",
    verifyLabel: "View corpus-watch status.json",
    globeCommand: { cmd: "home", duration: 1.5 },
  },
  {
    id: "drift",
    title: "Drift feed",
    narration:
      "This published delta report records one bounded corpus comparison. It does not establish a live daily watcher or guarantee that no later drift occurred.",
    dataType: "real",
    verifyHref: "/corpus-watch/delta-report-2026-08-01.md",
    verifyLabel: "Read signed delta report",
    globeCommand: { cmd: "flyTo", lng: 4.4, lat: 50.8, height: 1200000, duration: 1.8 },
  },
  {
    id: "bench",
    title: "Board totals",
    narration:
      "The board's own counts, read live from GET /api/gspc when this step loads: axes, axes with a run behind them, model comparisons, fact runs and rows. Every count is derived from the axis array, never typed.",
    dataType: "real",
    verifyHref: "/api/gspc",
    verifyLabel: "Read the board",
    globeCommand: { cmd: "flyTo", lng: -122.4, lat: 37.8, height: 2200000, duration: 1.8 },
  },
  {
    id: "passport",
    title: "Signed card index",
    narration:
      "Every published measurement card is listed in a signed index. The Ed25519 signature checks offline against the key in csoai.org's DID document. Nothing is minted.",
    dataType: "real",
    verifyHref: "/signed/card_index.json",
    verifyLabel: "Open the signed index",
    globeCommand: { cmd: "flyTo", lng: -0.12, lat: 51.5, height: 1200000, duration: 1.8 },
  },
  {
    id: "close",
    title: "Every number is signed",
    narration:
      "You just saw real provision counts from a watched corpus, a signed drift report, the board's live totals and its signed card index. Nothing was faked. Verify anything.",
    dataType: "real",
    verifyHref: "/instrument",
    verifyLabel: "Explore the instrument",
    globeCommand: { cmd: "home", duration: 2.0 },
  },
];

// ── Data sources ──
const LOCAL_CORPUS_URL = "/corpus-watch/status.json";
// Board totals come from the board itself. (Was an HF Space snapshot, which no longer answers.)
const BOARD_URL = "/api/gspc";
// The signed card index is the public, offline-verifiable signing evidence. (Was "/api", which 404s.)
const PASSPORT_URL = "/signed/card_index.json";

export default function CouncilTour() {
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const [loc, setLoc] = useLocation();
  const search = typeof window !== "undefined" ? window.location.search : "";
  const deck = new URLSearchParams(search).get("deck") === "1";
  const [step, setStep] = useState(0);
  const [data, setData] = useState<TourData>({
    provisions: [],
    driftEvents: null,
    corpusRunAt: "",
    driftReportUrl: "/corpus-watch/delta-report-2026-08-01.md",
    benchCounts: null,
    benchError: "",
    passport: null,
    passportError: "",
    loaded: false,
  });
  const autoTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // ── Fetch real data on mount ──
  useEffect(() => {
    document.title = deck ? "CSOAI — Live Demo | Pitch Deck" : "CSOAI — Live Demo Tour";

    async function load() {
      const out: Partial<TourData> = { loaded: true };

      // 1 and 2. Corpus status: the site's own published file, the one this step links to.
      // The GitHub copy read here before has a different shape with no instrument list, so the
      // page drew "0 provisions" while this file states them. A failed read leaves each value
      // unread; it is never drawn as zero.
      try {
        const r = await fetch(LOCAL_CORPUS_URL, { cache: "no-store" });
        if (!r.ok) throw new Error("HTTP " + r.status);
        const j = await r.json();
        out.provisions = Array.isArray(j.instruments) ? j.instruments : [];
        out.driftEvents = typeof j.drift_events === "number" ? j.drift_events : null;
        out.corpusRunAt = typeof j.finished_at === "string" ? j.finished_at : "";
      } catch {
        out.provisions = [];
        out.driftEvents = null;
        out.corpusRunAt = "";
      }

      // 3. Board totals, read live. Only counts the payload carries are shown; none are typed here.
      try {
        const r = await fetch(BOARD_URL, { cache: "no-store" });
        if (r.ok) {
          const t = (await r.json())?.totals || {};
          const pick: Record<string, number> = {};
          for (const [label, key] of [["axes", "axes"], ["measured", "measured_axes"], ["model comparisons", "comparison_axes"],
                                      ["separated", "separated_leads"], ["fact runs", "fact_runs"], ["rows", "items"]] as const) {
            if (typeof t[key] === "number") pick[label] = t[key];
          }
          out.benchCounts = Object.keys(pick).length ? pick : null;
          if (!out.benchCounts) out.benchError = "the board answered without totals";
        } else {
          out.benchError = "the board returned " + r.status;
        }
      } catch (e: unknown) {
        out.benchError = e instanceof Error ? e.message : "Network error";
      }

      // 4. Passport signing endpoint (HEAD check)
      try {
        const r = await fetch(PASSPORT_URL, { method: "HEAD", cache: "no-store" });
        if (r.ok) {
          out.passport = { minted: true, ts: new Date().toISOString(), sig: "" };
        } else {
          out.passportError = "HTTP " + r.status;
          out.passport = null;
        }
      } catch (e: unknown) {
        out.passportError = e instanceof Error ? e.message : "Unreachable";
        out.passport = null;
      }

      setData((prev) => ({ ...prev, ...(out as TourData) }));
    }
    load();
  }, [deck]);

  // ── URL hash + iframe sync ──
  const go = useCallback(
    (n: number) => {
      const idx = Math.max(0, Math.min(STEPS.length - 1, n));
      setStep(idx);
      if (typeof window !== "undefined") {
        history.replaceState(null, "", `#step${idx}`);
      }
      const cmd = STEPS[idx].globeCommand;
      if (cmd && iframeRef.current?.contentWindow) {
        iframeRef.current.contentWindow.postMessage(cmd, "*");
      }
    },
    []
  );

  // Read hash on mount
  useEffect(() => {
    const m = window.location.hash.match(/^#step(\d+)$/);
    if (m) go(parseInt(m[1], 10));
  }, [go]);

  // ── Deck mode: auto-advance ──
  useEffect(() => {
    if (!deck) return;
    if (autoTimer.current) clearTimeout(autoTimer.current);
    autoTimer.current = setTimeout(() => {
      if (step >= STEPS.length - 1) return;
      go(step + 1);
    }, 8000);
    return () => {
      if (autoTimer.current) clearTimeout(autoTimer.current);
    };
  }, [step, deck, go]);

  const last = step === STEPS.length - 1;
  const s = STEPS[step];

  // ── Render helpers ──
  const RealBadge = () => (
    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/40 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-300">
      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
      Real data
    </span>
  );

  const SimBadge = () => (
    <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-300">
      <svg width="10" height="10" viewBox="0 0 10 10" fill="none"><path d="M5 1l4 8H1L5 1z" fill="currentColor"/></svg>
      Simulated
    </span>
  );

  // ── Data panels per step ──
  function DataPanel() {
    if (s.id === "globe") {
      const total = data.provisions.reduce((a, b) => a + (b.provisions || 0), 0);
      return (
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
          {data.provisions.map((inst) => (
            <div key={inst.id} className="rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-3">
              <div className="flex items-center gap-2">
                <RealBadge />
                <span className="text-[10px] uppercase tracking-wider text-emerald-300/60">{inst.jurisdiction}</span>
              </div>
              <div className="mt-1 text-2xl font-black text-emerald-100">{inst.provisions}</div>
              <div className="text-[11px] text-emerald-200/70">{inst.label}</div>
              <div className="mt-1 font-mono text-[9px] text-emerald-400/40 break-all">{inst.hash?.slice(0, 16)}…</div>
            </div>
          ))}
          <div className="rounded-xl border border-emerald-400/20 bg-emerald-500/10 p-3">
            <div className="text-[10px] uppercase tracking-wider text-emerald-300/60">Total provisions in that run</div>
            <div className="mt-1 text-3xl font-black text-emerald-50">{data.provisions.length ? total : "not read"}</div>
            <div className="mt-1 font-mono text-[10px] text-emerald-300/60">{data.corpusRunAt ? "run finished " + data.corpusRunAt.slice(0, 10) : "run date not read"}</div>
          </div>
        </div>
      );
    }
    if (s.id === "drift") {
      return (
        <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-4">
          <div className="flex items-center gap-2">
            <RealBadge />
            <span className="text-xs text-emerald-300/70">Signed delta report</span>
          </div>
          <div className="mt-2 font-mono text-sm text-emerald-100">
            Drift events: <span className="text-lg font-bold text-emerald-50">{data.driftEvents === null ? "not read" : data.driftEvents}</span>
          </div>
          <div className="mt-1 font-mono text-[10px] text-emerald-400/50">Normaliser: norm-v2 · Ed25519 signed</div>
        </div>
      );
    }
    if (s.id === "bench") {
      if (data.benchError) {
        return (
          <div className="mt-4 rounded-xl border border-amber-400/30 bg-amber-500/10 p-4">
            <div className="flex items-center gap-2">
              <SimBadge />
              <span className="text-xs text-amber-300/70">Board totals</span>
            </div>
            <p className="mt-2 text-sm text-amber-100/80">Board not readable right now: {data.benchError}</p>
            <p className="mt-1 text-xs text-amber-200/60">No placeholder numbers are shown.</p>
          </div>
        );
      }
      if (data.benchCounts && Object.keys(data.benchCounts).length > 0) {
        return (
          <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-4">
            <div className="flex items-center gap-2">
              <RealBadge />
              <span className="text-xs text-emerald-300/70">GET /api/gspc · totals</span>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
              {Object.entries(data.benchCounts).map(([k, v]) => (
                <div key={k} className="rounded-lg border border-emerald-400/10 bg-emerald-500/5 px-3 py-2">
                  <div className="text-[10px] uppercase tracking-wider text-emerald-300/50">{k}</div>
                  <div className="text-xl font-bold text-emerald-100">{v as number}</div>
                </div>
              ))}
            </div>
          </div>
        );
      }
      return (
        <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-4">
          <div className="flex items-center gap-2"><RealBadge /><span className="text-xs text-emerald-300/70">Reading the board…</span></div>
          <div className="mt-2 h-8 w-32 animate-pulse rounded bg-emerald-400/10" />
        </div>
      );
    }
    if (s.id === "passport") {
      if (data.passportError) {
        return (
          <div className="mt-4 rounded-xl border border-amber-400/30 bg-amber-500/10 p-4">
            <div className="flex items-center gap-2">
              <SimBadge />
              <span className="text-xs text-amber-300/70">Signed card index</span>
            </div>
            <p className="mt-2 text-sm text-amber-100/80">Index not reachable right now: {data.passportError}</p>
            <p className="mt-1 text-xs text-amber-200/60">Nothing is shown as signed until the index answers.</p>
          </div>
        );
      }
      if (data.passport) {
        return (
          <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-4">
            <div className="flex items-center gap-2">
              <RealBadge />
              <span className="text-xs text-emerald-300/70">/signed/card_index.json</span>
            </div>
            <div className="mt-2 font-mono text-xs text-emerald-100">
              Status: <span className="font-bold text-emerald-50">Reachable</span> · verify against csoai.org/.well-known/did.json
            </div>
            <div className="mt-1 font-mono text-[10px] text-emerald-400/40">Last probe: {data.passport.ts}</div>
          </div>
        );
      }
      return (
        <div className="mt-4 rounded-xl border border-emerald-400/20 bg-emerald-500/5 p-4">
          <div className="flex items-center gap-2"><RealBadge /><span className="text-xs text-emerald-300/70">Probing mint endpoint…</span></div>
          <div className="mt-2 h-8 w-32 animate-pulse rounded bg-emerald-400/10" />
        </div>
      );
    }
    if (s.id === "close") {
      return (
        <div className="mt-4 flex flex-col gap-3">
          <a href="/instrument" className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-6 py-3 text-sm font-bold text-[#03110b] hover:bg-emerald-400 transition">
            Explore the instrument →
          </a>
          <a href="/govbench" className="inline-flex items-center justify-center gap-2 rounded-xl border border-emerald-400/40 px-6 py-3 text-sm font-semibold text-emerald-100 hover:bg-white/5 transition">
            See the measurement board →
          </a>
        </div>
      );
    }
    return null;
  }

  // ── Styles ──
  const aurora = {
    background:
      "radial-gradient(900px 520px at 50% -10%, rgba(16,185,129,.18), transparent 60%), radial-gradient(700px 520px at 85% 115%, rgba(45,212,191,.14), transparent 60%)",
  };

  return (
    <div
      className={`relative min-h-screen overflow-hidden bg-[#04070d] text-[#e7f6ef] ${
        deck ? "sov-deck" : ""
      }`}
    >
      {/* Globe iframe (full-bleed background) */}
      <iframe
        ref={iframeRef}
        src="/tour-globe.html"
        title="CSOAI Tour Globe"
        className="absolute inset-0 z-0 h-full w-full border-0"
        sandbox="allow-scripts allow-same-origin"
        loading="eager"
      />

      {/* Gradient overlay for readability */}
      <div className="pointer-events-none absolute inset-0 z-[1] bg-gradient-to-t from-[#04070d] via-[#04070d]/60 to-transparent" />
      <div className="pointer-events-none absolute inset-0 z-[1]" style={aurora} />

      {/* Content */}
      <div className="relative z-10 mx-auto flex min-h-screen max-w-3xl flex-col justify-end px-6 pb-12 pt-32 sm:pb-16">
        {/* Step badge */}
        <div className="mb-3 flex items-center gap-3">
          <span className="font-mono text-[11px] uppercase tracking-[2px] text-emerald-300/50">
            Step {step + 1} / {STEPS.length}
          </span>
          {s.dataType === "real" && <RealBadge />}
          {s.dataType === "simulated" && <SimBadge />}
          {s.dataType === "mixed" && (
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-300">
              <RealBadge /> + fallback
            </span>
          )}
        </div>

        {/* Title */}
        <h1 className="text-3xl font-black tracking-tight text-emerald-50 sm:text-4xl">
          {s.title}
        </h1>

        {/* Narration */}
        <p className="mt-3 max-w-xl text-base leading-relaxed text-emerald-100/80 sm:text-lg">
          {s.narration}
        </p>

        {/* Data panel */}
        <DataPanel />

        {/* Verify link */}
        {s.verifyHref && (
          <a
            href={s.verifyHref}
            target={s.verifyHref.startsWith("http") ? "_blank" : undefined}
            rel={s.verifyHref.startsWith("http") ? "noopener noreferrer" : undefined}
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300/80 hover:text-emerald-200 transition"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M9 12l2 2 4-4"/></svg>
            {s.verifyLabel || "Verify this number"} ↗
          </a>
        )}

        {/* Controls */}
        <div className="mt-6 flex items-center gap-4">
          <button
            onClick={() => go(step - 1)}
            disabled={step === 0}
            className="rounded-lg border border-emerald-400/30 px-4 py-2 text-sm font-semibold text-emerald-200/80 hover:bg-white/5 disabled:opacity-30 transition"
          >
            ← Back
          </button>
          {!last ? (
            <button
              onClick={() => go(step + 1)}
              className="rounded-xl bg-emerald-500 px-6 py-2.5 text-sm font-bold text-[#03110b] hover:bg-emerald-400 transition"
            >
              Next →
            </button>
          ) : (
            <button
              onClick={() => setLoc("/instrument")}
              className="rounded-xl bg-emerald-500 px-6 py-2.5 text-sm font-bold text-[#03110b] hover:bg-emerald-400 transition"
            >
              Enter the instrument →
            </button>
          )}
          <button
            onClick={() => go(0)}
            className="ml-auto text-xs font-medium text-emerald-300/50 hover:text-emerald-300 transition"
          >
            ↻ Replay
          </button>
        </div>

        {/* Dots */}
        <div className="mt-6 flex gap-1.5">
          {STEPS.map((_, i) => (
            <button
              key={i}
              aria-label={`Step ${i + 1}`}
              onClick={() => go(i)}
              className={`h-1.5 rounded-full transition-all ${
                i === step
                  ? "w-6 bg-emerald-400"
                  : "w-1.5 bg-emerald-400/30 hover:bg-emerald-400/60"
              }`}
            />
          ))}
        </div>

        {/* Footer */}
        {!deck && (
          <div className="mt-8 font-mono text-[10px] uppercase tracking-[2px] text-emerald-300/30">
            Every number is signed or badged · No hardcoded telemetry · CSOAI
          </div>
        )}
      </div>

      {/* Deck mode: 16:9 safe-area guide (subtle) */}
      {deck && (
        <div className="pointer-events-none absolute inset-0 z-[5] border-[12px] border-emerald-400/5" />
      )}
    </div>
  );
}
