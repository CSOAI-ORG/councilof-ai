#!/usr/bin/env node
// SPDX-License-Identifier: MIT
/** Generate an opt-in, one-shot, no-secrets OpenShift research Job from
 * the SAME source used by the local runner. Never creates or deploys a job.
 * Owner must choose their authorised sandbox and run oc create separately.
 */
import {readFileSync,writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";
const IMAGE="registry.access.redhat.com/ubi9/nodejs-22@sha256:34fd500ecdf97c05416d23f85089e7b3ba55c6468ab3c97f54262a458c675524";
const NAME=/^csoai-[a-z0-9](?:[a-z0-9-]{0,48}[a-z0-9])?$/;
export function generateJob(script,name="csoai-public-proof-readback-manual"){
 if(typeof script!=="string"||script.length<100||script.length>20000||
    !script.includes("csoai.public-evidence-cross-venue-readback/0.1"))
   throw Error("INVALID_BOUNDED_SOURCE");
 if(!NAME.test(name))throw Error("INVALID_JOB_NAME");
 return {
  apiVersion:"batch/v1",kind:"Job",
  metadata:{name,labels:{app:"csoai-cross-venue-proof-readback",class:"manual-research"}},
  spec:{ttlSecondsAfterFinished:3600,backoffLimit:0,activeDeadlineSeconds:120,
   template:{metadata:{labels:{app:"csoai-cross-venue-proof-readback"}},
    spec:{automountServiceAccountToken:false,restartPolicy:"Never",
     containers:[{name:"public-proof-readback",image:IMAGE,imagePullPolicy:"IfNotPresent",
      command:["node","--input-type=module","-e",script],
      env:[{name:"CSOAI_RUN_PUBLIC_PROOF",value:"1"},{name:"CSOAI_VENUE",value:"OPENSHIFT_SANDBOX"}],
      securityContext:{runAsNonRoot:true,allowPrivilegeEscalation:false,
        capabilities:{drop:["ALL"]},seccompProfile:{type:"RuntimeDefault"}},
      resources:{requests:{cpu:"25m",memory:"64Mi"},limits:{cpu:"200m",memory:"192Mi"}}
     }]}}}
 };
}
const self=process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url);
if(self){
 const name=process.argv.find(x=>x.startsWith("--name="))?.slice(7)||"csoai-public-proof-readback-manual";
 const out=process.argv.find(x=>x.startsWith("--out="))?.slice(6);
 if(!out)throw Error("Usage: node make-openshift-proof-job.mjs --out=job.json [--name=csoai-custom-name]");
 const src=readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)),"public-proof-readback.mjs"),"utf8");
 writeFileSync(out,JSON.stringify(generateJob(src,name),null,2)+"\n");
 console.log(JSON.stringify({output:out,name,image:IMAGE,manual_only:true,changes_to_cluster:false}));
}
