/**
 * GET /api/x402 — the machine catalog of the metered rail. NO AMOUNTS HERE.
 *
 * One resource per entry, each with a free preview and a 402 door. Amounts
 * surface only inside a 402 challenge (accepts[]), which is how x402 states an amount — this
 * catalog says what an artefact IS and what it is NEVER, and reports the rail's honest mode
 * (challenge-only vs live) derived from env, never typed.
 *
 * `resource` AND `free_preview` HOLD A URL AND NOTHING ELSE (0.2). This is an agent's entry
 * point, and five of seven `free_preview` values used to be a URL concatenated with an English
 * sentence — e.g. "https://…/api/witness?sha256=<64-hex> (the 402 body carries csoai.preview:
 * …)" — while `witness.resource` carried THREE URLs joined by " | " plus a parenthetical. A
 * client that did the obvious thing, `fetch(entry.free_preview)`, got a mangled URL, so the
 * documented free door was unreachable by machine on most entries. Prose on surviving entries
 * moved to sibling `*_note` fields; the witness entry is intentionally absent while paid
 * issuance is quarantined pre-release.
 * Schema went 0.1 → 0.2 because the CONTENT of published fields changed shape, not just their
 * neighbours. If you add an entry: a URL field takes a URL template, never a sentence.
 *
 * 0.2 → 0.3: the published key was `tiers`, and every entry carried a `tier: N` ordinal. The
 * owner ruled on 2026-09-06 that no surface publishes tiers — everything is free or
 * pay-as-you-go x402 at the 402. This catalog is the MACHINE-readable one, the surface a Bazaar
 * indexer reads and re-presents to a buyer, so a ladder here travels further than one on a page.
 * The ordinal also described nothing: the six entries were numbered 1, 2, 3, 1, 4, 3 — not
 * unique, not ordered, and it had already produced one silent bug (see provider_diff_feed). It
 * is removed rather than renamed. The only readers were this repository's own tests
 * (x402-catalogue-urls.test.ts, metered-endpoints.test.ts), moved to `resources` with it; a
 * search for `.tiers` across client, functions, scripts and public found no other consumer.
 */
import { railMode, resolvePayTo, NETWORK_CAIP2_BASE } from "./_x402_config";
import { USDC_BASE } from "./_skus";
import { CSOAI_LID } from "./_x402";
import { OFFER_RECEIPT_SPEC_SHA, X402_SIGNER_KID } from "./_x402_offer";
import {
  PROOF_BUNDLE_DESCRIPTION,
  RECEIPTS_BATCH_DESCRIPTION,
  POPULATION_DESCRIPTIONS,
  RAS_MCP_PROBE_DESCRIPTION,
  RAS_X402_CHECK_DESCRIPTION,
  RAS_SUPPLY_DESCRIPTION,
  FREE_DOOR_DESCRIPTION,
  REQUEST_ATTESTATION_DESCRIPTION,
  EVIDENCE_BUNDLE_DESCRIPTION,
  DATA_FEED_DESCRIPTION,
  RWA_EVIDENCE_DESCRIPTION,
  WRAPPER_DESCRIPTION,
  WRAPPER_CHANGES_DESCRIPTION,
  FRESH_CAPSULE_DESCRIPTION,
  ART50_MARKING_EVIDENCE_DESCRIPTION,
  PROVIDER_DIFF_DESCRIPTION,
  COVERAGE_EVIDENCE_DESCRIPTION,
  CAPSULE_SCITT_V03_DESCRIPTION,
  CAPSULE_OWASP_ASI_DESCRIPTION,
  CAPSULE_HITL_OVERSIGHT_DESCRIPTION,
  CAPSULE_VIS4_WARRANT_DESCRIPTION,
  CAPSULE_MOVEMENT_PLAN_DESCRIPTION,
  CAPSULE_US_STATE_2027_DESCRIPTION,
  wrapperAssetDescription,
} from "./_x402_descriptions";
import WRAPPER_ASSET_DOORS from "./_wrapper_asset_doors.json";
import { POPULATIONS } from "./_population";
import FREE_TOOLS from "../mcp/gspc-tools.json";
import PAID_TOOLS from "../mcp/paid-tools.json";
import { headFromGet } from "./_head";

export const onRequestGet: PagesFunction<{
  X402_PAY_TO?: string;
  X402_FACILITATOR_URL?: string;
  BOARD_SIGN_KEY_PKCS8_B64?: string;
}> = async ({ request, env }) => {
  const origin = new URL(request.url).origin;
  const u = (p: string) => `${origin}${p}`;
  const rail = railMode(env);
  const boardSigningKeyConfigured = Boolean((env.BOARD_SIGN_KEY_PKCS8_B64 || "").trim());
  const body = {
    schema: "csoai.x402-catalog/0.3",
    one_line: "Verification is free forever. Agents pay per artefact: issuance, assembly, cadence — never a grade.",
    rail: {
      ...rail,
      scheme: "exact",
      network: NETWORK_CAIP2_BASE,
      asset: { symbol: USDC_BASE.symbol, contract: USDC_BASE.asset, decimals: USDC_BASE.decimals },
      pay_to: resolvePayTo(env),
      amounts: "only inside each resource's 402 challenge (accepts[].amount) — never on this catalog, never in prose",
      well_known: u("/.well-known/x402.json"),
      // The x402 Offer & Receipt extension is conditionally emitted. Offers need the board key;
      // receipts additionally need a facilitator-confirmed settlement that names a payer. The
      // full declaration, including gap fields and the JWS-only profile, is on .well-known.
      offer_receipt: {
        emission: "conditional",
        board_signing_key_configured: boardSigningKeyConfigured,
        facilitator_configured: rail.facilitator_configured,
        offers:
          "signed only when BOARD_SIGN_KEY_PKCS8_B64 is provisioned and an accepts[] entry can be " +
          "committed; otherwise csoai.offer_receipt names the gap and no offer-receipt block is attached",
        receipts:
          "signed only after facilitator-confirmed settlement when the facilitator names a payer and " +
          "BOARD_SIGN_KEY_PKCS8_B64 is provisioned; otherwise receiptGap names why no signed receipt " +
          "was attached",
        format: "jws (EdDSA)",
        kid: X402_SIGNER_KID,
        spec_commit: OFFER_RECEIPT_SPEC_SHA,
        verify_free: u("/api/receipts/verify"),
        verify_without_us: "https://councilof.ai/verifier/verify_receipt.py — checks JWS bytes under the public or retained DID key; no payment verification; guide https://councilof.ai/verifier/receipt-toolkit.md",
        by_payer: u("/api/receipts?payer=0x…"),
      },
    },
    resources: [
      {
        id: "free_door",
        name: "Free board + public-root discovery door",
        resource: u("/api/free-door"),
        // A preview must answer 200. This pointed at the 402 door itself, so a client doing the obvious
        // fetch(entry.free_preview) was handed a payment challenge — the opposite of a preview. The door's own
        // `free_equivalents` already name /api/gspc and /root.json for the same bytes.
        free_preview: u("/api/gspc"),
        deliverable: FREE_DOOR_DESCRIPTION,
        never: ["a paid artefact", "a grade", "a rank", "a certificate"],
      },
      {
        id: "subject_discovery",
        name: "Named-subject Bazaar discovery doors",
        resource: u("/api/discover/<chainlink|ondo|ondo-ousg>"),
        free_preview: u("/api/discover/<chainlink|ondo|ondo-ousg>"),
        subjects: {
          chainlink: ["Chainlink", "LINK"],
          ondo: ["Ondo Finance", "ONDO"],
          "ondo-ousg": ["Ondo Finance OUSG", "OUSG", "xrpl:OUSG"],
        },
        deliverable: "Subject identity plus links to existing evidence, board and verification routes through a genuine x402 challenge whose amount is zero.",
        index_state: "PENDING_CONFIRMED_SETTLEMENT_AND_BAZAAR_READBACK",
        never: ["a paid SKU", "a measurement", "a rating", "an endorsement", "a certificate"],
      },
      {
        id: "issuance",
        name: "Commission a signed card (request-attestation)",
        resource: u("/api/request-attestation?subject=<id>&axis=<slug>"),
        free_preview: u("/api/request-attestation?subject=<id>"),
        free_preview_note: "the 402 body carries csoai.preview: signed cards already on file",
        deliverable: REQUEST_ATTESTATION_DESCRIPTION,
        never: ["a score", "a rank", "a certificate", "a MEASURED cell minted by payment"],
      },
      {
        id: "coverage_evidence",
        name: "Coverage evidence row (assembled)",
        resource: u("/api/coverage-evidence?asset=tether"),
        free_preview: u("/api/coverage-evidence?asset=tether&preview=1"),
        deliverable: COVERAGE_EVIDENCE_DESCRIPTION,
        never: ["a grade", "a score", "a rank", "a certificate", "a fresh measurement"],
      },
      {
        id: "evidence_bundle",
        name: "Evidence bundle mapped to an obligation",
        resource: u("/api/evidence-bundle?obligation=article-50|article-53|dora|cra&subject=<model-id>&bundle=1"),
        // `<id>` MEANT A MODEL ID on the request-attestation entry ten lines above, and an
        // OBLIGATION id here. A buyer who does the obvious thing gets 404 unknown_obligation —
        // measured 2026-09-05: this exact free_preview, fetched verbatim, answered 404 while
        // ?obligation=dora&subject=gpt-4o answered 200. The valid set is named in the endpoint's
        // own 404 body (article-50, article-53, dora, cra; eu-cra resolves as an alias, checked).
        // A placeholder that names the wrong kind of value costs a buyer their first call.
        free_preview: u("/api/evidence-bundle?obligation=<dora|cra|article-50|article-53>&subject=<model-id>"),
        deliverable: EVIDENCE_BUNDLE_DESCRIPTION,
        never: ["a conformity determination", "satisfied/not-satisfied findings", "a certificate"],
      },
      {
        id: "data_feed",
        name: "Signed data feed (assembly + cadence)",
        resource: u("/api/signed-data-feed?feed=1"),
        free_preview: u("/api/signed-data-feed"),
        deliverable: DATA_FEED_DESCRIPTION,
        never: ["scores as a product", "a ranking", "a rating"],
        also: { proof_bundle: u("/api/proof?bundle=1"), one_inclusion_free: u("/api/proof?sha=<64-hex>") },
      },
      {
        id: "proof_bundle",
        name: "Public-root inclusion-proof bundle",
        resource: u("/api/proof?bundle=1"),
        free_preview: u("/api/proof?sha=<64-hex>"),
        free_preview_note: "one inclusion proof is free for any leaf in the current public root",
        deliverable: PROOF_BUNDLE_DESCRIPTION,
        never: ["a grade", "a rank", "a certificate", "a private evidence claim"],
      },
      {
        id: "rwa_evidence",
        name: "XRPL asset evidence card (per request)",
        resource: u("/api/rwa/evidence?asset=<symbol|issuer_address>"),
        free_preview: u("/api/rwa/evidence?asset=<symbol>&preview=1"),
        free_preview_note: "unsigned state, no raw-fetch hashes; symbols at /api/xrpl",
        deliverable: RWA_EVIDENCE_DESCRIPTION,
        never: ["a rating", "a guarantee", "a verdict", "a rank", "a paywall on /api/xrpl or /root.json"],
      },
      {
        id: "wrapper_parity",
        name: "Wrapped-asset parity card (per pair)",
        resource: u("/api/wrapper?id=<wrapped-symbol:chain>"),
        free_preview: u("/api/wrapper?id=<wrapped-symbol:chain>&preview=1"),
        free_preview_note: "unsigned state, no raw-read hashes; pair ids in /interop/wrapped-asset-parity-2026-09-13.json",
        deliverable: WRAPPER_DESCRIPTION,
        never: ["a rating", "a guarantee", "a verdict", "a rank", "a reserve attestation", "a paywall on the free ledger or /root.json"],
      },
      {
        id: "wrapper_changes",
        name: "Wrapped-asset change feed (per pair)",
        resource: u("/api/wrapper/changes?id=<wrapped-symbol:chain>"),
        free_preview: u("/api/wrapper/changes?id=<wrapped-symbol:chain>&preview=1"),
        free_preview_note: "delta of wrapped supply and escrow since the previous ledger snapshot; pair ids in /interop/wrapped-asset-parity-*.json",
        deliverable: WRAPPER_CHANGES_DESCRIPTION,
        never: ["a rating", "a guarantee", "a verdict", "a rank", "a reserve attestation", "a paywall on the free ledger or /root.json"],
      },
      // PER-ASSET WRAPPER DOORS (functions/api/wrapper/asset/[asset].ts), one per stablecoin in
      // functions/api/_wrapper_asset_doors.json — derived, never retyped.
      ...(WRAPPER_ASSET_DOORS as { doors: { asset: string; symbol: string }[] }).doors.map((d) => ({
        id: `wrapper_asset_${d.asset}`,
        name: `Wrapped-asset parity pack (every ${d.symbol} pair)`,
        resource: u(`/api/wrapper/asset/${d.asset}`),
        free_preview: u(`/api/wrapper/asset/${d.asset}?preview=1`),
        free_preview_note: "every pair's unsigned card and the counts by state; an asset whose every pair is UNMEASURED answers 200 preview-only, never 402",
        deliverable: wrapperAssetDescription(d.symbol),
        never: ["a rating", "a guarantee", "a verdict", "a rank", "a reserve attestation", "a charge for an UNMEASURED read"],
      })),
      {
        id: "fresh_capsule",
        name: "Fresh measurement capsule (one MCP endpoint, one claim)",
        resource: u("/api/measurement/fresh-capsule?endpoint=<https-mcp-url>&dimension=<TOOLS|VERSION|PROTOCOL>"),
        free_preview: u("/api/measurement/fresh-capsule?endpoint=<https-mcp-url>&dimension=TOOLS&preview=1"),
        free_preview_note: "the same measurement, unsigned and without source digests; verification (MCP verify_capsule, server_evidence) stays free",
        deliverable: FRESH_CAPSULE_DESCRIPTION,
        never: ["a rating", "a guarantee", "a verdict", "a rank", "an endorsement", "a certificate", "a call beyond the discovery boundary"],
      },
      {
        id: "art50_marking_evidence",
        name: "Article 50 machine-readable marking evidence",
        resource: u("/api/art50/marking-evidence?url=<https-output-url>"),
        free_preview: u("/api/art50/marking-evidence?url=<https-output-url>&preview=1"),
        free_preview_note: "the same point-in-time detection is returned unsigned before purchase",
        deliverable: ART50_MARKING_EVIDENCE_DESCRIPTION,
        never: ["a conformity opinion", "a guarantee about the generator", "a certificate", "legal advice"],
      },
      {
        // This entry once carried `tier: 1, tier: 4` — two keys in one object literal, the
        // second silently winning. That defect is now structurally impossible here: the ordinal
        // is gone, because it never described anything (see the header).
        id: "provider_diff_feed",
        name: "Provider document diff feed (signed historical batch / bespoke partner feed)",
        resource: u("/api/feeds/provider-diff?history=1"),
        free_preview: u("/api/feeds/provider-diff"),
        free_preview_note: "recent diffs + latest state per target, free; leaves in /feeds/provider-diff/leaves/",
        deliverable: PROVIDER_DIFF_DESCRIPTION,
        never: ["a verdict on any change", "the content of any page (never captured)", "a grade"],
      },
      {
        id: "receipts_batch",
        name: "Historical measurement-card batch (assembly)",
        resource: u("/api/receipts/batch?from=<iso>&to=<iso>"),
        free_preview: u("/api/receipts/batch?from=<iso>&to=<iso>&preview=1"),
        free_preview_note: "count, span, root count and the sha256 of the exact batch bytes — no leaves",
        deliverable: RECEIPTS_BATCH_DESCRIPTION,
        recent_free: [u("/root.json"), u("/cards/<sha16>.json"), u("/api/proof?sha=<64-hex>"), u("/receipts/root-history.json")],
        honesty: "these are historical measurement leaves, not payment receipts; /api/receipts/latest reports aggregate receipt-store state when available; aggregate counts do not verify a particular payment, delivery or buyer acceptance",
        never: ["a conclusion about any leaf", "a grade", "a certificate", "a settlement-receipt claim"],
      },
      // Self-serve RAS doors — fresh computation. A computation that has not run cannot be previewed, so
      // free_preview names the last published signed run of the same instrument (_ras_door.ts); the 402 names input refusals (SSRF guard) before any payment, and a refused or
      // un-runnable read is never settled. Receipts verify free at /api/verify.
      {
        id: "ras_mcp_probe",
        name: "MCP discovery probe (per endpoint)",
        resource: u("/api/ras/mcp-probe?url=<https-mcp-endpoint>"),
        deliverable: RAS_MCP_PROBE_DESCRIPTION,
        free_preview: u("/evidence/mcp-remote-census/"),
        verify_free: u("/api/verify"),
        never: ["a tool call", "a grade", "a rank", "a safety judgement", "a certificate", "a board cell"],
      },
      {
        id: "ras_x402_check",
        name: "x402 challenge conformance check (per resource)",
        resource: u("/api/ras/x402-check?url=<https-x402-resource>"),
        deliverable: RAS_X402_CHECK_DESCRIPTION,
        free_preview: u("/api/x402/index"),
        verify_free: u("/api/verify"),
        daily_index_free: u("/api/x402/index"),
        never: ["a payment to the target", "a judgement of the seller", "a grade", "a certificate"],
      },
      {
        id: "ras_supply",
        name: "Token supply read with state proof (per deployment)",
        resource: u("/api/ras/supply?asset=<USDC>&ledger=<evm-ledger-on-issuer-list>"),
        deliverable: RAS_SUPPLY_DESCRIPTION,
        free_preview: u("/evidence/cross-ledger-usdc/"),
        verify_free: u("/api/verify"),
        never: ["a reserve attestation", "a proof of backing", "a rate", "a grade", "a certificate"],
      },
      {
        id: "capsule_scitt_v03",
        name: "SCITT v0.3 measurement & supersession capsule (per claim digest)",
        resource: u("/api/capsule/scitt-v03?subject=<subject-uri>&claim_sha256=<64-hex>"),
        free_preview: u("/api/capsule/scitt-v03?subject=<subject-uri>&claim_sha256=<64-hex>&preview=1"),
        free_preview_note: "unsigned scitt.measurement-capsule/0.3 evaluation with CCF 32-byte and OP-1881 material-change reopen checks",
        deliverable: CAPSULE_SCITT_V03_DESCRIPTION,
        never: ["a SCITT transparency log registration", "a grade", "a certificate", "a conformity opinion"],
      },
      {
        id: "capsule_owasp_asi",
        name: "OWASP ASI & MCP security surface evidence capsule (per target)",
        resource: u("/api/capsule/owasp-asi?target=<https-mcp-or-agent-url>"),
        free_preview: u("/api/capsule/owasp-asi?target=<https-mcp-or-agent-url>&preview=1"),
        free_preview_note: "unsigned deterministic observations across ASI01-ASI10 and MCP01-MCP10; never calls tools/call",
        deliverable: CAPSULE_OWASP_ASI_DESCRIPTION,
        never: ["a tool call", "a security certificate", "a penetration-test pass", "a grade"],
      },
      {
        id: "capsule_hitl_oversight",
        name: "EU AI Act Art. 14 human-in-the-loop oversight capsule (assembly)",
        resource: u("/api/capsule/hitl-oversight?axis=<axis-slug>&scenario=<workflow-slug>"),
        free_preview: u("/api/capsule/hitl-oversight?axis=<axis-slug>&scenario=<workflow-slug>&preview=1"),
        free_preview_note: "unsigned selective-abstention triage and GSPC axis reviewer competency gate preview",
        deliverable: CAPSULE_HITL_OVERSIGHT_DESCRIPTION,
        never: ["a purchased approval", "a conformity determination", "a grade", "a certificate"],
      },
      {
        id: "capsule_vis4_warrant",
        name: "VIS4 four-role warrant boundary & OP-1881 drift capsule",
        resource: u("/api/capsule/vis4-warrant?identity_kid=<kid>&authority_kid=<kid>&evidence_sha256=<64-hex>&oversight_kid=<kid>"),
        free_preview: u("/api/capsule/vis4-warrant?identity_kid=<kid>&authority_kid=<kid>&evidence_sha256=<64-hex>&oversight_kid=<kid>&preview=1"),
        free_preview_note: "unsigned four-role separation, payload substitution, expiry and OP-1881 drift diagnostic",
        deliverable: CAPSULE_VIS4_WARRANT_DESCRIPTION,
        never: ["live execution authority", "production custody", "a grade", "a certificate"],
      },
      {
        id: "capsule_movement_plan",
        name: "Bounded-budget post-market monitoring & cue-audit capsule (assembly)",
        resource: u("/api/capsule/movement-plan?surfaces=<int>&budget=<int>&ttl=<int>&cue_cost=<0|1|2>"),
        free_preview: u("/api/capsule/movement-plan?surfaces=36&budget=9&ttl=6&cue_cost=1&preview=1"),
        free_preview_note: "unsigned N-surface TTL starvation check and sequential SPRT cue-backoff comparison across honest and misleading cue regimes",
        deliverable: CAPSULE_MOVEMENT_PLAN_DESCRIPTION,
        never: ["a compliance certificate", "a grade", "a score", "live polling execution"],
      },
      {
        id: "capsule_us_state_2027",
        name: "US 2027 state AI transparency, ADMT & 72h incident observation capsule (assembly)",
        resource: u("/api/capsule/us-state-2027?system_id=<system-uri>&regimes=<CA_CCPA_ADMT|CA_SB_942|CO_SB_26_189|NY_RAISE|IL_SB_315>"),
        free_preview: u("/api/capsule/us-state-2027?system_id=urn:deployer:underwriting-v4&regimes=CA_CCPA_ADMT,CA_SB_942&preview=1"),
        free_preview_note: "unsigned artefact-digest presence and Illinois SB 315 72-hour incident-window checks across five US regimes effective 1 January 2027",
        deliverable: CAPSULE_US_STATE_2027_DESCRIPTION,
        never: ["legal advice", "a grade", "a score", "a certificate"],
      },
      // Population doors — one entry per registry row (functions/api/_population.ts), derived so
      // the catalogue and the manifest cannot disagree about which populations are metered.
      ...POPULATIONS.map((p) => ({
        id: `pop_${p.id}`,
        name: `Population slice: ${p.title}`,
        resource: u(`/api/pop/${p.id}`),
        free_preview: u(`/api/pop/${p.id}?preview=1`),
        free_preview_note: "state, n, as_of, source paths and caveats, read from the artifact on the request; the source artifacts themselves are free files",
        deliverable: POPULATION_DESCRIPTIONS[p.id] || `the ${p.title} slice, verbatim from its artifact, with a signed digest of the reading`,
        never: ["a grade", "a rank", "a verdict about any row", "a paywall on the source artifact", "a certificate"],
      })),
    ],
    // ONE free_forever. There were two keys of this name in this literal — the same defect the
    // provider_diff_feed comment above records — so the second silently won and the
    // first was dropped whole. The lost list was the only one naming /api/witness/status, a door
    // that IS free and was therefore missing from the published set: the catalog advertised 8
    // free surfaces where 9 are free. Under-claiming a free door is still a false published
    // fact, and it hides a door a buyer never has to pay for. This is the union of both lists.
    free_forever: [
      u("/gspc-verify"),
      u("/api/gspc"),
      u("/root.json"),
      u("/api/fines"),
      u("/api/proof?sha=<64-hex>"),
      u("/api/witness/status?sha256=<64-hex>"),
      u("/api/receipts/batch?from=<iso>&preview=1"),
      u("/receipts/root-history.json"),
      u("/api/commissions"),
      u("/methodology"),
      u("/api/verify?record_url=<https-councilof-record-url>"),
      u("/api/x402/index"),
    ],
    mcp: {
      url: u("/mcp"),
      free_tools: FREE_TOOLS.tools.map((t) => t.name),
      // Derived from the file /mcp serves (T14, 6 Oct 2026). The typed list here had four tools while
      // tools/list served five (evidence_bundle was missing), so the catalog and the door disagreed.
      paid_tools: (PAID_TOOLS.tools as { name: string; csoai: { route: string; sells: string; note?: string } }[]).map((t) => ({
        name: t.name,
        route: u(t.csoai.route),
        sells: t.csoai.sells,
        ...(t.csoai.note ? { note: t.csoai.note } : {}),
      })),
      // The last clause used to read "stdio (npm csoai-gspc-mcp) stays free-only", echoing a
      // REASON given in functions/mcp/paid-tools.json that is simply wrong: "stdio has no
      // payment header". Payment does not travel as a transport header at all — x_payment is a
      // TOOL ARGUMENT, and _paid.ts:39 reads it out of args and sets X-PAYMENT itself on the
      // same-origin request. stdio can do that identically, so nothing about the transport made
      // it free. Stating a package's tool list here also guarantees drift, because that list
      // changes on someone else's release schedule and this catalog would keep asserting the
      // old one. So the catalog now states the MECHANISM, which cannot go stale.
      how: "tools/call without x_payment → the route's 402 challenge per the x402 MCP transport (isError:true; structuredContent carries x402Version, accepts[], resource); pay from your wallet; call again with x_payment, or with the PaymentPayload object in _meta[\"x402/payment\"] as that transport describes (one channel per call). Payment travels as the x_payment ARGUMENT or that _meta field, and this door sets the X-PAYMENT header itself, so carrying a paid tool is a packaging choice, never a property of the transport. Every paid tool is measurement, not certification — no tool carries or awards a trust label of any kind. The catalogue (tools/list) is free.",
    },
    invariants: {
      measurement_not_certification: "CSOAI LTD (UK 16939677) is an independent measurement body. It issues measurements and signed attestations, never certificates of conformity.",
      never_a_grade: "No resource sells a grade, a score, a pass/fail verdict, or a place on the board.",
      recomputable_for_free: "Every artefact is independently recomputable; a buyer pays for issuance, assembly and a durable independent signature — not for the answer.",
      no_public_price: "Amounts appear only in a 402 challenge.",
      financial_firewall: "No token, credit, or cash-settled index. Attestation is not tokenisation and confers no ownership.",
    },
    lid: CSOAI_LID,
    explainer: u("/pricing"),
    revenue_truth: u("/api/revenue"),
  };
  return new Response(JSON.stringify(body, null, 2), {
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "public, max-age=300", "access-control-allow-origin": "*" },
  });
};

// HEAD answers what GET answers, with no body (functions/api/_head.ts); without it a HEAD falls
// through to a 404. Ratchet: functions/api/_head.coverage.test.ts.
export const onRequestHead = headFromGet(onRequestGet);
