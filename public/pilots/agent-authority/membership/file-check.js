const form = document.querySelector('#compare');
const status = document.querySelector('#status');
const result = document.querySelector('#receipt');
const download = document.querySelector('#download');
const limit = 32 * 1024 * 1024;
let version = 0;
let downloadUrl;

function reset() {
  version += 1;
  result.hidden = true;
  status.textContent = '';
  download.removeAttribute('href');
  if (downloadUrl) URL.revokeObjectURL(downloadUrl);
  downloadUrl = undefined;
}

async function fingerprint(file) {
  const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
  const sha256 = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('');
  return { bytes: file.size, sha256 };
}

form.addEventListener('change', reset);
form.addEventListener('submit', async event => {
  event.preventDefault();
  reset();
  const attempt = version;
  const first = document.querySelector('#original').files[0];
  const second = document.querySelector('#delivered').files[0];
  if (!first || !second) return;
  if (first.size > limit || second.size > limit) {
    status.textContent = 'Choose files of 32 MiB or less to compare on this device.';
    return;
  }
  status.textContent = 'Checking both files…';
  try {
    const original = await fingerprint(first);
    const delivered = await fingerprint(second);
    if (attempt !== version) return;
    const match = original.sha256 === delivered.sha256 && original.bytes === delivered.bytes;
    const record = {
      schema: 'csoai.local-file-comparison/1',
      observed_at: new Date().toISOString(),
      method: 'SHA-256',
      original, delivered, identical_bytes: match, council_signed: false
    };
    downloadUrl = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2) + '\n'], { type: 'application/json' }));
    download.href = downloadUrl;
    document.querySelector('#original-hash').textContent = original.sha256;
    document.querySelector('#delivered-hash').textContent = delivered.sha256;
    result.hidden = false;
    status.textContent = match ? 'The files are identical.' : 'The files differ. Check which version should be delivered.';
  } catch {
    if (attempt === version) status.textContent = 'The check could not finish. Reopen both files in a browser that supports secure file hashing and try again.';
  }
});
