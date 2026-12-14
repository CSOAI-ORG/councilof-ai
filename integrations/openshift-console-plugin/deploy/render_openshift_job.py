#!/usr/bin/env python3
"""Render a namespace-only, read-only replay from retained producer inputs."""
import argparse
import hashlib
import json
from pathlib import Path

OPTIONS = ("board", "reaction", "evals")
CONFIG_MAP_BUDGET = 900_000
REPLAY_BUDGET = 2 * CONFIG_MAP_BUDGET
# Red Hat's multi-architecture manifest, resolved on 2026-12-04.
RUNTIME_DIGEST = "6a56afa30bbafbda620f5c72de6b74272fd55efe7a2790432f6f33c1bf214485"
RUNTIME_IMAGE = f"registry.access.redhat.com/ubi9/python-312@sha256:{RUNTIME_DIGEST}"


def render(inputs):
    sizes = {k: len(k.encode()) + len(v.encode()) for k, v in inputs.items()}
    if any(size > CONFIG_MAP_BUDGET for size in sizes.values()):
        raise ValueError("a replay input exceeds the ConfigMap budget")
    if sum(sizes.values()) > REPLAY_BUDGET:
        raise ValueError("config data exceeds the bounded replay budget")
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()[:12]
    name = f"gspc-handoff-{key}-{RUNTIME_DIGEST[:8]}"
    chunks = [{}]
    chunk_size = 0
    for path, size in sorted(sizes.items()):
        if chunk_size + size > CONFIG_MAP_BUDGET:
            chunks.append({})
            chunk_size = 0
        chunks[-1][path] = inputs[path]
        chunk_size += size
    maps = [
        {"apiVersion": "v1", "kind": "ConfigMap",
         "metadata": {"name": name if i == 0 else f"{name}-{i + 1}"},
         "immutable": True, "data": chunk}
        for i, chunk in enumerate(chunks)
    ]
    volume = {"name": "inputs", "configMap": {"name": name}}
    if len(maps) > 1:
        volume = {"name": "inputs", "projected": {"sources": [
            {"configMap": {"name": item["metadata"]["name"]}} for item in maps
        ]}}
    compare = "previous.json" in inputs
    previous_args = ",'--previous','/inputs/previous.json'" if compare else ""
    delta_fields = "'axes_new_or_changed','new_or_changed','review_reopened_for_axis_evidence'," if compare else ""
    script = (
        "import json,subprocess;"
        "r=json.loads(subprocess.check_output(['python3','/inputs/change_handoff.py',"
        f"'--board','/inputs/board.json','--reaction','/inputs/reaction.json','--evals','/inputs/evals.json'{previous_args}]));"
        "print(json.dumps({k:r[k] for k in ('schema','authority','publication_state','board_status_counts',"
        f"{delta_fields}'source_observed_at','global_provisions_reported','input_sha256')}},sort_keys=True))"
    )
    return {"apiVersion": "v1", "kind": "List", "items": [
        *maps,
        {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name},
         "spec": {"backoffLimit": 0, "activeDeadlineSeconds": 120, "ttlSecondsAfterFinished": 3600,
                  "template": {"spec": {
                      "restartPolicy": "Never", "automountServiceAccountToken": False,
                      "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
                      "volumes": [volume],
                      "containers": [{
                          "name": "replay", "image": RUNTIME_IMAGE,
                          "command": ["python3", "-B", "-c", script],
                          "volumeMounts": [{"name": "inputs", "mountPath": "/inputs", "readOnly": True}],
                          "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                                              "capabilities": {"drop": ["ALL"]}},
                          "resources": {"requests": {"cpu": "25m", "memory": "32Mi"},
                                        "limits": {"cpu": "250m", "memory": "128Mi"}},
                      }],
                  }}}},
    ]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in OPTIONS:
        parser.add_argument(f"--{arg}", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    inputs = {f"{k}.json": getattr(args, k).read_bytes().decode() for k in OPTIONS}
    inputs["change_handoff.py"] = Path(__file__).with_name("change_handoff.py").read_text()
    if args.previous:
        inputs["previous.json"] = args.previous.read_bytes().decode()
    print(json.dumps(render(inputs), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
