const fs=require('node:fs'),a=require('node:assert/strict');
require('./verify-split.cjs');
const p=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));const b=JSON.parse(Buffer.from(p.challenge.body,'base64'));
a.match(b.routeManifestSha256,/^[a-f0-9]{64}$/);a.equal(b.routeManifestSha256,p.review.routeManifestSha256);a.equal(p.review.routerAccepted,true);a.equal(p.review.routerDenials,2);
console.log('PASS: both signatures bind router manifest digest; recorded router controls match. Does not prove execution or current authorization.');
