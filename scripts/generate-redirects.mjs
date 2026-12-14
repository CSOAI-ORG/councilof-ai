#!/usr/bin/env node
/**
 * generate-redirects.mjs — kill the soft-404 without breaking client-side routing.
 *
 * ORDERING IS LOAD-BEARING. Cloudflare's parser (wrangler
 * workers-shared/utils/configuration/parseRedirects.ts) keeps two budgets:
 *   MAX_STATIC_REDIRECT_RULES  = 2000
 *   MAX_DYNAMIC_REDIRECT_RULES = 100   <- hitting this `break`s out of the file
 * A rule is "static" only while `canCreateStaticRule` is still true. That flag is
 * set to false by the FIRST rule whose `from` contains a splat or a :placeholder,
 * and it is never set back. So one early `/sov-space/*` on line 8 made all 147
 * rules count as dynamic; the cap tripped at rule 101 and wrangler logged
 *   "Maximum number of dynamic rules supported is 100. Skipping remaining 53
 *    lines of file."
 * The 53 skipped lines contained the SPA catch-all. Production only survived
 * because the prerender writes real HTML per route — every route NOT prerendered
 * was a silent 404.
 *
 * Therefore: EMIT EVERY SPLAT-FREE RULE FIRST, THEN THE SPLAT RULES, CATCH-ALL LAST.
 * That keeps the dynamic budget spent on splats only (currently 11 of 100) and
 * puts the ~136 exact-path rules on the 2000-rule static budget where they belong.
 * scripts/redirects-guard.mjs re-implements the parser and fails the build if the
 * catch-all ever falls outside the cap again.
 */
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const APP = join(ROOT, "client/src/App.tsx");
const OUT = join(ROOT, "public/_redirects");
const FUNCTIONS_DIR = join(ROOT, "functions");

// Function-owned routes must not receive generic bare-to-slash redirects. A
// sparse checkout without functions/ cannot make that decision safely.
if (!existsSync(FUNCTIONS_DIR)) {
  // In --check mode a missing input is UNCHECKABLE, not a finding about the file: the store
  // could not answer, so it makes no claim.
  if (process.argv.includes("--check")) {
    console.error("? redirects: UNCHECKABLE — functions/ is absent, so no generation is possible");
    process.exit(2);
  }
  throw new Error("[redirects] functions/ is required to exclude Pages Function routes");
}

const STATIC_DIRS = ["/benchmarks", "/vendor", "/assets",
                     "/.well-known", "/corpus-watch", "/flywheel", "/packs",
                     "/datasets", "/my-results",
                     // /signed is the evidence tree IETF implementers are pointed at.
                     // Without this the SPA catch-all answers /signed/ with the app
                     // shell (soft 404) instead of the directory index.
                     "/signed",
                     // 48h thesis stack JSON (index + watches) — serve as assets.
                     "/stack", "/world/observatory"];

const src = readFileSync(APP, "utf8");
const routes = [...src.matchAll(/<Route\s+path=["']([^"']+)["']/g)]
  .map((m) => m[1])
  .filter((p) => p.startsWith("/") && !p.includes(":") && !p.includes("*"))
  .filter((p, i, a) => a.indexOf(p) === i)
  .sort();

// A route whose whole body is a client <Redirect> stub is not a page: the SPA renders
// nothing at it, so the prerenderer would snapshot a bare hop and the bare→slash
// canonicaliser below would canonicalise the stub to /<path>/ — a directory that does
// not exist — which is exactly how /regions, /relevance-map and /risk-heatmap became
// silent 404s (found 2026-11-02). Emit the hop as a real redirect rule instead, and
// keep the stub off the bare→slash list.
const REDIRECT_STUBS = new Map(
  [...src.matchAll(
    /<Route\s+path=["']([^"']+)["']>\s*\{\(\)\s*=>\s*<Redirect\s+to=["']([^"']+)["']\s*\/?\s*>\s*\}\s*<\/Route>/g,
  )]
    .map((m) => [m[1], m[2]])
    .filter(([p]) => p.startsWith("/") && !p.includes(":") && !p.includes("*")),
);

const EXISTING = [
  // 2026-12-05 mirror-integrity study: 11 csoai Hugging Face dataset cards link
  // https://councilof.ai/catalogue (British spelling), which answered 404. The page lives at
  // /catalog, itself a 308 to /products. Send both spellings to the same place at the edge
  // so the published cards resolve without re-uploading them during the freeze.
  "/catalogue  /products  308",
  "/catalogue/ /products  308",
  // /gspc/field shipped for six hours on 2026-11-01 as a second, static board surface. It
  // duplicated the board page and its own Wilson bars (components/gspc/LivingBoard.tsx), which
  // is the fragmentation /board exists to end. The cross-axis read it carried now lives in
  // components/gspc/BoardField.tsx, mounted on /board; the URL is retired into the page that owns
  // the numbers rather than left as a fifth board.
  "/gspc/field  /board  308",
  "/gspc/field/ /board  308",
  // The hand-authored /arena tree was a second, stale product surface. Keep
  // historical machine evidence in public/arena/*.json{,l}, but route every
  // former human page into the one Council OS play surface. Exact rules are
  // deliberate: a broad /arena/* redirect would also hide signed evidence.
  // A JSON Schema's $id is how a validator resolves it and how a $ref finds it.
  // public/verifier/gspc-{measurement-card,card-index}.schema.json declare
  // /schema/<name>-0.1.json as their $id but are served from /verifier/<name>.schema.json,
  // so both canonical identifiers were 404 while the documents themselves were 200.
  // Redirected rather than duplicated: two copies of a schema drift, and the first time they
  // do the estate has two answers to "what is a measurement card". The $id stays exactly what
  // the documents already declare.
  // /favicon.ico was 404 site-wide. Every browser and every crawler asks for it unprompted, and
  // public/.well-known/mcp/server-card.json publishes it as `icon_url` — so an MCP client that
  // renders our server icon got nothing. Redirected to the icon we already serve rather than
  // committing a second copy in another format: one icon, one source of truth. Browsers accept
  // an SVG here; the content-type is image/svg+xml either way.
  // /alliance-map published a register of other organisations' claims for one morning.
  // Maintaining that register is the alliance's job, not ours; our own membership is a
  // row on /memberships, which is what the page was reached for.
  // /games 404s: only /games/ruler answers under /games*, and the Ruler is the canonical
  // game door (menu audit 2 Nov 2026). The bare hub path lands on the real game.
  "/games                /games/ruler         308",
  "/games/               /games/ruler         308",
  "/alliance-map          /memberships         308",
  "/alliance-map/         /memberships         308",
  // Withdrawn 6 Oct 2026 for breaking standing doctrine. /authority handed out embeddable
  // "Council-Verified" badges: a conformity mark, and we measure, we never certify. A reader who
  // wanted to show a status lands on the free verifier the badges pointed at. /intel was an
  // internal sales-target board (named organisations scored as "gaps"); internal material is
  // never listed publicly, and it has no public successor, so it goes to the home page.
  "/authority            /gspc-verify/        308",
  "/authority/           /gspc-verify/        308",
  "/intel                /                    308",
  "/intel/               /                    308",
  // /brief?id=<account> was the per-account sales brief /intel linked to: a named organisation,
  // its "play" and the pitch to lead with. Internal sales material, unlisted and unlinked once
  // /intel went, but still served; withdrawn the same day, to the home page for the same reason.
  "/brief                /                    308",
  "/brief/               /                    308",
  // The noindex GitHub PR train is retired: its API returns 404 and the live
  // lazy chunk is missing. Send old bookmarks to the indexed explanation of
  // the live measurement workflow rather than advertise a frozen PR queue.
  "/merge-me             /how-we-work   308",
  "/merge-me/            /how-we-work   308",
    // The static buyer page owns /pay; retire the former app page at /pay/ to it.
  "/pay/                  /pay                  308",
  "/favicon.ico           /csoai-icon.svg      308",
  // /conflicts was 404; a reader looking for our conflict-of-interest disclosure lands on it (2026-09-27).
  "/conflicts            /independence/       308",
  "/conflicts/           /independence/       308",
  "/schema/gspc-measurement-card-0.1.json  /verifier/gspc-measurement-card.schema.json  308",
  "/schema/gspc-card-index-0.1.json        /verifier/gspc-card-index.schema.json        308",
  // Preserve the published evidence-event identifier and the former plugin card address.
  "/spec/evidence-event/v0.1  /spec/evidence-event/v0.1/  308",
  "/agents/csoai-agent.json  /.well-known/agent-card.json  308",
  // Eat lid 2026-09-01 (still true 2026-09-06): GET /publisher-health.json 200,
  // GET /signed/publisher-health.json 404. The writer is scripts/publish_public_root.py
  // and it emits one file at public/publisher-health.json. A second copy under
  // /signed/ would drift. Redirect the signed path to the one writer.
  "/signed/publisher-health.json  /publisher-health.json  308",
  "/signed/root.json              /root.json              308",
  // Guessed-URL aliases for the signed card index (2026-09-14): GET /card_index.json and
  // GET /cards/card_index.json were 404 while the one writer's output is served at
  // /signed/card_index.json. Redirected, never copied: a second copy of signed bytes drifts.
  // /api/card_index is owned by the functions/api catch-all, so it is answered by
  // functions/api/card_index.ts instead of a rule here.
  "/card_index.json        /signed/card_index.json  301",
  "/cards/card_index.json  /signed/card_index.json  301",
  "/world/observatory      /world/observatory/       308",
  // Revenue densify leftover 2026-09-07: GET /public/openapi.json 404. The
  // OpenAPI document lives at public/openapi.json in git and is served at
  // /openapi.json on Pages (public/ is the site root). /public/openapi.json
  // is a mistaken path some CDP/docs crawls still try — send them to the
  // canonical apex doc rather than leaving a soft miss.
  "/public/openapi.json   /openapi.json   308",
  "/public/openapi.json/  /openapi.json   308",
  "/arena                 /dashboard?tab=play  308",
  "/arena/                /dashboard?tab=play  308",
  "/arena.html            /dashboard?tab=play  308",
  "/arena/index.html      /dashboard?tab=play  308",
  ...["governance", "safety", "conformance", "continuity", "openness", "provenance"]
    .flatMap((axis) => [
      `/arena/${axis}       /dashboard?tab=play  308`,
      `/arena/${axis}/      /dashboard?tab=play  308`,
      `/arena/${axis}.html  /dashboard?tab=play  308`,
    ]),
  "/sov-space      /gspc-arena             308",
  "/sov-space/     /gspc-arena             308",
  "/sov-space/*    /gspc-arena             308",
  "/sovereign-space /gspc-arena            308",
  "/simulate       /gspc-arena             308",
  "/sovereign-town /gspc-arena?view=towns  308",
  "/sov-town-lab   /gspc-arena?view=towns  308",
  "/sov-towns      /gspc-arena?view=towns  308",
  "/towns          /gspc-arena?view=towns  308",
  // 2026-11-02: /globe serves the WorldGlobe page again (client/src/pages/WorldGlobe.tsx,
  // which itself wraps the static globe3d.html as its immersive layer). The exact
  // /globe -> /globe3d.html 308 here used to shadow that route, and the stale
  // public/globe.html shell behind it drifted from every live surface, so both went.
  // public/globe3d.html stays: it is the iframe WorldGlobe mounts, not a door.
  "/tool-commons   /dashboard?tab=tools  308",
  "/byzantine            /council   308",
  "/byzantine-consensus  /council   308",
  "/bft                  /council   308",
  "/consensus            /council   308",
  "/jewels               /          308",
  "/crown-jewels         /          308",
  // Pricing lives in Council OS Assess (functions/pricing.ts). Do not chain
  // through /pricing — that is itself a 308 door hop.
  "/plans                /dashboard?tab=measured&task=pricing-overview   308",
  "/enterprise-plans     /dashboard?tab=measured&task=pricing-overview   308",
  "/council-space  /gspc-arena             308",
  "/city           /gspc-arena?view=towns  308",
  // Living-measurement / product short doors. Destinations already exist.
  // Do not invent /evm as its own page — the human surface that already
  // publishes EVM coverage is /xrpl-attest (coverage.evm + interop JSON).
  "/ins            /insurers/              308",
  "/ins/           /insurers/              308",
  "/insurance      /insurers/              308",
  "/insurance/     /insurers/              308",
  "/article50      /article-50/            308",
  "/article50/     /article-50/            308",
  "/overlay        /dashboard?tab=home          308",
  "/overlay/       /dashboard?tab=home          308",
  "/rwa            /distribution-integrity/ 308",
  "/rwa/           /distribution-integrity/ 308",
  "/financial-axis /financial-axes/        308",
  "/financial-axis/ /financial-axes/       308",
  "/xrpl           /xrpl-attest/           308",
  "/xrpl/          /xrpl-attest/           308",
  "/evm            /xrpl-attest/           308",
  "/evm/           /xrpl-attest/           308",
  "/arc-agi        /rating-the-raters/     308",
  "/arc-agi/       /rating-the-raters/     308",
  "/arcagi         /rating-the-raters/     308",
  "/arcagi/        /rating-the-raters/     308",
  "/acr-agi        /rating-the-raters/     308",
  "/acr-agi/       /rating-the-raters/     308",
  "/method         /methodology            308",
  // AEO short doors from LIVE-GAP-AUDIT. Destinations already ship as blog
  // (or /colorado-ai-act). Do not invent an SS 584 seed page — pin the
  // existing explainer. After /answers merges, the blog still 200s.
  "/scitt          /blog/scitt-ai-supply-chain-transparency/  308",
  "/scitt/         /blog/scitt-ai-supply-chain-transparency/  308",
  "/colorado       /colorado-ai-act/         308",
  "/colorado/      /colorado-ai-act/         308",
  "/ss584          /blog/third-party-ai-audit-standards-ss584-isae3000/  308",
  "/ss584/         /blog/third-party-ai-audit-standards-ss584-isae3000/  308",
  "/nist-ai-600    /blog/nist-ai-600-1-profile-mapping/  308",
  "/nist-ai-600/   /blog/nist-ai-600-1-profile-mapping/  308",
  "/containment    /blog/what-is-monitored-containment/  308",
  "/containment/   /blog/what-is-monitored-containment/  308",
  "/legal                  /disclaimers                 308",
  "/vulnerability          /vulnerability-disclosure    308",
  "/gspc                   /board/                     308",
  "/gspc/                  /board/                     308",
  // TUI/plugin help used to 404. Help lives at /tools (seven MCP tools).
  "/plugin                 /tools                       301",
  "/plugin/                /tools                       301",
  "/gspc/ai-economy-index     /gspc-scoreboard#ai-adoption-components  308",
  "/gspc/human-labour-index   /gspc-scoreboard#labour-components       308",
  "/scoreboard             /dashboard?tab=board         308",
  "/scorecard              /dashboard?tab=board         308",
  "/scorecard/             /dashboard?tab=board         308",
  "/lobby                  /dashboard?tab=home          308",
  "/console                /dashboard?tab=home          308",
  "/council-os             /dashboard?tab=home          308",
  "/council-os/            /dashboard?tab=home          308",
  "/sov-os                 /dashboard?tab=home          308",
  "/sov-os/                /dashboard?tab=home          308",
  "/ag-ui                  /dashboard?tab=home          308",
  "/ag-ui/                 /dashboard?tab=home          308",
  "/agui                   /dashboard?tab=home          308",
  "/agui/                  /dashboard?tab=home          308",
  "/chat                   /dashboard?tab=home          308",
  "/chat/                  /dashboard?tab=home          308",
  // Retired static GovBench/ProvBench files used to own the slashless clean URL
  // and silently displaced these maintained React routes. Keep one canonical
  // human surface; raw ProvBench evidence remains under /packs/eu-article-50/.
  "/govbench              /govbench/                  308",
  "/govbench.html         /govbench/                  308",
  "/provbench             /provbench/                 308",
  "/provbench.html        /provbench/                 308",
  // Retired second shells. /public duplicated navigation/footer and contradicted
  // the current measurement-not-certification boundary; /widget awarded a
  // localStorage-only "Certification Earned" badge. Human journeys converge on
  // the canonical Council OS panes. Source artifacts remain in git for audit.
  "/public                 /dashboard?tab=home          308",
  "/public/                /dashboard?tab=home          308",
  "/widget                 /dashboard?tab=learn         308",
  "/widget/                /dashboard?tab=learn         308",
  "/widget/*               /dashboard?tab=learn         308",
  "/rankings               /dashboard?tab=board         308",
  "/rankings/              /dashboard?tab=board         308",
  // /leaderboard got its edge rule from App.tsx's <Redirect> stub, and REDIRECT_RULES derives only
  // the slashless form, so /leaderboard/ was a 404 (measured 18 Nov 2026) while /leaderboard 308'd.
  // Both forms are held here. A hand rule claims the path, so the derived stub rule is skipped, not
  // duplicated. The target is unchanged: the Leaderboard pane (DashboardPane `leaderboard`).
  "/leaderboard            /dashboard?tab=leaderboard   308",
  "/leaderboard/           /dashboard?tab=leaderboard   308",
  "/benchmarkers           /dashboard?tab=verify        308",
  "/benchmarkers/          /dashboard?tab=verify        308",
  "/mcp-registry           /mcps/                       308",
  "/mcp-registry/          /mcps/                       308",
  "/library/measurement    /library/axes                308",
  "/verify                 /gspc-verify/                308",
  // REMOVED 2026-08-26 (dead rules — see redirects audit):
  //   /api/arena/rounds -> /api/arena/rounds.jsonl : never fired. Pages Functions run
  //     before the asset server, and functions/api/arena/rounds.js already answers it.
  //   /cibola, /cibola/ -> /dorado/ : destination /dorado/ does not exist (no route, no
  //     file), AND both names are PATH_BANNED internal codenames in scripts/brand-gate.mjs.
  //     They were shipping banned codenames in a public edge config.
  "/verify/                /gspc-verify/                308",
  "/badges                 /badge                       308",
  "/badges/                /badge                       308",
  "/verify-certificate     /gspc-verify/                308",
  "/verify-certificate/    /gspc-verify/                308",
  "/enterprise             /dashboard?tab=measured&task=enterprise-start  308",
  "/enterprise/            /dashboard?tab=measured&task=enterprise-start  308",
  "/enterprises            /dashboard?tab=measured&task=enterprise-start  308",
  "/developers             /gspc-verify/                308",
  "/colosseum              /coliseum/                   308",
  // /for is an index with no page of its own — send it to the default audience. The
  // trailing-slash form needs its own rule: it used to be swallowed by a Pages Function
  // at functions/for/index.ts (deleted with the rest of the /for/* suppression), and
  // without a rule here it falls through the catch-all to the SPA shell instead.
  "/for                    /for/enterprise/             308",
  "/for/                   /for/enterprise/             308",

  // --- Stage 39/40 top-down align (J-D1 · J-D2 · J-D5 · datasets) ---
  "/regulation             /library/regulation/         308",
  "/regulation/            /library/regulation/         308",
  "/solutions              /assess/                     308",
  "/solutions/             /assess/                     308",
  "/company                /library/company/            308",
  "/company/               /library/company/            308",
  "/signin                 /login/                      308",
  "/signin/                /login/                      308",
  "/sign-in                /login/                      308",
  "/sign-in/               /login/                      308",
  "/verify-card            /gspc-verify/                308",
  "/verify-card/           /gspc-verify/                308",
  "/datasets               /datasets/gspc-axis-v0.1.0/dataset.json  308",
  "/datasets/              /datasets/gspc-axis-v0.1.0/dataset.json  308",
  "/corpus                 /signals/                    308",
  "/corpus/                /signals/                    308",
  "/first-fine             /first-fine-watch/           308",
  "/first-fine/            /first-fine-watch/           308",
  "/signal                 /signals/                    308",
  "/signal/                /signals/                    308",
  "/blog/layer-0-agent-economy-trust              /blog/  308",
  "/blog/layer-0-agent-economy-trust/             /blog/  308",
  "/blog/eu-ai-act-article-50-countdown           /blog/  308",
  "/blog/eu-ai-act-article-50-countdown/          /blog/  308",
  "/blog/choosing-ai-compliance-vendor            /blog/  308",
  "/blog/choosing-ai-compliance-vendor/           /blog/  308",
  "/blog/dora-compliance-uk-financial-services    /blog/  308",
  "/blog/dora-compliance-uk-financial-services/   /blog/  308",
  "/blog/ai-governance-vs-compliance              /blog/  308",
  "/blog/ai-governance-vs-compliance/             /blog/  308",
  "/blog/nis2-compliance-critical-infrastructure  /blog/  308",
  "/blog/nis2-compliance-critical-infrastructure/ /blog/  308",

  // JA-D2: keep edge alias without shipping the slug in the client bundle
  // (App.tsx route removed; string stays only in this edge map).

  // SEO cleanup 2026-08-27: /fabric/* was a leftover product tree never wired in
  // this repo. Google indexed /fabric/agent-incident-reporter-mcp; send it to the
  // live MCP registry door. csoai.org has the same leftover but is a different
  // Pages project (csoai-site), so that redirect belongs in its own deploy.
  "/fabric/agent-incident-reporter-mcp  /mcps/  308",

  // 2026-08-28: /readiness-assessment was a 404 (no edge redirect, SPA catch-all
  // inert). The live page is /assess. /ras was 200→ras.html (STOREFRONT) but the
  // user requests a 308→/assess to kill the self-loop and unify the door.
  "/readiness-assessment   /assess  308",
  "/readiness-assessment/  /assess  308",
  "/ras                    /assess  308",
  "/ras/                   /assess  308",

  // 2026-08-28: /claimguard.html 200 rewrite loops with Pages' .html→slashless
  // strip (claimguard → claimguard.html → claimguard). Send humans to the live
  // honesty rail. /coming was a 404 orphan; same destination. /stack directory
  // index is JSON — hop bare /stack there so agents and browsers both resolve.
  "/claimguard             /honesty/                308",
  "/claimguard/            /honesty/                308",
  "/claimguard.html        /honesty/                308",
  "/coming                 /honesty/                308",
  "/coming/                /honesty/                308",
  // 2026-09-15: /corrections/ was a guessable 404 and the footer opened raw JSON; it then 308'd to
  // the dashboard attestations tab. 2026-09-26: /corrections is a routed page of its own
  // (client/src/pages/Corrections.tsx), so no rule here — the bare→slash canonicaliser is derived.
  "/stack                  /stack/index.json        308",
  "/stack/                 /stack/index.json        308",
  // 2026-09-22 owner decision — trees that leave the Pages upload are served by 302 from Hugging Face
  // (scripts/deploy-exclusions.json + scripts/drop-proofs-from-dist.mjs refuse to drop anything not
  // listed here): proofs/ (the 20,000-file cap) and the axis-23 run artifact, whose bytes are
  // sha256-pinned inside its signed companion and list third-party registry names the brand gate
  // refuses on this surface. The companion (the board row's evidence_url) stays on-site.
  // 2026-09-28 owner decision — cards/ follows (the root of 28 Sep built 20,042 files), and all three
  // move from csoai/councilof-ai-mirror (which also carried full-history bundles) to the public
  // csoai/councilof-ai-evidence, which holds only these files. scripts/pod-loops/evidence_sync.py
  // makes the dataset byte-equal to the build before every deploy and holds the deploy otherwise.
  // /cards/card_index.json (above) is an exact rule, so it still wins over the /cards/* splat.
  "/interop/effect-binding-server-probe-2026-09-22.json  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/interop/effect-binding-server-probe-2026-09-22.json  302",
  "/interop/effect-binding-server-probe-2026-09-30.json  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/interop/effect-binding-server-probe-2026-09-30.json  302",
  "/proofs/*  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/proofs/:splat  302",
  "/cards/*  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/cards/:splat  302",
  // 2026-10-18: bulk interop directories excluded from Pages bundle (20,000-file cap).
  // Protected by hf-mirror-gate.mjs which verifies HF has the files before this PR can merge.
  "/interop/mill-cards-signed/*  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/interop/mill-cards-signed/:splat  302",
  "/interop/mill-cards-unsigned/*  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/interop/mill-cards-unsigned/:splat  302",
  "/interop/mill-evidence/*  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/interop/mill-evidence/:splat  302",
  "/interop/ots/*  https://huggingface.co/datasets/csoai/councilof-ai-evidence/resolve/main/interop/ots/:splat  302",
];

const STOREFRONT = [
  "/catalog.json  /catalog.json     200",
];

const PERSONA_SLASH = [
  // pricing is a Functions door hop → /os Assess — do not emit /pricing → /pricing/
  "honesty", "library", "regulators", "start", "insurers",
  "gspc-verify", "assess", "watchdog", "academy", "methodology", "compare", "layer0",
  "about", "privacy-policy", "dashboard", "login", "gspc-arena", "firewall-charter",
  "models", "tools", "api-docs",
  "workbench", "instrument", "system-card", "mcp-fleet", "crosswalk",
  "east-west", "challenge",
  "refutation-ledger",
  "benchmarks", "benchmark-index", "benchmark-quality", "watchdog-map",
  "mcps", "trust-center", "network", "hive",
];
const PERSONA_FOR_SLASH = [
  "finance", "healthcare", "startup", "enterprise", "regulator", "sec-filer",
];

const HASHED_DIRS = ["/assets"];

// A rule is DYNAMIC iff its `from` carries a splat or a :placeholder. Cloudflare
// stops parsing the whole file after 100 of those, so they must all live at the end.
const IS_DYNAMIC = (line) => {
  const t = line.trim();
  if (!t || t.startsWith("#") || t.startsWith("//")) return false;
  const from = t.split(/\s+/)[0];
  return from.includes("*") || /:[A-Za-z]\w*/.test(from);
};

// ── bare → trailing-slash 308 for EVERY prerendered app route ───────────────
// The SPA catch-all below is inert (Cloudflare rejects `/*  →  /index.html`) and this
// build ships a 404.html, so Cloudflare does NOT auto-canonicalise a bare path to its
// prerendered `/route/index.html`: an unlisted bare path gets the honest-404. That is
// why `/leaderboard` 404'd while `/leaderboard/` served 200, and only the handful of
// paths hand-listed in PERSONA_SLASH got a bare→slash 308 (the Will investor email
// links to councilof.ai/leaderboard — a bare 404 there is a live regression). Derive
// the rule from every concrete <Route> in App.tsx instead, so no prerendered surface
// is a bare 404 and nobody has to remember to add each new page here.
//
// The exclusions stop this from hijacking a path already served/redirected another way
// — which is also what prevents a redirect LOOP against a slash→slashless rule:
//   · anything already used as a `from` in the hand-written rules above (normalised),
//   · a path public/ serves directly (a real file at /p.html or /p/index.html),
//   · a path owned by a Pages Function (functions/<p>.ts), e.g. /pricing,
//   · retired internal-codename stubs owned by 308 functions.
const normFrom = (p) => (String(p).replace(/\/+$/, "") || "/");
const CLAIMED_FROM = new Set();
for (const line of [...EXISTING, ...STOREFRONT]) {
  const t = String(line).trim();
  if (!t || t.startsWith("#")) continue;
  CLAIMED_FROM.add(normFrom(t.split(/\s+/)[0]));
}
for (const p of PERSONA_SLASH) CLAIMED_FROM.add(normFrom(`/${p}`));
for (const p of PERSONA_FOR_SLASH) CLAIMED_FROM.add(normFrom(`/for/${p}`));
for (const d of STATIC_DIRS) CLAIMED_FROM.add(normFrom(d));
const RETIRED_CODENAME = /^\/(sov3|sovos|ceasai|about-ceasai)\b/i;
const publicOwnsPath = (p) => {
  const rel = normFrom(p).replace(/^\//, "");
  if (!rel) return false;
  return (
    existsSync(join(ROOT, "public", rel, "index.html")) ||
    existsSync(join(ROOT, "public", rel + ".html"))
  );
};

// A physical public/<route>.html (or public/<route>/index.html) can win the
// hosting platform's clean-URL resolution before the maintained React route is
// reached. That is safe only for the small set reviewed below. Everything else
// is a release-blocking collision: fail here rather than silently dropping the
// route's bare -> slash redirect, which is how stale GovBench and ProvBench
// became canonical again.
const REVIEWED_PUBLIC_HTML_APP_ROUTES = new Set([
  "/404",        // hosting fallback; intentionally exists outside the SPA
  "/advisory",   // reviewed legacy hand-off page
  "/benchmarks", // static-first benchmark registry
  "/governance", // static discovery bundle (#2777) owns this door; app route retired
]);
const publicHtmlRouteCollisions = routes
  .map(normFrom)
  .filter((p) => p !== "/" && publicOwnsPath(p));
const unreviewedPublicHtmlRouteCollisions = publicHtmlRouteCollisions.filter(
  (p) => !REVIEWED_PUBLIC_HTML_APP_ROUTES.has(p),
);
if (unreviewedPublicHtmlRouteCollisions.length) {
  throw new Error(
    "Public HTML shadows maintained App route(s): " +
      unreviewedPublicHtmlRouteCollisions.join(", ") +
      ". Remove/quarantine the static human page or explicitly review the ownership.",
  );
}
const funcOwnsPath = (p) => {
  const rel = normFrom(p).replace(/^\//, "");
  return !!rel && existsSync(join(FUNCTIONS_DIR, rel + ".ts"));
};
// Stubs whose `from` a hand rule already claims are skipped here (first rule wins and
// a duplicated `from` is exactly the drift this file exists to prevent); the rest are
// emitted as real static rules so the hop happens at the edge, not after a 5 MB bundle.
//
// Each stub also gets its trailing-slash form, to the same target. The SPA's <Redirect> answers
// only the slashless path, and so did this rule: on 18 Nov 2026, 17 of the 26 derived stubs
// answered 404 with a trailing slash (/lookup/, /world/, /sovereign/ ...) while the slashless form
// 308'd. The slash form is left alone wherever something already answers it: a page in public/
// (/governance/), a Pages Function (functions/<p>.ts, e.g. /sovereign-pricing/), or a
// retired-codename stub owned by its 308 Function.
const stubSlashIsFree = (p) => !RETIRED_CODENAME.test(p) && !publicOwnsPath(p) && !funcOwnsPath(p);
const STUB_ENTRIES = [...REDIRECT_STUBS.entries()]
  .filter(([p]) => !CLAIMED_FROM.has(normFrom(p)))
  .sort(([a], [b]) => a.localeCompare(b));
const REDIRECT_RULES = STUB_ENTRIES.flatMap(([p, to]) => [
  `${p}  ${to}  308`,
  ...(stubSlashIsFree(p) ? [`${normFrom(p)}/  ${to}  308`] : []),
]);

const ROUTE_SLASH = routes
  .map(normFrom)
  .filter((p) => p !== "/")
  .filter((p) => !CLAIMED_FROM.has(p))
  .filter((p) => !REDIRECT_STUBS.has(p))
  .filter((p) => !RETIRED_CODENAME.test(p))
  .filter((p) => !publicOwnsPath(p))
  .filter((p) => !funcOwnsPath(p))
  .filter((p, i, a) => a.indexOf(p) === i)
  .map((p) => `${p}  ${p}/  308`);

// /answers/:slug is a :param route (never a concrete <Route>), so the 12 AEO explainer
// detail pages the prerenderer now snapshots at /answers/<slug>/index.html had no
// bare→slash rule either — a link to councilof.ai/answers/<slug> (the no-slash form the
// pages self-canonicalise to) would 404. Derive one rule per slug from the same data the
// page and the prerenderer read; this also lets generate-sitemap.mjs emit the 200
// trailing-slash form for each explainer instead of a bare 404.
let ANSWER_SLASH = [];
try {
  const answerSlugs = JSON.parse(readFileSync(join(ROOT, "client/src/data/answers.json"), "utf8"))
    .map((a) => a && a.slug)
    .filter(Boolean);
  ANSWER_SLASH = answerSlugs
    .map((s) => `/answers/${s}`)
    .filter((p) => !CLAIMED_FROM.has(normFrom(p)))
    .map((p) => `${p}  ${p}/  308`);
} catch {
  console.warn("[redirects] answers.json unreadable — no /answers/:slug bare→slash rules emitted");
}

// /notes/:slug — one evidence note page per entry in evidence-notes.json, snapshotted by the
// prerenderer at /notes/<id>/index.html. Same reason as /answers: without a bare→slash rule the
// no-slash link 404s, and generate-sitemap.mjs needs the rule to list the 200 trailing-slash form.
let NOTE_SLASH = [];
try {
  const noteIds = (JSON.parse(readFileSync(join(ROOT, "client/src/data/evidence-notes.json"), "utf8")).notes || [])
    .map((n) => n && n.id)
    .filter(Boolean);
  NOTE_SLASH = noteIds
    .map((s) => `/notes/${s}`)
    .filter((p) => !CLAIMED_FROM.has(normFrom(p)))
    .map((p) => `${p}  ${p}/  308`);
} catch {
  console.warn("[redirects] evidence-notes.json unreadable — no /notes/:slug bare→slash rules emitted");
}

// Everything with an exact `from`. These land on the 2000-rule STATIC budget.
const STATIC_RULES = [
  "# --- hand-written consolidation redirects (preserved) ---",
  ...EXISTING,
  "",
  "# --- persona bare paths → prerendered trailing-slash (gauntlet cold loads) ---",
  ...PERSONA_SLASH.flatMap((p) => [`/${p}  /${p}/  308`]),
  ...PERSONA_FOR_SLASH.map((p) => `/for/${p}  /for/${p}/  308`),
  "",
  `# --- client <Redirect> stub routes: hop at the edge, not in the bundle (${STUB_ENTRIES.length} stubs, ${REDIRECT_RULES.length} rules) ---`,
  ...REDIRECT_RULES,
  "",
  `# --- every other concrete <Route> bare path → its prerendered trailing-slash (${ROUTE_SLASH.length}) ---`,
  ...ROUTE_SLASH,
  "",
  `# --- /answers/:slug explainer bare paths → prerendered trailing-slash (${ANSWER_SLASH.length}) ---`,
  ...ANSWER_SLASH,
  "",
  `# --- /notes/:slug evidence note bare paths → prerendered trailing-slash (${NOTE_SLASH.length}) ---`,
  ...NOTE_SLASH,
  "",
  "# --- storefront static pages: served directly, trailing slash 308→slashless ---",
  ...STOREFRONT,
].filter((l) => !IS_DYNAMIC(l));

// Everything with a splat. These are the only rules that may spend the 100-rule
// DYNAMIC budget, and the SPA catch-all is deliberately the very last of them.
const DYNAMIC_RULES = [
  ...EXISTING.filter(IS_DYNAMIC),
  ...STATIC_DIRS.filter((d) => !HASHED_DIRS.includes(d)).map((d) => `${d}/*  ${d}/:splat  200`),
];

const lines = [
  "# GENERATED by scripts/generate-redirects.mjs — do not hand-edit.",
  "# ONLY hand-written redirects, static asset trees, and the SPA catch-all belong here.",
  "# Per-route exact rules to /index.html are FORBIDDEN: Pages canonicalizes them to / (308).",
  "#",
  "# ORDER IS LOAD-BEARING: every splat-free rule first (2000-rule static budget),",
  "# then every splat rule (100-rule dynamic budget), catch-all last. One splat placed",
  "# early makes Cloudflare count EVERY later rule as dynamic and stop parsing at 100 —",
  `# which is how the catch-all fell off the edge on 2026-08-26. Dynamic rules here: ${DYNAMIC_RULES.filter(IS_DYNAMIC).length + 1}/100.`,
  "# Enforced by scripts/redirects-guard.mjs.",
  "",
  ...STATIC_RULES,
  "",
  "# ================= DYNAMIC (splat) RULES — 100 MAX, NOTHING BELOW THE CATCH-ALL =================",
  "# --- static asset trees: served directly, never routed to the app ---",
  ...DYNAMIC_RULES,
  "",
  "# --- SPA catch-all: hand the shell to wouter; unknown paths 404 in-app ---",
  "# canary-2026-08-22-7fb8: if /zzz-spa-test-7fb8 is still honest-404, this file did not reach the edge",
  "#",
  "# READ THIS BEFORE DEBUGGING THE CANARY. This rule is currently INERT, and not",
  "# because of the rule cap. Cloudflare's parser rejects it outright:",
  "#   from ends in `/*` AND to ends in `/index.html`  ->  \"Infinite loop detected in",
  "#   this rule and has been ignored.\"",
  "# Verified 2026-08-26 against wrangler 4.126.0 `pages dev`, which logs the rejection",
  "# and STILL serves index.html for unknown paths — that is Pages' built-in SPA",
  "# fallback, which applies only when the output has no 404.html. This build ships a",
  "# 404.html, so unknown paths get the designed honest-404 page instead.",
  "# To make the catch-all actually fire, `to` must not end in /index or /index.html",
  "# (e.g. `/*  /index.html?spa=1  200`, which the parser accepts because `to` is",
  "# validated with the query string included). That flips every unknown path from",
  "# honest-404 to 200-plus-shell, which is an OWNER RULING, not a config tidy-up.",
  "/*  /index.html  200",
  "",
];

// WHY A --check MODE. public/_redirects is COMMITTED and this script rewrites it on every
// build. Nothing compared the two. The concrete miss it let through: on 2026-11-06 #3847
// (857a6cc02) moved /mcp from an App.tsx route to a Pages Function, changing App.tsx only.
// The committed _redirects kept a `/mcp  /mcp/  308` rule for a route that no longer existed
// (and that the edge never applied anyway, because the Function answers /mcp directly with
// 200), while the build produced a file without it. The live edge was correct; the committed
// artefact was the fiction, and every deploy silently overwrote it.
//
// Exit codes: 0 = committed bytes match a fresh generation. 1 = they differ (a finding).
// 2 = an input needed to generate is absent (UNCHECKABLE — not a finding about the file).
const CHECK_MODE = process.argv.includes("--check");
const next = lines.join("\n");

if (CHECK_MODE) {
  const current = existsSync(OUT) ? readFileSync(OUT, "utf8") : null;
  if (current === next) {
    console.log(`✓ redirects: up to date — ${lines.length} lines match a fresh generation`);
    process.exit(0);
  }
  const have = new Set((current ?? "").split("\n"));
  const want = new Set(next.split("\n"));
  const stale = [...have].filter((l) => !want.has(l) && l.trim() && !l.trim().startsWith("#"));
  const absent = [...want].filter((l) => !have.has(l) && l.trim() && !l.trim().startsWith("#"));
  console.error("✗ redirects: STALE — public/_redirects does not match a fresh generation.");
  console.error(`    committed ${(current ?? "").split("\n").length} lines · fresh ${next.split("\n").length} lines`);
  if (stale.length) {
    console.error(`    rules only in the committed file (${stale.length}):`);
    for (const l of stale.slice(0, 12)) console.error(`      - ${l}`);
    if (stale.length > 12) console.error(`      … and ${stale.length - 12} more`);
  }
  if (absent.length) {
    console.error(`    rules only in a fresh generation (${absent.length}):`);
    for (const l of absent.slice(0, 12)) console.error(`      + ${l}`);
    if (absent.length > 12) console.error(`      … and ${absent.length - 12} more`);
  }
  console.error(`    fix: node scripts/generate-redirects.mjs && git add public/_redirects`);
  process.exit(1);
}

writeFileSync(OUT, next);
const nStatic = STATIC_RULES.filter((l) => l.trim() && !l.trim().startsWith("#")).length;
const nDynamic = DYNAMIC_RULES.filter((l) => l.trim() && !l.trim().startsWith("#")).length + 1; // +1 catch-all
console.log(`[redirects] ${routes.length} app routes detected (not emitted; catch-all covers them)`);
console.log(`[redirects] ${nStatic} static rules (cap 2000) + ${nDynamic} dynamic rules incl. catch-all (cap 100)`);
