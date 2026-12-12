import { readFileSync } from 'node:fs';

const [sourceHash, comparison] = process.argv.slice(2);
const read = path => JSON.parse(readFileSync(path, 'utf8'));
const draft = read(new URL('./operator-return.json', import.meta.url));
const pinnedBoard = read(new URL('./board-result.json', import.meta.url));

draft.run_time_utc = new Date().toISOString();
draft.source_hash = sourceHash;
draft.expected = {
  frozen_board_sha256: pinnedBoard.board_sha256,
  reference_rows: pinnedBoard.requested,
  historical_reader_files: ['board-result.json', 'rows.json'],
};
draft.observed = {
  status: 'UNSIGNED_OPERATOR_DRAFT',
  node_version: process.version,
  reference_projection: read('projection-result.json'),
  historical_comparison: comparison,
};
if (comparison !== 'NOT_RUN') draft.observed.historical_counts = read('observed.json').counts;
draft.discrepancies = comparison === 'DIFFERENT'
  ? ['At least one historical output differed. Inspect observed.json and rows.json.']
  : null;

// Operator, environment, revision and evidence URL require outside input.
console.log(JSON.stringify(draft, null, 2));
