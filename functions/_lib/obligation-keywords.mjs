/**
 * Canonical obligation relevance vocabulary and token/phrase matcher.
 * Substring matching lets short terms leak across unrelated words (e.g. "ict" in "jurisdiction").
 * Normalize punctuation to separators, then match complete tokens or phrases.
 * This is relevance routing only, never a regulatory determination.
 */
export const OBLIGATION_KEYWORDS = Object.freeze({
  "article-50": Object.freeze(["article 50","art50","art 50","provenance","c2pa","watermark","synthetic","marking","agent.disclosure"]),
  "article-53": Object.freeze(["gpai","article 53","art53","art 53","system-card","model card","model","provider","behaviour","frontier","training","copyright"]),
  dora: Object.freeze(["vendor","system-card","model","provider","behaviour","dora","ict","third-party","gemini","claude","gpt","frontier","fedramp"]),
  cra: Object.freeze(["vendor","system-card","model","vulnerability","drift","behaviour","cra","digital element","product","frontier"]),
});
export function normalizeEvidenceText(value) {
  return String(value ?? "").normalize("NFKC").toLowerCase().match(/[a-z0-9]+/g)?.join(" ") ?? "";
}
export function matchesEvidenceKeyword(text, keyword) {
  const haystack=normalizeEvidenceText(text), phrase=normalizeEvidenceText(keyword);
  return !!phrase && (` ${haystack} `).includes(` ${phrase} `);
}
export function matchesAnyEvidenceKeyword(text, keywords) {
  return Array.isArray(keywords) && keywords.some((keyword)=>matchesEvidenceKeyword(text,keyword));
}
