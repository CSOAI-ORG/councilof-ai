import { prepareReviewRequest } from './review-request.js?v=6502f0f41085aadd3ccc1bc1daacc6021baffc9de835e5a2b9a135f8e1aa56ee';
import { annualMembershipPlan, formatAnnualGuideFee } from './membership-offers.js?v=41897307c316efc1f96366040006be695378e0a5d7d44b2e62ef6f23e26ac3ea';

const form = document.querySelector('#review-request');
const result = document.querySelector('#request-result');
const status = document.querySelector('#request-status');
const output = document.querySelector('#request-copy');
const email = document.querySelector('#request-email');
const emailHelp = document.querySelector('#request-email-help');
let current = null;

function showSelectedScope() {
  const plan = annualMembershipPlan(form.elements.service.value);
  const limit = plan?.maxClaims || 10;
  form.elements.claims.maxLength = limit === 50 ? 15000 : 3000;
  document.querySelector('#request-claims-label').textContent = `Up to ${limit} claims and their public sources`;
  const summary = document.querySelector('#request-plan-summary');
  summary.hidden = !plan;
  summary.textContent = plan
    ? `${plan.title}: ${formatAnnualGuideFee(plan)} annual guide fee. Up to ${plan.maxClaims} active claims across ${plan.maxWorkflows} workflow${plan.maxWorkflows === 1 ? '' : 's'}, ${plan.schedule} checks. Eligibility, taxes, source access and reviewer capacity must be confirmed before an annual invoice.`
    : '';
}

function selectDraft() {
  output.focus();
  output.select();
}

form.addEventListener('submit', event => {
  event.preventDefault();
  try {
    const rawFields = Object.fromEntries(new FormData(form));
    current = prepareReviewRequest(rawFields);
    if (rawFields.email && String(rawFields.email).includes('@') && typeof globalThis.fetch === 'function') {
      try {
        void Promise.resolve(
          globalThis.fetch('/api/contact', {
            method: 'POST',
            headers: { 'content-type': 'application/json' },
            body: JSON.stringify({
              kind: 'membership_enquiry',
              name: String(rawFields.organisation || rawFields.name || ''),
              email: String(rawFields.email),
              subject: `Annual Evidence Membership request (${String(rawFields.service || 'membership')})`,
              message: current.copyText,
            }),
          }),
        ).catch(() => {});
      } catch {
        /* non-blocking: local email/copy draft still renders immediately */
      }
    }
    output.value = current.copyText;
    email.href = current.mailto || current.composeMailto;
    email.textContent = current.mailto ? 'Open email draft' : 'Open email to add request';
    email.hidden = false;
    emailHelp.hidden = !!current.mailto;
    if (current.mailto) email.removeAttribute('aria-describedby');
    else email.setAttribute('aria-describedby', 'request-email-help');
    result.hidden = false;
    status.textContent = current.mailto
      ? 'Your draft is ready. Open it in your email app, review it and send it when you are ready.'
      : 'Your complete request is ready. Copy or download it, then add it to your email.';
    result.focus();
  } catch (error) {
    current = null;
    result.hidden = true;
    email.removeAttribute('href');
    email.hidden = true;
    emailHelp.hidden = true;
    output.value = '';
    status.textContent = error.message;
  }
});

form.addEventListener('input', () => {
  showSelectedScope();
  current = null;
  result.hidden = true;
  email.removeAttribute('href');
  email.hidden = true;
  emailHelp.hidden = true;
  output.value = '';
  status.textContent = 'Prepare the request again to include your changes.';
});

document.querySelector('#request-copy-button').addEventListener('click', async () => {
  if (!current) return;
  const draft = current;
  try {
    await navigator.clipboard.writeText(draft.copyText);
    if (current === draft) status.textContent = 'Request copied. Paste it into your email app and send it to contact@csoai.org.';
  } catch {
    if (current !== draft) return;
    selectDraft();
    status.textContent = 'Copy the selected text into your email app and send it to contact@csoai.org.';
  }
});

document.querySelector('#request-download').addEventListener('click', () => {
  if (!current) return;
  const url = URL.createObjectURL(new Blob([current.copyText], { type: 'text/plain;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'Council-evidence-review-request.txt';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  status.textContent = 'Your request file is ready to save. Attach it to an email to contact@csoai.org.';
});

for (const link of document.querySelectorAll('[data-review-service]')) {
  link.addEventListener('click', () => {
    form.elements.service.value = link.dataset.reviewService;
    form.dispatchEvent(new Event('input'));
  });
}

// Expose the form only after its local handlers are installed. Without JavaScript
// the page uses its explicit email fallback and never submits the fields as a URL.
showSelectedScope();
form.hidden = false;
