// functions/api/_skus.ts — the machine-readable SKU manifest the x402 metering reads.
//
// WHY THIS FILE (and why it is `_skus.ts`, not `public/pricing-skus.json`):
// doctrine (CLAUDE.md + BOARD-RULING.md, echoed by scripts/price-gate.mjs) is *no public
// $ prices on the site*. A price living under public/ would be served as a static asset and
// price-gate would (correctly) treat any surface that renders it as a published price. So the
// price atoms live HERE, in a Functions-only module (the leading underscore keeps it off the
// route table — it is code, never a fetchable URL, never prerendered, never scanned by
// price-gate/facts-gate which only walk dist/client HTML). Prices reach a caller in exactly one
// place: the x402 `accepts` challenge inside a 402 response (the metered rail), which is how
// x402 is *supposed* to state an amount. The free board (GET /api/gspc, /verify) never imports
// this file and never shows a number from it.
//
// EVERY PRICE HERE IS AN ESTIMATE / OWNER-DECISION. The numbers are working anchors from
// EXEC-A-REVENUE.md, not agreed list prices. Each is overridable at runtime by a Cloudflare
// env var (an owner sets the real number without a code change), and the whole manifest is
// tagged so no downstream surface can present these as settled prices.
//
// THE INVARIANT THIS FILE ENFORCES: we sell issuance, assembly, and a durable independent
// signature — never a grade, never a pass/fail, never a certificate, and the board stays free.
// assertNoSaleOfGrade() below makes "sell a grade" un-representable: a SKU cannot declare a
// `sells` value outside the allow-list, and the module throws at load if one ever does.

export const USDC_BASE = {
  // USDC on Base — the asset the estate's x402 manifest (public/.well-known/x402.json) already
  // advertises. Kept here so the atomic-unit maths (x402 `maxAmountRequired`) is done in one place.
  asset: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
  network: "base",
  decimals: 6,
  symbol: "USDC",
} as const;

/** What a SKU is allowed to sell. Anything not on this list is a doctrine violation. */
export type Sellable = "issuance" | "assembly" | "independent-signature" | "throughput-and-cadence";
const ALLOWED_SELLABLES: ReadonlySet<Sellable> = new Set([
  "issuance",
  "assembly",
  "independent-signature",
  "throughput-and-cadence",
]);
/** The things doctrine forbids selling — encoded so a reviewer sees the boundary in code. */
export const NEVER_SOLD = [
  "a grade",
  "a score",
  "a pass/fail verdict",
  "a certificate of conformity",
  "verification (free forever)",
  "a place on the board",
] as const;

export type PriceBand = {
  /** Default price in USD. An ESTIMATE — never a published/list price. */
  usd: number;
  /** The honest range from EXEC-A; the point estimate above sits inside it. */
  range_usd: [number, number];
  /** Cloudflare env var an owner sets to override `usd` at runtime (no code change). */
  env_override: string;
  label: "ESTIMATE";
};

export type Sku = {
  id: string;
  name: string;
  /** Exactly what the buyer receives — the honest artifact, never an outcome. */
  artifact: string;
  /** The metered unit. Revenue is counted in these, never in seats/users. */
  unit: string;
  /** What this SKU sells. Constrained to Sellable; validated at load. */
  sells: Sellable;
  /** Price band(s). Some SKUs have more than one tier (re-serve vs fresh run). */
  prices: Record<string, PriceBand>;
  /** How settlement happens for this SKU. */
  rail: "x402" | "x402-or-invoice";
  notes: string;
};

const band = (usd: number, range: [number, number], env_override: string): PriceBand => ({
  usd,
  range_usd: range,
  env_override,
  label: "ESTIMATE",
});

// ─────────────────────────────────────────────────────────────────────────────
// The three SKUs (EXEC-A-REVENUE.md §1). All sell the WORK + the durable signature;
// the buyer can always recompute for free.
// ─────────────────────────────────────────────────────────────────────────────
export const SKUS: Record<string, Sku> = {
  // SKU-1 — Signed Measurement (ISSUANCE). Metered per signed card.
  issuance: {
    id: "issuance",
    name: "Signed Measurement (issuance)",
    artifact:
      "one cards/<sha16>.json — sha256, did:web:csoai.org#board-attestation-1, sig_ed25519, " +
      "payload, source_urls, unmeasured[], plus the proof[] inclusion path to root.json",
    unit: "1 card issued (1 subject × 1 frozen probe × 1 timestamp)",
    sells: "issuance",
    prices: {
      // The estate already ships $0.02/unit (signed-data-feed.ts) — the anchor atom.
      reserve: band(0.02, [0.02, 0.1], "X402_PRICE_ISSUANCE_RESERVE_USD"),
      // A fresh model-behaviour run carries real fleet GPU cost.
      fresh_run: band(0.5, [0.5, 5.0], "X402_PRICE_ISSUANCE_FRESH_USD"),
    },
    rail: "x402",
    notes:
      "Re-serving a frozen probe is fractions of a cent (an API pull + one Ed25519 sign + a " +
      "Pages Function invocation); a fresh run is priced to cover fleet compute. Sold in metered " +
      "blocks via x402. They pay for OUR signature + Merkle anchor, not to avoid the maths.",
  },

  // SKU-2 — Evidence Bundle (PROOF; renamed from "Compliance Evidence Bundle" 2026-10-07: "compliance" sits next to certification). Metered per bundle.
  evidence_bundle: {
    id: "evidence_bundle",
    name: "Evidence Bundle (proof)",
    artifact:
      "a pack directory: <bench>.json + <bench>.sig.json (detached Ed25519) + " +
      "<bench>_oscal.json (OSCAL 1.1.0 assessment-results) — e.g. public/packs/eu-article-50/",
    unit: "1 bundle = 1 subject × 1 regulation-obligation × 1 recompute cycle",
    sells: "assembly",
    prices: {
      bundle: band(250, [250, 2500], "X402_PRICE_BUNDLE_USD"),
      // Quarterly drift-recompute — the renewing line.
      recompute_yr: band(1000, [1000, 8000], "PRICE_BUNDLE_RECOMPUTE_YR_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Substitutes for an auditor line-item; unblocks a stalled procurement. Assembled from " +
      "already-signed cards + the OSCAL wrapper. Large charge: x402 for the programmatic path, " +
      "or a CSOAI LTD invoice for a first human deal (owner-decision; agent never moves funds).",
  },

  // SKU — Request Attestation (RAS). Per-request pay-to-recompute / re-attest. Never a rank.
  request_attestation: {
    id: "request_attestation",
    name: "Request Attestation (RAS)",
    artifact:
      "one request-attestation response for a named subject; current board scope is reported by " +
      "GET /api/gspc, not frozen into this SKU description; never a certificate or rank sale",
    unit: "1 request (per subject × optional axis)",
    sells: "issuance",
    prices: {
      per_request: band(0.02, [0.02, 0.5], "X402_PRICE_REQUEST_ATTESTATION_USD"),
    },
    rail: "x402",
    notes:
      "Agent rail only (x402 USDC). Sells the recompute / re-attest work product, not a grade. " +
      "Board stays free. Verify stays free. The only paid rail is pay-as-you-go x402 at the door — no processor is named or wired.",
  },

  coverage_evidence: {
    id: "coverage_evidence",
    name: "Coverage Evidence Row (assembly)",
    artifact:
      "one assembled coverage-evidence row for a named asset from the dated coverage record " +
      "(finance/full-spread PR #13): canonical identity, measurement state + method + measured_at, " +
      "provenance digests, and the record's honest anchor state; never a grade or rank sale",
    unit: "1 request (per asset)",
    sells: "assembly",
    prices: {
      per_request: band(0.02, [0.02, 0.5], "X402_PRICE_COVERAGE_EVIDENCE_USD"),
    },
    rail: "x402",
    notes:
      "Assembly of already-measured coverage data (packaged with provenance), not a fresh chain read. " +
      "Anchor is an owner-decision estimate consistent with request_attestation's per-request band; " +
      "board and verification stay free; measurement is not certification.",
  },

  // SKU — self-serve RAS fresh read (functions/api/ras/*: mcp-probe, x402-check, supply). One
  // live computation against a buyer-named target (an MCP discovery, one 402-challenge check, one
  // totalSupply read with its proof) and an Ed25519 receipt over the result. Deliberately NOT in
  // PROMO_EXISTING_DATA: this is fresh computation, not a re-serve of data already on file.
  // Payment never changes the result and never writes to the board; a result that is bad news
  // about the target is delivered as found. Verification of the receipt is free (/api/verify).
  ras_fresh_read: {
    id: "ras_fresh_read",
    name: "Self-serve RAS fresh read (issuance)",
    artifact:
      "one card-v0 receipt (surface ras.mcp-probe | ras.x402-check | ras.supply) over one live " +
      "computation, Ed25519 under did:web:csoai.org#board-attestation-1 when the Pages key is present",
    unit: "1 read = 1 named target × 1 point in time",
    sells: "issuance",
    prices: {
      per_read: band(0.02, [0.01, 0.1], "X402_PRICE_RAS_FRESH_READ_USD"),
    },
    rail: "x402",
    notes:
      "ESTIMATE anchored on the request_attestation atom; owner sets the real number via env. " +
      "A read our side could not run (DNS unreadable, RPC down, signer error) is never settled.",
  },

  // SKU — Article 50 marking-evidence pack. One signed card-v0 leaf per output measured: which
  // machine-readable marks C2PA and IPTC metadata methods DETECT in these bytes (C2PA manifest
  // recomputed in the Function; no watermark is read), beside the verbatim Art 50(2) text hash. The
  // Art 99(4) ceiling was dropped from the pack on 2026-09-30 (functions/_lib/art50Law.ts).
  // Point-in-time detection, never a conformity opinion.
  art50_marking_evidence: {
    id: "art50_marking_evidence",
    name: "Article 50 marking evidence (issuance)",
    artifact:
      "one card-v0 leaf, surface art50.marking-evidence, kind csoai.art50.marking-evidence/0.1 — asset sha256, " +
      "C2PA manifest/assertion/data-hash/signature status, IPTC digitalSourceType, watermark statuses (UNCHECKABLE), " +
      "Art 50(2) text hash, scope (C2PA and IPTC metadata only; NOT_DETECTED is not unmarked; CSOAI is a C2PA member), " +
      "unmeasured[]; Ed25519 under did:web:csoai.org#board-attestation-1",
    unit: "1 pack = 1 output (URL or uploaded bytes) × 1 point in time",
    sells: "issuance",
    prices: {
      pack: band(25, [5, 250], "X402_PRICE_ART50_MARKING_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Free preview (?preview=1) returns the same measurement unsigned. The signed pack settles on " +
      "x402 (agent rail) or on a CSOAI LTD GBP invoice (?commissioned_by=<org>&invoice=gbp) — the " +
      "owner invoices; the Function only issues the reference. Never a compliance conclusion.",
  },

  // QUARANTINED PRE-RELEASE — retained only so the unexposed implementation can be fixture-tested.
  // /api/witness returns 503 before payment, and neither /api/x402 nor MCP advertises this SKU.
  // Do not re-expose it until the leaf, signed root, sidecar, Rekor snapshot and OTS proof are
  // committed atomically and the release gate verifies every identifier against the exact bytes.
  witness_hash: {
    id: "witness_hash",
    name: "Witness a digest (attest what you're shown)",
    artifact:
      "one public.notice leaf (csoai.witness.hash/0.1) in the next hourly public root, Ed25519 under " +
      "did:web:csoai.org#board-attestation-1, plus an RFC-3161 timestamp reply over the digest and the " +
      "root's Rekor + OpenTimestamps anchors; queued in WITNESS_KV, read back free at /api/witness/status",
    unit: "1 digest witnessed (1 sha256 × 1 fetched_at)",
    sells: "independent-signature",
    prices: {
      per_digest: band(0.05, [0.02, 0.5], "X402_PRICE_WITNESS_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "QUARANTINED_PRE_RELEASE; unavailable for sale and no payment may be accepted. Hash-only: " +
      "buyer-supplied bytes are hashed and dropped; a URL is fetched once with our UA, " +
      "robots.txt honoured, never past a login/paywall/bot check (UNCHECKABLE, no charge). Existence of " +
      "the digest at the root's as_of — nothing about content, legality or provenance. A self-signed " +
      "card carries no legal presumption. Invoice path for a human deal (owner-decision).",
  },

  // SKU — Provider Document Diff Feed (ASSEMBLY). The signed, timestamped, hash-only record that
  // an AI provider's public document (terms / usage policy / model cards / pricing / safety policy /
  // Article 50 marking statement) changed between two captures. Not reproducible after the fact —
  // you had to have captured it at time T. Recent diffs are free (/api/feeds/provider-diff); the
  // assembled signed historical batch and a bespoke per-partner target list are what is sold.
  // Never sold: a verdict on any change, the content of any page (never captured). See
  // docs/PROVIDER-DIFF-FEED.md.
  provider_diff_feed: {
    id: "provider_diff_feed",
    name: "Provider Document Diff Feed (assembly)",
    artifact:
      "one assembled document: every csoai.diff.provider-terms/0.1 leaf to date (provider, surface, url, " +
      "prev/new normalised sha256, prev/new fetched_at, robots) with its inclusion proof to the signed " +
      "root.json, plus the append-only state; or a bespoke per-partner target list captured on the same method",
    unit: "1 historical batch (all diffs to date) OR 1 partner-year (bespoke target list, daily cadence)",
    sells: "assembly",
    prices: {
      // The batch is assembly of already-public leaves + the durable signature — priced as work, not as facts.
      history_batch: band(25, [10, 250], "X402_PRICE_PROVIDER_DIFF_BATCH_USD"),
      // Design-partner line: a governance/procurement team, insurer or law firm names its own URLs.
      // GBP invoice (owner issues it; an agent never moves funds). Anchor only — an owner decision.
      partner_feed_yr: band(5000, [2500, 25000], "PRICE_PROVIDER_DIFF_PARTNER_YR_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Hash-only by design (no republication of content, no third-party personal-data payload); robots.txt " +
      "honoured; logins/paywalls/anti-bot never bypassed (UNCHECKABLE). A leaf attests that bytes changed " +
      "between two times — nothing about what changed or why. Verify stays free; the leaves stay free.",
  },

  // SKU — Receipts batch (ASSEMBLY). One historical batch of signed card-v0 leaves (the estate's
  // measurement receipts) for a time window, each with its inclusion path and the root(s) that
  // carried it. Recent = the current root, free at /root.json, /cards/, /api/proof?sha=. History is
  // the assembly sold. No settlement-receipt stream exists (/api/receipts/latest is UNPUBLISHED) —
  // this SKU never claims one.
  receipts_batch: {
    id: "receipts_batch",
    name: "Receipts batch (historical, assembly)",
    artifact:
      "one canonical batch document (csoai.receipts.batch/0.1): every card-v0 leaf whose as_of falls in " +
      "[from,to] (≤200 per batch), each with its Merkle inclusion path and the merkle_root(s) that carried " +
      "it, plus the root index for the window and one signed manifest card-v0 (surface receipts.batch) " +
      "citing the batch sha256; Ed25519 under did:web:csoai.org#board-attestation-1 when the Pages key is present",
    unit: "1 batch = 1 time window × ≤200 leaves",
    sells: "assembly",
    prices: {
      per_batch: band(0.1, [0.05, 0.25], "X402_PRICE_RECEIPTS_BATCH_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Free preview (?preview=1) returns count, span, root count and the sha256 of the exact batch bytes " +
      "the paid path returns — so a buyer can verify the deliverable against the preview. Every leaf is " +
      "individually free (/cards/<sha16>.json, /api/proof?sha=); the batch sells assembly across history, " +
      "never a conclusion about any leaf. Invoice path: quote the preview sha256 to contact@csoai.org.",
  },

  // SKU-3 — Enterprise Rail Licence. Metered per issuance/bundle, or annual band + overage.
  enterprise_rail: {
    id: "enterprise_rail",
    name: "Enterprise Rail Licence",
    artifact:
      "an x402-gated API/MCP contract over the same Functions (/api/proof, /api/issue, " +
      "/api/bundle) keyed to the licensee, returning SKU-1/SKU-2 artifacts, plus a recompute SLA",
    unit: "per-call x402 (the $0.02 atom scaled) OR an annual volume band + cadence SLA",
    sells: "throughput-and-cadence",
    prices: {
      base_yr: band(10000, [10000, 50000], "PRICE_RAIL_BASE_YR_USD"),
      // Metered overage above the band settles on the same atom.
      overage_call: band(0.02, [0.02, 0.1], "X402_PRICE_RAIL_OVERAGE_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Licenses throughput + cadence, not an outcome. No seats-as-users; meter on " +
      "issuances/bundles. GUARDRAIL: the licence provides independent measurement of PUBLIC " +
      "artifacts; it never asserts the customer is DORA-/CRA-compliant — that stays the entity's " +
      "and its auditor's call.",
  },

  // ── G5.1 Proof-tier SKUs (product block v0.1) ─────────────────────────────
  // These SKUs match the proof-tier entries in scripts/product_block.py.
  // They gate paid_fields behind x402 settlement; free_fields stay public.
  // Placeholder prices — owner sets real prices after the ceremony anchors
  // the premium tier. See public/interop/sku-manifest.json for the shared
  // manifest that both Python and TypeScript read.

  gspc_behavioural: {
    id: "gspc_behavioural",
    name: "GSPC Behavioural Measurement (proof-tier card fields)",
    artifact:
      "paid_fields from a gspc.behavioural card: accuracy, bank_cites, confidence_interval, " +
      "drift_history — the deep measurement data behind the free preview (model, axis, status)",
    unit: "1 card (subject × axis) — paid_fields only; free_fields are always public",
    sells: "issuance",
    prices: {
      proof: band(0.05, [0.01, 0.25], "X402_PRICE_GSPC_BEHAVIOURAL_USD"),
    },
    rail: "x402",
    notes:
      "Placeholder price. The free preview shows model/axis/status; the full measurement " +
      "(accuracy, bank_cites, confidence_interval, drift_history) settles on x402. "
      + "Post-ceremony pricing.",
  },

  trace_runtime: {
    id: "trace_runtime",
    name: "Runtime Trace (proof-tier card fields)",
    artifact:
      "paid_fields from a trace.runtime card: latency_p50, latency_p99, error_rate, " +
      "token_usage — deep runtime telemetry behind the free preview",
    unit: "1 card (endpoint) — paid_fields only",
    sells: "issuance",
    prices: {
      proof: band(0.01, [0.01, 0.1], "X402_PRICE_TRACE_RUNTIME_USD"),
    },
    rail: "x402",
    notes: "Placeholder price. Post-ceremony pricing.",
  },

  otel_span: {
    id: "otel_span",
    name: "OpenTelemetry Span (proof-tier card fields)",
    artifact:
      "paid_fields from an otel.span card: duration_ms, attributes, events — " +
      "deep span data behind the free preview (trace_id, service, status)",
    unit: "1 card (span) — paid_fields only",
    sells: "issuance",
    prices: {
      proof: band(0.01, [0.01, 0.1], "X402_PRICE_OTEL_SPAN_USD"),
    },
    rail: "x402",
    notes: "Placeholder price. Post-ceremony pricing.",
  },

  // ── Next-Gen Capsule-x402 v2 Doors (Dec 2026 Greatest Hits) ───────────────
  scitt_capsule_v03: {
    id: "scitt_capsule_v03",
    name: "SCITT v0.3 Measurement & Supersession Capsule (issuance)",
    artifact:
      "one card-v0 leaf wrapping a scitt.measurement-capsule/0.3 record: RFC 8785 JCS capsule_id, " +
      "RFC 9162 leaf digest, CCF 32-byte input-length check, source-vs-predecessor supersession lineage, " +
      "and Federal Reserve OP-1881 C92 material-change reopen state; Ed25519 when Pages key is present",
    unit: "1 capsule = 1 subject claim digest × 1 lineage/reopen check",
    sells: "issuance",
    prices: {
      per_capsule: band(1.0, [0.25, 5.0], "X402_PRICE_SCITT_V03_CAPSULE_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Free preview (?preview=1) returns the unsigned capsule evaluation. Registers no transparency " +
      "log entry (/.well-known/scitt-configuration remains NOT_OPERATED). Never a conformity opinion.",
  },

  owasp_asi_capsule: {
    id: "owasp_asi_capsule",
    name: "OWASP ASI & MCP Security Surface Evidence Capsule (issuance)",
    artifact:
      "one card-v0 leaf (surface capsule.owasp-asi) recording deterministic surface observations " +
      "across OWASP Agentic Top 10 (ASI01-ASI10) and OWASP MCP Top 10 (MCP01-MCP10): discovery parity, " +
      "RFC 8785 tool-schema digest, four-role separation, acyclic lineage, dependency staleness and HITL link",
    unit: "1 capsule = 1 public MCP/agent target or posted manifest × 1 point in time",
    sells: "issuance",
    prices: {
      per_target: band(5.0, [1.0, 25.0], "X402_PRICE_OWASP_ASI_CAPSULE_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Read-only discovery or manifest inspection; never calls tools/call and never issues a security " +
      "certification, penetration-test clearance, or grade.",
  },

  hitl_oversight_pack: {
    id: "hitl_oversight_pack",
    name: "EU AI Act Art. 14 Human-in-the-Loop Exception Packet (assembly)",
    artifact:
      "one card-v0 leaf (surface capsule.hitl-oversight) assembling deterministic selective-abstention " +
      "triage, GSPC axis reviewer competency gate references, and any recorded HITL_KV challenge state",
    unit: "1 assembled exception-oversight packet (1 workflow/challenge × 1 axis)",
    sells: "assembly",
    prices: {
      per_pack: band(25.0, [5.0, 250.0], "X402_PRICE_HITL_OVERSIGHT_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Payment buys packet assembly and durable signature regardless of whether the triage or reviewer " +
      "state is HOLD_ESCALATE, PROHIBITED_REFUSED, CHALLENGE_OPEN, or REVIEW_RECORDED. Never sells approval.",
  },

  vis4_warrant_check: {
    id: "vis4_warrant_check",
    name: "VIS4 Four-Role Warrant Boundary & OP-1881 Drift Capsule (issuance)",
    artifact:
      "one card-v0 leaf (surface capsule.vis4-warrant) recording deterministic checks over Identity, " +
      "Authority, Evidence and Oversight role separation, approved-vs-invoked payload digest equality, " +
      "expiry/revocation at effect, post-stop freeze, and OP-1881 upstream model-change drift",
    unit: "1 warrant-boundary diagnostic = 1 four-role tuple × 1 point in time",
    sells: "issuance",
    prices: {
      per_check: band(1.0, [0.25, 10.0], "X402_PRICE_VIS4_WARRANT_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Diagnostic evidence receipt only; execution_authority_granted is always false. Never grants " +
      "production custody or live execution authority.",
  },

  movement_monitoring_plan: {
    id: "movement_monitoring_plan",
    name: "Bounded-Budget Post-Market Monitoring & Cue-Audit Capsule (assembly)",
    artifact:
      "one card-v0 leaf (surface capsule.movement-plan) assembling a deterministic N-surface, B-budget, " +
      "TTL-bounded continuous monitoring schedule comparing round-robin, cue-deadline, cue-audit-fallback " +
      "and sequential SPRT cue-backoff under honest and adversarial/misleading cues",
    unit: "1 post-market monitoring schedule & starvation-bound proof (N surfaces × B budget × TTL)",
    sells: "assembly",
    prices: {
      per_plan: band(2.0, [0.5, 25.0], "X402_PRICE_MOVEMENT_PLAN_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Operationalizes EU AI Act Article 72 post-market monitoring plans and DORA continuous ICT monitoring " +
      "with proven TTL starvation bounds and zero false alerts. Never asserts regulatory compliance.",
  },

  us_state_2027_compliance_capsule: {
    id: "us_state_2027_compliance_capsule",
    name: "US 2027 State AI Transparency, ADMT & 72h Incident Observation Capsule (assembly)",
    artifact:
      "one card-v0 leaf (surface capsule.us-state-2027) assembling deterministic artefact-digest and " +
      "72-hour incident-window observations across California CCPA ADMT, California SB 942 (C2PA/IPTC), " +
      "Colorado SB 26-189, New York RAISE Act, and Illinois SB 315",
    unit: "1 US multi-state observation packet = 1 system identifier × selected 2027 state regimes",
    sells: "assembly",
    prices: {
      per_pack: band(25.0, [5.0, 250.0], "X402_PRICE_US_STATE_2027_USD"),
    },
    rail: "x402-or-invoice",
    notes:
      "Payment buys deterministic digest assembly and durable signature regardless of whether controls " +
      "are missing or overdue. Never legal advice, a statutory opinion, or a grade.",
  },
};

/** The doctrine invariants, carried as data so an API surface can echo them verbatim. */
export const INVARIANTS = {
  board_is_free: "GET /api/gspc and /verify are free forever; no SKU gates them.",
  never_a_grade:
    "No SKU sells a grade, a score, a pass/fail verdict, or a certificate of conformity.",
  measurement_not_certification:
    "CSOAI is an independent measurement body (CSOAI LTD, UK 16939677). It issues measurements " +
    "and signed attestations, never certificates of conformity.",
  recomputable_for_free:
    "Every artifact a SKU delivers is independently recomputable; the buyer pays for issuance, " +
    "assembly, and a durable independent signature — not for the answer.",
  no_public_price: "These price atoms never appear on the free board; they surface only in an x402 402 challenge.",
} as const;

/**
 * assertNoSaleOfGrade — load-time guard. Makes "sell a grade" un-representable: every SKU's
 * `sells` must be on the allow-list, so no future edit can quietly add a grade-selling SKU
 * without this throwing at import (and taking every metered endpoint down with it — fail-closed
 * on doctrine, not just on payment).
 */
export function assertNoSaleOfGrade(): void {
  for (const [key, sku] of Object.entries(SKUS)) {
    if (!ALLOWED_SELLABLES.has(sku.sells)) {
      throw new Error(
        `SKU '${key}' declares sells='${sku.sells}', which is not an allowed sellable ` +
          `(${[...ALLOWED_SELLABLES].join(", ")}). A grade/score/verdict is never sold.`,
      );
    }
  }
}
assertNoSaleOfGrade();

/**
 * usdToAtomic — convert a USD price into the atomic string x402 `maxAmountRequired` expects,
 * on the assumption of a 1:1 USDC peg. Uses the asset's declared decimals. Returned as a string
 * because x402 encodes atomic amounts as decimal strings (and JS numbers cannot hold big values).
 */
export function usdToAtomic(usd: number, decimals: number = USDC_BASE.decimals): string {
  if (!Number.isFinite(usd) || usd < 0) throw new Error(`usdToAtomic: bad usd '${usd}'`);
  // Do the scaling in integer cents-of-atomic space to avoid float drift.
  const scaled = Math.round(usd * 10 ** decimals);
  return String(scaled);
}

/**
 * resolvePriceUsd — the price the metering should charge for a SKU tier, honouring an owner's
 * env override. `env[band.env_override]` (a string, as Cloudflare passes it) wins over the
 * ESTIMATE default. Unknown sku/tier throws (a caller asking for a price that does not exist is
 * a bug, not a free grant).
 */
export function resolvePriceUsd(
  skuId: string,
  tier: string,
  env: Record<string, string | undefined> = {},
): number {
  const sku = SKUS[skuId];
  if (!sku) throw new Error(`resolvePriceUsd: unknown sku '${skuId}'`);
  const b = sku.prices[tier];
  if (!b) throw new Error(`resolvePriceUsd: unknown tier '${tier}' for sku '${skuId}'`);
  const override = env[b.env_override];
  if (override != null && override !== "") {
    const n = Number(override);
    if (Number.isFinite(n) && n >= 0) return n;
  }
  return b.usd;
}
