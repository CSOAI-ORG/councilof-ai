import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash, webcrypto } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
import {
  FORECAST_SCHEMA, FORECAST_LIMITS, FORECAST_SCORER_PIN, SYNTHETIC_FORECAST_TEMPLATE,
  inspectForecastInput, createForecastRevision, importForecastRevision, importForecastRevisionBytes,
  reviseForecastRevision, exportForecastRevision, runForecastRevision, exportForecastReceipt,
} from './paired-forecast-revision.mjs';

// Frozen synthetic inputs from the accepted-scorer contract pack, SHA-256
// 669eec4fbec7e3e95a20f520483d100f8581f1745dde8bc2a8d44439b8841fc3.
const FROZEN_FIXTURES = {"valid":[{"id":"F01","name":"One observed yes; perfect candidate","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"yes\",\"source\":\"urn:csoai:synthetic:yes\",\"outcome\":1,\"reference\":0.5,\"candidate\":1}]}","expected":{"status":"accepted","input_sha256":"f826e120fdfceffa8c721d4acda1a5406f0500573981f25bb1a57463df158c57","result":{"metric":"paired-brier-v1","total":1,"paired":1,"reference":0.25,"candidate":0.0,"rows":[{"id":"yes","missing":[],"reference_loss":0.25,"candidate_loss":0.0}]}},"expected_loss_fractions":[["yes",[],"1/4","0"]]},{"id":"F02","name":"One observed no; perfect candidate","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"no\",\"source\":\"urn:csoai:synthetic:no\",\"outcome\":0,\"reference\":0.5,\"candidate\":0}]}","expected":{"status":"accepted","input_sha256":"a97148bf5a97b84c7b0d40761023ba9fbc3b2abdeef7d62af52f487df5c28abe","result":{"metric":"paired-brier-v1","total":1,"paired":1,"reference":0.25,"candidate":0.0,"rows":[{"id":"no","missing":[],"reference_loss":0.25,"candidate_loss":0.0}]}},"expected_loss_fractions":[["no",[],"1/4","0"]]},{"id":"F03","name":"Observed yes; opposite endpoint prediction","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"yes-wrong\",\"source\":\"urn:csoai:synthetic:yes-wrong\",\"outcome\":1,\"reference\":1,\"candidate\":0}]}","expected":{"status":"accepted","input_sha256":"2dd42f7c7082a6a84fe313f486d78b19ad764b2509dbd655423e09996e8db756","result":{"metric":"paired-brier-v1","total":1,"paired":1,"reference":0.0,"candidate":1.0,"rows":[{"id":"yes-wrong","missing":[],"reference_loss":0.0,"candidate_loss":1.0}]}},"expected_loss_fractions":[["yes-wrong",[],"0","1"]]},{"id":"F04","name":"Observed no; opposite endpoint prediction","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"no-wrong\",\"source\":\"urn:csoai:synthetic:no-wrong\",\"outcome\":0,\"reference\":0,\"candidate\":1}]}","expected":{"status":"accepted","input_sha256":"9a3e10783acbec16256755f050834434f398efa5a5bbdc661c80ff27e478d7b2","result":{"metric":"paired-brier-v1","total":1,"paired":1,"reference":0.0,"candidate":1.0,"rows":[{"id":"no-wrong","missing":[],"reference_loss":0.0,"candidate_loss":1.0}]}},"expected_loss_fractions":[["no-wrong",[],"0","1"]]},{"id":"F05","name":"Two paired cases; exact dyadic losses","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"no-pair\",\"source\":\"urn:csoai:synthetic:no-pair\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\"yes-pair\",\"source\":\"urn:csoai:synthetic:yes-pair\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"accepted","input_sha256":"61abd2b8ebfefa2babbe66d1ab9f228acccd83c254e81833b26cc0b378ad4ef2","result":{"metric":"paired-brier-v1","total":2,"paired":2,"reference":0.25,"candidate":0.0625,"rows":[{"id":"no-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"yes-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["no-pair",[],"1/4","1/16"],["yes-pair",[],"1/4","1/16"]]},{"id":"F06","name":"Four heterogeneous paired cases","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"a\",\"source\":\"urn:csoai:synthetic:a\",\"outcome\":0,\"reference\":0,\"candidate\":0.25},{\"id\":\"b\",\"source\":\"urn:csoai:synthetic:b\",\"outcome\":1,\"reference\":0.25,\"candidate\":0.5},{\"id\":\"c\",\"source\":\"urn:csoai:synthetic:c\",\"outcome\":0,\"reference\":0.75,\"candidate\":0.5},{\"id\":\"d\",\"source\":\"urn:csoai:synthetic:d\",\"outcome\":1,\"reference\":1,\"candidate\":0.75}]}","expected":{"status":"accepted","input_sha256":"ca8cfe1c63dcb7bb85790bca3973eb898a86d1cb2fe099682fd8e39f8b604ff3","result":{"metric":"paired-brier-v1","total":4,"paired":4,"reference":0.28125,"candidate":0.15625,"rows":[{"id":"a","missing":[],"reference_loss":0.0,"candidate_loss":0.0625},{"id":"b","missing":[],"reference_loss":0.5625,"candidate_loss":0.25},{"id":"c","missing":[],"reference_loss":0.5625,"candidate_loss":0.25},{"id":"d","missing":[],"reference_loss":0.0,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["a",[],"0","1/16"],["b",[],"9/16","1/4"],["c",[],"9/16","1/4"],["d",[],"0","1/16"]]},{"id":"F07","name":"Missing outcome excludes both losses","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"complete\",\"source\":\"urn:csoai:synthetic:complete\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75},{\"id\":\"missing\",\"source\":\"urn:csoai:synthetic:missing\",\"outcome\":null,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"accepted","input_sha256":"cddf0e210c3b130e7dfa6e2a8a172e1f69512108f663fcc479a158839543d89b","result":{"metric":"paired-brier-v1","total":2,"paired":1,"reference":0.25,"candidate":0.0625,"rows":[{"id":"complete","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"missing","missing":["outcome"],"reference_loss":null,"candidate_loss":null}]}},"expected_loss_fractions":[["complete",[],"1/4","1/16"],["missing",["outcome"],null,null]]},{"id":"F08","name":"Missing reference prediction excludes both losses","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"complete\",\"source\":\"urn:csoai:synthetic:complete\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75},{\"id\":\"missing\",\"source\":\"urn:csoai:synthetic:missing\",\"outcome\":1,\"reference\":null,\"candidate\":0.75}]}","expected":{"status":"accepted","input_sha256":"f786d0e9ac7f60535bc5afabe523258501c7e46f01d68a2ee70aea80cb1e5c99","result":{"metric":"paired-brier-v1","total":2,"paired":1,"reference":0.25,"candidate":0.0625,"rows":[{"id":"complete","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"missing","missing":["reference"],"reference_loss":null,"candidate_loss":null}]}},"expected_loss_fractions":[["complete",[],"1/4","1/16"],["missing",["reference"],null,null]]},{"id":"F09","name":"Missing candidate prediction excludes both losses","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"complete\",\"source\":\"urn:csoai:synthetic:complete\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75},{\"id\":\"missing\",\"source\":\"urn:csoai:synthetic:missing\",\"outcome\":1,\"reference\":0.5,\"candidate\":null}]}","expected":{"status":"accepted","input_sha256":"2e891103313b6de6400713706c712fdc13a98c3fb1be8e85e50c002ae64c0b1b","result":{"metric":"paired-brier-v1","total":2,"paired":1,"reference":0.25,"candidate":0.0625,"rows":[{"id":"complete","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"missing","missing":["candidate"],"reference_loss":null,"candidate_loss":null}]}},"expected_loss_fractions":[["complete",[],"1/4","1/16"],["missing",["candidate"],null,null]]},{"id":"F10","name":"One all-null case; no score","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"all-null\",\"source\":\"urn:csoai:synthetic:all-null\",\"outcome\":null,\"reference\":null,\"candidate\":null}]}","expected":{"status":"accepted","input_sha256":"e5446a9136f68045fdd48732e66a45355e6542374e8a2ea2cb616974414a7af3","result":{"metric":"paired-brier-v1","total":1,"paired":0,"reference":null,"candidate":null,"rows":[{"id":"all-null","missing":["outcome","reference","candidate"],"reference_loss":null,"candidate_loss":null}]}},"expected_loss_fractions":[["all-null",["outcome","reference","candidate"],null,null]]},{"id":"F11","name":"Three incomplete rows; zero common pairs","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"no-outcome\",\"source\":\"urn:csoai:synthetic:no-outcome\",\"outcome\":null,\"reference\":0.25,\"candidate\":0.75},{\"id\":\"no-reference\",\"source\":\"urn:csoai:synthetic:no-reference\",\"outcome\":1,\"reference\":null,\"candidate\":0.75},{\"id\":\"no-candidate\",\"source\":\"urn:csoai:synthetic:no-candidate\",\"outcome\":0,\"reference\":0.25,\"candidate\":null}]}","expected":{"status":"accepted","input_sha256":"5309a25179a70bc26cc24a601b655516d00340aff143bf6e5300eaffec911d54","result":{"metric":"paired-brier-v1","total":3,"paired":0,"reference":null,"candidate":null,"rows":[{"id":"no-outcome","missing":["outcome"],"reference_loss":null,"candidate_loss":null},{"id":"no-reference","missing":["reference"],"reference_loss":null,"candidate_loss":null},{"id":"no-candidate","missing":["candidate"],"reference_loss":null,"candidate_loss":null}]}},"expected_loss_fractions":[["no-outcome",["outcome"],null,null],["no-reference",["reference"],null,null],["no-candidate",["candidate"],null,null]]},{"id":"F12","name":"All seven allowed missingness combinations plus one pair","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"complete\",\"source\":\"urn:csoai:synthetic:complete\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\"missing-1\",\"source\":\"urn:csoai:synthetic:missing-1\",\"outcome\":null,\"reference\":0.25,\"candidate\":0.75},{\"id\":\"missing-2\",\"source\":\"urn:csoai:synthetic:missing-2\",\"outcome\":1,\"reference\":null,\"candidate\":0.75},{\"id\":\"missing-3\",\"source\":\"urn:csoai:synthetic:missing-3\",\"outcome\":1,\"reference\":0.25,\"candidate\":null},{\"id\":\"missing-4\",\"source\":\"urn:csoai:synthetic:missing-4\",\"outcome\":null,\"reference\":null,\"candidate\":0.75},{\"id\":\"missing-5\",\"source\":\"urn:csoai:synthetic:missing-5\",\"outcome\":null,\"reference\":0.25,\"candidate\":null},{\"id\":\"missing-6\",\"source\":\"urn:csoai:synthetic:missing-6\",\"outcome\":1,\"reference\":null,\"candidate\":null},{\"id\":\"missing-7\",\"source\":\"urn:csoai:synthetic:missing-7\",\"outcome\":null,\"reference\":null,\"candidate\":null}]}","expected":{"status":"accepted","input_sha256":"cb59f581f0562ddb89fc093a0b7a0d4098f1c3cba47a15a84c73f41f327084ba","result":{"metric":"paired-brier-v1","total":8,"paired":1,"reference":0.25,"candidate":0.0625,"rows":[{"id":"complete","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"missing-1","missing":["outcome"],"reference_loss":null,"candidate_loss":null},{"id":"missing-2","missing":["reference"],"reference_loss":null,"candidate_loss":null},{"id":"missing-3","missing":["candidate"],"reference_loss":null,"candidate_loss":null},{"id":"missing-4","missing":["outcome","reference"],"reference_loss":null,"candidate_loss":null},{"id":"missing-5","missing":["outcome","candidate"],"reference_loss":null,"candidate_loss":null},{"id":"missing-6","missing":["reference","candidate"],"reference_loss":null,"candidate_loss":null},{"id":"missing-7","missing":["outcome","reference","candidate"],"reference_loss":null,"candidate_loss":null}]}},"expected_loss_fractions":[["complete",[],"1/4","1/16"],["missing-1",["outcome"],null,null],["missing-2",["reference"],null,null],["missing-3",["candidate"],null,null],["missing-4",["outcome","reference"],null,null],["missing-5",["outcome","candidate"],null,null],["missing-6",["reference","candidate"],null,null],["missing-7",["outcome","reference","candidate"],null,null]]},{"id":"F13","name":"Raw IDs remain distinct; Unicode is retained","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"A\",\"source\":\"urn:csoai:synthetic:A\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\" A \",\"source\":\"urn:csoai:synthetic: A \",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75},{\"id\":\"a\",\"source\":\"urn:csoai:synthetic:a\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\"é-雪\",\"source\":\"urn:csoai:synthetic:é-雪\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"accepted","input_sha256":"8f2358cc6a09bae287cf9ff77569a669f1f5ca2a76495b8a6c492375fa9c4bea","result":{"metric":"paired-brier-v1","total":4,"paired":4,"reference":0.25,"candidate":0.0625,"rows":[{"id":"A","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":" A ","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"a","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"é-雪","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["A",[],"1/4","1/16"],[" A ",[],"1/4","1/16"],["a",[],"1/4","1/16"],["é-雪",[],"1/4","1/16"]],"notes":"Current scorer compares ID strings exactly; it does not trim or Unicode-normalize identity."},{"id":"F14","name":"Decimal fractions exercise floating point tolerance","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"decimal-1\",\"source\":\"urn:csoai:synthetic:decimal-1\",\"outcome\":1,\"reference\":0.1,\"candidate\":0.9},{\"id\":\"decimal-2\",\"source\":\"urn:csoai:synthetic:decimal-2\",\"outcome\":0,\"reference\":0.2,\"candidate\":0.8},{\"id\":\"decimal-3\",\"source\":\"urn:csoai:synthetic:decimal-3\",\"outcome\":1,\"reference\":0.3,\"candidate\":0.7}]}","expected":{"status":"accepted","input_sha256":"a8b112e804fa59d3607cecfd1fd902207773879750419a350145373a4d6121be","result":{"metric":"paired-brier-v1","total":3,"paired":3,"reference":0.44666666666666666,"candidate":0.24666666666666667,"rows":[{"id":"decimal-1","missing":[],"reference_loss":0.81,"candidate_loss":0.01},{"id":"decimal-2","missing":[],"reference_loss":0.04,"candidate_loss":0.64},{"id":"decimal-3","missing":[],"reference_loss":0.49,"candidate_loss":0.09}]}},"expected_loss_fractions":[["decimal-1",[],"81/100","1/100"],["decimal-2",[],"4/100","64/100"],["decimal-3",[],"49/100","9/100"]],"notes":"Independent rational expectations; arithmetic tolerance 1e-15, never a tolerance for hashes or receipt tampering."},{"id":"F15","name":"Pretty-printing changes exact-text hash only","input_text":"{\n  \"study_id\": \"synthetic-contract-only\",\n  \"question\": \"Did the explicitly synthetic event occur?\",\n  \"method\": {\n    \"scope\": \"synthetic arithmetic fixture; not forecast evidence\"\n  },\n  \"cases\": [\n    {\n      \"id\": \"no-pair\",\n      \"source\": \"urn:csoai:synthetic:no-pair\",\n      \"outcome\": 0,\n      \"reference\": 0.5,\n      \"candidate\": 0.25\n    },\n    {\n      \"id\": \"yes-pair\",\n      \"source\": \"urn:csoai:synthetic:yes-pair\",\n      \"outcome\": 1,\n      \"reference\": 0.5,\n      \"candidate\": 0.75\n    }\n  ]\n}","expected":{"status":"accepted","input_sha256":"4aa6e31f334911f6b103f3da5019eae7da191044df8f2b34c5c09bc1cf7769ce","result":{"metric":"paired-brier-v1","total":2,"paired":2,"reference":0.25,"candidate":0.0625,"rows":[{"id":"no-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"yes-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["no-pair",[],"1/4","1/16"],["yes-pair",[],"1/4","1/16"]]},{"id":"F16","name":"Object-key order changes exact-text hash only","input_text":"{\"cases\":[{\"id\":\"no-pair\",\"source\":\"urn:csoai:synthetic:no-pair\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\"yes-pair\",\"source\":\"urn:csoai:synthetic:yes-pair\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}],\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"question\":\"Did the explicitly synthetic event occur?\",\"study_id\":\"synthetic-contract-only\"}","expected":{"status":"accepted","input_sha256":"07ae271178542d29ccb48877449752547e837c376a884c538e60a56c50708bd1","result":{"metric":"paired-brier-v1","total":2,"paired":2,"reference":0.25,"candidate":0.0625,"rows":[{"id":"no-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"yes-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["no-pair",[],"1/4","1/16"],["yes-pair",[],"1/4","1/16"]]},{"id":"F17","name":"CRLF text changes exact-text hash only","input_text":"{\r\n  \"study_id\": \"synthetic-contract-only\",\r\n  \"question\": \"Did the explicitly synthetic event occur?\",\r\n  \"method\": {\r\n    \"scope\": \"synthetic arithmetic fixture; not forecast evidence\"\r\n  },\r\n  \"cases\": [\r\n    {\r\n      \"id\": \"no-pair\",\r\n      \"source\": \"urn:csoai:synthetic:no-pair\",\r\n      \"outcome\": 0,\r\n      \"reference\": 0.5,\r\n      \"candidate\": 0.25\r\n    },\r\n    {\r\n      \"id\": \"yes-pair\",\r\n      \"source\": \"urn:csoai:synthetic:yes-pair\",\r\n      \"outcome\": 1,\r\n      \"reference\": 0.5,\r\n      \"candidate\": 0.75\r\n    }\r\n  ]\r\n}","expected":{"status":"accepted","input_sha256":"979dfad1f9fc9f90b44bcdad46586913d7f9d1a67358349aef99a8a73c87b173","result":{"metric":"paired-brier-v1","total":2,"paired":2,"reference":0.25,"candidate":0.0625,"rows":[{"id":"no-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"yes-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["no-pair",[],"1/4","1/16"],["yes-pair",[],"1/4","1/16"]]},{"id":"F18","name":"One trailing LF changes exact-text hash only","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"no-pair\",\"source\":\"urn:csoai:synthetic:no-pair\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\"yes-pair\",\"source\":\"urn:csoai:synthetic:yes-pair\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}\n","expected":{"status":"accepted","input_sha256":"a94bf235a471a2592f9424c8cf2d1229eb7894d129d61c8d65137af4e451e2cc","result":{"metric":"paired-brier-v1","total":2,"paired":2,"reference":0.25,"candidate":0.0625,"rows":[{"id":"no-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"yes-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["no-pair",[],"1/4","1/16"],["yes-pair",[],"1/4","1/16"]]},{"id":"F19","name":"Case order preserved in result; dyadic aggregate unchanged","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"d\",\"source\":\"urn:csoai:synthetic:d\",\"outcome\":1,\"reference\":1,\"candidate\":0.75},{\"id\":\"c\",\"source\":\"urn:csoai:synthetic:c\",\"outcome\":0,\"reference\":0.75,\"candidate\":0.5},{\"id\":\"b\",\"source\":\"urn:csoai:synthetic:b\",\"outcome\":1,\"reference\":0.25,\"candidate\":0.5},{\"id\":\"a\",\"source\":\"urn:csoai:synthetic:a\",\"outcome\":0,\"reference\":0,\"candidate\":0.25}]}","expected":{"status":"accepted","input_sha256":"b1df4e646bc13ae12881cbdd02158ca4ac15063b20e1ee0d09e7b9b9c142339d","result":{"metric":"paired-brier-v1","total":4,"paired":4,"reference":0.28125,"candidate":0.15625,"rows":[{"id":"d","missing":[],"reference_loss":0.0,"candidate_loss":0.0625},{"id":"c","missing":[],"reference_loss":0.5625,"candidate_loss":0.25},{"id":"b","missing":[],"reference_loss":0.5625,"candidate_loss":0.25},{"id":"a","missing":[],"reference_loss":0.0,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["d",[],"0","1/16"],["c",[],"9/16","1/4"],["b",[],"9/16","1/4"],["a",[],"0","1/16"]]},{"id":"F20","name":"Study ID and method metadata are optional in current scorer","input_text":"{\"question\":\"Did the explicitly synthetic event occur?\",\"cases\":[{\"id\":\"no-pair\",\"source\":\"urn:csoai:synthetic:no-pair\",\"outcome\":0,\"reference\":0.5,\"candidate\":0.25},{\"id\":\"yes-pair\",\"source\":\"urn:csoai:synthetic:yes-pair\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"accepted","input_sha256":"044233f4bdd08d38ff58a05d22a74c16ba590d3e85c49e6230a6996ddf67c730","result":{"metric":"paired-brier-v1","total":2,"paired":2,"reference":0.25,"candidate":0.0625,"rows":[{"id":"no-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625},{"id":"yes-pair","missing":[],"reference_loss":0.25,"candidate_loss":0.0625}]}},"expected_loss_fractions":[["no-pair",[],"1/4","1/16"],["yes-pair",[],"1/4","1/16"]],"notes":"This is accepted by the current scorer; a proposed versioned benchmark manifest may require more fields."}],"invalid":[{"id":"N01","name":"Malformed JSON","input_text":"{","expected":{"status":"rejected","error":"INVALID_JSON"}},{"id":"N02","name":"Blank question","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"   \",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Supply a question and at least one case."}},{"id":"N03","name":"Cases must be an array","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":{}}","expected":{"status":"rejected","error":"Supply a question and at least one case."}},{"id":"N04","name":"At least one row required","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[]}","expected":{"status":"rejected","error":"Supply a question and at least one case."}},{"id":"N05","name":"Duplicate exact ID","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75},{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Each case needs a unique text ID and a source."}},{"id":"N06","name":"Blank ID","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\" \",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Each case needs a unique text ID and a source."}},{"id":"N07","name":"Numeric ID","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":42,\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Each case needs a unique text ID and a source."}},{"id":"N08","name":"Missing source reference","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"outcome\":1,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Each case needs a unique text ID and a source."}},{"id":"N09","name":"Out-of-domain outcome","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":2,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Invalid outcome for x"}},{"id":"N10","name":"Boolean outcome does not coerce to one","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":true,\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Invalid outcome for x"}},{"id":"N11","name":"Omitted outcome is not null","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"reference\":0.5,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Invalid outcome for x"}},{"id":"N12","name":"String probability","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":\"0.75\"}]}","expected":{"status":"rejected","error":"Invalid probability for x"}},{"id":"N13","name":"Negative probability","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":-0.01,\"candidate\":0.75}]}","expected":{"status":"rejected","error":"Invalid probability for x"}},{"id":"N14","name":"Probability above one","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":1.01}]}","expected":{"status":"rejected","error":"Invalid probability for x"}},{"id":"N15","name":"Omitted prediction is not null","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5}]}","expected":{"status":"rejected","error":"Invalid probability for x"}},{"id":"N16","name":"Boolean probability","input_text":"{\"study_id\":\"synthetic-contract-only\",\"question\":\"Did the explicitly synthetic event occur?\",\"method\":{\"scope\":\"synthetic arithmetic fixture; not forecast evidence\"},\"cases\":[{\"id\":\"x\",\"source\":\"urn:csoai:synthetic:x\",\"outcome\":1,\"reference\":0.5,\"candidate\":false}]}","expected":{"status":"rejected","error":"Invalid probability for x"}}]};
// Executable script copied exactly from the pinned public source, with its
// historical example omitted. The DOM supplies only a synthetic example.
const PUBLIC_RUNTIME = "'use strict';\nconst el=id=>document.getElementById(id);\nconst input=el('dataset'), statusLine=el('summary'), save=el('save');\ninput.value=JSON.stringify(JSON.parse(el('example').textContent),null,2);\nlet receipt=null;\nfunction clear(){receipt=null;save.disabled=true;statusLine.textContent='';el('results').replaceChildren()}\ninput.addEventListener('input',clear);\nfunction score(data){\n if(typeof data.question!=='string'||!data.question.trim()||!Array.isArray(data.cases)||!data.cases.length)throw Error('Supply a question and at least one case.');\n const ids=new Set(), rows=[];let a=0,b=0,used=0;\n for(const row of data.cases){\n  if(!row||typeof row.id!=='string'||!row.id.trim()||ids.has(row.id)||typeof row.source!=='string'||!row.source.trim())throw Error('Each case needs a unique text ID and a source.');\n  ids.add(row.id);\n  if(![0,1,null].includes(row.outcome))throw Error('Invalid outcome for '+row.id);\n  for(const v of [row.reference,row.candidate])if(v!==null&&!(Number.isFinite(v)&&v>=0&&v<=1))throw Error('Invalid probability for '+row.id);\n  const missing=['outcome','reference','candidate'].filter(k=>row[k]===null);\n  const loss=v=>(v-row.outcome)**2;\n  if(!missing.length){used++;a+=loss(row.reference);b+=loss(row.candidate)}\n  rows.push({id:row.id,missing,reference_loss:missing.length?null:loss(row.reference),candidate_loss:missing.length?null:loss(row.candidate)});\n }\n return {metric:'paired-brier-v1',total:rows.length,paired:used,reference:used?a/used:null,candidate:used?b/used:null,rows};\n}\nfunction sameJSON(left,right){\n if(left===right)return true;\n if(left===null || right===null || typeof left!=='object' || typeof right!=='object')return false;\n if(Array.isArray(left)!==Array.isArray(right))return false;\n const keys=Object.keys(right);\n return keys.length===Object.keys(left).length && keys.every(key=>Object.hasOwn(left,key) && sameJSON(left[key],right[key]));\n}\nel('run').onclick=async()=>{\n clear();const entered=input.value;\n try{\n  const payload=JSON.parse(entered);\n  const isReceipt=payload && typeof payload==='object' && Object.hasOwn(payload,'input_text');\n  if(isReceipt && typeof payload.input_text!=='string')throw Error('The evidence must contain the exact input text.');\n  const raw=isReceipt?payload.input_text:entered;\n  const result=score(isReceipt?JSON.parse(raw):payload);\n  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(raw));\n  if(input.value!==entered)return;\n  const hash=Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');\n  if(isReceipt){\n   if(payload.input_sha256!==hash)throw Error('Input digest mismatch. Check the original evidence file.');\n   if(!sameJSON(payload.result,result))throw Error('Reported result differs from the recomputed scores.');\n  }\n  receipt={scope:'private exploratory replay',input_sha256:hash,input_text:raw,result};\n  statusLine.textContent=(isReceipt?'Evidence replay matched. ':'')+result.paired+' / '+result.total+' paired cases. '+(result.paired?'Reference Brier '+result.reference.toFixed(4)+' · Candidate Brier '+result.candidate.toFixed(4):'Both scores unavailable.');\n  const table=document.createElement('table');const tr=table.insertRow();\n  for(const title of ['Case','Reference loss','Candidate loss','Missing']){const th=document.createElement('th');th.textContent=title;tr.append(th)}\n  for(const row of result.rows){const tr=table.insertRow();for(const value of [row.id,row.reference_loss?.toFixed(4),row.candidate_loss?.toFixed(4),row.missing.join(', ')])tr.insertCell().textContent=value??'—'}\n  el('results').append(table);save.disabled=false;\n }catch(error){statusLine.textContent=error.message}\n};\nsave.onclick=()=>{if(!receipt)return;const url=URL.createObjectURL(new Blob([JSON.stringify(receipt,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='forecast-replay.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};\n";
const SOURCE = Object.freeze({
  repository: 'CSOAI-ORG/councilof-ai',
  revision: '50ee18b9cfa981a11684b85fa48a86cbb6f8f4d6',
  snapshot_sha256: '492585a5cf21be62f8473378e0dde3e1dd54f1f3f05600980600902abff8defd',
  observed_at: '2026-11-29T03:36:00Z', // Fixed test timestamp, not a freshness claim.
});
const hash = text => createHash('sha256').update(text).digest('hex');
const clone = value => JSON.parse(JSON.stringify(value));
const fixture = id => FROZEN_FIXTURES.valid.find(value => value.id === id);

function publicHandler() {
  const elements = new Map(), blobs = new Map(), downloads = []; let counter = 0;
  function element(tag = 'div') {
    return { tagName: tag.toUpperCase(), textContent: '', value: '', disabled: false,
      children: [], listeners: new Map(),
      addEventListener(name, handler) { this.listeners.set(name, handler); },
      replaceChildren(...children) { this.children = children; },
      append(...children) { this.children.push(...children); },
      insertRow() { const value = element('tr'); this.children.push(value); return value; },
      insertCell() { const value = element('td'); this.children.push(value); return value; },
      click() { if (this.tagName === 'A') downloads.push(blobs.get(this.href)); },
    };
  }
  for (const id of ['dataset', 'summary', 'save', 'run', 'results', 'example']) elements.set(id, element());
  elements.get('example').textContent = SYNTHETIC_FORECAST_TEMPLATE;
  vm.runInNewContext(PUBLIC_RUNTIME, {
    document: { getElementById: id => elements.get(id), createElement: element },
    TextEncoder, Blob, crypto: webcrypto,
    URL: { createObjectURL(blob) { const id = 'blob:test-' + (++counter); blobs.set(id, blob); return id; },
      revokeObjectURL(id) { blobs.delete(id); } },
    setTimeout(fn) { fn(); return 0; },
  }, { timeout: 1000 });
  return async function run(inputText) {
    const input = elements.get('dataset'); input.value = inputText;
    input.listeners.get('input')?.(); await elements.get('run').onclick();
    if (elements.get('save').disabled) return { accepted: false, status: elements.get('summary').textContent };
    elements.get('save').onclick();
    const serialized = await downloads.pop().text();
    return { accepted: true, status: elements.get('summary').textContent, serialized, receipt: JSON.parse(serialized) };
  };
}

test('scoring functions remain byte-identical to the accepted pinned source', async () => {
  assert.equal(hash(PUBLIC_RUNTIME), '91ea983fcbae2d1b94945bb1030ac6cc6e832d4b6a8e3666da3efeabd48661d1');
  const moduleText = await readFile(new URL('./paired-forecast-revision.mjs', import.meta.url), 'utf8');
  const functions = PUBLIC_RUNTIME.slice(PUBLIC_RUNTIME.indexOf('function score(data){'), PUBLIC_RUNTIME.indexOf("el('run').onclick=async()=>{"));
  assert.ok(moduleText.includes(functions));
  assert.equal(FORECAST_SCORER_PIN.commit, SOURCE.revision);
});

for (const input of FROZEN_FIXTURES.valid) {
  test(`${input.id}: create/export/reopen/run and public receipt replay — ${input.name}`, async () => {
    const summary = inspectForecastInput(input.input_text);
    assert.equal(summary.total, input.expected.result.total);
    assert.equal(summary.paired, input.expected.result.paired);
    assert.equal(summary.missingRows, summary.total - summary.paired);
    const plan = await createForecastRevision(input.input_text, SOURCE);
    assert.equal(plan.input_text, input.input_text);
    assert.equal(plan.input_sha256, input.expected.input_sha256);
    const saved = await exportForecastRevision(plan);
    const reopened = await importForecastRevision(saved);
    assert.deepEqual(reopened, plan);
    assert.equal(await exportForecastRevision(reopened), saved);
    const receipt = await runForecastRevision(reopened);
    const original = publicHandler();
    const expected = await original(input.input_text);
    assert.equal(expected.accepted, true);
    assert.deepEqual(receipt, expected.receipt); // Exact equality, no numeric tolerance.
    const resultText = await exportForecastReceipt(receipt);
    assert.equal(resultText, expected.serialized);
    const replay = await original(resultText);
    assert.equal(replay.accepted, true);
    assert.match(replay.status, /^Evidence replay matched\./);
    assert.equal(replay.serialized, resultText);
    assert.equal(reopened.test_state, 'NOT_RUN');
    assert.equal(reopened.execute_authorized, false);
    assert.ok(Object.isFrozen(reopened) && Object.isFrozen(reopened.source));
    assert.ok(Object.isFrozen(receipt.result.rows));
  });
}
for (const input of FROZEN_FIXTURES.invalid) {
  test(`${input.id}: bounded revision refuses invalid scorer input — ${input.name}`, async () => {
    assert.throws(() => inspectForecastInput(input.input_text));
    await assert.rejects(createForecastRevision(input.input_text, SOURCE));
  });
}

test('v1 tuple identity matches independently enumerated Python golden vector', async () => {
  const plan = await createForecastRevision(fixture('F05').input_text, SOURCE);
  assert.equal(plan.revision_sha256, '9b8c75e385d62a2e3a34fe434371c3cbea563f9b42ace2768a0bc1efa62c7245');
  assert.equal(plan.revision_id, 'csoai:forecast-revision:sha256:' + plan.revision_sha256);
  assert.equal(plan.schema, FORECAST_SCHEMA);
  assert.equal(plan.revision_number, 1); assert.equal(plan.predecessor_id, null);
  assert.deepEqual(plan, await createForecastRevision(fixture('F05').input_text, SOURCE));
});
test('reordering envelope and nested source keys preserves identity and normalized export', async () => {
  const plan = await createForecastRevision(fixture('F05').input_text, SOURCE);
  const changed = Object.fromEntries(Object.entries(plan).reverse());
  changed.source = Object.fromEntries(Object.entries(plan.source).reverse());
  assert.deepEqual(await importForecastRevision(JSON.stringify(changed)), plan);
});
test('successor links the verified immutable parent and retains exact changed text', async () => {
  const parent = await createForecastRevision(fixture('F05').input_text, SOURCE);
  const original = await exportForecastRevision(parent);
  const child = await reviseForecastRevision(parent, fixture('F15').input_text);
  assert.equal(child.revision_number, 2); assert.equal(child.predecessor_id, parent.revision_id);
  assert.notEqual(child.revision_id, parent.revision_id); assert.notEqual(child.input_sha256, parent.input_sha256);
  assert.deepEqual(child.source, parent.source);
  assert.equal(await exportForecastRevision(parent), original);
  assert.deepEqual((await runForecastRevision(parent)).result, (await runForecastRevision(child)).result);
  await assert.rejects(reviseForecastRevision(parent, parent.input_text), /Change the benchmark input/);
});
test('source is copied before asynchronous hashing, so caller mutation cannot retarget it', async () => {
  const source = { ...SOURCE };
  const pending = createForecastRevision(fixture('F05').input_text, source);
  source.repository = 'changed/after-call';
  assert.equal((await pending).source.repository, SOURCE.repository);
});

const mutations = [
  ['unknown schema', value => { value.schema = 'unknown/1'; }, /Unsupported/],
  ['changed input text', value => { value.input_text += '\n'; }, /input digest/],
  ['changed input plus new input hash', value => { value.input_text += '\n'; value.input_sha256 = hash(value.input_text); }, /metadata or digest/],
  ['changed source metadata', value => { value.source.repository = 'changed/source'; }, /metadata or digest/],
  ['changed revision digest', value => { value.revision_sha256 = '0'.repeat(64); }, /metadata or digest/],
  ['changed revision ID', value => { value.revision_id = 'csoai:forecast-revision:sha256:' + '0'.repeat(64); }, /metadata or digest/],
  ['root with predecessor', value => { value.predecessor_id = 'csoai:forecast-revision:sha256:' + '0'.repeat(64); }, /predecessor/],
  ['successor without predecessor', value => { value.revision_number = 2; }, /predecessor/],
  ['unsupported scorer', value => { value.scorer.commit = '0'.repeat(40); }, /Unsupported scorer/],
  ['extra outer field', value => { value.approved = true; }, /unsupported fields/],
  ['extra source field', value => { value.source.verified = true; }, /unsupported fields/],
  ['extra scorer field', value => { value.scorer.authority = true; }, /unsupported fields/],
];
for (const [name, mutate, pattern] of mutations) {
  test('import rejects ' + name, async () => {
    const value = clone(await createForecastRevision(fixture('F05').input_text, SOURCE)); mutate(value);
    await assert.rejects(importForecastRevision(JSON.stringify(value)), pattern);
  });
}
for (const [field, replacement] of Object.entries({
  visibility: 'public', classification: 'ADOPTED', test_state: 'MEASURED', human_review: 'APPROVED',
  rights_review: 'APPROVED', execute_authorized: true, publication_authorized: true,
  gspc_admitted: true, independently_verified: true, input_provenance: 'AUTHENTICATED',
  source_provenance: 'VERIFIED',
})) {
  test('import rejects authority/provenance escalation in ' + field, async () => {
    const value = clone(await createForecastRevision(fixture('F05').input_text, SOURCE)); value[field] = replacement;
    await assert.rejects(importForecastRevision(JSON.stringify(value)), /private, unapproved state/);
  });
}
test('bounded input permits 200 cases and refuses the next case', () => {
  const base = JSON.parse(fixture('F01').input_text);
  base.cases = Array.from({ length: 200 }, (_, id) => ({ ...base.cases[0], id: String(id) }));
  assert.equal(inspectForecastInput(JSON.stringify(base)).paired, 200);
  base.cases.push({ ...base.cases[0], id: 'overflow' });
  assert.throws(() => inspectForecastInput(JSON.stringify(base)), /at most 200/);
});
test('input byte limit is exact and UTF-8 based', () => {
  const base = JSON.parse(fixture('F01').input_text); base.padding = '';
  const overhead = Buffer.byteLength(JSON.stringify(base));
  base.padding = 'x'.repeat(FORECAST_LIMITS.inputBytes - overhead);
  assert.equal(Buffer.byteLength(JSON.stringify(base)), 65536);
  assert.equal(inspectForecastInput(JSON.stringify(base)).total, 1);
  base.padding += 'x'; assert.throws(() => inspectForecastInput(JSON.stringify(base)), /65536-byte/);
  base.padding = 'é'.repeat(32768); assert.throws(() => inspectForecastInput(JSON.stringify(base)), /65536-byte/);
});
test('question, ID and source fields enforce UTF-8 limits without normalizing IDs', () => {
  const data = JSON.parse(fixture('F01').input_text);
  data.question = 'q'.repeat(2000); data.cases[0].id = 'é'.repeat(80); data.cases[0].source = 's'.repeat(1000);
  assert.equal(inspectForecastInput(JSON.stringify(data)).paired, 1);
  data.cases[0].id += 'x'; assert.throws(() => inspectForecastInput(JSON.stringify(data)), /160-byte/);
  data.cases[0].id = 'id'; data.question += 'x'; assert.throws(() => inspectForecastInput(JSON.stringify(data)), /2000-byte/);
  data.question = 'question'; data.cases[0].source += 'x'; assert.throws(() => inspectForecastInput(JSON.stringify(data)), /1000-byte/);
});
test('depth, node count, malformed Unicode and oversized import are refused', async () => {
  const deep = JSON.parse(fixture('F01').input_text); deep.extra = {};
  let cursor = deep.extra; for (let i = 0; i < 13; i++) cursor = cursor.child = {};
  assert.throws(() => inspectForecastInput(JSON.stringify(deep)), /nesting/);
  const wide = JSON.parse(fixture('F01').input_text); wide.extra = Array(5001).fill(null);
  assert.throws(() => inspectForecastInput(JSON.stringify(wide)), /too many/);
  const invalid = JSON.parse(fixture('F01').input_text); invalid.cases[0].id = '\ud800';
  assert.throws(() => inspectForecastInput(JSON.stringify(invalid)), /invalid Unicode/);
  await assert.rejects(importForecastRevision(' '.repeat(262145)), /262144-byte/);
});
test('byte import retains valid Unicode, BOM compatibility and normalized envelope identity', async () => {
  const plan = await createForecastRevision(fixture('F13').input_text, SOURCE);
  const serialized = await exportForecastRevision(plan);
  const original = '\ufeff' + serialized.replaceAll('\n', '\r\n');
  const bytes = new TextEncoder().encode(original);
  const fromBuffer = await importForecastRevisionBytes(bytes.buffer);
  assert.equal(fromBuffer.revision_id, plan.revision_id);
  assert.equal(fromBuffer.input_text, plan.input_text);
  assert.equal(await exportForecastRevision(fromBuffer), serialized);
  const wrapped = new Uint8Array(bytes.length + 2); wrapped[0] = wrapped[wrapped.length - 1] = 0xff;
  wrapped.set(bytes, 1);
  assert.equal((await importForecastRevisionBytes(wrapped.subarray(1, -1))).revision_id, plan.revision_id);
  const otherRealm = vm.runInNewContext('Uint8Array.from(bytes).buffer', { bytes: [...bytes] });
  assert.equal((await importForecastRevisionBytes(otherRealm)).revision_id, plan.revision_id);
});
test('byte import refuses malformed UTF-8 that lossy decoding would turn into a valid revision', async () => {
  const input = JSON.parse(fixture('F01').input_text); input.question += ' \ufffd';
  const plan = await createForecastRevision(JSON.stringify(input), SOURCE);
  const serialized = await exportForecastRevision(plan), bytes = Buffer.from(serialized, 'utf8');
  const index = bytes.indexOf(Buffer.from('\ufffd'));
  assert.ok(index >= 0);
  const damaged = Buffer.concat([bytes.subarray(0, index), Buffer.from([0xff]), bytes.subarray(index + 3)]);
  const lossy = await new Blob([damaged]).text();
  assert.equal(lossy, serialized);
  assert.equal((await importForecastRevision(lossy)).revision_id, plan.revision_id);
  await assert.rejects(importForecastRevisionBytes(damaged), /valid UTF-8/);
  assert.equal((await importForecastRevisionBytes(bytes)).revision_id, plan.revision_id);
});
test('byte import enforces the raw file bound before decoding and refuses non-byte input', async () => {
  const plan = await createForecastRevision(fixture('F01').input_text, SOURCE);
  const serialized = await exportForecastRevision(plan);
  const exact = Buffer.from(serialized + ' '.repeat(FORECAST_LIMITS.importBytes - Buffer.byteLength(serialized)));
  assert.equal(exact.byteLength, FORECAST_LIMITS.importBytes);
  assert.equal((await importForecastRevisionBytes(exact)).revision_id, plan.revision_id);
  await assert.rejects(importForecastRevisionBytes(Buffer.concat([exact, Buffer.from([0xff])])), /262144-byte/);
  await assert.rejects(importForecastRevisionBytes(serialized), /provide UTF-8 bytes/);
});
test('source pins reject malformed revision, digest, UTC date and accessor metadata', async () => {
  for (const source of [{ ...SOURCE, revision: 'master' }, { ...SOURCE, snapshot_sha256: 'x' },
    { ...SOURCE, observed_at: '2026-02-30T00:00:00Z' }, { ...SOURCE, repository: '../wrong' }]) {
    await assert.rejects(createForecastRevision(fixture('F01').input_text, source));
  }
  const getter = { ...SOURCE }; Object.defineProperty(getter, 'repository', { get: () => SOURCE.repository, enumerable: true });
  await assert.rejects(createForecastRevision(fixture('F01').input_text, getter), /unsupported fields/);
});
test('local comparison receipt export refuses altered scores and rehashed input', async () => {
  const plan = await createForecastRevision(fixture('F05').input_text, SOURCE);
  const receipt = clone(await runForecastRevision(plan)); receipt.result.candidate = 0;
  await assert.rejects(exportForecastReceipt(receipt), /Reported result differs/);
  const other = clone(await runForecastRevision(plan)); const input = JSON.parse(other.input_text);
  input.cases[0].candidate = .5; other.input_text = JSON.stringify(input); other.input_sha256 = hash(other.input_text);
  await assert.rejects(exportForecastReceipt(other), /Reported result differs/);
  const wrongScope = clone(await runForecastRevision(plan)); wrongScope.scope = 'approved';
  await assert.rejects(exportForecastReceipt(wrongScope), /Unsupported comparison/);
});
