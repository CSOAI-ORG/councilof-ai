#!/usr/bin/env python3
"""Re-render the Hugging Face card batch from the live cards and the current generators.

READ-ONLY. This script never writes to Hugging Face, Kaggle or any other service.

For every manifest row that has a fix spec (hf/bundle/<folder>/FIXES.json) and is not held it:
  1. reads the live repo (public API) and its README.md at the current revision;
     deleted, private or gated repos are recorded as dropped-* and get no README;
  2. applies the current generators from scripts/hf, in the order the estate uses them:
     product_cards.render_hf (legacy shared inserts -> reuse guide) then
     hf-org-card.py clean_card (agent directives, typed counts -> axis_count_scrub pointers),
     then a small supplement for typed board-count forms axis_count_scrub does not yet know;
  3. merges the reviewed fix spec: YAML keys are only ADDED when absent (tags are unioned);
     configs, viewer, license, base_model and `on` are never touched, so a live configs block
     stays byte for byte; the body block between csoai-card-fixes markers is replaced or appended;
  4. adds a dated board line copied verbatim from GET https://councilof.ai/api/gspc
     (totals.public_count and totals.separation_public_count) plus the canonical pointer;
  5. holds (no README written) any card whose text still carries an internal name, a local
     path, an undated board count that differs from the live board, or no exact board line.

Writes hf/bundle/<folder>/README.md, README.diff, updates hf/hf_fix_manifest.csv (waves of at
most 25, by Hub downloads) and board_at_build.txt. push_hf_prs.py refuses to open PRs when the
live board no longer matches board_at_build.txt: re-run this script instead.
After building, run gate_bundle.sh (publication gate + brand gate over the bundle).

    python3 build_card_batch.py                 # from ops/hub-fixes/
"""
from __future__ import annotations
import argparse, csv, datetime as dt, difflib, hashlib, importlib.util, json, re, sys, time, urllib.request, urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "hf"))
import product_cards  # noqa: E402
_spec = importlib.util.spec_from_file_location("hf_org_card", ROOT / "scripts" / "hf" / "hf-org-card.py")
hf_org_card = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(hf_org_card)

UA = {"User-Agent": "csoai-hub-card-batch/1 (+https://github.com/CSOAI-ORG/councilof-ai)"}
BOARD_URL = "https://councilof.ai/api/gspc"
KIND_PATH = {"dataset": "datasets/", "model": "", "space": "spaces/"}
OPEN, CLOSE = "<!-- csoai-card-fixes:start -->", "<!-- csoai-card-fixes:end -->"
ADD_ONLY = ("language", "size_categories", "pretty_name", "library_name", "pipeline_tag", "task_categories")
DROP_SECTIONS = ("Subsets (configs)", "Dataset Viewer")   # configs/viewer are never changed here
BOARD_HEAD = "## Live board"
WAVE_SIZE = 25

# Undated typed board counts that axis_count_scrub.py (27 Nov canon) does not yet recognise.
# Same rule, same canon pointer; dated managed blocks are left alone. Upstream these patterns
# into scripts/hf/axis_count_scrub.py in a separate PR so the generators carry them too.
POINTER = "quote `totals.public_count` with `totals.separation_public_count`, read at viewing time"
SUPPLEMENT = [
    (re.compile(r"cite `?totals\.public_count`? \((?:\*\*)?\d+ ax(?:is|es) · \d+ measured(?: · \d+ unmeasured)?(?:\*\*)?(?: / \d+·\d+·\d+)?\)"), POINTER),
    (re.compile(r" Living GET \d+·\d+·\d+ \(axes·measured·empty\)\."), ""),
    (re.compile(r" Empty slots doctrine: live GET says \d+ empty now\."), ""),
    (re.compile(r"^- Board: https://councilof\.ai/api/gspc → \*\*\d+·\d+·\d+\*\* · `[^`]*`.*$"),
     "- Board: GET https://councilof.ai/api/gspc — " + POINTER + "."),
    (re.compile(r"\b\d+ axes · \d+ measured · [\d,]+ signed capsules · "), "live counts at https://councilof.ai/api/gspc · "),
]
# Internal names that must not appear on a public card. Written with character classes so this
# file does not itself carry the literals (the brand gate scans text files too).
CODENAMES = re.compile(r"s[o]vos|s[o]v[0-9]|\bs[o]v-|\bs[o]v\*|o[o]wm|o[w]em|v[e]nturi|c[l]awd|m[e]ok-him|d[o]rado|p[o]ntius|l[a]puta|c[i]bola", re.I)
LOCAL_PATH = re.compile(r"/Users/|/home/[a-z]|[A-Z]:\\\\Users\\\\|~/c[l]awd", re.I)
TYPED_COUNT = re.compile(r"\b(\d+) ax(?:is|es) · (\d+) measured|\b\d+·\d+·\d+\b")
DATED = re.compile(r"\b20\d\d-\d\d-\d\d|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* 20\d\d|"
                   r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d|\bread \d", re.I)


def supplement_scrub(text: str) -> str:
    from axis_count_scrub import DatedBlocks
    blocks, out = DatedBlocks(), []
    for line in text.split("\n"):
        if not blocks.inside(line):
            for rx, repl in SUPPLEMENT:
                line = rx.sub(repl, line)
        out.append(line)
    return "\n".join(out)


def content_holds(text: str, board_strings: tuple[str, str]) -> list[str]:
    """Reasons this rendered text must not be published as is (empty list = publishable)."""
    from axis_count_scrub import DatedBlocks
    reasons = []
    if CODENAMES.search(text):
        reasons.append("hold-codename")
    if LOCAL_PATH.search(text):
        reasons.append("hold-local-path")
    live_axes = re.match(r"(\d+) axes · (\d+) measured", board_strings[0])
    blocks = DatedBlocks()
    for line in text.split("\n"):
        if blocks.inside(line) or line.startswith("Board state read") or DATED.search(line):
            continue
        m = next(TYPED_COUNT.finditer(line), None)
        if m and not (live_axes and m.group(1) == live_axes.group(1) and m.group(2) == live_axes.group(2)):
            reasons.append("hold-board-drift")
            break
    if "TODO(owner)" in text:
        reasons.append("hold-todo")
    if board_strings[0] not in text or board_strings[1] not in text:
        reasons.append("hold-board-missing")
    return reasons


def get(url: str, raw: bool = False):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            return r.status, (body if raw else json.loads(body))
    except urllib.error.HTTPError as e:
        return e.code, None


def board() -> dict:
    code, j = get(BOARD_URL)
    if code != 200 or not j:
        sys.exit(f"board unreadable ({code}); refusing to render a board line")
    t = j["totals"]
    return {"public_count": t["public_count"], "separation_public_count": t["separation_public_count"],
            "read_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def board_section(b: dict) -> str:
    day = dt.datetime.strptime(b["read_at"][:10], "%Y-%m-%d")
    when = f"{day.day} {day:%b %Y}"
    return (f"{BOARD_HEAD}\n\nBoard state read {when} from [GET https://councilof.ai/api/gspc](https://councilof.ai/api/gspc): "
            f"{b['public_count']}; {b['separation_public_count']}. For a current figure, "
            f"{POINTER}. Measurement is not certification.\n")


def split_sections(block: str) -> list[str]:
    return [p for p in re.split(r"(?m)^(?=## )", block or "") if p.strip()]


def fm_segments(fm: str) -> list[tuple[str | None, str]]:
    """Top-level YAML key segments, kept as their original text."""
    segs, cur_key, cur = [], None, []
    for line in fm.split("\n"):
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:", line)
        if m:
            if cur:
                segs.append((cur_key, "\n".join(cur)))
            cur_key, cur = m.group(1), [line]
        else:
            cur.append(line)
    if cur:
        segs.append((cur_key, "\n".join(cur)))
    return segs


def dump(key, val) -> str:
    import yaml
    return yaml.safe_dump({key: val}, sort_keys=False, allow_unicode=True, width=1000).rstrip("\n")


def merge_yaml(text: str, spec: dict) -> tuple[str, list[str]]:
    import yaml
    m = re.match(r"\A---\n(.*?)\n---(\n|$)", text, re.S)
    fm, rest = (m.group(1), text[m.end():]) if m else ("", text)
    live = (yaml.safe_load(fm) if fm else {}) or {}
    done, out = [], []
    want = spec.get("set", {})
    for key, seg in (fm_segments(fm) if fm else []):
        if key == "tags" and isinstance(want.get("tags"), list) and isinstance(live.get("tags"), list):
            add = [t for t in want["tags"] if t not in live["tags"]]
            if add:
                seg = dump("tags", live["tags"] + add)
                done.append("add tags: " + ", ".join(add))
        out.append(seg)
    for key in ("tags",) + ADD_ONLY:
        if key in want and key not in live:
            out.append(dump(key, want[key]))
            done.append(f"add {key}: {json.dumps(want[key], ensure_ascii=False)}")
    if not done:
        return text, []
    body = "\n".join(out).strip("\n")
    return f"---\n{body}\n---\n" + (rest if m else "\n" + rest), done


def render_block(spec: dict, live_body: str, b: dict) -> tuple[str, list[str]]:
    keep, notes = [], []
    has_citation = bool(re.search(r"(?m)^#+ *Citation\b|@misc\{|@dataset\{|@software\{", live_body))
    has_limits = bool(re.search(r"(?m)^#+ *(Limitations|Known limitations)\b", live_body))
    for sec in split_sections(spec.get("block") or ""):
        if not sec.startswith("## ") or "TODO" in sec:
            # 21 Nov placeholders (an H1 plus "TODO(owner)" text) are never published
            continue
        title = sec.split("\n", 1)[0][3:].strip()
        if title in DROP_SECTIONS or title == BOARD_HEAD[3:]:
            continue
        if title == "Citation" and has_citation:
            continue
        if title.startswith("Limitations") and has_limits:
            continue
        keep.append(sec.strip() + "\n")
        notes.append(f"add section: {title}")
    keep.append(board_section(b))
    notes.append("add dated live-board line")
    return OPEN + "\n\n" + "\n".join(keep) + "\n" + CLOSE + "\n", notes


def render(repo: str, kind: str, info: dict, readme: str, spec: dict, b: dict) -> tuple[str, list[str]]:
    notes = []
    row = {"id": repo, "kind": kind, "sha": info["sha"], "private": info.get("private"), "readme": readme,
           "files": [s["rfilename"] for s in info.get("siblings", [])]}
    text, n = product_cards.render_hf(row)
    if n:
        notes.append(f"product_cards: {n} legacy shared insert(s) reduced, reuse guide added")
    text2, ch = hf_org_card.clean_card(repo, kind, text)
    if text2 != text:
        notes.append(f"hf-org-card scrub: {len(ch)} line(s)")
    text3 = supplement_scrub(text2)
    if text3 != text2:
        notes.append("typed board count -> canon pointer (supplement to axis_count_scrub)")
    text, yn = merge_yaml(text3, spec.get("yaml", {}))
    notes += yn
    # a fix block from an earlier merged batch is replaced, never duplicated
    text = re.sub(r"\n*" + re.escape(OPEN) + r".*?" + re.escape(CLOSE) + r"\n?", "\n", text, flags=re.S)
    block, bn = render_block(spec, text, b)
    notes += bn
    return text.rstrip("\n") + "\n\n" + block, notes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", default=str(HERE / "hf" / "hf_fix_manifest.csv"))
    ap.add_argument("--bundle", default=str(HERE / "hf" / "bundle"))
    ap.add_argument("--sleep", type=float, default=0.3)
    a = ap.parse_args()
    b = board()
    (HERE / "board_at_build.txt").write_text(f"{b['public_count']}\n{b['separation_public_count']}\n{b['read_at']}\n")
    rows = list(csv.DictReader(open(a.manifest, newline="", encoding="utf-8")))
    fields = list(rows[0].keys())
    for extra in ("live_revision", "proposed_sha256", "reach_downloads", "render_notes", "hold_source"):
        if extra not in fields:
            fields.append(extra)
    bundle = Path(a.bundle)
    for row in rows:
        folder = bundle / row["folder"] if row.get("folder") else None
        spec_path = folder / "FIXES.json" if folder else None
        if not spec_path or not spec_path.exists():
            continue
        for f in ("README.md", "README.diff"):
            (folder / f).unlink(missing_ok=True)
        wave = row.get("wave", "")
        if (wave.startswith("hold") and row.get("hold_source") != "content") or wave == "source-script":
            row.update(proposed_sha256="", live_revision="", render_notes=row.get("render_notes") or "held: no card rendered")
            continue
        spec = json.loads(spec_path.read_text())
        repo, kind = row["repo"], row["kind"]
        code, info = get(f"https://huggingface.co/api/{kind}s/{repo}")
        if code != 200 or not info:
            row.update(status=f"dropped-{'gone-or-private' if code in (401, 404) else code}", wave="none", proposed_sha256="")
            continue
        if info.get("private") or info.get("gated") or info.get("disabled"):
            row.update(status="dropped-" + ("private" if info.get("private") else "gated" if info.get("gated") else "disabled"),
                       wave="none", proposed_sha256="")
            continue
        code, raw = get(f"https://huggingface.co/{KIND_PATH[kind]}{repo}/resolve/{info['sha']}/README.md", raw=True)
        if code != 200:
            row.update(status="dropped-no-readme", wave="none", proposed_sha256="")
            continue
        live = raw.decode("utf-8")
        new, notes = render(repo, kind, info, live, spec, b)
        row.update(live_sha256=hashlib.sha256(raw).hexdigest(), live_revision=info["sha"],
                   reach_downloads=str(info.get("downloads", 0)))
        holds = content_holds(new, (b["public_count"], b["separation_public_count"]))
        if holds:
            row.update(wave=holds[0], hold_source="content", status="held", proposed_sha256="",
                       render_notes="held: " + ", ".join(holds))
            continue
        (folder / "README.md").write_text(new, encoding="utf-8")
        diff = difflib.unified_diff(live.splitlines(True), new.splitlines(True),
                                    f"a/{repo}/README.md (live {info['sha'][:12]})", f"b/{repo}/README.md (proposed)")
        (folder / "README.diff").write_text("".join(diff), encoding="utf-8")
        row.update(status="changed" if new != live else "unchanged", hold_source="", wave="candidate",
                   proposed_sha256=hashlib.sha256(new.encode()).hexdigest(), render_notes="; ".join(notes),
                   changes="; ".join(n for n in notes if not n.startswith("add dated")) or "dated live-board line only")
        time.sleep(a.sleep)
    elig = [r for r in rows if r.get("wave") == "candidate" and r.get("status") == "changed"]
    elig.sort(key=lambda r: (-int(r.get("reach_downloads") or 0), r["repo"]))
    for i, r in enumerate(elig):
        r["wave"] = f"wave{i // WAVE_SIZE + 1}"
    with open(a.manifest, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})
    print(json.dumps({"board": b, "rendered": len(elig)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
