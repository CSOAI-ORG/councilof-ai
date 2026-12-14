import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { ANNUAL_MEMBERSHIP_GUIDE_PAGE as page, guideVisibleText, isAllowedAnnualGuidePrice as allowed } from './annual-membership-guide-policy.mjs';

const html = readFileSync(new URL('../public/' + page, import.meta.url), 'utf8');
const text = guideVisibleText(html);
const prices = ['£7,500 per year', '£40,000 per year'];

test('only the existing annual guides with their actual scope and pre-invoice conditions pass', () => {
  for (const price of prices) assert.equal(allowed(page, text, price, text.indexOf(price)), true);
});

test('prices cannot inherit the exception on a different page or a lookalike path', () => {
  for (const rel of ['pricing/index.html', 'pilots/agent-authority/membership/other.html', 'x/' + page]) {
    for (const price of prices) assert.equal(allowed(rel, text, price), false);
  }
});

test('changing an amount, cadence or tier label fails closed', () => {
  for (const [oldText, replacement, price] of [
    ['£7,500', '£8,000', '£8,000 per year'],
    ['£40,000', '£50,000', '£50,000 per year'],
    ['per year', 'per month', '£7,500 per month'],
    ['SME annual membership', 'Purchased ranking', '£7,500 per year'],
  ]) assert.equal(allowed(page, text.replace(oldText, replacement), price), false);
});

test('removing capacity, invoice, renewal or tax conditions fails closed', () => {
  for (const required of [
    'Eligibility, taxes, source access and reviewer capacity are confirmed before an annual invoice.',
    'Annual figures are guide fees for the scopes shown.',
    'The written order confirms what can be delivered, the total fee, tax treatment, dates, reviewer capacity and renewal or ending terms.',
    'Preparing a request does not start a membership or authorise automatic renewal.',
    'Individual x402 calls are separate.',
  ]) for (const price of prices) assert.equal(allowed(page, text.replaceAll(required, ''), price), false);
});

test('changing the delivered scope fails closed for that plan', () => {
  for (const [scope, price] of [
    ['Up to ten active claims', prices[0]],
    ['Monthly checks of the agreed sources', prices[0]],
    ['Named reviewer and up to one hour of exception review per month', prices[0]],
    ['Up to fifty active claims', prices[1]],
    ['Weekly checks of the agreed sources', prices[1]],
    ['Receiver onboarding', prices[1]],
  ]) assert.equal(allowed(page, text.replace(scope, 'Altered scope'), price), false);
});

test('an unrelated or duplicated amount on the same page cannot borrow a valid card', () => {
  const extra = text + ' Result price £7,500 per year. Another service £49 per month.';
  assert.equal(allowed(page, extra, prices[0], extra.lastIndexOf(prices[0])), false);
  assert.equal(allowed(page, extra, '£49 per month', extra.indexOf('£49')), false);
});
