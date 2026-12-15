const $ = id => document.getElementById(id);
let current = null, generation = 0, compareFiles = [null, null], busy = false;
let findingSource = null, findingReport = null, findingGeneration = 0, findingBusy = false;
const MAX = 2 * 1024 * 1024;

async function api(path, value) {
  const response = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify(value), signal:AbortSignal.timeout(15000)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "The local service refused this input.");
  return result;
}
function notice(id, text, error = false) {
  $(id).textContent = text; $(id).classList.toggle("error", error);
}
function reset() {
  invalidateFinding("Experiment context changed. Rehearse again before using a finding report.");
  generation++; current = null; $("download").disabled = true; $("tick").disabled = true;
  $("events").disabled=true;
  $("rows").replaceChildren(); $("counts").replaceChildren(); $("messages").replaceChildren();
  $("frame").textContent = "No result yet."; $("trace").textContent = "No trace.";
  $("sample").textContent = "The globe will show up to 120 synthetic records.";
  $("node").replaceChildren();$("node").disabled=true;
  $("node-detail").textContent="Choose a sampled record after running.";
  $("lesson").textContent = "Run the two interventions, then compare the exported bundles.";
  for (const id of ["reopen", "first", "second"]) $(id).value = "";
  compareFiles = [null, null]; $("compare").disabled = true;
  clearComparison();notice("export-result","Canonical export remains local and unsigned.");
  notice("verify-result", "No saved bundle checked.");
  notice("compare-result", "Use the same seed and population for both interventions.");
  notice("status", "Ready. Select an intervention and run."); draw(null, 0);
}
function draw(core, tick) {
  const canvas = $("globe"), ctx = canvas.getContext("2d"), x = 320, y = 216, r = 190;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#e3eee7"; ctx.beginPath(); ctx.arc(x,y,r,0,Math.PI*2); ctx.fill();
  ctx.strokeStyle = "#afc8b7"; ctx.lineWidth = 1;
  for (let n = -2; n <= 2; n++) {
    ctx.beginPath(); ctx.ellipse(x,y,r*Math.cos(n*.34),r*Math.abs(Math.sin(n*.34))+.5,0,0,Math.PI*2);ctx.stroke();
    ctx.beginPath(); ctx.ellipse(x,y,r*Math.abs(Math.sin(n*.34))+.5,r,0,0,Math.PI*2);ctx.stroke();
  }
  if (!core) return;
  const colors = ["#c68038", "#227868", "#416c9a"];
  for (const node of core.sampled_nodes) {
    // Orthographic globe projection follows the existing Council WorldGlobe convention.
    const lat=node.lat*Math.PI/180, lon=(node.lng+Number($("rotation").value))*Math.PI/180;
    if (Math.cos(lat)*Math.cos(lon)<0) continue;
    const px=x+r*Math.cos(lat)*Math.sin(lon), py=y-r*Math.sin(lat);
    ctx.fillStyle=colors[node.profile];ctx.beginPath();ctx.arc(px,py,4,0,Math.PI*2);ctx.fill();
  }
}
function render(bundle, messages = []) {
  current = bundle; const core = bundle.core;
  for(const [name,value] of Object.entries(core.config)){
    const input=$("scenario").elements.namedItem(name);if(input)input.value=String(value);
  }
  $("download").disabled = false; $("tick").disabled = false;$("events").disabled=false;
  $("tick").max = core.frames.length - 1; $("tick").value = core.frames.length - 1;
  $("sample").textContent = `Sample: ${core.sampled_nodes.length} of ${core.config.population} synthetic records; the current hemisphere is visible. Colours show fixture preferences; positions are illustrative.`;
  $("node").replaceChildren(...core.sampled_nodes.map((node,index)=>{
    const option=document.createElement("option");option.value=index;option.textContent=node.id;return option;
  }));$("node").disabled=false;
  $("counts").replaceChildren(...Object.entries(core.counters).map(([key,value])=>{
    const el=document.createElement("span");el.textContent=`${key.replaceAll("_"," ")}: ${value}`;return el;
  }));
  $("messages").replaceChildren(...messages.map(message=>{
    const box=document.createElement("div");box.className="message";
    const who=document.createElement("strong");who.textContent=message.from;
    const text=document.createElement("p");text.textContent=message.text;box.append(who,text);return box;
  }));
  if (!messages.length) notice("messages", "Reopened evidence. Live message delivery was not re-created.");
  $("lesson").textContent=core.lesson;
  $("trace").textContent=JSON.stringify(core.trace,null,2);
  $("rows").replaceChildren(...core.frames.map(frame=>{
    const tr=document.createElement("tr");
    for(const value of [frame.tick,...frame.counts,frame.undecided,frame.permit,frame.revoked_A_selected,frame.new_revoked_A_selections]){
      const td=document.createElement("td");td.textContent=value;tr.append(td);
    } return tr;
  })); frame();
}
function frame() {
  if (!current) return;
  const core=current.core, f=core.frames[Number($("tick").value)];
  $("frame").textContent=`Tick ${f.tick}: supplier A evidence is ${f.evidence_A}; update permit ${f.permit}. Retained revoked-A selections: ${f.revoked_A_selected}; new revoked-A selections: ${f.new_revoked_A_selections}.`;
  const index=Number($("node").value),node=core.sampled_nodes[index];
  if(node){const choice=f.sample_choices[index];$("node-detail").textContent=`${node.id}: fixture preference ${node.profile+1}; selection ${choice<0?"undecided":core.suppliers[choice].label} at tick ${f.tick}.`;}
  draw(core,f.tick);
}
async function readFile(file) {
  if (!file || file.size > MAX) throw new Error("Choose a JSON bundle smaller than 2 MiB.");
  // Send original text through the strict server decoder, preserving duplicate-key refusal.
  const raw=await file.text();
  const response=await fetch("/api/verify",{method:"POST",headers:{"Content-Type":"application/json"},
    body:raw,signal:AbortSignal.timeout(15000)});
  const verdict=await response.json();
  if(!response.ok) throw new Error(verdict.error || "The bundle could not be replayed.");
  return JSON.parse(raw);
}
$("scenario").addEventListener("submit",async event=>{
  event.preventDefault();if(busy)return;reset();const own=++generation;busy=true;$("run").disabled=true;
  notice("status","Running the local fixture…");
  const values=new FormData(event.currentTarget);
  try{
    const result=await api("/api/run",{population:Number(values.get("population")),
      seed:Number(values.get("seed")),intervention:values.get("intervention"),
      rounds:Number(values.get("rounds")),revocation_tick:Number(values.get("revocation_tick")),
      permit_expires_tick:Number(values.get("permit_expires_tick"))});
    if(own!==generation)return;
    render(result.bundle,result.messages);notice("status",`Rehearsal recorded locally in ${result.elapsed_ms} ms. Model calls: 0.`);
  }catch(error){if(own===generation)notice("status",error.message,true);}
  finally{busy=false;$("run").disabled=false;}
});
$("scenario").addEventListener("input",reset);
$("clear").addEventListener("click",reset);$("tick").addEventListener("input",frame);
$("rotation").addEventListener("input",frame);$("node").addEventListener("change",frame);
function save(text,name,type){
  const url=URL.createObjectURL(new Blob([text],{type}));
  const a=document.createElement("a");a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$("download").addEventListener("click",()=>{
  if(current)save(JSON.stringify(current,null,2),"council-rehearsal-bundle.json","application/json");
});
$("events").addEventListener("click",async()=>{
  if(!current)return;const own=generation,bundle=current;$("events").disabled=true;
  notice("export-result","Replaying the bundle before canonical export…");
  try{const result=await api("/api/events",bundle);if(own!==generation||current!==bundle)return;
    save(result.jsonl,"council-rehearsal-events.jsonl","application/x-ndjson");
    notice("export-result",`${result.event_count} canonical event exported locally. Unsigned and UNMEASURED; keep the original bundle for replay.`);
  }catch(error){if(own===generation)notice("export-result",error.message,true);}
  finally{if(own===generation&&current)$("events").disabled=false;}
});
$("reopen").addEventListener("change",async event=>{
  const file=event.target.files[0];reset();const own=++generation;
  notice("verify-result","Checking original saved bytes against deterministic replay…");
  try{const bundle=await readFile(file);if(own!==generation)return;
    render(bundle);notice("verify-result","Replay match. Unsigned fixture; human authority and external effect remain unverified.");
  }catch(error){if(own===generation)notice("verify-result",error.message,true);}
});
for(const [index,id] of ["first","second"].entries())$(id).addEventListener("change",event=>{
  compareFiles[index]=event.target.files[0]||null;
  clearComparison();
  notice("compare-result","Comparison inputs changed. No previous verdict applies.");
  $("compare").disabled=!compareFiles.every(Boolean);generation++;
});
function clearComparison(){
  $("comparison-rows").replaceChildren();$("comparison-table").hidden=true;
}
function showComparison(result){
  const explanations={
    IDENTICAL_INTERVENTIONS:"The interventions are identical; this does not isolate an intervention effect.",
    NO_REVOCATION_WINDOW:"No revoked-evidence window was tested.",
    NO_DECISIONS_AFTER_REVOCATION:"No new decisions were permitted after revocation. Zero new exposures does not show that the intervention worked.",
    NO_DIFFERENCE_OBSERVED:"No difference was observed in permitted synthetic updates.",
    SYNTHETIC_DIFFERENCE_OBSERVED:"A difference was observed under these declared synthetic rules."
  };
  notice("compare-result",`Comparable fixtures. Change in new revoked-A selection updates: ${result.new_revoked_A_selection_delta}. ${explanations[result.assessment]} Counts are record-ticks, not unique people or real actions.`);
  $("comparison-rows").replaceChildren(...result.timeline.map(row=>{
    const tr=document.createElement("tr");for(const value of [row.tick,row.permit,row.first_new_revoked_A,row.second_new_revoked_A,row.delta]){
      const td=document.createElement("td");td.textContent=value;tr.append(td);
    }return tr;
  }));$("comparison-table").hidden=false;
}
$("compare").addEventListener("click",async()=>{
  const own=++generation;clearComparison();notice("compare-result","Replaying both original bundles…");
  try{
    const first=await readFile(compareFiles[0]),second=await readFile(compareFiles[1]);
    if(own!==generation)return;const result=await api("/api/compare",[first,second]);
    if(own!==generation)return;
    showComparison(result);
  }catch(error){if(own===generation)notice("compare-result",error.message,true);}
});
function findingButtons() {
  $("finding-run").disabled = findingBusy || !findingSource || !$("finding-recipe").value;
  $("finding-save").disabled = !findingReport;
  $("finding-events").disabled = !findingReport;
}
function invalidateFinding(message) {
  findingGeneration++; findingReport = null;
  $("finding-result").hidden = true;
  for (const id of ["finding-counts", "finding-binding", "finding-perspectives", "finding-follow-up"])
    $(id).replaceChildren();
  for (const id of ["finding-assessment", "finding-mapping", "finding-limits"]) $(id).textContent = "";
  $("finding-reopen").value = "";
  notice("finding-status", message);
  notice("finding-export-status", "Exports are local, unsigned and unscored. They grant no authority or data reuse rights.");
  findingButtons();
}
async function rawApi(path, raw) {
  const response = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
    body:raw, signal:AbortSignal.timeout(15000)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "The local service refused this file.");
  return result;
}
function sourceNotice(prefix = "Source bytes checked") {
  notice("finding-source-status", `${prefix}: ${findingSource.byte_count} bytes; event ${findingSource.event_id}. Source truth and signature remain unverified.`);
}
function findingText(tag, text) {
  const element = document.createElement(tag); element.textContent = text; return element;
}
function renderFinding(report) {
  findingReport = report; findingSource = report.source;
  $("finding-recipe").value = report.recipe;
  render(report.evidence_aware);
  notice("messages", "The evidence-aware branch of the matched report is shown. No agent messages were created for this pair.");
  notice("status", "Evidence-aware branch of the matched synthetic report. Model calls: 0.");
  const c = report.comparison;
  const interpretations = {
    NO_REVOCATION_WINDOW: "No revoked-evidence window was tested. This does not establish intervention effectiveness.",
    NO_DECISIONS_AFTER_REVOCATION: "No new decisions were permitted after revocation. Zero new exposures does not show that the intervention worked.",
    NO_DIFFERENCE_OBSERVED: "No difference was observed in permitted synthetic updates.",
    SYNTHETIC_DIFFERENCE_OBSERVED: "A difference was observed under the declared fixture rules. Real effectiveness remains unmeasured."
  };
  $("finding-assessment").textContent = `${c.assessment.replaceAll("_", " ")}. Change in new revoked-A selections: ${c.new_revoked_A_selection_delta}. ${interpretations[c.assessment]}`;
  const labels = {permitted_ticks:"Permitted ticks", denied_ticks:"Denied ticks",
    selection_updates_after_revocation:"Selection updates after revocation", new_revoked_A_selections:"New revoked-A selections",
    final_retained_revoked_A:"Final retained revoked-A selections"};
  $("finding-counts").replaceChildren(...Object.entries(labels).map(([key, label]) => {
    const row = document.createElement("tr");
    row.append(findingText("th", label), findingText("td", c.first_summary[key]), findingText("td", c.second_summary[key]));
    row.firstChild.scope = "row"; return row;
  }));
  $("finding-mapping").textContent = `${report.decision_mapping.fixture_decision} ${report.decision_mapping.source_role} Real affected decisions: NOT ESTABLISHED.`;
  const fields = {"Source claim (unverified)":report.source.claim, "Source event ID":report.source.event_id,
    "Exact file SHA-256":report.source.sha256, "Source bytes":report.source.byte_count,
    "Report ID":report.report_id, "Paired controls":JSON.stringify(report.parameters),
    "Source observation time":"Retained only if present in the original source; no new real observation time is inferred."};
  $("finding-binding").replaceChildren(...Object.entries(fields).flatMap(([key, value]) =>
    [findingText("dt", key), findingText("dd", value)]));
  const titles = {sme:"For the SME owner", reviewer:"For the reviewer", ai_provider:"For the AI provider"};
  $("finding-perspectives").replaceChildren(...Object.entries(report.perspectives).map(([key, view]) => {
    const section = document.createElement("section");
    section.append(findingText("h3", titles[key]), findingText("p", view.result), findingText("p", view.next));
    return section;
  }));
  $("finding-follow-up").replaceChildren(...report.follow_up.requirements.map(text => findingText("li", text)));
  $("finding-limits").textContent = JSON.stringify({scope:report.scope, source_fields:report.source.available_fields,
    source_limits:report.source.limits, report_limits:report.limits}, null, 2);
  $("finding-result").hidden = false; sourceNotice(); findingButtons();
}
$("finding-source").addEventListener("change", async event => {
  const file = event.target.files[0]; reset(); findingSource = null;
  invalidateFinding("Checking the selected original file bytes…");
  notice("finding-source-status", "Checking one source. No previous source applies.");
  const own = findingGeneration;
  try {
    if (!file || file.size < 1 || file.size > 64 * 1024) throw new Error("Choose one evidence-event JSON file between 1 byte and 64 KiB.");
    const raw = new Uint8Array(await file.arrayBuffer());
    if (own !== findingGeneration) return;
    const source = await rawApi("/api/finding-source", raw);
    if (own !== findingGeneration) return;
    findingSource = source; sourceNotice(); findingButtons();
    notice("finding-status", "Source identity checked. Choose the recipe explicitly, then run a matched rehearsal.");
  } catch (error) { if (own === findingGeneration) {
    findingSource = null; invalidateFinding(error.message); notice("finding-source-status", error.message, true);
    notice("finding-status", "No valid source or report is loaded.", true);
  }}
});
$("finding-recipe").addEventListener("change", () => {
  reset(); invalidateFinding("Recipe changed. Run a matched rehearsal for this selection.");
});
$("finding-run").addEventListener("click", async () => {
  if (findingBusy || !findingSource || !$("finding-recipe").value || !$("scenario").reportValidity()) return;
  reset(); const own = ++findingGeneration, source = findingSource;
  findingBusy = true; findingButtons(); notice("finding-status", "Replaying a matched baseline and evidence-aware pair…");
  const values = new FormData($("scenario")), parameters = {};
  for (const name of ["seed", "population", "rounds", "revocation_tick", "permit_expires_tick"])
    parameters[name] = Number(values.get(name));
  try {
    const report = await api("/api/rehearse-finding", {source_base64:source.content_base64,
      recipe:$("finding-recipe").value, parameters});
    if (own !== findingGeneration) return;
    renderFinding(report); notice("finding-status", "Matched report ready. Both synthetic runs replayed; source truth, authority and reuse rights remain unestablished.");
  } catch (error) { if (own === findingGeneration) { reset(); notice("finding-status", error.message, true); } }
  finally { findingBusy = false; findingButtons(); }
});
$("finding-save").addEventListener("click", () => {
  if (findingReport) save(JSON.stringify(findingReport, null, 2), "council-finding-rehearsal-report.json", "application/json");
});
$("finding-reopen").addEventListener("change", async event => {
  const file = event.target.files[0]; reset(); findingSource = null;
  $("finding-source").value = ""; $("finding-recipe").value = "";
  invalidateFinding("Checking the retained source and replaying both runs…");
  notice("finding-source-status", "No source accepted until the report verifies.");
  const own = findingGeneration;
  try {
    if (!file || file.size < 1 || file.size > MAX) throw new Error("Choose a finding report no larger than 2 MiB.");
    const raw = await file.text(); if (own !== findingGeneration) return;
    await rawApi("/api/report-verify", raw); if (own !== findingGeneration) return;
    renderFinding(JSON.parse(raw)); sourceNotice("Source restored from verified report");
    notice("finding-status", "Report replay match. Exact source bytes restored; source truth, signatures, authority and reuse rights remain unverified.");
  } catch (error) { if (own === findingGeneration) {
    findingSource = null; invalidateFinding(error.message); notice("finding-status", error.message, true);
  }}
});
$("finding-events").addEventListener("click", async () => {
  if (!findingReport) return;
  const own = findingGeneration, report = findingReport; $("finding-events").disabled = true;
  notice("finding-export-status", "Replaying the report before canonical export…");
  try {
    const result = await api("/api/report-events", report);
    if (own !== findingGeneration || findingReport !== report) return;
    save(result.jsonl, "council-finding-report-event.jsonl", "application/x-ndjson");
    notice("finding-export-status", "1 canonical report event exported. Unsigned and UNMEASURED; keep the full report for source bytes and replay.");
  } catch (error) { if (own === findingGeneration) {
    reset(); notice("finding-status", error.message, true);
  }} finally { if (own === findingGeneration && findingReport) $("finding-events").disabled = false; }
});
$("finding-clear").addEventListener("click", () => {
  reset(); findingSource = null; $("finding-source").value = ""; $("finding-recipe").value = "";
  invalidateFinding("Load a source, choose the recipe, then rehearse.");
  notice("finding-source-status", "No source selected. Truth and signatures are not verified here.");
});
reset();
notice("finding-status", "Load a source, choose the recipe, then rehearse.");
