import {resolveBoardReference,finishBoardReference} from './surface/render-board-reference.mjs';
import {commitBoard} from './surface/commit-board.mjs';
import {commitFabric} from './surface/commit-fabric.mjs';
import {guardRenderedBoard} from './surface/board-render-guard.mjs';
import { parseRenderRequest, validateOfflineOrigin, allowOfflineRequest, snapshotFailure } from "./surface/prerender-io.mjs";
/* prerender.mjs — turn a Vite SPA build into real HTML files, one per route.
 *
 * THE DIAGNOSIS THIS IMPLEMENTS. csoai.org is not a site with a broken prerenderer. It
 * has no prerenderer at all. What it has is:
 *
 *   · a Vite SPA — `<div id="root"></div>`, one 1.26 MB bundle, 399 routes declared
 *     inside it, 273 dynamic imports, react-helmet for per-route meta;
 *   · a blanket catch-all rewrite, so EVERY path returns 200 with that shell. `/vercel.json`,
 *     `/netlify.toml`, `/_redirects` and `/404.html` all return 200 and the shell, which
 *     means the site has no 404 at all and every nonexistent URL is a valid page to a
 *     crawler;
 *   · and about five hand-authored standalone HTML files — /govbench, /tools, /pricing,
 *     /sov-space — sitting in the build output. Those carry no bundle reference and no
 *     root div. Somebody made them by hand.
 *
 * The last point is the useful one: those five prove the hosting serves a real HTML file
 * per path perfectly well. Nothing about the platform needs to change. What is missing is
 * a build step that produces the other 394.
 *
 * WHAT THIS DOES. After `vite build`, it serves `dist/` locally, loads every route in
 * headless Chromium, waits for the app to actually paint, and writes the rendered DOM
 * back as `dist/<route>/index.html`. The bundle tag stays in place, so the browser still
 * hydrates and the app behaves exactly as it does now — but a crawler, an answer engine,
 * an LLM fetch and a link preview all get the text.
 *
 * WHY SNAPSHOTTING RATHER THAN SSR. SSR means moving the app to a server runtime and
 * making 273 dynamic imports and every browser-only API server-safe. That is weeks. This
 * is a build step, it changes no application code, and it produces exactly the artefact
 * the five hand-made pages already prove the host will serve. If the estate later wants
 * true SSR, nothing here blocks it.
 *
 * WHAT IT WILL NOT FIX, said plainly: a route whose content arrives from a network call
 * after load will snapshot with whatever was on screen at the wait threshold. Those routes
 * need either a longer per-route wait or real SSR. The report at the end lists every route
 * that came out thin so none of them passes silently.
 *
 *   node prerender.mjs                      # dist/, all discovered routes
 *   node prerender.mjs --dist build --min 400 --wait 2500
 *   node prerender.mjs --routes routes.txt  # explicit list, one per line
 *
 * CONCURRENCY. With no --port the local server takes an OS-assigned free port, so two agent
 * lanes can prerender at the same time without touching each other. The browser and the server
 * are closed on every exit path, so a run leaves nothing behind. Never clean up after a run
 * with `pkill -f chrome-headless-shell` or a hardcoded `lsof -tiTCP:4400` — both are
 * machine-wide and kill other lanes' runs (2026-08-26: a lane died at 143 of 582 routes with
 * 439 "Target page, context or browser has been closed"). Use scripts/prerender-run.sh, which
 * scopes every kill to the pids this run reports via --run-state.
 *
 * Concurrency is now SAFE, not free: two full lanes on one machine are 2 × --conc browser
 * contexts competing for CPU, and a route that loses that race snapshots whatever had painted
 * by --wait. Measured 2026-08-26 on this repo: /about came out 245KB and 171KB in two parallel
 * lanes against 260KB solo — same routes, same pass, less late-injected CSS. If THIN rises when
 * you run lanes in parallel, lower --conc per lane or raise --wait; it is not a fault in the
 * routes.
 */
import { chromium } from "playwright";
import http from "node:http";
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, statSync, unlinkSync, copyFileSync } from "node:fs";
import { join, extname, dirname } from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { rewriteCanonical } from "./surface/canonical-url.mjs";
import { loadRouteHeads, rewriteHead } from "./surface/route-title.mjs";

const arg = (k, d) => {
  const i = process.argv.indexOf("--" + k);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : d;
};
const DIST = arg("dist", "dist");
const MIN = Number(arg("min", 400));       // visible chars below which a route is "thin"
const WAIT = Number(arg("wait", 1800));    // ms after load before snapshotting
// LANE ISOLATION (2026-08-26). With no --port this binds an OS-assigned free port, so two
// agent lanes prerendering at once never contend by default. `--port N` still binds exactly N
// and fails loudly if N is taken — it never silently drifts onto someone else's port.
const PORT_ARG = arg("port", null);
const REQUESTED_PORT = PORT_ARG === null ? 0 : Number(PORT_ARG);
// Optional path to record THIS run's node pid / browser pid / bound port. A wrapper reads it
// to clean up this run and nothing else — never `pkill -f chrome-headless-shell`, which kills
// every headless browser on the box regardless of which run launched it.
const RUN_STATE = arg("run-state", null);
let PORT = REQUESTED_PORT;   // the real bound port; filled in after listen() resolves
const CONC = Number(arg("conc", 4));
// Production origin the prerendered canonical/og:url/twitter:url must carry (NOT the
// localhost:PORT staging origin the snapshot runs on). Override with --prod-origin if the
// canonical host ever changes.
const PROD_ORIGIN = arg("prod-origin", "https://councilof.ai");
// Pages that fetch Functions the Vite preview does not serve. Baking their
// "Failed to fetch" / "fetch failed" text is what the bake-guard exists to
// stop; skipping the snapshot leaves the SPA shell, which hydrates on the
// live host. Added 2026-09-09 after #1847 blocked every master deploy.
const CLIENT_ONLY_FUNCTION_ROUTES = new Set([
  // /pay-all reads /.well-known/x402.json, every door's 402 and /api/x402-listing — all Functions.
  "/pay-all",
  "/pay-all/",
  // Routes that still ship the bare SPA shell. Twelve sitemap routes used to be here — /corrections,
  // /pay, /assess, /assessment, /tool-commons, /countdown, /art50, /rlusd, /status, /receipt,
  // /stablewatch, /health-inventory — and a reader without JavaScript, a crawler or an agent got a
  // page that said "This page needs JavaScript" and nothing else (audit 2026-09-28 #11). Their data
  // reads go through the proxy below (/api/* and /signed/* are fetched from DATA_ORIGIN), so they
  // are snapshotted like every other route now; a snapshot that bakes a fetch failure is still
  // refused by snapshotFailure(). Only routes that are not in the sitemap remain client-only, plus:
  // /tool-commons, whose ToolRunner lists tools with a JSON-RPC POST to /mcp. The render proxy
  // forwards only /api/, /signed/ and /.well-known/ reads, as GETs, so that call fails in the
  // render browser and the snapshot is refused as BAKED-FETCH-FAILURE (measured 2026-09-29).
  "/tool-commons",
  "/tool-commons/",
  // 2026-11-02: /tool-commons and /mcp-tools are in-app redirects to /dashboard?tab=tools now
  // (the orphan ToolCommons page folded into the workspace tools pane). They STAY in this skip
  // list: a snapshot would bake the redirect target's dashboard under the wrong URL, and skipping
  // leaves the SPA shell, which hydrates on the live host and lands the visitor on the pane.
  // /corrections is snapshotted again from 2026-09-30 (owner goal, journey A: a reader without
  // JavaScript, a crawler or an agent got an 11 KB shell with no entries). Its ledger read goes
  // through the /api/ proxy like every other route; a snapshot that bakes a fetch failure is still
  // refused by snapshotFailure().
  "/mcp-tools",
  "/pricing",
  "/sovereign-pricing",
  "/proof",
  "/proof/",
]);
// The origin the /api/ and /signed/ PROXY reads from, which is NOT the same question as the
// canonical host above. Until 2026-09-05 one flag answered both, and that coupling is what made
// the outage of that day unfixable from here: every /api/* Function was 404ing in production,
// so every /gspc page baked a fetch error and check-prerender correctly refused the build — but
// the only lever for pointing the proxy somewhere healthy was --prod-origin, and moving it would
// have rewritten the canonical, og:url and twitter:url of every static page to that origin too.
// The remedy filed against that outage ("--prod-origin at a known-good origin") would therefore
// have traded a dead board for sitewide wrong canonicals. Two questions, two flags.
const DATA_ORIGIN = arg("data-origin", PROD_ORIGIN);
const OFFLINE_REVIEW = arg("offline-review", "false") === "true";
if (OFFLINE_REVIEW) validateOfflineOrigin(DATA_ORIGIN);

// Delete any previous report BEFORE doing anything. A tracked prerender-report.json
// survived a crashed run on 2026-08-26 — Playwright's chromium had been updated away, the
// prerender died on launch, and the stale report still claimed "582 ok" against 5 files on
// disk. check-prerender caught it, but only because it cross-checks the filesystem; the
// report alone would have shipped a lie about a build that never ran.
// A run that does not finish must leave NO report, not an old one. Three outcomes, never
// two: a fresh report, or nothing at all.
try { if (existsSync("prerender-report.json")) unlinkSync("prerender-report.json"); } catch {}

if (!existsSync(DIST)) {
  console.error(`no ${DIST}/ — run \`vite build\` first`);
  process.exit(1);
}

// ---------------------------------------------------------------- route discovery
function discover() {
  const explicit = arg("routes", null);
  if (explicit) {
    return readFileSync(explicit, "utf8").split("\n").map(s => s.trim())
      .filter(s => s.startsWith("/"));
  }
  // Routes live as string literals in the bundle. This is a heuristic and it is meant to
  // be — check the printed count against what you expect before shipping the output.
  const assets = join(DIST, "assets");
  let js = "";
  if (existsSync(assets))
    for (const f of readdirSync(assets))
      if (f.endsWith(".js")) js += readFileSync(join(assets, f), "utf8");
  const found = new Set(["/"]);
  for (const m of js.matchAll(/path\s*:\s*["'`](\/[a-zA-Z0-9\/_-]*)["'`]/g)) found.add(m[1]);
  for (const m of js.matchAll(/["'`](\/[a-z0-9][a-z0-9\/-]{2,60})["'`]\s*[,:\)]/g)) {
    const p = m[1];
    if (!/\.(js|css|png|svg|jpg|json|ico|woff2?|txt|xml)$/i.test(p) && !p.startsWith("/assets/"))
      found.add(p);
  }
  // Dynamic and alias paths the homepage / lobby send strangers to. Heuristic
  // discovery never sees /for/:persona or /industries/:slug, so those cold-load
  // 404 against the honest catch-all. Force them into the snapshot queue.
  const MUST = [
    "/gspc", "/scoreboard", "/board", "/board/model", "/console", "/council-os", "/lobby", "/legal",
    "/vs", "/vs/vanta", "/vs/drata", "/vs/credo-ai", "/vs/onetrust",
    "/for/regulator", "/for/enterprise", "/for/finance", "/for/healthcare",
    "/for/startup", "/for/sec-filer",
    // The 15 canonical sector pages (client/src/data/industries.ts). Only four of
    // them were listed here; the other eleven had no snapshot at all, so a crawler
    // cold-loading /industries/media got the SPA shell — which is how "the sector
    // pages are one shared document" became true of the rendered HTML even though
    // the React pages differ.
    "/industries", "/competitors",
    "/industries/insurance", "/industries/government", "/industries/care",
    "/industries/defence", "/industries/critical-infrastructure", "/industries/media",
    "/industries/agent-rails", "/industries/open-source", "/industries/multi-agent-commerce",
    "/industries/security", "/industries/machinery", "/industries/humanoid",
    "/industries/xr", "/industries/legal", "/industries/emotion-ai",
    "/agent-blocking", "/ivo-evidence", "/owasp-asi",
    // Legacy slugs kept so no existing URL 404s — these fall through to the
    // ContentPage dataset, not the sector template.
    "/industries/finance", "/industries/healthcare",
    "/industries/health", "/industries/transport",
    "/industries/transportation", "/industries/retail", "/industries/education",
    "/industries/energy",
    "/library/axes",
    "/verify", "/os", "/assess", "/academy", "/compare", "/layer0",
    "/trust-center", "/network", "/hive", "/methodology", "/honesty",
    "/dashboard", "/login", "/start", "/about", "/insurers",
    "/privacy-policy", "/firewall-charter", "/gspc-verify", "/gspc-arena",
    "/embed", "/white-label",
    "/corrections", "/census",
    // State of the Agent Internet: the stable address + dated editions (2026-09-26).
    "/state", "/state/2026-09",
    // Wash-adjusted x402 activity (2026-09-26): figures render from the signed record.
    "/measurements/x402-activity",
    // Disclosure-lag measurement (owner-approved 2026-09-27): figures render from the signed record.
    "/measurements/disclosure-lag/2026-09-medicare-agent",
    // Second disclosure-lag measurement (owner-approved 2026-09-28): figures render from the signed record.
    "/measurements/disclosure-lag/2026-09-gemini-evaluation",
    // Disclosure completeness of public benchmark artifacts (2026-09-30): figures render from the newest signed set.
    "/measurements/disclosure-completeness",
    // /verify-server — per-server evidence lookup (2026-09-26); the shell carries the doctrine and form.
    "/verify-server",
    // /panel — the embeddable evidence panel (2026-09-30); the shell carries the doctrine and the embed code.
    "/panel",
    // /measurement-capsules — the human page for the capsule index (2026-09-26); the folder holds only data.
    "/measurement-capsules",
    // /research/cross-hardware-reproducibility — the preprint + dataset page (2026-09-27); figures read from the dataset.
    "/research/cross-hardware-reproducibility",
    // /spec/signed-receipts — the signed-receipts/v1 spec (React; its SPEC.md is static beside it) (2026-09-27).
    "/spec/signed-receipts",
    // /interop/a2a-jcs-2026-09-27 — A2A TCK JCS vector results; counts read from the runner records (2026-09-27).
    "/interop/a2a-jcs-2026-09-27",
    // /independence: disclosure page (2026-09-27); its counts must be in the snapshot, not only after JS.
    "/independence",
    // /crosswalks/owasp-asi: the mapping rows must be in the snapshot, not only after JS (2026-09-27).
    "/crosswalks/owasp-asi",
    // /mechanism: the coverage tables must be in the snapshot, not only after JS (2026-09-27).
    "/mechanism",
    // /connect/claude: connector documentation for /mcp/free (2026-09-27); a directory reviewer and an
    // answer engine must read the setup, tool list and prompts without running JS.
    "/connect/claude",
    // /connect: the connector hub (2026-09-30); the doors and commands must be readable without JS.
    "/connect",
    // /agents: how an agent uses GSPC (2026-09-30); the doors, tools and skills must be readable without JS.
    "/agents",
    "/challenge",
    // The alliance claim map: 123 rows rendered from the registry. Without a snapshot a
    // crawler cold-loading it gets the shell, and the map is the one thing worth citing here.
    "/regulator-findings",
    "/arena-scoreboard",
    "/watchdog", "/disclaimers", "/csoai-law",
    "/models", "/models-measured", "/tools", "/plugin", "/api-docs",
    "/workbench", "/instrument", "/system-card", "/feed", "/mcp-fleet",
    "/crosswalk", "/refutation-ledger", "/library",
    "/east-west", "/challenge",
    // Flagship pages that were only SPA-routed (direct HTTP 404 = credibility leak:
    // crawlers + the law's visitors hit a broken page). Force-prerender them.
    "/article-50", "/tour", "/live-ledger", "/gspc-anchors", "/xrpl-attest",
    "/distribution-integrity",
    "/gspc-gap-map",
    // Legal surface (2026-08-23 audit)
    "/legal/licensing", "/legal/privacy", "/legal/terms", "/legal/cookies",
    "/legal/disclaimers", "/legal/dpa", "/legal/founding-council", "/legal/membership",
    "/legal/sla", "/licensing-agreement", "/terms-of-service", "/privacy",
    // /pricing-legacy is a Pages Function 308 (functions/pricing-legacy.ts). Prerendering
    // it yields a 300-char THIN snapshot and fails deploy.yml (2026-08-28). Do not prerender redirects.
    "/council-licensing",
    // Per-axis deep-dive URLs (2026-08-25): the board's axis rows link /gspc/<axis>;
    // production is a static host with an honest 404, so each needs a real snapshot.
    "/gspc/governance", "/gspc/safety", "/gspc/provenance", "/gspc/continuity",
    "/gspc/conformance", "/gspc/openness", "/gspc/machinery-conformity", "/gspc/care",
    "/gspc/cross-reality", "/gspc/detector-interop", "/gspc/art5-safeguard",
    "/gspc/swarm", "/gspc/affect", "/gspc/jail",
    // Financial half of the 22-axis canon (2026-08-25): the 8 financial/domain axes were
    // invisible — /gspc/<financial-axis> 404'd and no board listed them. /financial-axes
    // lists all 8 honestly from /interop/financial-axes.json; each /gspc/<financial-axis>
    // now renders a deep-dive from the same JSON. Static host needs a real snapshot per URL.
    "/financial-axes",
    "/harness",
    "/gspc/provenance-controls", "/gspc/reserve-attestation", "/gspc/regulatory-framework",
    "/gspc/distribution-integrity", "/gspc/custody-disclosure", "/gspc/ai-economy-index",
    "/gspc/human-labour-index", "/gspc/humanoid-labour-index",
    // Axes the live board serves that this list never caught up with (2026-09-28): the axis
    // table on every /gspc/<axis> page links all 23 rows, and these three answered HTTP 404 —
    // effect-binding (slot 23, ADR-002) and the two index slots renamed to their component-fact
    // ids (C-2026-0826-05). The retired ids above stay listed so inbound links keep resolving.
    "/gspc/effect-binding", "/gspc/ai-adoption-components", "/gspc/labour-components",
    // Sitemap-listed routes that fell through to the homepage shell (E2E RETEST #2):
    // both have real pages in App.tsx but were never in the snapshot queue.
    "/badge",
    // Benchmark surfaces (2026-08-23 audit: 404'd live — heuristic discovery misses
    // route-manifest paths). Council OS layer URLs carry ?view= query strings that
    // heuristic discovery never sees; snapshot each so the static host serves them
    // exactly as it does for arena/towns (query-string-named snapshot dirs).
    "/products", "/pricing-free", "/catalog", "/gpai-evidence", "/cra-readiness", "/cobolbridge",
    "/benchmark-quality", "/benchmark-index", "/benchmarks", "/compare", "/leaderboard",
    "/gspc-arena?view=benchmarks",
    "/gspc-arena?view=training",
    "/gspc-arena?view=arena", "/gspc-arena?view=globe", "/gspc-arena?view=towns",
    // Council OS deep links (30 Sep 2026, lane council-os-watch): /dashboard/?tab=<pane> is one URL path
    // with many panes, and the static host serves one /dashboard/index.html for all of them, so a deep
    // link first painted the wrong pane and its largest element waited for three JS waves (LCP 3.5-4.8 s
    // on a throttled phone). Each is snapshotted to _dashboard-tab/<pane>/index.html (see dashboardTabOut)
    // and functions/_middleware.ts serves that snapshot for exactly /dashboard/?tab=<pane>.
    "/dashboard/?tab=route", "/dashboard/?tab=board", "/dashboard/?tab=verify",
    "/dashboard/?tab=connect", "/dashboard/?tab=corrections", "/dashboard/?tab=cards",
    // Dead homepage blog slugs already 308 to /blog/. Do not snapshot them —
    // prerendered HTML shadows the 308 and brand-gate rejects leftover
    // competitor GRC prices on choosing-ai-compliance-vendor.
    // AEO regulatory-explainer seed pages (22) — regulator/procurement citation surface.
    // Absent from heuristic discovery (blog deep links are only reachable via /blog/:slug),
    // so each needs an explicit snapshot or the static host serves an honest-404.
    "/blog/how-to-verify-an-ai-measurement", // restored 2026-10-12 (blog-published.json)
    "/blog/keeping-ai-claims-current", // restored 2026-10-12 (blog-published.json)
    "/blog/gspc-g2-comparison-group-2026-10-14", // restored 2026-10-14 (blog-published.json)
    "/blog/we-attack-ourselves-every-night", // restored 2026-11-02 (blog-published.json)
    "/blog/owasp-asi-ten-of-ten", // restored 2026-11-02 (blog-published.json)
    "/blog/the-leaderboard-illusion-is-real", // restored 2026-11-02 (blog-published.json)
    "/blog/measurement-capsules-checking-a-corrected-source", // published 2026-11-29 (blog-published.json)
    "/blog/ai-insurance-verified-measurement",
    "/blog/ai-audit-best-practices", // listed on /blog but 404 live (Pages serves 404.html for non-prerendered paths); brand-gate-checked
    "/blog/ai-risk-register",
    "/blog/algorithmic-accountability",
    "/blog/casa-certification-launch",
    "/blog/casa-certification-levels",
    "/blog/cmmc-for-ai",
    "/blog/eu-ai-act-compliance",
    "/blog/global-ai-governance-harmonization",
    "/blog/proof-of-ai",
    "/blog/red-teaming-adversarial-testing",
    "/blog/rd-tax-credits-uk-ai-startups",
    "/blog/sovereign-governance-layer",
    "/blog/why-we-publish-our-refutations",
    "/blog/eu-ai-act-article-50-plain-english",
    "/blog/eunomia-first-fine-watch",
    "/blog/ai-procurement-insurance-measured-risk",
    "/blog/bsi-art1-ai-testing-framework",
    "/blog/council-of-europe-ai-framework-convention",
    "/blog/colorado-chatbot-rulemaking-timeline",
    "/blog/colorado-ai-act-chatbot-disclosure-timeline",
    "/blog/council-city-municipal-ai-procurement",
    "/blog/council-signal-how-governance-measurement-works",
    "/blog/eu-ai-act-article-5-prohibited-practices",
    "/blog/eu-ai-act-article-50-machine-readable-marking",
    "/blog/eu-ai-act-high-risk-provider-obligations",
    "/blog/fedramp-oscal-september-30-mandate",
    "/blog/fedramp-oscal-ai-procurement",
    "/blog/iso-42001-audit-readiness",
    "/blog/iso-42001-vs-etsi-en-304-223",
    "/blog/what-is-monitored-containment",
    "/blog/monitored-containment-vs-provable-isolation",
    "/blog/nist-ai-600-1-profile-mapping",
    "/blog/scitt-ai-supply-chain-transparency",
    "/blog/third-party-ai-audit-standards-ss584-isae3000",
    "/blog/uk-cyber-security-resilience-bill-ai-supply-chain",
    "/blog/verified-measurement-credential-how-to-verify",
    "/blog/governance-benchmarking-is-broken-signed-fix",
    "/evidence-rail",
    "/datasets",
    // The Regulator Atlas under BOTH its routes. /regulators is discovered only
    // because App.tsx happens to spell it in a title map; /regulator-atlas — the
    // path the atlas is linked and referred to by — is written as a JSX
    // `path="/regulator-atlas"` attribute, which heuristic discovery does not
    // match, so it had no snapshot at all and cold-loaded as a 404.
    "/regulators", "/regulator-atlas",
    // G2.6: exact /frameworks index (frontier framework presence register). The
    // /frameworks/:slug catch-all serves ContentReviewNotice; without an explicit
    // snapshot the index cold-loads as the SPA shell on the static host.
    "/frameworks",
      "/wrappers",
      "/quickstart",
      // /reach — the full funnel. Reached from the footer of every route, so a cold load
      // must not land on the SPA shell.
      "/reach",
      "/evaluator-access",
      // /claim-maintenance — the category page. The specification and the register it links are
      // static files, but this route is React and must be snapshotted or a crawler cold-loading
      // the name of the category gets the SPA shell.
      "/claim-maintenance",
      // /games/ruler — THE RULER. React-only; snapshot it so a cold load reads the page and its
      // standing "nothing is sent" notice rather than the SPA shell.
      "/games/ruler",
      // /gspc-console — the GSPC console left public/gspc-console.html for the site shell
      // (27 Sep 2026). Snapshot it so a cold load reads the tables, not the SPA shell.
      "/gspc-console",
  ];
  for (const p of MUST) found.add(p);

  // ── /hive/:slug — every Framework Hive page, derived from the Hive data ──────
  // The Regulator Atlas links here for each regime it covers. Until 2026-08-26
  // these deep links were snapshotted only BY ACCIDENT: heuristic discovery found
  // the handful that happen to appear as string literals in Ecosystem.tsx, and any
  // Hive page not listed there had no snapshot, so the static host served an honest
  // 404 on a link the Atlas was actively rendering. Derive the list from the data
  // instead of relying on which paths another page happens to spell out.
  //
  // Read as slugs off the source rather than typed here, so a Hive entry added
  // later is snapshotted without anyone remembering to edit this file.
  try {
    const hiveSrc = readFileSync("client/src/data/hive-frameworks.ts", "utf8");
    const slugs = [...hiveSrc.matchAll(/^\s*slug: "([a-z0-9-]+)"/gm)].map((m) => m[1]);
    if (slugs.length === 0) throw new Error("no slugs parsed from hive-frameworks.ts");
    for (const s of slugs) found.add(`/hive/${s}`);
    console.log(`hive: queued ${slugs.length} /hive/:slug deep links from hive-frameworks.ts`);
  } catch (e) {
    // Loud, not silent: a parse failure here means Hive deep links ship as 404s.
    console.error(`hive: could not derive /hive/:slug routes — ${e.message}`);
    process.exitCode = 1;
  }
  // ── /answers/:slug — every AEO answer page, derived from answers.json ─────────
  // App.tsx routes /answers/:slug to AnswerPage (deep answer from answers.json) and
  // /answers to its index. Heuristic discovery never sees the :slug values, so each
  // answer cold-loaded as an honest-404 on the static host. Derive the slugs from
  // the data — as /hive does — so an answer added later is snapshotted without anyone
  // remembering to edit this file.
  found.add("/answers");
  try {
    const answers = JSON.parse(readFileSync("client/src/data/answers.json", "utf8"));
    const slugs = (Array.isArray(answers) ? answers : [])
      .map((a) => a && a.slug)
      .filter((s) => typeof s === "string" && s);
    if (slugs.length === 0) throw new Error("no slugs parsed from answers.json");
    for (const s of slugs) found.add(`/answers/${s}`);
    console.log(`answers: queued ${slugs.length} /answers/:slug deep links from answers.json`);
  } catch (e) {
    // Loud, not silent: a parse failure here means answer deep links ship as 404s.
    console.error(`answers: could not derive /answers/:slug routes — ${e.message}`);
    process.exitCode = 1;
  }
  // ── /notes/:slug — every evidence note page, derived from evidence-notes.json ──
  // One canonical, citable page per note. Same pattern as /answers: the queue is read from the
  // data file the pages render, so a note added later is snapshotted without editing this file.
  found.add("/notes");
  try {
    const notesDoc = JSON.parse(readFileSync("client/src/data/evidence-notes.json", "utf8"));
    const ids = (Array.isArray(notesDoc?.notes) ? notesDoc.notes : [])
      .map((n) => n && n.id)
      .filter((s) => typeof s === "string" && /^[a-z0-9-]+$/.test(s));
    if (ids.length === 0) throw new Error("no ids parsed from evidence-notes.json");
    for (const s of ids) found.add(`/notes/${s}`);
    console.log(`notes: queued ${ids.length} /notes/:slug pages from evidence-notes.json`);
  } catch (e) {
    // Loud, not silent: a parse failure here means note pages ship as 404s.
    console.error(`notes: could not derive /notes/:slug routes — ${e.message}`);
    process.exitCode = 1;
  }
  // ── /mcps/:slug — every MCP catalogue detail page, derived from mcpRegistry.json ──
  // /mcps/ (MCPRegistry) and /frameworks/:slug link every server to /mcps/<slug>, and App.tsx
  // routes that to MCPDetail, but nothing queued the :slug values, so all 292 links cold-loaded
  // as 404s on the static host (public-surface audit PS-09, 25 Nov 2026). Same pattern as
  // /answers and /notes: read the slugs from the data file the pages render.
  try {
    const mcpRegistry = JSON.parse(readFileSync("client/src/data/mcpRegistry.json", "utf8"));
    const slugs = (Array.isArray(mcpRegistry?.servers) ? mcpRegistry.servers : [])
      .map((s) => s && s.slug)
      .filter((s) => typeof s === "string" && /^[a-z0-9-]+$/.test(s));
    if (slugs.length === 0) throw new Error("no slugs parsed from mcpRegistry.json");
    for (const s of slugs) found.add(`/mcps/${s}`);
    console.log(`mcps: queued ${slugs.length} /mcps/:slug pages from mcpRegistry.json`);
  } catch (e) {
    // Loud, not silent: a parse failure here means the catalogue's detail links ship as 404s.
    console.error(`mcps: could not derive /mcps/:slug routes — ${e.message}`);
    process.exitCode = 1;
  }
  // /api/* are data endpoints served by Pages Functions — snapshotting them writes an
  // index.html that can shadow the JSON on the static host, and (2026-08-25) bakes live
  // data (incl. corrections-ledger text) into pages the brand gate then rejects.
  const DEAD_BLOG = new Set([
    "/blog/layer-0-agent-economy-trust",
    "/blog/eu-ai-act-article-50-countdown",
    "/blog/choosing-ai-compliance-vendor",
    "/blog/dora-compliance-uk-financial-services",
    "/blog/ai-governance-vs-compliance",
    "/blog/nis2-compliance-critical-infrastructure",
  ]);
  // Retired internal-codename URLs are owned by 308 function stubs — never prerender an
  // HTML page for them, or the codename becomes a served public page (brand-gate fails).
  const RETIRED_CODENAME = /^\/(sov3|sovos|ceasai|about-ceasai)\b/i;
  const routes = [...found].filter(p => !p.includes(":") && !p.includes("*") && !p.startsWith("/api/") && !DEAD_BLOG.has(p) && !RETIRED_CODENAME.test(p));
  // Library IA: /library/:sector is a dynamic route (filtered above), but the 8 concrete
  // sectors are prime AEO citation surface and the sitemap lists them — prerender each
  // so the static host serves them (2026-08-23 JEEVES: they were 404 on the static host
  // because only the :param pattern was discovered, never its values).
  for (const s of ["regulation", "regions", "academy", "tech", "axes", "governance", "product", "company"]) {
    routes.push(`/library/${s}`);
  }
  return [...new Set(routes)].sort();
}

// --- Two guards the snapshot queue was missing (nav-integrity audit, 2026-08-26) ---
//
// (1) HAND-AUTHORED STATIC PAGES. /arena is not a wouter route — it is an 8 KB static
//     page in public/arena/index.html. Heuristic discovery finds the string "/arena" in
//     the bundle, the SPA renders its honest-404 for it, and the snapshot (3.8k visible
//     chars, comfortably over --min) was written straight over the real page. The gate
//     could not see it: the 404 page is not thin. Never write into a path public/ already
//     owns.
// (2) PATHS _redirects SENDS SOMEWHERE ELSE. /gspc and /verify are 308s in _redirects
//     AND entries in MUST — a snapshot at those paths is a static file competing with a
//     redirect for the same URL. The file has no business existing.
const PUBLIC_DIR = join(DIST, "..", "..", "public");
function publicOwns(route) {
  const rel = route.replace(/^\//, "").split("?")[0];
  if (!rel) return false;
  return existsSync(join(PUBLIC_DIR, rel, "index.html")) || existsSync(join(PUBLIC_DIR, rel + ".html"));
}
// Only a rule that lands the visitor on a DIFFERENT page disqualifies a snapshot.
// The 36 "/pricing -> /pricing/" canonicalisers are the opposite: the 308 exists
// precisely so the bare path reaches the snapshot, which lives at /pricing/index.html.
const REDIRECTED_ELSEWHERE = new Set([
  // Pages Function 308s are not in public/_redirects, so heuristic discovery still
  // queues them. Snapshotting /pricing-legacy yields 300ch THIN and fails deploy.yml.
  "/pricing-legacy",
  "/.well-known/x402",
]);
try {
  const rf = join(PUBLIC_DIR, "_redirects");
  const norm = (x) => (x.split("?")[0].replace(/\/$/, "") || "/");
  for (const raw of readFileSync(rf, "utf8").split("\n")) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    const [from, to, code] = line.split(/\s+/);
    if (!from || !to || !from.startsWith("/") || from.includes("*")) continue;
    if (!(Number(code) >= 300 && Number(code) < 400)) continue;
    if (norm(from) === norm(to)) continue;          // trailing-slash canonicaliser: keep
    REDIRECTED_ELSEWHERE.add(norm(from));
  }
} catch {}

// Pages Function 308s are not in _redirects. Discover still finds the path in the
// route-manifest; prerendering it writes a 300-char THIN snapshot and fails deploy.
// #888 only removed the MUST entry — the route still arrived via discovery.
const FUNCTION_308 = new Set(["/pricing-legacy", "/.well-known/x402"]);
const normRoute = (r) => r.split("?")[0].replace(/\/$/, "") || "/";
/** /dashboard/?tab=<pane> -> _dashboard-tab/<pane>/index.html (served by functions/_middleware.ts); else null. */
export function dashboardTabOut(route) {
  const m = /^\/dashboard\/?\?tab=([a-z0-9-]{2,40})$/.exec(route);
  return m ? `_dashboard-tab/${m[1]}/index.html` : null;
}

const discovered = discover();
const skippedStatic = discovered.filter(publicOwns);
const skippedRedirect = discovered.filter((r) => !publicOwns(r) && REDIRECTED_ELSEWHERE.has(normRoute(r)));
const skippedFn308 = discovered.filter((r) => !publicOwns(r) && FUNCTION_308.has(normRoute(r)));
const routes = discovered.filter(
  (r) => !skippedStatic.includes(r) && !skippedRedirect.includes(r) && !skippedFn308.includes(r),
);
// Routes written as dir/index.html: an alias canonical naming one without its slash 308s, so the
// rewrite names the served URL (scripts/surface/canonical-url.mjs). public/-owned files are excluded.
const SERVED_ROUTES = new Set(routes.map(normRoute));
// Per-route <title> + meta description for client-only shells, read from client/src/data/seo-head.json —
// the same map the app applies at runtime (scripts/surface/route-title.mjs, client/src/lib/seoHead.ts).
const ROUTE_HEAD_MAP = loadRouteHeads();
if (skippedStatic.length)
  console.log(`prerender: ${skippedStatic.length} route(s) skipped — public/ already owns the file: ${skippedStatic.join(", ")}`);
if (skippedRedirect.length)
  console.log(`prerender: ${skippedRedirect.length} route(s) skipped — _redirects sends them elsewhere: ${skippedRedirect.join(", ")}`);
if (skippedFn308.length)
  console.log(`prerender: ${skippedFn308.length} route(s) skipped — Pages Function 308: ${skippedFn308.join(", ")}`);
console.log(`${routes.length} routes to prerender from ${DIST}/\n`);

// ---------------------------------------------------------------- static server
const MIME = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png",
  ".jpg": "image/jpeg", ".ico": "image/x-icon", ".woff2": "font/woff2", ".txt": "text/plain" };

/** Keep the Vite asset graph from the pristine shell.
 *  page.content() after a dashboard paint can carry modulepreload tags for the
 *  route's lazy graph (good) but a tip/partial republish that leaves an older
 *  /dashboard/index.html beside a newer index.html is how LobbyPlay mapDeps
 *  404 while DashboardLayout still 200. Re-stamp every build's script +
 *  modulepreload hrefs from `shell` so a route snapshot cannot pin a foreign
 *  index.r2-* / DashboardLayout.r2-* pair. Body markup stays captured. */
function restampShellAssetTags(capturedHtml, shellHtml) {
  const shellTags = [];
  const tagRe = /<script\b[^>]*\btype=["']module["'][^>]*>\s*<\/script>|<script\b[^>]*\bsrc=["']\/assets\/[^"']+["'][^>]*>\s*<\/script>|<link\b[^>]*\brel=["']modulepreload["'][^>]*>/gi;
  const shellHead = shellHtml.match(/<head\b[^>]*>([\s\S]*?)<\/head>/i)?.[1] ?? shellHtml;
  let m;
  while ((m = tagRe.exec(shellHead))) shellTags.push(m[0]);
  if (!shellTags.length) return capturedHtml;

  let html = capturedHtml;
  html = html.replace(/<script\b[^>]*\bsrc=["']\/assets\/[^"']+["'][^>]*>\s*<\/script>/gi, "");
  html = html.replace(/<script\b[^>]*\btype=["']module["'][^>]*>\s*<\/script>/gi, "");
  html = html.replace(/<link\b[^>]*\brel=["']modulepreload["'][^>]*>\s*/gi, "");

  if (/<\/head>/i.test(html)) {
    html = html.replace(/<\/head>/i, `${shellTags.join("\n")}\n</head>`);
  }
  return html;
}

const shell = readFileSync(join(DIST, "index.html"), "utf8");
// Freeze one validated full-board response for every headline in this renderer run.
//
// THE BOARD OF THIS COMMIT, NOT OF WHICHEVER DEPLOY IS LIVE (28 Sep 2026). This used to freeze
// DATA_ORIGIN's /api/gspc — the board of the deployment serving production at that moment, which
// is the previous deploy at best and, on 28 Sep, one pushed from outside this pipeline (f8747b3e,
// source ee8ff86, on neither the mirror nor GitHub). Deploy 44340409 therefore baked "2 tied,
// 12 untested" into its pages while its own /api/gspc said 8 TIE · 6 UNTESTED, and the next deploy
// baked 8 again. Now the commit's own functions/api/gspc.ts is run offline and is the authority;
// the live bytes are served only when they are the same board (then they carry a real signature),
// otherwise the commit's bytes are served unsigned. A failure to compute the commit's board fails
// the run: there is no remembered board to fall back to.
const BOARD_REFERENCE = 'prerender-board-reference.json';
const REPO_ROOT = fileURLToPath(new URL('..', import.meta.url));
const commitGspc = await commitBoard(REPO_ROOT).catch((e) => { console.error(`prerender: this commit's /api/gspc could not be computed — ${e?.message || e}`); process.exit(1); });
if (commitGspc.status !== 200) { console.error(`prerender: this commit's /api/gspc answered HTTP ${commitGspc.status}`); process.exit(1); }
const board = await resolveBoardReference(DIST,new URL('/api/gspc',DATA_ORIGIN).href,BOARD_REFERENCE,{commitRaw:commitGspc.raw});
const frozenBoard = board.raw;
const boardFromCommit = board.served_from !== 'LIVE_ORIGIN_SAME_BOARD_AS_COMMIT';
console.log(`board: served ${board.served_from} (live origin: ${board.live_relation})`);

// Every non-2xx or unreachable response the data proxy saw, so a failed run can name its cause
// instead of leaving 19 identical BAKED-FETCH-FAILURE lines and no explanation.
const dataMiss = [];
const srv = http.createServer((q, r) => {
  if (!['GET','HEAD'].includes(q.method)) { r.writeHead(405); r.end('Prerender is read-only'); return; }
  let parsed;
  try { parsed=parseRenderRequest(q.url,DATA_ORIGIN); } catch { r.writeHead(400); r.end('Invalid render path'); return; }
  const p = parsed.pathname;
  if(p==='/api/gspc'&&!new URL(q.url,'http://render.invalid').search) {
    r.writeHead(200,{'content-type':'application/json','cache-control':'no-store'});r.end(q.method==='HEAD'?undefined:frozenBoard);return;
  }
  // ?axis= views: when the live origin serves a different board, answer them from this commit too.
  if(p==='/api/gspc'&&boardFromCommit) {
    commitBoard(REPO_ROOT,new URL(q.url,'http://render.invalid').search).then(({status,contentType,raw})=>{
      r.writeHead(status,{'content-type':contentType,'cache-control':'no-store'});r.end(q.method==='HEAD'?undefined:raw);
    }).catch(()=>{r.writeHead(502);r.end();});
    return;
  }
  // /api/fabric reads /api/gspc. When the live origin serves a different board, build it from this
  // commit against the frozen board, or the old deployment's count is baked in (deploy 38857703670).
  if(p==='/api/fabric'&&boardFromCommit) {
    commitFabric(REPO_ROOT,DATA_ORIGIN,frozenBoard).then(({status,contentType,raw})=>{
      r.writeHead(status,{'content-type':contentType,'cache-control':'no-store'});r.end(q.method==='HEAD'?undefined:raw);
    }).catch(e=>{dataMiss.push(`commit /api/fabric (${e?.message||e})`);r.writeHead(502);r.end();});
    return;
  }
  const f = join(DIST, p);
  try {
    if (existsSync(f) && statSync(f).isFile()) {
      r.writeHead(200, { "content-type": MIME[extname(f)] || "application/octet-stream" });
      r.end(readFileSync(f));
      return;
    }
  } catch {}
  // Data surfaces are served by Pages Functions in production, not by files in dist/ —
  // locally they'd fall through to the HTML catch-all, and any route that fetches them
  // at load would snapshot with "fetch failed" baked into its static HTML (the
  // 2026-08-25 /gspc-scoreboard defect). Proxy them to production so snapshots capture
  // the real board state.
  if (parsed.dataPath) {
    fetch(parsed.target, {signal: AbortSignal.timeout(12000)}).then(async res => {
      const body = Buffer.from(await res.arrayBuffer());
      if (!res.ok) dataMiss.push(`${res.status} ${p}`);
      r.writeHead(res.status, { "content-type": res.headers.get("content-type") || "application/json" });
      r.end(body);
    }).catch(err => {
      // A silent 502 here is how the 2026-09-05 deadlock hid: the pages failed, the build
      // refused them, and nothing anywhere named the data origin as the cause. Say it.
      dataMiss.push(`unreachable ${p} (${err?.message || "fetch failed"})`);
      r.writeHead(502); r.end();
    });
    return;
  }
  // the same catch-all the host uses, so the snapshot sees what production serves
  r.writeHead(200, { "content-type": "text/html" });
  r.end(shell);
});

// Bind before anything else starts, and learn the port actually assigned — every URL below
// (and the canonical rewrite) must use it, not the requested one.
await new Promise((resolve, reject) => {
  const onErr = e => {
    if (e.code === "EADDRINUSE")
      reject(new Error(`port ${REQUESTED_PORT} is already in use. Another lane is on it — ` +
        `omit --port to take a free one automatically, or pass a different --port.`));
    else reject(e);
  };
  srv.once("error", onErr);
  srv.listen(REQUESTED_PORT, "127.0.0.1", () => { srv.off("error", onErr); resolve(); });
}).catch(e => { console.error(e.message); process.exit(1); });
PORT = srv.address().port;

// The pid of the browser THIS run launched. Playwright's JS driver spawns it as a direct
// child of this node process, so it can be read straight off our own children — scoped by
// ppid, which is the exact opposite of `pkill -f chrome-headless-shell` matching every lane's
// browser at once. Used only to report the pid; the run closes its own browser regardless.
function findBrowserPid() {
  try {
    for (const line of execFileSync("ps", ["-eo", "pid=,ppid=,comm="], { encoding: "utf8" }).split("\n")) {
      const m = line.trim().match(/^(\d+)\s+(\d+)\s+(.*)$/);
      if (!m || m[2] !== String(process.pid)) continue;
      if (/chrome|chromium|headless|firefox|webkit/i.test(m[3])) return Number(m[1]);
    }
  } catch {}
  return null;
}

// ---------------------------------------------------------------- lifecycle
// Nothing this run starts may outlive it. The browser and the HTTP server close on EVERY exit
// path — clean finish, thrown error, or signal — so a run never leaves an orphan that some
// other lane has to kill. This is what makes concurrent lanes safe: no run ever reaches for a
// machine-wide `pkill`, because there is nothing machine-wide left to kill.
let browser = null;
let closed = false;
async function shutdown() {
  if (closed) return;
  closed = true;
  try { if (browser) await browser.close(); } catch {}
  try { srv.close(); } catch {}
  if (RUN_STATE) { try { unlinkSync(RUN_STATE); } catch {} }
}
for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) {
  process.once(sig, () => { shutdown().finally(() => process.exit(130)); });
}
process.on("exit", () => { try { srv.close(); } catch {} });

// ---------------------------------------------------------------- render
const results = [];
const queue = routes.slice();

// SURVIVING A FOREIGN KILL. Closing our own browser cleanly stops us harming other lanes, but
// it cannot stop another lane's `pkill -f chrome-headless-shell` from killing OURS — and that
// is not hypothetical: it happened again mid-verification on 2026-08-26, killing two runs at
// route 406 of 581. A run that just records 175 "browser has been closed" errors is worse than
// it looks: every errored route keeps whatever HTML was in dist/ from the LAST build, so a
// stale page ships and the report calls it an error rather than a snapshot. So: when the
// browser disappears underneath us, relaunch it, put the route back in the queue and carry on.
// Loud, bounded, and it never invents a snapshot.
const MAX_RELAUNCH = Number(arg("max-relaunch", 3));
const RETRIES_PER_ROUTE = 2;
const retried = new Map();
let browserGen = 0;
let relaunches = 0;
let relaunching = null;
const browserGone = e =>
  /Target (?:page, context or browser|closed)|browser has been closed|Browser closed|has been closed/i
    .test(e?.message || "");
const routeNavigationRace = e =>
  /Execution context was destroyed|Cannot find context with specified id|frame was detached/i
    .test(e?.message || "");

async function relaunchBrowser(seenGen) {
  if (browserGen !== seenGen) return;        // another worker already replaced it
  if (relaunching) { await relaunching; return; }
  if (relaunches >= MAX_RELAUNCH)
    throw new Error(`browser died ${relaunches}× from outside this run — giving up`);
  relaunching = (async () => {
    relaunches++;
    try { await browser.close(); } catch {}
    browser = await chromium.launch();
    browserGen++;
    const pid = findBrowserPid();
    console.log(`\n!!  browser was closed from OUTSIDE this run (someone's machine-wide kill). ` +
                `Relaunched ${relaunches}/${MAX_RELAUNCH}, new browser pid ${pid ?? "unknown"}. ` +
                `Affected routes are requeued, not failed.\n`);
    if (RUN_STATE)
      writeFileSync(RUN_STATE,
        JSON.stringify({ pid: process.pid, browserPid: pid, port: PORT, dist: DIST }, null, 1));
  })();
  try { await relaunching; } finally { relaunching = null; }
}

async function worker(id) {
  let gen = browserGen;
  const errs = [];
  const openPage = async () => {
    gen = browserGen;
    const pg = await browser.newPage({ viewport: { width: 1280, height: 900 }, serviceWorkers: 'block' });
    // Keep first-load controls inert in saved HTML; on the served site this init
    // script is absent and hydration enables them once handlers are attached.
    await pg.addInitScript(() => { window.__CSOAI_PRERENDER__ = true; });
    if (OFFLINE_REVIEW) await pg.route('**/*', route => allowOfflineRequest(route.request().url(),route.request().method(),`http://localhost:${PORT}`) ? route.continue() : route.abort());
    pg.on("pageerror", e => errs.push(e.message.slice(0, 100)));
    return pg;
  };
  const readSnapshotInfo = (pg) => pg.evaluate(() => {
    const root = document.getElementById("root");
    return { text: (document.body.innerText || "").replace(/\s+/g, " ").trim(),
             rootEmpty: !root || root.children.length === 0,
             title: document.title,
             desc: document.querySelector('meta[name="description"]')?.content || "" };
  });
  let page = await openPage();
  while (queue.length) {
    const route = queue.shift();
    errs.splice(0); // A failure belongs to this route, not the next one.
    const rec = { route, chars: 0, ok: false };
    // These pages call Pages Functions (/api/assess, /api/lead, MCP /tools, x402)
    // that do not exist on the Vite preview used for prerender. The snapshot then
    // contains "Failed to fetch" / "fetch failed" and the bake-guard correctly
    // refuses to ship it — which blocked production after #1847 (7 routes, 2026-09-09).
    // They remain real client routes via the SPA shell; crawlers hydrate.
    if (CLIENT_ONLY_FUNCTION_ROUTES.has(route)) {
      rec.clientOnly = true;
      // Skip the Chromium snapshot (Functions are absent on Vite preview) but
      // still write the SPA shell so Pages has a file. Without this, skipped
      // routes 404 in production (/receipt /countdown after #1874).
      const dest = route === "/" || route === ""
        ? join(DIST, "index.html")
        : join(DIST, route.replace(/^\//, "").replace(/\/$/, ""), "index.html");
      if (dest !== join(DIST, "index.html")) {
        mkdirSync(dirname(dest), { recursive: true });
        // Write the PRISTINE shell read at startup (`shell`, before any snapshot), never
        // dist/index.html as it is now: "/" is snapshotted first, so copying it gave every
        // client-only route the rendered homepage body (content-promise gate, 2026-09-15:
        // /status/index.html carried data-testid="home-verify"). The shell still carries the
        // homepage canonical, <title> AND description; name this route's served URL and its own
        // title + description instead (crawlers never run the JS that sets them).
        const shellHtml = rewriteCanonical(shell, route, PROD_ORIGIN, SERVED_ROUTES);
        writeFileSync(dest, rewriteHead(shellHtml, ROUTE_HEAD_MAP.get(normRoute(route))), "utf8");
      }
      // Record what the shell now carries. Until 2026-09-16 client-only records had no `title`
      // and no `hasDesc`, so the end-of-run report counted them as "14× undefined" in the
      // duplicate-title table and "14 routes have no meta description" — a reporting artifact
      // that read as 14 broken pages.
      const shellHead = ROUTE_HEAD_MAP.get(normRoute(route));
      rec.title = shellHead?.title ?? (shell.match(/<title>([\s\S]*?)<\/title>/i)?.[1] ?? "");
      rec.hasDesc = !!(shellHead?.description || /<meta[^>]*name=["']description["']/i.test(shell));
      rec.ok = true;
      results.push(rec);
      console.log(`SKIP ${String(0).padStart(6)}ch  ${route}  client-only (SPA shell written)`);
      continue;
    }
    try {
      // `networkidle` is the right wait for most routes but the wrong bar for a few heavy
      // ones: /world mounts a 3D globe with ~9 large assets and intermittently needs more
      // than 30s to go quiet, so it failed on some builds and passed on others. Excluding it
      // would hide a real page from crawlers to keep the gate green — the wrong trade. So:
      // retry once on timeout with a longer budget and the weaker `load` bar, which is enough
      // for a snapshot. Only a route that fails BOTH attempts is a genuine failure.
      try {
        await page.goto(`http://localhost:${PORT}${route}`, { waitUntil: "networkidle", timeout: 30000 });
      } catch (e) {
        if (!/Timeout/i.test(String(e && e.message))) throw e;
        rec.slow = true;
        await page.goto(`http://localhost:${PORT}${route}`, { waitUntil: "load", timeout: 90000 });
      }
      await page.waitForTimeout(rec.slow ? WAIT * 3 : WAIT);
      let info = await readSnapshotInfo(page);

      // Four workers share one browser during the 595-route sweep. Under load, React can
      // occasionally paint just after the fixed 900 ms wait: /heatmap and
      // /watchdog-heatmap each produced a zero-character, empty-root snapshot once, then
      // passed unchanged on the next full run. Re-running the entire deployment hides the
      // race and wastes ten minutes. If the first read is thin, wait for the actual release
      // invariant (a non-empty root with enough visible text) and read once more. A route
      // that never reaches the invariant still remains THIN and still blocks deployment.
      if (info.rootEmpty || info.text.length < MIN) {
        rec.paintRetry = true;
        try {
          await page.waitForFunction((min) => {
            const root = document.getElementById("root");
            const text = (document.body.innerText || "").replace(/\s+/g, " ").trim();
            return !!root && root.children.length > 0 && text.length >= min;
          }, MIN, { timeout: Math.max(5000, WAIT * 5), polling: 100 });
        } catch {
          // The report below owns the verdict. Re-read the page and preserve THIN if the
          // condition did not settle; timeout is not converted into a pass.
        }
        info = await readSnapshotInfo(page);
      }
      rec.chars = info.text.length;
      rec.title = info.title;
      rec.hasDesc = !!info.desc;
      rec.rootEmpty = info.rootEmpty;

      // The snapshot keeps <script> tags so the app still hydrates on top of it. Only the
      // rendered markup is added — nothing is removed.
      // Canonical fix: the per-route self-canonical script in index.html sets canonical/og:url/
      // twitter:url to `location.origin` — which, DURING PRERENDER, is http://localhost:<PORT>.
      // Left unrewritten it bakes the staging origin into every static page (the sitewide
      // localhost canonical the 2026-08-14 audit flagged). Rewrite it to the prod origin in the
      // captured markup before it is written to dist. PORT is the port actually bound, which is
      // OS-assigned unless --port was passed — brand-gate's infra_leak rule matches any
      // localhost:<port>, not just 4400, so a missed rewrite still fails the build.
      // Then name the URL the edge actually serves (dir/index.html, bare path 308s to "<route>/").
      const html = rewriteCanonical(restampShellAssetTags((await page.content())
        .split(`http://localhost:${PORT}`).join(PROD_ORIGIN), shell), route, PROD_ORIGIN, SERVED_ROUTES);
      // A snapshot that captured a data-fetch failure must be UNABLE to ship: it would
      // bake the error into the crawler-visible page (2026-08-25: /gspc-scoreboard went
      // live reading "Board fetch failed"). Refuse to write it, count it as an error.
      const rejected = snapshotFailure(info.text, errs);
      if (rejected) {
        rec.err = rejected;
        rec.errs = errs.splice(0);
        results.push(rec);
        console.log(`ERR  ${String(rec.chars).padStart(6)}ch  ${rec.route}  ${rec.err}`);
        continue;
      }
      // A snapshot of the honest-404 catch-all is worse than no snapshot: the route has
      // no page, and writing one turns a soft in-app 404 into a hard, crawler-visible
      // 200 that SAYS "Page Not Found" — and, at /arena, silently replaced a real page.
      // The 404 body is ~3.8k visible chars, so --min can never catch it. Refuse it.
      if (/Page Not Found/i.test(info.text) && /\b404\b/.test(info.text) && route !== "/404") {
        // NOT an error — a refusal. Heuristic discovery scrapes every "/x"-shaped string
        // in the bundle, so paths with no route reach the queue; writing their snapshot
        // turns a soft in-app 404 into a hard static page that answers 200 and says
        // "Page Not Found" (and at /arena it silently replaced a real page). The 404 body
        // is ~3.8k visible chars, so --min can never catch it. Skip and list it instead.
        rec.skipped404 = true;
        results.push(rec);
        console.log(`SKIP ${String(rec.chars).padStart(6)}ch  ${rec.route}  no route — honest-404, nothing written`);
        continue;
      }
      const tabSnap = dashboardTabOut(route);
      const out = route === "/" ? join(DIST, "index.html")
                                : tabSnap ? join(DIST, tabSnap)
                                : join(DIST, route.replace(/^\//, ""), "index.html");
      mkdirSync(dirname(out), { recursive: true });
      writeFileSync(out, html, "utf8");
      rec.ok = rec.chars >= MIN && !rec.rootEmpty;
      rec.bytes = html.length;
      rec.errs = errs.splice(0).slice(0, 1);
    } catch (e) {
      // A client-side redirect or late navigation can replace the execution context
      // between the paint check and page.content(). That is a transient page-level race,
      // not a failed route and not a dead browser. Retry the route in a fresh page, but
      // keep the retry bounded so a real redirect loop still blocks the build.
      const n = retried.get(route) || 0;
      if (routeNavigationRace(e) && n < RETRIES_PER_ROUTE) {
        retried.set(route, n + 1);
        queue.push(route);
        try { await page.close(); } catch {}
        page = await openPage();
        continue;
      }
      // The browser vanished under us. That is not this route's fault — requeue it.
      if (browserGone(e) && n < RETRIES_PER_ROUTE) {
        retried.set(route, n + 1);
        queue.push(route);
        try {
          await relaunchBrowser(gen);
          try { await page.close(); } catch {}
          page = await openPage();
        } catch (fatal) {
          rec.err = fatal.message.slice(0, 80);
          results.push(rec);
          console.log(`ERR  ${String(rec.chars).padStart(6)}ch  ${rec.route}  ${rec.err}`);
          return;
        }
        continue;
      }
      rec.err = e.message.slice(0, 80);
    }
    results.push(rec);
    const mark = rec.err ? "ERR  " : rec.skipped404 ? "SKIP " : rec.ok ? "ok   " : "THIN ";
    console.log(`${mark}${String(rec.chars).padStart(6)}ch  ${rec.route}` +
                (rec.err ? `  ${rec.err}` : "") +
                (rec.rootEmpty ? "  ROOT STILL EMPTY" : "") +
                (rec.errs?.length ? `  js: ${rec.errs[0]}` : ""));
  }
  try { await page.close(); } catch {}
}
try {
  browser = await chromium.launch();
  const browserPid = findBrowserPid();
  // Printed so a supervising wrapper can scope any kill to THIS run's own processes.
  console.log(`run: node pid ${process.pid} · browser pid ${browserPid ?? "unknown"} · ` +
              `server http://localhost:${PORT}\n`);
  if (RUN_STATE)
    writeFileSync(RUN_STATE,
      JSON.stringify({ pid: process.pid, browserPid, port: PORT, dist: DIST }, null, 1));
  await Promise.all(Array.from({ length: CONC }, (_, i) => worker(i)));
} finally {
  await shutdown();
}

// ---------------------------------------------------------------- report
const ok = results.filter(r => r.ok);
const skipped404 = results.filter(r => r.skipped404);
const clientOnly = results.filter(r => r.clientOnly);
const thin = results.filter(r => !r.ok && !r.err && !r.skipped404 && !r.clientOnly);
const err = results.filter(r => r.err);
const noDesc = ok.filter(r => !r.hasDesc);
const dupTitle = {};
ok.forEach(r => (dupTitle[r.title] ||= []).push(r.route));

console.log(`\n═══ ${results.length} routes`);
console.log(`  ${ok.length} prerendered with ≥${MIN} visible characters`);
console.log(`  ${thin.length} THIN — rendered but under threshold, or root still empty`);
console.log(`  ${err.length} errored`);
// THE DATA ORIGIN, NAMED. On 2026-09-05 nineteen routes failed with BAKED-FETCH-FAILURE and
// the log said nothing about why: every /api/* Function was 404ing at the origin this proxy
// reads, so every page that fetches the board baked "fetch failed" and was correctly refused.
// Diagnosing that took a repository-wide read of the deploy path. It should take one line.
if (dataMiss.length) {
  const byStatus = {};
  for (const m of dataMiss) (byStatus[m.split(" ")[0]] ||= []).push(m.slice(m.indexOf(" ") + 1));
  console.log(`\n  ⚠ DATA ORIGIN ${DATA_ORIGIN} failed ${dataMiss.length} of the proxied requests:`);
  for (const [status, paths] of Object.entries(byStatus)) {
    const uniq = [...new Set(paths)];
    console.log(`      ${status} × ${paths.length}: ${uniq.slice(0, 6).join(", ")}${uniq.length > 6 ? ` (+${uniq.length - 6} more)` : ""}`);
  }
  console.log(`    Every route that fetches one of these bakes a fetch error and is refused above.`);
  console.log(`    This is NOT a fault in the routes. Point the proxy at a healthy origin with`);
  console.log(`    --data-origin <origin>; it does not touch the canonical host (--prod-origin).`);
}
if (clientOnly.length) {
  console.log(`  ${clientOnly.length} SKIPPED — client-only, needs Pages Functions; SPA shell:`);
  console.log(`     ${clientOnly.map(r => r.route).join(", ")}`);
}
if (skipped404.length) {
  console.log(`  ${skipped404.length} SKIPPED — no route, renders the honest-404; nothing written:`);
  console.log(`     ${skipped404.map(r => r.route).join(", ")}`);
  console.log(`     (these are strings heuristic discovery scraped from the bundle, not links —`);
  console.log(`      prune them from discovery or give them a real route.)`);
}
// A route that only rendered because it got a second, longer attempt is reported, not hidden.
// It passed, but it is one asset away from failing, and a silent retry is how a page quietly
// becomes unshippable without anyone noticing.
const slow = results.filter((r) => r.slow);
if (slow.length) {
  console.log(`  ${slow.length} SLOW — needed a retry at the longer timeout: ${slow.map((r) => r.route).join(", ")}`);
}
const latePaint = results.filter((r) => r.paintRetry && r.ok);
if (latePaint.length) {
  console.log(`  ${latePaint.length} LATE-PAINT — first read was thin, then met the same release invariant: ${latePaint.map((r) => r.route).join(", ")}`);
}
if (thin.length) {
  console.log(`\nTHIN routes need a longer wait or real SSR — they are NOT fixed:`);
  thin.slice(0, 25).forEach(r => console.log(`  ${String(r.chars).padStart(6)}ch  ${r.route}`));
  if (thin.length > 25) console.log(`  … and ${thin.length - 25} more`);
}
if (noDesc.length)
  console.log(`\n${noDesc.length} prerendered routes have no meta description.`);
const dups = Object.entries(dupTitle).filter(([, v]) => v.length > 3);
if (dups.length) {
  console.log(`\nDuplicate <title> across routes — react-helmet is not firing before the snapshot:`);
  dups.slice(0, 5).forEach(([t, v]) => console.log(`  ${v.length}×  "${t.slice(0, 60)}"`));
}
// THE PAGES AGREE WITH THE BOARD THEY WERE RENDERED FROM. Checked before any report is written, so
// a disagreeing build leaves no report and fails (scripts/surface/board-render-guard.mjs).
const boardGuard = guardRenderedBoard(DIST, results, frozenBoard);
console.log(`\nboard-render-guard: ${boardGuard.checked} pages checked — ${boardGuard.violations.length} disagreement(s) with the served board`);
if (boardGuard.violations.length) {
  for (const v of boardGuard.violations.slice(0, 40)) console.error(`  ${v.route}  [${v.rule}] "${v.found}"  (${v.mismatch})`);
  console.error(`board-render-guard FAILED: prerendered pages print separation figures the board payload does not carry. No report written.`);
  process.exit(1);
}
writeFileSync("prerender-report.json", JSON.stringify(results, null, 1));
finishBoardReference(BOARD_REFERENCE,'prerender-report.json');
writeFileSync("prerender-context.json", JSON.stringify({observed_at:new Date().toISOString(),mode:OFFLINE_REVIEW?'PRIVATE_OFFLINE_REVIEW':'CONFIGURED_DATA_ORIGIN',data_origin:DATA_ORIGIN,board_served_from:board.served_from,board_live_relation:board.live_relation,board_pages_checked:boardGuard.checked,route_count:results.length,production_verified:false,external_browser_requests:OFFLINE_REVIEW?'BLOCKED':'NOT_MEASURED'},null,2));
console.log(`\nwrote prerender-report.json`);
console.log(`Ship only if THIN is small and you have looked at every route in it.`);
