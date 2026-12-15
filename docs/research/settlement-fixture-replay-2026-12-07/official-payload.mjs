// Offline check of the expired illustrative payload at a fixed upstream commit.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';

const [document, packageDirectory] = process.argv.slice(2);
if (!document || !packageDirectory) throw Error('Pass the pinned scheme document and the installed packages/x402 directory');
const ethers = createRequire(resolve(packageDirectory,'package.json'))('ethers');
assert.equal(ethers.version,'6.17.0');
const bytes = readFileSync(document);
const sourceDigest = createHash('sha256').update(bytes).digest('hex');
assert.equal(sourceDigest,'186111e25a5bdd5be839635ba1c441885567de09b57bdd93f78e465ca3b8e792');
const block = bytes.toString('utf8').match(/\*\*Example PaymentPayload:\*\*\n\n```json\n([\s\S]*?)\n```/);
assert.ok(block);
const {x402Version,accepted,payload} = JSON.parse(block[1]);
assert.equal(x402Version,2);
assert.equal(accepted.scheme,'exact');
assert.equal(accepted.extra.assetTransferMethod,'eip3009');
const domain = {name:accepted.extra.name,version:accepted.extra.version,chainId:accepted.network.split(':')[1],verifyingContract:accepted.asset};
const fields = [['from','address'],['to','address'],['value','uint256'],['validAfter','uint256'],['validBefore','uint256'],['nonce','bytes32']];
const types = {TransferWithAuthorization:fields.map(([name,type])=>({name,type}))};
const auth = payload.authorization;
const signer = ethers.verifyTypedData(domain,types,auth,payload.signature);
assert.equal(ethers.getAddress(signer),ethers.getAddress(auth.from));
assert.equal(ethers.getAddress(auth.to),ethers.getAddress(accepted.payTo));
assert.equal(auth.value,accepted.amount);
const asOf = '2026-12-07T00:00:00Z';
assert.ok(BigInt(auth.validBefore) < BigInt(Date.parse(asOf)/1000));
const observation = {
  source_commit:'b76751b108605fe958fd99c6c0014dc8e608f02f',source_sha256:sourceDigest,ethers_version:ethers.version,
  typed_digest:ethers.TypedDataEncoder.hash(domain,types,auth),payer_recovered:true,recipient_matches:true,amount_matches:true,
  expiry:new Date(Number(auth.validBefore)*1000).toISOString(),validity_at_observation:'expired',observation_as_of:asOf,
  live_submission:'unmeasured',chain_settlement:'unmeasured',buyer_delivery:'unmeasured',payments_initiated:0
};
console.log(JSON.stringify(observation,null,2));
