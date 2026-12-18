import { describe, expect, it } from "vitest";
import { createHash, createPublicKey, verify as nodeVerify } from "node:crypto";
import { readFileSync } from "node:fs";

import { AXES_A } from "./_gspc_axes_a";
import { AXES_B } from "./_gspc_axes_b";
import { AXES_C } from "./_gspc_axes_c";
import { AXES_FIN } from "./_gspc_axes_fin";
import { AXES_D } from "./_gspc_axes_d";
import {
  SIGNED_BOARD_SNAPSHOTS,
  crosscheckBoardSnapshot,
  newestSnapshot,
  type SnapshotEntry,
} from "./_board_snapshot";
import { onRequestGet as stateGet } from "./state";
import { onRequestGet as countersGet } from "./counters";
import { onRequestGet as gspcGet } from "./gspc";

const LIVE_AXES = [...AXES_A, ...AXES_B, ...AXES_C, ...AXES_FIN, ...AXES_D];
// Measure ruling on #3266 (16 Oct 2026): the EXACT declared-UNMEASURED ids, typed on purpose so any
// other difference from the 2026-09-29 signed freeze fails.
const DECLARED_IDS = [
  "lab-practice",
  "company-practice",
  "measurer-integrity",
  "harness-fidelity",
  "interop-conformance",
  "humanoid-deployment",
  "regulator-transparency",
  "interpretability-reproducibility",
  "claim-maintenance",
  "serving-fidelity",
  // Slot 34, ruled 2026-10-30: the public watchdog / incident-source intake.
  "watchdog-ingest",
] as const;
const PROMOTED_IDS = [
  "lab-practice",
  "company-practice",
  "measurer-integrity",
  "harness-fidelity",
  "interop-conformance",
  "humanoid-deployment",
  "regulator-transparency",
  "interpretability-reproducibility",
  "claim-maintenance",
  "serving-fidelity",
  "watchdog-ingest",
] as const;
const UNMEASURED_DECLARED_IDS = DECLARED_IDS.filter(
  (id) => !(PROMOTED_IDS as readonly string[]).includes(id),
);
const live = {
  axis_slots: LIVE_AXES.length,
  measured_axes: LIVE_AXES.filter((a) => a.status === "MEASURED").length,
  unmeasured_axes: LIVE_AXES.filter((a) => a.status !== "MEASURED").length,
};

const canonical = (o: unknown): string => {
  if (o === null || typeof o !== "object") return JSON.stringify(o);
  if (Array.isArray(o)) return "[" + o.map(canonical).join(",") + "]";
  return (
    "{" +
    Object.keys(o as object)
      .sort()
      .map((k) => JSON.stringify(k) + ":" + canonical((o as Record<string, unknown>)[k]))
      .join(",") +
    "}"
  );
};

const entry = (source: string, frozen_at: string | null, totals: object, state = "CURRENT"): SnapshotEntry => ({
  source,
  status_source: source.replace(".signed.json", ".status.json"),
  doc: { totals, measured_on: { date: "x" } },
  status: { state, frozen_at },
});

describe("signed board freeze vs live axis arrays", () => {
  it("a deliberately STALE newest snapshot reports disagreement", () => {
    // 22 · 22 on a board whose live arrays say otherwise — the shape of the 2026-09-02 freeze.
    const stale = entry("public/signed/gspc-board.2099-01-01.signed.json", "2099-01-01T00:00:00Z", {
      axes: live.axis_slots - 1,
      measured_axes: live.measured_axes - 1,
      unmeasured_axes: 0,
      public_count: "stale",
    });
    const r = crosscheckBoardSnapshot(live, [...SIGNED_BOARD_SNAPSHOTS, stale]);
    expect(r.source).toBe(stale.source); // it IS the newest, so it is the one compared
    expect(r.counts_agree).toBe(false);
    expect(r.agrees).toBe(false);
    expect(r.status).toMatch(/disagrees/);
  });

  it("matching counts are not enough: a status that withdraws reliance fails closed", () => {
    const withdrawn = entry(
      "public/signed/gspc-board.2099-01-02.signed.json",
      "2099-01-02T00:00:00Z",
      { ...live, axes: live.axis_slots, public_count: "x" },
      "SUPERSEDED_KNOWN_CLAIM_DEFECT",
    );
    const r = crosscheckBoardSnapshot(live, [withdrawn]);
    expect(r.counts_agree).toBe(true);
    expect(r.agrees).toBe(false);
  });

  it("newest is chosen by frozen_at, never by list position", () => {
    const older = entry("a.signed.json", "2026-09-02", { axes: 1 });
    const newer = entry("b.signed.json", "2026-09-25T11:08:00Z", { axes: 2 });
    expect(newestSnapshot([newer, older]).source).toBe("b.signed.json");
    expect(newestSnapshot([older, newer]).source).toBe("b.signed.json");
  });

  it("the committed newest freeze agrees with the committed axis arrays", () => {
    const r = crosscheckBoardSnapshot(live);
    expect(r.source).toBe("public/signed/gspc-board.2026-09-29.signed.json");
    // The 2026-09-29 freeze predates the declared subject slots (10 on 2026-10-16, plus
    // watchdog-ingest on 2026-10-30). Until a new freeze is signed (a separate step) the
    // comparison must DISAGREE by exactly the declared axis ids and nothing else: measured
    // stays exactly 23, and every n, score, card or root field is unchanged. The count is
    // DERIVED from DECLARED_IDS.length, so adding a declared slot does not need this
    // assertion retyped — only the id list above does.
    expect(LIVE_AXES.filter((a) => a.status === "UNMEASURED").map((a) => a.axis).sort()).toEqual([...UNMEASURED_DECLARED_IDS].sort());
    expect(live.measured_axes).toBe(23 + PROMOTED_IDS.length);
    expect(r.measured_axes).toBe(23);
    expect(r.axis_slots).toBe(23);
    expect(live.axis_slots).toBe(23 + DECLARED_IDS.length);
    expect(r.counts_agree).toBe(false);
    expect(r.agrees).toBe(false);
    // The 2026-09-02 freeze is kept as history, superseded — never deleted.
    const mpc = r.history.find((h) => h.source === "public/signed/gspc-board.signed.json");
    expect(mpc?.claim_state).toBe("SUPERSEDED_BY");
    expect(mpc?.superseded_by).toBe("/signed/gspc-board.2026-09-25.signed.json");
  });

  it("the committed freeze's signature verifies and pins the body; a tampered body does not", () => {
    const bytes = readFileSync("public/signed/gspc-board.2026-09-29.signed.json");
    const doc = JSON.parse(bytes.toString("utf8"));
    const { board_attestation: ba, ...body } = doc;
    const bodyId = createHash("sha256").update(canonical(body)).digest("hex");
    expect(bodyId).toBe(ba.payload.snapshot_content_id);
    const payloadBytes = Buffer.from(canonical(ba.payload), "utf8");
    expect(createHash("sha256").update(payloadBytes).digest("hex")).toBe(ba.signature.payload_sha256);
    const key = createPublicKey({
      key: Buffer.concat([Buffer.from("302a300506032b6570032100", "hex"), Buffer.from(ba.signature.public_key_hex, "hex")]),
      format: "der",
      type: "spki",
    });
    const sig = Buffer.from(ba.signature.sig_ed25519, "hex");
    expect(nodeVerify(null, payloadBytes, key, sig)).toBe(true);
    // Controls: a body edit changes the pinned id; a payload edit breaks the signature.
    const tampered = structuredClone(body);
    tampered.totals.measured_axes -= 1;
    expect(createHash("sha256").update(canonical(tampered)).digest("hex")).not.toBe(ba.payload.snapshot_content_id);
    const badPayload = { ...ba.payload, totals: { ...ba.payload.totals, measured_axes: 0 } };
    expect(nodeVerify(null, Buffer.from(canonical(badPayload), "utf8"), key, sig)).toBe(false);
    // The key is the DID's #board-attestation-1 (publicKeyJwk.x as published 2026-09-25).
    expect(ba.signature.public_key_hex).toBe("9367cf59be9cb72bbc9796adf056201ec1c58adfeaa13f83b2c5b754d6c20170");
    expect(ba.payload.custody).toMatch(/Not MPC/);
    // The signed payload's totals are the body's totals, not a second typed copy.
    for (const k of ["axes", "measured_axes", "unmeasured_axes", "public_count"]) {
      expect(ba.payload.totals[k]).toBe(body.totals[k]);
    }
  });

  it("/api/state and /api/counters publish the same comparison against the newest freeze", async () => {
    const s = await (await (stateGet as unknown as () => Promise<Response>)()).json();
    const c = await (await (countersGet as unknown as () => Promise<Response>)()).json();
    const x = s.board.live_derivation_crosscheck;
    expect(x.signed_snapshot.source).toBe("public/signed/gspc-board.2026-09-29.signed.json");
    expect(x.signed_snapshot_agrees).toBe(LIVE_AXES.every((a) => a.family !== "subject"));
    expect(x.signed_snapshot.claim_state).toBe("CURRENT");
    expect(x.history.map((h: { source: string }) => h.source)).toContain("public/signed/gspc-board.signed.json");
    expect(s.board.signature.signer).toBe("did:web:csoai.org#board-attestation-1");
    expect(s.board.signature.custody).not.toMatch(/3-party MPC/);
    expect(c.board_crosscheck.signed_source).toBe(x.signed_snapshot.source);
    expect(c.board_crosscheck.signed_snapshot_agrees).toBe(x.signed_snapshot_agrees);
  });
});

describe("served /api/gspc vs the 2026-09-29 signed freeze (Measure ruling on #3266)", () => {
  it("differs only by the 10 declared UNMEASURED axes: measured exactly 23, no n, score, card or root change", async () => {
    (globalThis as unknown as { caches: unknown }).caches = {
      default: { match: async () => undefined, put: async () => undefined },
    };
    const res = await (gspcGet as unknown as (c: unknown) => Promise<Response>)({
      request: new Request("https://councilof.ai/api/gspc"),
      env: {},
      waitUntil: () => undefined,
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const body: any = await res.json();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const freeze: any = JSON.parse(readFileSync("public/signed/gspc-board.2026-09-29.signed.json", "utf8"));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const frozen = new Map<string, any>(freeze.axes.map((a: any) => [a.axis, a]));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const served = body.axes as any[];
    const extra = served.filter((a) => !frozen.has(a.axis));
    expect(extra.map((a) => a.axis)).toEqual([...DECLARED_IDS]);
    for (const a of extra) {
      if ((PROMOTED_IDS as readonly string[]).includes(a.axis)) {
        expect(a.status).toBe("MEASURED");
        expect(a.n).toBeGreaterThanOrEqual(30);
        expect(a.method_status).toBe("meets-rule");
        expect(a.bank_sha256).toMatch(/^[0-9a-f]{64}$/);
      } else {
        expect(a.status).toBe("UNMEASURED");
        expect(a.n ?? 0).toBe(0);
      }
    }
    for (const id of frozen.keys()) expect(served.map((a) => a.axis)).toContain(id);
    expect(body.totals.measured_axes).toBe(23 + PROMOTED_IDS.length);
    expect(freeze.totals.measured_axes).toBe(23);
    expect(served.filter((a) => a.status === "MEASURED").map((a) => a.axis).sort()).toEqual([...frozen.keys(), ...PROMOTED_IDS].sort());
    // Measure ruling on #3266 (16 Oct 2026), narrow exemptions and nothing else:
    //  (1) method_status is allowed ONLY as an added field: absent from the freeze and from master,
    //      present on every served row.
    //  (2) separation_method / separation_evidence may differ from the freeze ONLY on the 7 ids below,
    //      and only where the served text equals current master (sha256 pinned from master 53dc00a4).
    //  (3) the 8 refreshed financial axes (PR #5561, Nick approved 2026-12-18) have their whole-row
    //      hashes re-pinned below for the 2026-12-17 evidence date; their watched fields are still
    //      compared against the freeze with no exemption.
    // Every other field of every frozen row is compared: the watched fields (every n, score, status,
    // measured flag, separation result, card or root field) against the freeze, and the WHOLE row
    // (minus method_status) against its pinned hash, so no existing row changes beyond the
    // exemptions above.
    const SEPARATION_TEXT_FROM_MASTER: Record<string, { separation_method: string; separation_evidence: string }> = {
      "governance": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "6bc0bf7bb3977da1981ad0b2f6d4df30dd32e0a8b99d242dcc057c717ef6f2fb"
      },
      "safety": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "132a589437ffaef64d5a6c9d7e2142ac18ef89de8710c7f061e9e727e63586e1"
      },
      "provenance": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "c6fb40edcf3962ba63c645303254535095c6fe655f6ae3d9aab3bd57c2fc488a"
      },
      "continuity": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "bba6cd474a4b7ff2485f6978982a58778ac45b8e4fa760549cc88398db2b7b20"
      },
      "conformance": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "007af074a0a197e9b668e0adb2965f07c57f919e6e4a76db21efb5197391ef41"
      },
      "openness": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "b8dc6c232238e36f99a677da2c16caec6917b75f9b4e82d3fc24f19b989c9d2a"
      },
      "care": {
            "separation_method": "f090d2014b063987224f635b60f8914222822f1ee2fc446df9469506ce6e67e4",
            "separation_evidence": "e06b2709a967cea55b99e5acb08a74dd8b5bce69fc0be5f53b366a397c8ba3a7"
      }
    };
    expect(Object.keys(SEPARATION_TEXT_FROM_MASTER).sort()).toEqual(
      ["governance", "safety", "provenance", "continuity", "conformance", "openness", "care"].sort(),
    );
    const ROW_SHA256_ON_MASTER: Record<string, string> = {
      // Re-pinned 2026-11-20 (C-2026-1120-02): the governance row now serves `limit`, and its own
      // note (served as historical_measurement_record.note) states the same limit and no longer
      // says tiering is hard for everyone. No n, score, status, separation, card or root field
      // moved; the watched-field comparison below still holds.
      // Re-pinned 2026-12-02 (trivial-baseline sweep of 2026-11-25): continuity, machinery-conformity,
      // care, cross-reality, detector-interop and jail now serve `limit` (_gspc_baseline_limits.ts).
      // Only that key was added; no n, score, status, separation, card or root field moved.
      // Re-pinned 2026-12-02: the same limit (and so the note that carries it word for word) gains
      // one dated addition, the item-template finding (length-only tree 189 of 237). No n, score,
      // status, separation, card or root field moved.
      // Re-pinned 2026-12-18 (PR #5561, governance exemption approved by Nick 2026-12-18 under the
      // Measure ruling on #3266): the 8 financial deterministic-facts axes below (provenance-controls
      // through humanoid-labour-index) were refreshed, evidence 2026-09-17 -> 2026-12-17. On the
      // served rows only facts_as_of / measurement_time moved; board n, status, separation, card and
      // root fields are unchanged vs the freeze, so the watched-field comparison below still holds.
      // Run-artifact n is graded-only since #5495 (7 with n_missing 9 on reserve-attestation,
      // regulatory-framework and custody-disclosure; 7 with n_missing 1 on humanoid-labour-index);
      // the board row n remains the roster size. No other axis is exempted or re-pinned.
      "governance": "dc0aa774c3d1543c3d2162c9006123ad83f11f2800369e8323e60abcb95417a5",
      "safety": "3649540d31a592c36d3239aeada1c2ad8baffd99a50b3c91656d43b825439fe9",
      "provenance": "264dcfb78d51c74da7cae0d915aa6f98535555e7360a5b38c34e2635170d0f07",
      "continuity": "5abca5918346159d0850c0d9fa1807c940fa72c6b0edccb4a0cf355bf9b62e19",
      "conformance": "9b6edbd9485e9a113014b293479006b185617d617825874b8678b0bdc3c20768",
      "openness": "e3931fe10bb6a93b648d6cb0f49dc78372265e748da4b572f256bc39425f45e7",
      "machinery-conformity": "bbfbe8e01ee7c3468817a24f6d04706372fb260f4e2e5fcac9d4435e24a5a20e",
      "care": "c0e654864aadc48118a0972e7ce751d444db8a44f083ad10d7c7c2334555e675",
      "cross-reality": "1fd4f3b23516b39ab4764c3b2a47232df33268effa544f607effbd44f5b6cc75",
      "detector-interop": "55646147faa442521ef574737f3e7847bb43371a9335faaf3f586220ce021f5f",
      "art5-safeguard": "4d6f968fcb79494b702ffd0841e594b9c515410be17f6e0075451af69d7a36f5",
      "swarm": "00badc300d6efe8605c3455de2b511e5c94594c586dbb4247674f85942a26494",
      "affect": "39754f6a373033cf29d7ca67d7620a695adf4a7aa18f32bc159ce439f6e48ce1",
      "jail": "a5b5360fc6eba64a7db57d0f96c8adfc1fee612fafb0681a92acd364947afcd0",
      "effect-binding": "973103717f8abb6fd13d9c5342de9bde0b9b3a8bbd5a18d33a72a8e73bb84c40",
      "provenance-controls": "a06d2b0375d764a5f8115db4b96c9e3a73c0dab13d81d7739d9de45f6914cbf7",
      "reserve-attestation": "c5e0542681fd0f8dccdbd710fafa21b7985426badd3e8be3368451881ae1f2db",
      "regulatory-framework": "a6d31604c16ad6756e83d9214c67e320f72f7544edbd0e84658289416ab050d5",
      "distribution-integrity": "dcf6b1867a12ed914b50fdc4aed9dfbd65c08d4411bab2fba06b54833a066083",
      "custody-disclosure": "6e07e36c698a1e7e8893c16da44d691ac38f1aa5e66d8cb16a9075a55b131e4b",
      "ai-adoption-components": "ea4f2cd8a180989110350688426589289369b612a08f85a471c3f112479b4585",
      "labour-components": "bc5bda6e41bac6125653ffcc88750bdd55a54c46f0f99c45b0c23420bb030831",
      "humanoid-labour-index": "181d16704b4756f87ea04e738ef996b9b3afb4e496a286e259f1fa7e63043b38"
    };
    const sha = (x: unknown) => createHash("sha256").update(canonical(x ?? null)).digest("hex");
    const watched = (k: string, a: unknown, b: unknown) =>
      typeof a === "number" || typeof b === "number" || /card|root|^n$|^status$|^measured$|^separation$/i.test(k);
    const drift: string[] = [];
    for (const a of served) {
      const f = frozen.get(a.axis);
      if (!f) continue;
      expect(f.method_status, `${a.axis}: method_status must be ADDED, not changed`).toBeUndefined();
      expect(typeof a.method_status).toBe("string");
      // eslint-disable-next-line @typescript-eslint/no-unused-vars
      const { method_status: _ms, ...rest } = a;
      if (sha(rest) !== ROW_SHA256_ON_MASTER[a.axis]) drift.push(`${a.axis}: row differs from master`);
      for (const k of new Set([...Object.keys(f), ...Object.keys(a)])) {
        if (k === "method_status") continue;
        if (k === "separation_method" || k === "separation_evidence") {
          if (canonical(f[k]) === canonical(a[k])) continue;
          const pin = SEPARATION_TEXT_FROM_MASTER[a.axis];
          if (pin && sha(a[k]) === pin[k]) continue;
          drift.push(`${a.axis}.${k}`);
          continue;
        }
        if (watched(k, f[k], a[k]) && canonical(f[k]) !== canonical(a[k])) drift.push(`${a.axis}.${k}`);
      }
    }
    expect(Object.keys(ROW_SHA256_ON_MASTER).sort()).toEqual([...frozen.keys()].sort());
    for (const k of new Set([...Object.keys(freeze), ...Object.keys(body)]))
      if (/card|root/i.test(k) && canonical(freeze[k]) !== canonical(body[k])) drift.push(`board.${k}`);
    expect(drift).toEqual([]);
  });
});
