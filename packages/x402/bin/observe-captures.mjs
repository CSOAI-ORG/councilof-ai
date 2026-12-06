#!/usr/bin/env node
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { summarizeHttp } from '../src/measurement-profile.mjs';

if (process.argv.length !== 3) {
  console.error('Usage: csoai-x402-observe dataset.json');
  process.exitCode = 1;
} else {
  try {
    const bytes = readFileSync(process.argv[2]);
    const dataset = JSON.parse(bytes.toString('utf8'));
    const measurement = summarizeHttp(dataset.population, dataset.captures, dataset.method);
    const reviewRequired = measurement.checks.some(check => check.not_measured > 0 || check.coverage === 'unmeasured') || measurement.terms_conflicts > 0;
    console.log(JSON.stringify({ schema: 'csoai.x402-http-measurement/0.2',
      input_sha256: createHash('sha256').update(bytes).digest('hex'), input_bytes: bytes.length,
      method: dataset.method ?? null, review_required: reviewRequired, measurement }, null, 2));
    process.exitCode = reviewRequired ? 2 : 0;
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
