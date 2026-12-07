#!/usr/bin/env node
/**
 * Council of AI — Clean-Room Independent Class-1 Verifier for IETF SCITT Agent Action Capsule
 * (`draft-mih-scitt-agent-action-capsule-04/-05/-06`, format_version "4", CPB `jcs`)
 * + Bilateral Foreign-Object Verifier for `draft-templeman-scitt-measurement-capsule-01`.
 *
 * Node.js 18+ built-ins only (`node:crypto`, `node:fs`, `node:path`). Imports zero code from
 * `action-state-group/agent-action-capsule`. Uses a lossless RFC 8259 scanner/parser so JSON
 * floats (including `1.0`) and integers outside ±(2^53 - 1) are distinguished faithfully.
 */
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const MAX_SAFE_BIG = 9007199254740991n;
const MAX_NESTING_DEPTH = 128;
const MAX_PATH_FINDINGS = 64;
const MAX_PATH_CHARS = 256;

const FLOAT_TAG = Symbol("json_float");
const INT_TAG = Symbol("json_int");

const REQUIRED_FIELDS = [
  "spec_version",
  "format_version",
  "capsule_id",
  "action_id",
  "action_type",
  "operator",
  "developer",
  "timestamp",
];
const LOCAL_ONLY_FIELDS = new Set(["signature", "key_id"]);
const VALID_APPROVERS = new Set(["human", "policy", "counterparty"]);
const NEVER_DISPATCH = new Set([
  "blocked",
  "hitl_dispatched",
  "denied",
  "engine_failure",
  "deferred",
  "needs_decision",
  "expired",
  "escalated",
  "resolved",
]);
const EFFECT_MODE_RANK = { not_applicable: 0, dispatched_unconfirmed: 0, confirmed: 1 };
const ATTESTATION_RANK = { self_attested: 0, anchored: 1 };
const LEDGER_MODE_RANK = { standalone: 0, chained: 1, anchored: 2 };
const CROSS_PARTY_RUNG_RANK = { unilateral_fallback: 0, acknowledged_receipt: 1, full_bilateral: 2 };
const DOMAIN_VALUES = new Set(["action", "memory", "reasoning"]);
const PROVENANCE_VALUES = new Set(["gate", "runtime", "collector"]);
const PROVENANCE_MODES = new Set(["contemporaneous", "backfilled"]);
const TIME_RUNGS = new Set(["self_attested", "witnessed"]);

const SEEDED_REGISTRIES = {
  verdict_class: new Set([
    "blocked", "deferred", "denied", "engine_failure", "epoch_boundary",
    "errored", "escalated", "executed", "expired", "hitl_dispatched",
    "needs_decision", "resolved", "timeout",
  ]),
  "disposition.decision": new Set(["accept", "deferred", "needs_input", "reject"]),
  "effect.type": new Set(["inference_completion", "send_payment", "write_order"]),
  irreversibility_class: new Set(["one_way_consequential", "one_way_recoverable", "one_way_terminal", "two_way"]),
  effect_attestation: new Set(["gate_executed", "host_served_observed", "runtime_claimed"]),
  "chain.relation": new Set(["confirms", "duplicates", "epoch_opens", "follows", "supersedes"]),
  citation_purpose: new Set([
    "acted_on", "corroborates_source_time", "counterparty_half",
    "counterparty_inclusion", "ran_under", "responds_to",
  ]),
};

const REGISTRY_FIELDS = [
  ["verdict_class", ["disposition", "verdict_class"]],
  ["disposition.decision", ["disposition", "decision"]],
  ["effect.type", ["effect", "type"]],
  ["irreversibility_class", ["effect", "irreversibility_class"]],
  ["effect_attestation", ["effect", "effect_attestation"]],
  ["chain.relation", ["chain", "relation"]],
];

const STRING_MEMBERS = [
  ["disposition", "decision"],
  ["disposition", "verdict_class"],
  ["effect", "status"],
  ["effect", "type"],
  ["effect", "irreversibility_class"],
  ["effect", "effect_attestation"],
  ["effect", "external_ref"],
  ["chain", "relation"],
  ["cross_party", "correlator"],
  ["assurance", "effect_mode"],
  ["assurance", "attestation_mode"],
  ["assurance", "ledger_mode"],
  ["assurance", "cross_party_rung"],
  ["provenance_mode", "source_asserted_at"],
  ["provenance_mode", "import_batch"],
  ["provenance_mode", "imported_at"],
];

// Lossless RFC 8259 parser preserving exact integers (BigInt) vs floats (FLOAT_TAG)
export function parseLosslessJson(text) {
  let i = 0;
  const n = text.length;
  const skipWs = () => {
    while (i < n) {
      const c = text.charCodeAt(i);
      if (c === 0x20 || c === 0x09 || c === 0x0a || c === 0x0d) i++;
      else break;
    }
  };
  const parseString = () => {
    if (text[i] !== '"') throw new SyntaxError("Expected string");
    let start = i;
    i++;
    while (i < n) {
      const ch = text[i];
      if (ch === "\\") {
        i += 2;
      } else if (ch === '"') {
        i++;
        return JSON.parse(text.slice(start, i));
      } else {
        i++;
      }
    }
    throw new SyntaxError("Unterminated string");
  };
  const parseNumber = () => {
    const start = i;
    if (text[i] === "-") i++;
    if (i >= n) throw new SyntaxError("Invalid number");
    if (text[i] === "0") {
      i++;
    } else if (text[i] >= "1" && text[i] <= "9") {
      while (i < n && text[i] >= "0" && text[i] <= "9") i++;
    } else {
      throw new SyntaxError("Invalid number");
    }
    let isFloat = false;
    if (i < n && text[i] === ".") {
      isFloat = true;
      i++;
      if (i >= n || text[i] < "0" || text[i] > "9") throw new SyntaxError("Invalid fraction");
      while (i < n && text[i] >= "0" && text[i] <= "9") i++;
    }
    if (i < n && (text[i] === "e" || text[i] === "E")) {
      isFloat = true;
      i++;
      if (i < n && (text[i] === "+" || text[i] === "-")) i++;
      if (i >= n || text[i] < "0" || text[i] > "9") throw new SyntaxError("Invalid exponent");
      while (i < n && text[i] >= "0" && text[i] <= "9") i++;
    }
    const raw = text.slice(start, i);
    if (isFloat) return { [FLOAT_TAG]: raw };
    return { [INT_TAG]: BigInt(raw) };
  };
  const parseValue = (depth) => {
    skipWs();
    if (i >= n) throw new SyntaxError("Unexpected EOF");
    const ch = text[i];
    if (ch === '"') return parseString();
    if (ch === "{") {
      if (depth + 1 > MAX_NESTING_DEPTH) throw new RangeError("Nesting too deep");
      i++;
      skipWs();
      const obj = {};
      if (text[i] === "}") {
        i++;
        return obj;
      }
      while (true) {
        skipWs();
        const k = parseString();
        skipWs();
        if (text[i] !== ":") throw new SyntaxError("Expected ':'");
        i++;
        const v = parseValue(depth + 1);
        Object.defineProperty(obj, k, { value: v, enumerable: true, configurable: true, writable: true });
        skipWs();
        if (text[i] === ",") {
          i++;
        } else if (text[i] === "}") {
          i++;
          return obj;
        } else {
          throw new SyntaxError("Expected ',' or '}'");
        }
      }
    }
    if (ch === "[") {
      if (depth + 1 > MAX_NESTING_DEPTH) throw new RangeError("Nesting too deep");
      i++;
      skipWs();
      const arr = [];
      if (text[i] === "]") {
        i++;
        return arr;
      }
      while (true) {
        arr.push(parseValue(depth + 1));
        skipWs();
        if (text[i] === ",") {
          i++;
        } else if (text[i] === "]") {
          i++;
          return arr;
        } else {
          throw new SyntaxError("Expected ',' or ']'");
        }
      }
    }
    if (text.startsWith("true", i)) { i += 4; return true; }
    if (text.startsWith("false", i)) { i += 5; return false; }
    if (text.startsWith("null", i)) { i += 4; return null; }
    return parseNumber();
  };
  const result = parseValue(0);
  skipWs();
  if (i !== n) throw new SyntaxError("Trailing JSON tokens");
  return result;
}

const isPlainObj = (v) => v !== null && typeof v === "object" && !Array.isArray(v) && !(FLOAT_TAG in v) && !(INT_TAG in v);
const isFloatBox = (v) => v !== null && typeof v === "object" && FLOAT_TAG in v;
const isIntBox = (v) => v !== null && typeof v === "object" && INT_TAG in v;
const isUnsafeIntBox = (v) => isIntBox(v) && (v[INT_TAG] > MAX_SAFE_BIG || v[INT_TAG] < -MAX_SAFE_BIG);
const isHex64 = (v) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);

function jcsString(s) {
  let out = '"';
  for (let idx = 0; idx < s.length; idx++) {
    const code = s.charCodeAt(idx);
    const ch = s[idx];
    if (ch === '"') out += '\\"';
    else if (ch === "\\") out += "\\\\";
    else if (code === 0x08) out += "\\b";
    else if (code === 0x09) out += "\\t";
    else if (code === 0x0a) out += "\\n";
    else if (code === 0x0c) out += "\\f";
    else if (code === 0x0d) out += "\\r";
    else if (code < 0x20) out += `\\u${code.toString(16).padStart(4, "0")}`;
    else out += ch;
  }
  return out + '"';
}

function compareUtf16Units(a, b) {
  const len = Math.min(a.length, b.length);
  for (let i = 0; i < len; i++) {
    const diff = a.charCodeAt(i) - b.charCodeAt(i);
    if (diff !== 0) return diff;
  }
  return a.length - b.length;
}

function compareCodePointOrder(a, b) {
  const cpA = Array.from(a);
  const cpB = Array.from(b);
  const len = Math.min(cpA.length, cpB.length);
  for (let i = 0; i < len; i++) {
    const diff = cpA[i].codePointAt(0) - cpB[i].codePointAt(0);
    if (diff !== 0) return diff;
  }
  return cpA.length - cpB.length;
}

export function jcsSerialize(v) {
  if (v === null) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (typeof v === "string") return jcsString(v);
  if (isIntBox(v)) {
    if (isUnsafeIntBox(v)) throw new RangeError("unsafe_int");
    return v[INT_TAG] === 0n ? "0" : v[INT_TAG].toString(10);
  }
  if (isFloatBox(v)) throw new TypeError("float_in_digest");
  if (Array.isArray(v)) return `[${v.map(jcsSerialize).join(",")}]`;
  if (isPlainObj(v)) {
    const keys = Object.keys(v).sort(compareUtf16Units);
    return `{${keys.map((k) => `${jcsString(k)}:${jcsSerialize(v[k])}`).join(",")}}`;
  }
  throw new TypeError("Unsupported value");
}

const sha256Hex = (str) => createHash("sha256").update(Buffer.from(str, "utf8")).digest("hex");

function joinPath(steps) {
  let text = "";
  for (const step of steps) {
    const room = MAX_PATH_CHARS - text.length;
    const piece = typeof step === "number" ? `[${step}]` : (text ? "." : "") + step.slice(0, room + 1);
    if (piece.length > room) return text + piece.slice(0, room) + "...";
    text += piece;
  }
  return text || "<root>";
}

function numberPaths(rootVal, predicate) {
  const out = [];
  const childrenOf = (val) => {
    if (isPlainObj(val)) return Object.keys(val).sort(compareCodePointOrder).map((k) => [k, val[k]]);
    if (Array.isArray(val)) return val.map((item, idx) => [idx, item]);
    return null;
  };
  const rootKids = childrenOf(rootVal);
  if (!rootKids) {
    if (predicate(rootVal)) out.push(joinPath([]));
    return out;
  }
  const stack = [{ items: rootKids, index: 0 }];
  const steps = [];
  while (stack.length > 0) {
    const top = stack[stack.length - 1];
    if (top.index >= top.items.length) {
      stack.pop();
      if (steps.length > 0) steps.pop();
      continue;
    }
    const [step, child] = top.items[top.index++];
    const kids = childrenOf(child);
    if (kids !== null) {
      stack.push({ items: kids, index: 0 });
      steps.push(step);
    } else if (predicate(child)) {
      steps.push(step);
      out.push(joinPath(steps));
      steps.pop();
      if (out.length >= MAX_PATH_FINDINGS) break;
    }
  }
  return out;
}

function deriveEffectMode(effect) {
  if (!effect) return "not_applicable";
  const status = effect.status;
  if (status === "planned") return "not_applicable";
  if (status === "confirmed") return isHex64(effect.response_digest) ? "confirmed" : "dispatched_unconfirmed";
  return "dispatched_unconfirmed";
}

function deriveCrossPartyRung(cp) {
  if (!cp) return null;
  if (!isHex64(cp.counterparty_ref) || typeof cp.correlator !== "string" || cp.correlator.length === 0) {
    return "unilateral_fallback";
  }
  return cp.substantive === true ? "full_bilateral" : "acknowledged_receipt";
}

function retentionFindings(retention, path) {
  if (!isPlainObj(retention)) {
    return [{ check: 1, code: "field_not_object", detail: `${path} MUST be a JSON object when present (§5.5.5)`, severity: "error" }];
  }
  const findings = [];
  for (const fld of ["declarant", "retained_until", "not_retained_after"]) {
    const val = retention[fld];
    if (fld === "declarant" && (val === undefined || val === null)) {
      findings.push({ check: 1, code: "missing_required_field", detail: `${path}.declarant is REQUIRED (§5.5.5)`, severity: "error" });
    } else if (fld in retention && typeof val !== "string") {
      findings.push({ check: 1, code: "field_not_string", detail: `${path}.${fld} MUST be a string when present (§5.5.5)`, severity: "error" });
    }
  }
  if (!("retained_until" in retention) && !("not_retained_after" in retention)) {
    findings.push({ check: 1, code: "retention_empty", detail: `${path} MUST carry retained_until or not_retained_after (§5.5.5)`, severity: "error" });
  }
  return findings;
}

function referenceFindings(capsule) {
  if (capsule.format_version !== "4" || !("references" in capsule)) return [];
  const raw = capsule.references;
  if (!Array.isArray(raw)) {
    return [{ check: 1, code: "references_malformed", detail: "references MUST be an array (§5.5.5)", severity: "error" }];
  }
  const findings = [];
  const chain = isPlainObj(capsule.chain) ? capsule.chain : null;
  const parent = chain ? chain.parent_capsule_id : null;
  for (let idx = 0; idx < raw.length; idx++) {
    const path = `references[${idx}]`;
    const ref = raw[idx];
    if (!isPlainObj(ref)) {
      findings.push({ check: 1, code: "reference_malformed", detail: `${path} MUST be an object (§5.5.5)`, severity: "error" });
      continue;
    }
    for (const fld of ["type", "digest_alg", "digest"]) {
      if (typeof ref[fld] !== "string" || ref[fld].length === 0) {
        findings.push({ check: 1, code: "reference_malformed", detail: `${path}.${fld} MUST be a non-empty string (§5.5.5)`, severity: "error" });
      }
    }
    if (ref.type === "agent-action-capsule" && ref.digest_alg === "SHA-256") {
      if (typeof ref.digest === "string" && ref.digest !== "" && !isHex64(ref.digest)) {
        findings.push({ check: 1, code: "reference_malformed", detail: `${path}.digest MUST be an AAC Capsule ID for agent-action-capsule/SHA-256 (§5.5.5)`, severity: "error" });
      }
      if (typeof parent === "string" && parent !== "" && ref.digest === parent) {
        findings.push({ check: 6, code: "reference_duplicates_chain_parent", detail: `${path} duplicates chain.parent_capsule_id (§5.5.5)`, severity: "error" });
      }
    }
    if ("citation_purpose" in ref) {
      const p = ref.citation_purpose;
      if (typeof p !== "string" || p.length === 0) {
        findings.push({ check: 1, code: "reference_malformed", detail: `${path}.citation_purpose MUST be a non-empty string (§5.5.5)`, severity: "error" });
      } else if (!SEEDED_REGISTRIES.citation_purpose.has(p)) {
        findings.push({ check: 8, code: "unknown_registry_value", detail: `${path}.citation_purpose is not seeded; informational, not rejected (§12)`, severity: "info" });
      }
    }
    if ("retention" in ref) findings.push(...retentionFindings(ref.retention, `${path}.retention`));
    if ("log_coordinates" in ref) {
      const lc = ref.log_coordinates;
      if (!isPlainObj(lc)) {
        findings.push({ check: 1, code: "reference_log_coordinates_malformed", detail: `${path}.log_coordinates MUST be an object (§5.5.5)`, severity: "error" });
        continue;
      }
      for (const fld of ["log_id", "leaf_index", "inclusion_proof"]) {
        if (!(fld in lc) || lc[fld] === null) {
          findings.push({ check: 1, code: "reference_log_coordinates_malformed", detail: `${path}.log_coordinates requires ${fld} (§5.5.5)`, severity: "error" });
        }
      }
    }
  }
  return findings;
}

export function verifyCapsule(capsule, storeIds = null) {
  const findings = [];
  if (!isPlainObj(capsule)) {
    findings.push({ check: 1, code: "not_an_object", detail: "Capsule is not a JSON object", severity: "error" });
    return { ok: false, findings, derived: {}, capsule_id_recomputed: null, preimage: null };
  }

  const effect = isPlainObj(capsule.effect) ? capsule.effect : null;
  const disposition = isPlainObj(capsule.disposition) ? capsule.disposition : null;
  const chain = isPlainObj(capsule.chain) ? capsule.chain : null;
  const crossParty = isPlainObj(capsule.cross_party) ? capsule.cross_party : null;

  const refByCheck = new Map();
  for (const f of referenceFindings(capsule)) {
    if (!refByCheck.has(f.check)) refByCheck.set(f.check, []);
    refByCheck.get(f.check).push(f);
  }

  // Check 1
  for (const fld of REQUIRED_FIELDS) {
    if (!(fld in capsule)) {
      findings.push({ check: 1, code: "missing_required_field", detail: `${fld} is REQUIRED (§5.1)`, severity: "error" });
    } else if (typeof capsule[fld] !== "string") {
      findings.push({ check: 1, code: "field_not_string", detail: `${fld} MUST be a string (§5.1)`, severity: "error" });
    }
  }
  const cid = capsule.capsule_id;
  const carriedId = isHex64(cid) ? cid : null;
  if (cid !== undefined && cid !== null && carriedId === null) {
    findings.push({ check: 1, code: "capsule_id_malformed", detail: "capsule_id MUST be 64 lowercase hex (§5.1)", severity: "error" });
  }
  const at = capsule.action_type;
  if (at !== undefined && at !== null && at !== "fyi" && at !== "decide") {
    findings.push({ check: 1, code: "action_type_invalid", detail: "action_type MUST be 'fyi' or 'decide' (§5.1)", severity: "error" });
  }
  const fv = capsule.format_version;
  if (typeof fv === "string" && fv !== "4") {
    findings.push({ check: 1, code: "unsupported_format_version", detail: `format_version '${fv}' is not supported; expected "4" (§5.1)`, severity: "error" });
  } else if (fv === "4") {
    if (!("canonicalization_id" in capsule)) {
      findings.push({ check: 1, code: "canonicalization_id_missing", detail: "format_version '4' REQUIRES canonicalization_id='jcs' (§5.1)", severity: "error" });
    } else if (typeof capsule.canonicalization_id !== "string") {
      findings.push({ check: 1, code: "canonicalization_id_not_string", detail: "canonicalization_id MUST be a string (§5.1)", severity: "error" });
    } else if (capsule.canonicalization_id !== "jcs") {
      findings.push({ check: 1, code: "canonicalization_profile_mismatch", detail: "format_version '4' REQUIRES canonicalization_id='jcs' (§5.1)", severity: "error" });
    }
  }
  for (const fld of ["effect", "assurance", "disposition", "chain", "cross_party", "self_reported_reasoning", "provenance_mode"]) {
    if (fld in capsule && !isPlainObj(capsule[fld])) {
      findings.push({ check: 1, code: "block_not_object", detail: `${fld} MUST be a JSON object when present`, severity: "error" });
    }
  }
  for (const fld of ["domain", "provenance"]) {
    if (fld in capsule && typeof capsule[fld] !== "string") {
      findings.push({ check: 1, code: `${fld}_not_string`, detail: `${fld} MUST be a string when present (§-02)`, severity: "error" });
    }
  }
  if ("constraints" in capsule && !Array.isArray(capsule.constraints)) {
    findings.push({ check: 1, code: "constraints_not_array", detail: "constraints MUST be an array when present (§8.1)", severity: "error" });
  }
  for (const p of numberPaths(capsule, isFloatBox)) {
    findings.push({ check: 1, code: "float_in_digest_field", detail: `floating-point value at ${p}; §5.1 forbids it`, severity: "error" });
  }
  for (const p of numberPaths(capsule, isUnsafeIntBox)) {
    findings.push({ check: 1, code: "unsafe_integer_in_digest_field", detail: `integer outside the JS-safe range (+/-9007199254740991) at ${p}`, severity: "error" });
  }
  if (disposition) {
    const approver = disposition.approver;
    if (approver === undefined || approver === null) {
      findings.push({ check: 1, code: "missing_required_field", detail: "disposition.approver is REQUIRED (§5.4)", severity: "error" });
    } else if (typeof approver !== "string") {
      findings.push({ check: 1, code: "field_not_string", detail: "disposition.approver MUST be a string (§5.4)", severity: "error" });
    } else if (!VALID_APPROVERS.has(approver)) {
      findings.push({ check: 1, code: "approver_invalid", detail: "disposition.approver invalid (§5.4)", severity: "error" });
    }
    if (!("decision" in disposition)) {
      findings.push({ check: 1, code: "missing_required_field", detail: "disposition.decision is REQUIRED (§5.4)", severity: "error" });
    }
    const hd = disposition.human_disposed;
    if (typeof hd !== "boolean") {
      findings.push({ check: 1, code: "field_not_bool", detail: "disposition.human_disposed is REQUIRED and boolean (§5.4)", severity: "error" });
    } else if (hd && approver !== "human") {
      findings.push({ check: null, code: "dishonest_human_disposed", detail: "human_disposed=true with non-human approver (§5.4)", severity: "warning" });
    }
  }
  if ("epoch_id" in capsule && typeof capsule.epoch_id !== "string") {
    findings.push({ check: 1, code: "field_not_string", detail: "epoch_id MUST be a string when present (§5.1)", severity: "error" });
  }
  for (const [block, member] of STRING_MEMBERS) {
    const blk = isPlainObj(capsule[block]) ? capsule[block] : null;
    if (blk && member in blk && typeof blk[member] !== "string") {
      findings.push({ check: 1, code: "field_not_string", detail: `${block}.${member} MUST be a string when present (§6 check 1)`, severity: "error" });
    }
  }
  findings.push(...(refByCheck.get(1) || []));

  // Check 2
  let recomputed = null;
  let preimage = null;
  if (carriedId !== null && fv === "4" && capsule.canonicalization_id === "jcs") {
    try {
      const stripped = {};
      for (const k of Object.keys(capsule)) {
        if (k !== "capsule_id" && !LOCAL_ONLY_FIELDS.has(k)) stripped[k] = capsule[k];
      }
      preimage = jcsSerialize(stripped);
      recomputed = sha256Hex(preimage);
      if (recomputed !== carriedId) {
        findings.push({ check: 2, code: "capsule_id_mismatch", detail: `recomputed ${recomputed} != carried ${carriedId}`, severity: "error" });
      }
    } catch (err) {
      if (err.message !== "float_in_digest" && err.message !== "unsafe_int") {
        findings.push({ check: 2, code: "capsule_id_uncomputable", detail: String(err), severity: "error" });
      }
    }
  }

  // Check 3
  if (effect && effect.status === "confirmed" && !isHex64(effect.response_digest)) {
    findings.push({ check: 3, code: "confirmed_without_response", detail: "effect.status 'confirmed' requires 64-hex response_digest (§5.2)", severity: "error" });
  }
  const effectMode = deriveEffectMode(effect);

  // Check 4
  const vc = disposition ? disposition.verdict_class : null;
  if (typeof vc === "string" && NEVER_DISPATCH.has(vc) && effectMode !== "not_applicable") {
    findings.push({ check: 4, code: "verdict_effect_conflict", detail: "verdict_class conflicts with derived effect_mode (§5.4.2)", severity: "error" });
  }

  // Check 5
  const ea = effect ? effect.effect_attestation : undefined;
  if (effectMode === "confirmed" || effectMode === "dispatched_unconfirmed") {
    if (ea === undefined || ea === null) {
      findings.push({ check: 5, code: "effect_attestation_missing", detail: "effect_attestation REQUIRED (§5.2)", severity: "error" });
    }
  } else if (ea !== undefined && ea !== null) {
    findings.push({ check: 5, code: "effect_attestation_present", detail: "effect_attestation MUST be absent for not_applicable (§5.2)", severity: "error" });
  }

  // Check 6
  if (chain) {
    const parent = chain.parent_capsule_id;
    if (!isHex64(parent)) {
      findings.push({ check: 6, code: "chain_parent_malformed", detail: "chain.parent_capsule_id MUST be 64-hex (§5.4.4)", severity: "error" });
    }
    if (!("relation" in chain)) {
      findings.push({ check: 6, code: "missing_required_field", detail: "chain.relation REQUIRED (§5.4.4)", severity: "error" });
    }
    if (storeIds === null) {
      findings.push({ check: 6, code: "chain_check_store_level", detail: "store-level chain check not run without store (§6)", severity: "info" });
    } else if (typeof parent === "string" && !storeIds.has(parent)) {
      findings.push({ check: 6, code: "chain_parent_missing", detail: `parent ${parent} missing`, severity: "error" });
    }
  }
  findings.push(...(refByCheck.get(6) || []));

  // Check 7
  const derived = {
    effect_mode: effectMode,
    attestation_mode: "self_attested",
    ledger_mode: chain ? "chained" : "standalone",
  };
  if (crossParty) derived.cross_party_rung = deriveCrossPartyRung(crossParty);
  const stated = isPlainObj(capsule.assurance) ? capsule.assurance : null;
  if (stated) {
    if (typeof stated.effect_mode === "string" && stated.effect_mode in EFFECT_MODE_RANK && EFFECT_MODE_RANK[stated.effect_mode] > (EFFECT_MODE_RANK[effectMode] ?? 0)) {
      findings.push({ check: 7, code: "assurance_overclaim", detail: "effect_mode overclaim", severity: "error" });
    }
    if (typeof stated.attestation_mode === "string" && stated.attestation_mode in ATTESTATION_RANK && ATTESTATION_RANK[stated.attestation_mode] > ATTESTATION_RANK[derived.attestation_mode]) {
      findings.push({ check: 7, code: "assurance_overclaim", detail: "attestation_mode overclaim", severity: "info" });
    }
    if (typeof stated.ledger_mode === "string" && stated.ledger_mode in LEDGER_MODE_RANK && LEDGER_MODE_RANK[stated.ledger_mode] > LEDGER_MODE_RANK[derived.ledger_mode]) {
      findings.push({ check: 7, code: "assurance_overclaim", detail: "ledger_mode overclaim", severity: "info" });
    }
    const derivedCpRank = CROSS_PARTY_RUNG_RANK[derived.cross_party_rung] ?? 0;
    if (typeof stated.cross_party_rung === "string" && stated.cross_party_rung in CROSS_PARTY_RUNG_RANK && CROSS_PARTY_RUNG_RANK[stated.cross_party_rung] > derivedCpRank) {
      findings.push({ check: 7, code: "assurance_overclaim", detail: "cross_party_rung overclaim", severity: "info" });
    }
  }

  // Check 8
  for (const [regName, [blkName, memName]] of REGISTRY_FIELDS) {
    const blk = isPlainObj(capsule[blkName]) ? capsule[blkName] : null;
    if (!blk) continue;
    const val = blk[memName];
    if (typeof val !== "string") continue;
    if (!SEEDED_REGISTRIES[regName].has(val)) {
      findings.push({ check: 8, code: "unknown_registry_value", detail: `${blkName}.${memName} unknown`, severity: "info" });
      if (regName === "effect_attestation") {
        findings.push({ check: 8, code: "effect_attestation_graded_floor", detail: "graded floor runtime_claimed", severity: "info" });
      }
    }
  }
  findings.push(...(refByCheck.get(8) || []));

  // Check 9: provenance_mode
  const pm = isPlainObj(capsule.provenance_mode) ? capsule.provenance_mode : null;
  if (pm) {
    const mode = pm.mode;
    if (typeof mode !== "string" || !PROVENANCE_MODES.has(mode)) {
      findings.push({ check: 9, code: "provenance_mode_invalid", detail: "provenance_mode.mode invalid", severity: "error" });
    } else {
      derived.provenance_mode = mode;
    }
    if (mode === "backfilled") {
      for (const req of ["source_ref", "source_asserted_at", "import_batch", "imported_at"]) {
        if (!(req in pm) || pm[req] === null || pm[req] === "") {
          findings.push({ check: 9, code: "provenance_mode_missing_required_field", detail: `missing ${req}`, severity: "error" });
        }
      }
      if ("source_ref" in pm) {
        if (isPlainObj(pm.source_ref)) {
          for (const req of ["type", "digest_alg", "digest"]) {
            if (typeof pm.source_ref[req] !== "string" || pm.source_ref[req].length === 0) {
              findings.push({ check: 9, code: "provenance_mode_source_ref_malformed", detail: `source_ref.${req}`, severity: "error" });
            }
          }
        } else {
          findings.push({ check: 9, code: "provenance_mode_source_ref_malformed", detail: "source_ref not object", severity: "error" });
        }
      }
      if (typeof pm.imported_at === "string" && typeof pm.source_asserted_at === "string" && pm.imported_at === pm.source_asserted_at) {
        findings.push({ check: 9, code: "provenance_time_laundering_shape", detail: "imported_at == source_asserted_at", severity: "error" });
      }
      let tr = pm.time_rung;
      if (tr !== undefined && tr !== null && (typeof tr !== "string" || !TIME_RUNGS.has(tr))) {
        findings.push({ check: 9, code: "provenance_mode_invalid", detail: "time_rung invalid", severity: "error" });
        tr = null;
      }
      let hasCorrob = false;
      if (Array.isArray(capsule.references)) {
        for (const r of capsule.references) {
          if (isPlainObj(r) && r.citation_purpose === "corroborates_source_time" &&
              typeof r.type === "string" && r.type && typeof r.digest_alg === "string" && r.digest_alg &&
              typeof r.digest === "string" && r.digest) {
            hasCorrob = true;
            break;
          }
        }
      }
      if (tr === "witnessed" && !hasCorrob) {
        findings.push({ check: 9, code: "provenance_time_rung_overclaim", detail: "witnessed without corroboration", severity: "error" });
      }
      derived.provenance_time_rung = hasCorrob ? "witnessed" : "self_attested";
    } else if (mode === "contemporaneous") {
      const orphaned = ["source_ref", "source_asserted_at", "import_batch", "imported_at", "time_rung"].filter(
        (f) => f in pm && pm[f] !== null && pm[f] !== undefined
      );
      if (orphaned.length > 0) {
        findings.push({ check: 9, code: "provenance_mode_invalid", detail: "orphaned backfilled fields", severity: "error" });
      }
    }
  }

  if (typeof capsule.domain === "string" && !DOMAIN_VALUES.has(capsule.domain) && !capsule.domain.startsWith("x-")) {
    findings.push({ check: null, code: "domain_unknown_value", detail: "domain unknown", severity: "info" });
  }
  if (typeof capsule.provenance === "string" && !PROVENANCE_VALUES.has(capsule.provenance) && !capsule.provenance.startsWith("x-")) {
    findings.push({ check: null, code: "provenance_unknown_value", detail: "provenance unknown", severity: "info" });
  }

  const ok = !findings.some((f) => f.severity === "error");
  return { ok, findings, derived, capsule_id_recomputed: recomputed, preimage };
}

export function verifyStore(capsules) {
  const storeIds = new Set(
    capsules.filter((c) => isPlainObj(c) && typeof c.capsule_id === "string").map((c) => c.capsule_id)
  );
  const results = capsules.map((c) => verifyCapsule(c, storeIds));
  const seenParent = new Set();
  const byId = new Map();
  for (const c of capsules) {
    if (isPlainObj(c) && typeof c.capsule_id === "string") byId.set(c.capsule_id, c);
  }
  for (let i = 0; i < capsules.length; i++) {
    const c = capsules[i];
    if (!isPlainObj(c) || !isPlainObj(c.chain)) continue;
    const rel = c.chain.relation;
    const parent = c.chain.parent_capsule_id;
    if (rel === "supersedes" && typeof parent === "string") {
      if (seenParent.has(parent)) {
        results[i].findings.push({ check: 6, code: "concurrent_supersedes", detail: "later supersedes", severity: "info" });
      } else {
        seenParent.add(parent);
      }
    }
    if (rel === "duplicates" && typeof parent === "string") {
      results[i].findings.push({ check: 9, code: "duplicate_collapsed", detail: "duplicate collapsed", severity: "info" });
      const pObj = byId.get(parent);
      if (pObj && isPlainObj(pObj.provenance_mode) && pObj.provenance_mode.mode === "backfilled") {
        results[i].findings.push({ check: 9, code: "duplicate_parent_not_contemporaneous", detail: "parent backfilled", severity: "info" });
      }
    }
  }
  return results;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const vecDir = resolve(process.argv[2] || "/Users/iokfarm/workspace_for_ai/clawd-workspace/agent-action-capsule-v0.19.0/vectors/capsule");
  const outPath = process.argv[3] ? resolve(process.argv[3]) : null;
  const dirs = readdirSync(vecDir, { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name).sort();
  let passed = 0;
  let failed = 0;
  let breakOneByteRejected = 0;
  const computedIds = new Map();
  const caseReceipts = [];

  for (const name of dirs) {
    const rawIn = readFileSync(join(vecDir, name, "input.json"), "utf8");
    const expected = JSON.parse(readFileSync(join(vecDir, name, "expected.json"), "utf8"));
    let parsed;
    try {
      parsed = parseLosslessJson(rawIn);
    } catch {
      parsed = null;
    }

    let okMatch = false;
    const sameObj = (a, b) => {
      if (!a || !b) return false;
      const ka = Object.keys(a).sort();
      const kb = Object.keys(b).sort();
      return JSON.stringify(ka) === JSON.stringify(kb) && ka.every((k) => a[k] === b[k]);
    };
    if (isPlainObj(parsed) && Array.isArray(parsed.ledger) && Array.isArray(expected.results)) {
      const gotList = verifyStore(parsed.ledger);
      okMatch = gotList.length === expected.results.length && gotList.every((got, idx) => {
        const exp = expected.results[idx];
        const codesGot = got.findings.map((f) => `${f.severity}:${f.check ?? "none"}:${f.code}`);
        const codesExp = exp.findings.map((f) => `${f.severity}:${f.check ?? "none"}:${f.code}`);
        return got.ok === exp.ok &&
          got.capsule_id_recomputed === (exp.capsule_id_recomputed ?? null) &&
          JSON.stringify(codesGot) === JSON.stringify(codesExp) &&
          (!exp.derived || sameObj(got.derived, exp.derived));
      });
      caseReceipts.push({ case: name, mode: "store", entries: gotList.length, match: okMatch });
    } else {
      const got = verifyCapsule(parsed);
      computedIds.set(name, got.capsule_id_recomputed);
      const codesGot = got.findings.map((f) => `${f.severity}:${f.check ?? "none"}:${f.code}`);
      const codesExp = (expected.findings || []).map((f) => `${f.severity}:${f.check ?? "none"}:${f.code}`);
      const preimageOk = !expected.canonical_preimages?.capsule_id || got.preimage === expected.canonical_preimages.capsule_id;
      const derivedOk = !expected.derived || sameObj(got.derived, expected.derived);
      okMatch = got.ok === expected.ok &&
        got.capsule_id_recomputed === (expected.capsule_id_recomputed ?? null) &&
        JSON.stringify(codesGot) === JSON.stringify(codesExp) &&
        preimageOk &&
        derivedOk;

      // --break-one-byte negative control on every positive single-capsule vector
      if (expected.ok && isPlainObj(parsed) && typeof parsed.capsule_id === "string") {
        const flipped = (parsed.capsule_id[0] === "0" ? "1" : "0") + parsed.capsule_id.slice(1);
        const mutated = { ...parsed, capsule_id: flipped };
        const mutRes = verifyCapsule(mutated);
        if (!mutRes.ok && mutRes.findings.some((f) => f.code === "capsule_id_mismatch")) {
          breakOneByteRejected++;
        } else {
          okMatch = false;
        }
      }
      caseReceipts.push({
        case: name,
        mode: "single",
        ok: got.ok,
        capsule_id_recomputed: got.capsule_id_recomputed,
        match: okMatch,
      });
    }

    if (okMatch) {
      passed++;
    } else {
      failed++;
      console.error(`MISMATCH on ${name}`);
    }
  }

  // Also check same_capsule_id_as invariants
  for (const name of dirs) {
    const expected = JSON.parse(readFileSync(join(vecDir, name, "expected.json"), "utf8"));
    if (expected.same_capsule_id_as) {
      if (computedIds.get(name) !== computedIds.get(expected.same_capsule_id_as)) {
        failed++;
        console.error(`same_capsule_id_as mismatch on ${name}`);
      }
    }
  }

  const summary = {
    verifier: "csoai-aac-class1-cleanroom-node/1.0.0",
    spec_target: "draft-mih-scitt-agent-action-capsule-05 (v0.19.0 Class-1 conformance corpus)",
    total_cases: dirs.length,
    passed,
    failed,
    break_one_byte_positive_controls_rejected: breakOneByteRejected,
    all_passed: failed === 0,
  };
  if (outPath) {
    writeFileSync(outPath, JSON.stringify({ ...summary, cases: caseReceipts }, null, 2) + "\n");
  }
  console.log(JSON.stringify(summary, null, 2));
  process.exitCode = failed === 0 ? 0 : 1;
}
