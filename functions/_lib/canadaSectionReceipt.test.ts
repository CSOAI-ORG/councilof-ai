import { describe, expect, it, vi } from "vitest";
import { canadaSectionReceipt } from "./canadaSectionReceipt";

const sha = "1".repeat(40), other = "2".repeat(40);
const now = Date.now();
const captured = { state:"VERIFIED_CURRENT_PUBLISHER_REVISION", official_head:sha, indexed_commit:sha, frozen_commit:other,
  publisher_head_checked_at:new Date(now-1000).toISOString(), manifest_url:"https://raw.githubusercontent.com/CSOAI-ORG/corpus-watch/"+sha+"/manifest.json",
  manifest_sha256:"a".repeat(64), document_counts:{files:2,without_section_elements:0},section_rows_by_language:{eng:1,fra:1},
  comparison_counts:{UNCHANGED:2},applicability:"UNASSESSED" };
describe("Canadian publisher section evidence", () => {
  it("keeps historical, matching, changed and failed reads distinct", async () => {
    const fetcher=vi.fn().mockResolvedValueOnce(Response.json({ref:"refs/heads/main",object:{type:"commit",sha}}))
      .mockResolvedValueOnce(Response.json({ref:"refs/heads/main",object:{type:"commit",sha:other}}))
      .mockResolvedValueOnce(new Response(null,{status:503}));
    vi.stubGlobal("fetch",fetcher);
    try {
      expect((await canadaSectionReceipt(captured,false,now)).state).toBe("RETAINED_CAPTURE");
      expect(fetcher).not.toHaveBeenCalled();
      expect((await canadaSectionReceipt(captured,true,now)).state).toBe("PUBLISHER_HEAD_MATCH_AT_ISSUANCE");
      expect((await canadaSectionReceipt(captured,true,now)).state).toBe("INDEX_BEHIND_PUBLISHER");
      expect((await canadaSectionReceipt(captured,true,now)).state).toBe("PUBLISHER_HEAD_UNAVAILABLE_AT_ISSUANCE");
      expect((await canadaSectionReceipt({...captured,comparison_counts:{UNCHANGED:1}},true,now)).state).toBe("UNAVAILABLE");
      expect(fetcher).toHaveBeenCalledTimes(3);
    } finally { vi.unstubAllGlobals(); }
  });
});
