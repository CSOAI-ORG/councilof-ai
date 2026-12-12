#!/usr/bin/env node
/**
 * local-path-link-gate — no published page links to a developer's disk.
 *
 * WHY (site audit 2026-12-01, P0-5). Three published blog posts carried twelve links of the form
 * href="/Users/<name>/workspace_for_ai/...": paths on one laptop, which every reader got as a 404
 * and which told every reader where the files live on that laptop. Nothing in the build looked for
 * them. This gate fails when a link, image or form target points at a local path:
 *
 *   href|src|action = "/Users/..."   (an absolute macOS home path)
 *   href|src|action = "file://..."   (a local-file URL)
 *
 * It reads attribute contexts only, so a bundled library that mentions the string "file://" in
 * its code (the MCP SDK in /native-panel/ does) is not a finding. A backslash-escaped quote is
 * matched too, so HTML held inside a JS/TS string literal (client/src/data/blog-content.ts) is
 * caught at the source, before the prerender turns it into a page.
 *
 *   node scripts/local-path-link-gate.mjs --selftest
 *   node scripts/local-path-link-gate.mjs --html dist/client     # the built tree: its HTML pages
 *   node scripts/local-path-link-gate.mjs client/src             # page sources, string literals included
 *   node scripts/local-path-link-gate.mjs --html public           # static pages under public/
 *
 * Exit 0 = no local-path link. Exit 1 = at least one, each printed with file and line.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { extname, join, relative } from "node:path";

// Attribute names in either case; the path is case-sensitive (/users/ is an ordinary route).
const LOCAL_LINK = /\b(?:href|src|action|HREF|SRC|ACTION)\s*=\s*\\?["']?\s*(?:[Ff][Ii][Ll][Ee]:\/\/|\/Users\/)/g;
const SOURCE_EXT = new Set([".html", ".htm", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".json", ".md", ".mdx"]);
const SKIP_DIRS = new Set(["node_modules", ".git", "assets", "proofs", "cards", "signed"]);
const SKIP_FILE = /\.(?:test|spec)\.[cm]?[jt]sx?$|\.node-test\.mjs$/;

/** Every finding in one text: [{ line, match }]. */
export function findLocalLinks(text) {
  const out = [];
  for (const m of String(text).matchAll(LOCAL_LINK)) {
    const line = text.slice(0, m.index).split("\n").length;
    out.push({ line, match: text.slice(m.index, m.index + 80).split("\n")[0] });
  }
  return out;
}

function* walk(dir, htmlOnly) {
  let entries = [];
  try {
    entries = readdirSync(dir, { withFileTypes: true });
  } catch {
    return;
  }
  for (const e of entries) {
    const p = join(dir, e.name);
    if (e.isDirectory()) {
      if (!SKIP_DIRS.has(e.name)) yield* walk(p, htmlOnly);
      continue;
    }
    const ext = extname(e.name).toLowerCase();
    if (SKIP_FILE.test(e.name)) continue;
    if (htmlOnly ? ext === ".html" || ext === ".htm" : SOURCE_EXT.has(ext)) yield p;
  }
}

function selftest() {
  const cases = [
    ['<a href="/Users/someone/workspace_for_ai/notes.md">notes</a>', 1],
    ["<a href='file:///tmp/x.html'>x</a>", 1],
    ['<img src="file://C:/x.png">', 1],
    ['"content": "<a href=\\"/Users/someone/x.mjs\\"><code>x.mjs</code></a>"', 1],
    ['<a href="/users/">a public route, lower case</a>', 0],
    ['uri:c().startsWith("file://")', 0],
    ['<p>Run python3 against /Users/someone/x.json on your own machine.</p>', 0],
    ['<a href="https://example.org/Users/x">an external path</a>', 0],
  ];
  let ok = true;
  for (const [text, want] of cases) {
    const got = findLocalLinks(text).length;
    if (got !== want) {
      ok = false;
      console.error(`local-path-link-gate --selftest: expected ${want} finding(s), got ${got}: ${text}`);
    }
  }
  if (!ok) process.exit(1);
  console.log(`local-path-link-gate --selftest: PASS (${cases.length} cases)`);
}

const args = process.argv.slice(2);
if (args.includes("--selftest")) {
  selftest();
} else {
  const roots = args.filter((a) => !a.startsWith("--"));
  if (!roots.length) {
    console.error("usage: node scripts/local-path-link-gate.mjs [--selftest] [--html] <dir|file>...");
    process.exit(2);
  }
  const findings = [];
  let files = 0;
  for (const root of roots) {
    let st;
    try {
      st = statSync(root);
    } catch {
      console.error(`local-path-link-gate: ${root} does not exist`);
      process.exit(2);
    }
    // --html judges a tree by its pages (a built tree, or public/ with its data files); without it
    // every text source is read, which is how HTML held in a TS string literal is caught.
    const htmlOnly = args.includes("--html");
    const list = st.isDirectory() ? walk(root, htmlOnly) : [root];
    for (const f of list) {
      files++;
      for (const hit of findLocalLinks(readFileSync(f, "utf8"))) findings.push(`${relative(process.cwd(), f)}:${hit.line}: ${hit.match}`);
    }
  }
  if (findings.length) {
    console.error(`✗ local-path-link-gate: ${findings.length} link(s) to a local path (href/src/action = /Users/… or file://):`);
    for (const f of findings.slice(0, 40)) console.error(`  ${f}`);
    if (findings.length > 40) console.error(`  … and ${findings.length - 40} more`);
    console.error("  Link the published artefact (a councilof.ai, GitHub or Hugging Face URL) or remove the link.");
    process.exit(1);
  }
  console.log(`✓ local-path-link-gate: no local-path links in ${files} file(s) under ${roots.join(", ")}`);
}
