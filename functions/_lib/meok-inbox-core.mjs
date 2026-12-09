const digest=/^[0-9a-f]{64}$/;
const axisId=/^[a-z0-9-]{1,80}$/;
const correctionId=/^C-[0-9-]{10,30}$/;
const modes=new Set(["HUMAN_REVIEW_REQUIRED","SOURCE_NO_LONGER_LISTS_HOLD_REVIEW_REQUIRED"]);
function json(body,status=200) {
  return new Response(JSON.stringify(body),{status,headers:{
    "content-type":"application/json; charset=utf-8", "cache-control":"private, no-store",
    "x-content-type-options":"nosniff", "cross-origin-resource-policy":"same-origin",
  }});
}
async function tokenMatches(expected,given) {
  if (!expected || !given || given.length>512) return false;
  const encoder=new TextEncoder();
  const [a,b]=await Promise.all([expected,given].map(x=>crypto.subtle.digest("SHA-256",encoder.encode(x))));
  const aa=new Uint8Array(a), bb=new Uint8Array(b);
  let mismatch=0;
  for(let i=0;i<aa.length;i++) mismatch|=aa[i]^bb[i];
  return mismatch===0;
}
export async function readMeokInbox(request,env,now=Date.now()) {
  if (request.method!=="GET") return json({status:"READ_ONLY"},405);
  if (!(await tokenMatches(env.MEOK_INBOX_READ_TOKEN,request.headers.get("x-meok-inbox-token")))) return json({status:"LOCKED"},401);
  if (!env.MEOK_INBOX) return json({status:"SOURCE_NOT_CONNECTED"},503);
  try {
    // Binding only, never an arbitrary URL. Do not propagate the reader's token.
    const upstream=await env.MEOK_INBOX.fetch(new Request("https://meok-inbox.internal/staff/holds", {
      redirect:"manual", signal:AbortSignal.timeout(5000), headers:{accept:"application/json"},
    }));
    if (!upstream.ok) throw Error();
    const raw=await upstream.text();
    if(raw.length>1000000) throw Error();
    const data=JSON.parse(raw);
    const age=now-Date.parse(data?.observedAt);
    if(data?.schema!=="meok.staff-holds/0.1"||!Number.isFinite(age)||age< -60000||age>35*60000||!Array.isArray(data.holds)||data.holds.length>2000) throw Error();
    const ids=new Set();
    const holds=data.holds.map(h=>{
      const {axis,correction,mode,version,fingerprint}=h;
      const id=axis+":"+correction;
      if(typeof axis!=="string"||!axisId.test(axis)||typeof correction!=="string"||!correctionId.test(correction)||!modes.has(mode)||ids.has(id)||!Number.isSafeInteger(version)||version<1||typeof fingerprint!=="string"||!digest.test(fingerprint)) throw Error();
      ids.add(id);
      return {id,axis,correction,mode,version,fingerprint};
    });
    return json({status:"READ_ONLY",observedAt:data.observedAt,holds});
  } catch { return json({status:"SOURCE_UNAVAILABLE"},502); }
}
