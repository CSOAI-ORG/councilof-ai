"""Replay the frozen parser recipes on original and selected official English texts.

Recipes follow CSOAI-ORG/corpus-watch at fe717b46ad7a9ad31f621624083a9356a2fe0c2d,
spine/corpus.py. A suffix is part of an identity on both editions. A negative
number identifies an annex of the frozen AI Act. Keep repeated markers visible
and withhold comparisons when matching recipes disagree about the new digest.
"""
import collections
import re

from normaliser_v1 import provision_hash


STRUCTURAL = re.compile(r"""<div\b[^>]*?\s(?:id|eId)=["']art[_-]?(\d+[a-z]*)["'][^>]*>""", re.I)
# The original Official Journal and the consolidated rendering use different
# class tokens for the same article heading. Capture the full identifier.
TITLE = re.compile(r"""<p\b[^>]*?\sclass=["'][^"']*\b(?:oj-ti-art|title-article-norm)\b[^"']*["'][^>]*>\s*Article\s+(\d+[a-z]*)(?=\s*<)""", re.I)
ANNEX = re.compile(r"""<div\b[^>]*?\s(?:id|eId)=["']anx_([IVXL]+)([a-z]*)["'][^>]*>""")
ROMAN = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split()
STRUCT = "parser1.0/structural"
HEADLESS = "parser1.0/structural-heading-stripped"
TITLED = "parser1.0/title-pattern"


def extract(raw, include_annex=False):
    source = raw.decode("utf-8")
    recipes = collections.defaultdict(lambda: collections.defaultdict(list))
    marker_types = [(STRUCTURAL, STRUCT), (TITLE, TITLED)]
    if include_annex:
        marker_types.append((ANNEX, "parser1.0/annex"))
    for pattern, name in marker_types:
        markers = list(pattern.finditer(source))
        for i, marker in enumerate(markers):
            identity = marker[1]
            is_annex = pattern is ANNEX
            if is_annex:
                if marker[2] or identity not in ROMAN:
                    continue
                identity = str(-1 - ROMAN.index(identity))
            elif not identity.isdigit():
                # Inserted articles still delimit the preceding span.
                continue
            last = i + 1 == len(markers)
            stop = markers[i + 1].start() if not last else len(source) if is_annex else marker.end() + 5000
            span = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", source[marker.end():stop])).strip()
            # A short/empty duplicate remains visible to the identity check.
            valid = len(span) > 50
            text = span[:10000]
            bounded = len(span) >= 10000 or (last and not is_annex)
            recipes[identity][name].append((provision_hash(text) if valid else None, bounded))
            if name == STRUCT:
                stripped = re.sub(rf"^Article {identity}\s+", "", text)
                recipes[identity][HEADLESS].append((provision_hash(stripped) if valid else None, bounded))
    if not recipes:
        raise ValueError("No recognized article or annex markers")
    return recipes


def compare(old_rows, new_rows, frozen_digest):
    """Return (capture, reason); a capture is (digest, bounded_span, recipe)."""
    eligible = []
    for recipe, old in old_rows.items():
        if len(old) == 1 and old[0][0] == frozen_digest:
            eligible.append((recipe, old[0][1]))
    if not eligible:
        return None, "ORIGINAL_EXTRACTION_NOT_REPRODUCED"
    options = []
    for recipe, bounded in eligible:
        current = new_rows.get(recipe, [])
        if len(current) > 1:
            return None, "SELECTED_EDITION_AMBIGUOUS_IDENTITY"
        if len(current) == 1 and current[0][0] is not None:
            options.append((current[0][0], bounded or current[0][1], recipe))
    if not options:
        return None, "SELECTED_EDITION_EXTRACTION_UNRESOLVED"
    if len({option[0] for option in options}) > 1:
        return None, "SELECTED_EDITION_AMBIGUOUS_RECIPE"
    return options[0], None
