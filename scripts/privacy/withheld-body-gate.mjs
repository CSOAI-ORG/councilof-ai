#!/usr/bin/env node
/**
 * A withheld body must not be served. Assert that on the LIVE apex, not in the build.
 *
 * WHY. On 2026-12-30 commit 5c9d7905 withheld public/interop/xrpl-impersonation-2026-09/
 * mirrors/xrpscan-tokens-6500.json: one token description in that snapshot carries an outside
 * person's email address. The sidecar was rewritten to body_withheld: true, keeping the sha256
 * and byte count so the response stays identifiable, and the body was deleted from the tree.
 * That was correct, and it worked in the build.
 *
 * It did not reach production. On 2027-01-01, two days and twelve successful deploys later:
 *
 *   councilof.ai                  → 200, 91037 bytes, sha256 44af049d… (the withheld body)
 *   councilof-ai.pages.dev        → 404
 *
 * The same apex/alias divergence assert-prerender-live.mjs exists for had stranded a withheld
 * privacy record on the apex, and nothing looked. Every other surface promise here is gated —
 * prices, brand, links, capability parity, the public root — but the one promise a corrections
 * ledger actually makes, that withdrawn evidence stops being served, was gated nowhere.
 *
 * A withdrawal the ledger records and the apex ignores is worse than no withdrawal: it tells
 * a relying party the bytes are gone while they are still fetchable.
 *
 * UNCHECKABLE is not clean. A host we cannot read is a failure, not a pass: the whole point is
 * that nobody looked last time. Only a definite 404/410 clears a path.
 *
 *   node scripts/privacy/withheld-body-gate.mjs --selftest   # prove it can go red, offline
 *   node scripts/privacy/withheld-body-gate.mjs              # apex
 *   node scripts/privacy/withheld-body-gate.mjs --host https://councilof.ai \
 *     --also https://councilof-ai.pages.dev
 *   node scripts/privacy/withheld-body-gate.mjs --dir dist/client   # sidecars in a built tree
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const UA = "CSOAI-withheld-body-gate/1.0";
const MAX_TRIES = 3;
const RETRY_MS = 4000;

const args = process.argv.slice(2);
const take = (flag, fallback) => {
  const i = args.indexOf(flag);
  return i >= 0 ? args[i + 1] : fallback;
};
const takeAll = (flag) => args.flatMap((a, i) => (a === flag ? [args[i + 1]] : []));

/**
 * The verdict for ONE (host, path) observation. Split out so --selftest can drive it with
 * synthetic statuses and prove the gate goes red, without a network and without a tree.
 *
 *   200            SERVED      — a finding. The withheld body is fetchable.
 *   404 | 410      WITHHELD    — the only clear pass.
 *   0              UNCHECKABLE — host unreadable; fails, because unchecked is not checked.
 *   anything else  UNEXPECTED  — fails; a 403 or a 500 does not establish the body is gone.
 */
export const verdict = ({ status, error }) => {
  if (error || status === 0) return { state: "UNCHECKABLE", ok: false };
  if (status === 200) return { state: "SERVED", ok: false };
  if (status === 404 || status === 410) return { state: "WITHHELD", ok: true };
  return { state: `UNEXPECTED_${status}`, ok: false };
};

if (args.includes("--selftest")) {
  const cases = [
    [{ status: 200 }, "SERVED", false],
    [{ status: 404 }, "WITHHELD", true],
    [{ status: 410 }, "WITHHELD", true],
    [{ status: 0, error: "ENOTFOUND" }, "UNCHECKABLE", false],
    [{ status: 403 }, "UNEXPECTED_403", false],
    [{ status: 500 }, "UNEXPECTED_500", false],
  ];
  let bad = 0;
  for (const [obs, state, ok] of cases) {
    const v = verdict(obs);
    const good = v.state === state && v.ok === ok;
    if (!good) bad++;
    console.log(`  ${good ? "✓" : "✗"} ${JSON.stringify(obs)} → ${v.state} (ok=${v.ok})`);
  }
  // The planted case: a gate that never reddens on a served body proves nothing.
  if (verdict({ status: 200 }).ok !== false) {
    console.log("  ✗ a served withheld body did not fail the gate");
    bad++;
  }
  console.log(bad === 0
    ? "withheld-body-gate --selftest: PASS (200 fails, 404/410 pass, unreadable fails)"
    : `withheld-body-gate --selftest: FAIL — ${bad} case(s)`);
  process.exit(bad === 0 ? 0 : 1);
}

const dir = take("--dir", "public");
const hosts = [take("--host", "https://councilof.ai"), ...takeAll("--also")]
  .filter(Boolean)
  .map((h) => h.replace(/\/$/, ""));

const walk = (base) => {
  const out = [];
  const visit = (d) => {
    let entries;
    try { entries = readdirSync(d, { withFileTypes: true }); } catch { return; }
    for (const e of entries) {
      const p = join(d, e.name);
      if (e.isDirectory()) visit(p);
      else if (e.isFile() && e.name.endsWith(".meta.json")) out.push(p);
    }
  };
  visit(base);
  return out;
};

const absDir = join(ROOT, dir);
let present = true;
try { statSync(absDir); } catch { present = false; }
if (!present) {
  // A sparse worktree is the standing doctrine for data/doc PRs. Say so; do not paint a
  // missing directory as a clean surface.
  console.log(`withheld-body-gate: ${dir} is not in this checkout — nothing scanned, nothing cleared`);
  process.exit(0);
}

const withheld = [];
for (const metaPath of walk(absDir)) {
  let meta;
  try { meta = JSON.parse(readFileSync(metaPath, "utf8")); } catch { continue; }
  if (meta?.body_withheld !== true) continue;
  const rel = relative(absDir, metaPath).split(sep).join("/");
  withheld.push({
    urlPath: "/" + rel.replace(/\.meta\.json$/, ""),
    reason: typeof meta.withheld_reason === "string" ? meta.withheld_reason : "(no reason recorded)",
    on: meta.withheld_on ?? "(no date recorded)",
    sha256: meta.sha256 ?? null,
  });
}

if (withheld.length === 0) {
  console.log(`withheld-body-gate: no sidecar under ${dir} carries body_withheld: true`);
  process.exit(0);
}

const get = async (url) => {
  for (let attempt = 1; attempt <= MAX_TRIES; attempt++) {
    try {
      // HEAD would be enough, but a withheld body is exactly the thing not to pull down:
      // method HEAD keeps the bytes off this runner while still reading the status.
      const r = await fetch(url, { method: "HEAD", headers: { "user-agent": UA }, redirect: "follow" });
      return { status: r.status, error: null };
    } catch (err) {
      const msg = err instanceof Error ? (err.cause?.message || err.message) : String(err);
      if (attempt === MAX_TRIES) return { status: 0, error: msg };
      await new Promise((r) => setTimeout(r, RETRY_MS));
    }
  }
  return { status: 0, error: "unreachable" };
};

const fails = [];
console.log(`withheld-body-gate: ${withheld.length} withheld body/bodies · ${hosts.length} host(s)`);
for (const host of hosts) {
  for (const w of withheld) {
    const url = `${host}${w.urlPath}`;
    const v = verdict(await get(url));
    if (v.ok) {
      console.log(`  ✓ ${v.state}  ${url}`);
    } else {
      console.log(`  ✗ ${v.state}  ${url}`);
      console.log(`      withheld ${w.on}: ${w.reason}`);
      if (v.state === "SERVED" && w.sha256) {
        console.log(`      the sidecar still names this response: sha256 ${w.sha256}`);
      }
      fails.push(`${v.state} ${url}`);
    }
  }
}

if (fails.length > 0) {
  console.log(`\n✗ ${fails.length} withheld body/bodies not confirmed gone from a live host.`);
  console.log("  A withdrawal recorded in the tree but served on the apex is not a withdrawal.");
  console.log("  If the build is correct and only the apex is wrong, the alias is diverged:");
  console.log("    node scripts/review/pages-release-target.mjs --config wrangler.jsonc --branch master");
  console.log("    npx wrangler pages deploy dist/client --project-name=councilof-ai --branch=master");
  process.exit(1);
}
console.log("withheld-body-gate OK: every withheld body is absent from every host checked");
