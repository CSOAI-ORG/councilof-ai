import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { METHOD, observeHttp, summarizeHttp } from '@csoai/x402/measurement-profile';

const sample = JSON.parse(readFileSync(new URL('../examples/measurement-draft2/sample.json', import.meta.url)));
test('package export preserves the versioned denominator and provenance contract', () => {
  assert.equal(METHOD, 'x402-http-envelope/draft-2');
  const result = summarizeHttp(sample.population, sample.captures, sample.method);
  assert.deepEqual(result.checks.map(c => [c.checked, c.failed, c.not_measured]), [[3, 1, 0], [2, 1, 1]]);
  assert.deepEqual(result.terms_source_counts, { header: 1, body: 0, both: 0, none: 1, unobserved: 1 });
});
test('the new input distinguishes an absent header from an unobservable header', () => {
  const capture = sample.captures[0];
  assert.equal(observeHttp(capture, sample.method).challenge_correctness.state, 'pass');
  assert.equal(observeHttp({ ...capture, header: { observed: true, value: null } }, sample.method).challenge_correctness.state, 'fail');
  assert.equal(observeHttp({ ...capture, header: { observed: false, value: null } }, sample.method).challenge_correctness.state, 'not_measured');
});
test('core readability does not assert that the resource is bound to the request', () => {
  const capture = structuredClone(sample.captures[0]);
  const header = JSON.parse(Buffer.from(capture.header.value, 'base64').toString('utf8'));
  header.resource.url = 'https://seller.example/different-resource';
  capture.header.value = Buffer.from(JSON.stringify(header)).toString('base64');
  const result = observeHttp(capture, sample.method);
  assert.equal(result.challenge_correctness.state, 'pass');
  assert.equal(result.resource_url_matches_request, false);
});
test('CLI emits an input pin and distinct measured, hold and malformed exits', () => {
  const dir = mkdtempSync(join(tmpdir(), 'x402-observe-'));
  try {
    const file = join(dir, 'sample.json');
    const run = value => {
      writeFileSync(file, JSON.stringify(value));
      return spawnSync(process.execPath, [new URL('../bin/observe-captures.mjs', import.meta.url).pathname, file], { encoding: 'utf8' });
    };
    const complete = { ...sample, population: [sample.population[0]], captures: [sample.captures[0]] };
    let result = run(complete);
    assert.equal(result.status, 0);
    assert.equal(JSON.parse(result.stdout).measurement.checks[1].failed, 0);
    assert.match(JSON.parse(result.stdout).input_sha256, /^[a-f0-9]{64}$/);
    result = run({ ...complete, captures: [{ ...complete.captures[0], status: 404 }] });
    assert.equal(result.status, 0);
    assert.equal(JSON.parse(result.stdout).measurement.checks[1].failed, 1);
    result = run(sample);
    assert.equal(result.status, 2);
    assert.equal(JSON.parse(result.stdout).measurement.checks[1].not_measured, 1);
    result = run({ ...complete, method: { ...sample.method, id: 'unknown' } });
    assert.equal(result.status, 2);
    assert.equal(JSON.parse(result.stdout).measurement.checks[0].checked, 0);
    assert.equal(run({ ...complete, captures: [complete.captures[0], complete.captures[0]] }).status, 1);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});
