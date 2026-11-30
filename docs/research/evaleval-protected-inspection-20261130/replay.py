"""Recompute protected-item inspection budgets from pinned EvalEval binary results."""
import argparse
from collections import defaultdict
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

REVISION = "b7049f2953955fe1ef28f28a6b5729ce95180f7b"
DATASET = "evaleval/EEE_datastore"
PREFIX = "data/councilof-ai__gspc-peritem-rows/"
SOURCE_INDEX_SHA256 = "62d319f6da5d46f708799f00718b824c00078e217743c34427ec3a02443ad9c0"


def inspect_rate(correct, losses, count):
    """Probability of reaching at least one loss in a uniform sample without replacement."""
    return 1 - Fraction(comb(correct - losses, count), comb(correct, count))


def load_source(cache):
    tree_url = (
        f"https://huggingface.co/api/datasets/{DATASET}/tree/"
        f"{REVISION}/{PREFIX.rstrip('/')}?recursive=true&expand=false"
    )
    tree_file = cache / "tree.json"
    if not tree_file.is_file():
        with urlopen(tree_url, timeout=30) as response:
            tree_file.write_bytes(response.read())
    entries = sorted(
        (
            entry for entry in json.loads(tree_file.read_bytes())
            if entry["type"] == "file"
            and entry["path"].startswith(PREFIX)
            and entry["path"].endswith("_samples.jsonl")
        ),
        key=lambda entry: entry["path"],
    )
    if len(entries) != 66 or len({entry["path"] for entry in entries}) != 66:
        raise ValueError("Expected 66 distinct sidecars at the pinned revision")
    index = [[entry["path"], entry["size"], (entry.get("lfs") or entry)["oid"]] for entry in entries]
    serialized = json.dumps(index, separators=(",", ":")).encode()
    if sha256(serialized).hexdigest() != SOURCE_INDEX_SHA256:
        raise ValueError("Pinned source index digest mismatch")
    for entry in entries:
        relative = Path(entry["path"])
        if ".." in relative.parts:
            raise ValueError("Invalid sidecar path")
        file = cache / "inputs" / relative
        if file.is_file():
            payload = file.read_bytes()
        else:
            url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{quote(relative.as_posix())}"
            with urlopen(url, timeout=30) as response:
                payload = response.read(entry["size"] + 1)
        lfs = entry.get("lfs")
        if lfs:
            digest = sha256(payload).hexdigest()
        else:
            digest = sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
        if len(payload) != entry["size"] or digest != (lfs or entry)["oid"]:
            raise ValueError(f"Source digest or size mismatch in {relative}")
        if not file.is_file():
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(payload)
        yield relative.relative_to(PREFIX).as_posix(), payload


def replay(sources):
    groups = defaultdict(list)
    row_count = 0
    for name, payload in sources:
        scores = {}
        tasks = set()
        for line in payload.splitlines():
            row = json.loads(line)
            sample = row["sample_id"], row["sample_hash"]
            score = row["evaluation"]["score"]
            correct = row["evaluation"]["is_correct"]
            if sample in scores or score not in (0, 1) or type(correct) is not bool or score != correct:
                raise ValueError(f"Duplicate sample or invalid binary score in {name}")
            scores[sample] = int(score)
            tasks.add(row["evaluation_name"])
        if len(tasks) != 1:
            raise ValueError(f"Expected one evaluation per sidecar in {name}")
        row_count += len(scores)
        groups[(next(iter(tasks)), frozenset(scores), sum(scores.values()))].append((name, scores))

    equal_total = 0
    affected = []
    for (task, samples, headline), group in groups.items():
        for (baseline, before), (candidate, after) in combinations(group, 2):
            equal_total += 1
            losses = sum(before[sample] > after[sample] for sample in samples)
            if losses:
                affected.append({
                    "evaluation": task,
                    "baseline_sidecar": baseline,
                    "candidate_sidecar": candidate,
                    "items": len(samples),
                    "correct_in_either_headline": headline,
                    "regressions_and_gains_each": losses,
                    "hit_probability_by_reviews": {
                        str(count): str(inspect_rate(headline, losses, count))
                        for count in (1, 2, 3, 5) if count <= headline
                    },
                    "reviews_for_at_least_95_percent": next(
                        count for count in range(1, headline + 1)
                        if inspect_rate(headline, losses, count) >= Fraction(95, 100)
                    ),
                    "reviews_for_at_least_95_percent_if_one_loss": next(
                        count for count in range(1, headline + 1)
                        if inspect_rate(headline, 1, count) >= Fraction(95, 100)
                    ),
                })
    return {
        "dataset": DATASET,
        "revision": REVISION,
        "source_index_sha256": SOURCE_INDEX_SHA256,
        "binary_rows": row_count,
        "exact_evaluation_item_sets": len({(task, samples) for task, samples, _ in groups}),
        "equal_total_pairs": equal_total,
        "pairs_with_regressions": affected,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    arguments = parser.parse_args()
    arguments.cache.mkdir(parents=True, exist_ok=True)
    print(json.dumps(replay(load_source(arguments.cache)), indent=2, sort_keys=True))
