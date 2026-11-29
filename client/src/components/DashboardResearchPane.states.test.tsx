import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import quotationPolicy from "../../../scripts/daily-report/holds.json";
import { ResearchPlanCard, ResearchWatchStatus, type ResearchPlan } from "./DashboardResearchPane";

vi.mock("./EatResearchCommonsPanel", () => ({ default: () => null }));
vi.mock("./ResearchExperimentDraft", () => ({ default: () => null }));
vi.mock("@/components/lobby/paneKit", () => ({ PaneHead: () => null }));

const plan = (axis: string): ResearchPlan => ({
  axis,
  research_state: "WATCH_CONFIGURED",
  candidate_state: "NO_CANDIDATE_IN_THIS_RESPONSE",
  candidate_is_measurement: false,
  measurement: { status: "MEASURED", task: "Source-label agreement", n: 237, separation: "TIE", kind: "benchmark" },
  continuous_question: "Which source changes need human review?",
  compound_semantics: ["source", "review"],
  implementation: { present: "GovBench, 237 rows with published results", missing: "Independent method review" },
  safe_autonomous_action: "Read public source metadata",
  human_gate: "A person decides whether to commission a new run",
  sources: [],
});

describe("Research status is only as definite as the response", () => {
  it("does not report no submission while loading", () => {
    const html = renderToStaticMarkup(<ResearchWatchStatus loading error={false} />);
    expect(html).toContain("Loading…");
    expect(html).not.toContain("NONE");
  });

  it("keeps failed and absent response fields distinct from NONE", () => {
    const failed = renderToStaticMarkup(<ResearchWatchStatus loading={false} error />);
    expect(failed).toContain("UNCHECKABLE");
    expect(failed).not.toContain("NONE");
    const missing = renderToStaticMarkup(<ResearchWatchStatus loading={false} error={false} watch={{}} />);
    expect(missing).toContain("not reported");
    expect(missing).not.toContain("NONE");
  });

  it("shows explicit NONE only as the source response's statement", () => {
    const html = renderToStaticMarkup(<ResearchWatchStatus loading={false} error={false} watch={{ candidate_submission: "NONE" }} />);
    expect(html).toContain("Candidate submission in this response: NONE");
  });

  it("renders present non-string submission fields as uncheckable without throwing", () => {
    for (const value of [0, false, {}, null]) {
      const watch = { candidate_submission: value } as unknown as { candidate_submission: string };
      const html = renderToStaticMarkup(<ResearchWatchStatus loading={false} error={false} watch={watch} />);
      expect(html).toContain("UNCHECKABLE");
      expect(html).not.toContain("NONE");
    }
  });
});

describe("Published measurement and quotation permission remain separate", () => {
  it.each(Object.entries(quotationPolicy.axes))("shows the canonical hold for %s", (axis, correction) => {
    const html = renderToStaticMarkup(<ResearchPlanCard plan={plan(axis)} />);
    expect(html).toContain("MEASURED");
    expect(html).toContain("Quotation held");
    expect(html).toContain(correction);
    expect(html).toContain(quotationPolicy.as_of);
    expect(html).toContain('href="/api/corrections"');
    expect(html).toContain(`href="/api/gspc?axis=${axis}"`);
    expect(html).toContain("withheld from quotation");
    expect(html).not.toContain("237");
    expect(html).not.toContain("separation TIE");
    expect(html).not.toContain("Already implemented");
  });

  it("renders the governance limitation without turning a hold into an unmeasured state", () => {
    const html = renderToStaticMarkup(<ResearchPlanCard plan={plan("governance")} />);
    expect(html).toContain("It does not measure whether a system applies the EU AI Act correctly");
    expect(html).not.toContain("UNMEASURED");
  });

  it("retains the reported figures for an axis with no hold in this policy", () => {
    const html = renderToStaticMarkup(<ResearchPlanCard plan={plan("safety")} />);
    expect(html).not.toContain("Quotation held");
    expect(html).toContain("237");
    expect(html).toContain("separation TIE");
    expect(html).toContain("Already implemented");
  });

  it("does not interpret a missing denominator as zero or not applicable", () => {
    const unknown = plan("safety");
    delete unknown.measurement.n;
    const html = renderToStaticMarkup(<ResearchPlanCard plan={unknown} />);
    expect(html).toContain("not reported");
    expect(html).not.toContain("not applicable");
  });
});
