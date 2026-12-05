#!/usr/bin/env python3
"""Replace every email address in the given text files with
<redacted:domain=<domain>;sha256=<sha256 of the lowercased address>>.

Also catches the encoded forms the repo's outside-email guard decodes (%40, &#64;, &#x40;, &commat;) and
addresses inside mailto: links. Writes OUT_DIR/<name>; prints counts only (never an address).
  python3 redact_emails.py OUT_DIR FILE...
"""
import hashlib
import os
import re
import sys

AT = r"(?:@|%40|&#0*64;|&#x0*40;|&commat;)"
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+\-])([A-Za-z0-9._%+\-]{1,64})" + AT +
                   r"((?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24})(?![A-Za-z0-9\-])", re.I)


def token(local, domain):
    addr = f"{local}@{domain}".lower()
    return f"<redacted:domain={domain.lower()};sha256={hashlib.sha256(addr.encode('utf-8')).hexdigest()}>"


def redact(text):
    n = 0

    def rep(m):
        nonlocal n
        local = m.group(1)
        if local.lower().endswith("%"):  # never split a percent-escape
            return m.group(0)
        n += 1
        return token(local, m.group(2))
    return EMAIL.sub(rep, text), n


def main(out_dir, *files):
    os.makedirs(out_dir, exist_ok=True)
    total = 0
    for f in files:
        s = open(f, encoding="utf-8").read()
        r, n = redact(s)
        open(os.path.join(out_dir, os.path.basename(f)), "w", encoding="utf-8").write(r)
        print(f"{os.path.basename(f)}: {n} address(es) redacted")
        total += n
    print("total", total)


if __name__ == "__main__":
    main(*sys.argv[1:])
