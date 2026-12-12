// Replays retained public responses and explicitly identified controlled variations.
import { compareSavedChallenges } from '../../src/compare-challenges.js';

export function runReplay(pairs) {
  const selected = pairs.find(x => x.id === 'data_feed');
  if (!selected || pairs.length !== 3) throw new Error('Expected three declared routes and one signed feed');
  const header = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(selected.after.paymentRequired), c => c.charCodeAt(0))));
  const edited = JSON.parse(selected.after.body);
  const alternative = (BigInt(header.accepts[0].amount) + 1n).toString();
  const changedHeader = structuredClone(header);
  changedHeader.accepts[0].amount = alternative;
  edited.accepts[0].amount = alternative;
  const encoded = btoa(Array.from(new TextEncoder().encode(JSON.stringify(changedHeader)), char => String.fromCharCode(char)).join(''));
  const headerOnly = { ...selected.after, body: '' };
  const variants = [
    ['same-field-in-both-locations', { ...selected.after, paymentRequired: encoded, body: JSON.stringify(edited) }, 'CORE_TERMS_CHANGED'],
    ['body-disagrees', { ...selected.after, body: JSON.stringify(edited) }, 'REVIEW_REQUIRED'],
    ['capture-missing', { ...selected.after, status: null, paymentRequired: null, body: null }, 'REVIEW_REQUIRED'],
    ['canonical-header-with-empty-body', headerOnly, 'SAME_CORE_TERMS'],
    ['order-unestablished', { ...selected.after, observedAt: selected.before.observedAt }, 'REVIEW_REQUIRED'],
  ];
  const fieldResults = pairs.map(pair => ({ id: pair.id, result: compareSavedChallenges(pair.before, pair.after) }));
  const controls = variants.map(([id, after, expected]) => {
    const result = compareSavedChallenges(selected.before, after);
    if (result.state !== expected) throw new Error('Control failed: ' + id);
    return { id, expected, result };
  });
  if (controls[0].result.differences.length !== 1 || controls[0].result.differences[0].path !== 'accepts[0].amount') {
    throw new Error('Review must identify the exact changed core term');
  }
  return { mode: 'saved-response replay', liveObservations: fieldResults, labelledControls: controls };
}
