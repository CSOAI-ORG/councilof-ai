import { afterEach, expect, it, vi } from "vitest";
import baseline from "../../public/mechanism/oecd-ai-policy-observation.json";
import { oecdPolicyReceipt } from "./oecdPolicyReceipt";

afterEach(() => vi.unstubAllGlobals());
it("replays a policy fingerprint observation and distinguishes an updated publisher count", async () => {
  const observed = Date.parse(baseline.checked_at) + 1000;
  const transport = vi.fn().mockResolvedValueOnce(Response.json({currentPage:1,perPage:1,total:baseline.entries}))
    .mockResolvedValueOnce(Response.json({currentPage:1,perPage:1,total:baseline.entries+1}))
    .mockResolvedValueOnce(new Response(null,{status:503}));
  vi.stubGlobal("fetch", transport);
  expect((await oecdPolicyReceipt(baseline,false,observed)).state).toBe("RETAINED_INDEX_COMPARISON");
  expect(transport).not.toHaveBeenCalled();
  expect((await oecdPolicyReceipt(baseline,true,observed)).state).toBe("OFFICIAL_COUNT_MATCH_AT_ISSUANCE");
  expect((await oecdPolicyReceipt(baseline,true,observed)).state).toBe("OFFICIAL_COUNT_CHANGED_AT_ISSUANCE");
  expect((await oecdPolicyReceipt(baseline,true,observed)).state).toBe("OFFICIAL_COUNT_UNAVAILABLE_AT_ISSUANCE");
});
it("rejects a future observation, substituted manifest, or relabelled denominator", async () => {
  const observed = Date.parse(baseline.checked_at);
  expect((await oecdPolicyReceipt(baseline,false,observed-1)).state).toBe("POLICY_INDEX_UNAVAILABLE");
  for (const patch of [{manifest_url:"https://example.org/file"}, {entries:baseline.entries+1}, {applicability:"COMPLIANT"}]) {
    expect((await oecdPolicyReceipt({...baseline,...patch},false,observed)).state).toBe("POLICY_INDEX_UNAVAILABLE");
  }
});
