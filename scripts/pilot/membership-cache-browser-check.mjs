#!/usr/bin/env node
/**
 * Owned-server regression for a returning membership visitor, using real HTTP caching.
 * Run: node scripts/pilot/membership-cache-browser-check.mjs
 * Requires Playwright Chromium and the historical commit below in the local clone.
 * For a shallow clone: git fetch origin 0701ce9d81947852ee722feda349cfd98ccc668c
 * --control-only reproduces the unversioned entry before checking the candidate pins.
 * No request interception, hard reload or cache clearing: each navigation keeps the cache.
 */
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const previous = '0701ce9d81947852ee722feda349cfd98ccc668c';
const root = fileURLToPath(new URL('../../', import.meta.url));
const publicRoot = path.join(root, 'public');
const route = '/pilots/agent-authority/membership/';
const assets = ['membership.css', 'request-form.js', 'review-request.js', 'membership-offers.js'];
const controlOnly = process.argv.includes('--control-only');
assert.ok(process.argv.slice(2).every(arg => arg === '--control-only'), 'Only --control-only is supported');
const old = new Map(['index.html', ...assets].map(name => [name, execFileSync('git', [
  'show', `${previous}:public${route}${name}`,
], { cwd: root, env: { ...process.env, GIT_NO_LAZY_FETCH: '1' } })]));
const { chromium } = await import(process.env.CSOAI_TEST_PLAYWRIGHT_MODULE || '@playwright/test');
let phase = 'warm';
const requests = [];
const cached = [];
const pageErrors = [];
const nonGet = [];
const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://localhost');
    const pathname = decodeURIComponent(url.pathname);
    const name = pathname.startsWith(route) ? pathname.slice(route.length) || 'index.html' : null;
    if (name && assets.includes(name)) requests.push({ phase, path: req.url });
    let body;
    if (pathname === '/blank') body = Buffer.from('<!doctype html><title>Between visits</title>');
    else if (phase === 'warm' && old.has(name)) body = old.get(name);
    else {
      const file = path.resolve(publicRoot, '.' + pathname + (pathname.endsWith('/') ? 'index.html' : ''));
      assert.ok(file.startsWith(publicRoot + path.sep));
      body = await readFile(file);
      // The negative control models the previous entry URLs while serving the new form.
      if (phase === 'control' && name === 'index.html') body = Buffer.from(body.toString().replace(
        /(\.\/(?:request-form\.js|membership\.css))\?v=[a-f0-9]+/g, '$1',
      ));
    }
    const cachedAsset = /\.(js|css)$/.test(pathname);
    const type = pathname.endsWith('.js') ? 'text/javascript' : pathname.endsWith('.css') ? 'text/css'
      : pathname.endsWith('.json') ? 'application/json' : 'text/html';
    res.writeHead(200, { 'content-type': type, 'content-length': body.length,
      'cache-control': cachedAsset ? 'public, max-age=14400' : 'no-cache' });
    res.end(body);
  } catch {
    res.writeHead(404, { 'cache-control': 'no-store' });
    res.end('Not present in this owned preview');
  }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
let browser;
try {
  browser = await chromium.launch({ headless: true,
    ...(process.env.CSOAI_TEST_CHROMIUM_EXECUTABLE ? { executablePath: process.env.CSOAI_TEST_CHROMIUM_EXECUTABLE } : {}),
  });
  const context = await browser.newContext();
  const page = await context.newPage();
  page.on('pageerror', error => pageErrors.push({ phase, message: error.message }));
  page.on('request', request => { if (request.method() !== 'GET') nonGet.push(request.method()); });
  const cdp = await context.newCDPSession(page);
  const urls = new Map();
  await cdp.send('Network.enable');
  cdp.on('Network.requestWillBeSent', event => urls.set(event.requestId, event.request.url));
  cdp.on('Network.requestServedFromCache', event => {
    const url = urls.get(event.requestId);
    if (url?.startsWith(origin + route)) cached.push({ phase, path: url.slice(origin.length) });
  });
  const visit = async next => {
    await page.goto(origin + '/blank');
    phase = next;
    await page.goto(origin + route, { waitUntil: 'networkidle' });
    await page.locator('#review-request').waitFor({ state: 'visible' });
  };
  await visit('warm');
  for (const asset of assets) assert.ok(requests.some(r => r.phase === 'warm' && r.path === route + asset), `Warm ${asset}`);
  const fields = {
    organisation: 'Commissioner cache marker',
    decision: 'Can this evidence support the next procurement review?',
    claims: 'An agreed source exists — https://example.org/source',
    outcome: 'A dated report for the procurement decision.',
    recipient: 'Recipient cache marker',
    acceptance: 'Acceptance cache marker: one dated source and finding for each agreed claim.',
    date: '2026-12-21',
    recheck: 'Recheck cache marker: the next supplier release, to agree.',
  };
  const draft = async () => {
    for (const [key, value] of Object.entries(fields)) await page.locator(`#request-${key}`).fill(value);
    await page.locator('#review-request button[type="submit"]').click();
    await page.locator('#request-result').waitFor({ state: 'visible' });
    const result = await page.locator('#request-copy').inputValue();
    assert.ok(result.includes(fields.decision) && result.includes(fields.claims), 'The request was prepared');
    return result;
  };
  const newFields = ['organisation', 'recipient', 'acceptance', 'recheck'];
  await visit('control');
  const staleDraft = await draft();
  const lost = newFields.filter(key => !staleDraft.includes(fields[key]));
  assert.deepEqual(lost, newFields, 'The unversioned warm-cache control must reproduce all four omitted fields');
  assert.equal(requests.filter(r => r.phase === 'control').length, 0, 'The control must reuse the warmed asset responses');
  assert.ok(cached.some(r => r.phase === 'control' && r.path === route + 'review-request.js'), 'Chromium reports the old builder from cache');
  const result = { previous_ref: previous, observed_at: new Date().toISOString(),
    asset_cache_control: 'public, max-age=14400', html_cache_control: 'no-cache',
    control: { omitted_fields: lost, server_asset_requests: 0 }, fixed: null,
  };
  if (!controlOnly) {
    await visit('fixed');
    const fixedDraft = await draft();
    const preserved = newFields.filter(key => fixedDraft.includes(fields[key]));
    assert.deepEqual(preserved, newFields, 'The pinned candidate must preserve all four fields with the old cache still present');
    for (const asset of assets) assert.ok(requests.some(r => r.phase === 'fixed' &&
      r.path.startsWith(route + asset + '?v=')), `The versioned ${asset} was fetched`);
    assert.ok(fixedDraft.includes('No recipient acceptance or scheduled check is recorded by this request.'));
    result.fixed = { preserved_fields: preserved, versioned_assets_fetched: assets };
  }
  assert.deepEqual(pageErrors, []);
  assert.deepEqual(nonGet, []);
  console.log(JSON.stringify({ ...result, server_asset_requests: requests, browser_cache_events: cached,
    page_errors: pageErrors, non_get_requests: nonGet }, null, 2));
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
}
