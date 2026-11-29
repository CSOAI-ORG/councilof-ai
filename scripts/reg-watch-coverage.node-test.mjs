import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

test("only the watched act's proven consolidations enter its version fingerprint", () => {
  const parser = fileURLToPath(new URL("reg-watch-cellar.py", import.meta.url));
  const rdf = `<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
      xmlns:c="http://publications.europa.eu/ontology/cdm#">
    <rdf:Description rdf:about="http://publications.europa.eu/resource/celex/32024R1689">
      <c:resource_legal_consolidated_by_act_consolidated rdf:resource="http://publications.europa.eu/resource/consolidation/2008R0300%2F20260802"/>
      <c:resource_legal_consolidated_by_act_consolidated rdf:resource="http://publications.europa.eu/resource/consolidation/2024R1689%2F20260727"/>
      <c:resource_legal_consolidated_by_act_consolidated rdf:resource="http://publications.europa.eu/resource/celex/02024R1689-20240712"/>
      <c:resource_legal_consolidated_by_act_consolidated rdf:resource="http://publications.europa.eu/resource/cellar/unresolved-fixture"/>
      <c:resource_legal_amended_by_resource_legal rdf:resource="http://publications.europa.eu/resource/oj/L_202601744"/>
      <c:resource_legal_corrected_by_resource_legal rdf:resource="http://publications.europa.eu/resource/oj/L_202590802"/>
      <c:resource_legal_amendment_proposed_by_resource_legal rdf:resource="http://publications.europa.eu/resource/comnat/COM_2025_0836_FIN"/>
    </rdf:Description>
  </rdf:RDF>`;
  const run = spawnSync("python3", [parser, "32024R1689"], { input: rdf, encoding: "utf8" });
  assert.equal(run.status, 0, run.stderr);
  assert.deepEqual(JSON.parse(run.stdout), [
    ["amended_by", "oj/L_202601744"],
    ["consolidated_by", "celex/02024R1689-20240712"],
    ["consolidated_by", "consolidation/2024R1689%2F20260727"],
    ["corrected_by", "oj/L_202590802"],
    ["proposed_amendment", "comnat/COM_2025_0836_FIN"],
  ]);
});

test("all frozen instruments get a document check; changed pages need confirmation and error pages never qualify", t => {
  const root = mkdtempSync(join(tmpdir(), "reg-watch-coverage-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  mkdirSync(join(root, "scripts"));
  mkdirSync(join(root, "public", "interop"), { recursive: true });
  for (const name of ["reg-watch.mjs", "reg-watch-policy.mjs", "reg-watch-cellar.py"]) {
    cpSync(new URL(name, import.meta.url), join(root, "scripts", name));
  }
  const manifestUrl = new URL("../public/interop/frozen-provision-hashes.json", import.meta.url);
  const manifest = JSON.parse(readFileSync(manifestUrl, "utf8"));
  cpSync(manifestUrl, join(root, "public", "interop", "frozen-provision-hashes.json"));
  writeFileSync(join(root, "mock.mjs"), `
    globalThis.fetch = async url => {
      const celex = new URL(url).pathname.match(/celex\\/([0-9A-Z]+)$/)?.[1];
      const changed = celex === "32022L2464" && process.env.WATCH_FIXTURE !== "baseline";
      const badPage = celex === "32022R2554" && process.env.WATCH_FIXTURE === "challenge";
      const body = badPage ? "<title>Access check</title>" : celex
        ? '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:c="http://publications.europa.eu/ontology/cdm#"><rdf:Description rdf:about="http://publications.europa.eu/resource/celex/' + celex + '">'
          + (changed ? '<c:resource_legal_amended_by_resource_legal rdf:resource="http://publications.europa.eu/resource/oj/fixture"/>' : '')
          + '</rdf:Description></rdf:RDF>'
        : "existing instrument body";
      return new Response(body, { status: 200, headers: { "last-modified": "constant" } });
    };
  `);
  const output = join(root, "github-output");
  const snapshot = join(root, "reg-watch-state.json");
  const state = () => JSON.parse(readFileSync(snapshot, "utf8")).instruments;
  const run = mode => spawnSync(process.execPath, ["--import", "./mock.mjs", "scripts/reg-watch.mjs"], {
    cwd: root, env: { ...process.env, WATCH_FIXTURE: mode, GITHUB_OUTPUT: output }, encoding: "utf8"
  });

  const first = run("baseline");
  assert.equal(first.status, 0, first.stderr);
  const observed = state();
  const expected = [...new Set(Object.keys(manifest.anchors).map(id => id.split(":")[0]))].sort();
  assert.deepEqual(Object.values(observed).flatMap(source => source.celex ?? []).sort(), expected);
  assert.equal(Object.keys(observed).length, 5 + expected.length);

  const second = run("challenge");
  assert.equal(second.status, 0, second.stderr);
  const previous = state();
  const csrd = previous["cellar-celex-32022l2464"];
  assert.ok(csrd.pending_body_sha256);
  assert.match(previous["cellar-celex-32022r2554"].last_error, /reg-watch-cellar.py/);
  assert.equal(previous["cellar-celex-32022r2554"].body_sha256,
    observed["cellar-celex-32022r2554"].body_sha256);
  csrd.pending_first_seen = new Date(Date.now() - 3_600_000).toISOString();
  writeFileSync(snapshot, JSON.stringify({ instruments: previous }));
  const third = run("confirmed");
  assert.equal(third.status, 2, third.stderr);
  assert.equal(readFileSync(output, "utf8"), "confirmed_changes=true\n");
  const events = readdirSync(join(root, "reg-watch-events"));
  assert.equal(events.length, 1);
  const event = JSON.parse(readFileSync(join(root, "reg-watch-events", events[0]), "utf8"));
  assert.equal(event.celex, "32022L2464");
  assert.equal(event.scope, "CELLAR_RELATIONS");
  assert.equal(event.confirmations, 2);
  assert.deepEqual(event.added_references, [["amended_by", "oj/fixture"]]);
  assert.deepEqual(event.removed_references, []);
});
