const HEAD_URL = "https://api.github.com/repos/justicecanada/laws-lois-xml/git/ref/heads/main";
const HEX40 = /^[0-9a-f]{40}$/;
const VALID_URL = /^https:\/\/raw\.githubusercontent\.com\/CSOAI-ORG\/corpus-watch\/[0-9a-f]{40}\/manifest\.json$/;
const item = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const count = (value: unknown): value is number => typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
const commit = (value: unknown): value is string => typeof value === "string" && HEX40.test(value);

export async function canadaSectionReceipt(value: unknown, atUse: boolean, checkedAt: number) {
  const unavailable = { state: "UNAVAILABLE", applicability: "UNASSESSED" };
  if (!item(value) || !commit(value.official_head) || !commit(value.indexed_commit) || !commit(value.frozen_commit) ||
      typeof value.manifest_url !== "string" || !VALID_URL.test(value.manifest_url) ||
      typeof value.manifest_sha256 !== "string" || !/^[a-f0-9]{64}$/.test(value.manifest_sha256) ||
      value.applicability !== "UNASSESSED" || !item(value.section_rows_by_language) ||
      !item(value.document_counts) || !item(value.comparison_counts) || typeof value.publisher_head_checked_at !== "string") return unavailable;
  const time = Date.parse(value.publisher_head_checked_at);
  const lang = value.section_rows_by_language, c = value.comparison_counts;
  const classes = ["UNCHANGED","NEW_IN_PUBLISHER_SNAPSHOT","XML_OR_LABEL_CHANGED","TEXT_CHANGED"];
  if (!Number.isFinite(time) || time > checkedAt || !count(lang.eng) || !count(lang.fra) ||
      !count(value.document_counts.files) || !count(value.document_counts.without_section_elements) ||
      value.document_counts.without_section_elements > value.document_counts.files ||
      classes.some(k => !count(c[k] ?? 0)) || !count(c.ABSENT_FROM_PUBLISHER_SNAPSHOT ?? 0) ||
      classes.reduce((a,k)=>a+Number(c[k] ?? 0),0) !== lang.eng + lang.fra ||
      value.state !== (value.official_head === value.indexed_commit ? "VERIFIED_CURRENT_PUBLISHER_REVISION" : "INDEX_BEHIND_PUBLISHER")) return unavailable;

  const capture = { state_at_capture: value.state, publisher_head_checked_at: value.publisher_head_checked_at,
    official_head_at_capture: value.official_head, indexed_commit: value.indexed_commit, frozen_commit: value.frozen_commit,
    manifest_url: value.manifest_url, manifest_sha256: value.manifest_sha256, document_counts: value.document_counts,
    section_rows_by_language: lang, comparison_counts: c, applicability: "UNASSESSED" };
  if (!atUse) return { ...capture, state: "RETAINED_CAPTURE" };
  try {
    const res = await fetch(HEAD_URL, { headers: { accept: "application/vnd.github+json", "user-agent": "CouncilOfAI-Regulatory-Measurement/1" },
      redirect: "manual", cache: "no-store", signal: AbortSignal.timeout(4000) });
    if (!res.ok || +(res.headers.get("content-length") || 0) > 16384) throw Error();
    const data: unknown = await res.json();
    if (!item(data) || data.ref !== "refs/heads/main" || !item(data.object) || data.object.type !== "commit" || !commit(data.object.sha)) throw Error();
    return { ...capture, state: data.object.sha === value.indexed_commit ? "PUBLISHER_HEAD_MATCH_AT_ISSUANCE" : "INDEX_BEHIND_PUBLISHER",
      publisher_head_at_issuance: data.object.sha, head_observed_at: new Date().toISOString() };
  } catch {
    return { ...capture, state: "PUBLISHER_HEAD_UNAVAILABLE_AT_ISSUANCE" };
  }
}
