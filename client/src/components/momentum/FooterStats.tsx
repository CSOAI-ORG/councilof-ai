/** Compact, source-linked figures from the shared momentum producer. Missing reads stay absent. */
import { pick, useMomentum, type MomentumRead } from "./momentum";

export const FOOTER_IDS = ["registry_csoai_all_time", "registry_meok_all_time", "capsules", "hf_datasets", "mcp_tools", "board"];

const SHORT: Record<string, string> = {
  registry_csoai_all_time: "CSOAI registry downloads",
  registry_meok_all_time: "MEOK registry downloads",
  capsules: "measurement capsules",
  hf_datasets: "open datasets",
  mcp_tools: "MCP tools",
  board: "board axes measured",
};

export default function FooterStats({ injected }: { injected?: MomentumRead }) {
  const read = useMomentum(injected);
  if (read.kind !== "ready") return null;
  const figs = pick(read.payload, FOOTER_IDS);
  if (!figs.length) return null;
  const hasDownloads = figs.some((f) => f.id.startsWith("registry_"));
  return (
    <section aria-labelledby="footer-stats-h" data-testid="footer-stats" className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50/50 px-4 py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="footer-stats-h" className="text-xs font-semibold text-emerald-900">Published reach and tools</h2>
        <a href="/traction/#external-use" className="text-xs text-emerald-800 underline underline-offset-2">Outside use and citations</a>
      </div>
      <ul className="mt-3 grid list-none grid-cols-2 gap-x-4 gap-y-3 p-0 sm:grid-cols-3 lg:grid-cols-6">
        {figs.map((f) => (
          <li key={f.id} className="min-w-0" data-testid={`footer-stat-${f.id}`}>
            <a href={f.source_url} title={`${f.label} · ${f.newest_item_date ? `index signed ${f.as_of.slice(0, 10)}, newest item ${f.newest_item_date}` : `as of ${f.as_of.slice(0, 10)}`} · ${f.source_label}${f.detail ? ` · ${f.detail}` : ""}`} className="block rounded outline-none focus-visible:ring-2 focus-visible:ring-emerald-700">
              <span aria-hidden="true" className="block text-lg font-bold leading-tight tabular-nums text-slate-950">{f.display}</span>
              <span className="sr-only">{f.display_sr} {f.label}, {f.newest_item_date ? `index signed ${f.as_of.slice(0, 10)}, newest item dated ${f.newest_item_date}` : `as of ${f.as_of.slice(0, 10)}`}. Source: {f.source_label}.</span>
              <span aria-hidden="true" className="mt-0.5 block text-[11px] leading-snug text-slate-700">{SHORT[f.id] ?? f.label}</span>
              {f.newest_item_date ? <span aria-hidden="true" data-testid={`footer-stat-${f.id}-newest`} className="block text-[11px] leading-snug text-slate-600">newest batch {f.newest_item_date}</span> : null}
              {typeof f.pending_source_count === "number" ? (
                <span className="block text-[11px] leading-snug text-slate-600">{`${f.pending_source_count} pending source${f.pending_source_count === 1 ? "" : "s"}`}</span>
              ) : null}
            </a>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[11px] leading-relaxed text-slate-600">
        {hasDownloads ? "Cumulative gross registry events, including automated and service reads; counter methods differ. CSOAI and MEOK labels stay separate. " : "Each figure retains its source date. "}
        <a href="/api/momentum" className="underline underline-offset-2">Counts and sources</a>
        {read.origin === "snapshot" ? " · dated build snapshot" : null}
      </p>
    </section>
  );
}
