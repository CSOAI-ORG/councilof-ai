const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');

async function main() {
  const source = resolve(process.argv[2]);
  const workspace = require(source);
  const transcript = await workspace.streamPublicAsk({ question: 'Show the published GSPC board.' });
  const saved = workspace.serializePublicTranscript(transcript);
  const reopened = await workspace.reopenPublicTranscript(saved);
  const changed = JSON.parse(saved);
  changed.source.sha256 = '0'.repeat(64);
  let rejected = false;
  try {
    await workspace.reopenPublicTranscript(JSON.stringify(changed));
  } catch (error) {
    if (!error.message.includes('digest does not match')) throw error;
    rejected = true;
  }
  if (transcript.run.status !== 'done' || reopened.run.status !== 'done' || !rejected) {
    throw Error('The completion, reopen or changed-digest check failed.');
  }
  console.log(JSON.stringify({
    clientSha256: createHash('sha256').update(readFileSync(source)).digest('hex'),
    observedAt: transcript.source.received_at_utc,
    streamSha256: transcript.source.sha256,
    bytes: transcript.source.bytes,
    events: transcript.events.length,
    completion: transcript.run.status,
    reopened: reopened.run.status,
    changedDigestRejected: rejected,
  }, null, 2));
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
