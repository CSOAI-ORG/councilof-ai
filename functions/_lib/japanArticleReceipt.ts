const updates = "https://laws.e-gov.go.jp/bulkdownload/";
const immutable = /^https:\/\/raw\.githubusercontent\.com\/CSOAI-ORG\/corpus-watch\/[0-9a-f]{40}\/manifest\.json$/;
const hex = /^[0-9a-f]{64}$/;
const integer = (value: unknown) => typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
const record = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);

export async function japanArticleReceipt(value: unknown, atUse: boolean, checkedAt: number) {
  const gap = { state: "JP_INDEX_UNAVAILABLE", applicability: "UNASSESSED" };
  if (!record(value) || value.applicability !== "UNASSESSED" || typeof value.checked_at !== "string" ||
      !Number.isFinite(Date.parse(value.checked_at)) || Date.parse(value.checked_at) > checkedAt ||
      typeof value.manifest_url !== "string" || !immutable.test(value.manifest_url) ||
      !["manifest_sha256","indexed_archive_sha256","official_archive_sha256","article_index_sha256"].every(k => typeof value[k] === "string" && hex.test(String(value[k]))) ||
      !["laws","editions","article_edition_rows","future_flag_editions","without_article_elements","official_archive_bytes"].every(k => integer(value[k])) ||
      Number(value.laws) < 1 || Number(value.laws) > Number(value.editions) || Number(value.article_edition_rows) < 1 ||
      Number(value.future_flag_editions) > Number(value.editions) || Number(value.without_article_elements) > Number(value.editions) ||
      typeof value.latest_package_date !== "string" || !/^\d{8}$/.test(value.latest_package_date) ||
      !record(value.edition_pair_comparisons) || !Object.entries(value.edition_pair_comparisons).every(([k,n]) =>
        ["MATCHED","TEXT_DIFFERED","ADDED_LOCATOR","ABSENT_LOCATOR"].includes(k) && integer(n)) ||
      value.state !== (value.indexed_archive_sha256 === value.official_archive_sha256 ? "OFFICIAL_ARCHIVE_SHA256_MATCH" : "ARCHIVE_CHANGED_REINDEX_REQUIRED")) return gap;

  const receipt = { manifest_url:value.manifest_url, manifest_sha256:value.manifest_sha256, indexed_archive_sha256:value.indexed_archive_sha256,
    official_archive_sha256:value.official_archive_sha256, article_index_sha256:value.article_index_sha256,
    archive_checked_at:value.checked_at, archive_state_at_capture:value.state, latest_package_date_at_capture:value.latest_package_date,
    laws:value.laws, editions:value.editions, article_edition_rows:value.article_edition_rows, future_flag_editions:value.future_flag_editions,
    without_article_elements:value.without_article_elements, edition_pair_comparisons:value.edition_pair_comparisons,
    full_archive_rehashed_at_http_issuance:false, applicability:"UNASSESSED" };
  if (!atUse) return { ...receipt, state:"RETAINED_ARCHIVE_COMPARISON" };
  try {
    const response = await fetch(updates,{redirect:"manual",cache:"no-store",signal:AbortSignal.timeout(6000)});
    if (!response.ok) return { ...receipt, state:"UPDATE_WINDOW_UNAVAILABLE_AT_ISSUANCE" };
    const text = await response.text();
    if (text.length > 1_000_000) return { ...receipt, state:"UPDATE_WINDOW_UNAVAILABLE_AT_ISSUANCE" };
    const days = [...text.matchAll(/file_section=3(?:&amp;|&)update_date=(\d{8})(?:&amp;|&)only_xml_flag=true/g)].map(hit => hit[1]).sort();
    if (!days.length) return { ...receipt, state:"UPDATE_WINDOW_UNAVAILABLE_AT_ISSUANCE" };
    const latest = days[days.length - 1];
    return { ...receipt, state:latest === value.latest_package_date ? "LATEST_PACKAGE_DATE_MATCH_AT_ISSUANCE" : "UPDATE_WINDOW_CHANGED_AT_ISSUANCE",
      latest_package_date_at_issuance:latest, observed_at:new Date().toISOString() };
  } catch {
    return { ...receipt, state:"UPDATE_WINDOW_UNAVAILABLE_AT_ISSUANCE" };
  }
}
