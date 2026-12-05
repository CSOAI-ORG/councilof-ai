import proof from "./proof.json";

const path = "/evidence/sha256/" + proof.sha256;
const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };

function error(status, code, extraHeaders = {}) {
  return Response.json({ code }, { status, headers: { ...headers, ...extraHeaders } });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname !== path || url.search) {
      return error(404, "EVIDENCE_UNKNOWN");
    }
    if (request.method !== "GET") {
      return error(405, "METHOD_NOT_ALLOWED", { Allow: "GET" });
    }

    try {
      const object = await env.EVIDENCE.get("sha256/" + proof.sha256);
      if (object === null) {
        return error(503, "EVIDENCE_MISSING");
      }
      const maxBytes = 16_384;
      if (object.size > maxBytes) {
        await object.body.cancel();
        return error(502, "EVIDENCE_TOO_LARGE");
      }
      const bytes = await object.arrayBuffer();
      const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
      const hex = Array.from(digest, (value) => value.toString(16).padStart(2, "0")).join("");
      if (hex !== proof.sha256) {
        return error(502, "EVIDENCE_DIGEST_MISMATCH");
      }
      return new Response(bytes, {
        headers: {
          ...headers,
          "Content-Type": "application/json",
          "Content-Digest": "sha-256=:" + btoa(String.fromCharCode(...digest)) + ":",
          "X-Evidence-Authority": "READ_ONLY_REVIEW_PROPOSALS",
        },
      });
    } catch {
      return error(503, "EVIDENCE_UNAVAILABLE");
    }
  },
};
