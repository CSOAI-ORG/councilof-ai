import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(new URL('./generate-sitemap.mjs', import.meta.url), 'utf8');
const loop = source.slice(source.indexOf('let blogSkipped = 0;'), source.indexOf('// The AEO answer explainers.'));
assert.ok(loop.includes('for (const slug of blogSlugs)'));
// Built exactly as generate-sitemap.mjs builds it (#3070): the reviewed publication manifest.
const publishedBlog = new Set((JSON.parse(readFileSync(new URL('../client/src/data/blog-published.json', import.meta.url), 'utf8')).published || []).map((p) => p && p.slug).filter(Boolean));
test('only the reviewed slugs are published', () => {
  assert.deepEqual([...publishedBlog].sort(), [
    'gspc-g2-comparison-group-2026-10-14',
    'how-to-verify-an-ai-measurement',
    'keeping-ai-claims-current',
    'measurement-capsules-checking-a-corrected-source',
    // 1 Nov measurement series, restored 2026-11-02 (PR #3766).
    'owasp-asi-ten-of-ten',
    'the-leaderboard-illusion-is-real',
    'we-attack-ourselves-every-night',
  ]);
});
function enumerate(withdrawn, published = publishedBlog) {
  const state = {
    blogSlugs: ['built', 'redirected', 'unbuilt'],
    builtBlog: new Set(['built', 'redirected']),
    redirectRules: new Map([['/blog/redirected', '/blog/']]),
    reviewNoticePaths: new Set(withdrawn ? ['/blog/:slug'] : []),
    publishedBlog: published,
    seen: new Set(['/services/']), paths: ['/services/'],
  };
  vm.runInNewContext(loop, state);
  return state.paths;
}
test('withdrawn dynamic articles stay out even when their snapshots exist', () => {
  assert.deepEqual([...enumerate(true)], ['/services/']);
});
test('restored articles regain canonical discovery without unbuilt or redirected slugs', () => {
  assert.deepEqual([...enumerate(false)], ['/services/', '/blog/built/']);
});
test('while withdrawn, only a slug in the published manifest is listed (never unbuilt or redirected)', () => {
  assert.deepEqual([...enumerate(true, new Set(['built', 'redirected', 'unbuilt']))], ['/services/', '/blog/built/']);
});

// 2026-09-14: the sitemap reconciles against public/_redirects, so the redirects generator has to
// have written THIS build's file first. package.json ran them the other way round; every route
// added since the last committed _redirects was listed bare and answered 308 live
// (/quickstart, /stablecoins, /wrappers).
test('build:client regenerates _redirects before the sitemap reads it', () => {
  const pkg = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'));
  const build = pkg.scripts['build:client'];
  const redirects = build.indexOf('scripts/generate-redirects.mjs');
  const sitemap = build.indexOf('scripts/generate-sitemap.mjs');
  assert.ok(redirects >= 0 && sitemap >= 0, 'both generators must be in build:client');
  assert.ok(redirects < sitemap, 'generate-redirects.mjs must run before generate-sitemap.mjs');
});

test('client-side <Redirect> alias routes are never listed', () => {
  const xml = readFileSync(new URL('../public/sitemap.xml', import.meta.url), 'utf8');
  const app = readFileSync(new URL('../client/src/App.tsx', import.meta.url), 'utf8');
  const aliases = [...app.matchAll(/<Route\b[^>]*?\bpath="([^":]+)"[^>]*>\s*\{\s*\(\)\s*=>\s*<Redirect\b/g)].map((x) => x[1]);
  assert.ok(aliases.includes('/lookup'), 'alias detector must see the known /lookup alias');

  // /governance is a deliberate exception: the static discovery bundle owns the clean URL at
  // the edge, while the remaining React Redirect is a retired compatibility alias behind it.
  // Keep the exception fail-closed by requiring both the static owner and the redirect generator's
  // explicit reviewed-ownership declaration.
  const staticOwnedAliases = new Set(['/governance']);
  const redirectGenerator = readFileSync(new URL('./generate-redirects.mjs', import.meta.url), 'utf8');
  for (const a of staticOwnedAliases) {
    assert.ok(existsSync(new URL('../public' + a + '/index.html', import.meta.url)), a + ' static owner is missing');
    assert.ok(redirectGenerator.includes('"' + a + '"'), a + ' static ownership is not reviewed by redirect generation');
  }

  for (const a of aliases) {
    if (staticOwnedAliases.has(a)) continue;
    assert.ok(!xml.includes('<loc>https://councilof.ai' + a + '</loc>') && !xml.includes('<loc>https://councilof.ai' + a + '/</loc>'), a + ' is a client-side alias');
  }
});
