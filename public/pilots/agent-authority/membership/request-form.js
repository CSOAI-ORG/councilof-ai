import { prepareReviewRequest } from './review-request.js';

const form = document.querySelector('#review-request');
const result = document.querySelector('#request-result');
const status = document.querySelector('#request-status');
const output = document.querySelector('#request-copy');
const email = document.querySelector('#request-email');
let current = null;

function selectDraft() {
  output.focus();
  output.select();
}

form.addEventListener('submit', event => {
  event.preventDefault();
  try {
    current = prepareReviewRequest(Object.fromEntries(new FormData(form)));
    output.value = current.copyText;
    email.hidden = !current.mailto;
    if (current.mailto) email.href = current.mailto;
    else email.removeAttribute('href');
    result.hidden = false;
    status.textContent = current.mailto
      ? 'Your draft is ready. Open it in your email app, review it and send it when you are ready.'
      : 'Your draft is ready. It is too long for an email link. Copy or download the complete request and send it to contact@csoai.org.';
    result.focus();
  } catch (error) {
    current = null;
    result.hidden = true;
    status.textContent = error.message;
  }
});

form.addEventListener('input', () => {
  current = null;
  result.hidden = true;
  email.removeAttribute('href');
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
form.hidden = false;
