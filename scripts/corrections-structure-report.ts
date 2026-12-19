// Prints the structured-field coverage of the corrections ledger, and any problems, as JSON.
//
//   npx tsx scripts/corrections-structure-report.ts
//
// Reads the ledger from source (functions/api/corrections.ts), the same object GET /api/corrections
// serves. Computes; stores nothing; signs nothing. Exit code 1 if any entry has a structural problem.
// The rules are in functions/_lib/corrections-structure.ts.
import { LEDGER } from "../functions/api/corrections";
import {
  ledgerStructureProblems,
  structureCoverage,
  type StructureEntry,
} from "../functions/_lib/corrections-structure";

const entries = (LEDGER as unknown as { corrections: StructureEntry[] }).corrections;
const problems = ledgerStructureProblems(entries);
console.log(JSON.stringify({ coverage: structureCoverage(entries), problems }, null, 2));
process.exit(problems.length ? 1 : 0);
