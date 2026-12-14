import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const folder = new URL('../../public/pilots/agent-authority/membership/', import.meta.url);

// Update pins from the leaves upward: offers -> review request -> form -> HTML.
// CSS is a separate leaf. A changed asset must give its caller a new cache key.
const edges: [string, string, RegExp][] = [
  ['index.html', 'membership.css', /href="([^"]*membership\.css[^"]*)"/g],
  ['index.html', 'request-form.js', /src="([^"]*request-form\.js[^"]*)"/g],
  ['review-request.js', 'membership-offers.js', /from\s+'([^']*membership-offers\.js[^']*)'/g],
  ['request-form.js', 'review-request.js', /from\s+'([^']*review-request\.js[^']*)'/g],
  ['request-form.js', 'membership-offers.js', /from\s+'([^']*membership-offers\.js[^']*)'/g],
];

describe('membership assets retain their current content in every cache key', () => {
  it.each(edges)('%s pins the exact bytes of %s', (caller, asset, reference) => {
    const source = readFileSync(new URL(caller, folder), 'utf8');
    const bytes = readFileSync(new URL(asset, folder));
    const digest = createHash('sha256').update(bytes).digest('hex');
    const references = [...source.matchAll(reference)].map(match => match[1]);
    expect(references).toEqual([`./${asset}?v=${digest}`]);
  });
});
