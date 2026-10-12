# Catalog milestone development verification

Verified on 12 October 2026. Implementation `bbc90abdd3ae35080e5fcb45a2d7d0d13bc590bf`
passed push CI [38243754901](https://github.com/Valtern/Cravewise/actions/runs/38243754901),
PR CI [38244289893](https://github.com/Valtern/Cravewise/actions/runs/38244289893),
and Android verification [38244289973](https://github.com/Valtern/Cravewise/actions/runs/38244289973).
The subsequent ranking audit passed the complete **617-test** backend suite and
Ruff lint/format. Flutter analysis, 176 Flutter tests, 92 Android safety checks and
the signed local 0.7.1+20 build passed. No physical Android device was connected.

## Deployment and guarded activation

Railway development deployment `b1580e30-71da-4a87-bf54-0fe4ccbef49c` was successful;
its Details view identified the exact implementation commit and experimental
source branch. `/health` returned `{"status":"ok"}`. One replica, two vCPUs and
1 GB remain configured. The existing price worker's last run succeeded.

The guarded activation targeted only development host
`ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech`, Neon branch
`br-jolly-violet-b33yo61k`. Dry run and committed activation agreed: 395 new
recipes, 401 new operational ingredients, zero added prices and zero existing
recipe edits. Existing household models updated 367 new recipes with 3,477 total
estimates. Repeat activation and quantity promotion both report zero changes.
No migration, startup acquisition, production write or infrastructure change was
needed.

A fresh public-catalog export confirms 702 active records, 708 ingredients and
100 inactive fixtures. Every original recipe/source/line/tag record (307), every
original ingredient record (307), and all 781 captured price/evidence records
are unchanged. Preservation checked prices by ID against all stored records:
customer hydration filters archived references, so equating hydrated lists with
stored history would give a false failure.

## Live behavior and coverage

Ordinary and semantic traversals returned the same **698 unique recipes** across
seven bounded API batches. Semantic status remained `semantic`; order changed,
with one stable revision throughout each traversal. The final five-card slice at
offset 695 contains exactly the last three ranked recipes. Together with the
Flutter five-card tests, this provides 140 visible pages with complete reachability.
All returned recipes retain license links and source credits.

| Scope | Pantry | No limit | 300 TWD |
|---|---|---:|---:|
| All recipes | Empty | 698 | 82 |
| All recipes | 14 documented staples | 698 | 110 |
| Meals | Empty | 335 | 14 |
| Meals | 14 documented staples | 335 | 21 |

Every returned numeric-budget result has a known cost within the limit. Only two
new meals qualify in the last scenario. Live vegan results (67) contain declared
vegan tags and no prohibited animal/dairy/egg tags; dairy/peanut and explicit
chicken-exclusion samples pass. Cook-now with staples returns 15 recipes with no
missing required identities; empty cook-now and empty zero-budget both return zero.
The first exclusion reasons remain visible. No limit does not imply known cost.

Traversal HTTP median was 7.828 seconds, maximum 21.795 seconds, including network
and response transfer while a read-only catalog export also ran. Three subsequent
streamed checks using a 15-second read timeout passed: all-category first/last
batches took 8.180/6.479 seconds and Meals took 4.661 seconds. Headers arrived in
7.112/6.298/4.315 seconds. The measured first all-category semantic batch transfers
271,704 gzip bytes for 2,026,937 decoded bytes; Meals transfers 283,091 gzip bytes
for 2,119,188 decoded bytes. This bounded sample is not a load or Android hardware
performance guarantee. Existing bounded concurrency, gzip and client batch cache
remain important.

## Ranking review and documentation preservation

The expanded diagnostic reuses the original 24 queries, property predicates and
frozen query vectors, without tuning the algorithm or overwriting old results.
Dense nDCG@5 is 0.646575 versus historical 0.800095; precision@5 is 0.508333 versus
0.466667. Expanded lexical nDCG@5 is 0.511643. Chilled noodles, cold crunchy sides
and combined attributes remain failures. These are source-property diagnostics,
not fresh held-out or independent human relevance judgments. Full reproducible
results are in `backend/research/catalog_expansion/ranking.json`.

One 759-word entry was appended to the required Word development log. It now has
56 pages; all **54 historical pages are pixel-identical**, all 702 original
paragraphs and every other ZIP part are unchanged. Both appended pages were
visually inspected. The packaged renderer lacked LibreOffice; installed Microsoft
Word exported read-only PDFs and bundled PDFium rendered the comparison images.
Final DOCX SHA-256:
`d3a3d7ac4038b96597e8cfaab756e26cd3aa88e0e5f2efe47be560a63355caab`.

`backend/research/catalog_expansion/development_verification.json` records the
activation, preservation, request counts/revisions/timings and Word QA without
credentials or customer data. The broader source/category/ingredient report is
[catalog-expansion.md](catalog-expansion.md).

## Integration authorization

[PR 32](https://github.com/Valtern/Cravewise/pull/32) contains this milestone.
The user explicitly authorized merging after final CI and Railway checks, then
waiting for main CI/CD and fixing/repeating failures. Final head checks and
integration happen after this verification-record commit; their exact run and
deployment status is verified in the completed task. The existing automated
Android workflow handles publication. No manual Android publication is performed.

The catalog reaches 698/700 without promoting unresolved candidates. Remaining
limitations are numeric-budget coverage, 230 quarantined candidates, the expanded
ranking failures above, independent relevance/sensory validation and hardware
measurement. No significant functionality was removed in this development stage.
