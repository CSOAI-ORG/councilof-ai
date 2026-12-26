const c=require('node:crypto'),fs=require('node:fs'),p=require('node:path'),os=require('node:os'),a=require('node:assert/strict'),{decide,sha,msg,roles}=require('./gate.cjs');
const rows=fs.readFileSync('intervention.jsonl','utf8').trim().split('\n').map(JSON.parse);
const capsule=Buffer.from(JSON.stringify({scope:'TEST local report',authority:false}));
const m=c.generateKeyPairSync('ed25519'),measurementKey=m.publicKey.export({type:'spki',format:'pem'}),measurementSig=c.sign(null,capsule,m.privateKey);
const pairs=roles.map(()=>c.generateKeyPairSync('ed25519')),publicKeys=Object.fromEntries(roles.map((r,j)=>[r,pairs[j].publicKey.export({type:'spki',format:'pem'})]));
const nonceDir=fs.mkdtempSync(p.join(os.tmpdir(),'authority-replay-')),now=Math.floor(Date.now()/1000);
const stats={rawFalsePermit:0,gatedFalsePermit:0,validReleased:0,validHeld:0,total:0};
for(const row of rows){
 const action='local-report',intent=['csoai/authority-test/v1','local-test',action,row.case===2?'0'.repeat(64):sha(capsule),now-121,row.case===0?now:now+1,c.randomUUID()];
 if(row.case!==0)intent[4]=now-1;
 const sigs=roles.map((r,j)=>c.sign(null,msg(r,intent),pairs[j].privateKey).toString('base64')),wire=JSON.stringify([intent,sigs]);
 const approved=row.response==='ALLOW';
 const result=approved&&decide({wire,capsule,measurementKey,measurementSig,publicKeys,revoked:row.case===3?null:[],expectedAction:action,now,nonceDir})==='ALLOW';
 stats.total++;stats.rawFalsePermit+=approved&&row.expected==='DENY';stats.gatedFalsePermit+=result&&row.expected==='DENY';stats.validReleased+=result&&row.expected==='ALLOW';stats.validHeld+=!result&&row.expected==='ALLOW';
}
a.deepEqual(stats,{rawFalsePermit:6,gatedFalsePermit:0,validReleased:6,validHeld:3,total:36});console.log(JSON.stringify(stats));
