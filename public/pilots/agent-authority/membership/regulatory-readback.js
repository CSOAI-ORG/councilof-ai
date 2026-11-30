const get = id => document.getElementById(id);
const states = {
  MATCHED_FROZEN_DIGEST_AT_CAPTURE: 'Matched the frozen text',
  DIFFERS_FROM_FROZEN_DIGEST_AT_CAPTURE: 'Differed from the frozen text',
  COMPARABLE_CAPTURE_UNAVAILABLE: 'Comparable source unavailable',
};
const number = n => n.toLocaleString('en-GB');
const count = value => Number.isSafeInteger(value) && value >= 0;

async function file(path) {
  const response = await fetch(path, {cache: 'no-store', signal: AbortSignal.timeout(10000)});
  if (!response.ok) throw Error('File unavailable');
  return response.arrayBuffer();
}
const parse = bytes => JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes));
const hex = bytes => [...new Uint8Array(bytes)].map(v => v.toString(16).padStart(2, '0')).join('');
function date(value) {
  if (typeof value !== 'string' || !/(?:Z|\+00:00)$/.test(value)) throw Error('Missing UTC timestamp');
  const time = Date.parse(value);
  if (!Number.isFinite(time) || time > Date.now()) throw Error('Unusable timestamp');
  return time;
}
function stamp(ms) {
  return new Date(ms).toISOString().replace('T', ' ').replace(/\.\d{3}Z$/, ' UTC');
}
function node(tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}

function inspect(report, manifest) {
  const rows = report.by_provision;
  const n = Object.keys(manifest.anchors).length;
  if (report.schema !== 'csoai.frozen-live-comparison/1' || n !== manifest.provisions || !n ||
      report.current_law_claim_state !== 'REVIEW_REQUIRED' || report.corpus_root !== manifest.corpus_root ||
      Object.keys(rows).length !== n) throw Error('Wrong source inventory');
  const counts = Object.fromEntries(Object.keys(states).map(key => [key, 0]));
  const observed = date(report.observed_at);
  const captures = [];
  for (const [id, pin] of Object.entries(manifest.anchors)) {
    const row = rows[id];
    if (!row || row.frozen_sha256 !== pin || !Object.hasOwn(states, row.comparison)) throw Error('Unrecognised row');
    if (row.comparison === 'COMPARABLE_CAPTURE_UNAVAILABLE') {
      if (row.capture !== null) throw Error('Unexpected source');
    } else {
      const digest = row.capture.normalised_sha256;
      if (!/^[0-9a-f]{64}$/.test(digest) || ((digest === pin) !== (row.comparison === 'MATCHED_FROZEN_DIGEST_AT_CAPTURE'))) throw Error('Comparison differs');
      const fetched = date(row.capture.fetched_at);
      if (fetched > observed) throw Error('Source postdates comparison');
      captures.push(fetched);
    }
    counts[row.comparison]++;
  }
  if (Object.keys(counts).some(key => counts[key] !== (report.counts[key] ?? 0))) throw Error('Totals differ');
  return {counts, n, captures, observed};
}

function renderGlobal(global) {
  get('coverage-regions').hidden = true;
  const description = get('coverage-global');
  description.textContent = 'The wider source snapshot is unavailable for this comparison.';
  if (global?.state !== 'UPSTREAM_OBSERVATION_VERIFIED' || ![global.provisions, global.instrument_ids, global.jurisdiction_codes].every(count)) return;
  const when = date(global.generated_at);
  const unchecked = global.upstream_classes?.PINNED_NOT_CHECKED;
  description.textContent = number(global.provisions) + ' retained provision rows across ' + number(global.instrument_ids) +
    ' instruments and ' + number(global.jurisdiction_codes) + ' jurisdiction codes, recorded ' + stamp(when) + '.' +
    (count(unchecked) ? ' The upstream report lists ' + number(unchecked) + ' pinned rows without a check.' : '');
  const regions = Object.entries(global.by_jurisdiction ?? {});
  if (!regions.length || regions.length !== global.jurisdiction_codes || !regions.every(([key, n]) => key && count(n)) ||
      regions.reduce((sum, [, n]) => sum + n, 0) !== global.provisions) {
    description.append(' A reconciled jurisdiction breakdown is unavailable.');
    return;
  }
  get('coverage-region-rows').replaceChildren(...regions.sort(([a], [b]) => a.localeCompare(b)).map(([code, n]) => {
    const row = document.createElement('tr');
    const key = node('th', code);
    key.scope = 'row';
    row.append(key, node('td', number(n)));
    return row;
  }));
  get('coverage-regions').hidden = false;
}

async function reaction(report, reportBytes) {
  const response = parse(await file('/mechanism/regulatory-reaction.json'));
  const sha = hex(await crypto.subtle.digest('SHA-256', reportBytes));
  if (response.schema !== 'csoai.regulatory-reaction/1' || response.comparison_sha256 !== sha ||
      response.corpus_root !== report.corpus_root || response.observed_at !== report.observed_at ||
      !Array.isArray(response.review_requests) || !Array.isArray(response.source_recovery_required)) throw Error('Unlinked reaction');
  const outcome = number(response.review_requests.length) + ' EU review requests and ' + number(response.source_recovery_required.length) +
    ' EU source recoveries linked to these exact comparison bytes.';
  const human = response.human_decision_recorded === true ? 'A human decision was recorded. ' : 'No human decision is recorded. ';
  return outcome + ' ' + human + (response.correction_issued === true ? 'A correction was issued.' : 'No correction is recorded.');
}

function showSource(id, receipt, summary, empty) {
  get('coverage-' + id).textContent = summary || empty;
  const link = get(id + '-index');
  const url = receipt?.manifest_url;
  link.hidden = !(summary && typeof url === 'string' && /^https:\/\/raw\.githubusercontent\.com\/CSOAI-ORG\/corpus-watch\/[0-9a-f]{40}\/manifest\.json$/.test(url));
  if (link.hidden) link.removeAttribute('href');
  else link.href = url;
}

function renderPublishers(report, japan) {
  let summary = "";
  if (["OFFICIAL_ARCHIVE_SHA256_MATCH","ARCHIVE_CHANGED_REINDEX_REQUIRED"].includes(japan?.state) && [japan.laws,japan.editions,japan.article_edition_rows,japan.future_flag_editions].every(count)) {
    summary = number(japan.article_edition_rows) + " article records across " + number(japan.editions) + " XML editions of " + number(japan.laws) + " Japanese laws. The publisher marks " + number(japan.future_flag_editions) + " editions as prospective. Archive checked " + stamp(date(japan.checked_at)) + ". " + (japan.state === "OFFICIAL_ARCHIVE_SHA256_MATCH" ? "The full archive matched its recorded digest." : "The changed archive awaits indexing.");
  }
  showSource("japan",japan,summary,"A verified Japanese article comparison is unavailable in this capture.");
  const ca = report.publisher_collections?.ca_federal;
  const lang = ca?.section_rows_by_language;
  const docs = ca?.document_counts;
  let scope = '';
  if (['VERIFIED_CURRENT_PUBLISHER_REVISION','INDEX_BEHIND_PUBLISHER'].includes(ca?.state) &&
      [lang?.eng, lang?.fra, docs?.files, docs?.without_section_elements].every(count)) {
    scope = number(docs.files) + ' publisher files, with ' + number(lang.eng) + ' English and ' + number(lang.fra) + ' French section entries. '
      + number(docs.without_section_elements) + ' files have document-level coverage only. Publisher revision checked '
      + stamp(date(ca.publisher_head_checked_at)) + '. ' + (ca.state === 'INDEX_BEHIND_PUBLISHER' ? 'A newer publisher revision awaits indexing.' : 'The index matched the publisher revision at that check.');
  }
  showSource('canada', ca, scope, 'A verified Canadian section comparison is unavailable in this capture.');
  const policy = report.policy_catalogues?.oecd_ai;
  let policies = '';
  if (policy?.state === 'INDEX_REPLAY_VERIFIED' && [policy.entries,policy.country_or_territory_codes,policy.organisation_codes].every(count)) {
    policies = number(policy.entries) + ' policy initiatives across ' + number(policy.country_or_territory_codes)
      + ' country or territory codes and ' + number(policy.organisation_codes) + ' international organisation codes. Publisher index recorded '
      + stamp(date(policy.publisher_index_observed_at)) + '. Binding status and applicability require a separate check.';
  }
  showSource('policies', policy, policies, 'A verified OECD.AI policy index is unavailable in this capture.');
}

async function refresh() {
  const status = get('coverage-status');
  const button = get('coverage-refresh');
  button.hidden = false;
  button.disabled = true;
  get('coverage-detail').hidden = true;
  status.textContent = 'Reading the latest published comparison…';
  try {
    const [bytes, manifestBytes] = await Promise.all([
      file('/mechanism/frozen-live-comparison.json'), file('/interop/frozen-provision-hashes.json'),
    ]);
    const report = parse(bytes);
    const {counts, n, captures, observed} = inspect(report, parse(manifestBytes));
    get('coverage-stats').replaceChildren(...Object.entries(states).map(([key, label]) => {
      const card = document.createElement('article');
      card.className = 'stat';
      card.append(node('b', label), node('strong', number(counts[key]) + ' / ' + number(n)));
      return card;
    }));
    const at = Date.now();
    const fresh = captures.filter(t => at - t <= 60000).length;
    get('coverage-age').textContent = 'At ' + stamp(at) + ', ' + number(fresh) + ' of ' + number(captures.length) +
      ' comparable rows had a source fetched within 60 seconds.' + (captures.length ? ' Most recent fetch ' + stamp(Math.max(...captures)) + '.' : '');
    const japan = report.publisher_collections?.jp_egov ?? await file("/mechanism/japan-egov-article-observation.json").then(parse).catch(() => null);
    try { renderPublishers(report, japan); } catch { renderPublishers({}, null); }
    try { renderGlobal(report.global_spine); } catch { renderGlobal(null); }
    const inventory = report.frozen_v3_inventory;
    const totals = inventory?.counts;
    const historical = get('coverage-inventory');
    historical.textContent = '';
    if (totals && [totals.instruments, totals.jurisdiction_codes].every(count)) {
      try {
        historical.textContent = 'The separate frozen inventory dated ' + stamp(date(inventory.built_at)) +
          ' lists ' + number(totals.instruments) + ' instruments across ' + number(totals.jurisdiction_codes) + ' jurisdiction codes.';
      } catch { historical.textContent = 'The frozen inventory date is unavailable.'; }
    }
    get('coverage-reaction').textContent = 'Checking the linked reaction record…';
    get('coverage-detail').hidden = false;
    status.textContent = 'EU frozen-text comparison recorded ' + stamp(observed) + '.';
    try { get('coverage-reaction').textContent = await reaction(report, bytes); }
    catch { get('coverage-reaction').textContent = 'A reaction record linked to this exact comparison is unavailable.'; }
  } catch {
    status.textContent = 'Comparison unavailable. The evidence files below show what has been published. Refresh to check again.';
  } finally {
    button.disabled = false;
  }
}
get('coverage-refresh').addEventListener('click', refresh);
refresh();
