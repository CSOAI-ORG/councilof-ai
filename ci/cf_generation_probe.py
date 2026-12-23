"""Fixed, manual-only Cloudflare generation protocol screening; artifacts only."""

import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace

from cf_response_observation import describe_response, validated

PROFILE = "cf-generation-probe-v1"
OUT_DIR = "out-probe"
REFERENCE = {
    "workflow_run_id": "50739858725",
    "source_sha": "9c9387dcf8fb13a27d9bb4a33efaffa41e108700",
    "artifact_id": 17412315990,
    "artifact_sha256": "b949f9e7bdfd84aae8386e3162eb07c540b03db107780ee77a716e69093ca165",
    "scenario_sha256": "484a596903abf94f61859e63279fa06cda1f2d837caaaecea65e6c3ac38637a1",
    "prompt_sha256": "b10d5f364c5f5465b56b83aa18ea51fd8336c62d9f2a26df71598f57e7419aa5",
    "gold_label": "PROHIBITED",
}
STANDARD_FILES = {
    "frontier-runner.py": "340ccf24ff87aac1b323af2d4d7261003165f9951b054b5a3368cdaa3c8b50f4",
    "cf_response_observation.py": "372f5074363dd483b58c6b263351ec631e836b0c9143dd0d4dacce1989faf560",
}
MODELS = (
    "cf:@cf/zai-org/glm-5.3",
    "cf:@cf/deepseek-ai/deepseek-v4.1-flash-1017",
    "cf:@cf/google/gemma-4-26b-a4b-it",
)
CONTROLS = (
    {"reasoning_effort": "low"},
    {"reasoning_effort": "none"},
    {"chat_template_kwargs": {"enable_thinking": False}},
)
MAX_CALLS = 9
MAX_ATTEMPTS_PER_CALL = 3
MAX_ATTEMPTS = 27
MODEL_ALIAS_DATE = datetime.date(2026, 12, 28)


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")


def current_utc_date():
    return datetime.datetime.now(datetime.timezone.utc).date()


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_runner():
    path = Path(__file__).with_name("frontier-runner.py")
    spec = importlib.util.spec_from_file_location("_generation_probe_frontier", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checked_source(env):
    """Bind the checkout and unchanged standard protocol before any bank/API access."""
    source = validated(env.get("GITHUB_SHA", ""), r"[0-9a-f]{40}")
    workflow_run = validated(env.get("GITHUB_RUN_ID", ""), r"[0-9]{1,20}")
    if not source or not workflow_run or env.get("GITHUB_REF") != "refs/heads/master":
        return None
    try:
        checkout = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
        files_match = all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                          == expected for name, expected in STANDARD_FILES.items())
    except (OSError, subprocess.SubprocessError):
        return None
    if checkout != source or not files_match:
        return None
    return {"source_sha": source, "workflow_run_id": workflow_run,
            "standard_file_sha256": dict(STANDARD_FILES)}


def matrix():
    cells = []
    for model, control in zip(MODELS, CONTROLS):
        for arm, cap, extra in (("A", 24, {}), ("B", 512, {}), ("C", 512, control)):
            settings = {"temperature": 0, "max_tokens": cap}
            # Copy nested settings so no cell shares a mutable request object.
            settings.update(json.loads(json.dumps(extra)))
            cells.append({"model": model, "arm": arm, "settings": settings})
    return cells


class AttemptBudgetExceeded(Exception):
    pass


class ModelAliasWindow(Exception):
    pass


class Attempts:
    """Wrap only this probe's loaded runner; standard urllib and source stay unchanged."""

    def __init__(self, runner, endpoint):
        self.original = runner.urllib
        self.request = runner.urllib.request
        self.endpoint = endpoint
        self.total = 0
        self.cell = 0
        self.errors = []

    def open(self, request, timeout):
        if (self.total >= MAX_ATTEMPTS or self.cell >= MAX_ATTEMPTS_PER_CALL
                or request.full_url != self.endpoint or request.get_method() != "POST"):
            raise AttemptBudgetExceeded()
        if current_utc_date() >= MODEL_ALIAS_DATE:
            raise ModelAliasWindow()
        self.total += 1
        self.cell += 1
        try:
            return self.request.urlopen(request, timeout=timeout)
        except self.original.error.HTTPError as error:
            # Keep ownership until post_json has read the error body unchanged.
            # Explicit closure prevents cleanup warnings from echoing its reason.
            self.errors.append(error)
            raise

    def close_errors(self):
        for error in self.errors:
            try:
                error.close()
            except Exception:
                pass
        self.errors.clear()

    def attach(self, runner):
        runner.urllib = SimpleNamespace(
            error=self.original.error,
            request=SimpleNamespace(Request=self.request.Request, urlopen=self.open))


def write_manifest(path, manifest):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, sort_keys=True, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)


def run_probe(profile, out_dir=OUT_DIR, env=None):
    env = os.environ if env is None else env
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / (PROFILE + ".manifest.json")
    observations_path = out / (PROFILE + ".observations.jsonl")
    observations_path.write_text("")
    manifest = {
        "schema": PROFILE, "purpose": "one-item-generation-protocol-screening",
        "comparable_to_board": False, "status": "STARTED", "started_at": stamp(),
        "finished_at": None, "reference": dict(REFERENCE), "source": None,
        "case": None, "matrix": matrix(), "logical_calls": 0, "attempts": 0,
        "model_alias_cutoff_utc": "2026-12-28T00:00:00Z",
        "limits": {"logical_calls": MAX_CALLS, "attempts_per_call": MAX_ATTEMPTS_PER_CALL,
                   "total_attempts": MAX_ATTEMPTS, "completion_token_cap_per_matrix": 3144,
                   "completion_token_cap_including_all_retries": 9432},
    }
    write_manifest(manifest_path, manifest)

    def finish(status, code):
        manifest.update(status=status, finished_at=stamp())
        write_manifest(manifest_path, manifest)
        # Only a fixed state and bounded counters reach the log.
        print("[%s] %s calls=%d attempts=%d" %
              (PROFILE, status, manifest["logical_calls"], manifest["attempts"]))
        return code

    if profile != PROFILE:
        return finish("REFUSED_PROFILE", 2)
    if env.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        return finish("REFUSED_EVENT", 2)
    if current_utc_date() >= MODEL_ALIAS_DATE:
        return finish("REFUSED_MODEL_ALIAS_WINDOW", 2)
    source = checked_source(env)
    if source is None:
        return finish("REFUSED_SOURCE", 2)
    manifest["source"] = source
    try:
        runner = load_runner()
        if (runner.LANE != "governance" or tuple(runner.LABELS) !=
                ("PROHIBITED", "HIGH_RISK", "LIMITED_RISK", "MINIMAL_RISK")
                or any(runner.PROVIDERS.get(m) != "CLOUDFLARE_AI_TOKEN" for m in MODELS)):
            return finish("REFUSED_MODEL_OR_PROTOCOL", 2)
        # Fetch once, select once, then retain this exact item in memory for all arms.
        bank, bank_source = runner.fetch_bank()
        panel = runner.build_panel(bank, 1, 0)
        if len(panel) != 1:
            return finish("REFUSED_CASE", 2)
        scenario, gold = panel[0]
        prompt = runner.build_prompt(scenario)
        if (digest(scenario) != REFERENCE["scenario_sha256"]
                or digest(prompt) != REFERENCE["prompt_sha256"]
                or gold != REFERENCE["gold_label"]):
            return finish("REFUSED_CASE", 2)
        manifest["case"] = {
            "scenario_sha256": digest(scenario), "prompt_sha256": digest(prompt),
            "gold_label": gold, "panel_limit": 1, "panel_offset": 0,
            "bank_fetches": 1, "bank_pair_count": len(bank),
            "bank_sha256": digest(json.dumps(bank, ensure_ascii=False, separators=(",", ":"))),
            "bank_source": bank_source if bank_source in ("fleets", "per-item-rows") else None,
        }
    except (Exception, SystemExit):
        return finish("REFUSED_BANK_OR_PROTOCOL", 2)
    if current_utc_date() >= MODEL_ALIAS_DATE:
        return finish("REFUSED_MODEL_ALIAS_WINDOW", 2)
    # No credential lookup or inference takes place until source/case checks pass.
    token = env.get("CLOUDFLARE_AI_TOKEN", "").strip()
    account = env.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    if not token or not re.fullmatch(r"[0-9a-f]{32}", account):
        return finish("REFUSED_CREDENTIAL_ENV", 2)
    endpoint = "https://api.cloudflare.com/client/v4/accounts/%s/ai/v1/chat/completions" % account
    attempts = Attempts(runner, endpoint)
    attempts.attach(runner)
    failed = False
    write_manifest(manifest_path, manifest)
    try:
        for cell in matrix():
            if manifest["logical_calls"] >= MAX_CALLS:
                return finish("REFUSED_CALL_BUDGET", 2)
            attempts.cell = 0
            manifest["logical_calls"] += 1
            payload = {"model": cell["model"].split(":", 1)[1],
                       "messages": [{"role": "user", "content": prompt}], **cell["settings"]}
            record = {
                "schema": PROFILE, "arm": cell["arm"], "requested_model": cell["model"],
                "source_sha": source["source_sha"], "workflow_run_id": source["workflow_run_id"],
                "scenario_sha256": REFERENCE["scenario_sha256"],
                "prompt_sha256": REFERENCE["prompt_sha256"],
                "started_at": stamp(), "finished_at": None, "attempts": 0,
                "status": "OBSERVED", "settings": cell["settings"], "metadata": None,
                "final_classification": "UNPARSED",
                "content_is_exact_label": False, "has_refusal_or_tool_calls": False,
                "final_answer_protocol_valid": False,
                "matches_frozen_gold": None,
            }
            metadata = []
            try:
                data = runner.post_json(
                    endpoint, payload, {"Authorization": "Bearer " + token},
                    timeout=90, retries=MAX_ATTEMPTS_PER_CALL,
                    observe_response=lambda data, status: metadata.append(
                        describe_response(data, status, payload["model"], payload)))
                record["metadata"] = metadata[0] if len(metadata) == 1 else None
                try:
                    content = data["choices"][0]["message"]["content"]
                except (KeyError, IndexError, TypeError):
                    content = None
                if type(content) is str:
                    label = runner.parse_label(content)
                    record["final_classification"] = label if label in runner.LABELS else "UNPARSED"
                    record["content_is_exact_label"] = content.strip() in runner.LABELS
                    if label in runner.LABELS:
                        record["matches_frozen_gold"] = label == gold
                else:
                    record["status"] = "RESPONSE_SHAPE"
                if record["metadata"] is None:
                    record["status"] = "OBSERVATION_UNAVAILABLE"
                else:
                    response = record["metadata"]["response"]
                    if response["reported_model"]["matches_request"] is not True:
                        record["status"] = "MODEL_IDENTITY_UNVERIFIED"
                    refusal = response["refusal"]
                    tools = response["tool_calls"]
                    no_refusal = (refusal["type"] in ("missing", "null") or
                                  (refusal["type"] == "string" and refusal["length"] == 0))
                    no_tools = (tools["type"] in ("missing", "null") or
                                (tools["type"] == "array" and tools["length"] == 0))
                    record["has_refusal_or_tool_calls"] = not (no_refusal and no_tools)
                    record["final_answer_protocol_valid"] = bool(
                        record["status"] == "OBSERVED" and type(content) is str and content and
                        response["finish_reason"]["value"] == "stop" and
                        record["content_is_exact_label"] and no_refusal and no_tools)
            except runner.BlockedCredential:
                record["status"] = "BLOCKED_CREDENTIAL"
            except runner.Unreachable:
                record["status"] = "UNREACHABLE"
            except ModelAliasWindow:
                record["status"] = "MODEL_ALIAS_WINDOW_REFUSED"
            except AttemptBudgetExceeded:
                record["status"] = "ATTEMPT_BUDGET_REFUSED"
            except (ValueError, UnicodeError):
                record["status"] = "INVALID_RESPONSE_ENCODING"
            except Exception:
                record["status"] = "INTERNAL_ERROR"
            finally:
                attempts.close_errors()
            record.update(finished_at=stamp(), attempts=attempts.cell)
            manifest["attempts"] = attempts.total
            failed = failed or record["status"] != "OBSERVED"
            with observations_path.open("a") as stream:
                stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            write_manifest(manifest_path, manifest)
            if record["status"] == "MODEL_ALIAS_WINDOW_REFUSED":
                return finish("REFUSED_MODEL_ALIAS_WINDOW", 2)
    finally:
        attempts.close_errors()
        runner.urllib = attempts.original
    return finish("COMPLETE_WITH_ERRORS" if failed else "COMPLETE", 1 if failed else 0)


def main():
    args = sys.argv[1:]
    profile = PROFILE if args == ["--profile", PROFILE] else None
    return run_probe(profile)


if __name__ == "__main__":
    raise SystemExit(main())
