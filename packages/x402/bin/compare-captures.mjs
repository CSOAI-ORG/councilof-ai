#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
import { readFile } from 'node:fs/promises';
import { compareSavedChallenges } from '../src/compare-challenges.js';

async function main(paths) {
  if (paths.length !== 2) throw new Error('Usage: csoai-x402-compare BEFORE.json AFTER.json');
  const [before, after] = await Promise.all(paths.map(async path => JSON.parse(await readFile(path, 'utf8'))));
  const observation = compareSavedChallenges(before, after);
  process.stdout.write(JSON.stringify(observation, null, 2) + '\n');
  // A recorded change is a successful measurement. Code 2 means review is required.
  if (observation.state === 'REVIEW_REQUIRED') process.exitCode = 2;
}
main(process.argv.slice(2)).catch(error => {
  process.stderr.write(error.message + '\n');
  process.exitCode = 1;
});
