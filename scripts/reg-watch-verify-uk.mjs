// Offline check: extract each named Actions artifact beneath its own directory.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { isDeepStrictEqual } from 'node:util';
import { normaliseRegulationBody } from './reg-watch-policy.mjs';

const [eventFile, root] = process.argv.slice(2);
const readJSON = path => JSON.parse(readFileSync(path,'utf8'));
const sha = value => createHash('sha256').update(value).digest('hex');
try {
  const event = readJSON(eventFile);
  const url = 'https://www.legislation.gov.uk/ukpga/2018/12/data.xml';
  if (event.instrument !== 'uk-dpa-2018' || event.url !== url) throw Error('Wrong source');
  for (const side of ['previous','current']) {
    const c = event.source_captures?.[side];
    if (!c) throw Error(side+' capture unavailable');
    if (!/^uk-dpa-source-[0-9]+-[0-9]+$/.test(c.artifact) || !/^[0-9a-f]{64}$/.test(c.raw_sha256)) {
      throw Error(side+' invalid capture locator');
    }
    const directory = join(root,c.artifact);
    const receipt = readJSON(join(directory,'uk-dpa-2018.json'));
    const bytes = readFileSync(join(directory,c.raw_sha256));
    const fingerprint = sha(normaliseRegulationBody(new TextDecoder().decode(bytes)));
    if (!isDeepStrictEqual(receipt,c) || c.url !== url || c.bytes !== bytes.length ||
        !Number.isFinite(Date.parse(c.observed_at)) || sha(bytes) !== c.raw_sha256 ||
        fingerprint !== c.fingerprint_sha256 || fingerprint !== event[side].body_sha256 ||
        c.last_modified !== event[side].last_modified) throw Error(side+' capture mismatch');
  }
  console.log('Both retained UK observations verified.');
} catch (error) {
  console.error('UK observation pair unverified:',error.message);
  process.exitCode = 1;
}
