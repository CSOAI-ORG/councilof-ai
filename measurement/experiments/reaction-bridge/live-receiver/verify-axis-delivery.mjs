// SPDX-License-Identifier: Apache-2.0
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import { describeAxis, snapshotChecks } from './verify_evidence_receiver.mjs';

export function compareAxis(axis, projected, board, rows, verified) {
  const fullPolicy = board.daily_report_quotation;
  const expected = describeAxis(axis.axis, fullPolicy, rows, { board: true, corrections: true });
  const observed = describeAxis(axis.axis, projected.daily_report_quotation, rows, {
    board: verified, corrections: true
  });
  const oneMatchingRow = Array.isArray(projected.axes) && projected.axes.length === 1 && isDeepStrictEqual(projected.axes[0], axis);
  const sameBoardMetadata = projected.schema === board.schema &&
    isDeepStrictEqual(projected.measured_on, board.measured_on);
  const scope = projected.daily_report_quotation?.held_axes;
  const scopedPolicy = observed.quotation !== 'HOLD_SCOPE_UNKNOWN' &&
    projected.daily_report_quotation.policy_as_of === fullPolicy?.policy_as_of &&
    Object.keys(scope).every(name => name === axis.axis);
  const quotationMatches = scopedPolicy && expected.quotation === observed.quotation &&
    expected.correction?.id === observed.correction?.id &&
    (!expected.correction || expected.correction.reference === 'RESOLVED');

  return {
    axis: axis.axis,
    signatureVerified: verified,
    exactRowMatch: oneMatchingRow,
    sameBoardMetadata,
    quotationMatches,
    quotation: observed.quotation,
    correctionId: observed.correction?.id ?? null,
    state: verified && oneMatchingRow && sameBoardMetadata && quotationMatches ? 'MATCHED_AXIS' : 'REVIEW_REQUIRED'
  };
}

function run(directory) {
  const digests = {};
  function read(name) {
    const bytes = readFileSync(join(directory, name));
    digests[name] = createHash('sha256').update(bytes).digest('hex');
    return JSON.parse(bytes);
  }
  const checks = snapshotChecks(read('did.json'));
  const board = read('board.json');
  const ledger = read('corrections.json');
  if (!checks.board(board) || !checks.corrections(ledger)) throw Error('Board or correction signature refused');
  if (!Array.isArray(board.axes)) throw Error('Board has no axis list');
  if (!Array.isArray(ledger.corrections)) throw Error('Correction ledger has no list');
  const ids = board.axes.map(row => row?.axis);
  if (!ids.length || !ids.every(id => typeof id === 'string' && /^[a-z0-9-]{1,64}$/.test(id)) ||
      new Set(ids).size !== ids.length) throw Error('Board axis identifiers are missing, invalid or repeated');

  const results = board.axes.map(axis => {
    const projection = read('axis-' + axis.axis + '.json');
    return compareAxis(axis, projection, board, ledger.corrections, checks.board(projection));
  });
  const matched = results.filter(result => result.state === 'MATCHED_AXIS').length;
  const held = results.filter(result => result.quotation === 'QUOTE_HELD').length;
  console.log(JSON.stringify({ schema: 'csoai.axis-delivery-replay/0.1', axisCount: ids.length,
    matched, held, results, digests }, null, 2));
  if (matched !== ids.length) process.exitCode = 1;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (process.argv.length !== 3) {
    console.error('Usage: node verify-axis-delivery.mjs <snapshot-directory>');
    process.exitCode = 2;
  } else {
    try { run(process.argv[2]); } catch (error) {
      console.error(error.message);
      process.exitCode = 1;
    }
  }
}
