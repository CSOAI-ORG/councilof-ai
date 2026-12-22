/** Local email-draft preparation only. No fetch, storage, payment or send action. */
import { BUYING_ENQUIRIES, CONTACT_MAILBOX } from '@/lib/buying';
import { workingGroupEnquiry } from './workingGroups';
import { annualMembershipPlan, membershipGuideLines } from '../../../public/pilots/agent-authority/membership/membership-offers.js';

export const ENQUIRY_EMAIL = CONTACT_MAILBOX;
export const ENQUIRY_LIMITS = { name: 100, email: 254, subject: 160, message: 5000 } as const;
export type EnquiryFields = { name: string; email: string; subject: string; message: string };
export type EnquiryDraft = { subject: string; body: string; copyText: string; mailto: string | null; composeMailto: string };
export const PILOT_SUBJECT = 'Evidence Replay Pilot — written scope request';
export const PILOT_MESSAGE = [
  'Organisation / project:',
  'Public result or pipeline to review:',
  'What would a useful outcome look like?',
  'Preferred written delivery date:',
  '',
  'Please reply by email with a proposed scope. This is an enquiry, not a purchase.',
].join('\n');

function wrapperContext(pair: string | null, asOf: string | null): { pair: string; asOf: string } | null {
  if (!pair || pair.length > 96 || !/^[a-z0-9][a-z0-9._-]*:[a-z0-9][a-z0-9._-]*$/.test(pair)) return null;
  if (!asOf || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(asOf)) return null;
  if (!Number.isFinite(Date.parse(asOf)) || new Date(asOf).toISOString() !== asOf) return null;
  return { pair, asOf };
}

/** Carry one selected public pair into the existing local email-draft flow. */
export function wrapperEnquiryHref(pair: string, asOf: string): string {
  if (!wrapperContext(pair, asOf)) return '/contact/?arm=ledger';
  return `/contact/?${new URLSearchParams({ arm: 'ledger', pair, as_of: asOf })}`;
}

export function enquiryPreset(search: string): Pick<EnquiryFields, 'subject' | 'message'> | null {
  const params = new URLSearchParams(search);
  const arm = params.get('arm');
  if (arm === 'evidence-membership' && params.has('tier')) {
    const plan = annualMembershipPlan(`membership-${params.get('tier')}`);
    if (!plan) return null;
    return {
      subject: `${plan.title} — scope and invoice request`,
      message: [
        'Commissioning organisation or project sponsor and public website:',
        `Decision or workflows (up to ${plan.maxWorkflows}):`,
        `Up to ${plan.maxClaims} active claims and their public source links:`,
        'What would make the review useful?',
        'Receiving team or role (no personal contact details):',
        'Proposed recipient acceptance criteria — required records and format:',
        'Preferred first delivery date:',
        'Proposed first recheck date or trigger (to agree):',
        'These are proposed arrangements. No recipient acceptance or scheduled check is recorded by this request.', '',
        ...membershipGuideLines(plan),
        'Please confirm the scope, total fee, tax treatment, delivery date, recipient acceptance criteria, first recheck and review arrangements in writing before I order.',
        'I will keep private records out of this initial request.',
      ].join('\n'),
    };
  }
  if (arm === 'evidence-review' || arm === 'evidence-membership') {
    const membership = arm === 'evidence-membership';
    return {
      subject: membership ? 'Annual evidence membership — scope and quote request' : 'Ten-claim evidence review — scope and quote request',
      message: [
        'Commissioning organisation or project sponsor and public website:',
        'Decision or workflow:',
        'Up to ten claims and their public source links:',
        'What would make the review useful?',
        'Receiving team or role (no personal contact details):',
        'Proposed recipient acceptance criteria — required records and format:',
        'Preferred first delivery date:',
        'Proposed first recheck date or trigger (to agree):',
        'These are proposed arrangements. No recipient acceptance or scheduled check is recorded by this request.',
        '',
        membership
          ? 'Please propose an annual scope with the claim limit, recheck dates, reviewer capacity, reports, fees and renewal terms.'
          : 'Please quote for up to ten claims, one baseline review and one agreed recheck, with a report, source references and open questions.',
        'Please confirm the scope, total fee, tax treatment, delivery date, recipient acceptance criteria, first recheck and review arrangements in writing before I order.',
        'I will keep private records out of this initial request.',
      ].join('\n'),
    };
  }
  if (arm === 'council-membership' || arm === 'council-sponsorship') {
    const membership = arm === 'council-membership';
    return {
      subject: membership ? 'Council of AI organisational membership enquiry' : 'Council of AI sponsorship enquiry',
      message: [
        'Organisation and public URL:',
        'Contact role:',
        membership ? 'Evidence workflow or recurring support you need:' : 'Programme or public work you would like to support:',
        'Public output or evidence link, if relevant:',
        '',
        'Please reply with eligibility, scope and terms before any payment.',
      ].join('\n'),
    };
  }
  if (arm === 'working-group') return workingGroupEnquiry(params.get('group'), params.get('stage'));
  if (arm === 'invoice') {
    const product = BUYING_ENQUIRIES.find((p) => p.product === params.get('product'));
    if (!product) return null;
    return {
      subject: `${product.label} — written scope and invoice enquiry`,
      message: [
        `Product: ${product.label}`,
        'Public output URL or subject to check:',
        'Date, period or history needed:',
        'What will you use the evidence for?',
        'Organisation:',
        'Billing contact:',
        'Existing invoice reference, if you have one:',
        '',
        'Please reply with the scope, available deliverable and invoice terms before I order.',
        'This is an enquiry, not a purchase or a booked fresh measurement.',
      ].join('\n'),
    };
  }
  if (arm === 'pilot') {
    const source = params.get('source');
    let entryPage: string;
    switch (source) {
      case 'standards': entryPage = 'Council of AI standards and references'; break;
      case 'traction': entryPage = 'Council of AI public evidence'; break;
      case 'evidence-replay': entryPage = 'Evidence Replay'; break;
      default: return { subject: PILOT_SUBJECT, message: PILOT_MESSAGE };
    }
    return {
      subject: PILOT_SUBJECT,
      message: [
        'Organisation / project:',
        'Decision and target date:',
        'Public example, result or discrepancy:',
        'Evidence source you can authorise for review:',
        'What would count as an acceptable result?',
        '',
        'Please reply with a written scope before any order. Keep sensitive records out of this initial enquiry.',
        `Entry page: ${entryPage}.`,
      ].join('\n'),
    };
  }
  if (arm === 'ledger') {
    const context = wrapperContext(params.get('pair'), params.get('as_of'));
    if (context) return {
      subject: `SovX evidence enquiry — ${context.pair}`,
      message: [
        `Pair: ${context.pair}`,
        `Published record: https://councilof.ai/w/${encodeURIComponent(context.pair)}`,
        `Ledger observation date to confirm: ${context.asOf}`,
        'Required dates or history:',
        'What will you use the evidence for?',
        'Required output:',
        'Organisation:',
        'Preferred delivery date:',
        '',
        'Please reply with the available scope and delivery terms before I order.',
        'This is an enquiry, not a purchase or a booked fresh measurement.',
        'Checking a result stays free.',
      ].join('\n'),
    };
  }
  const subjects: Record<string, string> = {
    ledger: 'Ledger enquiry', data: 'Data enquiry', run: 'Run / re-attest enquiry',
  };
  if (!arm || !Object.prototype.hasOwnProperty.call(subjects, arm)) return null;
  // Plain words a buyer would write, per arm (persona sweep 6 Oct 2026, T10) — not "the run arm".
  const messages: Record<string, string> = {
    run: 'I would like a measurement of: [model or server]. Organisation: … Billing contact: …',
    data: 'I would like to ask about licensing Council of AI data (traces, preference pairs, safety incidents).',
    ledger: 'I would like to ask about the signed evidence feed.',
  };
  return { subject: subjects[arm], message: `${messages[arm]}\n\nChecking a result stays free.` };
}

export function prepareEnquiry(input: EnquiryFields): EnquiryDraft {
  const clean = {} as EnquiryFields;
  for (const key of Object.keys(ENQUIRY_LIMITS) as (keyof EnquiryFields)[]) {
    if (typeof input[key] !== 'string' || !input[key].trim()) throw new Error(`Please complete ${key}.`);
    if (input[key].length > ENQUIRY_LIMITS[key]) throw new Error(`${key} is too long.`);
    clean[key] = input[key].trim();
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(clean.email)) throw new Error('Please enter a valid reply email.');
  if (/[\r\n]/.test(clean.email) || /[\r\n]/.test(clean.name)) throw new Error('Name and email must be single lines.');
  const subject = clean.subject.replace(/[\r\n]+/g, ' ');
  const body = `Name: ${clean.name}\nReply email: ${clean.email}\n\n${clean.message}`;
  return formatDraft(ENQUIRY_EMAIL, subject, body);
}

/**
 * The existing Contact form's recipient; never supplied by query or form data. It is the one
 * mailbox constant, like every other surface. From 6 Oct to 16 Nov 2026 that constant was the
 * owner's own address; since 16 Nov it is contact@csoai.org, which lands in the same
 * monitored inbox.
 */
export const CONTACT_ENQUIRY_EMAIL = CONTACT_MAILBOX;

function formatDraft(recipient: string, subject: string, body: string): EnquiryDraft {
  const copyText = `To: ${recipient}\nSubject: ${subject}\n\n${body}`;
  let mailto: string | null = null;
  let composeMailto = `mailto:${recipient}`;
  try {
    // The fallback never includes a partial message. Its UI asks the sender to
    // paste the complete copy, even when the subject cannot fit or be encoded.
    const subjectOnly = `mailto:${recipient}?subject=${encodeURIComponent(subject)}`;
    if (subjectOnly.length <= 1800) composeMailto = subjectOnly;
    // URI body uses CRLF; the displayed/copyable draft keeps the original text.
    const transportBody = body.replace(/\r\n|\r|\n/g, '\r\n');
    const uri = `mailto:${recipient}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(transportBody)}`;
    if (uri.length <= 1800) mailto = uri;
  } catch {
    // Unpaired UTF-16 is not URI-encodable. Do not crash or discard the draft.
  }
  return {subject, body, copyText, mailto, composeMailto};
}

/** Partial Contact-form copy recovery only. Does not validate, submit or send. */
export function prepareContactEmail(input: EnquiryFields): EnquiryDraft {
  for (const key of ['name', 'email', 'subject', 'message'] as const) {
    if (typeof input[key] !== 'string') throw new TypeError('Expected text form fields.');
  }
  const subject = (input.subject || 'Website enquiry').replace(/[\r\n]+/g, ' ');
  const body = `Name: ${input.name}\nEmail: ${input.email}\n\n${input.message}`;
  return formatDraft(CONTACT_ENQUIRY_EMAIL, subject, body);
}
