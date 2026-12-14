#!/usr/bin/env python3
"""Prepare bounded, offline organisation research drafts. Never fetch, send or bill.

state.json is the atomic authoritative checkpoint; other files are derived views.
Unchanged runs skip current drafts and advance to the next due organisations until
the human-review queue reaches 100. Every draft remains DRAFT / UNSENT.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata
from urllib.parse import urlsplit

QUEUE_LIMIT = 100
BILLING_POLICY = (
    "Existing policy declines payment from ranked organisations. Ranked status "
    "and eligibility are unverified; billing remains HOLD pending eligibility review."
)
SCOPE_HYPOTHESIS = (
    "For human review: assess whether a bounded review could keep agreed evidence "
    "and source versions current, with change reports and correction history. "
    "This is an unverified scope hypothesis, not safety certification; delivery "
    "scope, capability evidence and reviewer capacity must be confirmed."
)


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def display_name(value):
    if not isinstance(value, str):
        return ""
    value = " ".join(unicodedata.normalize("NFKC", value).split())
    return re.sub(r"\s*\(member\)\s*$", "", value, flags=re.IGNORECASE).strip()


def https_hostname(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() != "https" or parsed.username or parsed.password:
            return None
        host = (parsed.hostname or "").rstrip(".").encode("idna").decode("ascii").lower()
        if host.startswith("www."):
            host = host[4:]
        if not host or any(c.isspace() for c in host):
            return None
        return host
    except (ValueError, UnicodeError):
        return None


def identity(name, homepage):
    return display_name(name).casefold(), https_hostname(homepage)


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".prepare-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_json(path, value):
    atomic_write(path, json.dumps(value, indent=2, ensure_ascii=False,
                                 allow_nan=False).encode("utf-8") + b"\n")


def make_registry(catalogue):
    if not isinstance(catalogue, dict) or not isinstance(catalogue.get("rows"), list):
        raise ValueError("catalogue must contain a rows list")
    entities = {}
    unresolved_occurrences = defaultdict(int)
    for row in catalogue["rows"]:
        if not isinstance(row, dict):
            raise ValueError("every catalogue row must be an object")
        name = display_name(row.get("name"))
        normal_name, host = identity(name, row.get("homepage_url"))
        valid = bool(normal_name and host)
        # Invalid locators cannot justify merging two source rows.
        if valid:
            key = [normal_name, host]
        else:
            row_digest = sha(encoded(row))
            key = ["unresolved", row_digest, unresolved_occurrences[row_digest]]
            unresolved_occurrences[row_digest] += 1
        entity_id = sha(encoded(key))
        if entity_id not in entities:
            entities[entity_id] = {
                "entity_id": entity_id, "display_name": name or "Unnamed source row",
                "normalised_name": normal_name, "https_hostname": host,
                "homepage_url": "https://" + host + "/" if host else row.get("homepage_url"),
                "identity_state": "EXACT_NAME_AND_HTTPS_HOST" if valid else "HELD_INVALID_IDENTITY",
                "source_rows": [], "participation": "CATALOGUE_LISTING_ONLY",
                "budget_owner": "UNKNOWN", "buying_intent": "UNKNOWN",
                "ranked_status": "UNKNOWN", "billing": "HOLD",
                "billing_policy": BILLING_POLICY,
                "delivery": "UNSENT", "endorsement": "NOT_ESTABLISHED",
                "adoption": "NOT_ESTABLISHED",
            }
        entities[entity_id]["source_rows"].append(row)
    by_host, by_name = defaultdict(list), defaultdict(list)
    for item in entities.values():
        if item["identity_state"] == "EXACT_NAME_AND_HTTPS_HOST":
            by_host[item["https_hostname"]].append(item["entity_id"])
            by_name[item["normalised_name"]].append(item["entity_id"])
    aliases = []
    for reason, groups in (("SHARED_HOST_DIFFERENT_NAMES", by_host),
                           ("SAME_NAME_DIFFERENT_HOSTS", by_name)):
        for value, ids in sorted(groups.items()):
            if len(ids) > 1:
                ids = sorted(ids)
                aliases.append({"candidate_id": sha(encoded([reason, value, ids])),
                                "reason": reason, "comparison_value": value,
                                "entity_ids": ids, "state": "HUMAN_IDENTITY_REVIEW_REQUIRED",
                                "automatically_merged": False})
    return entities, aliases


def report(entity, capability_records, warm_leads, context, now):
    lines = ["# " + entity["display_name"], "", "**DRAFT / UNSENT — human review required**", "",
             "Prepared: " + now, "Entity ID: " + entity["entity_id"],
             "Input digest: " + context, "", "## Supported observation", "",
             "The retained source rows support catalogue participation only. They do not "
             "establish buying intent, budget ownership, delivery, endorsement or adoption.", ""]
    for row in entity["source_rows"]:
        lines.append("- " + str(row.get("source_id", "unknown source")) + ": "
                     + str(row.get("membership_tier", "tier unspecified")) + " — "
                     + str(row.get("source_url", "source URL unavailable")) + " (revision "
                     + str(row.get("source_revision", "unknown")) + ")")
    lines += ["", "## Scope hypothesis", "", SCOPE_HYPOTHESIS, "",
              "## Retained capability evidence", ""]
    if not capability_records:
        lines.append("No capability evidence was supplied. Offer and delivery qualification remain HOLD.")
    for capability in capability_records:
        lines += ["- " + str(capability.get("name", capability.get("capability_id", "Capability")))
                  + " — recorded status: " + str(capability.get("status", "UNKNOWN")),
                  "  - Recorded scope: " + json.dumps(capability.get("scope", []), ensure_ascii=False),
                  "  - Evidence pointers: " + json.dumps(capability.get("evidence", []), ensure_ascii=False)]
    lines += ["", "## Retained technical-engagement pointers", ""]
    if not warm_leads:
        lines.append("No exact-name-and-host warm-lead record was supplied.")
    for lead in warm_leads:
        lines.append("- " + str(lead.get("source_url", "source unavailable")) + " — "
                     + str(lead.get("description", "No description supplied.")))
    lines += ["", "These pointers do not establish corporate endorsement, adoption, buying intent "
              "or a budget owner.", "", "## Human review and commercial hold", "",
              "- Budget owner: UNKNOWN.", "- Buying intent: UNKNOWN.",
              "- Check organisation identity and any alias-review candidates.",
              "- Confirm source currency, exact scope, capability evidence and reviewer capacity.",
              "- Establish eligibility before any commercial proposal.",
              "- Billing: HOLD. " + BILLING_POLICY,
              "- Delivery: UNSENT; no outreach, acceptance or payment is recorded.", ""]
    return "\n".join(lines).encode("utf-8")


def prepare(catalogue_path, capabilities_path, state, batch_size=50):
    if type(batch_size) is not int or not 1 <= batch_size <= 100:
        raise ValueError("batch size must be between 1 and 100")
    catalogue_bytes = Path(catalogue_path).read_bytes()
    catalogue = json.loads(catalogue_bytes)
    entities, aliases = make_registry(catalogue)
    capability_bytes = None
    if capabilities_path is not None and Path(capabilities_path).exists():
        capability_bytes = Path(capabilities_path).read_bytes()
    records = json.loads(capability_bytes) if capability_bytes is not None else []
    if not isinstance(records, list) or any(not isinstance(row, dict) or
            row.get("kind") not in ("capability", "warm_lead") for row in records):
        raise ValueError("capabilities must be a list of capability or warm_lead records")
    capabilities = [row for row in records if row["kind"] == "capability"]
    warm = defaultdict(list)
    for row in records:
        if row["kind"] == "warm_lead":
            key = identity(row.get("organisation_name"), row.get("homepage_url"))
            if key[0] and key[1]:
                warm[key].append(row)
    digests = {"catalogue_sha256": sha(catalogue_bytes),
               "capabilities_sha256": sha(capability_bytes) if capability_bytes is not None else None}
    context = sha(encoded(digests))
    now = datetime.now(timezone.utc).isoformat()
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    with (state / ".prepare.lock").open("a+b") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        checkpoint = state / "state.json"
        previous = json.loads(checkpoint.read_bytes()) if checkpoint.exists() else {}
        old_drafts = previous.get("drafts", {})
        changed = bool(previous and previous.get("input_digest") != context)
        if changed:
            archive = state / "invalidated" / previous["input_digest"]
            write_json(archive / "state.json", {"state": "INVALIDATED", "reason": "INPUT_DIGEST_CHANGED",
                       "invalidated_at": now, "previous_checkpoint": previous})
            for entity_id in old_drafts:
                path = state / "drafts" / (entity_id + ".md")
                if path.exists():
                    atomic_write(archive / "drafts" / path.name,
                                 b"# INVALIDATED - superseded input evidence\n\n" + path.read_bytes())
                    path.unlink()
        drafts = {} if changed else dict(old_drafts)
        queue = [] if changed else list(previous.get("review_queue", []))
        # A missing or modified derived draft must be regenerated, not assumed complete.
        for entity_id in list(drafts):
            path = state / "drafts" / (entity_id + ".md")
            if entity_id not in entities or not path.exists() or sha(path.read_bytes()) != drafts[entity_id]["sha256"]:
                del drafts[entity_id]
        queue = [entry for entry in queue if entry["entity_id"] in drafts]
        if len(queue) > QUEUE_LIMIT or len({entry["entity_id"] for entry in queue}) != len(queue):
            raise ValueError("invalid retained human-review queue")
        due = sorted((item for item in entities.values() if item["entity_id"] not in drafts
                      and item["identity_state"] == "EXACT_NAME_AND_HTTPS_HOST"),
                     key=lambda item: (not bool(warm.get((item["normalised_name"], item["https_hostname"]))),
                                       item["normalised_name"], item["https_hostname"], item["entity_id"]))
        selected = due[:min(batch_size, QUEUE_LIMIT - len(queue))]
        for entity in selected:
            entity_id = entity["entity_id"]
            review_id = sha(encoded([entity_id, context]))
            content = report(entity, capabilities,
                             warm.get((entity["normalised_name"], entity["https_hostname"]), []), context, now)
            atomic_write(state / "drafts" / (entity_id + ".md"), content)
            drafts[entity_id] = {"sha256": sha(content), "input_digest": context,
                                 "prepared_at": now, "review_id": review_id}
            queue.append({"review_id": review_id, "entity_id": entity_id,
                          "display_name": entity["display_name"], "input_digest": context,
                          "state": "AWAITING_HUMAN_REVIEW", "draft_status": "DRAFT",
                          "delivery": "UNSENT", "billing": "HOLD",
                          "budget_owner": "UNKNOWN", "buying_intent": "UNKNOWN"})
        queued_ids = {entry["entity_id"] for entry in queue}
        for entity in entities.values():
            entity["work_state"] = ("DRAFT_UNSENT" if entity["entity_id"] in queued_ids else
                                    "HELD_INVALID_IDENTITY" if entity["identity_state"] != "EXACT_NAME_AND_HTTPS_HOST"
                                    else "HELD_PENDING_BATCH_OR_QUEUE_CAPACITY")
        counts = {"imported": len(catalogue["rows"]), "unique": len(entities),
                  "duplicate": len(catalogue["rows"]) - len(entities), "batch": len(selected),
                  "queued": len(queue), "held": len(entities) - len(queued_ids)}
        receipt = {"schema": "csoai.offline-membership-batch/1", "prepared_at": now,
                   "input_digest": context, **digests, "counts": counts,
                   "count_definitions": {"imported": "source rows", "unique": "entity records",
                       "duplicate": "rows consolidated by exact normalised name and HTTPS hostname",
                       "batch": "new drafts prepared in this invocation", "queued": "current human-review entries",
                       "held": "unique entities outside the current review queue"},
                   "batch_size": batch_size, "review_queue_limit": QUEUE_LIMIT,
                   "due_before": len(due), "due_remaining": len(due) - len(selected),
                   "invalid_identity_count": sum(e["identity_state"] != "EXACT_NAME_AND_HTTPS_HOST" for e in entities.values()),
                   "alias_review_candidates": len(aliases),
                   "capability_state": "RETAINED_UNQUALIFIED" if capabilities else "MISSING",
                   "capability_records": len(capabilities),
                   "input_changed": changed, "invalidated_drafts": len(old_drafts) if changed else 0,
                   "invalidated_review_entries": len(previous.get("review_queue", [])) if changed else 0,
                   "billing_held_entities": len(entities), "draft_status": "DRAFT", "delivery": "UNSENT",
                   "network_requests": 0, "messages_sent": 0, "charges": 0,
                   "selection_order": "exact retained warm-lead match, then normalised name and HTTPS hostname",
                   "selected_entity_ids": [e["entity_id"] for e in selected]}
        write_json(state / "registry.json", {"schema": "csoai.organisation-registry/1", **digests,
                   "input_digest": context, "sources": catalogue.get("sources", []),
                   "entities": sorted(entities.values(), key=lambda e: e["entity_id"])})
        write_json(state / "alias_review_candidates.json", {"input_digest": context, "candidates": aliases})
        write_json(state / "batch.json", {"input_digest": context, "draft_status": "DRAFT",
                   "delivery": "UNSENT", "entities": selected})
        write_json(state / "human_review_queue.json", {"input_digest": context, "limit": QUEUE_LIMIT, "entries": queue})
        write_json(state / "receipt.json", receipt)
        write_json(checkpoint, {"schema": "csoai.offline-membership-state/1", "input_digest": context,
                   **digests, "drafts": drafts, "review_queue": queue, "receipt": receipt})
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, default=Path("input/catalogue.json"))
    parser.add_argument("--capabilities", type=Path, default=Path("input/capabilities.json"))
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=50)
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 100:
        parser.error("--batch-size must be between 1 and 100")
    result = prepare(args.catalogue, args.capabilities, args.state, args.batch_size)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
