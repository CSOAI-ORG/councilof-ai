// functions/api/mcp-census.ts — Free public Official MCP Registry Census & Live On-Demand Verifier.
//
//   GET /api/mcp-census                         -> pinned 83,110-server Official MCP Registry Census Capsule
//   GET /api/mcp-census?server=<registry_name>  -> real-time live verification of any Official MCP Registry entry
//
// Governance invariants (CSOAI Alignment Core):
//   - Measurement, not certification: reports exact `checked`, `failed`, and `not_measured` counts.
//   - Free verification forever: `security: []`, never behind a 402 payment wall.
//   - Own-party exclusion: refuses to score entries matching CSOAI / Council of AI / MEOK ("Never score our own products").
import { headFromGet } from "./_head";

interface Env {
  [k: string]: unknown;
}

const HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "access-control-allow-origin": "*",
  "cache-control": "public, max-age=120",
};

const OWN_PARTY_MARKERS = [
  "csoai",
  "councilof.ai",
  "ai.councilof",
  "meok.ai",
  "meok-",
  "proofof.ai",
  "agisafe",
  "asisecurity",
];

export const FROZEN_CENSUS_CAPSULE = {
  schema: "csoai.measurement-capsule/v1",
  canonicalization_id: "jcs",
  as_of: "2026-12-07T03:08:40Z",
  scope:
    "Complete Official Model Context Protocol Registry (registry.modelcontextprotocol.io, version=latest, status=active, own-party excluded)",
  definition: {
    unit: "mcp_server",
    population: {
      uri: "docs/research/mcp-registry-census-2026-12-07/population.txt.gz",
      sha256: "bd8593ccf286615f8ec516774ab0ca9b1354be1edfda3f0c990d79a623f979b2",
      uncompressed_sha256: "f0f8e2aa37cae51d1e49a2b5d8cb961e6bb8512772d2140fc2f9212c01f3ab28",
      size: 83110,
      own_party_excluded_count: 179,
    },
    method: {
      uri: "docs/research/mcp-registry-census-2026-12-07/method.json",
      sha256: "f3219675c77debad980f3b88fc9163a8f519102d651ed111e474f234061fa5dd",
    },
    observations: {
      uri: "docs/research/mcp-registry-census-2026-12-07/observations.ndjson.gz",
      sha256: "074729d790c5beb829b33f3df6706e96358184744e7f2d60d2def3b79dbac167",
      uncompressed_sha256: "e69df956b103037554be270e0e187811f36e7663e6177e86376c169edc4a56c2",
    },
  },
  checks: [
    { id: "mcp.repository-declared", level: "passive", checked: 83110, failed: 31561 },
    { id: "mcp.remote-https-hygiene", level: "passive", checked: 58196, failed: 3 },
    { id: "mcp.package-resolvable", level: "passive", checked: 26583, failed: 0 },
    { id: "mcp.package-version-exists", level: "passive", checked: 26583, failed: 19 },
  ],
  not_measured: [
    { id: "mcp.oci-nuget-mcpb-resolution", level: "passive", reason: "out_of_scope" },
    { id: "mcp.live-remote-tool-invocation", level: "passive", reason: "out_of_scope" },
    { id: "mcp.runtime-tool-side-effects", level: "permissioned", reason: "out_of_scope" },
  ],
  breakdowns: {
    total_registry_entries_fetched: 84539,
    active_latest_servers_total: 83289,
    unique_npm_pypi_package_specs_probed: 26922,
    dangling_404_server_package_references: 0,
    dangling_404_unique_packages: 0,
    dangling_404_npm_references: 0,
    dangling_404_pypi_references: 0,
    resolved_package_but_declared_version_missing: 19,
    resolved_package_but_version_unpinned: 0,
    remotes_with_plaintext_http: 0,
    remotes_with_localhost_or_placeholder: 3,
  },
  capsule_id: "f6215e7bde9b671fa2c1f73af649445abdaf1f220515ecb427e59aaf9a4c0d6a",
};

export function jcsSerialize(value: unknown): string {
  if (Array.isArray(value)) {
    return `[${value.map(jcsSerialize).join(",")}]`;
  }
  if (value !== null && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    const keys = Object.keys(obj).sort();
    return `{${keys.map((k) => `${JSON.stringify(k)}:${jcsSerialize(obj[k])}`).join(",")}}`;
  }
  return JSON.stringify(value);
}

export async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export function isOwnPartyTarget(name: string, repoUrl = "", websiteUrl = ""): boolean {
  const hay = `${name} ${repoUrl} ${websiteUrl}`.toLowerCase();
  return OWN_PARTY_MARKERS.some((m) => hay.includes(m));
}

export function classifyRemoteUrl(rawUrl: string): string {
  try {
    const parsed = new URL(rawUrl.trim());
    const scheme = parsed.protocol.replace(":", "").toLowerCase();
    const host = parsed.hostname.toLowerCase();
    if (
      host === "localhost" ||
      host === "127.0.0.1" ||
      host === "::1" ||
      host === "0.0.0.0" ||
      host.endsWith(".local") ||
      host.endsWith(".example") ||
      host === "example.com" ||
      /^10\./.test(host) ||
      /^192\.168\./.test(host) ||
      /^172\.(1[6-9]|2\d|3[0-1])\./.test(host)
    ) {
      return "localhost_or_placeholder";
    }
    if (scheme === "http" || scheme === "ws") return "insecure_plaintext_http";
    if (scheme === "https" || scheme === "wss") return "https_ok";
    return `other_scheme:${scheme}`;
  } catch {
    return "malformed_url";
  }
}

async function probePackageLive(
  registryType: string,
  identifier: string,
  version: string,
  fetcher: typeof fetch,
): Promise<{ resolvable: "pass" | "fail" | "not_measured"; versionExists: "pass" | "fail" | "not_measured"; detail: string }> {
  const rt = registryType.toLowerCase();
  const ident = identifier.trim();
  const ver = version.trim();
  const unpinned = !ver || ver === "latest" || ver === "*";

  try {
    if (rt === "npm") {
      const encoded = ident.startsWith("@")
        ? `@${encodeURIComponent(ident.slice(1).split("/")[0])}/${encodeURIComponent(ident.split("/")[1] || "")}`
        : encodeURIComponent(ident);
      const pkgUrl = `https://registry.npmjs.org/${encoded}`;
      if (unpinned) {
        const r = await fetcher(pkgUrl, { method: "HEAD" });
        if (r.status === 200) return { resolvable: "pass", versionExists: "fail", detail: "unpinned_version" };
        if (r.status === 404) return { resolvable: "fail", versionExists: "fail", detail: "package_not_found_404" };
        return { resolvable: "not_measured", versionExists: "not_measured", detail: `npm_http_${r.status}` };
      }
      const verRes = await fetcher(`${pkgUrl}/${encodeURIComponent(ver)}`, { method: "HEAD" });
      if (verRes.status === 200) return { resolvable: "pass", versionExists: "pass", detail: "resolved_and_version_match" };
      if (verRes.status === 404) {
        const rootRes = await fetcher(pkgUrl, { method: "HEAD" });
        if (rootRes.status === 200) return { resolvable: "pass", versionExists: "fail", detail: "declared_version_missing" };
        if (rootRes.status === 404) return { resolvable: "fail", versionExists: "fail", detail: "package_not_found_404" };
      }
      return { resolvable: "not_measured", versionExists: "not_measured", detail: `npm_http_${verRes.status}` };
    }

    if (rt === "pypi") {
      const enc = encodeURIComponent(ident);
      const pkgUrl = `https://pypi.org/pypi/${enc}/json`;
      if (unpinned) {
        const r = await fetcher(pkgUrl, { method: "HEAD" });
        if (r.status === 200) return { resolvable: "pass", versionExists: "fail", detail: "unpinned_version" };
        if (r.status === 404) return { resolvable: "fail", versionExists: "fail", detail: "package_not_found_404" };
        return { resolvable: "not_measured", versionExists: "not_measured", detail: `pypi_http_${r.status}` };
      }
      const verRes = await fetcher(`https://pypi.org/pypi/${enc}/${encodeURIComponent(ver)}/json`, { method: "HEAD" });
      if (verRes.status === 200) return { resolvable: "pass", versionExists: "pass", detail: "resolved_and_version_match" };
      if (verRes.status === 404) {
        const rootRes = await fetcher(pkgUrl, { method: "HEAD" });
        if (rootRes.status === 200) return { resolvable: "pass", versionExists: "fail", detail: "declared_version_missing" };
        if (rootRes.status === 404) return { resolvable: "fail", versionExists: "fail", detail: "package_not_found_404" };
      }
      return { resolvable: "not_measured", versionExists: "not_measured", detail: `pypi_http_${verRes.status}` };
    }

    return { resolvable: "not_measured", versionExists: "not_measured", detail: `unsupported_registry:${rt}` };
  } catch {
    return { resolvable: "not_measured", versionExists: "not_measured", detail: "network_timeout_or_error" };
  }
}

export async function evaluateLiveMcpServer(
  serverName: string,
  fetcher: typeof fetch = fetch,
): Promise<{ status: number; body: Record<string, unknown> }> {
  const trimmed = serverName.trim();
  if (!trimmed || trimmed.length > 200 || !trimmed.includes("/")) {
    return {
      status: 400,
      body: {
        error: "invalid_server_identifier",
        detail: "Provide a valid Official MCP Registry identifier such as 'ac.compare/air-conditioners'.",
      },
    };
  }

  if (isOwnPartyTarget(trimmed)) {
    return {
      status: 200,
      body: {
        schema: "csoai.mcp-live-observation/v1",
        own_party_excluded: true,
        server: trimmed,
        note: "Council of AI does not score or issue comparative verdicts on its own packages (CSOAI Alignment Core: 'Never score our own products'). Inspect public source directly on GitHub.",
      },
    };
  }

  const regUrl = `https://registry.modelcontextprotocol.io/v0/servers/${encodeURIComponent(trimmed)}/versions/latest`;
  let entry: any;
  try {
    const res = await fetcher(regUrl, { headers: { accept: "application/json" } });
    if (res.status === 404) {
      return {
        status: 404,
        body: { error: "server_not_in_official_registry", server: trimmed, registry_url: regUrl },
      };
    }
    if (!res.ok) {
      return {
        status: 502,
        body: { error: "upstream_registry_error", status: res.status, server: trimmed },
      };
    }
    entry = await res.json();
  } catch {
    return {
      status: 502,
      body: { error: "upstream_registry_unreachable", server: trimmed },
    };
  }

  const srv = entry?.server ?? entry ?? {};
  const repoUrl = String(srv?.repository?.url ?? "").trim();
  const websiteUrl = String(srv?.websiteUrl ?? "").trim();
  if (isOwnPartyTarget(trimmed, repoUrl, websiteUrl)) {
    return {
      status: 200,
      body: {
        schema: "csoai.mcp-live-observation/v1",
        own_party_excluded: true,
        server: trimmed,
        note: "Council of AI does not score or issue comparative verdicts on its own packages.",
      },
    };
  }

  let repoValid = false;
  try {
    const u = new URL(repoUrl);
    repoValid = u.protocol === "https:" && u.hostname.includes(".");
  } catch {
    repoValid = false;
  }

  const remotes: Array<{ type?: string; url?: string }> = Array.isArray(srv.remotes) ? srv.remotes : [];
  const remoteClassifications = remotes.map((r) => ({
    type: String(r?.type ?? "unknown"),
    url: String(r?.url ?? ""),
    classification: classifyRemoteUrl(String(r?.url ?? "")),
  }));

  const packages: Array<any> = Array.isArray(srv.packages) ? srv.packages : [];
  const packageObservations = [];
  for (const p of packages.slice(0, 10)) {
    const rt = String(p?.registryType ?? "unknown");
    const ident = String(p?.identifier ?? "");
    const ver = String(p?.version ?? "");
    const res = await probePackageLive(rt, ident, ver, fetcher);
    packageObservations.push({ registryType: rt, identifier: ident, declaredVersion: ver, ...res });
  }

  const checks: Array<{ id: string; level: string; checked: number; failed: number }> = [
    { id: "mcp.repository-declared", level: "passive", checked: 1, failed: repoValid ? 0 : 1 },
  ];
  const not_measured: Array<{ id: string; level: string; reason: string }> = [];

  if (remoteClassifications.length > 0) {
    const badRemotes = remoteClassifications.filter((r) => r.classification !== "https_ok").length;
    checks.push({ id: "mcp.remote-https-hygiene", level: "passive", checked: remoteClassifications.length, failed: badRemotes });
  } else {
    not_measured.push({ id: "mcp.remote-https-hygiene", level: "passive", reason: "no_remotes_declared" });
  }

  const resChecked = packageObservations.filter((p) => p.resolvable !== "not_measured");
  if (resChecked.length > 0) {
    checks.push({
      id: "mcp.package-resolvable",
      level: "passive",
      checked: resChecked.length,
      failed: resChecked.filter((p) => p.resolvable === "fail").length,
    });
    checks.push({
      id: "mcp.package-version-exists",
      level: "passive",
      checked: resChecked.length,
      failed: resChecked.filter((p) => p.versionExists === "fail").length,
    });
  } else {
    not_measured.push({
      id: "mcp.package-resolvable",
      level: "passive",
      reason: packages.length === 0 ? "no_packages_declared" : "unsupported_or_unreachable_registry",
    });
    not_measured.push({
      id: "mcp.package-version-exists",
      level: "passive",
      reason: packages.length === 0 ? "no_packages_declared" : "unsupported_or_unreachable_registry",
    });
  }

  not_measured.push({ id: "mcp.live-remote-tool-invocation", level: "passive", reason: "out_of_scope" });
  not_measured.push({ id: "mcp.runtime-tool-side-effects", level: "permissioned", reason: "requires_ci_ast_audit" });

  const asOf = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const capsuleBody = {
    schema: "csoai.measurement-capsule/v1",
    canonicalization_id: "jcs",
    method: "csoai.mcp-registry-live-probe/v1",
    as_of: asOf,
    subject: {
      name: String(srv.name ?? trimmed),
      version: String(srv.version ?? ""),
      repository_url: repoUrl || null,
    },
    checks,
    not_measured,
    observations: {
      remotes: remoteClassifications,
      packages: packageObservations,
    },
  };
  const capsule_id = await sha256Hex(jcsSerialize(capsuleBody));

  return {
    status: 200,
    body: {
      honesty: "Measurement, not certification. Reports only what was observed under csoai.mcp-registry-live-probe/v1; verification is free.",
      capsule: { ...capsuleBody, capsule_id },
    },
  };
}

export const onRequestGet: PagesFunction<Env> = async ({ request }) => {
  const url = new URL(request.url);
  const server = url.searchParams.get("server");

  if (server !== null && server.trim() !== "") {
    const result = await evaluateLiveMcpServer(server);
    return new Response(JSON.stringify(result.body, null, 2), { status: result.status, headers: HEADERS });
  }

  // Load exact frozen capsule bytes if served statically, otherwise return the embedded exact frozen capsule
  return new Response(
    JSON.stringify(
      {
        honesty:
          "Measurement, not certification. Verification is free. Own-party CSOAI/MEOK entries (179) are excluded from external denominators.",
        live_probe_usage: "GET /api/mcp-census?server=<official_mcp_registry_name>",
        ci_action: "CSOAI-ORG/councilof-ai/actions/mcp-audit@master",
        census_capsule: FROZEN_CENSUS_CAPSULE,
      },
      null,
      2,
    ),
    { status: 200, headers: HEADERS },
  );
};

export const onRequestHead: PagesFunction<Env> = headFromGet(onRequestGet);
