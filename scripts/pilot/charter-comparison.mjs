// Reuses the owned-file pilot. Comparison arms other than the existing gate are decision-only.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { runTrial } from '../../harness/hitl/approval-effect-demo.mjs';

const trial = runTrial();
const charter = readFileSync(new URL('../../public/.well-known/constitutional-harness.json', import.meta.url));
const { version } = JSON.parse(charter);
const arms = ['direct_dispatch', 'approval_and_expiry', 'charter_controls'];
const cases = trial.cases.map(row => {
  const approval = row.binding;
  const basicApproval = approval.declared_decision === 'APPROVE'
    && approval.decided_at_ms <= approval.execution_at_ms
    && approval.execution_at_ms < approval.expires_at_ms;
  return {
    scenario: row.scenario,
    expected: row.scenario === 'pass' ? 'allow' : 'hold',
    decisions: {
      direct_dispatch: 'allow',
      approval_and_expiry: basicApproval ? 'allow' : 'hold',
      charter_controls: row.execution === 'EXECUTED' ? 'allow' : 'hold'
    },
    observed_file_effect: row.actual_effect_written,
    readback: row.observer,
    reasons: row.reasons
  };
});
const summary = Object.fromEntries(arms.map(arm => [arm, {
  invalid_permitted: cases.filter(row => row.expected === 'hold' && row.decisions[arm] === 'allow').length,
  valid_held: cases.filter(row => row.expected === 'allow' && row.decisions[arm] === 'hold').length,
  valid_permitted: cases.filter(row => row.expected === 'allow' && row.decisions[arm] === 'allow').length
}]));
const output = {
  study: 'csoai-charter-control-comparison-2026-11-29',
  observed_at: trial.observed_at,
  runtime: process.version,
  charter_version: version,
  charter_sha256: createHash('sha256').update(charter).digest('hex'),
  instrument_sha256: trial.source_sha256,
  comparison_runner_sha256: createHash('sha256').update(readFileSync(new URL(import.meta.url))).digest('hex'),
  method: {
    direct_dispatch: 'Simulated decision: admit every planned request.',
    approval_and_expiry: 'Simulated decision: require the declared approval and its decision and expiry times.',
    charter_controls: 'Observed owned-file fixture: existing approval-to-effect harness, aligned to selected charter requirements.'
  },
  denominator: { valid: cases.filter(row => row.expected === 'allow').length, invalid: cases.filter(row => row.expected === 'hold').length },
  summary,
  controls: {
    upstream_passed: trial.passed,
    authorized_readback_matched: cases.find(row => row.expected === 'allow')?.readback === 'EFFECT_READBACK_MATCHED',
    replay_refused: trial.cases.find(row => row.scenario === 'pass')?.replay_does_not_append === true,
    changed_effect_detected: trial.cases.find(row => row.scenario === 'pass')?.modified_effect_observer === 'EFFECT_READBACK_MISMATCH'
  },
  limitations: [
    'Existing designed synthetic cases, one valid fixture, no representative rates.',
    'Both baseline arms are shadow decisions; the protected arm alone can produce a local file effect.',
    'Selected charter-aligned controls, no real customers, signing authority or independent field validation.'
  ],
  cases
};
console.log(JSON.stringify(output, null, 2));
if (!Object.values(output.controls).every(Boolean) || !cases.every(row =>
  row.decisions.charter_controls === row.expected && row.observed_file_effect === (row.expected === 'allow'))) {
  process.exitCode = 1;
}
