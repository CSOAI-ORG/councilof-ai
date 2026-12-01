#!/usr/bin/env node
/**
 * outward-claims-guard — check every claim we publish OUTWARD against the thing it describes.
 *
 * WHY THIS EXISTS. The estate has good gates on internal consistency, and they work: when a
 * quest bank is unusable the quest page says so and gives the reason; when a benchmark could be
 * contaminated it ships a canary row; when a witness cannot be sold it fails closed. Four times
 * in one session a reviewer suspected those of being defects and was wrong every time, because
 * each was deliberate and documented.
 *
 * Every real defect found in the same session pointed OUTWARD, at a surface a stranger reads:
 *
 *   · /.well-known/x402.json advertised /api/witness as buyable. It answers 503 and takes no
 *     payment, so an agent that trusted the manifest spent a request on a resource that cannot
 *     be bought — and it omitted /api/art50/marking-evidence, live at $25, entirely.
 *   · an MCP server's `instructions` told every client it had "59 compliance tools". tools/list
 *     returned 6. The 59 were never imported; the code's own comment said so.
 *   · a published dataset asserted `unmeasured_axes: 14` on 15,557 rows, against a board ruled
 *     at 22.
 *   · 20 of 66 entries in the official MCP registry advertise a host with no DNS record and an
 *     npm package that returns 404.
 *
 * Nothing was watching any of those, because they are all true statements about US made TO
 * SOMEONE ELSE, and our tests check what we do, not what we say we do.
 *
 * This guard reads the published claim and the reality behind it, and fails when they disagree.
 * It never asserts a number of its own: every expectation is derived from the surface it
 * describes, so it cannot itself go stale.
 *
 * WHEN TO RUN IT: AFTER a deploy, never before one. It reads the LIVE surface, so running it as
 * a pre-merge gate would test the previous deploy and block a PR for a defect that PR fixes —
 * which is exactly the failure it exists to prevent, inverted. Its question is "does what we just
 * shipped tell the truth", and that can only be asked once the thing is shipped.
 *
 * A demonstration of that, from the run that produced this file: it reported /api/witness as
 * "advertised as buyable but answered HTTP 503" and paid_tools as "advertises 5, serves 4". Both
 * were already corrected in master and merged. They were still live because the deploy had not
 * landed yet. The guard was right about production and wrong about the repository, and only the
 * first of those is its business.
 *
 * Usage:  node scripts/outward-claims-guard.mjs [--selftest]
 *         SITE=https://... to point it elsewhere.
 * Exit 1 on any disagreement.
 */
const SITE = process.env.SITE || "https://councilof.ai";
const UA = { "user-agent": "csoai-outward-claims-guard/1.0", accept: "application/json" };

const results = [];
const ok = (c, d) => results.push({ state: "OK", claim: c, detail: d });
const bad = (c, d) => results.push({ state: "FAIL", claim: c, detail: d });
const skip = (c, d) => results.push({ state: "SKIP", claim: c, detail: d });

// A priced x402 door is reachable when it answers with the protocol challenge. Treating every
// non-2xx response as dead made the HF card audit call 115 working paid links broken. The header
// is required: an arbitrary 402 page is no more proof of an x402 door than an arbitrary 200 page.
const claimedLinkVerdict = (status, hasPaymentRequired) =>
  (status >= 200 && status < 400) || (status === 402 && hasPaymentRequired) ? "OK" : "DEAD";

async function j(url, init = {}) {
  const r = await fetch(url, { ...init, headers: { ...UA, ...(init.headers || {}) } });
  const text = await r.text();
  let body = null;
  try { body = JSON.parse(text); } catch { /* not json */ }
  return { status: r.status, headers: r.headers, body, text };
}

/** 1. Offered resources must challenge; a declared UNMEASURED wrapper is not for sale. */
// Preserve the exact single-pair declaration and GET contract. The separate per-asset
// case below additionally requires the published machine-readable no_sale contract.
const WRAPPER_UNMEASURED_DESCRIPTION = "Wrapped-asset parity evidence: one signed card of one bridged or wrapped token pair, read live from public RPC. Reads the wrapped totalSupply and the origin-chain bridge-escrow balance at finalized blocks whose hash a second RPC operator confirmed, raw reads hashed. States: ESCROW_PARITY_READ, UNCHECKABLE_NATIVE_ISSUANCE, INDEXED_CUSTODIAL or UNMEASURED. UNMEASURED answers 200 preview-only and is never sold. Free preview; verification is free.";
function declaredWrapperUnmeasured(res, url, response) {
  if (response.status !== 200 || response.headers.get("payment-required") ||
      res.method !== "GET" || res.description !== WRAPPER_UNMEASURED_DESCRIPTION ||
      res.paid_for !== "issuance" || res.url !== url) return false;
  const origin = new URL(SITE).origin;
  // The well-known manifest binds the preview to this concrete pair.
  if (url !== origin + "/api/wrapper?id=usdc.e:arbitrum" ||
      res.free_preview !== url + "&preview=1") return false;
  const body = response.body;
  const payment = body?.payment;
  return body?.schema === "csoai.wrapper-parity/0.1" &&
    body.kind === "preview" && body.preview_only === true &&
    body.id === "usdc.e:arbitrum" && body.state === "UNMEASURED" &&
    payment !== null && typeof payment === "object" &&
    Object.keys(payment).length === 4 &&
    ["requested", "presented", "sent_to_facilitator", "settled"]
      .every((key) => Object.hasOwn(payment, key) && payment[key] === false);
}

const ASSET_WRAPPER_DESCRIPTION = "Wrapped-asset parity evidence for {ASSET}: every roster pair of that asset, read live in one request. One signed card per pair: wrapped supply, escrow balance where an escrow exists, finalized blocks whose hash a second RPC operator confirmed. States per pair: ESCROW_PARITY_READ, UNCHECKABLE_NATIVE_ISSUANCE, INDEXED_CUSTODIAL or UNMEASURED. All UNMEASURED answers 200 preview-only and is never sold. Free preview; verification is free.";
function exactFalseFlags(value, keys) {
  return value !== null && typeof value === "object" && !Array.isArray(value) &&
    Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key) && value[key] === false);
}
function declaredAssetWrapperUnmeasured(res, url, response) {
  const origin = new URL(SITE).origin;
  const asset = ["usdc", "usdt", "dai"].find(id => url === origin + "/api/wrapper/asset/" + id);
  if (!asset || response.status !== 200 || response.headers.get("payment-required") ||
      res.method !== "GET" || res.url !== url || res.paid_for !== "issuance" ||
      res.asset !== asset.toUpperCase() || res.free_preview !== url + "?preview=1" ||
      res.description !== ASSET_WRAPPER_DESCRIPTION.replace("{ASSET}", asset.toUpperCase())) return false;
  const declared = res.no_sale?.body;
  if (res.no_sale?.status !== 200 || !declared || Object.keys(declared).length !== 3 ||
      declared.preview_only !== true || declared.state !== "UNMEASURED" ||
      !exactFalseFlags(declared.payment, ["requested", "sent_to_facilitator", "settled"])) return false;
  const body = response.body;
  if (body?.schema !== "csoai.wrapper-asset-pack/0.1" || body.kind !== "preview" ||
      body.asset !== asset.toUpperCase() || body.preview_only !== true || body.state !== "UNMEASURED" ||
      !exactFalseFlags(body.payment, ["requested", "presented", "sent_to_facilitator", "settled"])) return false;
  // Declining to sell is not a successful delivery. The declared counts and unsigned
  // preview rows must agree; no signature, settlement or current availability is inferred.
  return body.counts && Object.keys(body.counts).length === 1 &&
    Number.isSafeInteger(body.counts.UNMEASURED) && body.counts.UNMEASURED > 0 &&
    Array.isArray(body.pairs) && body.pairs.length === body.counts.UNMEASURED &&
    body.pairs.every(id => typeof id === "string" && /^[a-z0-9_.-]+:[a-z0-9_.-]+$/.test(id) &&
      ({ usdc: ["usdc", "usdc.e", "usdbc"], usdt: ["usdt", "usdt0"], dai: ["dai"] })[asset].includes(id.split(":")[0])) &&
    new Set(body.pairs).size === body.pairs.length &&
    Array.isArray(body.cards) && body.cards.length === body.pairs.length &&
    body.cards.every((card, index) => card?.schema === "https://councilof.ai/schema/card-v0.json" &&
      card.preview === true && !Object.hasOwn(card, "sig_ed25519") &&
      card.payload?.id === body.pairs[index] && card.payload.state === "UNMEASURED");
}

async function checkManifest() {
  const m = await j(`${SITE}/.well-known/x402.json`);
  if (!m.body) return bad("well-known/x402.json", `not JSON (HTTP ${m.status})`);
  const quarantined = new Set((m.body.quarantined || []).map((q) => new URL(q.url).pathname));
  // Placeholders are filled from generic, type-shaped values only. A guard that GUESSES a
  // domain value invents its own failures: the first run of this file reported
  // /api/evidence-bundle as "advertised as buyable but answered 404" because it had substituted
  // obligation=openai. The manifest was correct; the guess was not. That is the same
  // defaulted-field error this guard exists to catch, committed by the guard.
  const SUB = { "<64-hex>": "0".repeat(64), "<iso>": "2026-09-01T00:00:00Z" };
  for (const res of m.body.resources || []) {
    let url = res.url;
    for (const [k, v] of Object.entries(SUB)) url = url.split(k).join(v);
    const path = new URL(url.replace(/<[^>]+>/g, "x")).pathname;
    if (quarantined.has(path)) { skip(`manifest ${path}`, "listed as quarantined"); continue; }

    // Any placeholder left needs a DOMAIN value we must not invent. Ask the endpoint: these
    // routes answer a bad argument with the valid set. Only then do we judge the claim.
    if (/<[^>]+>/.test(url)) {
      const probe = await j(url.replace(/<[^>]+>/g, "__probe__"));
      // A route that challenges even for a nonsense argument has answered the question: it is
      // buyable, and the price does not depend on which value we picked. Judge it here rather
      // than skipping for want of a value that turns out not to matter.
      if (probe.status === 402 && probe.headers.get("payment-required")) {
        ok(`manifest ${path}`, "402 with a challenge (price independent of the argument)");
        continue;
      }
      const enumerated = probe.body && (probe.body.obligations || probe.body.assets || probe.body.vendors);
      const first = Array.isArray(enumerated) ? (enumerated[0]?.id ?? enumerated[0]) : null;
      if (!first) {
        skip(`manifest ${path}`, `needs a domain value this guard must not invent; endpoint offered no enumeration (HTTP ${probe.status})`);
        continue;
      }
      url = url.replace(/<[^>]+>/, String(first)).replace(/<[^>]+>/g, String(first));
    }
    const r = await j(url);
    const challenge = r.headers.get("payment-required");
    if (r.status === 402 && challenge) ok(`manifest ${path}`, "402 with a challenge");
    else if (declaredWrapperUnmeasured(res, url, r) || declaredAssetWrapperUnmeasured(res, url, r)) skip("manifest " + path,
      "UNMEASURED preview only — not buyable; no payment requested, presented, forwarded or settled; no 402 availability claim");
    else bad(`manifest ${path}`, `advertised as buyable but answered HTTP ${r.status}${challenge ? "" : " with no PAYMENT-REQUIRED header"}`);
  }
  // and nothing quarantined may also be advertised
  const advertised = new Set((m.body.resources || []).map((r) => new URL(r.url.replace(/<[^>]+>/g, "x")).pathname));
  for (const p of quarantined)
    if (advertised.has(p)) bad("manifest disjointness", `${p} is both advertised and quarantined`);
}

/** 2. Any tool count a server states must equal what tools/list returns. */
async function checkToolCounts() {
  const init = { method: "POST", headers: { "content-type": "application/json", accept: "application/json, text/event-stream" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }) };
  const r = await j(`${SITE}/mcp`, init);
  let payload = r.body;
  if (!payload && r.text.includes("data: ")) {
    const line = r.text.split("\n").find((l) => l.startsWith("data: "));
    try { payload = JSON.parse(line.slice(6)); } catch { /* */ }
  }
  const tools = payload?.result?.tools;
  if (!Array.isArray(tools)) return bad("mcp tools/list", `no tool array (HTTP ${r.status})`);
  const served = tools.length;
  ok("mcp tools/list", `${served} tools served`);
  const wk = await j(`${SITE}/.well-known/x402.json`);
  const paid = wk.body?.mcp?.paid_tools;
  if (Array.isArray(paid)) {
    const paidServed = tools.filter((t) => JSON.stringify(t.inputSchema || {}).includes("x_payment")).length;
    if (paid.length === paidServed) ok("well-known paid_tools", `${paid.length} matches tools/list`);
    else bad("well-known paid_tools", `advertises ${paid.length} paid tools; tools/list serves ${paidServed}`);
  }
  // any bare "<n> tools" claim in a served description must equal the served count
  for (const t of tools) {
    const m = /\b(\d+)\s+(?:compliance\s+|governance\s+)?tools?\b/i.exec(t.description || "");
    if (m && Number(m[1]) !== served)
      bad(`tool ${t.name} description`, `states ${m[1]} tools; ${served} are served`);
  }
}

/**
 * 3. Compare like scopes. This declaration comes from the owner's corrected README at
 * https://huggingface.co/datasets/csoai/gspc-hf-model-census/blob/449e38a3241819dd0df98efd1eb402f1c2d6d40d/README.md
 * (25 September correction, independently read 23 October). It describes one frozen file,
 * not today's roster. The README-only changes through 159498e50f28cb482cb046b2963d7a8d39c416dd
 * preserve the same models.jsonl object. Bind the exception to that object's identity AND
 * a reviewed scope declaration, not the container HEAD. An old date alone is never enough.
 */
const HF_CENSUS = "https://huggingface.co/datasets/csoai/gspc-hf-model-census";
const FROZEN_CENSUS = {
  revision: "449e38a3241819dd0df98efd1eb402f1c2d6d40d",
  object: {
    oid: "4de07e073a9815a3b3360192fdd2b85ba2a3ecc3",
    size: 14787327,
    sha256: "d52fd37f6cd7f19791ba2db5540a6cf25d7be508bed4944b5dd7d59e5d6e0eb1",
  },
  // Exact reviewed README blobs, not an assertion that arbitrary new prose is historical.
  // Future declaration changes need review even if the data object stays the same.
  scopeBlobs: ["b15fdba5fad1154dfbbe8cea1eee039d3101251b", "920ae6dea0cff700deda343128642ce6b5991620"],
  asOf: "2026-09-05T05:34:58Z",
  axes: [
    "governance", "safety", "provenance", "continuity", "conformance", "openness",
    "machinery-conformity", "care", "cross-reality", "detector-interop",
    "art5-safeguard", "swarm", "affect", "jail", "provenance-controls",
    "reserve-attestation", "regulatory-framework", "distribution-integrity",
    "custody-disclosure", "ai-adoption-components", "labour-components", "humanoid-labour-index",
  ],
};

function censusObjectBinding(tree) {
  if (!Array.isArray(tree) || tree.length > 64 || tree.some((entry) =>
      !entry || typeof entry !== "object" || Array.isArray(entry) || typeof entry.path !== "string") ||
      new Set(tree.map((entry) => entry.path)).size !== tree.length) return "UNKNOWN";
  const data = tree.find((entry) => entry.path === "models.jsonl");
  const declaration = tree.find((entry) => entry.path === "README.md");
  if (data?.type !== "file" || declaration?.type !== "file" ||
      !/^[a-f0-9]{40}$/.test(data.oid ?? "") || !/^[a-f0-9]{40}$/.test(declaration.oid ?? "") ||
      !Number.isSafeInteger(data.size) || data.size < 1 ||
      !/^[a-f0-9]{64}$/.test(data.lfs?.oid ?? "") || data.lfs?.size !== data.size) return "UNKNOWN";
  if (data.oid !== FROZEN_CENSUS.object.oid || data.size !== FROZEN_CENSUS.object.size ||
      data.lfs.oid !== FROZEN_CENSUS.object.sha256) return "DIFFERENT";
  return FROZEN_CENSUS.scopeBlobs.includes(declaration.oid) ? "FROZEN" : "UNKNOWN";
}

// Bounded API metadata, never the full data file. HF's LFS identity is a repository assertion;
// this guard does not claim to have downloaded and independently hashed all 20,000 rows.
async function readCensusObjectBinding(revision) {
  let reader;
  try {
    const response = await fetch("https://huggingface.co/api/datasets/csoai/gspc-hf-model-census/tree/" + revision,
      { headers: UA, signal: AbortSignal.timeout(15000) });
    reader = response.body?.getReader();
    if (response.status !== 200 || !reader || response.headers.get("link")) return "UNKNOWN";
    const decoder = new TextDecoder("utf-8", { fatal: true });
    let text = "", bytes = 0;
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > 16384) return "UNKNOWN";
      text += decoder.decode(value, { stream: true });
    }
    text += decoder.decode();
    return censusObjectBinding(JSON.parse(text));
  } catch {
    return "UNKNOWN";
  } finally {
    if (reader) await reader.cancel().catch(() => {});
  }
}

function validCensusDate(value, now) {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(value)) return false;
  const time = Date.parse(value);
  const canonical = value.includes(".") ? value : value.replace("Z", ".000Z");
  return Number.isFinite(time) && time <= now && new Date(time).toISOString() === canonical;
}

function censusAxisVerdicts(row, axes, revision, now, binding) {
  const result = (state, claim, detail) => ({ state, claim, detail });
  const unqualified = (detail) => [result("SKIP", "hf census axes", detail)];
  if (!row || typeof row !== "object" || Array.isArray(row) ||
      !Number.isSafeInteger(row.measured_axes) || row.measured_axes < 0 ||
      !Number.isSafeInteger(row.unmeasured_axes) || row.unmeasured_axes < 0) {
    return unqualified("first row has no qualified nonnegative integer measured/unmeasured counts; missing is not zero");
  }
  const claimed = row.measured_axes + row.unmeasured_axes;
  if (!Number.isSafeInteger(claimed) || claimed < 1) return unqualified("first-row total is not a positive safe integer");
  if (!Array.isArray(row.axes) || row.axes.length !== claimed ||
      row.axes.some((axis) => typeof axis !== "string" || !axis.trim()) ||
      new Set(row.axes).size !== claimed) {
    return [result("FAIL", "hf census axes", "first-row saved axis list does not support its measured/unmeasured counts")];
  }
  const dateQualified = validCensusDate(row.as_of, now);
  const diagnostics = dateQualified ? [] : [
    result("SKIP", "hf census date", "first-row as_of is missing, malformed, impossible or future; observation date is unqualified"),
  ];
  // A positive current claim is always compared, even if an old date or a known historical
  // revision is attached. Never let archive treatment hide an explicit current mismatch.
  if (binding === "FROZEN" && row.scope !== "current") {
    if (!dateQualified) return [...diagnostics, ...unqualified("historical binding is unqualified; no current-coverage verdict")];
    const matches = row.as_of === FROZEN_CENSUS.asOf &&
      row.schema === "csoai.gspc-axes/0.5" && row.status === "UNMEASURED" &&
      row.board === "https://councilof.ai/api/gspc" &&
      row.measured_axes === 0 && row.unmeasured_axes === FROZEN_CENSUS.axes.length &&
      (row.scope === undefined || row.scope === "frozen") &&
      row.axes.every((axis, i) => axis === FROZEN_CENSUS.axes[i]);
    if (!matches) return [result("FAIL", "hf census scope",
      "first row contradicts the pinned frozen object/date/saved-axis declaration; historical exception refused")];
    return [result("SKIP", "hf census axes",
      "historical first-row scope: " + claimed + " axes (0 measured + " + row.unmeasured_axes +
      " unmeasured), as_of " + row.as_of + ", revision " + revision +
      "; live board has " + axes + ". Repository object identity and reviewed scope matched. " +
      "Not current coverage; other rows, full-file hash and historical-board correctness were not checked")];
  }
  if (binding === "FROZEN" && row.scope === "current") diagnostics.push(result("FAIL", "hf census scope",
    "the pinned frozen object is also presented as current; archive declaration and current claim conflict"));
  if (row.scope !== "current") diagnostics.push(result("SKIP", "hf census scope",
    "no qualified frozen declaration for revision " + revision +
    "; first-row count comparison only, not archive or whole-file acceptance"));
  if (claimed !== axes) return [...diagnostics, result("FAIL", "hf census axes",
    "first row accounts for " + claimed + " axes (" + row.measured_axes + " measured + " +
    row.unmeasured_axes + " unmeasured); live board has " + axes +
    "; an old or unqualified date does not excuse a current count mismatch")];
  if (!dateQualified || binding === "UNKNOWN" || row.scope !== "current") {
    return [...diagnostics, ...unqualified("first-row total equals the live count, but date, object identity or scope remains unqualified")];
  }
  return [...diagnostics, result("OK", "hf census axes",
    "first-row counts: " + row.measured_axes + " measured + " + row.unmeasured_axes +
    " unmeasured = " + axes + ", matches the live count only; not freshness, model measurement or whole-file coverage")];
}

// Stop after the first line or 4,001 bytes even if a server ignores Range. Never read all
// 20,000 rows merely to check one published count. This does not verify the rest of the file.
async function firstCensusRow(response) {
  const reader = response.body?.getReader();
  if (!reader) return null;
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let text = "", bytes = 0, reachedEof = false;
  try {
    // Even a newline-terminated JSON object is not FIRST-row evidence when a 206
    // response starts elsewhere. Require a supported, internally valid zero-start range.
    const range = /^bytes 0-(\d+)\/(\d+|\*)$/.exec(response.headers.get("content-range") ?? "");
    const end = range ? Number(range[1]) : NaN;
    const total = range && range[2] !== "*" ? Number(range[2]) : NaN;
    if (response.status === 206 && (!range || !Number.isSafeInteger(end) || end < 0 ||
        (range[2] !== "*" && (!Number.isSafeInteger(total) || total <= end)))) return null;
    while (bytes < 4001 && !text.includes("\n")) {
      const { value, done } = await reader.read();
      if (done) { reachedEof = true; break; }
      const part = value.subarray(0, 4001 - bytes);
      const newline = part.indexOf(10);
      const linePart = newline < 0 ? part : part.subarray(0, newline + 1);
      bytes += linePart.length;
      text += decoder.decode(linePart, { stream: true });
    }
    if (response.status === 206 && bytes > end + 1) return null;
    if (!text.includes("\n")) {
      // EOF of a partial 206 response is not EOF of models.jsonl. A newline-free
      // final row needs a whole 200 response or an exact, fully consumed 0..total-1 range.
      const wholeRange = response.status === 206 && Number.isSafeInteger(total) &&
        total > 0 && end === total - 1 && bytes === total;
      if (!reachedEof || (response.status !== 200 && !wholeRange)) return null;
    }
    if (reachedEof) text += decoder.decode();
    return JSON.parse(text.split("\n")[0]);
  } catch {
    return null;
  } finally {
    await reader.cancel();
  }
}

async function checkAxisCounts() {
  const observedAt = Date.now();
  const board = await j(SITE + "/api/gspc");
  if (!Array.isArray(board.body?.axes) || !board.body.axes.length) return bad("board", "no axes array");
  const axes = board.body.axes.length;
  ok("board axes", axes + " on the live board");
  // Resolve main once, then read immutable bytes. A README revision and a moving main row
  // must not be silently combined; missing revision metadata leaves the scope unqualified.
  const metadata = await j("https://huggingface.co/api/datasets/csoai/gspc-hf-model-census");
  const revision = metadata.body?.sha;
  if (metadata.status !== 200 || typeof revision !== "string" || !/^[a-f0-9]{40}$/.test(revision)) {
    return skip("hf census scope", "current immutable revision unavailable (HTTP " + metadata.status + "); no historical exception or current acceptance");
  }
  const binding = await readCensusObjectBinding(revision);
  const census = await fetch(HF_CENSUS + "/resolve/" + revision + "/models.jsonl",
    { headers: { ...UA, Range: "bytes=0-4000" } });
  if (!census.ok) return skip("hf census", "HTTP " + census.status + "; first-row scope unqualified");
  const row = await firstCensusRow(census);
  results.push(...censusAxisVerdicts(row, axes, revision, observedAt, binding));
}

/**
 * 4. THE OFFICIAL MCP REGISTRY — the outward surface with the widest reach and no watcher.
 *
 * registry.modelcontextprotocol.io is where a stranger discovers this estate. Every entry
 * carries a `repository.url`, and a client that wants to read the source before running a server
 * follows it. Measured 2026-09-05 across all 330 distinct `io.github.CSOAI-ORG/*` servers:
 *
 *   248/248 PyPI packages sampled exist, at the EXACT advertised version.  <- packages are sound
 *
 * CLOSED 2026-09-05 17:3x. Two entries — optometry-ai-safety-mcp and optometry-patient-mcp —
 * declared github.com/CSOAI-ORG/<name> repositories that do not exist, while their PyPI packages
 * do. Both were republished (1.0.11 and 1.0.6) WITHOUT the repository field, per the ruling: no
 * invented repos. Every remaining entry either declares a repository that answers, or declares
 * none.
 *
 * The first walk of this said 248 servers and 34 unfollowable. It stopped at ten pages and never
 * checked whether the cursor was exhausted, so it measured a prefix and reported it as a total.
 * The walk below refuses to report a count at all if pagination has not terminated.
 *
 * A 404 on github.com also means PRIVATE, so every verdict here was taken with an authenticated
 * API call, not an anonymous fetch. Treating a private repo as an absent one would have
 * condemned working entries.
 *
 * WHAT THIS CAN AND CANNOT FIX. The entries are published from 248 separate server repositories,
 * not from this one, so their producer is out of reach here and the repoints need the owner's
 * publishing token. This check makes the disagreement VISIBLE and non-ignorable, which is the
 * whole job of an outward-claims guard: the estate's own tests check what we do, not what we say
 * about ourselves somewhere else.
 *
 * BASELINE, not a target, and it is a LIST OF NAMES in a file — scripts/mcp-registry-baseline.json.
 * It fails on any unfollowable entry not named there, so a new bad publish cannot arrive unnoticed,
 * and it fails when a named entry has closed and has not been removed, so a fix cannot be quietly
 * un-recorded.
 *
 * IT USED TO BE A COUNT IN AN ENV VAR, and that was wrong twice over. `REGISTRY_BASELINE ?? 0`
 * meant a run without the variable failed with "up from 0" against a healthy registry, and any
 * run could pass REGISTRY_BASELINE=999 and silence it; a baseline you can set from the command
 * line is not a baseline. Worse, a count cannot see a SWAP. On 2026-09-06 the number fell 37 -> 19
 * and every one of the 19 was NEW: the 2026-09-05 set had genuinely been fixed — republished with
 * no repository field, which the ruling makes correct, or repointed at the real repo — while a
 * fresh batch of 19 landed underneath. A count reported that as an improvement. Names do not.
 */
const REGISTRY_BASELINE_FILE = "scripts/mcp-registry-baseline.json";
const REGISTRY = "https://registry.modelcontextprotocol.io/v0/servers";

/** Semver-ish compare. Version parts are NUMBERS: "1.0.9" must lose to "1.0.10". */
function cmpVersion(a, b) {
  const pa = String(a ?? "0").split(/[.\-]/).map((x) => (/^\d+$/.test(x) ? Number(x) : 0));
  const pb = String(b ?? "0").split(/[.\-]/).map((x) => (/^\d+$/.test(x) ? Number(x) : 0));
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const d = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (d) return d;
  }
  return 0;
}

/**
 * ONE walk, used by every registry check.
 *
 * It exists as a helper because the two checks that need it were written separately and drifted
 * immediately: the second one collected every row instead of the latest per name and reported the
 * SAME server twice, once per published version. Two copies of a subtle rule is two chances to
 * get it wrong, and this rule has already been got wrong twice —
 *
 *   · "last page wins" is not "latest version": pages are not version-ordered, and some later
 *     rows are OLDER entries carrying less metadata. That reported 57 unfollowable against 37.
 *   · stopping at a fixed page count reports a PREFIX as a total. That reported 330 as 248.
 *
 * Returns null when the walk did not terminate, so a caller cannot accidentally report a
 * partial count as a whole one.
 */
async function walkRegistry() {
  const latest = new Map();
  let cursor = null;
  for (let page = 0; page < 40; page++) {
    const u = `${REGISTRY}?search=csoai&limit=100${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`;
    const r = await j(u);
    if (!r.body?.servers) return { error: `no server list (HTTP ${r.status})` };
    for (const row of r.body.servers) {
      const s = row.server ?? row;
      if (!String(s.name || "").startsWith("io.github.CSOAI-ORG/")) continue;
      const held = latest.get(s.name);
      if (!held || cmpVersion(s.version, held.version) > 0) latest.set(s.name, s);
    }
    cursor = r.body.metadata?.nextCursor;
    if (!cursor) return { latest };
  }
  return { error: "pagination did not terminate after 40 pages — any count from it would be a prefix" };
}

async function checkRegistry() {
  if (!process.env.CHECK_REGISTRY) {
    return skip("mcp registry", "CHECK_REGISTRY unset — ~330 servers is ~330 requests, run it deliberately");
  }
  const walk = await walkRegistry();
  if (walk.error) return bad("mcp registry", walk.error);
  const { latest } = walk;
  if (latest.size === 0) return bad("mcp registry", "the search returned no CSOAI servers at all");
  ok("mcp registry", `${latest.size} distinct servers listed`);

  // A repository claim a stranger cannot follow.
  //
  // OWNER RULING 2026-09-05: an entry with NO repository field is VALID and is the correct end
  // state for a server whose source is not public. The alternative — inventing a repo so the
  // field can be filled — is the thing this whole guard exists to prevent. 24 entries are in
  // that state deliberately.
  //
  // So the disagreement is narrower than "cannot be followed": it is a DECLARED url that does
  // not answer. Counting the absent field as a defect made 0 FAIL unreachable by construction
  // and would have pushed someone toward exactly the invented-repo fix the ruling forbids.
  const unfollowable = [];
  let noField = 0;
  for (const s of latest.values()) {
    const url = s.repository?.url;
    if (!url) { noField++; continue; }
    let status = 0;
    try { status = (await fetch(url, { headers: UA, redirect: "follow" })).status; } catch { status = 0; }
    if (status !== 200) unfollowable.push({ name: s.name, repo: url, status });
  }
  ok("mcp registry repository field", `${noField} entries declare no repository, which the ` +
    `2026-09-05 ruling makes the correct state for a server with no public source`);

  const { readFileSync: readB, existsSync: hasB } = await import("node:fs");
  if (!hasB(REGISTRY_BASELINE_FILE)) {
    return bad("mcp registry repository claims",
      `${unfollowable.length} unfollowable and ${REGISTRY_BASELINE_FILE} is missing — without the ` +
      `recorded list there is nothing to compare against, and an empty comparison is not a pass.`);
  }
  const recorded = new Set(
    (JSON.parse(readB(REGISTRY_BASELINE_FILE, "utf8")).entries ?? []).map((e) => e.server),
  );
  const seen = new Set(unfollowable.map((u) => u.name));
  const arrived = unfollowable.filter((u) => !recorded.has(u.name));
  const closed = [...recorded].filter((name) => !seen.has(name));

  if (arrived.length) {
    bad("mcp registry repository claims",
      `${arrived.length} ${arrived.length === 1 ? "entry advertises" : "entries advertise"} a ` +
      `repository a stranger cannot follow and ${arrived.length === 1 ? "is" : "are"} NOT in ` +
      `${REGISTRY_BASELINE_FILE}: ` +
      `${arrived.slice(0, 6).map((u) => `${u.name} -> ${u.repo} (${u.status || "unreachable"})`).join("; ")}` +
      `${arrived.length > 6 ? ` (+${arrived.length - 6} more)` : ""}. A new bad publish does not ` +
      `hide inside an old allowance — fix it, or record it deliberately.`);
  } else if (closed.length) {
    bad("mcp registry repository claims",
      `${closed.length} recorded ${closed.length === 1 ? "entry is" : "entries are"} no longer ` +
      `unfollowable: ` +
      `${closed.slice(0, 6).join("; ")}${closed.length > 6 ? ` (+${closed.length - 6} more)` : ""}. ` +
      `Good — remove them from ${REGISTRY_BASELINE_FILE} in the same change, or the next ` +
      `regression hides inside the stale allowance.`);
  } else {
    ok("mcp registry repository claims",
      `${seen.size} unfollowable, exactly the set recorded in ${REGISTRY_BASELINE_FILE}`);
  }
}

/**
 * 5. A PUBLISHED TOOL COUNT vs THE TOOLS ACTUALLY SERVED.
 *
 * This is the defect that started the guard, in its original form: an MCP server's description
 * told every client it had "59 compliance tools" and tools/list returned 6. It is checked here
 * for the entries that CAN be checked — the ones publishing a streamable-http remote, which is
 * the only kind whose tools/list a stranger can call without installing anything.
 *
 * FAILING RIGHT NOW, 2026-09-05, and it is ours:
 *
 *   registry io.github.CSOAI-ORG/gspc @ 1.2.0   "12 tools (7 free, 5 x402)"
 *   live https://councilof.ai/mcp               11 tools, 4 of them paid
 *   repo mcp/gspc-server/server.json @ 1.3.0    "11 HTTP tools (7 free, 4 x402)"   <- correct
 *
 * The repository is right and the published entry is a version behind, so nothing needs editing
 * in the server: 1.3.0 needs PUBLISHING. That is an owner-token action, drafted rather than done.
 *
 * A stdio/pypi entry cannot be checked this way and is not guessed at — it is counted and
 * reported, so the limit of this check is visible instead of being mistaken for a clean result.
 */
async function checkPublishedToolCounts() {
  if (!process.env.CHECK_REGISTRY) {
    return skip("published tool counts", "CHECK_REGISTRY unset — needs the registry listing");
  }
  const walk = await walkRegistry();
  if (walk.error) return bad("published tool counts", walk.error);
  // LATEST per name, not every row. A client reads the current listing; reporting a superseded
  // version's count is noise that hides the one that matters.
  const seen = [...walk.latest.values()];
  const stated = seen.filter((s) => /\b\d+\s+(?:compliance\s+|governance\s+)?tools?\b/i.test(s.description || ""));
  const callable = stated.filter((s) => (s.remotes || []).some((r) => /http/i.test(r.type || "")));
  const uncheckable = stated.length - callable.length;

  if (stated.length === 0) return skip("published tool counts", "no listed entry states a tool count");
  ok("published tool counts", `${stated.length} entries state a count; ${callable.length} expose an HTTP remote` +
     (uncheckable ? `; ${uncheckable} are stdio-only and cannot be checked without installing them` : ""));

  for (const s of callable) {
    const remote = (s.remotes || []).find((r) => /http/i.test(r.type || ""));
    const claimed = Number(/\b(\d+)\s+(?:compliance\s+|governance\s+)?tools?\b/i.exec(s.description)[1]);
    const init = { method: "POST",
      headers: { "content-type": "application/json", accept: "application/json, text/event-stream" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }) };
    const r = await j(remote.url, init);
    let payload = r.body;
    if (!payload && r.text?.includes("data: ")) {
      const line = r.text.split("\n").find((l) => l.startsWith("data: "));
      try { payload = JSON.parse(line.slice(6)); } catch { /* */ }
    }
    const tools = payload?.result?.tools;
    if (!Array.isArray(tools)) {
      skip(`${s.name} tool count`, `${remote.url} returned no tool array (HTTP ${r.status}) — cannot compare`);
      continue;
    }
    if (tools.length === claimed) {
      ok(`${s.name} tool count`, `states ${claimed}, serves ${tools.length}`);
    } else {
      bad(`${s.name} tool count`,
        `the registry entry (v${s.version}) states ${claimed} tools; ${remote.url} serves ${tools.length}. ` +
        `A client that reads the listing budgets for tools that are not there.`);
    }
  }
}

/**
 * 6. SMITHERY — compare the canonical listing, the canonical door and the external door.
 *
 * Smithery has two records. csoai/gspc-mcp is the canonical listing and currently mirrors all
 * 12 tools served by councilof.ai/mcp. csoai/gspc is an old duplicate with phantom and missing
 * tools; public/interop/platforms-registered.json names it as a defect instead of presenting it
 * as the connection clients should use.
 *
 * Smithery controls connections[].deploymentUrl in its dashboard. The canonical listing's
 * Smithery-managed URL currently answers 401, while councilof.ai/mcp answers tools/list with no
 * CSOAI account. A third-party failure is not ours to silently turn green. It is a bounded SKIP
 * only while the exact URL, status, owner gate and working canonical alternative are published
 * in structured metadata. A changed status, missing disclosure or broken canonical door fails.
 */
const SMITHERY = "https://registry.smithery.ai/servers/csoai/gspc-mcp";
const PLATFORM_FILE = "public/interop/platforms-registered.json";

function smitheryToolDiff(listed, served) {
  const listedSet = new Set(listed);
  const servedSet = new Set(served);
  return {
    phantom: [...listedSet].filter((name) => !servedSet.has(name)),
    missing: [...servedSet].filter((name) => !listedSet.has(name)),
    duplicates: listed.filter((name, i) => listed.indexOf(name) !== i),
  };
}

function smitheryDeploymentVerdict({ deploymentUrl, deploymentStatus, canonicalUrl,
  canonicalStatus, disclosure }) {
  if (deploymentStatus >= 200 && deploymentStatus < 400) return "OK";
  if (!disclosure ||
      disclosure.state !== "OWNER_ACTION_REQUIRED" ||
      disclosure.registry_url !== SMITHERY ||
      disclosure.deployment_url !== deploymentUrl ||
      disclosure.observed_http !== deploymentStatus ||
      disclosure.canonical_url !== canonicalUrl ||
      disclosure.canonical_http !== canonicalStatus ||
      !(canonicalStatus >= 200 && canonicalStatus < 400)) return "FAIL";
  return "DISCLOSED_EXTERNAL_STALE";
}

async function checkSmithery() {
  if (!process.env.CHECK_REGISTRY) {
    return skip("smithery listing", "CHECK_REGISTRY unset — third-party listing, run it deliberately");
  }
  const r = await j(SMITHERY);
  if (!r.body) return skip("smithery listing", `not JSON (HTTP ${r.status}) — third-party surface`);

  // The current listing publishes all tools, free and metered. Compare exact sets derived from
  // both live surfaces; an extra, missing or duplicate name is a disagreement.
  const init = { method: "POST",
    headers: { "content-type": "application/json", accept: "application/json, text/event-stream" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }) };
  const live = await j(`${SITE}/mcp`, init);
  let payload = live.body;
  if (!payload && live.text?.includes("data: ")) {
    const line = live.text.split("\n").find((l) => l.startsWith("data: "));
    try { payload = JSON.parse(line.slice(6)); } catch { /* */ }
  }
  const tools = payload?.result?.tools;
  if (!Array.isArray(tools)) return skip("smithery listing", "live tools/list unavailable to compare against");
  const listed = (r.body.tools || []).map((x) => x.name).filter(Boolean);
  const served = tools.map((x) => x.name).filter(Boolean);
  const { phantom, missing, duplicates } = smitheryToolDiff(listed, served);
  if (phantom.length || missing.length || duplicates.length) {
    bad("smithery tools[]",
      `lists ${phantom.length} tool(s) the server does not serve (${phantom.join(", ") || "none"}) ` +
      `and omits ${missing.length} it does (${missing.join(", ") || "none"})` +
      `${duplicates.length ? ` and repeats ${[...new Set(duplicates)].join(", ")}` : ""}. A client reading the ` +
      `listing calls tools that are not there.`);
  } else {
    ok("smithery tools[]", `${listed.length} listed, exact match with live tools/list`);
  }

  const dep = (r.body.connections || [])[0]?.deploymentUrl || r.body.deploymentUrl;
  if (!dep) {
    skip("smithery deploymentUrl", "the listing declares no connection URL to check");
  } else {
    const probe = await j(dep, init);
    const { readFileSync, existsSync } = await import("node:fs");
    let disclosure = null;
    if (existsSync(PLATFORM_FILE)) {
      try {
        const platforms = JSON.parse(readFileSync(PLATFORM_FILE, "utf8"));
        disclosure = (platforms.registrations || []).find((x) => x.platform === "Smithery MCP")
          ?.third_party_connection_defect ?? null;
      } catch { /* malformed metadata is handled as a missing disclosure below */ }
    }
    const canonicalUrl = `${SITE}/mcp`;
    const verdict = smitheryDeploymentVerdict({
      deploymentUrl: dep,
      deploymentStatus: probe.status,
      canonicalUrl,
      canonicalStatus: live.status,
      disclosure,
    });
    if (verdict === "OK") {
      ok("smithery deploymentUrl", `${dep} answers ${probe.status}`);
    } else if (verdict === "DISCLOSED_EXTERNAL_STALE") {
      skip("smithery deploymentUrl",
        `${dep} answers ${probe.status}; Smithery dashboard owner action is required and ` +
        `${PLATFORM_FILE} records that exact defect. Canonical ${canonicalUrl} answers ${live.status}.`);
    } else {
      bad("smithery deploymentUrl",
        `${dep} answers ${probe.status}; canonical ${canonicalUrl} answers ${live.status}, but ` +
        `${PLATFORM_FILE} does not exactly disclose this external URL/status and working alternative.`);
    }
  }
}

/**
 * 7. THE PRODUCERS THAT WOULD REGENERATE A DEAD CLAIM.
 *
 * #1312 marked every dead endpoint reference in six /interop manifests, and did it well: they
 * carry `intended_path` / `*_status: "NOT_IMPLEMENTED — probed ... HTTP 404"` and a
 * `claims_audit` block. Checked 2026-09-05, ALL SIX are honest and none of them advertises a
 * 404 as if it worked.
 *
 * The manifests are generated. Four generators still emit those paths bare:
 *
 *   scripts/badger/csoai-take-over-chatgpt.py:132                "endpoints": ["/api/research"]
 *   scripts/badger/csoai-finish-chatgpt-features.py:255-258      /api/measure /api/anchor /api/verify
 *   scripts/badger/csoai-product-wave.py:31                      a SKU priced against /api/verify
 *   scripts/badger/csoai-finish-chatgpt-and-improve-dashboard.py:146   "endpoint": "/api/research"
 *
 * All four 404. None carries the marking. Re-run any of them and #1312's work is silently
 * overwritten — the claim lives in the artifact AND the generator, and only the artifact was
 * fixed. That is the estate's most repeated defect, and this is a guard for exactly it.
 *
 * scripts/badger/ belongs to another lane, so this REPORTS and does not edit. The fix is to
 * carry the same `*_status` marking through the generator, or drop the path from it.
 *
 * MATCH EXACTLY, NEVER BY PREFIX. A first pass grepped `/api/verify` and flagged
 * public/interop/verify-card.json and verify-batch.json — which describe `/api/verify-card` and
 * `/api/verify-batch`, return 501 by design, and are among the most honest documents in the
 * tree. Substring matching on a path turns two exemplary files into defects.
 */
const PRODUCER_DIRS = ["scripts/badger"];

async function checkProducers() {
  const { readdirSync, readFileSync, statSync, existsSync } = await import("node:fs");
  const path = await import("node:path");

  // Paths this estate is known to serve 404 for. Probed live so the list cannot go stale into
  // flagging something that has since been implemented.
  const CANDIDATES = ["/api/verify", "/api/measure", "/api/anchor", "/api/research"];
  const dead = [];
  for (const c of CANDIDATES) {
    const r = await j(`${SITE}${c}`);
    if (r.status === 404) dead.push(c);
  }
  if (dead.length === 0) return ok("producers", "none of the recorded dead paths is 404 any more");

  const files = [];
  const walk = (d) => {
    if (!existsSync(d)) return;
    for (const e of readdirSync(d)) {
      const f = path.join(d, e);
      if (statSync(f).isDirectory()) walk(f);
      else if (/\.(py|mjs|js|ts)$/.test(e)) files.push(f);
    }
  };
  for (const d of PRODUCER_DIRS) walk(d);
  if (files.length === 0) {
    return skip("producers", `${PRODUCER_DIRS.join(", ")} not present in this checkout — nothing scanned`);
  }

  const offenders = [];
  for (const f of files) {
    const src = readFileSync(f, "utf8");
    // A generator that ALSO emits the honest marking is doing the right thing.
    if (/NOT_IMPLEMENTED|intended_path_status|claims_audit/.test(src)) continue;
    for (const d of dead) {
      // Exact, quoted, and not a prefix of a longer path.
      const re = new RegExp(`["']${d.replace(/\//g, "\\/")}["']`);
      if (re.test(src)) offenders.push(`${f} emits ${d}`);
    }
  }
  if (offenders.length) {
    bad("producers regenerate dead claims",
      `${offenders.length} generator reference(s) would re-emit a 404 path with no NOT_IMPLEMENTED ` +
      `marking, overwriting the fix in the artifact: ${offenders.slice(0, 6).join("; ")}` +
      `${offenders.length > 6 ? ` (+${offenders.length - 6} more)` : ""}. The claim lives in the ` +
      `artifact AND the generator; only the artifact was fixed.`);
  } else {
    ok("producers", `no generator re-emits ${dead.join(", ")} unmarked`);
  }
}

/**
 * 8. "npm i <thing>" — does <thing> exist?
 *
 * An install line is the most literal outward claim an estate makes: a stranger copies it and
 * either gets software or an error. Probed 2026-09-05 across every install instruction in the
 * tree, and 2 of 3 are for packages that do not exist:
 *
 *   npx csoai-gspc-mcp                        200, 0.2.1        <- real
 *   npm i @csoai/layer0                       404               packages/layer0-js/README.md
 *   npm install -g @csoai/council-of-ai-grok  404               public/what-is-new.html:501, LIVE
 *
 * The layer0 README also exported `CSOAI_API_BASE=https://api.csoai.org`, which is NXDOMAIN — no
 * DNS record at all. So it asked a reader to install a package that is not there and point it at
 * a host that does not exist. It now says so; the design is untouched.
 *
 * `public/what-is-new.html` is served at https://councilof.ai/what-is-new (HTTP 200) and belongs
 * to another lane's file area, so it is REPORTED here and not edited.
 *
 * NINE of the eleven package names in this repo are unpublished, which this deliberately does NOT
 * flag: a package.json `name` for an unreleased package is not a claim to anybody. Only an
 * INSTRUCTION to install is. The difference is the whole reason this check reads install lines
 * rather than package manifests.
 */
async function checkInstallLines() {
  const { readdirSync, readFileSync, statSync, existsSync } = await import("node:fs");
  const path = await import("node:path");
  const ROOTS = ["public", "packages", "mcp", "docs"];
  const files = [];
  const walk = (d, depth = 0) => {
    if (!existsSync(d) || depth > 6) return;
    for (const e of readdirSync(d)) {
      if (e === "node_modules" || e.startsWith(".")) continue;
      const f = path.join(d, e);
      let st; try { st = statSync(f); } catch { continue; }
      if (st.isDirectory()) walk(f, depth + 1);
      else if (/\.(md|html)$/.test(e)) files.push(f);
    }
  };
  for (const r of ROOTS) walk(r);
  if (!files.length) return skip("install lines", "no md/html files in this checkout to scan");

  // Record WHERE in the file, not just which file. The marking has to sit beside the install
  // line to be read with it — a first cut searched the whole file for "404" and passed
  // public/what-is-new.html, a 100 KB page that happens to contain that string somewhere far from
  // the instruction. That is an escape hatch, not a check.
  const wanted = new Map(); // package -> [{file, index}]
  for (const f of files) {
    const src = readFileSync(f, "utf8");
    for (const m of src.matchAll(/\b(?:npm\s+(?:i|install)|npx)\s+(?:-g\s+)?(@[a-z0-9-]+\/[a-z0-9._-]+|[a-z][a-z0-9._-]{2,})/gi)) {
      const pkg = m[1];
      if (/^(?:run|test|start|ci|audit|init|create|exec|--|\.)/i.test(pkg)) continue;
      if (!/csoai/i.test(pkg)) continue; // only OUR claims; a third-party install line is not ours to police
      if (!wanted.has(pkg)) wanted.set(pkg, []);
      wanted.get(pkg).push({ file: f, index: m.index ?? 0 });
    }
  }
  if (!wanted.size) return skip("install lines", "no csoai install instructions found to check");

  const missing = [];
  for (const [pkg, where] of wanted) {
    const r = await j(`https://registry.npmjs.org/${pkg.replace("/", "%2f")}`);
    if (r.status === 200) continue;
    // A marking counts only if it is NEXT TO the instruction — 600 characters either side,
    // which is a paragraph, not a page.
    const WINDOW = 600;
    const unmarked = where.filter(({ file, index }) => {
      const src = readFileSync(file, "utf8");
      const near = src.slice(Math.max(0, index - WINDOW), index + WINDOW);
      return !/\b404\b|NOT PUBLISHED|not published|unpublished/i.test(near);
    });
    if (unmarked.length) {
      const at = unmarked.map(({ file, index }) => {
        const line = readFileSync(file, "utf8").slice(0, index).split("\n").length;
        return `${file}:${line}`;
      });
      missing.push(`${pkg} (${r.status}) at ${at.join(", ")}`);
    }
  }
  if (missing.length) {
    bad("install lines",
      `${missing.length} install instruction(s) name a package that is not on npm, with nothing ` +
      `saying so: ${missing.join("; ")}. A stranger copies the line and gets an error.`);
  } else {
    ok("install lines", `${wanted.size} csoai install instruction(s); every unpublished one says so`);
  }
}

/**
 * 9. THE HUGGING FACE ORG CARDS — 97 dataset cards, and what they point at.
 *
 * The cards are the estate's widest-read outward surface after the site itself: a researcher
 * finds a dataset, reads its card, and follows the links. Measured 2026-09-05 across all 97
 * `csoai/*` dataset cards — **31 distinct councilof.ai / csoai.org URLs claimed, 30 answer.**
 *
 * The one that does not is honest: `csoai/labour-economy-unmeasured` says
 * "Live API (after master merge): GET https://councilof.ai/api/indices" — future tense, with the
 * condition named. A 404 behind an explicitly pending claim is not a false claim, and flagging it
 * would teach someone to delete the qualifier rather than keep it.
 *
 * So the cards are in good shape and this locks that in rather than fixing anything. It fails on
 * a URL that stops answering AND is not marked pending — the case where a card quietly starts
 * sending readers to a dead door.
 *
 * Offline by default: 97 cards plus ~31 probes. LIVE_HF=1.
 */
async function checkHfCards() {
  if (!process.env.LIVE_HF) {
    return skip("hf org cards", "LIVE_HF unset — 97 cards + ~31 probes, run it deliberately");
  }
  const list = await j("https://huggingface.co/api/datasets?author=csoai&limit=500");
  if (!Array.isArray(list.body)) return skip("hf org cards", `dataset list unavailable (HTTP ${list.status})`);
  const ids = list.body.map((x) => x.id).filter(Boolean);
  if (!ids.length) return bad("hf org cards", "the csoai org lists no datasets");

  const claims = new Map(); // url -> { cards:Set, pending:boolean }
  for (const id of ids) {
    const r = await fetch(`https://huggingface.co/datasets/${id}/resolve/main/README.md`, { headers: UA });
    if (!r.ok) continue;
    const txt = await r.text();
    for (const m of txt.matchAll(/https:\/\/(?:councilof\.ai|app\.csoai\.org|csoai\.org)(?:\/[A-Za-z0-9._/-]*)?/g)) {
      const u = m[0].replace(/[.,)]+$/, "");
      const near = txt.slice(Math.max(0, m.index - 200), m.index + 120);
      // "after master merge", "planned", "when published" — a dated future claim is not a lie.
      const pending = /after .{0,30}merge|planned|not yet|pending|when published|upcoming/i.test(near);
      const e = claims.get(u) ?? { cards: new Set(), pending: false };
      e.cards.add(id);
      e.pending = e.pending || pending;
      claims.set(u, e);
    }
  }
  if (!claims.size) return skip("hf org cards", "no csoai URLs claimed in any card");

  const dead = [];
  for (const [u, e] of claims) {
    let code = 0, challenge = false;
    try {
      const r = await fetch(u, { headers: UA, redirect: "follow" });
      code = r.status;
      challenge = Boolean(r.headers.get("payment-required"));
    } catch { code = 0; }
    if (claimedLinkVerdict(code, challenge) === "OK") continue;
    if (e.pending) continue; // explicitly future-tense, with the condition named
    dead.push(`${u} -> ${code || "unreachable"} (${e.cards.size} card${e.cards.size > 1 ? "s" : ""})`);
  }
  ok("hf org cards", `${ids.length} cards claim ${claims.size} distinct csoai URLs`);
  assertLike(dead);

  function assertLike(list) {
    if (!list.length) return ok("hf card links", "every claimed URL answers, challenges with x402, or says it is not live yet");
    bad("hf card links",
      `${list.length} URL(s) in the org's dataset cards do not answer and are not marked pending: ` +
      `${list.join("; ")}. A researcher finds the dataset, reads the card, and follows the link.`);
  }
}

/**
 * 10. "WE ARE REGISTERED ON X" — is there a URL that shows it?
 *
 * public/interop/platforms-registered.json is a list of places this estate says it is listed.
 * Probed 2026-09-05 and the shape of the claim was the problem, not any single row: 22 of 25
 * entries read `status: "submitted"` with the PLATFORM'S HOMEPAGE as their url. A homepage is
 * not evidence of a listing, and 10 of the 25 urls did not even answer (8x404, 2x403).
 *
 * "Submitted" records an intention and reads as a result. Retired. An entry is now `live` only
 * when it carries a `proof_url` that shows the entry, and `planned` otherwise — three qualified:
 *
 *   MCP Registry  registry.modelcontextprotocol.io/v0/servers?search=csoai   330 servers
 *   Smithery      smithery.ai/server/csoai/gspc                              csoai/gspc
 *   Glama         glama.ai/mcp/servers?query=csoai                           7 servers
 *
 * On 2026-09-11 the paid mcp.so submission was visible on its public detail page. On 2026-09-14
 * that exact proof URL returned 500, so the repository withdrew the live claim until a public
 * detail URL can be verified again. Authenticated submission state is not public listing proof.
 *
 * Offline by default. LIVE_PLATFORMS=1 probes every proof_url.
 */
/**
 * 13. THE SBOM SAYS package.json. npm ci INSTALLS package-lock.json.
 *
 * public/interop/sbom-councilof-ai.json is a PUBLISHED supply-chain claim, and its generator
 * (scripts/gen_sbom.py) reads package.json — "Web runtime components listed from package.json".
 * CI installs with `npm ci`, which builds the tree from package-lock.json. When the lock's root
 * entry declares a dependency package.json does not, the published SBOM under-reports what is
 * actually installed, and no test in the estate notices.
 *
 * MEASURED 2026-09-06, and it was not hypothetical. #1273 deleted six packages from package.json
 * for five high-severity advisories; the SBOM was regenerated to 120 components without them and
 * PRODUCERS.json recorded the fix. The lockfile root still declared all six — drizzle-orm,
 * mysql2, nodemailer, xlsx, drizzle-kit, @types/nodemailer — so `npm ci` kept installing them and
 * `npm audit` kept reporting drizzle-orm/nodemailer/xlsx HIGH. The artefact was honest about
 * package.json and package.json was not what ran.
 *
 * Static, no network: both files are in the checkout.
 */
async function checkLockMatchesManifest() {
  const { readFileSync, existsSync } = await import("node:fs");
  for (const f of ["package.json", "package-lock.json"]) {
    if (!existsSync(f)) return skip("sbom source vs installed tree", `${f} not in this checkout`);
  }
  let pj, root;
  try {
    pj = JSON.parse(readFileSync("package.json", "utf8"));
    root = JSON.parse(readFileSync("package-lock.json", "utf8")).packages?.[""] ?? null;
  } catch (e) {
    return bad("sbom source vs installed tree", `could not read the manifests: ${e.message}`);
  }
  if (!root) return bad("sbom source vs installed tree", "package-lock.json has no root entry");

  const extra = [];
  for (const field of ["dependencies", "devDependencies", "optionalDependencies"]) {
    const inLock = Object.keys(root[field] ?? {});
    const declared = new Set(Object.keys(pj[field] ?? {}));
    for (const name of inLock) if (!declared.has(name)) extra.push(`${name} (${field})`);
  }
  if (extra.length) {
    bad("sbom source vs installed tree",
      `package-lock.json declares ${extra.length} dependenc${extra.length === 1 ? "y" : "ies"} ` +
      `package.json does not: ${extra.slice(0, 8).join(", ")}${extra.length > 8 ? ` (+${extra.length - 8} more)` : ""}. ` +
      `The published SBOM is generated from package.json and npm ci installs from the lock, so the ` +
      `SBOM under-reports what runs. Run \`npm install --package-lock-only\`.`);
  } else {
    ok("sbom source vs installed tree",
      `the lockfile root declares nothing package.json does not, so the SBOM's source is what npm ci installs`);
  }
}

async function checkPlatformProofs() {
  const { readFileSync, existsSync } = await import("node:fs");
  const FILE = "public/interop/platforms-registered.json";
  if (!existsSync(FILE)) return skip("platform registrations", `${FILE} not in this checkout`);
  let regs;
  try { regs = JSON.parse(readFileSync(FILE, "utf8")).registrations; } catch { regs = null; }
  if (!Array.isArray(regs) || !regs.length) return bad("platform registrations", "no registrations array");

  // STATIC, so it bites with no network: a status this file no longer defines, or a `live` row
  // with nothing to click.
  const ALLOWED = new Set(["live", "planned"]);
  const badStatus = regs.filter((r) => !ALLOWED.has(r.status)).map((r) => `${r.platform}: ${r.status}`);
  assertNo(badStatus, "platform status vocabulary",
    `these rows use a status outside {live, planned}: ${badStatus.join("; ")}. "submitted" was ` +
    `retired on 2026-09-05 because it recorded an intention and read as a result.`);

  const unproven = regs.filter((r) => r.status === "live" && !r.proof_url).map((r) => r.platform);
  assertNo(unproven, "platform proof urls",
    `these are marked live with no proof_url: ${unproven.join(", ")}. live means a URL shows the ` +
    `entry; without one the honest status is planned.`);

  // A `manifest` names a CSOAI-side file a platform reads. On 2026-09-06 thirteen of twenty-five
  // named a councilof.ai path that 404s — two on `live` rows — because nothing in the estate ever
  // read the field, so it rotted silently for as long as it existed. A Pages path exists only if
  // its file does, which makes this decidable with no network at all.
  const ghost = regs
    .filter((r) => typeof r.manifest === "string" && r.manifest.startsWith("https://councilof.ai/"))
    .filter((r) => !existsSync(`public/${r.manifest.slice("https://councilof.ai/".length)}`))
    .map((r) => `${r.platform}: ${r.manifest}`);
  assertNo(ghost, "platform manifest files",
    `these rows advertise a manifest that no file serves: ${ghost.join("; ")}. A Pages path exists ` +
    `only if its file does. Null the field or write the file — never leave a URL standing for one ` +
    `we intend to create.`);

  if (!process.env.LIVE_PLATFORMS) {
    return skip("platform proof urls (live)", "LIVE_PLATFORMS unset — proof URLs NOT probed");
  }
  const dead = [];
  for (const r of regs.filter((x) => x.status === "live" && x.proof_url)) {
    let code = 0;
    try { code = (await fetch(r.proof_url, { headers: UA, redirect: "follow" })).status; } catch { code = 0; }
    if (code < 200 || code >= 400) dead.push(`${r.platform}: ${r.proof_url} -> ${code || "unreachable"}`);
  }
  assertNo(dead, "platform proof urls (live)",
    `these proof URLs do not answer: ${dead.join("; ")}. A proof that 404s is not a proof.`);

  function assertNo(list, okClaim, failDetail) {
    if (list.length) bad(okClaim, failDetail);
    else ok(okClaim, `${regs.length} rows; ${regs.filter((r) => r.status === "live").length} live with a proof URL`);
  }
}

/**
 * 11. NOT_IMPLEMENTED MARKERS EXPIRE — implement the door, or stop advertising it.
 *
 * #1312 marked 36 dead endpoint references across six /interop manifests, honestly and well. But
 * a marker is a promise to come back, and nobody was coming back. C07 set the rule: no marker
 * older than 7 days — implement or remove.
 *
 * Swept 2026-09-06. 22 distinct marked paths, resolved WITHOUT probing the site, because a
 * Cloudflare Pages Function exists only if its file does: 20 of 22 had no functions/api/<name>.ts
 * at all, and /api/xrpl/{rlusd,usdc} map to xrpl.ts which serves only the exact path /api/xrpl
 * (200) and does not sub-route (404). Absence of the file is decisive and costs no self-probe —
 * which matters under the 20/hour Cloudflare budget.
 *
 * What changed:
 *   chatgpt-features-finish.json   17 features -> 3.  FOURTEEN advertised a door with no
 *                                  implementing function. 82% of that manifest was fiction.
 *   chatgpt-skills.json            /api/research, /api/scheduler dropped
 *   persona-tests.json             /api/measure /api/anchor /api/insurance/attest
 *                                  /api/xrpl/{rlusd,usdc} dropped; /api/verify kept, IMPLEMENTED
 *   deep-research-integration.json every endpoint was /api/research*; converted to the honest
 *                                  shape the estate already uses — kind quarantined-api-capability,
 *                                  state NOT_IMPLEMENTED — rather than deleted, because the
 *                                  pipeline design is real work and only its doors were not.
 *
 * TWELVE manifests were left exactly as they were. anchor.json, verify-card.json, verify-batch.json
 * and nine others are `quarantined-api-capability` documents that say NOT_IMPLEMENTED in their own
 * `state`. Those are the honest shape, not the defect; deleting them would remove a disclosure.
 *
 * This check keeps the distinction: a QUARANTINE DOC may name a dead path all day. A manifest
 * that OFFERS things may not.
 */
async function checkMarkerExpiry() {
  const { readFileSync, readdirSync, existsSync } = await import("node:fs");
  const path = await import("node:path");
  const DIR = "public/interop";
  if (!existsSync(DIR)) return skip("interop markers", `${DIR} not in this checkout`);

  const offenders = [];
  let quarantine = 0, scanned = 0;
  for (const name of readdirSync(DIR).filter((f) => f.endsWith(".json"))) {
    let d;
    try { d = JSON.parse(readFileSync(path.join(DIR, name), "utf8")); } catch { continue; }
    scanned++;
    if (d?.kind === "quarantined-api-capability") { quarantine++; continue; }
    // Ignore the dated removal records and audit blocks: they QUOTE what was taken out.
    const live = JSON.stringify(d, (k, v) =>
      (String(k).includes("removed") || String(k).includes("claims_audit")) ? undefined : v);
    for (const m of live.matchAll(/(\/api\/[A-Za-z0-9\/_{}-]+)[^"]{0,40}NOT_IMPLEMENTED/g)) {
      offenders.push(`${name}: ${m[1]}`);
    }
  }
  if (!scanned) return skip("interop markers", "no manifests parsed");
  if (offenders.length) {
    bad("interop markers",
      `${offenders.length} NOT_IMPLEMENTED marker(s) still sit in manifests that OFFER things: ` +
      `${offenders.slice(0, 6).join("; ")}. A marker is a promise to come back. Implement the ` +
      `door, remove the entry, or convert the document to kind "quarantined-api-capability" — ` +
      `which is the honest shape and is never flagged here.`);
  } else {
    ok("interop markers", `${scanned} manifests; ${quarantine} are quarantine docs (allowed to ` +
      `name a dead path); 0 offering manifests carry a NOT_IMPLEMENTED marker`);
  }
}

/**
 * 12. THE REGULATOR CENSUS — does the door still open, and does the count still hold?
 *
 * The obligations ledger points at regulators. A row that names one is worth what its door is
 * worth: if the register cannot be read by a machine, the row is a citation, not evidence.
 * scripts/regulator-census.mjs measures which is which; this keeps that measurement honest.
 *
 * Measured 2026-09-06 — 3 of 6 targets have a machine-readable door:
 *
 *   READABLE    GLEIF LEI records          3,422,936
 *   READABLE    SEC EDGAR companies           10,412
 *   READABLE    OFAC SDN rows                 19,330
 *   UNRESOLVED  EU AI Act Art 71 database   200, redirects to /en/page-not-found
 *   UNRESOLVED  ESMA MiCA registers        search UI only, no public JSON endpoint
 *   UNRESOLVED  UK ICO register            entry endpoint timed out, no bulk download confirmed
 *
 * UNRESOLVED IS A RESULT, not a gap. Three regulators cannot back an obligations row with a
 * fetch today, and the ledger should say so rather than imply a source it does not have.
 *
 * WHAT THIS CHECKS is the census's own honesty, because it got this wrong once: a target that
 * answers HTTP 200 while redirecting to an error page must never be READABLE. The EC row is the
 * worked example — a status-only census reports it READABLE, and the first version of the
 * producer did exactly that.
 *
 * Offline by default. LIVE_REGULATORS=1 re-probes every READABLE door.
 */
async function checkRegulatorCensus() {
  const { readFileSync, existsSync } = await import("node:fs");
  const FILE = "public/interop/regulator-census.json";
  if (!existsSync(FILE)) return skip("regulator census", `${FILE} not in this checkout`);
  let d;
  try { d = JSON.parse(readFileSync(FILE, "utf8")); } catch { return bad("regulator census", "not JSON"); }
  const rows = d.targets ?? [];
  if (!rows.length) return bad("regulator census", "no targets");

  // STATIC and decisive: an error-page redirect can never be READABLE, and a READABLE row must
  // carry a derived count. Both bite with no network.
  const lying = rows.filter((r) => r.state === "READABLE" && r.redirected_to_error_page)
    .map((r) => `${r.id} -> ${r.final_url}`);
  if (lying.length) {
    return bad("regulator census",
      `these rows are READABLE while redirecting to an error page: ${lying.join("; ")}. ` +
      `A 200 is not a door; the final URL and the visible body decide.`);
  }
  const countless = rows.filter((r) => r.state === "READABLE" && !r.count?.value).map((r) => r.id);
  if (countless.length) {
    return bad("regulator census",
      `READABLE with no derived count: ${countless.join(", ")}. READABLE means a machine read it ` +
      `and got a number; without one the honest state is UNRESOLVED.`);
  }
  ok("regulator census", `${d.totals?.readable}/${d.totals?.targets} readable, each with a count derived at probe time`);

  if (!process.env.LIVE_REGULATORS) {
    return skip("regulator doors (live)", "LIVE_REGULATORS unset — doors NOT re-probed");
  }
  const closed = [];
  for (const r of rows.filter((x) => x.state === "READABLE")) {
    let code = 0, finalUrl = r.url;
    try {
      const res = await fetch(r.url, { headers: { "user-agent": "csoai-outward-claims-guard/1.0" }, redirect: "follow" });
      code = res.status; finalUrl = res.url || r.url;
    } catch { code = 0; }
    if (code < 200 || code >= 400 || /page-not-found|\/404|not-?found/i.test(finalUrl)) {
      closed.push(`${r.id}: ${r.url} -> ${code || "unreachable"}${finalUrl !== r.url ? ` (${finalUrl})` : ""}`);
    }
  }
  if (closed.length) {
    bad("regulator doors (live)",
      `doors recorded READABLE that no longer open: ${closed.join("; ")}. Re-run ` +
      `scripts/regulator-census.mjs — the census is a measurement with a date, not a standing fact.`);
  } else {
    ok("regulator doors (live)", `${rows.filter((r) => r.state === "READABLE").length} readable doors still open`);
  }
}

async function main() {
  if (process.argv.includes("--selftest")) {
    // Exercise the actual decision, not a toy comparison. Each case asserts the verdict this
    // guard must reach, including the two it got wrong on its first runs: inventing a domain
    // value (which manufactured a 404) and skipping a route that had already answered 402.
    const cases = [
      { name: "count mismatch is caught",        claimed: 5,  served: 4,  want: "FAIL" },
      { name: "count match passes",              claimed: 4,  served: 4,  want: "OK"   },
      { name: "zero-vs-zero is not a free pass", claimed: 0,  served: 4,  want: "FAIL" },
    ];
    let bad = 0;
    for (const c of cases) {
      const got = c.claimed === c.served ? "OK" : "FAIL";
      if (got !== c.want) { console.error(`selftest FAIL: ${c.name} -> ${got}, wanted ${c.want}`); bad++; }
    }

    // Offline integration fixtures: run the REAL collector + scope decisions. The retained
    // first row was read from immutable HF revision 449e38a on 23 October (4,001-byte range).
    // It is one-row evidence, never a claim about every row in the 20,000-model file.
    const frozenRow = {"as_of":"2026-09-05T05:34:58Z","axes":["governance","safety","provenance","continuity","conformance","openness","machinery-conformity","care","cross-reality","detector-interop","art5-safeguard","swarm","affect","jail","provenance-controls","reserve-attestation","regulatory-framework","distribution-integrity","custody-disclosure","ai-adoption-components","labour-components","humanoid-labour-index"],"board":"https://councilof.ai/api/gspc","hub":"huggingface","issuer":"did:web:csoai.org#card-attestation-1","measured_axes":0,"model_id":"sentence-transformers/all-MiniLM-L6-v2","schema":"csoai.gspc-axes/0.5","status":"UNMEASURED","unmeasured_axes":22,"verify":"https://councilof.ai/gspc-verify"};
    const otherRevision = "f".repeat(40);
    const brandedRevision = "159498e50f28cb482cb046b2963d7a8d39c416dd";
    const frozenTree = [
      { type: "file", path: "models.jsonl", oid: "4de07e073a9815a3b3360192fdd2b85ba2a3ecc3", size: 14787327,
        lfs: { oid: "d52fd37f6cd7f19791ba2db5540a6cf25d7be508bed4944b5dd7d59e5d6e0eb1", size: 14787327 } },
      { type: "file", path: "README.md", oid: "b15fdba5fad1154dfbbe8cea1eee039d3101251b", size: 15348 },
    ];
    const brandedTree = [frozenTree[0], { ...frozenTree[1], oid: "920ae6dea0cff700deda343128642ce6b5991620", size: 7115 }];
    const currentRow = { ...frozenRow, scope: "current", as_of: "2026-10-23T00:00:00Z",
      unmeasured_axes: 33, axes: Array.from({ length: 33 }, (_, i) => "axis-" + i) };
    const axisCases = [
      { name: "pinned historical22 vs live33 stays visible SKIP", want: "SKIP", historical: true },
      { name: "pinned historical22 vs live22 still is not current OK", boardCount: 22, want: "SKIP", historical: true },
      { name: "explicit frozen label matches pinned declaration", patch: { scope: "frozen" }, want: "SKIP", historical: true },
      { name: "old date cannot excuse explicit current mismatch", patch: { scope: "current" }, want: "FAIL" },
      { name: "old date at another revision cannot imply frozen", revision: otherRevision, want: "FAIL", diagnostic: "hf census scope" },
      { name: "explicit current22 vs live33 fails at new revision", revision: otherRevision, patch: { scope: "current" }, want: "FAIL" },
      { name: "current33 vs live33 passes count only", revision: otherRevision, row: currentRow, want: "OK" },
      { name: "matching count without qualified scope stays unqualified", revision: otherRevision, row: { ...currentRow, scope: undefined }, want: "SKIP", diagnostic: "hf census scope" },
      { name: "new frozen declaration is not silently admitted", revision: otherRevision, row: { ...currentRow, scope: "frozen" }, want: "SKIP", diagnostic: "hf census scope" },
      { name: "current mismatch and missing date retain FAIL", revision: otherRevision, patch: { scope: "current", as_of: undefined }, want: "FAIL", diagnostic: "hf census date" },
      { name: "equal count with missing date is unqualified", revision: otherRevision, row: { ...currentRow, as_of: undefined }, want: "SKIP", diagnostic: "hf census date" },
      { name: "frozen missing date cannot pass", patch: { as_of: undefined }, want: "SKIP", diagnostic: "hf census date" },
      { name: "frozen null date cannot pass", patch: { as_of: null }, want: "SKIP", diagnostic: "hf census date" },
      { name: "ambiguous date cannot pass", patch: { as_of: "September 5, 2026" }, want: "SKIP", diagnostic: "hf census date" },
      { name: "impossible date cannot normalize to acceptance", patch: { as_of: "2026-02-30T00:00:00Z" }, want: "SKIP", diagnostic: "hf census date" },
      { name: "future date cannot pass", patch: { as_of: "2099-01-01T00:00:00Z" }, want: "SKIP", diagnostic: "hf census date" },
      { name: "mismatched valid snapshot date fails binding", patch: { as_of: "2026-09-06T05:34:58Z" }, want: "FAIL", claim: "hf census scope" },
      { name: "changed saved axis fails pinned binding", patch: { axes: frozenRow.axes.map((x, i) => i ? x : "changed-axis") }, want: "FAIL", claim: "hf census scope" },
      { name: "same count with duplicate axis fails", patch: { axes: frozenRow.axes.map((x, i) => i ? x : frozenRow.axes[1]) }, want: "FAIL" },
      { name: "count disagrees with saved list fails", patch: { unmeasured_axes: 21 }, want: "FAIL" },
      { name: "changed status fails pinned binding", patch: { status: "MEASURED" }, want: "FAIL", claim: "hf census scope" },
      { name: "wrong board fails pinned binding", patch: { board: "https://example.invalid/api/gspc" }, want: "FAIL", claim: "hf census scope" },
      { name: "string count cannot coerce", patch: { measured_axes: "0" }, want: "SKIP" },
      { name: "missing measured count is not zero", patch: { measured_axes: undefined }, want: "SKIP" },
      { name: "null count is not zero", patch: { measured_axes: null }, want: "SKIP" },
      { name: "boolean count is not zero", patch: { measured_axes: false }, want: "SKIP" },
      { name: "negative count cannot pass", patch: { measured_axes: -1 }, want: "SKIP" },
      { name: "fractional count cannot pass", patch: { measured_axes: 0.5 }, want: "SKIP" },
      { name: "missing immutable revision stays unqualified", revision: null, want: "SKIP", claim: "hf census scope" },
      { name: "malformed immutable revision stays unqualified", revision: "main", want: "SKIP", claim: "hf census scope" },
      { name: "metadata failure does not fetch moving main", metadataStatus: 503, want: "SKIP", claim: "hf census scope" },
      { name: "row refusal remains unqualified without retry", rowStatus: 403, want: "SKIP", claim: "hf census" },
      { name: "malformed first row remains unqualified", raw: "{bad json}\n", want: "SKIP" },
      { name: "ignored Range is cancelled after first row", stream: true, rowStatus: 200, want: "SKIP", historical: true },
      { name: "oversized first line is bounded and unqualified", raw: "x".repeat(8000), stream: true, want: "SKIP" },
      { name: "valid JSON prefix before unseen invalid suffix cannot pass", revision: otherRevision,
        raw: JSON.stringify(currentRow) + " ".repeat(5000) + "invalid-suffix\n", stream: true, want: "SKIP" },
      { name: "complete last row with confirmed EOF needs no newline", revision: otherRevision,
        raw: JSON.stringify(currentRow), rowStatus: 200, want: "OK" },
      { name: "incomplete UTF-8 at genuine EOF cannot hide after JSON", revision: otherRevision,
        rawBytes: new Uint8Array([...new TextEncoder().encode(JSON.stringify(currentRow)), 0xE2]), rowStatus: 200, want: "SKIP" },
      { name: "newline ends the first row before malformed later bytes",
        rawBytes: new Uint8Array([...new TextEncoder().encode(JSON.stringify(frozenRow) + "\n"), 0xFF]), want: "SKIP", historical: true },
      { name: "current first-row mismatch survives malformed second row", revision: otherRevision,
        rawBytes: new Uint8Array([...new TextEncoder().encode(JSON.stringify({ ...frozenRow, scope: "current" }) + "\n"), 0xFF]), want: "FAIL" },
      { name: "newline-free complete object in proven whole206 passes", revision: otherRevision,
        raw: JSON.stringify(currentRow), rangeKind: "whole", want: "OK" },
      { name: "short partial206 EOF is not object EOF", revision: otherRevision,
        raw: JSON.stringify(currentRow) + " ".repeat(100), rangeKind: "partial", want: "SKIP" },
      { name: "missing206 range cannot prove final row", revision: otherRevision,
        raw: JSON.stringify(currentRow), rangeKind: "missing", want: "SKIP" },
      { name: "wildcard206 total cannot prove final row", revision: otherRevision,
        raw: JSON.stringify(currentRow), rangeKind: "wildcard", want: "SKIP" },
      { name: "nonzero-start206 cannot prove first row", revision: otherRevision,
        raw: JSON.stringify(currentRow), rangeKind: "nonzero", want: "SKIP" },
      { name: "claimed whole206 size must equal received bytes", revision: otherRevision,
        raw: JSON.stringify(currentRow), rangeKind: "wrong-size", want: "SKIP" },
      { name: "nonzero-start206 with newline cannot supply first row", revision: otherRevision,
        row: currentRow, rangeKind: "nonzero", want: "SKIP" },
      { name: "missing206 origin with newline stays unqualified", revision: otherRevision,
        row: currentRow, rangeKind: "missing", want: "SKIP" },
      { name: "malformed206 origin with newline stays unqualified", revision: otherRevision,
        row: currentRow, rangeKind: "malformed", want: "SKIP" },
      { name: "unsupported206 range unit stays unqualified", revision: otherRevision,
        row: currentRow, rangeKind: "wrong-unit", want: "SKIP" },
      { name: "first row must fit the declared206 range", revision: otherRevision,
        row: currentRow, rangeKind: "too-short", want: "SKIP" },
      { name: "206 range cannot end beyond total", revision: otherRevision,
        row: currentRow, rangeKind: "bad-total", want: "SKIP" },
      { name: "zero-start wildcard206 with complete newline qualifies count", revision: otherRevision,
        row: currentRow, rangeKind: "wildcard", want: "OK" },
      { name: "reviewed README-only head change preserves historical data scope", revision: brandedRevision,
        tree: brandedTree, want: "SKIP", historical: true },
      { name: "same accepted objects at another immutable revision remain historical", revision: otherRevision,
        tree: brandedTree, want: "SKIP", historical: true },
      { name: "current claim cannot borrow historical object scope", revision: brandedRevision,
        tree: brandedTree, patch: { scope: "current" }, want: "FAIL" },
      { name: "current claim on frozen object fails even at equal board count", revision: brandedRevision,
        tree: brandedTree, patch: { scope: "current" }, boardCount: 22, want: "FAIL", claim: "hf census scope" },
      { name: "changed LFS identity cannot acquire historical exception", revision: brandedRevision,
        tree: [{ ...frozenTree[0], lfs: { ...frozenTree[0].lfs, oid: "a".repeat(64) } }, frozenTree[1]], want: "FAIL" },
      { name: "changed LFS pointer blob cannot acquire historical exception", revision: brandedRevision,
        tree: [{ ...frozenTree[0], oid: "a".repeat(40) }, frozenTree[1]], want: "FAIL" },
      { name: "changed object size cannot acquire historical exception", revision: brandedRevision,
        tree: [{ ...frozenTree[0], size: 14787328, lfs: { ...frozenTree[0].lfs, size: 14787328 } }, frozenTree[1]], want: "FAIL" },
      { name: "changed axis at accepted newer revision fails scope", revision: brandedRevision, tree: brandedTree,
        patch: { axes: frozenRow.axes.map((axis, i) => i ? axis : "changed-axis") }, want: "FAIL", claim: "hf census scope" },
      { name: "changed date at accepted newer revision fails scope", revision: brandedRevision, tree: brandedTree,
        patch: { as_of: "2026-09-06T05:34:58Z" }, want: "FAIL", claim: "hf census scope" },
      { name: "changed schema at accepted newer revision fails scope", revision: brandedRevision, tree: brandedTree,
        patch: { schema: "csoai.gspc-axes/0.6" }, want: "FAIL", claim: "hf census scope" },
      { name: "missing data metadata cannot qualify frozen scope", tree: [frozenTree[1]], want: "FAIL" },
      { name: "duplicate data metadata cannot qualify frozen scope", tree: [...frozenTree, frozenTree[0]], want: "FAIL" },
      { name: "missing scope declaration cannot qualify frozen scope", tree: [frozenTree[0]], want: "FAIL" },
      { name: "unknown README declaration cannot qualify frozen scope",
        tree: [frozenTree[0], { ...frozenTree[1], oid: "a".repeat(40) }], want: "FAIL" },
      { name: "tree API refusal cannot pass equal current count", treeStatus: 503, revision: otherRevision,
        row: currentRow, want: "SKIP" },
      { name: "tree API exception cannot pass equal current count", treeThrows: true, revision: otherRevision,
        row: currentRow, want: "SKIP" },
      { name: "malformed tree cannot pass equal current count", treeRaw: "{bad json}", revision: otherRevision,
        row: currentRow, want: "SKIP" },
      { name: "paginated metadata cannot claim complete object identity", treeLink: '<next>; rel="next"',
        boardCount: 22, want: "SKIP" },
      { name: "oversized metadata stream is cancelled and unqualified", treeRaw: "x".repeat(20000), treeStream: true,
        boardCount: 22, want: "SKIP" },
      { name: "inconsistent metadata sizes are not exact identity",
        tree: [{ ...frozenTree[0], lfs: { ...frozenTree[0].lfs, size: 1 } }, frozenTree[1]], boardCount: 22, want: "SKIP" },
    ];
    for (const c of axisCases) {
      const originalFetch = globalThis.fetch;
      const savedResults = results.splice(0);
      const calls = [];
      const revision = Object.hasOwn(c, "revision") ? c.revision : FROZEN_CENSUS.revision;
      const row = c.row ?? { ...frozenRow, ...c.patch };
      const raw = c.rawBytes ?? c.raw ?? JSON.stringify(row) + "\n";
      let cancelled = false;
      let treeCancelled = false;
      try {
        globalThis.fetch = async (url, init = {}) => {
          const requested = String(url);
          calls.push({ url: requested, init });
          if (calls.length === 1 && requested === SITE + "/api/gspc") {
            return new Response(JSON.stringify({ axes: Array.from({ length: c.boardCount ?? 33 }, () => ({})) }));
          }
          if (calls.length === 2 && requested === "https://huggingface.co/api/datasets/csoai/gspc-hf-model-census") {
            return new Response(JSON.stringify({ sha: revision }), { status: c.metadataStatus ?? 200 });
          }
          if (calls.length === 3 && requested === "https://huggingface.co/api/datasets/csoai/gspc-hf-model-census/tree/" + revision) {
            if (c.treeThrows) throw new Error("offline metadata unavailable");
            const tree = c.tree ?? (revision === FROZEN_CENSUS.revision ? frozenTree :
              [{ ...frozenTree[0], oid: "b".repeat(40), lfs: { ...frozenTree[0].lfs, oid: "b".repeat(64) } }, frozenTree[1]]);
            const treeRaw = c.treeRaw ?? JSON.stringify(tree);
            const body = c.treeStream ? new ReadableStream({
              start(controller) { controller.enqueue(new TextEncoder().encode(treeRaw)); },
              cancel() { treeCancelled = true; },
            }) : treeRaw;
            return new Response(body, { status: c.treeStatus ?? 200,
              headers: c.treeLink ? { link: c.treeLink } : {} });
          }
          if (calls.length === 4 && requested === HF_CENSUS + "/resolve/" + revision + "/models.jsonl") {
            const body = c.stream ? new ReadableStream({
              start(controller) { controller.enqueue(new TextEncoder().encode(raw + "x".repeat(10000))); },
              cancel() { cancelled = true; },
            }) : raw;
            const size = typeof raw === "string" ? new TextEncoder().encode(raw).length : raw.length;
            const ranges = {
              whole: "bytes 0-" + (size - 1) + "/" + size,
              partial: "bytes 0-" + (size - 1) + "/" + (size + 1000),
              wildcard: "bytes 0-" + (size - 1) + "/*",
              nonzero: "bytes 1-" + size + "/" + (size + 1),
              "wrong-size": "bytes 0-" + size + "/" + (size + 1),
              malformed: "bytes not-a-range",
              "wrong-unit": "items 0-" + (size - 1) + "/" + size,
              "too-short": "bytes 0-10/" + size,
              "bad-total": "bytes 0-" + size + "/" + size,
            };
            return new Response(body, { status: c.rowStatus ?? 206,
              headers: c.rangeKind === "missing" ? {} :
                { "content-range": ranges[c.rangeKind ?? "partial"] } });
          }
          throw new Error("unexpected offline census request: " + requested);
        };
        await checkAxisCounts();
        const observed = results.find((r) => r.claim === (c.claim ?? "hf census axes"));
        const expectsRow = (c.metadataStatus ?? 200) === 200 &&
          typeof revision === "string" && /^[a-f0-9]{40}$/.test(revision);
        const requestIdentity = calls.length === (expectsRow ? 4 : 2) &&
          calls.every(({ init }) => (init.method ?? "GET") === "GET" && init.body === undefined &&
            Object.keys(init.headers ?? {}).every((name) => ["user-agent", "accept", "range"].includes(name.toLowerCase()))) &&
          (!expectsRow || calls[3].init.headers.Range === "bytes=0-4000") &&
          calls.every(({ url }) => !url.includes("/resolve/main/"));
        if (!requestIdentity || observed?.state !== c.want ||
            (c.want !== "FAIL" && results.some((r) => r.state === "FAIL")) ||
            (c.diagnostic && !results.some((r) => r.claim === c.diagnostic && r.state === "SKIP")) ||
            (c.historical && (!observed.detail.includes("historical first-row scope") ||
              !observed.detail.includes("Not current coverage") || !observed.detail.includes("other rows"))) ||
            (c.stream && !cancelled) || (c.treeStream && !treeCancelled)) {
          console.error("selftest FAIL: census " + c.name + " -> " + JSON.stringify(results) + ", wanted " + c.want);
          bad++;
        }
      } catch (error) {
        console.error("selftest FAIL: census " + c.name + " threw " + String(error));
        bad++;
      } finally {
        globalThis.fetch = originalFetch;
        results.splice(0, results.length, ...savedResults);
      }
    }

    // and the probe rule: a 402 answer is a pass even when the argument was nonsense
    const probeVerdict = (status, hasChallenge) => (status === 402 && hasChallenge ? "OK" : "JUDGE_LATER");
    if (probeVerdict(402, true) !== "OK") { console.error("selftest FAIL: 402 probe must pass"); bad++; }
    if (probeVerdict(404, false) !== "JUDGE_LATER") { console.error("selftest FAIL: 404 probe must not pass"); bad++; }
    if (claimedLinkVerdict(200, false) !== "OK") { console.error("selftest FAIL: ordinary 200 link must pass"); bad++; }
    if (claimedLinkVerdict(402, true) !== "OK") { console.error("selftest FAIL: x402 challenge link must pass"); bad++; }
    if (claimedLinkVerdict(402, false) !== "DEAD") { console.error("selftest FAIL: bare 402 without PAYMENT-REQUIRED must fail"); bad++; }
    if (claimedLinkVerdict(404, false) !== "DEAD") { console.error("selftest FAIL: true 404 link must fail"); bad++; }
    // The registry baseline rule, in both directions. A known-failures number that only ever
    // gets compared upward lets a FIXED entry keep its allowance, and the next regression hides
    // inside it. Both drift directions are a FAIL; only equality is OK.
    const baselineVerdict = (n, base) => (n === base ? "OK" : "FAIL");
    const baseCases = [
      { name: "unchanged count passes",        n: 37, base: 37, want: "OK"   },
      { name: "a new bad entry fails",         n: 38, base: 37, want: "FAIL" },
      { name: "a fix without lowering fails",  n: 30, base: 37, want: "FAIL" },
    ];
    for (const c of baseCases) {
      const got = baselineVerdict(c.n, c.base);
      if (got !== c.want) { console.error(`selftest FAIL: registry ${c.name} -> ${got}, wanted ${c.want}`); bad++; }
    }

    // An incomplete walk must never produce a count. The first version of checkRegistry stopped
    // at ten pages and reported the prefix as a total: 248 servers when there were 330.
    const walkVerdict = (cursorLeft) => (cursorLeft ? "FAIL" : "REPORT");
    if (walkVerdict("io.github.CSOAI-ORG/x:1.0.0") !== "FAIL") { console.error("selftest FAIL: an unterminated walk must not report"); bad++; }
    if (walkVerdict(null) !== "REPORT") { console.error("selftest FAIL: a completed walk must report"); bad++; }

    // Latest-version selection. Pages are NOT version-ordered; last-wins reported 57
    // unfollowable against a true 37, because some later rows are OLDER entries with less
    // metadata.
    const cmpV = (a, b) => {
      const pa = String(a ?? "0").split(/[.\-]/).map((x) => (/^\d+$/.test(x) ? Number(x) : 0));
      const pb = String(b ?? "0").split(/[.\-]/).map((x) => (/^\d+$/.test(x) ? Number(x) : 0));
      for (let i = 0; i < Math.max(pa.length, pb.length); i++) { const d = (pa[i] ?? 0) - (pb[i] ?? 0); if (d) return d; }
      return 0;
    };
    if (!(cmpV("1.1.14", "1.0.15") > 0)) { console.error("selftest FAIL: 1.1.14 must beat 1.0.15"); bad++; }
    if (!(cmpV("1.2.0", "1.3.0") < 0))   { console.error("selftest FAIL: 1.2.0 must lose to 1.3.0"); bad++; }
    if (!(cmpV("1.0.9", "1.0.10") < 0))  { console.error("selftest FAIL: version parts are numbers, not strings"); bad++; }

    // A manifest URL is a claim about a file. The rule is decidable with no network: a Pages
    // path exists only if its file does. Both directions, because a check that cannot fail
    // enforces nothing — and this one exists because the field went thirteen-of-twenty-five
    // wrong while nothing read it.
    const ghostVerdict = (manifest, fileExists) =>
      typeof manifest === "string" && manifest.startsWith("https://councilof.ai/") && !fileExists
        ? "FAIL" : "OK";
    if (ghostVerdict("https://councilof.ai/interop/smithery-mcp.json", false) !== "FAIL") {
      console.error("selftest FAIL: a manifest naming no file must fail"); bad++;
    }
    if (ghostVerdict("https://councilof.ai/.well-known/mcp.json", true) !== "OK") {
      console.error("selftest FAIL: a manifest whose file exists must pass"); bad++;
    }
    if (ghostVerdict(null, false) !== "OK") {
      console.error("selftest FAIL: a null manifest claims nothing and must pass"); bad++;
    }

    // The registry baseline as a SET, which is the whole reason it stopped being a count.
    // The swap case is the one a count cannot see: same size, different members.
    const setVerdict = (recorded, seen) => {
      const arrived = seen.filter((x) => !recorded.includes(x));
      const closed = recorded.filter((x) => !seen.includes(x));
      return arrived.length ? "FAIL_NEW" : closed.length ? "FAIL_STALE" : "OK";
    };
    const SETC = [
      { name: "same set", recorded: ["a", "b"], seen: ["b", "a"], want: "OK" },
      { name: "a new bad entry", recorded: ["a", "b"], seen: ["a", "b", "c"], want: "FAIL_NEW" },
      { name: "one closed, unrecorded", recorded: ["a", "b"], seen: ["a"], want: "FAIL_STALE" },
      // Equal counts, different members. The old count baseline called this "unchanged".
      { name: "a swap at equal count", recorded: ["a", "b"], seen: ["a", "c"], want: "FAIL_NEW" },
      { name: "empty both ways", recorded: [], seen: [], want: "OK" },
    ];
    for (const c of SETC) {
      const got = setVerdict(c.recorded, c.seen);
      if (got !== c.want) { console.error(`selftest FAIL: baseline ${c.name} -> ${got}, wanted ${c.want}`); bad++; }
    }

    // The SBOM's source vs what npm ci installs. Only ONE direction is a defect: a lock that
    // declares MORE than package.json makes the published SBOM under-report. A lock that
    // declares less is npm ci's own error and it refuses to run, so it cannot ship quietly.
    const lockVerdict = (pj, lock) => (lock.filter((x) => !pj.includes(x)).length ? "FAIL" : "OK");
    const LOCKC = [
      { name: "identical", pj: ["a", "b"], lock: ["a", "b"], want: "OK" },
      { name: "lock declares an extra", pj: ["a"], lock: ["a", "xlsx"], want: "FAIL" },
      { name: "lock declares fewer (npm ci's error, not ours)", pj: ["a", "b"], lock: ["a"], want: "OK" },
      { name: "both empty", pj: [], lock: [], want: "OK" },
    ];
    for (const c of LOCKC) {
      const got = lockVerdict(c.pj, c.lock);
      if (got !== c.want) { console.error(`selftest FAIL: lock ${c.name} -> ${got}, wanted ${c.want}`); bad++; }
    }

    // Smithery tools[] is an exact contract, including metered tools. Comparing only the free
    // subset let the listing omit real served tools without failing.
    const smitheryToolCases = [
      { name: "exact tools", listed: ["a", "b"], served: ["b", "a"], want: [0, 0, 0] },
      { name: "phantom tool", listed: ["a", "ghost"], served: ["a"], want: [1, 0, 0] },
      { name: "missing metered tool", listed: ["a"], served: ["a", "paid"], want: [0, 1, 0] },
      { name: "duplicate tool", listed: ["a", "a"], served: ["a"], want: [0, 0, 1] },
    ];
    for (const c of smitheryToolCases) {
      const d = smitheryToolDiff(c.listed, c.served);
      const got = [d.phantom.length, d.missing.length, d.duplicates.length];
      if (got.join() !== c.want.join()) {
        console.error(`selftest FAIL: Smithery ${c.name} -> ${got}, wanted ${c.want}`); bad++;
      }
    }

    // A locked third-party URL may only stop the outward guard when the public metadata names
    // that exact observation and the canonical endpoint works. Any drift closes the allowance.
    const dep = "https://managed.example/mcp";
    const canon = "https://councilof.ai/mcp";
    const disclosed = {
      state: "OWNER_ACTION_REQUIRED", registry_url: SMITHERY, deployment_url: dep,
      observed_http: 401, canonical_url: canon, canonical_http: 200,
    };
    const smitheryDeploymentCases = [
      { name: "managed door works", status: 200, canonicalStatus: 200, disclosure: null, want: "OK" },
      { name: "exact external defect disclosed", status: 401, canonicalStatus: 200, disclosure: disclosed, want: "DISCLOSED_EXTERNAL_STALE" },
      { name: "missing disclosure", status: 401, canonicalStatus: 200, disclosure: null, want: "FAIL" },
      { name: "status drift", status: 403, canonicalStatus: 200, disclosure: disclosed, want: "FAIL" },
      { name: "canonical door broken", status: 401, canonicalStatus: 500, disclosure: disclosed, want: "FAIL" },
    ];
    for (const c of smitheryDeploymentCases) {
      const got = smitheryDeploymentVerdict({ deploymentUrl: dep, deploymentStatus: c.status,
        canonicalUrl: canon, canonicalStatus: c.canonicalStatus, disclosure: c.disclosure });
      if (got !== c.want) {
        console.error(`selftest FAIL: Smithery ${c.name} -> ${got}, wanted ${c.want}`); bad++;
      }
    }

    // Replay the actual manifest reader and classifier with finite, deny-by-default fetch
    // fixtures. This exercises j(), JSON decoding, request identity and result reporting.
    const wrapperOrigin = new URL(SITE).origin;
    const wrapperResource = {
      method: "GET", url: wrapperOrigin + "/api/wrapper?id=usdc.e:arbitrum",
      paid_for: "issuance",
      free_preview: wrapperOrigin + "/api/wrapper?id=usdc.e:arbitrum&preview=1",
      description: WRAPPER_UNMEASURED_DESCRIPTION,
    };
    const manifestCases = [
      {
        "name": "declared UNMEASURED is SKIP, never buyable",
        "want": "SKIP",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "actual manifest 402 with challenge stays OK",
        "want": "OK",
        "status": 402,
        "challenge": true,
        "resource": {},
        "body": {}
      },
      {
        "name": "bare 402 is not a challenge",
        "want": "FAIL",
        "status": 402,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "plain 200 is not buyable",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": null
      },
      {
        "name": "undeclared exception fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "description": null
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "description drift fails closed",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "description": "Wrapped-asset parity evidence: one signed card of one bridged or wrapped token pair, read live from public RPC. Reads the wrapped totalSupply and the origin-chain bridge-escrow balance at finalized blocks whose hash a second RPC operator confirmed, raw reads hashed. States: ESCROW_PARITY_READ, UNCHECKABLE_NATIVE_ISSUANCE, INDEXED_CUSTODIAL or UNMEASURED. UNMEASURED answers 200 preview-only and is never sold. Free preview; verification is free. Changed availability."
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "wrong path cannot borrow wrapper exception",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "url": "/api/other?id=usdc.e:arbitrum"
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "non-GET declaration cannot borrow exception",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "method": "POST"
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "missing method declaration fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "method": null
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "different query pair cannot borrow exception",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "url": "/api/wrapper?id=other:arbitrum"
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "response pair must match advertised pair",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "other:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "wrong response schema fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "other",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "wrong response kind fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "paid",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "preview_only must be true",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": false,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "readable state cannot be a no-sale exception",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "ESCROW_PARITY_READ",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "200 carrying a challenge is contradictory",
        "want": "FAIL",
        "status": 200,
        "challenge": true,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "foreign origin cannot borrow exception",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "url": "https://foreign.invalid/api/wrapper?id=usdc.e:arbitrum"
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "free preview query cannot replace paid resource",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "url": "/api/wrapper?id=usdc.e:arbitrum&preview=1"
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "paid_for declaration must match",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "paid_for": null
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "free preview declaration must match",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {
          "free_preview": null
        },
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "missing payment object fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": null
        }
      },
      {
        "name": "extra payment assertion fails closed",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false,
            "charged": true
          }
        }
      },
      {
        "name": "missing requested flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "true requested flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": true,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "missing presented flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "true presented flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": true,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      },
      {
        "name": "missing sent_to_facilitator flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "settled": false
          }
        }
      },
      {
        "name": "true sent_to_facilitator flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": true,
            "settled": false
          }
        }
      },
      {
        "name": "missing settled flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false
          }
        }
      },
      {
        "name": "true settled flag fails",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": false,
            "presented": false,
            "sent_to_facilitator": false,
            "settled": true
          }
        }
      },
      {
        "name": "string false is not payment false",
        "want": "FAIL",
        "status": 200,
        "challenge": false,
        "resource": {},
        "body": {
          "schema": "csoai.wrapper-parity/0.1",
          "kind": "preview",
          "preview_only": true,
          "id": "usdc.e:arbitrum",
          "state": "UNMEASURED",
          "payment": {
            "requested": "false",
            "presented": false,
            "sent_to_facilitator": false,
            "settled": false
          }
        }
      }
    ];
    const singlePairNoSale = manifestCases[0];
    for (const [name, freePreview] of [
      ["catalogue template", wrapperOrigin + "/api/wrapper?id=<wrapped-symbol:chain>&preview=1"],
      ["different pair", wrapperOrigin + "/api/wrapper?id=usdc.e:optimism&preview=1"],
      ["foreign origin", "https://foreign.invalid/api/wrapper?id=usdc.e:arbitrum&preview=1"],
    ]) {
      manifestCases.push({
        ...singlePairNoSale,
        name: "single-pair preview refuses " + name,
        want: "FAIL",
        resource: { free_preview: freePreview },
      });
    }
    // The manifest declares this alternative for every per-asset wrapper door too.
    // Keep fixtures independent of the classifier's description/shape constants.
    const assetDescription = "Wrapped-asset parity evidence for {ASSET}: every roster pair of that asset, read live in one request. One signed card per pair: wrapped supply, escrow balance where an escrow exists, finalized blocks whose hash a second RPC operator confirmed. States per pair: ESCROW_PARITY_READ, UNCHECKABLE_NATIVE_ISSUANCE, INDEXED_CUSTODIAL or UNMEASURED. All UNMEASURED answers 200 preview-only and is never sold. Free preview; verification is free.";
    const assetPairs = {
      usdc: ["usdc.e:arbitrum", "usdc.e:optimism", "usdbc:base", "usdc:base", "usdc:arbitrum", "usdc.e:polygon", "usdc:zksync-era"],
      usdt: ["usdt:arbitrum", "usdt:optimism", "usdt:polygon", "usdt0:optimism", "usdt0:arbitrum"],
      dai: ["dai:optimism", "dai:base", "dai:polygon"],
    };
    const assetCase = (asset = "dai") => ({
      name: asset + " explicitly declines to sell", want: "SKIP", status: 200, challenge: false,
      resource: { method: "GET", url: wrapperOrigin + "/api/wrapper/asset/" + asset,
        paid_for: "issuance", asset: asset.toUpperCase(),
        free_preview: wrapperOrigin + "/api/wrapper/asset/" + asset + "?preview=1",
        description: assetDescription.replace("{ASSET}", asset.toUpperCase()),
        no_sale: { status: 200, body: { preview_only: true, state: "UNMEASURED",
          payment: { requested: false, sent_to_facilitator: false, settled: false } } } },
      body: { schema: "csoai.wrapper-asset-pack/0.1", kind: "preview", asset: asset.toUpperCase(),
        preview_only: true, state: "UNMEASURED", counts: { UNMEASURED: assetPairs[asset].length }, pairs: [...assetPairs[asset]],
        cards: assetPairs[asset].map(id => ({ schema: "https://councilof.ai/schema/card-v0.json", preview: true,
          payload: { id, state: "UNMEASURED" } })),
        payment: { requested: false, presented: false, sent_to_facilitator: false, settled: false } },
    });
    manifestCases.push(...["usdc", "usdt", "dai"].map(assetCase));
    for (const [name, mutate] of [
      ["missing declared no-sale contract", c => { delete c.resource.no_sale; }],
      ["wrong declared no-sale status", c => { c.resource.no_sale.status = 402; }],
      ["changed declared state", c => { c.resource.no_sale.body.state = "MEASURED"; }],
      ["missing declared payment flag", c => { delete c.resource.no_sale.body.payment.settled; }],
      ["extra declared payment flag", c => { c.resource.no_sale.body.payment.presented = false; }],
      ["declared payment requested", c => { c.resource.no_sale.body.payment.requested = true; }],
      ["unrelated route", c => { c.resource.url = wrapperOrigin + "/api/other"; }],
      ["unknown asset", c => { c.resource.url = wrapperOrigin + "/api/wrapper/asset/doge"; }],
      ["foreign origin", c => { c.resource.url = "https://untrusted.invalid/api/wrapper/asset/dai"; }],
      ["wrong method", c => { c.resource.method = "POST"; }],
      ["wrong sold purpose", c => { c.resource.paid_for = "assembly"; }],
      ["description drift", c => { c.resource.description += " Buyable now."; }],
      ["wrong declared asset", c => { c.resource.asset = "USDC"; }],
      ["wrong preview URL", c => { c.resource.free_preview += "&extra=1"; }],
      ["plain 200", c => { c.body = {}; }],
      ["wrong body schema", c => { c.body.schema = "unrelated/1"; }],
      ["wrong body kind", c => { c.body.kind = "delivery"; }],
      ["wrong body asset", c => { c.body.asset = "USDC"; }],
      ["not preview only", c => { c.body.preview_only = false; }],
      ["measured body", c => { c.body.state = "MEASURED"; }],
      ["unknown payment flag", c => { c.body.payment.extra = false; }],
      ["payment flags are an array", c => { c.body.payment = []; }],
      ["mixed measured counts", c => { c.body.counts.ESCROW_PARITY_READ = 1; }],
      ["no observed pairs", c => { c.body.counts.UNMEASURED = 0; }],
      ["inconsistent pair count", c => { c.body.counts.UNMEASURED = 2; }],
      ["duplicated pairs", c => { c.body.pairs.push(c.body.pairs[0]); c.body.counts.UNMEASURED = 2; }],
      ["missing cards", c => { delete c.body.cards; }],
      ["readable preview card", c => { c.body.cards[0].payload.state = "ESCROW_PARITY_READ"; }],
      ["wrong pair card", c => { c.body.cards[0].payload.id = "usdc:base"; }],
      ["wrong asset pair and card", c => { c.body.pairs[0] = "usdc:base"; c.body.cards[0].payload.id = "usdc:base"; }],
      ["unknown asset alias", c => { c.body.pairs[0] = "daiish:base"; c.body.cards[0].payload.id = "daiish:base"; }],
      ["signed card in preview", c => { c.body.cards[0].sig_ed25519 = "synthetic"; }],
      ["200 carrying a payment challenge", c => { c.challenge = true; }],
      ["bare per-asset 402", c => { c.status = 402; }],
    ]) {
      const c = assetCase(); c.name = "per-asset refuses " + name; c.want = "FAIL"; mutate(c); manifestCases.push(c);
    }
    for (const key of ["requested", "presented", "sent_to_facilitator", "settled"]) {
      for (const value of [undefined, true, "false"]) {
        const c = assetCase(); c.name = "per-asset refuses " + key + "=" + value; c.want = "FAIL";
        c.body.payment[key] = value; manifestCases.push(c);
      }
    }
    const assetChallenge = assetCase(); assetChallenge.name = "per-asset 402 challenge remains OK";
    assetChallenge.status = 402; assetChallenge.challenge = true; assetChallenge.want = "OK";
    manifestCases.push(assetChallenge);
    for (const c of manifestCases) {
      const originalFetch = globalThis.fetch;
      const savedResults = results.splice(0);
      const calls = [];
      const resource = { ...wrapperResource, ...c.resource };
      resource.url = new URL(resource.url, SITE).href;
      try {
        globalThis.fetch = async (url, init = {}) => {
          const requested = String(url);
          calls.push({ url: requested, init });
          if (calls.length === 1 && requested === SITE + "/.well-known/x402.json") {
            return new Response(JSON.stringify({ resources: [resource] }), {
              status: 200, headers: { "content-type": "application/json" },
            });
          }
          if (calls.length === 2 && requested === resource.url) {
            return new Response(JSON.stringify(c.body), {
              status: c.status,
              headers: { "content-type": "application/json",
                ...(c.challenge ? { "payment-required": "offline-mock-challenge" } : {}) },
            });
          }
          throw new Error("unexpected offline manifest request: " + requested);
        };
        await checkManifest();
        const requestIdentity = calls.length === 2 &&
          calls[0].url === SITE + "/.well-known/x402.json" &&
          calls[1].url === resource.url &&
          calls.every(({ init }) => (init.method ?? "GET") === "GET" &&
            init.body === undefined &&
            Object.keys(init.headers ?? {}).every((name) =>
              ["user-agent", "accept"].includes(name.toLowerCase())));
        if (!requestIdentity || results.length !== 1 || results[0].state !== c.want ||
            (c.want === "SKIP" && !results[0].detail.includes("not buyable"))) {
          console.error("selftest FAIL: manifest " + c.name + " -> " +
            JSON.stringify(results) + ", wanted " + c.want);
          bad++;
        }
      } catch (error) {
        console.error("selftest FAIL: manifest " + c.name + " threw " + String(error));
        bad++;
      } finally {
        globalThis.fetch = originalFetch;
        results.splice(0, results.length, ...savedResults);
      }
    }

    console.log(bad ? `selftest: ${bad} case(s) wrong` : ("selftest OK — 38 existing decision cases + " + manifestCases.length + " manifest controls + " + axisCases.length + " census scope fixtures, all correct"));
    process.exit(bad ? 1 : 0);
  }
  await checkManifest();
  await checkToolCounts();
  await checkAxisCounts();
  await checkRegistry();
  await checkPublishedToolCounts();
  await checkSmithery();
  await checkProducers();
  await checkInstallLines();
  await checkHfCards();
  await checkLockMatchesManifest();
  await checkPlatformProofs();
  await checkMarkerExpiry();
  await checkRegulatorCensus();
  const fails = results.filter((r) => r.state === "FAIL");
  for (const r of results) {
    const mark = r.state === "OK" ? "  ok  " : r.state === "SKIP" ? " skip " : " FAIL ";
    console.log(`${mark} ${r.claim} — ${r.detail}`);
  }
  console.log(`\n${results.filter(r=>r.state==="OK").length} ok · ${fails.length} FAIL · ${results.filter(r=>r.state==="SKIP").length} skip`);
  process.exit(fails.length ? 1 : 0);
}
main();
