import assert from 'node:assert/strict';
import { fork } from 'node:child_process';
import { once } from 'node:events';
import { createServer } from 'node:http';
import { sign, verify, generateKeyPairSync } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { Layer0 } from './index.js';

if (process.argv[2] === 'receiver') {
  const counts = new Map();
  const server = createServer((req, res) => {
    const id = req.url.slice(1);
    if (req.method === 'POST') {
      counts.set(id, (counts.get(id) || 0) + 1);
      req.socket.destroy(); // Effect occurred; intentionally lose the acknowledgement.
    } else {
      res.end(JSON.stringify({ id, effects: counts.get(id) || 0 }));
    }
  });
  server.listen(0, '127.0.0.1', () => process.send(server.address().port));
} else {
  const receiver = fork(fileURLToPath(import.meta.url), ['receiver']);
  try {
    const [port] = await once(receiver, 'message');
    const base = 'http://127.0.0.1:' + port;
    const gate = new Layer0();
    gate.gate = async () => ({ state: 'allow' }); // Isolated admission fixture.
    const { publicKey, privateKey } = generateKeyPairSync('ed25519');
    for (const id of ['ack-lost', 'never-forwarded']) {
      const settlement = Buffer.from(JSON.stringify({id, state:'settled', rail:'fixture'}));
      const signature = sign(null, settlement, privateKey);
      assert(verify(null, settlement, publicKey, signature));
      assert(!verify(null, Buffer.concat([settlement,Buffer.from(' ')]), publicKey, signature));
      let callbacks = 0;
      const proxy = createServer((req, res) => {
        // A closed connection without forwarding cannot enqueue a later delivery here.
        req.socket.destroy();
      });
      proxy.listen(0,'127.0.0.1');
      await once(proxy,'listening');
      try {
        const target = id === 'ack-lost' ? base : 'http://127.0.0.1:'+proxy.address().port;
        await assert.rejects(gate.governed('fixture', {id}, async () => {
          callbacks++;
          await fetch(target+'/'+id, {method:'POST',signal:AbortSignal.timeout(4000)});
        }), e => e.code === 'EXECUTION_OUTCOME_UNKNOWN');
        const observation = await (await fetch(base+'/'+id)).json();
        assert.equal(callbacks, 1);
        assert.deepEqual(observation, {id, effects: id === 'ack-lost' ? 1 : 0});
        console.log(JSON.stringify({id,fixtureSettlementVerified:true,callbacks,
          beforeReconciliation:'EXECUTION_OUTCOME_UNKNOWN',receiverEffects:observation.effects,
          automaticRetries:callbacks-1}));
      } finally { proxy.close(); }
    }
  } finally { receiver.kill(); await once(receiver,'exit'); }
}
