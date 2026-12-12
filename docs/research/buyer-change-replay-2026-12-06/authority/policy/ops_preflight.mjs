// SPDX-License-Identifier: MIT
// A byte-pinned adapter to the existing, currently unmerged #5306 preflight.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), 'ops_dependencies');
const digest = value => crypto.createHash('sha256').update(value).digest('hex');
const lock = JSON.parse(fs.readFileSync(path.join(root, 'source-lock.json')));
for (const source of lock.sources) {
  if (digest(fs.readFileSync(path.join(root, source.file))) !== source.sha256) {
    throw new Error(`Pinned dependency changed: ${source.file}`);
  }
}
const { checkHandoffRelease } = await import('./ops_dependencies/review-release.mjs');

export function preflight(input) {
  return checkHandoffRelease({
    reportBytes: Buffer.from(input.report_b64, 'base64'),
    expectedReportSha256: input.report_sha256,
    policyBytes: Buffer.from(input.policy_b64, 'base64'),
    expectedPolicySha256: input.policy_sha256,
    artifactBytes: Buffer.from(input.artifact_b64, 'base64'),
    routeId: input.route_id,
    intent: input.intent,
    decision: input.decision,
    now: input.now,
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  let result;
  try {
    const raw = fs.readFileSync(0);
    if (raw.length > 2_000_000) throw new Error('bounded input exceeded');
    result = preflight(JSON.parse(raw));
  } catch {
    result = { state: 'HOLD', reason: 'INVALID_PREFLIGHT_INPUT' };
  }
  process.stdout.write(JSON.stringify(result) + '\n');
  if (result.state === 'HOLD') process.exitCode = 2;
}
