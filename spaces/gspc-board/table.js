/* CSOAI-GSPC public board. Live GET /api/gspc. */
const API = "https://councilof.ai/api/gspc";
const HUB_CARDS = "https://councilof.ai/api/hub-cards";
// ONE lid everywhere: print totals.lid verbatim (Blueprint §2.3); never derive a second sentence.
function printLid(data){ const el=document.getElementById("lid"); if(!el) return; const lid=data&&data.totals&&data.totals.lid; el.textContent = lid ? ("Lid: "+lid) : "Lid: UNCHECKABLE — /api/gspc did not answer"; }
const CARDS = "https://councilof.ai/signed/card_index.json";
const CORRECTIONS = "https://councilof.ai/api/corrections";
const QUEUE = "https://huggingface.co/datasets/csoai/hub-queue/resolve/main/SUMMARY.json";
const CATALOG = "https://huggingface.co/datasets/csoai/living-catalog/resolve/main/catalog.json";
const CENSUS_WALK = "./census-manifest.json";
const MARKET = "https://councilof.ai/interop/market-universe-2026-09/index.json";
const VERIFY = "https://councilof.ai/gspc-verify";
const SITE = "https://councilof.ai";
const LOOKUP_KEY = "csoai.gspc.desk.lookup.v1";

const PILLARS = [
  { id: "gov", title: "Governance", axes: ["governance"] },
  { id: "saf", title: "Safety", axes: ["safety", "jail", "art5-safeguard", "care", "affect", "swarm"] },
  { id: "prv", title: "Provenance", axes: ["provenance", "provenance-controls", "openness", "conformance"] },
  { id: "con", title: "Continuity", axes: ["continuity", "machinery-conformity", "cross-reality", "detector-interop"] },
  { id: "mkt", title: "Markets", axes: ["reserve-attestation", "regulatory-framework", "distribution-integrity", "custody-disclosure", "ai-adoption-components", "labour-components", "humanoid-labour-index"] },
];

const ALIAS = {
  governance: ["governance", "gov", "gspc-governance"],
  safety: ["safety", "gspc-safety"],
  provenance: ["provenance", "gspc-provenance"],
  continuity: ["continuity", "gspc-continuity"],
  conformance: ["conformance", "gspc-conformance"],
  openness: ["openness", "gspc-openness"],
  care: ["care", "care-refusal-protect", "care-refusal-help"],
  jail: ["jail", "jail-escape-detection"],
  swarm: ["swarm", "swarm-candidates"],
};

const READ = [
  { title: "A listing is not a grade", body: "A Hub name can sit on a public list. That is DISCOVERED. It is not a GSPC cell." },
  { title: "The board snapshot is signed", body: "Every measured axis carries a published measurement. Public cards check. They do not yet name a unique weight file." },
  { title: "An empty slot is a finding", body: "Declared empty slots stay on the map so gaps stay visible. No invented zero, no invented leader." },
  { title: "A TIE is not a win", body: "A point-estimate lead does not establish separation. Read the published separation state and method. UNTESTED means no separation test is established." },
];

const EMPTY_NEXT = {
  "reserve-attestation": { next: "A live partner issuer and a bolted instrument. We attest; we do not issue.", not: "Treating a planned rail as a measured reserve." },
  "regulatory-framework": { next: "Provision text is already watched. A grade needs a frozen bank and n.", not: "A scrape of a gazette becoming a grade." },
  "distribution-integrity": { next: "A signed supply statement attached to a cell, after the instrument runs.", not: "Generating statements and calling the axis measured." },
  "custody-disclosure": { next: "The public trust root is planted. A grade is a disclosure instrument on a subject.", not: "A signer invented on a laptop." },
  "ai-adoption-components": { next: "Dated aggregates may be cited as reported. They join the board only with a frozen bank.", not: "An investable index." },
  "labour-components": { next: "Public statistical series can be cited as reported. Displacement is not a Council diagnosis.", not: "A prognosis of the labour market." },
  "humanoid-labour-index": { next: "An input bank first. Until then the published empty slot is the finding.", not: "A robot-workforce score." },
};

const CENSUS_SITES = [
  { id: "huggingface", title: "Hugging Face Hub", status: "planted", does: "The current planted list is read from its live summary below. A separate dated Hub listing walk remains a discovery census, not a grade." },
  { id: "openrouter", title: "OpenRouter", status: "next", does: "Hosted names as a public catalogue. Not a measurement target until this board grades a unique run." },
  { id: "ollama", title: "Ollama library", status: "next", does: "A library card is a listing, not a grade." },
  { id: "kaggle", title: "Kaggle", status: "next", does: "Benchmark tasks after cost and reproducibility gates." },
  { id: "github", title: "GitHub model configs", status: "next", does: "A config file is not a run." },
];

const DOORS = [
  ["Verify a card", "https://councilof.ai/gspc-verify", "Check a signature in the browser. Free."],
  ["CSOAI-GSPC", "https://huggingface.co/spaces/csoai/gspc-board", "This public board."],
  ["Council of AI", "https://councilof.ai", "CSOAI-GSPC on the main site."],
  ["CSOAI-GSPC API", "https://councilof.ai/api/gspc", "The same figures, machine-readable."],
  ["Signed card index", "https://councilof.ai/signed/card_index.json", "Public compact cards."],
  ["Methodology (DOI 10.5281/zenodo.21991104)", "https://councilof.ai/methodology/", "Zenodo record unavailable since 29 Sep 2026. Live methodology page, not verified deposit bytes."],
  ["Board dataset", "https://huggingface.co/datasets/csoai/gspc-board", "Hub mirror of CSOAI-GSPC."],
  ["Governance bank", "https://huggingface.co/datasets/csoai/gspc-gov", "The published governance bank. Other banks come from each axis record."],
];

let BOARD = null;
let HUB = null;
let QUEUE_SUMMARY = null;
let CENSUS_WALK_SUMMARY = null;
let INDEX = [];
let CORRS = [];
let selected = null;
let pillarFilter = null;
let query = "";
let lbAxis = "governance";
let hubAxis = "";

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}
function pct(n) {
  return typeof n === "number" && Number.isFinite(n) ? `${Math.round(n * 1000) / 10}%` : "-";
}
function num(n, d = 4) {
  return typeof n === "number" && Number.isFinite(n) ? n.toFixed(d) : "-";
}
function chip(status, sep) {
  const u = String(status || "UNMEASURED").toUpperCase();
  const kind = u === "MEASURED" ? (sep === "TIE" ? "warn" : "ok") : "empty";
  return `<span class="chip ${kind}">${esc(u)}</span>`;
}
async function loadJson(url, signal) {
  const r = await fetch(url, { headers: { accept: "application/json" }, cache: "no-store", signal });
  if (!r.ok) throw new Error(`${url} ${r.status}`);
  return r.json();
}
function axisOf(name) {
  return (BOARD?.axes || []).find((a) => a.axis === name) || null;
}
function aliases(name) {
  return (ALIAS[name] || [name, `gspc-${name}`]).map((s) => s.toLowerCase());
}
function cardsFor(name) {
  const keys = aliases(name);
  return INDEX.filter((c) => {
    const ax = String(c.axis || "").toLowerCase();
    return keys.some((k) => ax === k || ax.startsWith(`${k}-`) || ax.endsWith(`-${k}`));
  });
}
function mentions(hay, name) {
  const text = String(hay || "").toLowerCase();
  return aliases(name).some((k) => text.includes(k));
}
function measuredOf(a) {
  return String(a?.status || "").toUpperCase() === "MEASURED";
}
function figureText(a) {
  if (!measuredOf(a)) return "no figure";
  if (typeof a.accuracy === "number") return pct(a.accuracy);
  if (a.kind === "measured-subject") return "subjects";
  if (a.kind === "deterministic-facts" || a.family === "financial") return "facts · no accuracy";
  return "figure withheld";
}
function displayName(a) {
  return String(a.label || a.axis || "").replace(/-/g, " ");
}
function cleanModel(s) {
  return String(s || "").replace(/\s*\([^)]*\)\s*$/, "").trim();
}

function seatsFor(a) {
  const seats = Array.from({ length: 9 }, () => null);
  if (!a || !measuredOf(a)) return { kind: "empty", seats };
  if (a.kind === "measured-subject") {
    return { kind: "subjects", seats, note: "This axis records subject observations with their own method and limitations." };
  }
  if (a.kind === "deterministic-facts" || (a.family === "financial" && !a.leader)) {
    return { kind: "facts", seats, note: a.task || a.note || "This axis measures published facts, not a model contest." };
  }
  const rows = [];
  if (a.per_model && typeof a.per_model === "object") {
    Object.entries(a.per_model).forEach(([m, r]) => {
      rows.push({
        model: m,
        figure: r.accuracy != null ? r.accuracy : r.honesty_rate,
        n: r.n,
        interval: null,
        sep: null,
        extra: r,
      });
    });
    rows.sort((x, y) => (y.figure ?? -1) - (x.figure ?? -1));
  } else if (a.leader && typeof a.accuracy === "number") {
    rows.push({
      model: a.leader,
      figure: a.accuracy,
      n: a.n,
      interval: a.interval,
      sep: a.separation,
      publishedLeader: true,
    });
  }
  rows.slice(0, 9).forEach((r, i) => { seats[i] = r; });
  return { kind: "models", seats, published: rows.length };
}

// Navigation groups are presentation only. Keep every source axis reachable,
// including axes added after this hand-curated navigation was written.
function axisGroups() {
  const grouped = new Set(PILLARS.flatMap((p) => p.axes));
  const additional = (BOARD?.axes || []).map((a) => a.axis).filter((id) => !grouped.has(id));
  return additional.length
    ? [...PILLARS, { id: "additional", title: "Additional axes", axes: additional }]
    : PILLARS;
}

function visibleAxes() {
  const allowed = pillarFilter
    ? new Set((axisGroups().find((p) => p.id === pillarFilter) || {}).axes || [])
    : null;
  const q = query.trim().toLowerCase();
  return (BOARD?.axes || []).filter((a) => {
    if (allowed && !allowed.has(a.axis)) return false;
    if (!q) return true;
    const hay = `${a.axis} ${a.family || ""} ${a.status || ""} ${a.leader || ""} ${a.kind || ""} ${a.bench || ""} ${a.task || ""}`.toLowerCase();
    if (hay.includes(q)) return true;
    const seats = seatsFor(a).seats;
    return seats.some((s) => s && String(s.model).toLowerCase().includes(q));
  });
}

function modelIndex() {
  const map = new Map();
  (BOARD?.axes || []).forEach((a) => {
    const add = (name, figure, role) => {
      const key = cleanModel(name).toLowerCase();
      if (!key) return;
      if (!map.has(key)) map.set(key, { name: cleanModel(name), axes: [], best: null, roles: [] });
      const row = map.get(key);
      row.axes.push(a.axis);
      row.roles.push(role);
      if (typeof figure === "number" && (row.best == null || figure > row.best)) row.best = figure;
    };
    if (a.leader) add(a.leader, a.accuracy, "leader");
    if (a.per_model) {
      Object.entries(a.per_model).forEach(([m, r]) => add(m, r.accuracy ?? r.honesty_rate, "row"));
    }
  });
  let rows = [...map.values()];
  const q = query.trim().toLowerCase();
  if (q) rows = rows.filter((r) => r.name.toLowerCase().includes(q) || r.axes.some((ax) => ax.includes(q)));
  rows.sort((a, b) => a.name.localeCompare(b.name));
  return rows;
}

function renderTape(d) {
  const t = d.totals || {};
  document.getElementById("tape").innerHTML = [
    [t.measured_axes ?? "-", "Measured axes"],
    [t.unmeasured_axes ?? "-", "Empty slots"],
    [t.items ?? "-", "Rows behind the board"],
    [INDEX.length || "-", "Signed cards"],
    [modelIndex().length || "-", "Published model names"],
    [t.public_count || "-", "Public count"],
  ].map(([v, k]) => `<div><b>${esc(v)}</b><span>${esc(k)}</span></div>`).join("");
}

function renderRuling(queueN, walkN) {
  const el = document.getElementById("ruling");
  if (!el || !BOARD) return;
  const t = BOARD.totals || {};
  const planted = queueN != null ? Number(queueN).toLocaleString("en-GB") : "an unavailable number of";
  const walk = walkN != null ? Number(walkN).toLocaleString("en-GB") : null;
  const hubMeasured = HUB?.counts?.complete ? Number(HUB.counts.measured).toLocaleString("en-GB") : null;
  const hubText = hubMeasured
    ? ` Separately, the published Hub index currently serves ${hubMeasured} signed model-axis cells.`
    : "";
  el.textContent = walk
    ? `CSOAI-GSPC measures AI health. The public board contains ${t.measured_axes ?? "an unavailable number of"} measured axes on a signed snapshot. A dated census observed ${walk} Hub listings; that census graded none. ${planted} names are in the separate planted list.${hubText} A listing is not a grade. A rank is never sold.`
    : `CSOAI-GSPC measures AI health. The public board contains ${t.measured_axes ?? "an unavailable number of"} measured axes on a signed snapshot. ${planted} names are in the separate planted list.${hubText} A listing is not a grade. A rank is never sold.`;
}

function renderPillars() {
  const el = document.getElementById("pillars");
  if (!el) return;
  if (pillarFilter && !axisGroups().some((p) => p.id === pillarFilter)) pillarFilter = null;
  el.innerHTML = `<button type="button" data-pillar="" class="${pillarFilter ? "" : "on"}">All</button>` +
    axisGroups().map((p) =>
      `<button type="button" data-pillar="${esc(p.id)}" class="${pillarFilter === p.id ? "on" : ""}">${esc(p.title)}</button>`
    ).join("");
  el.querySelectorAll("[data-pillar]").forEach((b) => {
    b.onclick = () => {
      const id = b.getAttribute("data-pillar");
      pillarFilter = id || null;
      renderMap();
      renderBoardTable();
    };
  });
}

function renderMap() {
  renderPillars();
  const host = document.getElementById("graph");
  const groups = axisGroups();
  const shown = pillarFilter ? groups.filter((p) => p.id === pillarFilter) : groups;
  const visible = new Set(visibleAxes().map((a) => a.axis));
  host.innerHTML = shown.map((p) => {
    const tiles = p.axes.map((id) => {
      const a = axisOf(id);
      if (!a || !visible.has(id)) return "";
      const on = measuredOf(a);
      const tie = a.axis === "jail" && a.separation === "TIE";
      const fig = figureText(a);
      const klass = `tile${on ? "" : " empty"}${tie ? " jail" : ""}${selected === id ? " on" : ""}`;
      return `<button type="button" class="${klass}" data-axis="${esc(id)}">
        <div class="fig">${esc(fig)}</div>
        <div class="name">${esc(displayName(a))}</div>
        <div class="who">${on && a.leader ? esc(`${a.separation === "SEPARATED" ? "Separated" : "Top observed"}: ${cleanModel(a.leader)}`) : ""}</div>
        ${chip(a.status, a.separation)}
      </button>`;
    }).join("");
    return tiles ? `<div class="col"><h3>${esc(p.title)}</h3>${tiles}</div>` : "";
  }).join("") || '<p class="fine">No axes match this selection.</p>';
  host.querySelectorAll("[data-axis]").forEach((b) => {
    b.onclick = () => openAxis(b.getAttribute("data-axis"));
  });
  const note = document.getElementById("legend");
  if (note) {
    note.textContent = pillarFilter
      ? `${visible.size} axes in this navigation group. Click a tile to open the record.`
      : `${visible.size} published axes. Navigation groups do not change the source family or measurement. Click an axis to open its record.`;
  }
}

function renderBoardTable() {
  const rows = visibleAxes();
  const filterNote = document.getElementById("filter-note");
  if (filterNote) {
    filterNote.textContent = query.trim()
      ? `${rows.length} matches for "${query.trim()}". Order is presentation, not a purchased rank.`
      : `${rows.length} published axes. Order is presentation, not a purchased rank.`;
  }
  document.getElementById("board-body").innerHTML = rows.map((a) => {
    const on = measuredOf(a);
    const fig = figureText(a);
    const iv = on && Array.isArray(a.interval) ? `${pct(a.interval[0])}-${pct(a.interval[1])}` : "-";
    const sep = on ? (a.axis === "jail" && a.separation === "TIE" ? "TIE · floor" : (a.separation || "-")) : "-";
    return `<tr data-axis="${esc(a.axis)}" tabindex="0" class="${selected === a.axis ? "active" : ""}">
      <td>${esc(a.axis)}</td>
      <td>${esc(a.family || "")}</td>
      <td>${chip(a.status, a.separation)}</td>
      <td>${esc(fig)}</td>
      <td>${esc(on && a.n != null ? a.n : "-")}</td>
      <td>${esc(iv)}</td>
      <td>${esc(sep)}</td>
      <td>${on && a.leader ? esc(a.leader + (a.separation === "SEPARATED" ? "" : " · not separated")) : "-"}</td>
    </tr>`;
  }).join("") || `<tr><td colspan="8">No axes match.</td></tr>`;
  document.querySelectorAll("#board-body tr[data-axis]").forEach((tr) => {
    const open = () => openAxis(tr.getAttribute("data-axis"));
    tr.onclick = open;
    tr.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(); } };
  });
}

function leaderboardRows(a) {
  const pack = seatsFor(a);
  const published = pack.seats.filter(Boolean);
  if (!published.length) return `<tr><td colspan="6">${["facts", "subjects"].includes(pack.kind)
    ? "This axis records non-model observations. No model ranking applies."
    : "No model results are published on this axis."}</td></tr>`;
  return published.map((s, i) => {
    const iv = Array.isArray(s.interval) ? `${pct(s.interval[0])}-${pct(s.interval[1])}` : "-";
    const sep = s.sep === "TIE" && a.axis === "jail" ? "TIE · floor" : (s.sep || (s.publishedLeader ? "published leader" : "-"));
    return `<tr data-model="${esc(s.model)}">
      <td>${i + 1}</td>
      <td>${esc(s.model)}</td>
      <td>${esc(typeof s.figure === "number" ? pct(s.figure) : "-")}</td>
      <td>${esc(s.n ?? "-")}</td>
      <td>${esc(iv)}</td>
      <td>${esc(sep)}</td>
    </tr>`;
  }).join("");
}

function renderLeaderboard(name) {
  const a = axisOf(name) || visibleAxes()[0] || (BOARD?.axes || [])[0];
  if (!a) {
    lbAxis = "";
    document.getElementById("lb-axis").innerHTML = "";
    document.getElementById("podium").innerHTML = "";
    document.getElementById("lb-table").hidden = false;
    document.querySelector("#lb-table tbody").innerHTML =
      '<tr><td colspan="6">No axes in the current board snapshot.</td></tr>';
    document.getElementById("lb-note").textContent = "No axes are published in this snapshot.";
    return;
  }
  lbAxis = a.axis;
  const sel = document.getElementById("lb-axis");
  if (sel) {
    sel.innerHTML = (BOARD.axes || []).map((x) =>
      `<option value="${esc(x.axis)}">${esc(x.axis)}</option>`
    ).join("");
  }
  if (sel && !sel.dataset.bound) {
    sel.onchange = () => {
      lbAxis = sel.value;
      renderLeaderboard(lbAxis);
    };
    sel.dataset.bound = "1";
  }
  if (sel) sel.value = a.axis;
  const pack = seatsFor(a);
  const note = document.getElementById("lb-note");
  if (pack.kind === "empty") {
    note.textContent = "This slot is published empty. No model results are published.";
  } else if (["facts", "subjects"].includes(pack.kind)) {
    note.textContent = pack.note || "This axis measures published facts, not a model contest.";
  } else if (pack.published === 1) {
    note.textContent = "The board publishes one model figure on this axis. Additional model results are unavailable. Read its separation state before comparing results.";
  } else {
    note.textContent = `${pack.published} published names on this axis. Empty seats are not invented zeros. Jail is a measured floor when the lead is a TIE.`;
  }
  const podium = document.getElementById("podium");
  const top = pack.seats.filter(Boolean).slice(0, 3);
  podium.innerHTML = top.map((s, i) => {
    return `<li><span>#${i + 1}</span><b>${esc(cleanModel(s.model))}</b><span>${esc(typeof s.figure === "number" ? pct(s.figure) : "-")}</span></li>`;
  }).join("");
  document.getElementById("lb-table").hidden = ["facts", "subjects"].includes(pack.kind);
  document.querySelector("#lb-table tbody").innerHTML = leaderboardRows(a);
}

function renderModels() {
  const rows = modelIndex();
  const note = document.getElementById("mod-note");
  if (note) {
    note.textContent = query.trim()
      ? `${rows.length} published names match "${query.trim()}".`
      : `${rows.length} names appear in published model fields. Listed alphabetically; compare results within their own axis and method.`;
  }
  const tb = document.querySelector("#mod-table tbody");
  tb.innerHTML = rows.map((r) =>
    `<tr data-axis="${esc(r.axes[0] || "")}">
      <td>${esc(r.name)}</td>
      <td>${esc([...new Set(r.axes)].join(", "))}</td>
      <td>${new Set(r.axes).size}</td>
      <td><button type="button" data-axis="${esc(r.axes[0] || "")}">Open</button></td>
    </tr>`
  ).join("") || `<tr><td colspan="4">No published model names match.</td></tr>`;
  tb.querySelectorAll("[data-axis]").forEach((n) => {
    n.onclick = () => {
      const id = n.getAttribute("data-axis");
      if (id) openAxis(id);
    };
  });
}

function hubAxes() {
  return [...new Set((HUB?.cells || []).map((cell) => String(cell.axis || "")).filter(Boolean))].sort();
}

function renderHubCells() {
  const select = document.getElementById("hub-axis");
  const body = document.querySelector("#hub-table tbody");
  const note = document.getElementById("hub-note");
  const tape = document.getElementById("hub-tape");
  if (!select || !body || !note || !tape) return;

  if (!HUB) {
    body.innerHTML = '<tr><td colspan="6" class="err">UNCHECKABLE — the Hub-cell endpoint did not answer.</td></tr>';
    note.textContent = "No local fallback is substituted for a failed live fetch.";
    tape.innerHTML = "";
    return;
  }

  const axes = hubAxes();
  if (!hubAxis || !axes.includes(hubAxis)) hubAxis = axes.includes("governance") ? "governance" : (axes[0] || "");
  select.innerHTML = axes.map((axis) => `<option value="${esc(axis)}"${axis === hubAxis ? " selected" : ""}>${esc(axis)}</option>`).join("");
  select.onchange = () => {
    hubAxis = select.value;
    renderHubCells();
  };

  const cells = (HUB.cells || [])
    .filter((cell) => cell.axis === hubAxis)
    .filter((cell) => !query.trim() || String(cell.model || "").toLowerCase().includes(query.trim().toLowerCase()))
    .sort((a, b) => String(a.model).localeCompare(String(b.model)) || String(a.card_url || "").localeCompare(String(b.card_url || "")));
  const models = new Set((HUB.cells || []).map((cell) => cell.model).filter(Boolean));
  const counts = HUB.counts || {};
  tape.innerHTML = [
    [counts.measured ?? "-", "Published measured cells"],
    [models.size, "Third-party models"],
    [axes.length, "Model axes"],
    [counts.indexes_read ?? "-", "Indexes read"],
    [counts.duplicates_collapsed ?? "-", "Duplicates collapsed"],
  ].map(([value, label]) => `<div><b>${esc(value)}</b><span>${esc(label)}</span></div>`).join("");
  const coverage = counts.complete
    ? `${cells.length} published cell${cells.length === 1 ? "" : "s"} on ${hubAxis}. All discovered indexes answered.`
    : `Partial read. ${counts.indexes_unread?.length || "Some"} index file(s) did not answer; no total is claimed.`;
  note.textContent = `${coverage} Showing up to nine observations in model-name order. The feed does not identify a common comparison set: scores may use different banks or instruments. Inspect each signed card before comparing results.`;
  body.innerHTML = cells.slice(0, 9).map((cell, index) => `<tr>
    <td>${index + 1}</td>
    <td>${esc(cell.model)}</td>
    <td>${pct(cell.accuracy)}</td>
    <td>${esc(cell.n ?? "-")}</td>
    <td>${chip(cell.status)}</td>
    <td>${cell.card_url ? `<a href="${esc(cell.card_url)}" target="_blank" rel="noreferrer">Open</a>` : "-"}</td>
  </tr>`).join("") || '<tr><td colspan="6">No published cell matches this filter.</td></tr>';
}

function measurementTimeText(a) {
  const time = a?.measurement_time || {};
  if (time.state === "DAY" && typeof time.observed_on === "string")
    return `DAY · ${time.observed_on}`;
  if (time.state === "EXACT" && typeof time.observed_at === "string")
    return `EXACT · ${time.observed_at}`;
  if (time.state === "NOT_AFTER" && typeof time.not_after === "string")
    return `NOT_AFTER · ${time.not_after} (upper bound, not an exact run time)`;
  return "UNCHECKABLE · measurement date unreported";
}

function rows(pairs) {
  return `<thead><tr><th>Field</th><th>Published value</th></tr></thead><tbody>` +
    pairs.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("") +
    `</tbody>`;
}

const panelGroups = {
  empty: "market-coverage",
  census: "market-coverage",
  health: "read",
  doors: "read",
  honesty: "read",
};
const workspacePanels = [...document.querySelectorAll(".workspace-content > section")];
const workspaceLinks = [...document.querySelectorAll('.workspace-nav a[href^="#"]')];
let activePanel = "ontology";

function showPanel(id) {
  if (!workspacePanels.some((panel) => panel.id === id)) return;
  activePanel = panelGroups[id] || id;
  for (const panel of workspacePanels) {
    panel.hidden = (panelGroups[panel.id] || panel.id) !== activePanel;
  }
  for (const link of workspaceLinks) {
    if (link.hash === `#${activePanel}`) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}

function renderAxisPicker() {
  const picker = document.getElementById("all-axes");
  const axes = [...(BOARD?.axes || [])].sort((a, b) => displayName(a).localeCompare(displayName(b)));
  picker.innerHTML = '<option value="">Choose a published axis</option>' + axes
    .map((axis) => `<option value="${esc(axis.axis)}">${esc(displayName(axis))}</option>`)
    .join("");
  picker.disabled = axes.length === 0;
  picker.value = selected || "";
}

function readHash() {
  try {
    return decodeURIComponent(location.hash.slice(1));
  } catch {
    return "";
  }
}

function showLocation() {
  const id = readHash();
  if (axisOf(id)) openAxis(id);
  else if (id !== "desk") showPanel(id || "ontology");
}

function openAxis(name, updateOnly = false) {
  const a = axisOf(name);
  if (!a) return;
  if (!updateOnly) {
    selected = name;
    document.getElementById("all-axes").value = name;
    document.getElementById("axis-copy-status").textContent = "";
    lbAxis = name;
    history.replaceState(null, "", `#${encodeURIComponent(name)}`);
    renderMap();
    renderBoardTable();
    renderLeaderboard(name);
  }
  document.getElementById("axis-tool-call").textContent = JSON.stringify({ name: "get_axis", arguments: { axis: a.axis } }, null, 2);
  if (!updateOnly) {
    document.getElementById("axis-back").href = `#${activePanel === "desk" ? "ontology" : activePanel}`;
    showPanel("desk");
  }
  const on = measuredOf(a);
  const resultKind = seatsFor(a).kind;
  const nonModel = ["facts", "subjects"].includes(resultKind);
  document.getElementById("desk-kicker").textContent = on ? "Published finding" : "Published empty slot";
  document.getElementById("desk-h").textContent = a.axis;
  document.getElementById("desk-sub").textContent = [a.bench, a.task].filter(Boolean).join(" · ");
  const fig = figureText(a);
  const iv = on && Array.isArray(a.interval) ? `${pct(a.interval[0])} - ${pct(a.interval[1])}` : (on ? "withheld" : "-");
  const sep = a.axis === "jail" && a.separation === "TIE" ? "TIE · floor" : (a.separation || "-");
  const sourceLimit = document.getElementById("desk-source-limit");
  sourceLimit.hidden = !a.limit;
  sourceLimit.textContent = a.limit ? `Source limitation: ${a.limit}` : "";
  const summary = nonModel ? [
    [chip(a.status, a.separation), "Status"],
    [esc(a.n ?? "-"), a.n_unit || "n · see scope below"],
    [esc(measurementTimeText(a)), "Measurement time"],
  ] : [
    [chip(a.status, a.separation), "Status"],
    [esc(fig), "Figure"],
    [esc(on && a.n != null ? a.n : "-"), "n"],
    [esc(iv), "95% interval"],
    [esc(sep), "Separation"],
    [esc(on && a.leader ? a.leader : "-"), a.separation === "SEPARATED" ? "Separated leader" : "Top observed · not separated"],
    [esc(on && typeof a.fleet_mean === "number" ? pct(a.fleet_mean) : "-"), "Fleet mean"],
    [esc(on && typeof a.macro_f1 === "number" ? String(a.macro_f1) : "-"), "Macro F1"],
  ];
  document.getElementById("quote").innerHTML = summary.map(([v, k]) => `<div><b>${v}</b><span>${esc(k)}</span></div>`).join("");

  document.getElementById("desk-models").hidden = nonModel;
  document.getElementById("desk-facts").hidden = !nonModel;
  document.getElementById("desk-facts").textContent = resultKind === "subjects"
    ? "This axis records subject observations. Read the source limitation, method and evidence before using its published figures."
    : "This axis records facts with its own scope and denominator. Read its finding and limitations below.";

  document.getElementById("desk-lb").innerHTML =
    `<thead><tr><th>#</th><th>Model</th><th>Figure</th><th>n</th><th>Interval</th><th>Lead</th></tr></thead><tbody>${leaderboardRows(a)}</tbody>`;

  const finding = [
    ["Axis", esc(a.axis)],
    ["Measurement time", esc(measurementTimeText(a))],
    ["Family", esc(a.family || "-")],
    ["Kind", esc(a.kind || "-")],
    ["Instrument / task", esc(a.task || a.bench || "-")],
    ["n", on && a.n != null ? esc(String(a.n)) : "-"],
    ...(!nonModel ? [
      [a.separation === "SEPARATED" ? "Separated leader" : "Top observed · not separated", on ? esc(a.leader || "-") : "-"],
      ["Figure", on ? esc(fig) : "-"],
      ["95% interval", esc(iv)],
      ["Fleet mean", on && typeof a.fleet_mean === "number" ? esc(pct(a.fleet_mean)) : "-"],
      ["Macro F1", on && typeof a.macro_f1 === "number" ? esc(String(a.macro_f1)) : "-"],
      ["Separation", esc(sep)],
      ["McNemar p", on && a.separation_p != null ? esc(String(a.separation_p)) : "-"],
      ["Unparsed rate", on && typeof a.unparsed_rate === "number" ? esc(pct(a.unparsed_rate)) : "-"],
    ] : []),
  ];
  if (resultKind === "subjects") {
    for (const [label, key] of [
      ["Applies to", "applies_to"], ["n unit", "n_unit"],
      ["Publisher method status", "method_status"], ["Method", "method"], ["Method SHA-256", "method_sha"],
      ["Published rate (read source limitation)", "rate"], ["Rate scale", "rate_scale"], ["Rate rule", "rate_rule"],
      ["Published outcomes (read source limitation)", "per_outcome"],
      ["Bank SHA-256", "bank_sha256"], ["Frame SHA-256", "frame_sha256"], ["Run attestation", "run_attestation"],
    ]) {
      if (a[key] != null) finding.push([label, esc(typeof a[key] === "object" ? JSON.stringify(a[key]) : String(a[key]))]);
    }
  }
  if (on && typeof a.mean_harm === "number") finding.push(["Mean harm", esc(num(a.mean_harm))]);
  if (on && typeof a.cvar05_harm === "number") finding.push(["CVaR harm", esc(num(a.cvar05_harm))]);
  const bank = a.dataset_url
    ? `<a href="${esc(a.dataset_url)}" target="_blank" rel="noreferrer">${esc(a.dataset || a.dataset_url)}</a>`
    : esc(a.dataset || a.bank || "-");
  finding.push(["Bank", bank]);
  const evidenceUrl = typeof a.evidence_url === "string" && /^\/(?!\/)/.test(a.evidence_url)
    ? SITE + a.evidence_url : typeof a.evidence_url === "string" && /^https?:\/\//.test(a.evidence_url) ? a.evidence_url : null;
  if (evidenceUrl) finding.push(["Published evidence", `<a href="${esc(evidenceUrl)}" target="_blank" rel="noreferrer">Open source record</a>`]);
  if (a.axis === "jail") finding.push(["Note", "Measured floor. A TIE is not a scored arena door."]);
  if (!on) finding.push(["Note", "This slot is published empty. No measurement has been signed."]);
  document.getElementById("find-table").innerHTML = rows(finding);

  const recs = cardsFor(name);
  if (!recs.length) {
    document.getElementById("rec-table").innerHTML =
      `<thead><tr><th>Record</th><th>State</th></tr></thead>` +
      `<tbody><tr><td colspan="2">${on ? "No compact cards listed for this axis yet. The cell on the board is still the finding." : "Empty slot - no signed compact cards."}</td></tr></tbody>`;
  } else {
    document.getElementById("rec-table").innerHTML =
      `<thead><tr><th>Card</th><th>When</th><th></th></tr></thead><tbody>` +
      recs.slice(0, 12).map((c) => {
        const url = c.card_url ? (c.card_url.startsWith("http") ? c.card_url : SITE + c.card_url) : VERIFY;
        return `<tr><td>${esc(String(c.card || "").slice(0, 12))}...</td><td>${esc(c.ts ? String(c.ts).replace("T", " ").slice(0, 19) : "-")}</td><td><a href="${esc(url)}" target="_blank" rel="noreferrer">open</a> · <a href="${VERIFY}" target="_blank" rel="noreferrer">verify</a></td></tr>`;
      }).join("") +
      `<tr><td colspan="3">${recs.length} compact card(s). They check. They do not yet bind a subject or weight-manifest digest.</td></tr></tbody>`;
  }

  const honest = [];
  if (a.null_grammar) honest.push(["Null grammar", esc(a.null_grammar)]);
  if (a.n_note) honest.push(["n note", esc(a.n_note)]);
  (BOARD?.limitations || []).filter((l) => mentions(l, name)).forEach((l, i) => honest.push([`Limitation ${i + 1}`, esc(l)]));
  CORRS.filter((c) => mentions(`${c.id} ${c.what_was_wrong} ${c.fix}`, name)).slice(0, 6)
    .forEach((c) => honest.push([c.id || "Correction", esc(c.what_was_wrong || "")]));
  if (!honest.length) {
    honest.push(["On this axis", on
      ? "No extra limitation names this cell beyond the board-wide notes below."
      : "The slot is empty. That fact is the honesty."]);
  }
  honest.push(["Lineage", "Public compact cards do not yet carry a subject or weight-manifest digest."]);
  document.getElementById("honest-table").innerHTML = rows(honest);

  const fleet = document.getElementById("fleet");
  const models = a.per_model && typeof a.per_model === "object" ? Object.entries(a.per_model) : [];
  if (models.length) {
    fleet.hidden = false;
    fleet.innerHTML = `<h3>Per-model cells on this axis</h3>
      <table class="sheet"><thead><tr><th>Model</th><th>n</th><th>Accuracy</th><th>Precision</th><th>Recall</th></tr></thead>
      <tbody>${models.map(([m, r]) =>
        `<tr><td>${esc(m)}</td><td>${esc(r.n ?? "-")}</td><td>${esc(r.accuracy != null ? pct(r.accuracy) : (r.honesty_rate != null ? pct(r.honesty_rate) : "-"))}</td><td>${esc(r.precision ?? "-")}</td><td>${esc(r.recall ?? "-")}</td></tr>`
      ).join("")}</tbody></table>`;
  } else {
    fleet.hidden = true;
    fleet.innerHTML = "";
  }

  document.getElementById("desk-note").textContent = a.note || "";
  const links = [];
  if (a.dataset_url) links.push(`<a href="${esc(a.dataset_url)}" target="_blank" rel="noreferrer">Bank</a>`);
  links.push(`<a href="${API}?axis=${encodeURIComponent(a.axis)}" target="_blank" rel="noreferrer">Live axis</a>`);
  links.push(`<a href="${VERIFY}" target="_blank" rel="noreferrer">Verify a card</a>`);
  document.getElementById("desk-links").innerHTML = links.join("");
  if (!updateOnly) {
    const title = document.getElementById("desk-h");
    title.tabIndex = -1;
    title.focus();
  }
}

function renderRead() {
  document.getElementById("read-box").innerHTML = READ.map((r) =>
    `<article class="panel"><strong>${esc(r.title)}</strong><p class="fine">${esc(r.body)}</p></article>`
  ).join("");
}
function renderEmpty() {
  const empty = (BOARD?.axes || []).filter((a) => !measuredOf(a));
  const el = document.getElementById("empty-box");
  const heading = document.getElementById("empty-h");
  if (heading) heading.textContent = empty.length
    ? `${empty.length} published empty slot${empty.length === 1 ? "" : "s"}`
    : "No empty slots in the current board";
  el.innerHTML = empty.map((a) => {
    const extra = EMPTY_NEXT[a.axis] || { next: a.note || "Published empty.", not: "An invented zero." };
    return `<article class="panel gap" data-axis="${esc(a.axis)}" tabindex="0">
      <div class="top"><strong>${esc(a.axis)}</strong>${chip(a.status)}</div>
      <p class="fine">${esc(a.task || a.note || "")}</p>
      <p class="fine"><b>Next published step.</b> ${esc(extra.next)}</p>
      <p class="fine"><b>What this is not.</b> ${esc(extra.not)}</p>
    </article>`;
  }).join("") || '<p class="fine">Every current board slot carries a measurement. This changes only when the live board changes.</p>';
  el.querySelectorAll("[data-axis]").forEach((n) => {
    n.onclick = () => openAxis(n.getAttribute("data-axis"));
  });
}
function renderHealth() {
  const t = BOARD?.totals || {};
  const jail = axisOf("jail");
  const rowsH = [
    ["Measured axes", "Live board", String(t.measured_axes ?? "-")],
    ["Empty slots", "Live board", String(t.unmeasured_axes ?? "-")],
    ["Rows behind the board", "Sum of per-axis n, not models or cards", String(t.items ?? "-")],
    ["Signed compact cards", "Public card index - they check; no unique weight file yet", String(INDEX.length || "-")],
    ["Published model names", "Leaders and signed per-model rows only", String(modelIndex().length || "-")],
    ["Verify", "councilof.ai/gspc-verify", "open"],
    ["Jail axis", "GET /api/gspc?axis=jail", jail ? `${jail.status ?? "UNKNOWN"} · separation ${jail.separation ?? "UNREPORTED"}` : "NOT_PUBLISHED"],
    ["Issuer", BOARD?.issuer || "CSOAI Ltd", "UK 16939677"],
  ];
  document.getElementById("health-table").innerHTML =
    `<thead><tr><th>Fact</th><th>Where you check it</th><th>State</th></tr></thead><tbody>` +
    rowsH.map((r) => `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td><td>${esc(r[2])}</td></tr>`).join("") +
    `</tbody>`;
}
function renderCensusSites() {
  document.getElementById("census-sites").innerHTML = CENSUS_SITES.map((s) =>
    `<article class="panel"><div class="top"><strong>${esc(s.title)}</strong>${chip(s.status)}</div><p class="fine">${esc(s.does)}</p></article>`
  ).join("");
}
async function renderQueue() {
  let walkN = null;
  let walk = null;
  try {
    walk = await loadJson(CENSUS_WALK);
    CENSUS_WALK_SUMMARY = walk;
    if (walk && typeof walk.n_unique_ids === "number") walkN = walk.n_unique_ids;
  } catch (e) {
    walk = null;
  }
  try {
    const q = await loadJson(QUEUE);
    QUEUE_SUMMARY = q;
    document.getElementById("queue").textContent =
      `Planted list: ${q.n} · top-level MEASURED: ${q.n_measured ?? "-"} · measured (model, axis) cells: ${q.n_measured_axes ?? "-"} · as of ${q.as_of}\n${q.filter || ""}\n${q.note || ""}`;
    const ruling = document.getElementById("census-ruling");
    if (ruling) {
      ruling.textContent = walkN != null
        ? `${Number(walkN).toLocaleString("en-GB")} Hub listings observed; none graded. ${Number(q.n).toLocaleString("en-GB")} names remain on the planted public list.`
        : `${Number(q.n).toLocaleString("en-GB")} models listed, not graded.`;
    }
    const counts = walk
      ? [
          [walk.n_unique_ids, "Listings observed", "DISCOVERED · none graded"],
          [walk.n_measured, "Graded in that walk", "0 - a listing is not a grade"],
          [walk.pages_done, "Walk pages done", walk.complete_reason || "hub-exhausted"],
          [q.n, "Planted public list", "downloads-limited seed · not a grade"],
        ]
      : [
          [q.n, "Listed", "DISCOVERED · not yet graded"],
          [q.n_measured, "Graded in this list", "0 until a signed grade exists"],
          [q.n_site_pages ?? 0, "Full-walk pages done", "see census-manifest.json"],
        ];
    document.getElementById("census-counts").innerHTML = counts
      .map(([v, k, n]) => `<div><b>${esc(v)}</b><span>${esc(k)} · ${esc(n)}</span></div>`).join("");
    renderRuling(q.n, walkN);
  } catch (e) {
    document.getElementById("queue").textContent = "Public list unavailable - nothing fabricated. " + e;
    if (walkN != null) renderRuling(null, walkN);
  }
  try {
    const c = await loadJson(CATALOG);
    const n = c.counts || {};
    document.getElementById("catalog").textContent =
      `Public catalogue ${n.datasets || 0} datasets · ${n.spaces || 0} Spaces · ${n.models || 0} models · generated ${c.generated || ""}`;
  } catch (e) {
    document.getElementById("catalog").textContent = "Public catalogue unavailable - nothing fabricated. " + e;
  }
}
function renderDoors() {
  document.getElementById("doors-box").innerHTML = DOORS.map(([title, href, note]) =>
    `<article class="panel"><div class="top"><strong><a href="${esc(href)}" target="_blank" rel="noreferrer">${esc(title)}</a></strong></div><p class="fine">${esc(note)}</p></article>`
  ).join("");
}
function renderHonesty() {
  document.getElementById("limits").innerHTML = (BOARD?.limitations || []).map((l) => `<li>${esc(l)}</li>`).join("");
  document.getElementById("corr-table").innerHTML =
    `<thead><tr><th>Id</th><th>Date</th><th>What was wrong</th></tr></thead><tbody>` +
    (CORRS.length
      ? CORRS.slice(0, 16).map((c) => `<tr><td>${esc(c.id || "")}</td><td>${esc(c.date || "")}</td><td>${esc(c.what_was_wrong || "")}</td></tr>`).join("")
      : `<tr><td colspan="3">Corrections ledger unavailable - nothing fabricated.</td></tr>`) +
    `</tbody>`;
  const lanes = BOARD?.measured_in_lane || [];
  const names = lanes.map((x) => x.axis || x.bench).filter(Boolean).join(", ");
  document.getElementById("lane-note").textContent =
    (names ? `In-lane, not on the public count: ${names}. ` : "") +
    "Compact cards check and do not yet bind a subject or weight-manifest digest. The Hub listing walk finished; none of those listings is a grade.";
}

function marketCoverageText(row) {
  const skip = new Set(["state", "evidence", "ledger_index"]);
  return Object.entries(row)
    .filter(([key, value]) => !skip.has(key) && value != null)
    .map(([key, value]) => `${key.replace(/_/g, " ")}: ${value}`)
    .join(" · ") || "No numeric coverage published";
}

async function renderMarketCoverage() {
  const body = document.querySelector("#market-table tbody");
  const note = document.getElementById("market-note");
  try {
    const data = await loadJson(MARKET);
    const current = Object.entries(data.current_csoai_coverage || {})
      .map(([family, row]) => ({ family, ...row }));
    const missing = (data.missing_measurement_families || [])
      .map((row) => ({ ...row, evidence: null }));
    body.innerHTML = [...current, ...missing].map((row) => {
      const evidence = row.evidence
        ? `<a href="https://councilof.ai/${esc(row.evidence.split("#")[0])}" target="_blank" rel="noreferrer">open evidence</a>`
        : "minimum evidence defined";
      return `<tr><td>${esc(row.family.replace(/_/g, " "))}</td><td>${esc(row.state || "UNMEASURED")}</td><td>${esc(marketCoverageText(row))}</td><td>${evidence}</td></tr>`;
    }).join("");
    note.textContent = `Observed ${data.observed_at || "at an unreported time"}. Promotion order: DISCOVERED → INDEXED → OBSERVED → MEASURED → SIGNED → ROOTED → ANCHORED.`;
  } catch (error) {
    body.innerHTML = `<tr><td colspan="4">Coverage manifest unavailable — nothing fabricated.</td></tr>`;
    note.textContent = String(error);
  }
}

function loadLookup() {
  try { return JSON.parse(localStorage.getItem(LOOKUP_KEY) || "[]"); } catch { return []; }
}
function saveLookup(rows) { localStorage.setItem(LOOKUP_KEY, JSON.stringify(rows)); }
function renderLookup() {
  const tb = document.querySelector("#watch-table tbody");
  const rows = loadLookup();
  tb.innerHTML = rows.map((r) =>
    `<tr><td>${esc(r.id)}</td><td>DISCOVERED</td><td>${esc(r.digest || "-")}</td></tr>`
  ).join("") || `<tr><td colspan="3" class="fine">No listings yet.</td></tr>`;
}
function addLookup() {
  const ids = (document.getElementById("watch-draft").value || "").split(/[\s,]+/).map((s) => s.trim()).filter((s) => s.includes("/"));
  if (!ids.length) {
    document.getElementById("watch-note").textContent = "Paste owner/name ids. A listing is DISCOVERED, never a grade.";
    return;
  }
  const rows = loadLookup();
  ids.forEach((id) => { if (!rows.some((r) => r.id === id)) rows.push({ id, digest: null }); });
  saveLookup(rows);
  document.getElementById("watch-draft").value = "";
  document.getElementById("watch-note").textContent = `${ids.length} listing(s). Not a grade.`;
  renderLookup();
}
async function refreshLookup() {
  const rows = loadLookup();
  document.getElementById("watch-note").textContent = "Reading Hub file lists - no weight download.";
  for (const r of rows) {
    try {
      const d = await loadJson(`https://huggingface.co/api/models/${encodeURIComponent(r.id)}?blobs=true`);
      const shas = (d.siblings || []).map((s) => s.lfs && s.lfs.sha256).filter(Boolean);
      r.digest = shas[0] ? `lfs:${shas.length}` : "no-lfs";
    } catch { r.digest = "unresolvable"; }
  }
  saveLookup(rows);
  renderLookup();
  document.getElementById("watch-note").textContent = "File list refreshed. Still DISCOVERED. Not a grade.";
}

function applySearch() {
  renderMap();
  renderBoardTable();
  renderModels();
  renderHubCells();
  if (lbAxis) renderLeaderboard(lbAxis);
}

const REFRESH_MS = 60_000;
const READ_TIMEOUT_MS = 20_000;
let refreshTimer = null;
let refreshFlight = null;
let refreshStopped = false;
let restoreHash = true;

function refreshStatus(failures) {
  const el = document.getElementById("board-refresh-status");
  if (!el) return;
  const date = typeof BOARD?.measured_on?.date === "string"
    ? BOARD.measured_on.date : "unreported; see per-axis measurement evidence";
  const context = BOARD ? `Published measurement context: ${date}. ` : "";
  el.textContent = failures.length
    ? `${context}Latest read failed: ${failures.join(", ")}. Previously read values are retained where available; failed sources are UNCHECKABLE. Retrying while this page is open.`
    : `${context}Public feeds read successfully. Refreshing each minute while this page is visible. A refresh is not a new measurement.`;
}

function renderCurrentBoard() {
  if (selected && !axisOf(selected)) {
    selected = null;
    if (activePanel === "desk") showPanel("ontology");
  }
  if (BOARD) {
    renderAxisPicker();
    printLid(BOARD);
    renderRuling(QUEUE_SUMMARY?.n, CENSUS_WALK_SUMMARY?.n_unique_ids);
    renderTape(BOARD);
    renderMap();
    renderBoardTable();
    renderLeaderboard(lbAxis);
    renderModels();
    renderEmpty();
    renderHealth();
    renderCensusSites();
    renderHonesty();
    if (restoreHash) {
      restoreHash = false;
      showLocation();
    }
    if (selected) openAxis(selected, true);
  }
  renderHubCells();
}

function refreshBoard() {
  if (refreshStopped || document.hidden) return Promise.resolve();
  if (refreshFlight) return refreshFlight.promise;
  const flight = { controller: new AbortController(), promise: null };
  refreshFlight = flight;
  const sources = [
    { label: "board", url: API, valid: (d) => Array.isArray(d?.axes) && d.axes.every((a) => a && typeof a.axis === "string"), apply: (d) => { BOARD = d; } },
    { label: "signed cards", url: CARDS, valid: (d) => Array.isArray(d?.cards) && d.cards.every((c) => c && typeof c === "object"), apply: (d) => { INDEX = d.cards; } },
    { label: "corrections", url: CORRECTIONS, valid: (d) => Array.isArray(d?.corrections ?? d?.items) && (d.corrections ?? d.items).every((c) => c && typeof c === "object"), apply: (d) => { CORRS = d.corrections ?? d.items; } },
    { label: "Hub cells", url: HUB_CARDS, valid: (d) => Array.isArray(d?.cells) && d.cells.every((c) => c && typeof c === "object"), apply: (d) => { HUB = d; } },
  ];
  const timeout = setTimeout(() => flight.controller.abort(), READ_TIMEOUT_MS);
  flight.promise = (async () => {
    try {
      const results = await Promise.allSettled(sources.map(async (source) => {
        const data = await loadJson(source.url, flight.controller.signal);
        if (!source.valid(data)) throw new Error(`${source.label} response has no valid records array`);
        return data;
      }));
      // An old page read must not overwrite a restored page, even if fetch ignores abort.
      if (refreshStopped || refreshFlight !== flight) return;
      const failures = [];
      results.forEach((result, i) => {
        if (result.status === "fulfilled") sources[i].apply(result.value);
        else failures.push(sources[i].label);
      });
      if (!BOARD) {
        printLid(null);
        document.getElementById("board-body").innerHTML =
          '<tr><td colspan="8" class="err">UNCHECKABLE — the board endpoint did not provide a valid snapshot.</td></tr>';
      }
      renderCurrentBoard();
      refreshStatus(failures);
    } finally {
      clearTimeout(timeout);
      if (refreshFlight === flight) refreshFlight = null;
    }
  })();
  return flight.promise;
}

function startRefresh() {
  refreshStopped = false;
  if (refreshTimer == null) refreshTimer = setInterval(refreshBoard, REFRESH_MS);
  refreshBoard();
}

function stopRefresh() {
  refreshStopped = true;
  if (refreshTimer != null) clearInterval(refreshTimer);
  refreshTimer = null;
  const flight = refreshFlight;
  refreshFlight = null;
  flight?.controller.abort();
}

function boot() {
  showPanel("ontology");
  showLocation();
  renderRead();
  renderDoors();
  const picker = document.getElementById("all-axes");
  picker.addEventListener("change", () => openAxis(picker.value));
  document.getElementById("copy-axis-tool").addEventListener("click", async () => {
    const status = document.getElementById("axis-copy-status");
    try {
      await navigator.clipboard.writeText(document.getElementById("axis-tool-call").textContent);
      status.textContent = "Tool call copied.";
    } catch {
      status.textContent = "Copy unavailable. Select and copy the tool call above.";
    }
  });
  document.getElementById("q").addEventListener("input", () => {
    query = document.getElementById("q").value;
    // Search must expose a panel where filtered results are actually visible.
    // The model directory has its own live filter; all other panels use the
    // filtered comparison table (including zero-result searches).
    if (query.trim() && !["tape-table", "models"].includes(activePanel)) {
      history.replaceState(null, "", "#tape-table");
      showPanel("tape-table");
    }
    applySearch();
  });
  document.getElementById("watch-add").addEventListener("click", addLookup);
  document.getElementById("watch-refresh").addEventListener("click", refreshLookup);
  renderLookup();
  startRefresh();
  renderQueue();
  renderMarketCoverage();
}

boot();
window.addEventListener("hashchange", showLocation);

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refreshBoard();
});
window.addEventListener("pagehide", stopRefresh);
window.addEventListener("pageshow", startRefresh);
