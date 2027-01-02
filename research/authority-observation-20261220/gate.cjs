const c=require('node:crypto'),fs=require('node:fs'),path=require('node:path');
const sha=x=>c.createHash('sha256').update(x).digest('hex');
const roles=['identity','authority','evidence'];
const msg=(role,intent)=>Buffer.from(JSON.stringify(['csoai/authority-test/v1',role,intent]));
function decide({wire,capsule,measurementKey,measurementSig,publicKeys,revoked,expectedAction,now,nonceDir}){
 try{
 if(typeof wire!=='string'||Buffer.byteLength(wire)>3000||!Array.isArray(revoked)||!Number.isSafeInteger(now))return 'STOP';
 if(!c.verify(null,capsule,measurementKey,measurementSig))return 'STOP';
 const [i,s]=JSON.parse(wire);
 if(wire!==JSON.stringify([i,s])||!Array.isArray(i)||i.length!==7||!Array.isArray(s)||s.length!==3)return 'STOP';
 const [version,aud,action,digest,start,end,nonce]=i;
 if(version!=='csoai/authority-test/v1'||aud!=='local-test'||action!==expectedAction||digest!==sha(capsule)||!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||end-start>120||start>now||now>=end||!/^[-a-zA-Z0-9]{36}$/.test(nonce))return 'STOP';
 const ids=roles.map(r=>sha(c.createPublicKey(publicKeys[r]).export({type:'spki',format:'der'})));
 if(new Set(ids).size!==3||ids.some(id=>revoked.includes(id)))return 'STOP';
 if(!roles.every((r,j)=>typeof s[j]==='string'&&c.verify(null,msg(r,i),publicKeys[r],Buffer.from(s[j],'base64'))))return 'STOP';
 // Durable local replay rejection. Consumes capability before any effect. A crash may lose permission, cannot repeat it.
 fs.closeSync(fs.openSync(path.join(nonceDir,nonce),'wx',0o600));
 return 'ALLOW';
 }catch{return 'STOP'}
}
module.exports={decide,sha,roles,msg};
if(require.main===module){
 const args=JSON.parse(fs.readFileSync(0,'utf8'));
 for(const k of ['capsule','measurementSig'])args[k]=Buffer.from(args[k],'base64');
 console.log(decide(args));
}
