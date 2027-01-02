// Disposable two-host authority test, local EVM only.
const fs=require('node:fs'),p=require('node:path'),a=require('node:assert/strict'),c=require('node:crypto'),v=require('viem'),acc=require('viem/accounts'),{ExactEvmScheme}=require('@x402/evm');
const json=x=>JSON.stringify(x,(_,v)=>typeof v==='bigint'?String(v):v),hash=x=>c.createHash('sha256').update(x).digest('hex'),sleep=ms=>new Promise(r=>setTimeout(r,ms));
const reviewer="-----BEGIN PUBLIC KEY-----\nMCowBQYDK2VwAyEA1VUuDfOpcER9W98EGw7v/ve6O6Xu3dET38kr4gVKeWI=\n-----END PUBLIC KEY-----\n",report=Buffer.from("{\"scope\":\"public measurement snapshot\",\"source\":\"https://councilof.ai/api/gspc\",\"at\":\"2026-12-20T23:12:16.296Z\",\"axes\":34,\"measured\":34,\"model_comparisons\":14,\"tied\":7,\"untested\":7,\"separated\":0,\"authority\":false}");
const build=()=>JSON.parse(require('solc').compile(json({language:'Solidity',sources:{'Test.sol':{content:fs.readFileSync('Test-events.sol','utf8')}},settings:{evmVersion:'shanghai',optimizer:{enabled:true},viaIR:true,outputSelection:{'*':{'*':['abi','evm.bytecode.object']}}}}))).contracts['Test.sol'].Test;
function write(file,o){let fd=fs.openSync(file,'wx',0o600);try{fs.writeFileSync(fd,json(o));fs.fsyncSync(fd)}finally{fs.closeSync(fd)}}
async function main(){
 const root=fs.mkdtempSync(p.join(process.cwd(),'split-run-'));fs.chmodSync(root,0o700);
 const server=require('ganache').server({logging:{quiet:true},chain:{chainId:1337}});await server.listen(0,'127.0.0.1');
 try{
 const client=v.createWalletClient({transport:v.http('http://127.0.0.1:'+server.address().port)}).extend(v.publicActions),{abi,evm}=build(),[account,to]=await client.getAddresses(),payer=acc.privateKeyToAccount(acc.generatePrivateKey());
 const receipt=async hash=>{let x=await client.waitForTransactionReceipt({hash});a.equal(x.status,'success');return x};
 const asset=(await receipt(await client.deployContract({account,chain:null,abi,bytecode:'0x'+evm.bytecode.object,args:[payer.address],gas:3000000n}))).contractAddress;
 const {payload}=await new ExactEvmScheme(payer).createPaymentPayload(2,{scheme:'exact',network:'eip155:1337',asset,amount:'1',payTo:to,maxTimeoutSeconds:900,extra:{name:'TEST',version:'2'}});
 const auth=payload.authorization,sig=v.parseSignature(payload.signature),operator=c.generateKeyPairSync('ed25519'),operatorPub=operator.publicKey.export({type:'spki',format:'pem'});
 a.notEqual(operatorPub,reviewer);
 const body={profile:'split-test-1',action:'release-local-report',audience:'private-test-receiver',chain:1337,asset,codeHash:v.keccak256(await client.getCode({address:asset})),payer:payer.address,payee:to,amount:'1',paymentNonce:auth.nonce,order:c.randomUUID(),digest:hash(report),expires:Date.now()+600000,operator:hash(operatorPub),reviewer:hash(reviewer)};
 a.equal(body.digest,'4461b3b5bc0f7fec0e85220e45182a2e2736f17eed35884d2faa467d80593c3e');
 const raw=Buffer.from(json(body)),operatorSig=c.sign(null,raw,operator.privateKey).toString('base64'),challenge={body:raw.toString('base64'),operatorPub,operatorSig};
 write(p.join(root,'challenge.json'),challenge);console.log('CHALLENGE '+json({root,challenge}));
 const tx=await receipt(await client.writeContract({address:asset,abi,account,chain:null,functionName:'transferWithAuthorization',args:[auth.from,auth.to,BigInt(auth.value),BigInt(auth.validAfter),BigInt(auth.validBefore),auth.nonce,Number(sig.v),sig.r,sig.s],gas:300000n}));
 const ev=await client.getContractEvents({address:asset,abi,eventName:'Settled',args:{from:payer.address,to,nonce:auth.nonce},fromBlock:0n,toBlock:'latest'});a.equal(ev.length,1);a.equal(ev[0].args.value,1n);a.equal(ev[0].transactionHash,tx.transactionHash);
 let checks=[];
 function release(req,bytes,clock=Date.now()){
  try{if(hash(bytes)!==body.digest||clock>=body.expires||req.body!==challenge.body||req.operatorSig!==operatorSig||!c.verify(null,raw,operator.publicKey,Buffer.from(req.operatorSig,'base64'))||!c.verify(null,raw,reviewer,Buffer.from(req.reviewerSig||'','base64')))return null;
  write(p.join(root,'spent.json'),{order:body.order,digest:body.digest,tx:tx.transactionHash});return bytes;
  }catch{return null}
 }
 function hold(name,req,bytes=report,clock=Date.now()){a.equal(release(req,bytes,clock),null);checks.push(name)}
 hold('payment-alone',challenge);hold('operator-duplicated',{...challenge,reviewerSig:operatorSig});
 console.log('PAID_TEST '+tx.transactionHash);
 const path=p.join(root,'review.json');for(let i=0;!fs.existsSync(path);i++){if(i>=540)throw Error('review timeout');await sleep(1000)}
 const response=JSON.parse(fs.readFileSync(path));a.equal(response.body,challenge.body);a.equal(response.capsuleDigest,body.digest);
 const req={...challenge,reviewerSig:response.reviewerSig};
 hold('wrong-report',req,Buffer.concat([report,Buffer.from('!')]));hold('expired',req,report,body.expires);hold('altered-challenge',{...req,body:Buffer.from('{}').toString('base64')});hold('altered-review-signature',{...req,reviewerSig:Buffer.alloc(64).toString('base64')});
 const released=release(req,report);a.deepEqual(released,report);hold('replay',req);
 const balance=Number(await client.readContract({address:asset,abi,functionName:'balanceOf',args:[to]}));a.equal(balance,1);
 const evidence={scope:'private EVM TEST, relayed two-device signature, local capsule gate',payment:tx.transactionHash,challenge,review:response,reportDigest:hash(released),bytes:released.length,successfulReleases:1,holds:checks,recipientTestBalance:balance};write(p.join(root,'result.json'),evidence);console.log('RESULT '+json(evidence));
 }finally{await server.close()}
}
main().catch(e=>{console.error(e.stack);process.exit(1)});
