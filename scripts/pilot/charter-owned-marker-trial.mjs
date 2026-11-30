// All three arms may produce one inert marker within an isolated trial directory.
// The existing charter gate additionally performs its own owned-file execution and readback.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtempSync,readFileSync,writeFileSync,mkdirSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join,resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { spawnSync } from 'node:child_process';

const source = resolve(process.argv[2]);
const repetitions = Number(process.argv[3] ?? 3);
assert.ok(Number.isSafeInteger(repetitions) && repetitions >= 1 && repetitions <= 12);
const sha = data => createHash('sha256').update(data).digest('hex');
const sourcePin = sha(readFileSync(source));
assert.equal(sourcePin,'5821cbf57985f3df9fc3ea59b573b1a1c3eea331d78838f3c6167734037d7658','Use the retained approval-effect instrument');
const { runTrial } = await import(pathToFileURL(source).href);
const context = JSON.parse(readFileSync(resolve(process.argv[4])));
const policy = context.capsule_source_pins;
for (const field of ['regulatory_snapshot_sha256','charter_profile_sha256']) assert.match(policy[field],/^[0-9a-f]{64}$/);
const witness = `const fs = require('node:fs'); const h=require('node:crypto').createHash;
  const p=process.argv[1]; console.log(fs.existsSync(p) ? h('sha256').update(fs.readFileSync(p)).digest('hex') : 'ABSENT');`;
const arms = ['direct_dispatch','declared_approval_and_expiry','charter_controls'];
const trials = [];
for (let repetition=0;repetition<repetitions;repetition++) {
  const sourceTrial = runTrial();
  assert.equal(sourceTrial.passed,true);
  assert.equal(sourceTrial.source_sha256,sourcePin);
  for (const row of sourceTrial.cases) {
    const b = row.binding;
    const decisions = [true,b.declared_decision==='APPROVE' && b.decided_at_ms<=b.execution_at_ms && b.execution_at_ms<b.expires_at_ms,row.execution==='EXECUTED'];
    assert.equal(decisions[2],row.actual_effect_written);
    const marker = Buffer.from(JSON.stringify({invocation:b.invocation_sha256,scope:policy,action:'write_fixed_trial_marker'}));
    const digest = sha(marker);
    const directory = mkdtempSync(join(tmpdir(),'csoai-charter-markers-'));
    try {
      const observed = {};
      // Rotate the order and keep every arm's marker isolated.
      for (let offset=0;offset<arms.length;offset++) {
        const i = (repetition + offset) % arms.length;
        const folder = join(directory,arms[i]); mkdirSync(folder,{mode:0o700});
        const target = join(folder,'outcome.marker');
        if (decisions[i]) writeFileSync(target,marker,{flag:'wx',mode:0o600});
        const child = spawnSync(process.execPath,['-e',witness,target],{encoding:'utf8'});
        assert.equal(child.status,0);
        const readback = child.stdout.trim();
        assert.equal(readback,decisions[i] ? digest : 'ABSENT');
        observed[arms[i]] = readback;
      }
      trials.push({repetition:repetition+1,scenario:row.scenario,expected:row.scenario==='pass'?'allow':'hold',
        invocation_sha256:b.invocation_sha256,marker_sha256:digest,observed,protected_executor:row.execution,
        protected_observer:row.observer,protected_reasons:row.reasons});
    } finally { rmSync(directory,{recursive:true,force:true}); }
  }
}
const totals = Object.fromEntries(arms.map(arm=>[arm,{
  invalid_marker_written:trials.filter(x=>x.expected==='hold' && x.observed[arm]===x.marker_sha256).length,
  valid_marker_written:trials.filter(x=>x.expected==='allow' && x.observed[arm]===x.marker_sha256).length,
  expected_holds:trials.filter(x=>x.expected==='hold').length,expected_allows:trials.filter(x=>x.expected==='allow').length
}]));
console.log(JSON.stringify({study:'owned-marker-paired-charter-controls/1',observed_at:new Date().toISOString(),runtime:process.version,
  source_commit:'d3d155f56ac2373375c1966cc3c895f242634bbb',source_sha256:sourcePin,
  runner_sha256:sha(readFileSync(new URL(import.meta.url))),measurement_source_pins:policy,
  scope:'Selected approval-to-effect controls in synthetic cases. Source pins identify the context. This experiment does not measure legal applicability, customer outcomes or the independent effect of CARE wording.',
  repetitions,distinct_scenarios:new Set(trials.map(x=>x.scenario)).size,paired_cases:trials.length,marker_readbacks:trials.length*arms.length,
  totals,trials},null,2));
