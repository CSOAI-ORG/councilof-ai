import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {generateJob} from "./make-openshift-proof-job.mjs";
const source=readFileSync(new URL("./public-proof-readback.mjs",import.meta.url),"utf8");
test("bounded manual one-shot official UBI Node 22 image and no service account",()=>{
 const j=generateJob(source);
 assert.equal(j.kind,"Job");
 assert.equal(j.spec.backoffLimit,0);
 assert.equal(j.spec.ttlSecondsAfterFinished,3600);
 assert.equal(j.spec.template.spec.automountServiceAccountToken,false);
 assert.equal(j.spec.template.spec.restartPolicy,"Never");
 assert.ok(j.spec.template.spec.containers[0].image.includes("@sha256:"));
 assert.equal(j.spec.template.spec.containers[0].securityContext.allowPrivilegeEscalation,false);
 assert.equal(j.spec.template.spec.containers[0].command[3],source);
 assert.ok(!JSON.stringify(j).includes("Secret"));
});
test("invalid Job name or unknown script cannot be deployed from generator",()=>{
 for(const name of ["default","../../prod","csoai-","CSOAI-unsafe","csoai-"+ "x".repeat(80)])
   assert.throws(()=>generateJob(source,name),/INVALID_JOB_NAME/);
 assert.throws(()=>generateJob("x"),/INVALID_BOUNDED_SOURCE/);
});
test("no CronJob, namespace, payment, K8s token or storage bind",()=>{
 const j=generateJob(source);
 const str=JSON.stringify(j);
 assert.equal(j.kind,"Job");
 assert.equal(j.metadata.namespace,undefined);
 assert.equal(j.spec.template.spec.volumes,undefined);
 assert.equal(j.spec.template.spec.containers[0].volumeMounts,undefined);
 assert.equal(j.spec.template.spec.containers[0].env.length,2);
 assert.equal(j.spec.template.spec.containers[0].resources.requests.memory,"64Mi");
 assert.equal(j.spec.template.spec.containers[0].resources.limits.memory,"192Mi");
 assert.ok(!str.includes('"serviceAccountName"'));
 assert.ok(!str.includes('"schedule"'));
});
