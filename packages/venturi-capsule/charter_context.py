# SPDX-License-Identifier: Apache-2.0
"""Identify the immutable charter sources used by a measurement batch.

Keep old profiles in this package when adding an edition. A batch verifier
resolves the recorded profile, independently of the current writer default.
Archive retrieval, control execution and legal review have separate evidence.
"""
import hashlib
import json
from pathlib import Path


SCHEMA = "csoai.measurement-charter-context/1"
CURRENT_PROFILE = "2026-11-29"
PROFILE_DIGESTS = {
    "2026-11-29": "35476d9a771abb3f4ddf4fa6dd63b10afe5153f119557c2ec9e97c86106b0daf",
}
PROFILE_DIR = Path(__file__).with_name("charter_profiles")


def _profile(profile_id):
    if not isinstance(profile_id, str) or profile_id not in PROFILE_DIGESTS:
        raise ValueError("Unrecognized charter profile edition")
    try:
        raw = (PROFILE_DIR / (profile_id + ".json")).read_bytes()
    except OSError as exc:
        raise ValueError("Pinned charter profile unavailable") from exc
    if hashlib.sha256(raw).hexdigest() != PROFILE_DIGESTS[profile_id]:
        raise ValueError("Pinned charter profile digest mismatch")
    return json.loads(raw)


def charter_context(profile_id=None):
    """Return the compact reference covered by the outer batch signature."""
    if profile_id is None:
        profile_id = CURRENT_PROFILE
    profile = _profile(profile_id)
    return {
        "schema": SCHEMA,
        "profile_id": profile_id,
        "profile_sha256": PROFILE_DIGESTS[profile_id],
        "foundational_principle": profile["care"]["principle"],
        "foundational_article": profile["care"]["foundational_article"],
        "partnership_pdf_sha256": profile["sources"]["partnership_pdf"]["sha256"],
        "operational_charter_sha256": profile["sources"]["operational_charter"]["sha256"],
        "wg_charter_state_at_capture": profile["working_group"]["charter"],
        "scope": "SOURCE_LINEAGE_ONLY",
    }


def verify_charter_context(value):
    """Reject unknown editions, changed claims, missing fields or added claims."""
    if not isinstance(value, dict) or not isinstance(value.get("profile_id"), str):
        raise ValueError("Malformed charter context")
    expected = charter_context(value["profile_id"])
    # JSON equality keeps boolean true from impersonating the integer article 1.
    if json.dumps(value, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("Charter context disagrees with pinned edition")


def verify_charter_source(profile_id, source_id, raw):
    """Verify supplied source bytes and, for the compiled Markdown, all 52 slices."""
    profile = _profile(profile_id)
    source = profile["sources"].get(source_id)
    if source is None or hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("Source bytes disagree with charter profile")
    if source_id == "partnership_markdown":
        for row in profile["partnership"]["articles"]:
            section = raw[row["markdown_start_byte"]:row["markdown_end_byte_exclusive"]]
            if hashlib.sha256(section).hexdigest() != row["markdown_slice_sha256"]:
                raise ValueError("Numbered charter section differs from profile")
