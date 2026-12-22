import { useEffect, useState, lazy, Suspense } from "react";
import { FREE_TOOL_NAMES, PAID_TOOL_NAMES } from "@/lib/mcpTools";
import { mcpRpc } from "@/lib/mcpHttp";
import { Link, useLocation, useSearch } from "wouter";
import { FOCUS } from "@/components/lobby/glass";
import { osDoorHref, osPanelHref } from "@/lib/lobbyLink";
import { BOARD_PANE, type DoorId } from "./doors";
import PublicRootCatalogue from "@/components/gspc/PublicRootCatalogue";
import GspcStreamCard from "./GspcStreamCard";
const OsPanels = lazy(() => import("@/components/OsPanels"));

const VerifyPane = lazy(() => import("@/components/lobby/LobbyVerifyPane"));
const CardsPane = lazy(() => import("@/components/lobby/LobbyCardsPane"));

function BoardDoor() {
  return (
    <div className="space-y-8">
      <BOARD_PANE />
      <PublicRootCatalogue variant="light" />
    </div>
  );
}

function VerifyDoor() {
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Verify a signed card</h2>
        <p className="mt-1 text-sm text-slate-600">
          Recompute the hash and check the signature in your browser. No login. No fee.
        </p>
      </div>
      <Suspense fallback={<div className="py-8 text-center text-sm text-slate-500">Loading…</div>}>
        <VerifyPane />
      </Suspense>
    </div>
  );
}

function CardsDoor() {
  const search = useSearch();
  const [, setLocation] = useLocation();
  return (
    <div className="space-y-4">
      <Suspense fallback={<div className="py-8 text-center text-sm text-slate-500">Loading…</div>}>
        <CardsPane
          onOpenRoute={(path) => {
            if (path === "/gspc-verify" || path.startsWith("/gspc-verify?")) {
              setLocation(osDoorHref("verify", search));
              return;
            }
            window.location.assign(path);
          }}
        />
      </Suspense>
    </div>
  );
}

// The fallback shown when the live /mcp probe fails — which, during the 2026-09-05 outage, is
// what every visitor actually sees. It listed FOUR tools while the door serves twelve, so the
// page understated us most in the exact circumstance where it was the only thing on screen.
// Derived now; the blurbs stay hand-written because only a human can write those.
const TOOL_BLURBS: Record<string, string> = {
  board_totals: "live axis counts",
  get_axis: "single axis detail",
  verify_card: "check a signed card",
  list_cards: "published signed-card index",
  get_root: "the current Merkle root",
  get_card: "one card by id",
  verify_inclusion: "prove a card is under the root",
};

const HARNESS_TOOLS_FALLBACK: { name: string; blurb: string }[] = FREE_TOOL_NAMES.map((name) => ({
  name,
  blurb: TOOL_BLURBS[name] ?? "free read",
}));

type McpProbe =
  | { status: "checking" }
  | { status: "live"; tools: { name: string; blurb: string }[]; ms: number }
  | { status: "down"; error: string };

type ComputeLane =
  | { status: "checking" }
  | {
      status: "ready";
      agui: string;
      listed: string;
      graded: string;
      asOf: string;
      inventory: string;
    }
  | { status: "down"; error: string };

function HarnessDoor() {
  const [probe, setProbe] = useState<McpProbe>({ status: "checking" });
  const [lane, setLane] = useState<ComputeLane>({ status: "checking" });

  useEffect(() => {
    let cancelled = false;
    const t0 = performance.now();
    (async () => {
      try {
        const data = await mcpRpc("tools/list");
        if (data.error) throw new Error(data.error.message || "MCP tools/list failed");
        const tools = ((data?.result?.tools as { name?: string; description?: string }[]) || [])
          .filter((t) => t?.name)
          .map((t) => ({
            name: String(t.name),
            blurb: String(t.description || "").split(".")[0].slice(0, 72) || "MCP tool",
          }));
        if (cancelled) return;
        if (!tools.length) throw new Error("tools/list returned no tools");
        setProbe({ status: "live", tools, ms: Math.round(performance.now() - t0) });
      } catch (e) {
        if (cancelled) return;
        setProbe({
          status: "down",
          error: e instanceof Error ? e.message : "unreachable",
        });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/compute", { headers: { accept: "application/json" } });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const j = await res.json();
        if (cancelled) return;
        const listed =
          typeof j?.census?.n_unique_ids === "number"
            ? Number(j.census.n_unique_ids).toLocaleString("en-GB")
            : "see digest";
        // Absent is UNCHECKABLE, never a typed "0" (a zero here would be an invented measurement).
        const graded = typeof j?.census?.n_measured === "number" ? String(j.census.n_measured) : "UNCHECKABLE";
        setLane({
          status: "ready",
          agui: String(j?.agui?.status || "unconfigured"),
          listed,
          graded,
          asOf: typeof j?.census?.as_of === "string" ? j.census.as_of : "as_of in the digest",
          inventory: String(j?.runpod?.inventory_kind || "unmeasured"),
        });
      } catch (e) {
        if (cancelled) return;
        setLane({
          status: "down",
          error: e instanceof Error ? e.message : "unreachable",
        });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const tools = probe.status === "live" ? probe.tools : HARNESS_TOOLS_FALLBACK;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Measurement harness</h2>
        <p className="mt-1 text-sm text-slate-600">
          Census lists. RunPod / grokbot grades. This door is a view — not a second scoreboard.
        </p>
      </div>
      <div
        className={`flex flex-wrap items-center gap-3 rounded-xl border px-4 py-3 text-sm ${
          probe.status === "live"
            ? "border-emerald-200 bg-emerald-50 text-emerald-900"
            : probe.status === "down"
              ? "border-amber-200 bg-amber-50 text-amber-950"
              : "border-slate-200 bg-slate-50 text-slate-700"
        }`}
        role="status"
        aria-live="polite"
      >
        <span
          className={`h-2 w-2 rounded-full ${
            probe.status === "live"
              ? "bg-emerald-500"
              : probe.status === "down"
                ? "bg-amber-500"
                : "animate-pulse bg-slate-400"
          }`}
          aria-hidden="true"
        />
        {probe.status === "checking" && <span>Probing MCP endpoint…</span>}
        {probe.status === "live" && (
          <span>
            MCP live · {probe.tools.length} tools · {probe.ms} ms
          </span>
        )}
        {probe.status === "down" && (
          <span>
            MCP probe failed ({probe.error}). Showing the known free tool names — try again from your client.
          </span>
        )}
        <a href="https://councilof.ai/mcp" className={`ml-auto font-medium underline-offset-2 hover:underline ${FOCUS}`}>
          https://councilof.ai/mcp
        </a>
      </div>
      <div
        className={`rounded-xl border px-4 py-3 text-sm ${
          lane.status === "ready" && lane.agui === "live"
            ? "border-emerald-200 bg-emerald-50 text-emerald-900"
            : "border-amber-200 bg-amber-50 text-amber-950"
        }`}
        role="status"
        aria-live="polite"
      >
        {lane.status === "checking" && <p>Reading GET /api/compute…</p>}
        {lane.status === "down" && (
          <p>
            Compute probe failed ({lane.error}). Cite{" "}
            <a className="font-medium underline" href="/api/compute">
              GET /api/compute
            </a>
            . Nothing fabricated.
          </p>
        )}
        {lane.status === "ready" && (
          <div className="space-y-1">
            <p>
              AG-UI wire · {lane.agui}
              {lane.agui === "unconfigured"
                ? " — set AGUI_WIRE_URL on Pages to the RunPod :8785 tunnel."
                : "."}{" "}
              RunPod inventory · {lane.inventory}.
            </p>
            <p>
              Census · {lane.listed} listings observed · {lane.graded} graded · {lane.asOf}. DISCOVERED,
              not MEASURED.
            </p>
          </div>
        )}
        <a href="/api/compute" className={`mt-2 inline-block font-medium underline-offset-2 hover:underline ${FOCUS}`}>
          GET /api/compute
        </a>
      </div>
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold text-slate-900">MCP endpoint</h3>
        <code className="mt-2 block rounded-lg bg-slate-100 px-3 py-2 font-mono text-sm text-slate-800">
          https://councilof.ai/mcp
        </code>
        <ul className="mt-4 space-y-2 text-sm text-slate-700">
          {tools.map((t) => (
            <li key={t.name} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
              <span>
                <code className="font-mono text-slate-600">{t.name}</code>
                {" — "}
                {t.blurb}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-slate-500">
          {FREE_TOOL_NAMES.length} free tools plus {PAID_TOOL_NAMES.length} x402-metered tools when live. COMPUTE is a Council OS terminal function, not another MCP tool.
        </p>
      </div>
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold text-slate-900">Grokbot terminal</h3>
        <p className="mt-1 text-sm text-slate-600">
          VERIFY · BOARD · AXIS · CENSUS · CORRECT · WATCH · COMPUTE. A Hub id is DISCOVERED, never
          MEASURED.
        </p>
      </div>
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="font-semibold text-slate-900">AG-UI panel (optional chrome)</h3>
        <p className="mt-1 text-sm text-slate-600">
          MCP is the portable OS. Never an iframe of /os or /products. The RunPod wire is{" "}
          <code className="font-mono">AGUI_WIRE_URL</code> → <code className="font-mono">/api/agui/*</code>.
          AG-UI presents live GSPC inside streams — GET /api/agui/gspc-state (STATE_DELTA) and GET /api/gspc. Never paste scores.
        </p>
        <div className="mt-3">
          <GspcStreamCard />
        </div>
        <p className="mt-3 text-xs text-slate-600" data-testid="a2ui-surface-note">
          Renderer lane: <a className="font-medium underline" href="/api/a2ui">GET /api/a2ui</a> describes the
          A2UI v1.0 Candidate projection; <a className="font-medium underline" href="/api/a2ui/gspc">GET /api/a2ui/gspc</a>
          carries the same living GSPC source as NDJSON. Candidate protocol support, not certification.
        </p>
        <p className="mt-3 text-xs text-slate-600" data-testid="w3c-agent-conformance-draft">
          Draft opening only:{" "}
          <a
            className="font-medium underline-offset-2 hover:underline"
            href="https://www.w3.org/community/agent-conformance/"
            target="_blank"
            rel="noreferrer"
          >
            W3C Agent Conformance and Benchmarking Community Group
          </a>
          {" "}
          — Nick joins. Measurement credential, never certification. No endorsement, affiliation, or
          conformance claim.
        </p>
        <div className="mt-3 space-y-1.5 font-mono text-xs">
          <div className="rounded bg-slate-100 px-2 py-1 text-slate-700">{osPanelHref("board")}</div>
          <div className="rounded bg-slate-100 px-2 py-1 text-slate-700">{osPanelHref("verify")}</div>
          <div className="rounded bg-slate-100 px-2 py-1 text-slate-700">{osPanelHref("cards")}</div>
          <div className="rounded bg-slate-100 px-2 py-1 text-slate-700">{osPanelHref("harness")}</div>
        </div>
      </div>
    </div>
  );
}

function SpaceDoor() {
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Council Space</h2>
        <p className="mt-1 text-sm text-slate-600">
          The governed arena — rounds graded deterministically, never by a model jury.
        </p>
      </div>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <iframe
          title="Council Space arena"
          src="/gspc-arena?embed=1"
          className="h-[70vh] w-full border-0"
        />
      </div>
      <Link
        href="/gspc-arena"
        className={`inline-flex items-center text-sm font-semibold text-emerald-800 hover:underline ${FOCUS}`}
      >
        Open the Arena as a full page →
      </Link>
    </div>
  );
}

function assessCopy(task: string | null) {
  if (task === "pricing-overview") {
    return {
      title: "How the free rail works",
      lead: (
        <>
          Verify is free forever. A grade is never sold. Machine-request prices
          appear in each x402 quote. Annual evidence membership has a{" "}
          <a href="/pilots/agent-authority/membership/#review-options" className="font-semibold text-emerald-800 underline underline-offset-4">separate guide to fees and scope</a>.
          {" "}Membership checkout is not configured; confirm a written scope and
          invoice before ordering.
        </>
      ),
      body: "Start a signed assessment. What it finds is what it reports. Empty cells stay empty.",
      cta: "Start a free assessment →",
    };
  }
  if (task === "enterprise-start") {
    return {
      title: "Measure an enterprise system",
      lead: "Deterministic checks against the rules that govern your system.",
      body: "The card records what the model did, not an approval. We do not remediate and we do not certify.",
      cta: "Start assessment →",
    };
  }
  return {
    title: "Get measured",
    lead: "Run an assessment against the rules that govern your system.",
    body: "Deterministic checks against frozen provisions. What it finds is what it reports.",
    cta: "Start assessment →",
  };
}

function AssessDoor() {
  const search = useSearch();
  const task = new URLSearchParams(search).get("task");
  const copy = assessCopy(task);
  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-bold text-slate-900">{copy.title}</h2>
        <p className="mt-1 text-sm text-slate-600">{copy.lead}</p>
      </div>
      <p className="text-sm text-slate-600">{copy.body}</p>
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
        <iframe
          title="Get measured"
          src="/assess?embed=1"
          className="h-[70vh] w-full border-0"
        />
      </div>
      <Link
        href="/assess"
        className={`inline-flex items-center text-sm font-semibold text-emerald-800 hover:underline ${FOCUS}`}
      >
        {copy.cta}
      </Link>
    </div>
  );
}


function SwiftX402Door() {
  return (
    <div className="space-y-6" data-testid="os-door-swift-x402">
      <div>
        <h2 className="text-xl font-bold text-slate-900">SWIFT census + x402 doors</h2>
        <p className="mt-1 text-sm text-slate-600">
          Readers only — SWIFT (<code>GET /api/swift</code>) and XRPL (<code>GET /api/xrpl</code>) cite live
          fields, never typed. SWIFT is TARGETS/coverage, not clients; measured stays empty until a
          frozen run lands. Figures below name their endpoint. Board scores stay{" "}
          <code>GET /api/gspc</code> only.
        </p>
      </div>
      <Suspense fallback={<div className="py-8 text-center text-sm text-slate-500">Loading panels…</div>}>
        <OsPanels />
      </Suspense>
      <section className="rounded-2xl border border-slate-200 bg-white p-4" data-testid="os-x402-doors">
        <h3 className="text-sm font-semibold text-slate-800">x402 — live Base · verify free</h3>
        <p className="mt-1 text-[13px] text-slate-600">
          Discovery <code>/.well-known/x402.json</code> mode live · Base <code>eip155:8453</code> · payTo merchant ≠ payer.
          Free door amount 0 stays free. <code>settled_usdc</code> stays null until an EDGE non-self
          settle. Self-settle is not revenue. A grade is never sold.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <a className="rounded-lg border border-emerald-700/30 bg-emerald-50 px-3 py-1.5 text-sm font-semibold text-emerald-900" href="/gspc-verify">Verify (free)</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/api/free-door">/api/free-door · amount 0</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/.well-known/x402.json">x402 discovery</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/api/x402">/api/x402 catalog</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/api/swift">/api/swift reader</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/api/xrpl">/api/xrpl reader</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/pay">/pay desk</a>
          <a className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-slate-800" href="/interop/x402-challenge/">x402-challenge</a>
        </div>
      </section>
      <section className="rounded-2xl border border-amber-200 bg-amber-50/60 p-4" data-testid="os-x402-metamask-next">
        <h3 className="text-sm font-semibold text-slate-800">MetaMask next — estate EDGE doors</h3>
        <p className="mt-1 text-[13px] text-slate-600">
          Open each door for its live 402 challenge — amounts live at the 402, never typed here.
          Payer must ≠ payTo. Self-wallet settles are receipts, not revenue. Free-door is skipped
          on purpose.
        </p>
        <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-[13px] text-slate-800">
          <li>
            <a className="font-semibold text-emerald-800 underline" href="/api/request-attestation?subject=demo">
              /api/request-attestation
            </a>{" "}
            · issuance · amount at 402
          </li>
          <li>
            <a className="font-semibold text-emerald-800 underline" href="/api/proof?bundle=1">
              /api/proof?bundle=1
            </a>{" "}
            · assembly · amount at 402
          </li>
          <li>
            <a className="font-semibold text-emerald-800 underline" href="/api/signed-data-feed?feed=1">
              /api/signed-data-feed?feed=1
            </a>{" "}
            · assembly · amount at 402
          </li>
          <li>
            <a className="font-semibold text-emerald-800 underline" href="/api/rwa/evidence?asset=RLUSD">
              /api/rwa/evidence?asset=RLUSD
            </a>{" "}
            · issuance · amount at 402
          </li>
          <li>
            <a className="font-semibold text-emerald-800 underline" href="/api/receipts/batch">
              /api/receipts/batch
            </a>{" "}
            · assembly · amount at 402
          </li>
        </ol>
      </section>
    </div>
  );
}

export default function OsDoorBody({ door }: { door: DoorId }) {
  if (door === "verify") return <VerifyDoor />;
  if (door === "cards") return <CardsDoor />;
  if (door === "harness") return <HarnessDoor />;
  if (door === "space") return <SpaceDoor />;
  if (door === "assess") return <AssessDoor />;
  if (door === "swift") return <SwiftX402Door />;
  return <BoardDoor />;
}
