import { describe, expect, it } from "vitest";
import { axisRunDate, boardRunDates, subjectRunDates } from "./boardRunDates";

// The shape GET /api/gspc served on 2026-09-28 (trimmed to the fields the line reads).
const LIVE = {
  measured_on: { date: "behavioural axes 2026-08-12 · jail 2026-08-18 · financial-fact axes 2026-08-25" },
  axes: [
    { axis: "governance", family: "gspc", status: "MEASURED" },
    { axis: "jail", family: "gspc", status: "MEASURED" },
    {
      axis: "effect-binding",
      family: "gspc",
      kind: "deterministic-facts",
      status: "MEASURED",
      evidence_url: "/interop/effect-binding-server-probe-2026-09-22.signed.json",
      note: "MEASURED 2026-09-22 (council-os/ADR-002-axis-23-effect-binding.md, ruling appended the same day).",
    },
    { axis: "reserve-attestation", family: "financial", kind: "deterministic-facts", status: "MEASURED", facts_as_of: "2026-09-07T11:30:35Z" },
  ],
};

describe("boardRunDates", () => {
  it("adds the effect-binding run the signed line does not name, read from the axis", () => {
    expect(boardRunDates(LIVE)).toBe(
      "behavioural axes 2026-08-12 · jail 2026-08-18 · financial-fact axes 2026-08-25 · effect-binding 2026-09-22",
    );
  });

  it("never adds an axis the line already names, a fleet axis, a financial axis or an unmeasured one", () => {
    const d = {
      measured_on: { date: "behavioural axes 2026-08-12 · effect-binding 2026-09-22" },
      axes: [...LIVE.axes, { axis: "new-slot", family: "gspc", kind: "deterministic-facts", status: "UNMEASURED", note: "MEASURED 2026-10-01" }],
    };
    expect(boardRunDates(d)).toBe("behavioural axes 2026-08-12 · effect-binding 2026-09-22");
  });

  it("leaves out an axis whose date cannot be read rather than guessing one", () => {
    const d = { measured_on: { date: "x" }, axes: [{ axis: "q", family: "gspc", kind: "deterministic-facts", status: "MEASURED" }] };
    expect(boardRunDates(d)).toBe("x");
  });

  it("returns null when there is nothing to say", () => {
    expect(boardRunDates(null)).toBeNull();
    expect(boardRunDates({ measured_on: { date: "  " }, axes: [] })).toBeNull();
  });

  // The shape GET /api/gspc served on 2026-12-02 06:34Z (trimmed): the signed line names neither the
  // subject axes nor their dates, and the board's newest measurement is one of them.
  const SUBJECT_AXES = [
    { axis: "lab-practice", family: "subject", kind: "measured-subject", status: "MEASURED", facts_as_of: "2026-10-28T04:25:30.845Z" },
    { axis: "claim-maintenance", family: "subject", kind: "measured-subject", status: "MEASURED", facts_as_of: "2026-10-28T06:05:00Z" },
    { axis: "harness-fidelity", family: "subject", kind: "measured-subject", status: "MEASURED", facts_as_of: "2026-11-02T04:20:54.265Z" },
    { axis: "watchdog-ingest", family: "subject", kind: "measured-subject", status: "MEASURED", facts_as_of: "2026-11-02T04:17:24.499Z" },
  ];

  it("adds the subject-axis runs as one dated clause, earliest to latest, read from the axes", () => {
    const d = {
      measured_on: { date: "behavioural axes 2026-08-12 · jail 2026-08-18 · financial-fact axes: see each axis facts_as_of / measurement_time" },
      axes: [...LIVE.axes, ...SUBJECT_AXES],
    };
    expect(boardRunDates(d)).toBe(
      "behavioural axes 2026-08-12 · jail 2026-08-18 · financial-fact axes: see each axis facts_as_of / measurement_time · effect-binding 2026-09-22 · subject axes 2026-10-28 – 2026-11-02",
    );
  });

  it("names a single day when every subject run shares it, and nothing when none carries a date", () => {
    expect(subjectRunDates(SUBJECT_AXES.slice(0, 2))).toBe("subject axes 2026-10-28");
    expect(subjectRunDates([{ axis: "lab-practice", family: "subject", kind: "measured-subject", status: "MEASURED" }])).toBeNull();
    expect(subjectRunDates([])).toBeNull();
  });

  it("never counts an unmeasured subject axis, a non-subject axis, or a run the signed line already dates", () => {
    const axes = [
      ...SUBJECT_AXES,
      { axis: "new-subject", family: "subject", kind: "measured-subject", status: "UNMEASURED", facts_as_of: "2026-12-01T00:00:00Z" },
      { axis: "effect-binding", family: "gspc", kind: "deterministic-facts", status: "MEASURED", facts_as_of: "2026-12-01T00:00:00Z" },
    ];
    expect(subjectRunDates(axes)).toBe("subject axes 2026-10-28 – 2026-11-02");
    expect(subjectRunDates(axes, "subject axes 2026-10-28 – 2026-11-02")).toBeNull();
  });

  it("reads the producer stamp before the note and the note before the file name", () => {
    expect(axisRunDate({ facts_as_of: "2026-09-07T11:30:35Z", note: "MEASURED 2026-01-01" })).toBe("2026-09-07");
    expect(axisRunDate({ note: "MEASURED 2026-09-22 (x)", evidence_url: "/a-2026-01-01.json" })).toBe("2026-09-22");
    expect(axisRunDate({ evidence_url: "/interop/effect-binding-server-probe-2026-09-22.signed.json" })).toBe("2026-09-22");
    expect(axisRunDate({})).toBeNull();
  });
});
