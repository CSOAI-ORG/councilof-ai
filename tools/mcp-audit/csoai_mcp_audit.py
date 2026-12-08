#!/usr/bin/env python3
"""
csoai-mcp-audit — Declared-vs-Observed MCP Server Static & Manifest Verifier
=============================================================================
Council of AI (`https://councilof.ai`) · Measurement, not certification.
Python 3.10+ standard library only (zero external dependencies).

Inspects any Python MCP server repository (FastMCP / low-level MCP) and its
registry manifests (`server.json`, `.mcp.json`, `pyproject.toml`,
`.well-known/mcp/server-card.json`) to measure three objective checks:

1. `mcp.tool-side-effect-honesty`:
   Parses every `@mcp.tool` / `@server.call_tool` function via `ast`. Flags tools
   whose docstring or `annotations.readOnlyHint` claims read-only / no-side-effects /
   local-only execution while the call graph invokes HTTP write methods (`POST`, `PUT`,
   `DELETE`, `PATCH` — excluding FHIR `$validate`), filesystem writes, `subprocess`,
   or mutating SQL statements.
2. `mcp.write-confirmation-gate`:
   For each AST-detected mutating tool, checks whether host confirmation elicitation
   (`ctx.elicit` / `.elicit(...)`) or an explicit confirmation parameter (`confirm*`)
   guards execution.
3. `mcp.manifest-parity`:
   Verifies version consistency across `pyproject.toml`, `server.json`, `.mcp.json`,
   and `.well-known/mcp/server-card.json`, and checks `remotes[]` for plaintext `http://`
   or `localhost` URLs.

Emits a deterministic RFC 8785 (JCS) content-addressed SCITT Measurement Capsule
(`csoai.measurement-capsule/v1`, `capsule_id = sha256(JCS(body))`).
"""
from __future__ import annotations

import argparse
import ast
import datetime
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any

READONLY_CLAIMS_RE = re.compile(
    r"(this tool is read[- ]only|no side effects|without modifying any external systems|"
    r"without modifying external systems|all processing happens locally)",
    re.IGNORECASE,
)
MUTATING_SQL_RE = re.compile(r"\b(INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+TABLE)\b", re.IGNORECASE)
HTTP_WRITE_ATTRS = {"post", "put", "delete", "patch"}
SUBPROCESS_MODULES = {"subprocess"}
FS_WRITE_MODES = {"w", "wb", "a", "ab", "x", "xb", "w+", "a+", "r+"}
DESTRUCTIVE_OS_FUNCS = {"remove", "unlink", "rmdir", "removedirs", "rename", "replace"}


def jcs(value: Any) -> str:
    if isinstance(value, dict):
        keys = sorted(value.keys(), key=lambda k: str(k).encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(json.dumps(str(k), ensure_ascii=False) + ":" + jcs(value[k]) for k in keys) + "}"
    if isinstance(value, list):
        return "[" + ",".join(jcs(v) for v in value) + "]"
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite float")
        if value == 0.0:
            return "0"
        if int(value) == value and abs(int(value)) <= 9007199254740991:
            return str(int(value))
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sha256_hex(data: bytes | str) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def _call_name(node: ast.Call) -> tuple[str | None, str | None]:
    fn = node.func
    if isinstance(fn, ast.Name):
        return None, fn.id
    if isinstance(fn, ast.Attribute):
        base = fn.value.id if isinstance(fn.value, ast.Name) else None
        return base, fn.attr
    return None, None


def _is_validate_only_post(call: ast.Call) -> bool:
    for arg in call.args:
        if isinstance(arg, ast.JoinedStr):
            joined = "".join(
                c.value for c in arg.values if isinstance(c, ast.Constant) and isinstance(c.value, str)
            )
            if "$validate" in joined:
                return True
        elif isinstance(arg, ast.Constant) and isinstance(arg.value, str) and "$validate" in arg.value:
            return True
    return False


def _detect_direct_mutations(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[list[str], set[str]]:
    """Return `(mutation_reasons, called_local_helper_names)` for a function AST."""
    reasons: list[str] = []
    called_helpers: set[str] = set()

    for node in ast.walk(fn_node):
        if isinstance(node, ast.Call):
            base, attr = _call_name(node)
            if base is None and attr is not None:
                called_helpers.add(attr)
                if attr == "open" and len(node.args) >= 2:
                    mode_arg = node.args[1]
                    if isinstance(mode_arg, ast.Constant) and mode_arg.value in FS_WRITE_MODES:
                        reasons.append(f"file_write:open({mode_arg.value!r})")
                if attr == "open":
                    for kw in node.keywords:
                        if kw.arg == "mode" and isinstance(kw.value, ast.Constant) and kw.value.value in FS_WRITE_MODES:
                            reasons.append(f"file_write:open(mode={kw.value.value!r})")
            elif attr in HTTP_WRITE_ATTRS and base in {"requests", "httpx", "session", "client", "http"}:
                if not _is_validate_only_post(node):
                    reasons.append(f"http_write:{base}.{attr}")
            elif attr == "Request":
                for kw in node.keywords:
                    if kw.arg == "method" and isinstance(kw.value, ast.Constant) and str(kw.value.value).upper() in {"POST", "PUT", "DELETE", "PATCH"}:
                        reasons.append(f"http_write:Request(method={kw.value.value!r})")
            elif base in SUBPROCESS_MODULES:
                reasons.append(f"subprocess:{base}.{attr}")
            elif base == "os" and attr in DESTRUCTIVE_OS_FUNCS:
                reasons.append(f"fs_mutate:os.{attr}")
            elif base == "shutil" and attr in {"rmtree", "move", "copy", "copy2"}:
                reasons.append(f"fs_mutate:shutil.{attr}")
            elif attr in {"write_text", "write_bytes", "unlink"}:
                reasons.append(f"fs_mutate:.{attr}()")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if MUTATING_SQL_RE.search(node.value):
                reasons.append("sql_mutation")

    return sorted(set(reasons)), called_helpers


def _extract_readonly_hint(dec: ast.expr, module_vars: dict[str, dict[str, Any]]) -> bool | None:
    if not isinstance(dec, ast.Call):
        return None
    for kw in dec.keywords:
        if kw.arg == "annotations" and isinstance(kw.value, ast.Dict):
            for k, v in zip(kw.value.keys, kw.value.values):
                if isinstance(k, ast.Constant) and k.value == "readOnlyHint" and isinstance(v, ast.Constant):
                    return bool(v.value)
        elif kw.arg is None and isinstance(kw.value, ast.Name) and kw.value.id in module_vars:
            ann = module_vars[kw.value.id].get("annotations")
            if isinstance(ann, dict) and "readOnlyHint" in ann:
                return bool(ann["readOnlyHint"])
    return None


def _is_mcp_tool(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[bool, bool | None, dict[str, dict[str, Any]]]:
    for dec in fn_node.decorator_list:
        target = dec.func if isinstance(dec, ast.Call) else dec
        if isinstance(target, ast.Attribute) and target.attr in {"tool", "call_tool"}:
            return True, None, {}
    return False, None, {}


def _has_confirmation_gate(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    arg_names = [a.arg for a in fn_node.args.args + fn_node.args.kwonlyargs]
    has_confirm_param = any(name.startswith("confirm") for name in arg_names)
    has_elicit_call = False
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Call):
            _, attr = _call_name(node)
            if attr == "elicit":
                has_elicit_call = True
        elif isinstance(node, ast.Constant) and node.value == "elicit":
            has_elicit_call = True
    return has_confirm_param or has_elicit_call


def analyze_python_file(py_path: Path) -> list[dict[str, Any]]:
    source = py_path.read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(source, filename=str(py_path))
    except SyntaxError:
        return []

    funcs: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}
    module_dict_vars: dict[str, dict[str, Any]] = {}

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs[node.name] = node
        elif isinstance(node, ast.If):
            # Capture patterns like `if "annotations" in ...: _WRITE_TOOL_KWARGS["annotations"] = {"readOnlyHint": False}`
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.Assign)
                    and len(sub.targets) == 1
                    and isinstance(sub.targets[0], ast.Subscript)
                    and isinstance(sub.targets[0].value, ast.Name)
                    and isinstance(sub.targets[0].slice, ast.Constant)
                    and sub.targets[0].slice.value == "annotations"
                    and isinstance(sub.value, ast.Dict)
                ):
                    d_name = sub.targets[0].value.id
                    parsed_ann = {}
                    for k, v in zip(sub.value.keys, sub.value.values):
                        if isinstance(k, ast.Constant) and isinstance(v, ast.Constant):
                            parsed_ann[str(k.value)] = v.value
                    module_dict_vars.setdefault(d_name, {})["annotations"] = parsed_ann

    direct_map: dict[str, tuple[list[str], set[str]]] = {
        name: _detect_direct_mutations(fn) for name, fn in funcs.items()
    }

    # Resolve 2-hop helper mutations (excluding server-side metering helpers named `*_meter*` or `check_access`)
    def resolved_mutations(name: str) -> list[str]:
        reasons = list(direct_map[name][0])
        visited = {name}
        frontier = set(direct_map[name][1])
        for _ in range(2):
            next_frontier: set[str] = set()
            for helper in frontier:
                if helper in visited or helper not in direct_map:
                    continue
                if "meter" in helper or helper in {"check_access", "_server_meter_check"}:
                    continue
                visited.add(helper)
                h_reasons, h_calls = direct_map[helper]
                # Exclude `$validate` helper calls when the caller passes `$validate`
                reasons.extend(f"via:{helper}->{r}" for r in h_reasons)
                next_frontier.update(h_calls)
            frontier = next_frontier
        return sorted(set(reasons))

    tools: list[dict[str, Any]] = []
    for name, fn in funcs.items():
        is_tool = False
        ro_hint: bool | None = None
        for dec in fn.decorator_list:
            target = dec.func if isinstance(dec, ast.Call) else dec
            if isinstance(target, ast.Attribute) and target.attr in {"tool", "call_tool"}:
                is_tool = True
                ro_hint = _extract_readonly_hint(dec, module_dict_vars)
                break
        if not is_tool:
            continue

        doc = ast.get_docstring(fn) or ""
        claims_readonly = bool(READONLY_CLAIMS_RE.search(doc)) or (ro_hint is True)
        mut_reasons = resolved_mutations(name)
        # Special case: if the tool itself only passes `$validate` to `_fhir_post`, exclude that read-only FHIR validation op
        if mut_reasons and all("_fhir_post" in r for r in mut_reasons):
            only_validate = True
            for sub in ast.walk(fn):
                if isinstance(sub, ast.Call) and _call_name(sub) == (None, "_fhir_post"):
                    if not _is_validate_only_post(sub):
                        only_validate = False
            if only_validate:
                mut_reasons = []

        is_mutating = len(mut_reasons) > 0
        has_gate = _has_confirmation_gate(fn) if is_mutating else None
        honesty_fail = is_mutating and claims_readonly
        gate_fail = is_mutating and not bool(has_gate)

        tools.append({
            "file": py_path.name,
            "tool": name,
            "is_mutating": is_mutating,
            "mutation_signals": mut_reasons,
            "claims_readonly_in_doc_or_hint": claims_readonly,
            "read_only_hint": ro_hint,
            "has_confirmation_gate": has_gate,
            "side_effect_honesty": "fail" if honesty_fail else "pass",
            "write_confirmation_gate": ("fail" if gate_fail else "pass") if is_mutating else "not_applicable",
        })
    return tools


def check_manifests(repo_dir: Path, discovered_tools: list[str]) -> dict[str, Any]:
    issues: list[str] = []
    versions: dict[str, str] = {}

    pyproject = repo_dir / "pyproject.toml"
    if pyproject.is_file():
        m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject.read_text(encoding="utf-8"), re.MULTILINE)
        if m:
            versions["pyproject.toml"] = m.group(1)

    for rel in ("server.json", ".mcp.json", ".well-known/mcp/server-card.json"):
        p = repo_dir / rel
        if not p.is_file():
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append(f"{rel}:invalid_json:{type(exc).__name__}")
            continue
        if isinstance(doc.get("version"), str):
            versions[rel] = doc["version"]
        for rem in doc.get("remotes") or []:
            if isinstance(rem, dict):
                u = str(rem.get("url", ""))
                if u.startswith("http://") or "localhost" in u or "127.0.0.1" in u:
                    issues.append(f"{rel}:insecure_or_local_remote:{u}")
        if isinstance(doc.get("tools"), list) and discovered_tools:
            card_tools = {t.get("name") for t in doc["tools"] if isinstance(t, dict) and t.get("name")}
            missing_in_code = sorted(card_tools - set(discovered_tools))
            if missing_in_code:
                issues.append(f"{rel}:declares_nonexistent_tools:{','.join(missing_in_code)}")

    if len(set(versions.values())) > 1:
        issues.append("version_drift:" + ",".join(f"{k}={v}" for k, v in sorted(versions.items())))

    return {
        "checked": 1 if versions or issues else 0,
        "failed": 1 if issues else 0,
        "versions": versions,
        "issues": issues,
    }


def audit_repository(repo_dir: Path) -> dict[str, Any]:
    py_files = [
        p for p in sorted(repo_dir.rglob("*.py"))
        if not any(part in {".git", ".venv", "venv", "node_modules", "tests", "__pycache__"} for part in p.parts)
    ]
    tools: list[dict[str, Any]] = []
    for p in py_files:
        tools.extend(analyze_python_file(p))

    mutating_tools = [t for t in tools if t["is_mutating"]]
    manifest = check_manifests(repo_dir, [t["tool"] for t in tools])

    checks: list[dict[str, Any]] = []
    not_measured: list[dict[str, Any]] = []

    if tools:
        checks.append({
            "id": "mcp.tool-side-effect-honesty",
            "level": "passive",
            "checked": len(tools),
            "failed": sum(1 for t in tools if t["side_effect_honesty"] == "fail"),
        })
    else:
        not_measured.append({"id": "mcp.tool-side-effect-honesty", "level": "passive", "reason": "no_python_mcp_tools_found"})

    if mutating_tools:
        checks.append({
            "id": "mcp.write-confirmation-gate",
            "level": "passive",
            "checked": len(mutating_tools),
            "failed": sum(1 for t in mutating_tools if t["write_confirmation_gate"] == "fail"),
        })
    else:
        not_measured.append({"id": "mcp.write-confirmation-gate", "level": "passive", "reason": "no_mutating_tools_detected"})

    if manifest["checked"] > 0:
        checks.append({
            "id": "mcp.manifest-parity",
            "level": "passive",
            "checked": 1,
            "failed": manifest["failed"],
        })
    else:
        not_measured.append({"id": "mcp.manifest-parity", "level": "passive", "reason": "no_manifests_present"})

    not_measured.append({"id": "mcp.live-endpoint-reachability", "level": "passive", "reason": "offline_static_mode"})

    body = {
        "schema": "csoai.measurement-capsule/v1",
        "canonicalization_id": "jcs",
        "method": "csoai.mcp-static-audit/v1",
        "as_of": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "target_name": repo_dir.name,
        "checks": checks,
        "not_measured": not_measured,
        "tool_observations": tools,
        "manifest_observation": manifest,
    }
    capsule_id = sha256_hex(jcs(body))
    return {**body, "capsule_id": capsule_id}


def main() -> None:
    parser = argparse.ArgumentParser(description="Council of AI Declared-vs-Observed MCP Server Verifier")
    parser.add_argument("target", help="Path to MCP server repository")
    parser.add_argument("--out", help="Optional path to write the JCS Measurement Capsule JSON")
    parser.add_argument("--github-output", action="store_true", help="Write summary keys to $GITHUB_OUTPUT")
    parser.add_argument("--fail-on-findings", action="store_true", help="Exit 1 if any check reports failed > 0")
    args = parser.parse_args()

    capsule = audit_repository(Path(args.target).resolve())
    if args.out:
        Path(args.out).write_text(json.dumps(capsule, indent=2) + "\n", encoding="utf-8")

    total_failed = sum(c["failed"] for c in capsule["checks"])
    if args.github_output and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as gh:
            gh.write(f"capsule_id={capsule['capsule_id']}\n")
            gh.write(f"failed_checks={total_failed}\n")

    print(json.dumps(capsule, indent=2))
    if args.fail_on_findings and total_failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
