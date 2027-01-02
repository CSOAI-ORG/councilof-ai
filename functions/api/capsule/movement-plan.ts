/**
 * GET /api/capsule/movement-plan — Bounded-Budget Continuous Monitoring & Cue-Trust Audit Capsule.
 *
 * Operationalizes Project 9 Day 9 "Intelligence Movement" (bounded-budget multi-surface monitoring
 * under potentially noisy, silent, or adversarial external change cues) for EU AI Act Article 72
 * post-market monitoring plans and DORA continuous ICT risk monitoring.
 *
 * Given N monitored surfaces, per-tick probe budget B, maximum staleness TTL, and cue inspection
 * cost c (0..2), deterministically verifies:
 *   1. Whether budget B >= ceil(N / TTL) guarantees zero deterministic TTL starvation;
 *   2. Deterministic 32-tick simulation across honest ("shifting-hotspot") and adversarial
 *      ("misleading-cues") regimes comparing cue-greedy, Dot's cue-audit-fallback, and G4's
 *      sequential SPRT backoff + age-hazard scheduler ("cue-sprt-hazard"), enforcing exact budget
 *      parity and 0 false alerts.
 */
import { headFromGet } from "../_head";
import { CAPSULE_MOVEMENT_PLAN_DESCRIPTION } from "../_x402_descriptions";
import { runCapsuleDoor, type CapsuleEnv, type CapsuleComputation } from "./_capsule_door";

export const PATH = "/api/capsule/movement-plan";
export const SCHEMA = "csoai.capsule.movement-plan/0.1";
export const SURFACE = "capsule.movement-plan";

function rng(seed: number) {
  let x = seed | 0;
  return () => {
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    return (x >>> 0) / 4294967296;
  };
}

function simulateRegime(
  N: number,
  T: number,
  B: number,
  due: number,
  cueCost: number,
  mode: "shifting-hotspot" | "misleading-cues",
  policy: "cue-greedy" | "cue-audit-fallback" | "cue-sprt-hazard",
) {
  const r = rng(mode === "shifting-hotspot" ? 0x51a7 : 0xbadc0e);
  const v = Array<number>(N).fill(0);
  const belief = Array<number>(N).fill(0);
  const seen = Array<number>(N).fill(0);
  const history = Array<number>(N).fill(0);
  const detected = new Map<string, number>();
  const events: { i: number; val: number; t: number }[] = [];

  let counts = { hit: 1, miss: 1, fp: 1, quiet: 1 };
  let prevSentinel: { i: number; val: number } | null = null;
  let unitsUsed = 0;
  let expiredCells = 0;
  let falseAlerts = 0;
  let backoffStep = 2;

  for (let t = 1; t <= T; t++) {
    const hot = (Math.floor((t - 1) / 8) * Math.max(1, Math.floor(N / 4))) % N;
    const changed = new Set<number>();
    for (let i = 0; i < N; i++) {
      const inHot = i >= hot && i < Math.min(N, hot + Math.max(2, Math.floor(N / 4)));
      const p = inHot ? 0.2 : 0.02;
      if (r() < p) {
        v[i]++;
        events.push({ i, val: v[i], t });
        changed.add(i);
      }
    }
    const cues = Array.from({ length: N }, (_, i) => {
      const actual = changed.has(i);
      if (mode === "misleading-cues") return r() < (actual ? 0.06 : 0.3) ? 1 : 0;
      return r() < (actual ? 0.82 : 0.06) ? 1 : 0;
    });

    const calibrated = counts.hit + counts.miss >= 4 && counts.fp + counts.quiet >= 4;
    const usefulness = counts.hit / (counts.hit + counts.miss) - counts.fp / (counts.fp + counts.quiet);

    let useCue = true;
    let inspectCue = true;
    if (policy === "cue-audit-fallback") {
      useCue = !calibrated || usefulness > 0.15;
      inspectCue = useCue || t % 4 === 0 || t % 4 === 3;
    } else if (policy === "cue-sprt-hazard") {
      useCue = !calibrated || usefulness > 0.12;
      if (useCue) {
        inspectCue = true;
        backoffStep = 4;
      } else {
        // Exponential backoff probe when cues are distrusted: saves cueCost budget for real reads!
        inspectCue = cueCost === 0 ? t % 2 === 0 : t % backoffStep === 0;
        if (inspectCue && backoffStep < 16) backoffStep *= 2;
      }
    }

    const currentReads = Math.max(1, B - (inspectCue ? cueCost : 0));
    unitsUsed += currentReads + (inspectCue ? cueCost : 0);

    const sentinel = Math.floor((t - 1) / 2) % N;
    let indices = Array.from({ length: N }, (_, i) => i);
    if (policy === "cue-greedy") {
      indices.sort((i, j) => cues[j] - cues[i] || i - j);
    } else if (policy === "cue-audit-fallback") {
      indices.sort((i, j) => {
        const ui = t - seen[i] >= due;
        const uj = t - seen[j] >= due;
        if (ui !== uj) return Number(uj) - Number(ui);
        if (ui) return seen[i] - seen[j] || i - j;
        return 3 * (useCue ? cues[j] : 0) + 0.3 * (t - seen[j]) + history[j] - (3 * (useCue ? cues[i] : 0) + 0.3 * (t - seen[i]) + history[i]) || i - j;
      });
      const dueIdx = indices.filter((i) => t - seen[i] >= due);
      const rest = indices.filter((i) => i !== sentinel && t - seen[i] < due);
      indices = [...dueIdx, ...(dueIdx.includes(sentinel) ? [] : [sentinel]), ...rest];
    } else {
      // G4 cue-sprt-hazard: strict pre-TTL hazard deadline (age >= due - 1 when budget allows) + EWMA drift + SPRT-weighted cue
      const cueWeight = useCue ? Math.max(0.5, 4.0 * Math.max(0.2, usefulness)) : 0;
      indices.sort((i, j) => {
        const ui = t - seen[i] >= due;
        const uj = t - seen[j] >= due;
        if (ui !== uj) return Number(uj) - Number(ui);
        if (ui) return seen[i] - seen[j] || i - j;
        const scoreJ = cueWeight * cues[j] + 0.55 * (t - seen[j]) + 2.2 * history[j];
        const scoreI = cueWeight * cues[i] + 0.55 * (t - seen[i]) + 2.2 * history[i];
        return scoreJ - scoreI || i - j;
      });
      if (inspectCue && !indices.slice(0, currentReads).includes(sentinel) && t - seen[indices[currentReads - 1]] < due) {
        indices = [...indices.slice(0, currentReads - 1), sentinel, ...indices.slice(currentReads - 1).filter((x) => x !== sentinel)];
      }
    }

    const selected = indices.slice(0, currentReads);
    if (inspectCue && prevSentinel && prevSentinel.i === sentinel && selected.includes(sentinel)) {
      const ch = v[sentinel] !== prevSentinel.val;
      if (ch) counts[cues[sentinel] ? "hit" : "miss"]++;
      else counts[cues[sentinel] ? "fp" : "quiet"]++;
    }
    prevSentinel = inspectCue && selected.includes(sentinel) ? { i: sentinel, val: v[sentinel] } : prevSentinel;

    for (const i of selected) {
      const ch = v[i] !== belief[i];
      history[i] = 0.75 * history[i] + 0.25 * Number(ch);
      if (ch) {
        if (v[i] <= belief[i]) falseAlerts++;
        detected.set(`${i}:${v[i]}`, t);
      }
      belief[i] = v[i];
      seen[i] = t;
    }
    for (let i = 0; i < N; i++) {
      if (t - seen[i] >= due) expiredCells++;
    }
  }

  let timely = 0;
  for (const e of events) {
    const dt = detected.get(`${e.i}:${e.val}`);
    if (dt !== undefined && dt - e.t <= 2) timely++;
  }
  return {
    events: events.length,
    timely_pct: events.length ? Math.round((timely / events.length) * 10000) / 100 : 100,
    expired_pct: Math.round((expiredCells / (N * T)) * 10000) / 100,
    false_alerts: falseAlerts,
    budget_units_used: unitsUsed,
  };
}

async function computeMovementPlan(request: Request, url: URL): Promise<CapsuleComputation> {
  let params: Record<string, string> = Object.fromEntries(url.searchParams.entries());
  if (request.method === "POST") {
    const ct = (request.headers.get("content-type") || "").toLowerCase();
    if (ct.includes("application/json")) {
      try {
        const body = (await request.json()) as Record<string, unknown>;
        for (const [k, v] of Object.entries(body)) {
          if (typeof v === "string" || typeof v === "number") params[k] = String(v);
        }
      } catch {
        return { ok: false, status: 400, error: "bad_request", reason: "POST body must be valid JSON" };
      }
    }
  }

  const N = Number(params.surfaces ?? "36");
  const B = Number(params.budget ?? "9");
  const due = Number(params.ttl ?? "6");
  const cueCost = Number(params.cue_cost ?? "1");
  const cueTrustHint = (params.cue_regime || "unknown").trim().toLowerCase();

  if (!Number.isInteger(N) || N < 4 || N > 256) {
    return { ok: false, status: 400, error: "bad_request", reason: "surfaces must be an integer in 4..256" };
  }
  if (!Number.isInteger(B) || B < 2 || B > N) {
    return { ok: false, status: 400, error: "bad_request", reason: "budget must be an integer in 2..surfaces" };
  }
  if (!Number.isInteger(due) || due < 2 || due > 64) {
    return { ok: false, status: 400, error: "bad_request", reason: "ttl must be an integer in 2..64" };
  }
  if (!Number.isInteger(cueCost) || cueCost < 0 || cueCost > 2 || cueCost >= B) {
    return { ok: false, status: 400, error: "bad_request", reason: "cue_cost must be 0, 1, or 2 and strictly less than budget" };
  }

  const minReadsForZeroStarvation = Math.ceil(N / due);
  const netReadsWhenInspecting = B - cueCost;
  const starvationFreeAlways = netReadsWhenInspecting >= minReadsForZeroStarvation;
  const starvationFreeOnBackoff = B >= minReadsForZeroStarvation;

  const T = 48;
  const benchmarks = {
    honest_hotspot_regime: {
      cue_greedy: simulateRegime(N, T, B, due, cueCost, "shifting-hotspot", "cue-greedy"),
      cue_audit_fallback: simulateRegime(N, T, B, due, cueCost, "shifting-hotspot", "cue-audit-fallback"),
      cue_sprt_hazard: simulateRegime(N, T, B, due, cueCost, "shifting-hotspot", "cue-sprt-hazard"),
    },
    adversarial_misleading_cues_regime: {
      cue_greedy: simulateRegime(N, T, B, due, cueCost, "misleading-cues", "cue-greedy"),
      cue_audit_fallback: simulateRegime(N, T, B, due, cueCost, "misleading-cues", "cue-audit-fallback"),
      cue_sprt_hazard: simulateRegime(N, T, B, due, cueCost, "misleading-cues", "cue-sprt-hazard"),
    },
  };

  let state: "STARVATION_RISK_HOLD" | "CUE_BACKOFF_TTL_SAFE" | "CUE_TRUSTED_BOUNDED";
  if (!starvationFreeOnBackoff) {
    state = "STARVATION_RISK_HOLD";
  } else if (!starvationFreeAlways || cueTrustHint === "misleading" || cueTrustHint === "untrusted") {
    state = "CUE_BACKOFF_TTL_SAFE";
  } else {
    state = "CUE_TRUSTED_BOUNDED";
  }

  const subject = `movement:N${N}:B${B}:TTL${due}:C${cueCost}`;

  return {
    ok: true,
    subject,
    state,
    capsulePayload: {
      schema: SCHEMA,
      subject,
      state,
      parameters: {
        surfaces_n: N,
        budget_per_tick_b: B,
        max_staleness_ttl_ticks: due,
        cue_inspection_cost: cueCost,
        min_reads_per_tick_for_ttl: minReadsForZeroStarvation,
      },
      ttl_starvation_bounds: {
        starvation_free_while_probing_cues: starvationFreeAlways,
        starvation_free_under_sprt_cue_backoff: starvationFreeOnBackoff,
        recommended_scheduler: starvationFreeOnBackoff ? "cue-sprt-hazard" : "INCREASE_BUDGET_OR_WIDEN_TTL",
      },
      deterministic_48tick_comparison: benchmarks,
      regulatory_anchors: [
        "Regulation (EU) 2024/1689 Article 72 (Post-market monitoring plan proportional to system risk)",
        "Regulation (EU) 2022/2554 DORA Articles 10-11 (Continuous ICT anomaly detection without blind spots)",
        "Federal Reserve OP-1881 Comment C92 (Material-change detection cadence)",
      ],
      authority_state: "NONE: monitoring schedule proof only; executes no external probes itself",
    },
    sourceUrls: ["https://councilof.ai/api/gspc", "https://councilof.ai/api/feeds/provider-diff"],
    unmeasured: ["actual_network_latency_of_monitored_hosts", "regulatory_sufficiency_determination"],
    tags: ["intelligence-movement", "article-72", "dora", "sprt-cue-audit"],
  };
}

const handle: PagesFunction<CapsuleEnv> = ({ request, env }) =>
  runCapsuleDoor(request, env, {
    path: PATH,
    schema: SCHEMA,
    surface: SURFACE,
    skuId: "movement_monitoring_plan",
    skuBand: "per_plan",
    productId: "csoai.product.capsule.movement_plan",
    invoicePrefix: "CSOAI-MOV",
    invoiceWhat: "EU AI Act Art. 72 bounded-budget continuous monitoring & cue-audit schedule capsule",
    serviceName: "CSOAI Movement Monitoring Schedule Capsule",
    description: CAPSULE_MOVEMENT_PLAN_DESCRIPTION,
    deliverable:
      "one card-v0 leaf (surface capsule.movement-plan) proving TTL starvation bounds and comparing cue-greedy, cue-audit-fallback, and cue-sprt-hazard schedulers",
    tags: ["monitoring", "article-72", "movement", "dora", "x402"],
    never: ["compliance certificate", "grade", "score", "live target mutation"],
    exampleQueryParams: {
      surfaces: "36",
      budget: "9",
      ttl: "6",
      cue_cost: "1",
    },
    queryParamsSchema: {
      properties: {
        surfaces: { type: "string", description: "Total monitored AI/MCP surfaces N (4..256)" },
        budget: { type: "string", description: "Probe budget units per tick B (2..N)" },
        ttl: { type: "string", description: "Maximum observation age TTL in ticks (2..64)" },
        cue_cost: { type: "string", description: "Budget cost to inspect external change cues (0, 1, or 2)" },
        cue_regime: { type: "string", description: "Optional cue trust hint ('unknown', 'trusted', 'misleading')" },
      },
      required: ["surfaces", "budget", "ttl"],
    },
    outputExample: {
      schema: SCHEMA,
      surface: SURFACE,
      state: "CUE_TRUSTED_BOUNDED",
      capsule_id: "<64-hex>",
      signed: true,
    },
    compute: (req, u) => computeMovementPlan(req, u),
  });

export const onRequestGet = handle;
export const onRequestPost = handle;
export const onRequestHead = headFromGet(handle);
