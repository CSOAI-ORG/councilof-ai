import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [readerPath, folioPath, snapshotPath] = process.argv.slice(2);
const bytes = readFileSync(snapshotPath);
const board = JSON.parse(bytes);
const { evaluateGspcRead } = await import(pathToFileURL(resolve(readerPath)));
const { measurementBoard } = await import(pathToFileURL(resolve(folioPath)));
const endpoint = 'https://councilof.ai/api/gspc';
function respond(payload) {
  return async (url) => {
    if (String(url) !== endpoint) throw Error('Unexpected URL');
    return Response.json(payload);
  };
}
const tests = {};
for (const [label, payload] of Object.entries({
  captured: board,
  wrong_schema: { ...board, schema: 'test.incompatible' },
  schema_only: { schema: board.schema },
})) {
  const r = await evaluateGspcRead({ fetchImpl: respond(payload) });
  tests[label] = { status: r.status, state: r.body.state, axisRows: Array.isArray(r.body.data?.axis) ? r.body.data.axis.length : null, executionAllowed: r.body.execution_allowed };
}
globalThis.fetch = respond(board);
const overview = await measurementBoard({});
let matched = 0;
for (const row of board.axes) {
  const result = await measurementBoard({ axis: row.axis });
  if (result.ok && result.model.axes[0]?.axis === row.axis && result.model.axes[0]?.status === row.status) matched++;
}
const missing = await measurementBoard({ axis: 'absent-control' });
console.log(JSON.stringify({ snapshotSha256: createHash('sha256').update(bytes).digest('hex'), sourceRows: board.axes.length, skygrid: tests, folio: { overviewRows: overview.model.axes.length, matchedNamedAxisAndStatus: matched, missingAxis: missing.errorCode } }, null, 2));
