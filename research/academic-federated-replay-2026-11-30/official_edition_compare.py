#!/usr/bin/env python3
"""A bounded official-XML provision comparison: metadata vs extracted text.

The digest of a selected provision's P1group normalized itertext is compared
separately from original source bytes. This is NOT a legal significance or
applicability decision; all changed-source cases require qualified review.
"""
import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlparse

MAX_BYTES = 2_000_000
ALLOWED_HOST = "www.legislation.gov.uk"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def local(tag):
    return tag.rsplit("}", 1)[-1]

def provision_text(xml_bytes):
    if not isinstance(xml_bytes, bytes) or len(xml_bytes)>MAX_BYTES:
        raise ValueError("BAD_SIZE_OR_TYPE")
    root = ET.fromstring(xml_bytes)
    if local(root.tag)!="Legislation":
        raise ValueError("NOT_LEGISLATION_XML")
    groups=[e for e in root.iter() if local(e.tag)=="P1group"]
    if len(groups)!=1:
        raise ValueError("SECTION_GROUP_COUNT_NOT_ONE")
    # A heading by itself is not a substantive provision.
    actual_text=[e for e in groups[0].iter() if local(e.tag)=="Text"]
    if not any("".join(e.itertext()).strip() for e in actual_text):
        raise ValueError("EMPTY_PROVISION_TEXT")
    text=re.sub(r"\s+", " ", "".join(groups[0].itertext())).strip()
    if not text:
        raise ValueError("EMPTY_PROVISION")
    return text

def compare_editions(left, right, source_id):
    a,b=provision_text(left),provision_text(right)
    byte_equal=left==right
    text_equal=a==b
    state=("EXACT_BYTES_MATCH" if byte_equal else
           "BYTE_DIFF_TEXT_EQUAL_REVIEW" if text_equal else
           "BYTE_DIFF_TEXT_DIFF_REVIEW")
    return {
        "schema":"csoai.provision-extraction-pair-research/0.1",
        "source_subject":source_id,
        "left":{"bytes":len(left),"raw_sha256":sha(left),"extracted_text_sha256":sha(a.encode("utf-8"))},
        "right":{"bytes":len(right),"raw_sha256":sha(right),"extracted_text_sha256":sha(b.encode("utf-8"))},
        "raw_bytes_equal":byte_equal,
        "selected_provision_text_equal":text_equal,
        "selected_extraction":"exactly one Legislation/P1group; join itertext; collapse whitespace",
        "verdict":state,
        "legal_materiality":"NOT_DETERMINED",
        "effective_date_validated":False,
        "applicability_validated":False,
        "human_authority":"NOT_ESTABLISHED",
        "next_action":"SCOPE_QUALIFIED_REVIEW" if not byte_equal else "NO_NEW_CHANGED_BYTES_DETECTED",
        "limits":["XML metadata, annotations, amendments outside the selected P1group and commencement may affect legal meaning.",
                  "This does not establish that the official instrument is legally unchanged.",
                  "A client may not use this experiment to clear a regulation, token or insurance decision."]
    }

def fetch_official(url):
    parsed=urlparse(url)
    if parsed.scheme!="https" or parsed.hostname!=ALLOWED_HOST or parsed.port or parsed.username:
        raise ValueError("UNAPPROVED_ORIGIN")
    req=Request(url,headers={"User-Agent":"CSOAI-bounded-version-compare/0.1"})
    with urlopen(req,timeout=15) as r:
        if urlparse(r.geturl()).hostname!=ALLOWED_HOST or r.status!=200:
            raise ValueError("UNQUALIFIED_REDIRECT_OR_HTTP")
        body=r.read(MAX_BYTES+1)
    if len(body)>MAX_BYTES:
        raise ValueError("SOURCE_TOO_LARGE")
    return body

def main():
    p=argparse.ArgumentParser()
    p.add_argument("left",help="Official HTTPS URL of a specific statutory provision edition")
    p.add_argument("right",help="Official HTTPS URL of another point-in-time edition")
    p.add_argument("--subject",default="ukpga/2025/18/section/1")
    p.add_argument("--out")
    a=p.parse_args()
    aa=fetch_official(a.left);bb=fetch_official(a.right)
    report=compare_editions(aa,bb,a.subject)
    report["requested_urls"]=[a.left,a.right]
    report["observed_at"]=datetime.now(timezone.utc).isoformat()
    output=json.dumps(report,indent=2,sort_keys=True)+"\n"
    print(output)
    if a.out:
        with open(a.out,"w",encoding="utf-8") as f:f.write(output)
    if report["verdict"]!="EXACT_BYTES_MATCH":
        # Distinct exit code means a calling CI must not silently treat a source
        # change as a passed/current legal statement.
        raise SystemExit(2)

if __name__=="__main__":main()
