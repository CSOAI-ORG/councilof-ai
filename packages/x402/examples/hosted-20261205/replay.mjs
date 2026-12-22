// SPDX-License-Identifier: Apache-2.0
// Replay the six retained public responses and five explicitly labelled variations.
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { runReplay } from './build-replay.mjs';

const read = name => readFileSync(new URL(name, import.meta.url));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const receipt = JSON.parse(read('receipt.json'));
for (const [name, expected] of Object.entries(receipt.hashes)) {
  if (name === 'pairs.json') continue;
  const relative = name.startsWith('src/') ? '../../' + name : name;
  if (sha(read(relative)) !== expected) throw new Error('Captured example differs at ' + name);
}
const raw = gunzipSync(read('pairs.json.gz'));
if (sha(raw) !== receipt.hashes['pairs.json']) throw new Error('Captured response bytes differ');
const output = Buffer.from(JSON.stringify(runReplay(JSON.parse(raw))) + '\n');
if (!output.equals(read('expected.json'))) throw new Error('Saved outcome differs from the product replay');
process.stdout.write(output);
