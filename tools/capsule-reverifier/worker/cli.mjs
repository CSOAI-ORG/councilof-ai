// Run the JavaScript re-verifier once from Node and print the report.
import { reverify } from "./core.mjs";
const rep = await reverify({ node: process.version, platform: process.platform + "-" + process.arch });
const full = process.argv.includes("--full");
console.log(JSON.stringify(full ? rep : {
  schema: rep.schema, run_at: rep.run_at, outcome: rep.outcome, checks_total: rep.checks_total,
  checks_matching: rep.checks_matching, checks_not_matching: rep.checks_not_matching, capsules: rep.capsules,
  size_rule_sample: rep.size_rule_sample, index: rep.index, comparable_sha256: rep.comparable_sha256 }, null, full ? 1 : 0));
process.exit(rep.outcome === "MATCH" ? 0 : 1);
