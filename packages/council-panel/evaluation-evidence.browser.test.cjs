/* Owned local browser fixture. No hosted account, model, receiver or human decision. */
const {chromium} = require('playwright-core');
const fs = require('node:fs/promises'), http = require('node:http'), path = require('node:path');
const assert = require('node:assert/strict'), {createHash} = require('node:crypto');
const ROOT = path.resolve(__dirname, '../..');
const hash = value => createHash('sha256').update(value).digest('hex');
const canon = value => Array.isArray(value) ? '[' + value.map(canon).join(',') + ']' : value && typeof value === 'object' ? '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + canon(value[k])).join(',') + '}' : JSON.stringify(value);
const bytes = value => {
  value.event_id = 'sha256:' + hash(canon(Object.fromEntries(Object.entries(value).filter(([k]) => !['event_id', 'signature', 'anchors'].includes(k)))));
  return Buffer.from(canon(value) + '\n');
};

(async () => {
  const html = await fs.readFile(path.join(ROOT, 'public/native-panel/index.html'));
  const fixture = await fs.readFile(path.join(__dirname, 'fixtures/evaluation-evidence.json'));
  const server = http.createServer((req, res) => {res.writeHead(200, {'content-type': 'text/html; charset=utf-8'});res.end(html);});
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  let browser;
  const checks = [], remote = [], errors = [];
  try {
    browser = await chromium.launch({headless: true, ...(process.env.PANEL_BROWSER_EXECUTABLE ? {executablePath: process.env.PANEL_BROWSER_EXECUTABLE} : {})});
    const context = await browser.newContext({acceptDownloads: true, viewport: {width: 430, height: 1000}});
    await context.route('**/*', route => {if (route.request().url().startsWith(origin + '/')) return route.continue();remote.push(route.request().url());return route.abort();});
    const page = await context.newPage();page.on('pageerror', error => errors.push(error.message));
    await page.goto(origin);await page.locator('#tab-evidence').click();
    const choose = async (buffer, name = 'evidence.json') => page.locator('#evaluation-file').setInputFiles({name, mimeType: 'application/json', buffer});
    const ready = () => page.waitForFunction(() => !document.getElementById('evaluation-review-save').disabled);
    const refused = () => page.waitForFunction(() => document.getElementById('evaluation-status').textContent !== 'Reading selected local evidence…' && document.getElementById('evaluation-review-save').disabled);
    await choose(fixture);await ready();
    await page.getByText('Review exactly what will be saved', {exact: true}).click();
    assert.match(await page.locator('#evaluation-status').innerText(), /Unsigned local review candidate/);
    assert.match(await page.locator('#evaluation-details').innerText(), /HOLD · not established/);
    assert.match(await page.locator('#evaluation-details').innerText(), new RegExp(hash(fixture)));
    checks.push('unsigned-import-and-exact-file-hash-visible');

    const downloadPromise = page.waitForEvent('download');await page.locator('#evaluation-review-save').click();
    const download = await downloadPromise, stream = await download.createReadStream(), parts = [];
    for await (const part of stream) parts.push(part);
    const draft = JSON.parse(Buffer.concat(parts));
    assert.equal(draft.artifact.sha256, hash(fixture));assert.equal(draft.disposition, 'HOLD');
    assert.equal(draft.executionAllowed, false);assert.equal(draft.sent, false);assert.equal(draft.authorityProfileRecorded, false);
    checks.push('downloaded-draft-is-unsent-and-bound-to-import');

    const changed = Buffer.concat([fixture, Buffer.from('\n')]);await choose(changed);await ready();
    const changedDraft = JSON.parse(await page.locator('#evaluation-preview').innerText());
    assert.equal(changedDraft.artifact.sha256, hash(changed));assert.notEqual(changedDraft.artifact.sha256, draft.artifact.sha256);
    checks.push('changed-file-replaces-pending-binding');

    let event = JSON.parse(fixture);event.schema = 'unknown-schema';await choose(bytes(event));await refused();
    assert.match(await page.locator('#evaluation-preview').innerText(), /No review draft/);
    checks.push('unknown-schema-clears-prior-draft');

    event = JSON.parse(fixture);event.observed.appraisal.reportedRunState = 'running';await choose(bytes(event));await refused();
    checks.push('incomplete-matched-result-refused');

    event = JSON.parse(fixture);event.state = 'UNCHECKABLE';
    Object.assign(event.observed.appraisal, {reportedExportState: 'failed', evidenceState: 'EXPORT_FAILED', disposition: 'HOLD', manifestDigest: null, cardDigest: null});
    await choose(bytes(event));await ready();
    const failedDraft = JSON.parse(await page.locator('#evaluation-preview').innerText());
    assert.equal(failedDraft.observation.reported_run_state, 'completed');assert.equal(failedDraft.observation.reported_export_state, 'failed');
    assert.equal(failedDraft.disposition, 'HOLD');checks.push('failed-export-keeps-run-and-export-states-separate');

    event = JSON.parse(fixture);event.observed.execution_allowed = true;await choose(bytes(event));await refused();
    checks.push('asserted-effect-grant-refused');

    event = JSON.parse(fixture);event.observed.reported_model_name = '<img src=x onerror="window.evidenceTextExecuted=true">';
    await choose(bytes(event));await ready();
    assert.equal(await page.locator('#evaluation-details img').count(), 0);assert.equal(await page.evaluate(() => window.evidenceTextExecuted), undefined);
    checks.push('model-label-remains-inert-text');

    await page.evaluate(() => {
      const read = File.prototype.arrayBuffer;
      File.prototype.arrayBuffer = function () {return this.name === 'delayed.json' ? new Promise(resolve => {window.releaseEvaluationRead = async () => resolve(await read.call(this));}) : read.call(this);};
    });
    await choose(fixture, 'delayed.json');await page.waitForFunction(() => typeof window.releaseEvaluationRead === 'function');
    await page.locator('#evaluation-clear').click();await page.evaluate(() => window.releaseEvaluationRead());
    await page.waitForFunction(() => document.getElementById('evaluation-status').textContent.startsWith('Local evaluation evidence cleared'));
    assert.equal(await page.locator('#evaluation-review-save').isDisabled(), true);
    assert.equal(await page.locator('#evaluation-details').innerText(), '');checks.push('late-read-cannot-reopen-cleared-draft');

    await choose(fixture);await ready();
    if (process.env.PANEL_EVALUATION_SCREENSHOT) await page.screenshot({path: process.env.PANEL_EVALUATION_SCREENSHOT, fullPage: true});
    assert.deepEqual(remote, []);assert.deepEqual(errors, []);checks.push('no-remote-request-or-browser-error');
    console.log(JSON.stringify({state: 'PASS', scope: 'OWNED_LOCAL_BROWSER_FIXTURE', checks, remote_requests: remote.length, human_decision_recorded: false}));
  } finally {await browser?.close();await new Promise(resolve => server.close(resolve));}
})().catch(error => {console.error(error);process.exitCode = 1;});
