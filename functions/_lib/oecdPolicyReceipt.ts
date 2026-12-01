const publisher = "https://api.oecd.ai/policy-initiatives/public?page=1&perPage=1&orderBy=id";
const frozenIndex = "d75a41c4793ddfb947d7dac1f8ab99777dbcc894e2f095a7c37d729db51c1de2";
const receiptUrl = /^https:\/\/raw\.githubusercontent\.com\/CSOAI-ORG\/corpus-watch\/[0-9a-f]{40}\/manifest\.json$/;
const hex = /^[0-9a-f]{64}$/;
const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const count = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;

export async function oecdPolicyReceipt(value: unknown, atUse: boolean, checkedAt: number) {
  const unavailable = { state: "POLICY_INDEX_UNAVAILABLE", applicability: "UNASSESSED" };
  if (!object(value) || value.state !== "INDEX_REPLAY_VERIFIED" || value.baseline_sha256 !== frozenIndex ||
      value.kind !== "POLICY_INITIATIVE_METADATA" || value.applicability !== "UNASSESSED" ||
      typeof value.index_sha256 !== "string" || !hex.test(value.index_sha256) ||
      typeof value.manifest_sha256 !== "string" || !hex.test(value.manifest_sha256) ||
      typeof value.manifest_url !== "string" || !receiptUrl.test(value.manifest_url) ||
      !count(value.entries) || !count(value.country_or_territory_codes) || !count(value.organisation_codes) ||
      typeof value.checked_at !== "string" || typeof value.publisher_index_observed_at !== "string" ||
      !object(value.comparison_counts)) return unavailable;
  const checked = Date.parse(value.checked_at);
  const observed = Date.parse(value.publisher_index_observed_at);
  const counts = value.comparison_counts;
  if (!Number.isFinite(observed) || !Number.isFinite(checked) || observed > checked || checked > checkedAt ||
      Object.entries(counts).some(([k,n]) => !["ADDED","REVISED","UNCHANGED","ABSENT"].includes(k) || !count(n)) ||
      ["ADDED","REVISED","UNCHANGED"].reduce((sum,k) => sum+Number(counts[k] ?? 0),0) !== value.entries) return unavailable;
  const receipt = { kind: value.kind, baseline_sha256: frozenIndex, index_sha256:value.index_sha256,
    checked_at:value.checked_at, publisher_index_observed_at:value.publisher_index_observed_at,
    entries:value.entries, comparison_counts:counts, country_or_territory_codes:value.country_or_territory_codes,
    organisation_codes:value.organisation_codes, manifest_url:value.manifest_url, manifest_sha256:value.manifest_sha256,
    applicability:"UNASSESSED", full_publisher_index_reread_at_issuance:false };
  if (!atUse) return { ...receipt, state:"RETAINED_INDEX_COMPARISON" };
  try {
    const res = await fetch(publisher,{headers:{accept:"application/json"}, redirect:"manual",cache:"no-store",signal:AbortSignal.timeout(4000)});
    if (!res.ok) throw Error();
    const body: unknown = await res.json();
    if (!object(body) || body.currentPage !== 1 || body.perPage !== 1 || !count(body.total)) throw Error();
    return { ...receipt, state:body.total === value.entries ? "OFFICIAL_COUNT_MATCH_AT_ISSUANCE" : "OFFICIAL_COUNT_CHANGED_AT_ISSUANCE",
      official_count_at_issuance:body.total, count_checked_at:new Date().toISOString() };
  } catch {
    return { ...receipt, state:"OFFICIAL_COUNT_UNAVAILABLE_AT_ISSUANCE" };
  }
}
