// Disposable local test-chain only; no network other than loopback.
const fs=require('node:fs'),p=require('node:path'),cp=require('node:child_process'),a=require('node:assert/strict'),v=require('viem'),acc=require('viem/accounts'),{ExactEvmScheme}=require('@x402/evm'),{randomUUID}=require('node:crypto');
const crypto=require('node:crypto');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const json=x=>JSON.stringify(x,(_,v)=>typeof v==='bigint'?String(v):v);
function durable(file,obj){let fd=fs.openSync(file,'wx',0o600);try{fs.writeFileSync(fd,json(obj));fs.fsyncSync(fd)}finally{fs.closeSync(fd)}let dd=fs.openSync(p.dirname(file),'r');try{fs.fsyncSync(dd)}finally{fs.closeSync(dd)}}
function load(f){return JSON.parse(fs.readFileSync(f))}
function authorityPayload(o,state){return Buffer.from(JSON.stringify(["TEST-refund-v2",1337,o.asset,o.codeHash,o.from,o.to,o.nonce,o.packet,state.order,state.status,state.expires]));}
function authorized(root,o,state,id){if(state.order!==id||state.packet!==o.packet||state.status!=='WITHDRAWN_BEFORE_CLAIM'||!Number.isSafeInteger(state.expires)||state.expires<=Date.now())return false;const keys=load(p.join(root,'test-trust.json'));const valid=new Set();for(const sig of state.signatures||[]){if(!Object.hasOwn(keys,sig.role))continue;try{if(crypto.verify(null,authorityPayload(o,state),keys[sig.role],Buffer.from(sig.value,'base64')))valid.add(sig.role)}catch{}}return valid.size>=2;}
function build(){
 const source=fs.readFileSync('Test-events.sol','utf8');
 const out=JSON.parse(require('solc').compile(json({language:'Solidity',sources:{'Test.sol':{content:source}},settings:{evmVersion:'shanghai',optimizer:{enabled:true},viaIR:true,outputSelection:{'*':{'*':['abi','evm.bytecode.object']}}}})));
 if(!out.contracts)throw Error('compile failed');
 return out.contracts['Test.sol'].Test;
}
function client(url){a.match(url,/^http:\/\/127\.0\.0\.1:\d+$/);return v.createWalletClient({transport:v.http(url,{timeout:2000,retryCount:0})}).extend(v.publicActions)}
async function worker(mode,root,id){
 const o=load(p.join(root,id+'.intent.json')),state=load(p.join(root,id+'.state.json')),c=client(o.url),abi=load(p.join(root,'abi.json'));
 a.equal(await c.getChainId(),1337);a.equal(v.keccak256(await c.getCode({address:o.asset})),o.codeHash);
 const read=(functionName,args)=>c.readContract({address:o.asset,abi,functionName,args});
 const [account,to]=await c.getAddresses();a.equal(to.toLowerCase(),o.to.toLowerCase());
 const args={address:o.asset,abi,account,chain:null};
 const settled=async()=>await c.getContractEvents({address:o.asset,abi,eventName:'Settled',args:{from:o.from,to:o.to,nonce:o.nonce},fromBlock:0n,toBlock:'latest'});
 const refunded=async()=>await c.getContractEvents({address:o.asset,abi,eventName:'Refunded',args:{from:o.from,to:o.to,nonce:o.nonce},fromBlock:0n,toBlock:'latest'});
 const receipt=async hash=>{const r=await c.waitForTransactionReceipt({hash});a.equal(r.status,'success');return r};
 if(mode==='pay-crash'){
  const auth=o.authorization,s=v.parseSignature(o.signature);
  await receipt(await c.writeContract({...args,functionName:'transferWithAuthorization',args:[auth.from,auth.to,BigInt(auth.value),BigInt(auth.validAfter),BigInt(auth.validBefore),auth.nonce,Number(s.v),s.r,s.s],gas:300000n}));
  process.exit(73); // simulated gateway termination after confirmed settlement, before local ack
 }
 const logs=await settled();if(!logs.length)return {id,result:fs.existsSync(p.join(root,id+'.seen.json'))?'HOLD_PREVIOUS_SETTLEMENT_MISSING':'NO_SETTLEMENT'};
 a.equal(logs.length,1);a.equal(logs[0].args.value,1n);
 const key=v.keccak256(v.encodeAbiParameters([{type:'address'},{type:'bytes32'}],[o.from,o.nonce]));
 const expected=v.keccak256(v.encodeAbiParameters([{type:'address'},{type:'uint256'}],[o.to,1n]));
 a.equal(await read('payments',[key]),expected);await receipt(logs[0].transactionHash);
 const refunds=await refunded();
 if(refunds.length){a.equal(refunds.length,1);a.equal(refunds[0].args.value,1n);await receipt(refunds[0].transactionHash);return {id,result:'REFUND_ALREADY_CONFIRMED',payment:logs[0].transactionHash,refund:refunds[0].transactionHash}}
 // Authority/delivery is a trusted TEST fixture, independently supplied. Unknown must never be inferred from payment.
 if(!authorized(root,o,state,id))return {id,result:'HOLD_UNRESOLVED',payment:logs[0].transactionHash};
 if(mode==='race'){durable(p.join(root,'ready-'+process.pid),{ready:true});for(let i=0;!fs.existsSync(p.join(root,'race-go'));i++){if(i>=600)throw Error('race barrier timeout');await sleep(100)}}
 let hash;try{if(!authorized(root,o,state,id))return {id,result:'HOLD_UNRESOLVED'};hash=await c.writeContract({...args,account:to,functionName:'refund',args:[o.from,1n,o.nonce],gas:200000n});await receipt(hash)}catch(e){let rr=[];for(let i=0;i<20&&!rr.length;i++){rr=await refunded();if(!rr.length)await sleep(100)}if(rr.length!==1||rr[0].args.value!==1n)throw e;await receipt(rr[0].transactionHash);a.equal(await read('refunded',[key]),true);return {id,result:'REFUND_RACE_RECONCILED',payment:logs[0].transactionHash,refund:rr[0].transactionHash}}
 if(mode==='refund-crash')process.exit(74); // refund mined; local journal not updated
 return {id,result:'REFUND_CONFIRMED',payment:logs[0].transactionHash,refund:hash};
}
async function launch(mode,root,id){
 return new Promise((resolve,reject)=>{const proc=cp.spawn(process.execPath,[__filename,mode,root,id],{stdio:['ignore','pipe','pipe']});let out='',err='';proc.stdout.on('data',d=>out+=d);proc.stderr.on('data',d=>err+=d);proc.on('error',reject);proc.on('close',(code)=>resolve({code,out,err}))})
}
async function parent(){
 const server=require('ganache').server({logging:{quiet:true},chain:{chainId:1337}});await server.listen(0,'127.0.0.1');
 const url='http://127.0.0.1:'+server.address().port,c=client(url),{abi,evm}=build(),root=fs.mkdtempSync(p.join(process.cwd(),'run-'));fs.chmodSync(root,0o700);
 let closed=false;
 try{
 durable(p.join(root,'abi.json'),abi);
 const [account,to]=await c.getAddresses(),payer=acc.privateKeyToAccount(acc.generatePrivateKey());
 const receipt=await c.waitForTransactionReceipt({hash:await c.deployContract({account,chain:null,abi,bytecode:'0x'+evm.bytecode.object,args:[payer.address],gas:3000000n})});a.equal(receipt.status,'success');
 const asset=receipt.contractAddress,codeHash=v.keccak256(await c.getCode({address:asset}));
 const req={scheme:'exact',network:'eip155:1337',asset,amount:'1',payTo:to,maxTimeoutSeconds:900,extra:{name:'TEST',version:'2'}};
 const roles=Object.fromEntries(['operator','auditor','custodian'].map(role=>[role,crypto.generateKeyPairSync('ed25519')]));durable(p.join(root,'test-trust.json'),Object.fromEntries(Object.entries(roles).map(([k,v])=>[k,v.publicKey.export({type:'spki',format:'pem'})])));
 const cases=[['withdrawn','WITHDRAWN_BEFORE_CLAIM'],['unknown','GRANT_UNKNOWN'],['delivered','DELIVERED'],['unpaid','WITHDRAWN_BEFORE_CLAIM'],['wrong-binding','WITHDRAWN_BEFORE_CLAIM'],['race','WITHDRAWN_BEFORE_CLAIM'],['duplicate-role','WITHDRAWN_BEFORE_CLAIM'],['tampered','WITHDRAWN_BEFORE_CLAIM'],['rollback','WITHDRAWN_BEFORE_CLAIM']];
 for(const [id,status] of cases){
 const payload=await new ExactEvmScheme(payer).createPaymentPayload(2,req);
 const auth=payload.payload.authorization,packet=v.keccak256(v.toHex(id+'-disposable-test'));
 const o={url,asset,codeHash,from:payer.address,to,nonce:auth.nonce,authorization:auth,signature:payload.payload.signature,packet};durable(p.join(root,id+'.intent.json'),o);
 const state={order:id,packet:id==='wrong-binding'?'wrong':packet,status,expires:Date.now()+900000};state.signatures=(id==='duplicate-role'?['operator','operator']:['operator','auditor']).map(role=>({role,value:crypto.sign(null,authorityPayload(o,state),roles[role].privateKey).toString('base64')}));if(id==='tampered')state.expires+=1;durable(p.join(root,id+'.state.json'),state);
 }
 const exits=[],records=[];
 async function invoke(mode,id,want){const r=await launch(mode,root,id);a.equal(r.code,want,r.err);if(want)exits.push({mode,id,exit:r.code});else{const x=JSON.parse(r.out);records.push(x);durable(p.join(root,'record-'+records.length+'.json'),x);return x.result}}
 for(const id of ['withdrawn','unknown','delivered','wrong-binding','race','duplicate-role','tampered'])await invoke('pay-crash',id,73);
 await invoke('refund-crash','withdrawn',74);
 a.equal(await invoke('recover','withdrawn',0),'REFUND_ALREADY_CONFIRMED');
 a.equal(await invoke('recover','withdrawn',0),'REFUND_ALREADY_CONFIRMED');
 const jobs=[launch('race',root,'race'),launch('race',root,'race')];for(let i=0;fs.readdirSync(root).filter(x=>x.startsWith('ready-')).length!==2;i++){if(i>=1200)throw Error('workers did not reach barrier');await sleep(100)}durable(p.join(root,'race-go'),{go:true});const competing=await Promise.all(jobs);const race=competing.map(r=>{a.equal(r.code,0,r.err);return JSON.parse(r.out)});a.equal(race.filter(r=>r.result==='REFUND_CONFIRMED').length,1);a.equal(race.filter(r=>r.result==='REFUND_RACE_RECONCILED').length,1);a.equal(race[0].refund,race[1].refund);records.push(...race);
 for(const id of ['unknown','delivered','wrong-binding','duplicate-role','tampered'])a.equal(await invoke('recover',id,0),'HOLD_UNRESOLVED');
 a.equal(await invoke('recover','unpaid',0),'NO_SETTLEMENT');
 const snap=await c.request({method:'evm_snapshot'});const rb=load(p.join(root,'rollback.intent.json'));await invoke('pay-crash','rollback',73);const rbEvents=await c.getContractEvents({address:asset,abi,eventName:'Settled',args:{from:rb.from,to:rb.to,nonce:rb.nonce},fromBlock:0n,toBlock:'latest'});a.equal(rbEvents.length,1);durable(p.join(root,'rollback.seen.json'),{hash:rbEvents[0].transactionHash});a.equal(await c.request({method:'evm_revert',params:[snap]}),true);a.equal(await invoke('recover','rollback',0),'HOLD_PREVIOUS_SETTLEMENT_MISSING');
 const balance=Number(await c.readContract({address:asset,abi,functionName:'balanceOf',args:[to]}));
 const payerBalance=Number(await c.readContract({address:asset,abi,functionName:'balanceOf',args:[payer.address]}));
 a.equal(balance,5);a.equal(payerBalance,95);
 const events=await c.getContractEvents({address:asset,abi,eventName:'Refunded',fromBlock:0n,toBlock:'latest'});a.equal(events.length,2);
 await server.close();closed=true;const outage=await launch('recover',root,'withdrawn');a.equal(outage.code,1);a.equal(outage.out.trim(),'');const result={rollbackHold:1,rpcOutageFailClosed:1,scope:'local private EVM TEST units; fixture authority and delivery states',payCrashes:8,refundCrashes:1,reconciledRefund:1,competingWorkers:2,raceUniqueRefund:1,duplicateSuccessfulRefunds:0,heldUnknownOrInvalid:5,noSettlement:1,recipientBalance:balance,payerBalance,exits,records};
 durable(p.join(root,'result.json'),result);console.log(json(result));
 }finally{if(!closed)await server.close()}
}
if(process.argv[2])worker(process.argv[2],process.argv[3],process.argv[4]).then(x=>console.log(json(x))).catch(e=>{console.error(e.message);process.exit(1)});
else parent().catch(e=>{console.error(e.stack);process.exit(1)})
