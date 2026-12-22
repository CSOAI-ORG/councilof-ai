import { OBLIGATION_KEYWORDS, matchesAnyEvidenceKeyword } from "../_lib/obligation-keywords.mjs";

// functions/api/_obligations.ts — the obligation map SKU-2 (evidence bundle) assembles against.
//
// The Pages Function, OSCAL generator and freshness gate share one canonical keyword map and
// token/phrase matcher from functions/_lib/obligation-keywords.mjs. A card is "relevant-to" an
// obligation when its subject/surface/tags carry one of
// the obligation's keywords. Relevance is NEVER a determination: the bundle attaches cards as
// OSCAL observations, never as satisfied/not-satisfied findings.

export type Obligation = {
  id: string;
  control_id: string;
  title: string;
  obligation: string;
  regulator: string;
  /** Statutory maximum as a working anchor; counsel_confirmed says whether counsel signed it off. */
  statutory_maximum: string;
  keywords: readonly string[];
  existing_pack: string | null;
  counsel_confirmed: boolean;
  honesty: string | null;
  /**
   * Stamped on every output for this obligation while counsel has not reviewed its wording (master plugin
   * plan 2026-09-30: Article 53 is neutral evidence description only until counsel reads it).
   */
  review_note: string | null;
};

export const OBLIGATIONS: Record<string, Obligation> = {
  "article-50": {
    id: "article-50",
    control_id: "EU-AI-ACT-50",
    title: "EU AI Act Article 50 — transparency & marking of AI-generated content",
    obligation: "Article 50 — provider transparency + synthetic-content marking (machine-readable & detectable)",
    regulator: "eu-ai-act",
    statutory_maximum:
      "up to €15,000,000 or 3% of worldwide annual turnover, whichever is higher (EU AI Act Art 99(4)(g)); for SMEs (Art 99(6)) " +
      "and SMCs (Art 99(6a), inserted by Reg (EU) 2026/1744) whichever is lower — confirm exact figure with counsel",
    // No bare "disclosure" / "transparency" (2026-09-30): "disclosure" alone pulled 80 of the 93
    // cards an obligation-wide request returned — 60 "GSPC custody-disclosure UNMEASURED coverage"
    // notices and 20 bank / stablecoin disclosure-page cards, none about Article 50. Every card left
    // (13 on the 2026-09-30 corpus) carries art50 / marking in its own subject or tags.
    keywords: OBLIGATION_KEYWORDS["article-50"],
    existing_pack: "/packs/eu-article-50",
    counsel_confirmed: true,
    honesty: null,
    review_note: null,
  },
  "article-53": {
    id: "article-53",
    control_id: "EU-AI-ACT-53",
    title: "EU AI Act Article 53 — GPAI model provider obligations (technical documentation, downstream information, copyright policy, training-content summary)",
    obligation:
      "Article 53(1)(a)–(d) — GPAI provider documentation + downstream-provider information; in force since 2 August 2025 (Art 113)",
    regulator: "eu-ai-act",
    statutory_maximum:
      "up to €15,000,000 or 3% of worldwide annual turnover (EU AI Act Art 101 for GPAI providers) — confirm with counsel",
    keywords: OBLIGATION_KEYWORDS["article-53"],
    existing_pack: "/gpai-evidence",
    counsel_confirmed: false,
    honesty:
      "Art 53 evidence is independent third-party MEASUREMENT of a public model's behaviour, mapped to the " +
      "documentation duties. It is not the provider's technical documentation and never a conformity mark. " +
      "Obligation text confirmed against Reg (EU) 2024/1689 Art 53; penalty magnitude is counsel-pending.",
    review_note: "Evidence for review, not a legal determination. Counsel review of the Article 53 wording is pending.",
  },
  dora: {
    id: "dora",
    control_id: "DORA-28-30",
    title: "DORA Art. 28-30 — ICT third-party risk oversight + Register of Information",
    obligation:
      "DORA Art. 28-30 — ICT third-party oversight of an AI vendor's public model; feeds the financial entity's Register of Information",
    regulator: "eu-dora",
    statutory_maximum: "DORA supervisory / enforcement measures — magnitude to be confirmed with counsel",
    keywords: OBLIGATION_KEYWORDS.dora,
    existing_pack: null,
    counsel_confirmed: false,
    honesty:
      "DORA is NOT yet in the axis↔regulator crosswalk. This bundle maps SKU-1 signed measurement " +
      "cards of the PUBLIC model into a Register-of-Information-shaped OSCAL file. The Art.28-30 " +
      "obligation text and any penalty magnitude must be confirmed by regulatory counsel before " +
      "this appears in a customer quote.",
    review_note: null,
  },
  cra: {
    id: "cra",
    control_id: "CRA-ESSENTIAL",
    title: "Cyber Resilience Act — essential requirements + vulnerability handling for a product's AI digital element",
    obligation:
      "CRA essential requirements + vulnerability/drift evidence for the embedded public model (technical documentation)",
    regulator: "eu-cra",
    statutory_maximum: "CRA administrative fines — magnitude to be confirmed with counsel",
    keywords: OBLIGATION_KEYWORDS.cra,
    existing_pack: "/cra-readiness",
    counsel_confirmed: false,
    honesty:
      "CRA is a PIPELINE product (longer cycle) and is NOT in the crosswalk. This bundle assembles " +
      "behaviour + drift-recompute cards; the essential-requirements text and penalty magnitudes are " +
      "counsel-pending. Do not present as a conformity file.",
    review_note: null,
  },
};

/** Aliases a buyer might type ("art50", "EU AI Act Art 53", "gpai", "eu-dora"). Canonical id or null. */
export function resolveObligation(raw: string): Obligation | null {
  const k = (raw || "").trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  if (!k) return null;
  if (OBLIGATIONS[k]) return OBLIGATIONS[k];
  const art = k.match(/(?:^|-)(?:article|art)-?(50|53)(?:-|$)/);
  if (art) return OBLIGATIONS[`article-${art[1]}`];
  if (/(?:^|-)gpai(?:-|$)/.test(k)) return OBLIGATIONS["article-53"];
  if (/(?:^|-)dora(?:-|$)/.test(k)) return OBLIGATIONS.dora;
  if (/(?:^|-)cra(?:-|$)/.test(k)) return OBLIGATIONS.cra;
  return null;
}

export type CardLite = {
  sha256: string;
  subject: string;
  surface: string;
  tags: string[];
  did: string | null;
  as_of: string | null;
  proof_len: number;
};

/** Canonical token/phrase relevance rule shared with the generator and freshness gate. */
export function isRelevant(card: CardLite, subject: string, ob: Obligation): boolean {
  const subj = (subject || "").trim().toLowerCase();
  const hay = `${card.subject} ${card.surface} ${card.tags.join(" ")}`.toLowerCase();
  // An ABSENT subject is no constraint, not a constraint nothing satisfies. This read `: false`
  // and was &&-ed, so a request naming an obligation but no subject rejected every card in the
  // corpus — measured 2026-09-05: /api/evidence-bundle?obligation=article-50 returned
  // relevant_signed_cards 0 against a corpus of 1039, while adding the single letter "a" as a
  // subject returned 29. The keywords ("article 50", "c2pa", "watermark", "synthetic",
  // "marking", ...) were matching all along; they were being ANDed against a false.
  //
  // That emptiness was the free preview of the estate's largest SKU. Anyone evaluating the
  // evidence bundle saw a pack with no cards in it and had no reason to look further.
  const subjectMatch = subj ? hay.includes(subj) : true;
  const regMatch = matchesAnyEvidenceKeyword(hay, ob.keywords);
  return subjectMatch && regMatch;
}
