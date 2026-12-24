// Cloudflare Worker: runs the re-verification on a schedule and stores each report in D1.
// No public route is configured (workers_dev = false). The fetch handler is read-only and only
// becomes reachable if the owner enables a route.
import { reverify } from "./core.mjs";

async function runOnce(env, trigger) {
  let rep;
  try {
    rep = await reverify({ platform: "cloudflare-workers", trigger });
  } catch (e) {
    rep = { schema: "research.capsule-reverification/0.1", run_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
      outcome: "SOURCE_UNREADABLE", error: String(e && e.message || e), checks_total: 0, checks_matching: 0,
      comparable_sha256: null, index: { as_of: null } };
  }
  await env.DB.prepare(
    "INSERT OR REPLACE INTO runs (run_at, trigger_kind, outcome, checks_total, checks_matching, comparable_sha256, index_as_of, report) VALUES (?,?,?,?,?,?,?,?)"
  ).bind(rep.run_at, trigger, rep.outcome, rep.checks_total, rep.checks_matching, rep.comparable_sha256, rep.index.as_of, JSON.stringify(rep)).run();
  return rep;
}

export default {
  async scheduled(event, env, ctx) { ctx.waitUntil(runOnce(env, "SCHEDULED")); },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return new Response("method not allowed", { status: 405 });
    if (url.pathname === "/latest") {
      const row = await env.DB.prepare("SELECT report FROM runs ORDER BY run_at DESC LIMIT 1").first();
      return new Response(row ? row.report : "{}", { headers: { "content-type": "application/json" } });
    }
    if (url.pathname === "/history") {
      const rs = await env.DB.prepare("SELECT run_at, trigger_kind, outcome, checks_total, checks_matching, comparable_sha256, index_as_of FROM runs ORDER BY run_at DESC LIMIT 100").all();
      return new Response(JSON.stringify(rs.results), { headers: { "content-type": "application/json" } });
    }
    return new Response("not found", { status: 404 });
  },
};
