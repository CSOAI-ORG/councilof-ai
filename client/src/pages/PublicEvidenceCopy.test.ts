import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { it as test } from 'vitest';

// These offline controls bind the promised destination to its implemented scope;
// they do not establish a production deployment or an operating intake service.
const root = new URL('../../../', import.meta.url);
const read = (path: string) => readFileSync(new URL(path, root), 'utf8');

test('Article 50 sends readers to signed-record verification without promising chain replay', () => {
  const article = read('client/src/pages/Article50.tsx');
  const verifier = read('client/src/pages/GSPCVerify.tsx');
  assert.match(verifier, /Chain replay is not claimed/);
  assert.doesNotMatch(article, /Recompute (?:our|the) chain|decision chain is recomputable/);
  assert.match(article, /signed-record verifier checks record integrity and signatures/);
  assert.match(article, /does not establish decision-chain replay, current board admission or a fresh measurement/);
  assert.equal(article.match(/Verify a signed record →/g)?.length, 2);
});

test('help provides existing routes without incident intake or invented staffed support', () => {
  const help = read('client/src/pages/HelpCenter.tsx');
  const routes = read('client/src/components/WatchdogHelpRoutes.tsx');
  assert.doesNotMatch(help, /submit an incident report|Provide details about the incident|9am-5pm|555.?123.?4567|tel:|Live Chat|Phone Support/);
  assert.match(help, /does not offer a verified Council incident-intake service/);
  assert.match(help, /training does not appoint an analyst or authorize case work/);
  assert.match(help, /<WatchdogHelpRoutes\s*\/>/);
  assert.match(help, /id="ai-concern-help"/);
  assert.match(help, /href: '\/contact\/'/);
  assert.match(help, /href: '\/complaints\/'/);
  assert.match(routes, /do not send confidential allegations, credentials, personal records or identifying material/);
  assert.match(routes, /These links do not transmit your report, create a case, or establish a partnership/);
});
