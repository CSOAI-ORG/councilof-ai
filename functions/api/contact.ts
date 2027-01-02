/**
 * POST /api/contact — the contact & pilot/membership enquiry store.
 * Fields stored verbatim when KV (LEADS) is bound; honest `stored:false` + fallback address when not.
 * GET /api/contact — answers `{"bound": true|false}` (matching GET /api/lead) without reading keys.
 */
import { headFromGet } from "./_head";

interface Env { LEADS?: KVNamespace }

const reply = (body: unknown, status = 200) =>
  Response.json(body, {
    status,
    headers: { "cache-control": "no-store", "x-content-type-options": "nosniff" },
  });

export const onRequestPost: PagesFunction<Env> = async (ctx) => {
  let body: Record<string, unknown>;
  try { body = await ctx.request.json(); }
  catch { return reply({ error: "body must be JSON" }, 400); }

  const email = String(body.email ?? "").trim().slice(0, 200);
  const message = String(body.message ?? "").trim().slice(0, 8000);
  if (!email.includes("@") || !message) {
    return reply({ error: "email and message are required" }, 400);
  }
  const record = {
    kind: String(body.kind ?? "contact").slice(0, 40),
    email,
    name: String(body.name ?? "").trim().slice(0, 200),
    subject: String(body.subject ?? "").trim().slice(0, 300),
    message,
    at: new Date().toISOString(),
  };

  if (ctx.env.LEADS) {
    try {
      await ctx.env.LEADS.put(`contact:${record.at}:${crypto.randomUUID()}`, JSON.stringify(record));
      return reply({ ok: true, stored: true });
    } catch {
      return reply({ ok: false, stored: false, reason: "storage was not confirmed", fallback: "email contact@csoai.org directly" }, 503);
    }
  }
  return reply({ ok: true, stored: false, reason: "no datastore bound yet", fallback: "email contact@csoai.org directly" });
};

export const onRequestGet: PagesFunction<Env> = async (ctx) =>
  reply({ bound: Boolean(ctx.env.LEADS) });

export const onRequestHead = headFromGet(onRequestGet);
