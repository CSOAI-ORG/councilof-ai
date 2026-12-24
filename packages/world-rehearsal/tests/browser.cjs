// Local browser acceptance; no public endpoints or model calls.
const { chromium } = require("playwright");
const { spawn, spawnSync } = require("node:child_process");
const { once } = require("node:events");
const { readFile, mkdtemp, writeFile, rm } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join, resolve } = require("node:path");
const assert = require("node:assert/strict");

(async()=>{
  const root=resolve(__dirname,".."), temp=await mkdtemp(join(tmpdir(),"rehearsal-browser-"));
  const server=spawn("python3",["-B",join(root,"main.py"),"serve","--port","0"],
                     {cwd:root,stdio:["ignore","pipe","pipe"]});
  let browser;
  try {
    const origin=await new Promise((done,fail)=>{
      const timer=setTimeout(()=>fail(new Error("Local server startup timed out")),10000);
      server.stdout.on("data",chunk=>{const m=chunk.toString().match(/http:\/\/127\.0\.0\.1:\d+/);
        if(m){clearTimeout(timer);done(m[0]);}});
      server.on("exit",code=>{clearTimeout(timer);fail(new Error("Local server exited: "+code));});
    });
    browser=await chromium.launch({headless:true,
      ...(process.env.REHEARSAL_CHROMIUM_PATH?{executablePath:process.env.REHEARSAL_CHROMIUM_PATH}:{})});
    const context=await browser.newContext({acceptDownloads:true});
    const page=await context.newPage(), errors=[];
    page.on("pageerror",error=>errors.push(error.message));
    await page.route("**/*",route=>{
      const url=route.request().url();
      return url.startsWith(origin+"/")||url.startsWith("blob:")?route.continue():route.abort();
    });
    const check=async(condition,message)=>{assert.ok(await condition(),message);};
    await page.goto(origin);
    await page.getByRole("heading",{name:"Rehearse the decision."}).waitFor();
    const save=async(name,button="Save evidence bundle")=>{
      const [download]=await Promise.all([page.waitForEvent("download",{timeout:5000}),
                                        page.getByRole("button",{name:button}).click()]);
      const path=join(temp,name);await download.saveAs(path);return path;
    };
    const run=async(mode)=>{
      await page.locator('[name="intervention"]').selectOption(mode);
      await page.getByRole("button",{name:"Run rehearsal"}).click();
      await page.getByText(/Rehearsal recorded locally/).waitFor();
      await check(()=>page.locator("#rows tr").count().then(n=>n===10),"10 frame rows");
      await check(()=>page.locator("#messages .message").count().then(n=>n===3),"three real SwarmChat records");
      return save(mode+".json");
    };
    const baseline=await run("baseline"), aware=await run("evidence-aware");
    const eventFile=await save("events.jsonl","Export canonical events");
    const event=JSON.parse(await readFile(eventFile,"utf8"));
    assert.equal(event.schema,"csoai.evidence-event/0.1");assert.equal(event.state,"UNMEASURED");
    assert.equal(event.value,null);assert.equal(event.signature,null);
    await page.locator("#tick").focus();await page.keyboard.press("Home");
    assert.match(await page.locator("#frame").textContent(),/Tick 0:/);
    await page.keyboard.press("ArrowRight");assert.match(await page.locator("#frame").textContent(),/Tick 1:/);
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,
      JSON.stringify(await page.evaluate(()=>[...document.querySelectorAll("body *")]
        .filter(el=>!el.closest(".table-wrap")&&(el.getBoundingClientRect().right>innerWidth+1||el.scrollWidth>el.clientWidth+1))
        .slice(0,8).map(el=>({tag:el.tagName,id:el.id,class:el.className,client:el.clientWidth,scroll:el.scrollWidth})))));
    assert.equal(await page.locator("#rows tr").count(),10);
    await page.locator("#aggregate-table").focus();
    assert.equal(await page.locator("#aggregate-table").evaluate(el=>el===document.activeElement),true);
    await page.setViewportSize({width:1280,height:900});
    const original=JSON.parse(await readFile(aware,"utf8"));
    assert.equal(original.core.counters.population_records,1000);
    assert.equal(original.core.counters.model_calls,0);
    await page.getByRole("button",{name:"Clear this view"}).click();
    await page.locator('[name="seed"]').fill("99");
    await page.locator("#reopen").setInputFiles(aware);
    await page.getByText(/Replay match. Unsigned fixture/).waitFor();
    assert.equal(await page.locator('[name="seed"]').inputValue(),"42");
    await check(()=>page.locator("#rows tr").count().then(n=>n===10),"actual downloaded file reopened");
    await page.locator("#first").setInputFiles(baseline);
    await page.locator("#second").setInputFiles(aware);
    await page.getByRole("button",{name:"Compare interventions"}).click();
    await page.getByText(/Comparable fixtures. Change/).waitFor();
    assert.equal(await page.locator("#comparison-rows tr").count(),10);
    await page.locator("#second").setInputFiles(baseline);
    await page.getByText("Comparison inputs changed. No previous verdict applies.").waitFor();
    assert.equal(await page.locator("#comparison-table").isVisible(),false);
    const changed=structuredClone(original);changed.core.frames[9].counts[0]=999;
    const bad=join(temp,"tampered.json");await writeFile(bad,JSON.stringify(changed));
    await page.locator("#reopen").setInputFiles(bad);
    await page.getByText(/Bundle does not match deterministic replay/).waitFor();
    assert.equal(await page.locator("#rows tr").count(),0);
    assert.equal(await page.locator("#download").isDisabled(),true);
    await page.locator("#reopen").setInputFiles(aware);
    await page.getByText(/Replay match. Unsigned fixture/).waitFor();
    await page.locator('[name="seed"]').fill("43");
    assert.equal(await page.locator("#download").isDisabled(),true);
    assert.equal(await page.locator("#rows tr").count(),0);
    await page.getByText("Timing and simulation permit",{exact:true}).click();
    await page.getByLabel("Permit expiry tick").fill("0");await run("evidence-aware");
    assert.match(await page.locator("#lesson").textContent(),/No selection update was permitted/);
    await page.getByLabel("Permit expiry tick").fill("50");
    await page.getByLabel("Evidence revocation tick").fill("10");await run("evidence-aware");
    assert.match(await page.locator("#lesson").textContent(),/was not tested/);
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.setViewportSize({width:1280,height:900});
    await page.locator('[name="population"]').fill("6");await page.locator('[name="seed"]').fill("42");
    await page.getByLabel("Evidence revocation tick").fill("3");
    await page.locator("#finding-source").setInputFiles(eventFile);
    await page.locator("#finding-source-status").filter({hasText:"Source bytes checked"}).waitFor();
    assert.equal(await page.locator("#finding-run").isDisabled(),true,"Recipe choice is explicit");
    await page.locator("#finding-recipe").selectOption("evidence-revocation-at-decision");
    await page.getByRole("button",{name:"Run matched rehearsal",exact:true}).click();
    await page.getByText(/Matched report ready/).waitFor();
    assert.match(await page.locator("#finding-assessment").textContent(),/Change in new revoked-A selections: -21/);
    assert.equal(await page.locator("#finding-perspectives section").count(),3);
    const findingFile=await save("finding-report.json","Save finding report");
    const finding=JSON.parse(await readFile(findingFile,"utf8"));
    assert.equal(Buffer.from(finding.source.content_base64,"base64").toString(),await readFile(eventFile,"utf8"));
    const findingEventFile=await save("finding-event.jsonl","Export report event");
    const findingEvent=JSON.parse(await readFile(findingEventFile,"utf8"));
    assert.equal(findingEvent.state,"UNMEASURED");assert.equal(findingEvent.signature,null);
    assert.equal(findingEvent.declared.source_bytes_sha256,finding.source.sha256);
    await page.getByRole("button",{name:"Clear finding",exact:true}).click();
    await page.locator("#finding-reopen").setInputFiles(findingFile);
    await page.getByText(/Report replay match/).waitFor();
    assert.equal(await page.locator('[name="population"]').inputValue(),"6");
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,"Populated source-bound report fits 390px");
    assert.equal(await page.locator("#finding-follow-up li").count(),6);
    await page.locator('[name="seed"]').fill("43");
    assert.equal(await page.locator("#finding-result").isVisible(),false);
    assert.equal(await page.locator("#finding-save").isDisabled(),true);
    const forgedFinding=structuredClone(finding);forgedFinding.scope.human_authority=true;
    const forgedFindingFile=join(temp,"forged-finding.json");await writeFile(forgedFindingFile,JSON.stringify(forgedFinding));
    await page.locator("#finding-reopen").setInputFiles(forgedFindingFile);
    await page.getByText(/Finding report does not match deterministic replay/).waitFor();
    assert.equal(await page.locator("#finding-result").isVisible(),false);
    await page.locator("#finding-reopen").setInputFiles(findingFile);
    await page.getByText(/Report replay match/).waitFor();
    await page.getByLabel("Permit expiry tick").fill("3");
    await page.getByRole("button",{name:"Run matched rehearsal",exact:true}).click();
    await page.getByText(/Matched report ready/).waitFor();
    assert.match(await page.locator("#finding-assessment").textContent(),/Zero new exposures does not show/);
    await page.getByLabel("Permit expiry tick").fill("50");
    let releaseFinding, sawFinding;
    const heldFinding=new Promise(done=>{releaseFinding=done;}), findingRequest=new Promise(done=>{sawFinding=done;});
    await page.route("**/api/rehearse-finding",async route=>{sawFinding();await heldFinding;await route.continue();});
    await page.getByRole("button",{name:"Run matched rehearsal",exact:true}).click();await findingRequest;
    await page.locator('[name="seed"]').fill("44");releaseFinding();
    await page.waitForFunction(()=>!document.getElementById("finding-run").disabled);
    assert.equal(await page.locator("#finding-result").isVisible(),false,"Stale response cannot replace edited context");
    await page.unroute("**/api/rehearse-finding");
    await page.locator("#finding-reopen").setInputFiles(findingFile);
    await page.getByText(/Report replay match/).waitFor();
    const numericSource=spawnSync("python3",["-B","-c",
      'import sys; sys.path.insert(0, sys.argv[1]); from test_finding import selected_source; sys.stdout.buffer.write(selected_source(method={"id":"numeric-source","version":"1","holder":"csoai","metadata":{"whole_float":1.0,"negative_zero":-0.0,"largest_safe_integer":9007199254740991}}, claim={"text":"Controlled café source"}))',
      join(root,"tests")],{encoding:"utf8"});
    assert.equal(numericSource.status,0,numericSource.stderr);
    const numericPath=join(temp,"numeric-source.json");await writeFile(numericPath,numericSource.stdout);
    assert.match(numericSource.stdout,/1\.0/);assert.match(numericSource.stdout,/-0\.0/);
    await page.locator("#finding-source").setInputFiles(numericPath);
    await page.locator("#finding-source-status").filter({hasText:"Source bytes checked"}).waitFor();
    await page.getByRole("button",{name:"Run matched rehearsal",exact:true}).click();
    await page.getByText(/Matched report ready/).waitFor();
    const numericReport=await save("numeric-report.json","Save finding report");
    const numericSaved=JSON.parse(await readFile(numericReport,"utf8"));
    assert.equal(numericSaved.source.method.metadata.largest_safe_integer,9007199254740991);
    assert.equal(Buffer.from(numericSaved.source.content_base64,"base64").toString(),numericSource.stdout);
    await page.locator("#finding-reopen").setInputFiles(numericReport);
    await page.getByText(/Report replay match/).waitFor();
    const numericEvent=await save("numeric-report-event.jsonl","Export report event");
    assert.equal(JSON.parse(await readFile(numericEvent,"utf8")).declared.source_event_id,numericSaved.source.event_id);
    const unsafeNumericSource=spawnSync("python3",["-B","-c",
      'import sys; sys.path.insert(0, sys.argv[1]); from test_finding import selected_source; sys.stdout.buffer.write(selected_source(method={"id":"numeric-source","version":"1","holder":"csoai","counter":1.0000000000000002e20}))',
      join(root,"tests")],{encoding:"utf8"});
    assert.equal(unsafeNumericSource.status,0,unsafeNumericSource.stderr);
    const unsafeNumericPath=join(temp,"unsafe-numeric-source.json");await writeFile(unsafeNumericPath,unsafeNumericSource.stdout);
    await page.locator("#finding-source").setInputFiles(unsafeNumericPath);
    await page.locator("#finding-source-status").filter({hasText:"Source numbers must fit the browser safe integer range"}).waitFor();
    assert.equal(await page.locator("#finding-run").isDisabled(),true);
    assert.equal(await page.locator("#finding-save").isDisabled(),true);
    assert.equal(await page.locator("#finding-result").isVisible(),false);
    await page.locator("#finding-reopen").setInputFiles(numericReport);
    await page.getByText(/Report replay match/).waitFor();
    await page.screenshot({path:join(temp,"mobile.png"),fullPage:true});
    assert.deepEqual(errors,[]);
    console.log(JSON.stringify({result:"PASS",scenarios:[
      "two interventions with real SwarmChat records","saved actual bundles",
      "reopened downloaded original","compared controlled changes","changed comparison clears result",
      "tampered bundle refused and stale view cleared","original recovery",
      "scenario input clears old output","390px no horizontal page overflow","no page errors",
      "canonical JSONL download","keyboard timeline","populated mobile result fits page",
      "complete comparison timeline clears on edit","expired permit has no success claim",
      "unobserved revocation has no success claim","reopen restores original scenario controls",
      "explicit selected-event recipe","native full finding report download and source bytes",
      "native canonical report event download","reopened finding restores matched controls",
      "three qualified review perspectives and prospective follow-up","populated finding report fits 390px",
      "edited context clears finding report","forged authority refused","no-decision finding is not success",
      "in-flight finding response cannot replace changed context","source floats negative zero safe integers and Unicode survive native save/reopen/export",
      "large integral source float is refused before lossy browser roundtrip"
    ],origin:"loopback",models:0,external_requests:0},null,2));
  } finally {
    if(browser)await browser.close();
    server.kill("SIGINT");
    await Promise.race([once(server,"exit"),new Promise(resolve=>setTimeout(resolve,3000))]);
    await rm(temp,{recursive:true,force:true});
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
