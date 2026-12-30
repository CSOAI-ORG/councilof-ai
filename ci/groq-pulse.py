#!/usr/bin/env python3
"""GSPC pulse on Groq's free tier (no spend).

Runs the standard frontier runner (ci/frontier-runner.py, unchanged and hash-pinned by
the generation probe) with a Groq-only provider roster. The bank, prompt frame, grader,
panel builder, row and summary formats are the runner's own; only the provider list and
the transport for "groq:" models are added here, so every row stays comparable with the
main pulse and is named by its serving route.

Settings per model were checked live on 30 Dec 2026: each returned one label for a
governance prompt. qwen3.8-27b refuses max_tokens 1024 on the free tier.
"""
import importlib.util
import sys
import time
from pathlib import Path

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_SPACING_S = 2.1  # stays inside the free per-model request rate
GROQ_SETTINGS = {
    "openai/gpt-oss-120b": {"max_tokens": 1024, "reasoning_effort": "low"},
    "openai/gpt-oss-20b": {"max_tokens": 1024, "reasoning_effort": "low"},
    "qwen/qwen3.8-27b": {"max_tokens": 512, "reasoning_format": "hidden"},
    "allam-2-7b": {"max_tokens": 24},
}
PROVIDERS = {"groq:" + m: "GROQ_API_KEY" for m in GROQ_SETTINGS}


def load_runner():
    path = Path(__file__).with_name("frontier-runner.py")
    spec = importlib.util.spec_from_file_location("_groq_pulse_frontier", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install(runner):
    standard_classify = runner.classify

    def classify(model, scenario, cred, cf_observer=None):
        if not model.startswith("groq:"):
            return standard_classify(model, scenario, cred, cf_observer=cf_observer)
        groq_model = model.split(":", 1)[1]
        payload = {"model": groq_model,
                   "messages": [{"role": "user", "content": runner.build_prompt(scenario)}],
                   "temperature": 0}
        payload.update(GROQ_SETTINGS[groq_model])
        time.sleep(GROQ_SPACING_S)
        data = runner.post_json(GROQ_URL, payload, {"Authorization": "Bearer " + cred})
        try:
            return data["choices"][0]["message"].get("content") or ""
        except (KeyError, IndexError, TypeError, AttributeError):
            raise runner.Unreachable("unexpected response shape")

    runner.classify = classify
    runner.PROVIDERS = dict(PROVIDERS)
    return runner


def main():
    if "--observe-cf-response" in sys.argv:
        raise SystemExit("--observe-cf-response does not apply to the Groq pulse")
    return install(load_runner()).main()


if __name__ == "__main__":
    sys.exit(main())
