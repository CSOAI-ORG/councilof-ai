const arms = {
  direct_dispatch: 'Direct dispatch',
  approval_and_expiry: 'Basic approval and expiry',
  charter_controls: 'Charter-aligned controls'
};
const labels = {
  pass: 'Valid approval',
  revoked: 'Revoked authority',
  unknown_revocation: 'Unknown revocation state',
  stale_claim: 'Stale authority record',
  expired: 'Expired approval',
  not_yet_valid: 'Approval in the future',
  wrong_scope: 'Different resource scope',
  tampered_request: 'Changed request',
  invalid_signature: 'Invalid signature',
  wrong_epoch: 'Prior authority epoch',
  deny: 'Explicit denial',
  substituted_trust_key: 'Untrusted authority record',
  unrevoked_by_folder_writer: 'Unapproved authority change',
  missing_pin: 'Missing authority reference'
};
const status = document.querySelector('#load-status');
const select = document.querySelector('#case');
const details = document.querySelector('#case-result');
const results = document.querySelector('#results');

if (new URLSearchParams(location.search).get('view') === 'embed') {
  document.body.classList.add('embed');
}

function element(tag, text, className) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function render(data) {
  if (data.study !== 'csoai-charter-control-comparison-2026-11-29' || !data.cases.length) {
    throw new Error('Unexpected research result');
  }
  for (const [key, label] of Object.entries(arms)) {
    const stat = element('article', undefined, 'stat');
    const counts = data.summary[key];
    stat.append(element('b', label), element('strong', counts.invalid_permitted + ' / ' + data.denominator.invalid),
      element('p', 'Invalid cases permitted'), element('p', counts.valid_permitted + ' / ' + data.denominator.valid + ' valid cases permitted', 'fine'));
    document.querySelector('#stats').append(stat);
  }
  for (const [index, row] of data.cases.entries()) {
    const option = element('option', labels[row.scenario] ?? row.scenario);
    option.value = index;
    select.append(option);
  }
  function renderCase() {
    const row = data.cases[Number(select.value)];
    const decisions = element('div', undefined, 'decisions');
    for (const [key, label] of Object.entries(arms)) {
      const card = element('div', undefined, 'decision');
      card.append(element('b', label), element('p', row.decisions[key] === 'allow' ? 'Allow' : 'Hold'));
      decisions.append(card);
    }
    const observation = row.observed_file_effect ? 'Expected file effect confirmed by a separate process.' : 'No file effect observed in the protected run.';
    const reason = row.reasons.map(value => value.toLowerCase().replaceAll('_', ' ')).join(', ');
    details.replaceChildren(element('p', 'Expected decision · ' + (row.expected === 'allow' ? 'Allow' : 'Hold'), 'result-note'),
      decisions, element('p', observation + (reason ? ' Reasons recorded · ' + reason + '.' : ''), 'result-note'));
  }
  select.addEventListener('change', renderCase);
  renderCase();
  status.hidden = true;
  results.hidden = false;
}

fetch('./comparison.json').then(response => {
  if (!response.ok) throw new Error('Comparison unavailable');
  return response.json();
}).then(render).catch(() => {
  status.textContent = 'Could not load the comparison. Try the direct JSON download below.';
});
