/** Frozen source declarations for the existing evaluation bank contract.
 * This records consistency, not legal clearance or permission to publish.
 * Full source cards remain at immutable URLs; only rights notices are carried here.
 */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const hash = (bytes, algorithm = "sha256") => createHash(algorithm).update(bytes).digest("hex");
const sorted = values => [...new Set(values)].sort();
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const own = (value, key) => Object.hasOwn(value, key);
const byPath = (a, b) => a.path < b.path ? -1 : a.path > b.path ? 1 : 0;
const canonical = value => JSON.stringify(value, function (_key, item) {
  return item && !Array.isArray(item) && typeof item === "object"
    ? Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]])) : item;
});
export const RIGHTS_SCOPE = "SOURCE_DECLARATIONS_ONLY_NOT_LEGAL_CLEARANCE";
export const rightsPath = path => /^(?:README\.md|LICEN[CS]E(?:[._-].*)?|COPYING(?:[._-].*)?|NOTICE(?:[._-].*)?|ATTRIBUTION(?:[._-].*)?|CITATION(?:[._-].*)?)$/i.test(path);

function sourceUrl(repo, revision, path) {
  if (!/^csoai\/[a-zA-Z0-9._-]+$/.test(repo) || !/^[a-f0-9]{40}$/.test(revision))
    throw new Error("rights source requires a Council dataset and an exact Hub revision");
  return "https://huggingface.co/datasets/" + repo + "/resolve/" + revision + "/" + path;
}

function declaredLicenses(text) {
  if (typeof text !== "string" || !text.trim()) return [];
  const values = [];
  if (/\bcc[\s-]*by[\s-]*4\.0\b/i.test(text)) values.push("cc-by-4.0");
  if (/\bcc0(?:[\s-]*1\.0)?\b/i.test(text)) values.push("cc0-1.0");
  if (/\bapache(?:\s+license)?(?:\s*,?\s*version)?[\s-]*2\.0\b/i.test(text))
    values.push("apache-2.0");
  return sorted(values);
}

/** Capture exact hashes and bounded notices from bytes read at one immutable revision. */
export function captureBankRights(repo, revision, files, inventory) {
  if (!Array.isArray(inventory) || inventory.some(file => file.path.includes("/")))
    throw new Error("a complete pinned root-file inventory is required; nested sources need review");
  const source_files = [...files].sort(byPath).map(file => {
    if (!rightsPath(file.path) || typeof file.text !== "string")
      throw new Error("unsupported rights source file");
    const bytes = Buffer.from(file.text, "utf8");
    const entry = {path: file.path, url: sourceUrl(repo, revision, file.path),
      sha256: hash(bytes), git_blob_oid: hash(Buffer.concat([Buffer.from("blob " + bytes.length + "\0"), bytes]), "sha1")};
    if (file.path === "README.md") {
      const match = file.text.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/);
      const frontmatter = match?.[1] || "";
      entry.frontmatter_license = frontmatter.split(/\r?\n/).find(line => /^license\s*:/.test(line)) || null;
      entry.license_notices = file.text.slice(match?.[0].length || 0).split(/\r?\n/).filter(line => /^licen[cs]e\s*:/i.test(line));
      entry.attribution_notices = entry.license_notices.filter(line => /\b(?:attribute|credit)\b/i.test(line));
    } else {
      // NOTICE/CITATION preserve upstream credit and restrictions even when they name no licence.
      // A full licence is referenced by its immutable URL/hash; retain its identifying header.
      entry.notice = /^(?:LICEN[CS]E|COPYING)/i.test(file.path)
        ? file.text.split(/\r?\n/).filter(line => line.trim()).slice(0, 3).join("\n")
        : file.text;
    }
    return entry;
  });
  const record = {scope: RIGHTS_SCOPE, source_revision: revision,
    source_file_inventory: [...inventory].sort(byPath),
    rights_file_paths: sorted(source_files.map(file => file.path)), source_files};
  record.evidence_sha256 = evidenceDigest(record);
  return normalizeBankRights(record, repo, revision);
}

function evidenceDigest(record) {
  return hash(canonical({source_revision: record.source_revision, source_file_inventory: record.source_file_inventory,
    rights_file_paths: record.rights_file_paths, source_files: record.source_files}));
}

/** Recompute consistency from preserved declarations; never trust a stored state or badge. */
export function normalizeBankRights(record, repo, revision, checkDerived = false) {
  if (!record || record.scope !== RIGHTS_SCOPE || record.source_revision !== revision)
    throw new Error(repo + ": missing or revision-mismatched source rights");
  if (!Array.isArray(record.source_files) || !Array.isArray(record.rights_file_paths) || !Array.isArray(record.source_file_inventory))
    throw new Error(repo + ": missing rights source inventory");
  if (record.evidence_sha256 !== evidenceDigest(record))
    throw new Error(repo + ": frozen source-rights evidence digest mismatch");
  const inventoryPaths = record.source_file_inventory.map(file => file.path);
  if (inventoryPaths.length !== new Set(inventoryPaths).size
      || record.source_file_inventory.some(file => typeof file.path !== "string" || file.path.includes("/") || !/^[a-f0-9]{40}$/.test(file.git_blob_oid))
      || !same(sorted(inventoryPaths.filter(rightsPath)), record.rights_file_paths))
    throw new Error(repo + ": rights files differ from the pinned root-file inventory");
  const paths = record.source_files.map(file => file.path);
  if (paths.length !== new Set(paths).size || !same(sorted(paths), record.rights_file_paths) || !paths.includes("README.md"))
    throw new Error(repo + ": missing, duplicate or dropped rights source");
  const issues = [];
  const declarations = [];
  const attribution_notices = [];
  for (const file of record.source_files) {
    if (!rightsPath(file.path) || file.url !== sourceUrl(repo, revision, file.path)
        || !/^[a-f0-9]{64}$/.test(file.sha256) || !/^[a-f0-9]{40}$/.test(file.git_blob_oid)
        || record.source_file_inventory.find(item => item.path === file.path)?.git_blob_oid !== file.git_blob_oid)
      throw new Error(repo + ": invalid rights source pin or digest");
    if (file.path === "README.md") {
      if (!own(file, "frontmatter_license") || !Array.isArray(file.license_notices) || !Array.isArray(file.attribution_notices))
        throw new Error(repo + ": dropped source-card declaration metadata");
      const header = declaredLicenses(file.frontmatter_license);
      if (header.length !== 1 || !/^license\s*:\s*["']?(?:cc-by-4\.0|cc0-1\.0|apache-2\.0)["']?\s*$/i.test(file.frontmatter_license || ""))
        issues.push("missing-or-unrecognized-card-license");
      declarations.push(...header.map(license => ({path: file.path, location: "frontmatter", license})));
      if (!file.license_notices.length) issues.push("missing-card-license-notice");
      for (const notice of file.license_notices) {
        const values = declaredLicenses(notice);
        if (!values.length || !/^licen[cs]e\s*:\s*(?:cc[\s-]*by[\s-]*4\.0|cc0[\s-]*1\.0|apache[\s-]*2\.0)(?:[.,;]|\s|$)/i.test(notice))
          issues.push("unrecognized-card-license-notice");
        declarations.push(...values.map(license => ({path: file.path, location: "body", license})));
      }
      const credits = file.license_notices.filter(line => /\b(?:attribute|credit)\b/i.test(line));
      if (!same(file.attribution_notices, credits)) throw new Error(repo + ": dropped or conflicting attribution metadata");
      if (!credits.length) issues.push("missing-source-attribution");
      attribution_notices.push(...credits);
    } else {
      if (typeof file.notice !== "string" || !file.notice.trim())
        throw new Error(repo + ": missing rights-file notice");
      const values = declaredLicenses(file.notice);
      if (/^(?:LICEN[CS]E|COPYING)/i.test(file.path) && !values.length)
        issues.push("unrecognized-license-file:" + file.path);
      declarations.push(...values.map(license => ({path: file.path, location: "file", license})));
      if (/^(?:NOTICE|ATTRIBUTION|CITATION)/i.test(file.path)) attribution_notices.push(file.notice);
    }
  }
  const licenses = sorted(declarations.map(item => item.license));
  if (licenses.length !== 1) issues.push("conflicting-or-missing-source-licenses");
  // This first slice has only qualified the existing CC declarations, not arbitrary grants.
  if (licenses.some(value => !["cc-by-4.0", "cc0-1.0"].includes(value)))
    issues.push("source-license-needs-review");
  const derived = {
    state: issues.length ? "UNRESOLVED_SOURCE_DECLARATIONS" : "CONSISTENT_SOURCE_DECLARATIONS",
    declared_license: issues.length ? null : licenses[0],
    declarations, attribution_notices, issues: sorted(issues),
  };
  if (checkDerived && Object.entries(derived).some(([key, value]) => !same(record[key], value)))
    throw new Error(repo + ": stored rights summary differs from source declarations");
  return {scope: RIGHTS_SCOPE, source_revision: revision, source_file_inventory: record.source_file_inventory,
    rights_file_paths: record.rights_file_paths, source_files: record.source_files,
    evidence_sha256: record.evidence_sha256, ...derived};
}

/** Gate the existing publisher, including the separate Auto-Measure bank projection. */
export function publicationRightsReport({target, manifest, space_banks}) {
  if (!["pack", "auto-measure"].includes(target) || !Array.isArray(manifest?.axes) || !manifest.axes.length)
    throw new Error("missing evaluation publication contract");
  const rows = manifest.axes.map(row => {
    const repo = "csoai/" + row.bank_repo;
    return {row, repo, rights: normalizeBankRights(row.source_rights, repo, row.bank_revision, true)};
  });
  let selected = rows;
  if (target === "auto-measure") {
    if (!space_banks || typeof space_banks !== "object" || !Object.keys(space_banks).length)
      throw new Error("missing Auto-Measure bank rights");
    selected = Object.entries(space_banks).map(([repo, bank]) => {
      const found = rows.find(item => item.repo === repo);
      if (!found || bank.revision !== found.row.bank_revision || bank.sha256 !== found.row.bank_sha256
          || !same(bank.source_rights, found.rights))
        throw new Error(repo + ": Auto-Measure source rights differ from the canonical pack");
      return found;
    });
  }
  const unresolved = selected.filter(item => item.rights.state !== "CONSISTENT_SOURCE_DECLARATIONS").map(item => item.repo);
  return {state: unresolved.length ? "UNRESOLVED_SOURCE_DECLARATIONS" : "CONSISTENT_SOURCE_DECLARATIONS",
    scope: RIGHTS_SCOPE, banks: selected.length, unresolved};
}

export function checkPublicationRights(input) {
  const report = publicationRightsReport(input);
  if (report.unresolved.length)
    throw new Error("publication blocked: unresolved source declarations for " + report.unresolved.join(", "));
  return report;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (!["--check-publication", "--publication-report"].includes(process.argv[2])) throw new Error("expected publication mode");
  try {
    const check = process.argv[2] === "--check-publication" ? checkPublicationRights : publicationRightsReport;
    console.log(JSON.stringify(check(JSON.parse(readFileSync(0, "utf8")))));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 2;
  }
}
