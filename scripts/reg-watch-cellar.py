"""Project version relationships for one exact CELEX subject from a Cellar RDF notice."""
import json
import re
import sys
import xml.etree.ElementTree as ET
from urllib.parse import unquote

CDM = "{http://publications.europa.eu/ontology/cdm#}"
RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
PREDICATES = {
    "resource_legal_amended_by_resource_legal": "amended_by",
    "resource_legal_amendment_proposed_by_resource_legal": "proposed_amendment",
    "resource_legal_consolidated_by_act_consolidated": "consolidated_by",
    "resource_legal_corrected_by_resource_legal": "corrected_by",
    "resource_legal_corrigendum_by_resource_legal": "corrected_by",
    "resource_legal_repealed_by_resource_legal": "repealed_by",
}
PREFIX = "http://publications.europa.eu/resource/"


def project(celex, stream):
    root = ET.parse(stream).getroot()
    if root.tag != RDF + "RDF" or not re.fullmatch(r"3\d{4}[A-Z]\d{4}", celex):
        raise ValueError("Unexpected Cellar notice")
    records = [
        row for row in root
        if row.get(RDF + "about") == PREFIX + "celex/" + celex
        or row.findtext(CDM + "resource_legal_id_celex") == celex
    ]
    if not records:
        raise ValueError("Requested CELEX subject absent from Cellar notice")
    act = celex[1:]
    own_consolidation = re.compile(
        rf"(?:consolidation/{act}/|celex/0{act}-)\d{{8}}(?:_\d+)?"
    )
    relations = set()
    for record in records:
        for item in record:
            if not item.tag.startswith(CDM):
                continue
            kind = PREDICATES.get(item.tag.removeprefix(CDM))
            if kind is None:
                continue
            target = item.get(RDF + "resource", "")
            if not target.startswith(PREFIX):
                raise ValueError("Unrecognised Cellar relationship target")
            target = target.removeprefix(PREFIX)
            # The act's Cellar notice also links consolidations of related acts.
            # Only editions of this act belong in its version fingerprint.
            if kind == "consolidated_by" and not own_consolidation.fullmatch(unquote(target)):
                continue
            relations.add((kind, target))
    return [[kind, target] for kind, target in sorted(relations)]


if __name__ == "__main__":
    print(json.dumps(project(sys.argv[1], sys.stdin.buffer), separators=(",", ":")))
