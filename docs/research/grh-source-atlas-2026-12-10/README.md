# GRH source atlas — two formal proof editions

Research-only source-navigation aid, 10 December 2026. The upstream proof is by Levent Alpöge with Claude; the shorter editions are from the lsernau/grh-lean project. This is not a new mathematical proof, proof-checker result, GSPC board score, or independent acceptance.

## Measured source structure

Exact upstream revision: [72fead102f663d5c7a407964a13dc0cf9d977207](https://github.com/lsernau/grh-lean/tree/72fead102f663d5c7a407964a13dc0cf9d977207). The source project identifies its license as Apache-2.0; upstream attribution and notices remain with its original source.

| Edition | Lean source modules | Local lexical import edges | Modules reachable from Main |
| --- | ---: | ---: | ---: |
| Readable | 803 | 1,733 | 803 |
| Compact | 794 | 1,398 | 794 |

All 1,597 source files in the two src trees matched the immutable Git tree blob IDs and lengths. The lexical graphs are acyclic. Both statement files match exactly. Of 74 shared module names, 73 have different bytes. This shows that a stable statement need not imply stable implementation structure. It says nothing by itself about mathematical validity.

The atlas contains source SHA-256, Git blob identity, module name, bytes and lexical header imports; it contains no copied proof bodies. It does not identify theorem-level dependencies, formal axioms, proof validity or equivalence between intermediate lemmas. External Mathlib imports are not expanded. Header extraction is deliberately lexical and is not a Lean parser.

## Guided reading

Start at Statements and Main, then follow the upstream compact GUIDE.md to New.Main and the three estimates in the Endgame modules. The upstream guide describes short forms, enough forms and integral forms as the principal ingredients of its main inequality. These descriptions are reading pointers, not a proof reconstructed by this atlas.

- [Upstream compact guide](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/GUIDE.md)
- [Waterloo independent verification and explanation](https://math.uwaterloo.ca/~mrubinst/alpoge_claude_grh/)
- [MIT shorter-proof verification](https://math.mit.edu/~drew/shortgrh/)
- [Lean and Mathlib joint statement](https://leanprover-community.github.io/blog/posts/riemann-hypothesis/)

## Reproduce and inspect

Use Python 3 and an authorised GitHub CLI with ordinary public-repository read access. Copy the source_atlas.py generator into a fresh working directory with enough space. Run it there. It downloads a bounded pinned source archive and compares every included Lean source blob to the upstream Git tree before generating atlas.json and summary.json. A second run on the same archive produced identical bytes. Do not treat a source digest or successful graph traversal as a kernel check.

Run atlas_query.py with an edition and module name to see that module's local import dependencies and direct dependants, and the number of transitively reachable local modules. This helps a reader navigate the formal source while keeping the source inventory distinct from a proof checker. Run test_atlas.py before using the navigator.

The original source archive is not redistributed in this pack. Full Lean kernel replay was not run by the Council. No new proof, signature, legal determination, or execution authority is claimed.
