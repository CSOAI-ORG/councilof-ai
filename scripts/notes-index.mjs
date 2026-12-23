#!/usr/bin/env node
/**
 * notes-index.mjs — derive public/notes/index.json from the static note pages in public/notes/<slug>/index.html.
 *
 * Each row is read from its page: title (<title>, without the site suffix), description (meta description),
 * canonical URL, and date — the page's first <time datetime> (the measurement date), else its
 * article:published_time meta. A page with no date is listed with date null and never dated by this script.
 * /feed.xml reads this file, so a note reaches the feed with the page's own date and words, nothing typed.
 *
 * Run:  node scripts/notes-index.mjs          (write)
 *       node scripts/notes-index.mjs --check  (exit 1 if the committed file differs)
 */
import { readFileSync, readdirSync, existsSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const DIR = "public/notes";
const OUT = join(DIR, "index.json");
const unesc = (s) => s.replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
const pick = (html, re) => { const m = html.match(re); return m ? unesc(m[1].trim()) : null; };

export function rowFor(slug, html) {
  const title = (pick(html, /<title>([^<]*)<\/title>/) || slug).replace(/\s*\|\s*Council of AI\s*$/, "");
  const date = pick(html, /<time[^>]*datetime="([0-9]{4}-[0-9]{2}-[0-9]{2})"/) || pick(html, /<meta property="article:published_time" content="([0-9]{4}-[0-9]{2}-[0-9]{2})"/);
  return {
    slug,
    title,
    description: pick(html, /<meta name="description" content="([^"]*)"/),
    url: pick(html, /<link rel="canonical" href="([^"]*)"/) || `https://councilof.ai/notes/${slug}/`,
    date,
  };
}

export function build() {
  const rows = readdirSync(DIR, { withFileTypes: true })
    .filter((d) => d.isDirectory() && existsSync(join(DIR, d.name, "index.html")))
    .map((d) => rowFor(d.name, readFileSync(join(DIR, d.name, "index.html"), "utf8")))
    .sort((a, b) => (b.date || "").localeCompare(a.date || "") || a.slug.localeCompare(b.slug));
  return { schema: "csoai.notes-index/0.1", generated_by: "scripts/notes-index.mjs", notes: rows };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const json = JSON.stringify(build(), null, 1) + "\n";
  if (process.argv.includes("--check")) {
    const cur = existsSync(OUT) ? readFileSync(OUT, "utf8") : "";
    if (cur !== json) { console.error("notes-index: public/notes/index.json is stale; run node scripts/notes-index.mjs"); process.exit(1); }
    console.log("notes-index: up to date");
  } else {
    writeFileSync(OUT, json);
    console.log(`notes-index: ${JSON.parse(json).notes.length} notes`);
  }
}
