import { afterEach, describe, expect, it, vi } from "vitest";
import captured from "../../public/mechanism/japan-egov-article-observation.json";
import { japanArticleReceipt } from "./japanArticleReceipt";
const at = Date.parse(captured.checked_at);
afterEach(() => vi.unstubAllGlobals());

describe("Japan e-Gov measurement source", () => {
  it("retains the complete archive check and limits the new publisher claim to the update window", async () => {
    const read = vi.fn(async () => new Response('<a href="/bulkdownload?file_section=3&amp;update_date=' + captured.latest_package_date + '&amp;only_xml_flag=true">'));
    vi.stubGlobal("fetch", read);
    expect(await japanArticleReceipt(captured,false,at)).toMatchObject({state:"RETAINED_ARCHIVE_COMPARISON"});
    expect(read).not.toHaveBeenCalled();
    expect(await japanArticleReceipt(captured,true,at)).toMatchObject({state:"LATEST_PACKAGE_DATE_MATCH_AT_ISSUANCE",
      full_archive_rehashed_at_http_issuance:false,archive_state_at_capture:"OFFICIAL_ARCHIVE_SHA256_MATCH",article_edition_rows:captured.article_edition_rows});
    read.mockResolvedValueOnce(new Response('<a href="/bulkdownload?file_section=3&update_date=20990101&only_xml_flag=true">'));
    expect(await japanArticleReceipt(captured,true,at)).toMatchObject({state:"UPDATE_WINDOW_CHANGED_AT_ISSUANCE"});
    read.mockResolvedValueOnce(new Response(null,{status:302,headers:{location:"https://other.example/"}}));
    expect(await japanArticleReceipt(captured,true,at)).toMatchObject({state:"UPDATE_WINDOW_UNAVAILABLE_AT_ISSUANCE"});
  });
  it("rejects inconsistent archive hashes and impossible publisher counts", async () => {
    expect(await japanArticleReceipt({...captured,official_archive_sha256:"0".repeat(64)},false,at)).toMatchObject({state:"JP_INDEX_UNAVAILABLE"});
    expect(await japanArticleReceipt({...captured,future_flag_editions:captured.editions+1},false,at)).toMatchObject({state:"JP_INDEX_UNAVAILABLE"});
  });
});
