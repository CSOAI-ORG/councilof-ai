import { useEffect, useRef, useState } from "react";

type Hold={id:string;axis:string;correction:string;mode:string;version:number;fingerprint:string};
export default function MeokInboxPanel() {
  const [token,setToken]=useState("");
  const [holds,setHolds]=useState<Hold[]>([]);
  const [observedAt,setObservedAt]=useState("");
  const [selected,setSelected]=useState("");
  const [status,setStatus]=useState("Locked");
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);
  useEffect(()=>{
    if(!observedAt)return;
    const expires=Date.parse(observedAt)+35*60*1000;
    const clear=()=>{
      if(Date.now()<expires)return;
      setHolds([]);setObservedAt("");setSelected("");setStatus("Snapshot expired. Load the latest inbox.");
    };
    const timer=window.setTimeout(clear,Math.max(0,expires-Date.now()));
    window.addEventListener("focus",clear);
    return()=>{window.clearTimeout(timer);window.removeEventListener("focus",clear);};
  },[observedAt]);
  function reset() { pending.current?.abort(); setHolds([]); setObservedAt(""); setSelected(""); }
  async function load(){
    reset();
    const run=new AbortController();
    pending.current=run;
    setStatus("Checking inbox…");
    try {
      const response=await fetch("/api/hitl/meok-inbox",{
        headers:{"x-meok-inbox-token":token}, signal:run.signal, cache:"no-store",
      });
      if(run.signal.aborted)return;
      if(response.status===401){setStatus("Locked: check your inbox access token.");return;}
      if(!response.ok){setStatus("Inbox unavailable. This does not mean there are no holds.");return;}
      const result=await response.json();
      if(run.signal.aborted)return;
      if(!Array.isArray(result.holds)||result.status!=="READ_ONLY")throw Error();
      setHolds(result.holds);
      setObservedAt(result.observedAt);
      setStatus(result.holds.length?"Read-only snapshot":"No holds in this verified snapshot.");
    } catch { if(!run.signal.aborted)setStatus("Inbox unavailable. This does not mean there are no holds."); }
  }
  const hold=holds.find(x=>x.id===selected);
  return <section aria-label="MEOK evidence holds" className="mt-6 rounded-2xl border bg-card p-5 text-card-foreground">
    <h2 className="text-xl font-bold">MEOK evidence holds</h2>
    <p>Open a hold against its exact evidence version. You cannot clear it from this view.</p>
    <label>Inbox access token <input type="password" autoComplete="off" value={token} onChange={e=>{reset();setStatus("Locked");setToken(e.target.value);}} /></label>
    <button type="button" disabled={!token} onClick={()=>void load()}>Load latest inbox</button>
    <p role="status">{status}</p>
    {observedAt&&<p>Observation: <time dateTime={observedAt}>{observedAt}</time></p>}
    {holds.length>0&&<label>Review hold <select value={selected} onChange={e=>setSelected(e.target.value)}>
      <option value="">Select a hold</option>{holds.map(x=><option key={x.id} value={x.id}>{x.axis} · {x.correction}</option>)}
    </select></label>}
    {hold&&<article>
      <h3>{hold.mode==="HUMAN_REVIEW_REQUIRED"?"Quotation on hold":"No longer listed; human review still required"}</h3>
      <p>Check the signed axis and its linked correction before using the quotation.</p>
      <dl><dt>Correction</dt><dd>{hold.correction}</dd><dt>Evidence version</dt><dd>{hold.version}</dd><dt>Evidence fingerprint</dt><dd className="break-all"><code>{hold.fingerprint}</code></dd></dl>
    </article>}
  </section>;
}
