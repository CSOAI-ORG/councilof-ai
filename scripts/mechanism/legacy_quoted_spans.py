"""Identify legacy CSRD spans whose article suffix the frozen parser dropped.

These diagnostics describe extracts in an amending act. They never establish
that the act itself has articles matching the historical numeric keys.
"""
import collections
import re
import xml.etree.ElementTree as ET

from normaliser_v1 import provision_hash


HEADINGS = re.compile(r"""<p\b[^>]*?\sclass=["'][^"']*\b(?:oj-ti-art|title-article-norm|title-article-quoted)\b[^"']*["'][^>]*>\s*Article\s+(\d+)([a-z]*)(?=\s*<)""", re.I)
NODE_ID = re.compile(r"""\sid=["']([^"']+)["']""")
ID = re.compile(r"art_(\d+[a-z]*)")


def _spans(raw):
    # Structural containment in the parsed source is required. A preceding
    # heading alone cannot identify which amending article contains a quote.
    root = ET.fromstring(raw)
    node_ids = collections.defaultdict(list)
    parents = {}
    for parent in root.iter():
        if parent.get("id"):
            node_ids[parent.get("id")].append(parent)
        for child in parent:
            parents[child] = parent
    source = raw.decode("utf-8")
    headings = list(HEADINGS.finditer(source))
    spans = collections.defaultdict(list)
    for i, marker in enumerate(headings):
        if not marker[2]:
            continue
        identifier = NODE_ID.search(marker[0])
        if identifier is None or len(node_ids[identifier[1]]) != 1:
            continue
        node = node_ids[identifier[1]][0]
        quote = marker[1] + marker[2]
        if node.tag.rsplit("}", 1)[-1] != "p" or " ".join("".join(node.itertext()).split()) != "Article " + quote:
            continue
        ancestry = []
        while node in parents:
            node = parents[node]
            host = ID.fullmatch(node.get("id", ""))
            if host:
                ancestry.append(host[1])
        if len(ancestry) != 1:
            continue
        last = i + 1 == len(headings)
        # The original numeric matcher consumed the digits but left the
        # suffix in the hashed text. Preserve that bug only in this probe.
        start = marker.end(1)
        end = start + 5000 if last else headings[i + 1].start()
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", source[start:end])).strip()
        spans[(ancestry[0], quote)].append((provision_hash(text[:10000]), last or len(text) >= 10000))
    return spans


def audit_nested_spans(celex, original_bytes, current_bytes, anchors):
    """Return exact original matches re-observed with the same full quote/host identity."""
    if celex != "32022L2464":
        return {}
    try:
        old, new = _spans(original_bytes), _spans(current_bytes)
    except (ET.ParseError, UnicodeDecodeError):
        return {}
    result = {}
    for key, frozen in anchors.items():
        prefix, _, number = key.partition(":")
        if prefix != celex or not number.isdigit():
            continue
        candidates = [loc for loc, spans in old.items()
                      if re.fullmatch(number + r"[a-z]+", loc[1]) and len(spans) == 1 and spans[0][0] == frozen]
        if len(candidates) != 1:
            continue
        loc = candidates[0]
        if len(new.get(loc, [])) != 1:
            continue
        current, bounded = new[loc][0]
        result[key] = {
            "scope": "MISNUMBERED_LEGACY_EXTRACTION_SPAN",
            "host_amending_article": loc[0], "quoted_heading": loc[1],
            "frozen_span_sha256": frozen, "selected_span_sha256": current,
            "span_comparison": "MATCH" if current == frozen else "DIFFERS",
            "bounded_extract": old[loc][0][1] or bounded,
            "legal_article_identity_state": "HUMAN_CORRECTION_REQUIRED",
        }
    return result
