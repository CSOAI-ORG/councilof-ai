// functions/api/feed.xml — RSS 2.0 of estate state changes (watch-subscription v0.2).
//
// The retention primitive from the flywheel doctrine: a changing state you care
// about + a free, no-identity way to watch it. Zero PII (RSS stores nothing on
// the client).
//
// v0.2 (2026-09-16): items are DERIVED at serve time, never typed here.
//   · the GSPC board-count line — live from GET /api/gspc (B-03, 2026-09-15), always first,
//     never a stale count; an honest "unavailable" line when the board cannot be read.
//   · one item per axis report — from /reports/index.json (scripts/build-axis-reports.mjs),
//     each dated by its newest source card, so a new signed card reaches this feed with no
//     code edit. MEASURED carries n; UNMEASURED carries its reason. Nothing carries a grade.
//   · one item for the regulation-findings index — from /signed/findings_index.json, counts
//     read from the file, dated by its as_of.
//   · one item for the mill card root — from /interop/card-root-latest.json, n_leaves and
//     root_sha256 read from the pointer, dated by its as_of, placed directly after the board
//     line. Its count is separate from card_index / root.json / api/gspc; the pointer's own
//     scope wording is carried verbatim. Unreadable or malformed pointer: no item.
// Newest first, capped at 50 derived items after the board line. The hand-typed history that
// used to live here was retired with this change: no test read it, and a feed that is code
// cannot be the durable record — /feeds/corrections.xml and /interop/** are.
import { headFromGet } from "./_head";

interface FeedItem {
  title: string;
  link: string;
  date?: string; // RFC 822, only when the source supplies a real event time
  desc: string;
}

export const CAP = 50;

const esc = (s: string) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const rfc822 = (iso: unknown): string | undefined => {
  const d = new Date(String(iso ?? ""));
  return Number.isNaN(d.getTime()) ? undefined : d.toUTCString();
};

// Feed identity follows the published item's content, never the time a reader
// happened to fetch it. This digest is an RSS identifier, not an attestation.
async function itemGuid(item: FeedItem): Promise<string> {
  const bytes = new TextEncoder().encode(JSON.stringify([item.link, item.title, item.desc, item.date ?? null]));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const hex = Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
  return `${item.link}#sha256-${hex}`;
}

async function fetchJson(origin: string, path: string): Promise<any | null> {
  try {
    const r = await fetch(new URL(path, origin).toString(), { headers: { "User-Agent": "feed.xml/1.0", accept: "application/json" } });
    if (!r.ok) return null;
    return await r.json();
  } catch {
    return null;
  }
}

async function fetchBoardItem(origin: string): Promise<FeedItem> {
  const gspc = await fetchJson(origin, "/api/gspc");
  const t = gspc?.totals;
  if (t?.public_count) {
    return {
      title: `GSPC board: ${t.public_count} — live`,
      link: `${origin}/api/gspc`,
      desc: `Derived live from GET /api/gspc. ${t.model_fleets ?? "?"} model fleets · ${t.fact_runs ?? "?"} fact runs · ${t.items ?? "?"} items. ${t.count_grammar ?? "Cite totals.public_count from GET /api/gspc."}`,
    };
  }
  // Honest fallback: never fabricate a count.
  return {
    title: "GSPC board: live count unavailable",
    link: `${origin}/api/gspc`,
    desc: "The board count could not be derived from GET /api/gspc at this time. Cite totals.public_count directly. Never fabricate a count.",
  };
}

export function reportItems(index: any, origin: string): Array<FeedItem & { sort: number }> {
  const rows: any[] = Array.isArray(index?.reports) ? index.reports : [];
  return rows.map((r) => {
    const measured = r.status === "MEASURED";
    const status = measured ? `MEASURED (n=${r.n} ${r.n_unit ?? ""})`.trim() : "UNMEASURED";
    const obligations = r.obligations === "UNMAPPED" ? "obligations UNMAPPED" : `${r.obligations} crosswalk pointer(s), relevant-to only`;
    const d = new Date(String(r.as_of ?? ""));
    return {
      title: `${r.subject} × ${r.axis}: ${status}`,
      link: `${origin}${r.api ?? `/api/report?subject=${encodeURIComponent(r.slug)}&axis=${encodeURIComponent(r.axis)}`}`,
      date: rfc822(r.as_of),
      sort: Number.isNaN(d.getTime()) ? 0 : d.getTime(),
      desc: `${measured ? "" : `UNMEASURED — ${r.reason ?? "reason not stated"}. `}${r.source_cards ?? "?"} signed source card(s); ${obligations}; ${r.rooted ? "carried by a published card root" : "NOT_YET_ROOTED"}. canonical_sha256 ${r.canonical_sha256 ?? "?"}. Measurement, not certification.`,
    };
  });
}

export function findingsItem(fi: any, origin: string): (FeedItem & { sort: number }) | null {
  const c = fi?.counts;
  if (!c || typeof c.findings !== "number") return null;
  const d = new Date(String(fi.as_of ?? ""));
  return {
    title: `Regulation-findings index: ${c.findings} findings · ${c.models} models · ${c.axes} axes · ${c.regulators} regulators`,
    link: `${origin}/signed/findings_index.json`,
    date: rfc822(fi.as_of),
    sort: Number.isNaN(d.getTime()) ? 0 : d.getTime(),
    desc: `Every locally verified (model × axis) card joined to its crosswalk pointers and statutory fine tier. ${typeof c.unmeasured_cells === "number" ? `${c.unmeasured_cells} of ${c.possible_cells} possible cells are unmeasured and honestly absent. ` : ""}Pointers are relevant-to, never a determination; no fine is asserted owed.`,
  };
}

export function notesItems(idx: any, origin: string): Array<FeedItem & { sort: number }> {
  const rows: any[] = Array.isArray(idx?.notes) ? idx.notes : [];
  return rows
    .filter((n) => typeof n?.title === "string" && n.title && typeof n?.url === "string" && n.url)
    .map((n) => {
      const d = new Date(String(n.date ?? ""));
      return {
        title: `Note: ${n.title}`,
        link: new URL(n.url, origin).toString(),
        date: rfc822(n.date),
        sort: Number.isNaN(d.getTime()) ? 0 : d.getTime(),
        desc: `${n.description ?? ""} Read from /notes/index.json, which is derived from the note pages themselves.`.trim(),
      };
    });
}

export function millRootItem(ptr: any, origin: string): FeedItem | null {
  if (!ptr || typeof ptr !== "object") return null;
  const n = ptr.n_leaves;
  const date = rfc822(ptr.as_of);
  if (typeof n !== "number" || !Number.isFinite(n) || typeof ptr.root_url !== "string" || !ptr.root_url || !date) return null;
  const scope = typeof ptr.scope === "string" && ptr.scope ? ptr.scope : "Its count is separate from /signed/card_index.json, /root.json and /api/gspc.";
  return {
    title: `Mill card root: ${n} leaves`,
    link: new URL(ptr.root_url, origin).toString(),
    date,
    desc: `Mill card root sha256 ${ptr.root_sha256 ?? "?"} (${n} leaves, as_of ${ptr.as_of}). ${scope}`,
  };
}

export async function deriveItems(origin: string): Promise<FeedItem[]> {
  const [board, index, fi, ptr, notes] = await Promise.all([
    fetchBoardItem(origin),
    fetchJson(origin, "/reports/index.json"),
    fetchJson(origin, "/signed/findings_index.json"),
    fetchJson(origin, "/interop/card-root-latest.json"),
    fetchJson(origin, "/notes/index.json"),
  ]);
  const mill = millRootItem(ptr, origin);
  const derived = [...reportItems(index, origin), ...notesItems(notes, origin)];
  const f = findingsItem(fi, origin);
  if (f) derived.push(f);
  if (!derived.length) {
    derived.push({
      title: "Derived items unavailable",
      link: `${origin}/api/report`,
      sort: 0,
      desc: "Neither /reports/index.json nor /signed/findings_index.json could be read from this deployment, so no report items are listed. Nothing is fabricated in their place.",
    });
  }
  derived.sort((a, b) => b.sort - a.sort || a.title.localeCompare(b.title));
  return [board, ...(mill ? [mill] : []), ...derived.slice(0, CAP).map(({ sort: _s, ...i }) => i)];
}

export const onRequestGet: PagesFunction = async (ctx) => {
  const origin = new URL(ctx.request.url).origin;
  const allItems = await deriveItems(origin);

  const items = (await Promise.all(allItems.map(async (i) => `    <item>
      <title>${esc(i.title)}</title>
      <link>${esc(i.link)}</link>
      ${i.date ? `<pubDate>${i.date}</pubDate>` : ""}
      <guid isPermaLink="false">${esc(await itemGuid(i))}</guid>
      <description>${esc(i.desc)}</description>
    </item>`))).join("\n");
  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Council of AI — state changes</title>
    <link>https://councilof.ai/</link>
    <description>MEASURED boards, REPORTED context, regulation-change events and corrections from the independent AI-measurement body. Measurement, not certification. Verification free forever. Derived feeds at /feeds/.</description>
    <language>en-gb</language>
    <atom:link href="${origin}/feed.xml" rel="self" type="application/rss+xml" />
    <atom:link href="${origin}/feeds" rel="alternate" type="text/html" />
${items}
  </channel>
</rss>`;
  return new Response(xml, {
    headers: {
      "content-type": "application/rss+xml; charset=utf-8",
      "cache-control": "public, max-age=1800",
      "access-control-allow-origin": "*",
    },
  });
};

// HEAD answers what GET answers, with no body (functions/api/_head.ts); without it a HEAD falls
// through to a 404. Ratchet: functions/api/_head.coverage.test.ts.
export const onRequestHead = headFromGet(onRequestGet);
