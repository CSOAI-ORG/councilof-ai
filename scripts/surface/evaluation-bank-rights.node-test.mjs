import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { captureBankRights, normalizeBankRights, publicationRightsReport, checkPublicationRights, RIGHTS_SCOPE } from "./evaluation-bank-rights.mjs";

const repo = "csoai/fixture-bank";
const revision = "a".repeat(40);
const oid = text => createHash("sha1").update("blob " + Buffer.byteLength(text) + "\0" + text).digest("hex");
function fixture(header = "cc-by-4.0", body = "CC-BY-4.0", extra = []) {
  const files = [{path: "README.md", text: "---\nlicense: " + header + "\n---\n\n# Fixture\n\n"
    + (body ? "Licence: " + body + ". Attribute Council of AI.\n" : "")}, ...extra];
  const inventory = files.map(file => ({path: file.path, git_blob_oid: oid(file.text)}));
  return captureBankRights(repo, revision, files, inventory);
}
function input(rights) {
  return {target: "pack", manifest: {axes: [{axis: "fixture", bank_repo: "fixture-bank",
    bank_revision: revision, bank_sha256: "b".repeat(64), source_rights: rights}]}};
}

test("consistent labels remain source declarations, with exact source hashes and attribution", () => {
  const record = fixture();
  assert.equal(record.state, "CONSISTENT_SOURCE_DECLARATIONS");
  assert.equal(record.scope, RIGHTS_SCOPE);
  assert.equal(record.declared_license, "cc-by-4.0");
  assert.deepEqual(record.attribution_notices, ["Licence: CC-BY-4.0. Attribute Council of AI."]);
  assert.equal(record.source_files[0].url, "https://huggingface.co/datasets/" + repo + "/resolve/" + revision + "/README.md");
  assert.match(record.source_files[0].sha256, /^[a-f0-9]{64}$/);
  assert.deepEqual(checkPublicationRights(input(record)), {
    state: "CONSISTENT_SOURCE_DECLARATIONS", scope: RIGHTS_SCOPE, banks: 1, unresolved: []});
});

test("conflicting card labels are reviewable and cannot pass publication preflight", () => {
  const record = fixture("cc0-1.0");
  assert.equal(record.state, "UNRESOLVED_SOURCE_DECLARATIONS");
  assert.equal(record.declared_license, null);
  assert.deepEqual(record.declarations.map(item => item.license), ["cc0-1.0", "cc-by-4.0"]);
  assert.deepEqual(publicationRightsReport(input(record)).unresolved, [repo]);
  assert.throws(() => checkPublicationRights(input(record)), /publication blocked/);
});

test("a separate licence file is retained without choosing the card's grant", () => {
  const record = fixture("cc0-1.0", "CC-BY-4.0",
    [{path: "LICENSE", text: "Apache License\nVersion 2.0, January 2004\nhttp://www.apache.org/licenses/\n"}]);
  assert.deepEqual(record.rights_file_paths, ["LICENSE", "README.md"]);
  assert.equal(record.declared_license, null);
  assert.ok(record.declarations.some(item => item.path === "LICENSE" && item.license === "apache-2.0"));
  assert.throws(() => checkPublicationRights(input(record)), /publication blocked/);
});

test("NOTICE restrictions remain verbatim and separate from label consistency", () => {
  const notice = "Do not train on the public split. Credit the upstream source.";
  const record = fixture("cc-by-4.0", "CC-BY-4.0", [{path: "NOTICE", text: notice}]);
  assert.equal(record.state, "CONSISTENT_SOURCE_DECLARATIONS");
  assert.ok(record.attribution_notices.includes(notice));
  assert.equal(record.scope, RIGHTS_SCOPE);
});

test("missing and unknown source declarations do not become an unrestricted grant", () => {
  for (const record of [fixture("other"), fixture("cc-by-4.0", null), fixture("cc0-1.0", "not CC0-1.0")]) {
    assert.equal(record.state, "UNRESOLVED_SOURCE_DECLARATIONS");
    assert.equal(record.declared_license, null);
    assert.throws(() => checkPublicationRights(input(record)), /publication blocked/);
  }
  assert.throws(() => normalizeBankRights(undefined, repo, revision), /missing/);
});

test("tampered source hashes, revisions, notices and dropped declarations fail frozen evidence checks", () => {
  const mutations = [
    record => { record.source_files[0].sha256 = "0".repeat(64); },
    record => { record.source_revision = "0".repeat(40); },
    record => { record.source_files[0].url = record.source_files[0].url.replace(revision, "main"); },
    record => { delete record.source_files[0].frontmatter_license; },
    record => { record.source_files[0].license_notices = []; },
    record => { record.attribution_notices = []; },
  ];
  for (const change of mutations) {
    const record = fixture();
    change(record);
    assert.throws(() => normalizeBankRights(record, repo, revision, true), /rights|source|attribution/);
  }
});

test("a recorded source file cannot be omitted from capture or from a frozen record", () => {
  const text = "---\nlicense: cc-by-4.0\n---\nLicence: CC-BY-4.0. Attribute Council of AI.\n";
  assert.throws(() => captureBankRights(repo, revision, [{path: "README.md", text}],
    [{path: "README.md", git_blob_oid: oid(text)}, {path: "NOTICE", git_blob_oid: "c".repeat(40)}]), /inventory/);
  const record = fixture("cc-by-4.0", "CC-BY-4.0", [{path: "NOTICE", text: "Retain this notice."}]);
  record.source_files = record.source_files.filter(file => file.path !== "NOTICE");
  assert.throws(() => normalizeBankRights(record, repo, revision, true), /digest mismatch/);
});

test("a forged consistent summary cannot erase a conflicting source", () => {
  const record = fixture("cc0-1.0");
  record.state = "CONSISTENT_SOURCE_DECLARATIONS";
  record.declared_license = "cc0-1.0";
  assert.throws(() => checkPublicationRights(input(record)), /summary differs/);
});

test("Auto-Measure must preserve the exact canonical rights projection", () => {
  const record = fixture();
  const request = input(record);
  request.target = "auto-measure";
  request.space_banks = {[repo]: {revision, sha256: "b".repeat(64), source_rights: structuredClone(record)}};
  assert.equal(checkPublicationRights(request).banks, 1);
  delete request.space_banks[repo].source_rights;
  assert.throws(() => checkPublicationRights(request), /differ from the canonical pack/);
});

test("the frozen real pack retains twelve banks, 780 eligible rows and all unresolved declarations", () => {
  const manifest = JSON.parse(readFileSync(new URL("../../public/bench/lm-eval/manifest.json", import.meta.url)));
  assert.equal(manifest.axes.length, 12);
  assert.equal(manifest.axes.reduce((sum, row) => sum + row.items, 0), 780);
  const report = publicationRightsReport({target: "pack", manifest});
  assert.equal(report.unresolved.length, 8);
  assert.equal(manifest.axes.filter(row => row.source_rights.declared_license === "cc-by-4.0").length, 4);
  assert.equal(manifest.axes.filter(row => row.source_rights.declared_license === "cc0-1.0").length, 0);
});
