// Read-only preflight. The protected release caller supplies the trusted pins.
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { checkHandoffRelease } from './review-release.mjs';

let result;
try {
  const options = Object.fromEntries([
    'report', 'report-sha256', 'policy', 'policy-sha256', 'artifact', 'route', 'intent', 'decision',
  ].map(name => [name, { type: 'string' }]));
  const { values } = parseArgs({ options });
  result = checkHandoffRelease({
    reportBytes: readFileSync(values.report),
    expectedReportSha256: values['report-sha256'],
    policyBytes: readFileSync(values.policy),
    expectedPolicySha256: values['policy-sha256'],
    artifactBytes: readFileSync(values.artifact),
    routeId: values.route,
    intent: values.intent,
    decision: values.decision && JSON.parse(readFileSync(values.decision)),
  });
} catch {
  result = { state: 'HOLD', reason: 'INVALID_PREFLIGHT_INPUT' };
}
console.log(JSON.stringify(result));
if (result.state === 'HOLD') process.exitCode = 1;
