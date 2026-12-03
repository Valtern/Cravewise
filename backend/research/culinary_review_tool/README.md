# Offline review kit

This is a **development demonstration**: 124 existing development-only requests and their pooled cards are not genuine human cravings or human ratings. No grades are supplied. Do not recruit or contact anyone as part of this kit.

The coordinator gives each of four independent reviewers only their own `assignment-N.html`, using separate devices or isolated browser profiles. Choose four distinct anonymous reviewer codes; no names or contact information. Never give reviewers the mapping, summary of who overlaps, or other reviewers' exports. Each file is self-contained: open it locally in a modern browser, with no server, account, or network. Original source URLs are intentionally not links; evidence is displayed as text. The other assignment files are for the coordinator to distribute separately if a real review is later authorized.

Work in small sessions; use Save and next or Skip, Pause, and Export progress. Browser storage is local to the file/profile and can be cleared or unavailable. Export a backup each session; restore it in the same assignment using the same reviewer code. Exports contain judgments and notes, so keep them local and avoid identifying or sensitive information. Focused, visible time while the timer runs is accumulated per card, including focused idle time. The timer pauses on loss of focus or when hidden; resume manually. A pause does not save an incomplete judgment. Correct a saved judgment by navigating back, editing, and saving again. Exports contain only saved records plus resumable drafts, never an inferred grade.

Assignments are deterministic using the documented seed in `assignment-summary.json`. Each distinct query–blind-card pair appears once; 15% (rounded to nearest integer, half up) are selected by SHA-256 ordering and assigned once more to a different assignment. This denominator is unique pairs, not the number of ratings or requests. All four assignments have nearly equal pair counts. Distribution is balanced by count, not by language, cohort, query, source or arm; inspect those dimensions separately before a real study. Overlap is preassigned, not dependent on agreement or outcomes. Independent ratings and actual review time must be retained; measure agreement and adjudicate disagreements without averaging, with the adjudicator recording decisions separately. Overlap at pair level does not make reviewer independence automatic.

A coordinator, after review and explicit adjudication, can convert one chosen numeric decision per blind card using the private mapping held separately from this kit:

```
python backend/research/culinary_review_tool/review_tool.py convert --adjudicated PATH_TO_ADJUDICATED_JSON --map PATH_TO_PRIVATE_REVIEW_MAP_JSON_GZ --output PATH_TO_LABELS_JSON
```

The input is a JSON array of records or an object with a `records` array, containing `query_id`, `card_id`, and integer `grade`; the exported record shape can be used only after duplicates and disagreements are adjudicated. Conversion rejects unresolved, duplicate, unknown and mismatched IDs. It emits `judgments` with `query_id`, `recipe_id`, and integer `grade` plus an empty `answerability_reviews` array, the shape expected by `evaluate.py`. It does not adjudicate, infer missing labels, or establish answerability. The evaluator requires every pooled pair to have a numeric adjudicated grade; resolve unresolved judgments through a separate review or do not evaluate that run. Preserve original exports, contradictions, reasons and timing separately: they are not in evaluator labels. Full eligible-scope answerability and clarification/no-match review remain separate. The private mapping and frozen run stay with the coordinator.

To reproduce this kit, from the repository root:

```
python backend/research/culinary_review_tool/review_tool.py build --packet backend/research/culinary_cards/results-927/review-packet.json.gz --output study/.sites-runtime/culinary-build/review-kit-927
```

For a future independent cohort, see the blank template and instructions. This demonstration is not the future cohort.

### Short review sessions

Add `--cards-per-session 20` to the build command and use a fresh output directory. Each numbered reviewer receives a sequence of offline files containing at most 20 cards apiece. The summary lists the filenames under that reviewer’s number. Hand out one file at a time and keep the original reviewer assigned to all parts of that number so duplicate judgments stay independent. Each file has its own save and export identity. Pooling, card order and total coverage are preserved. Each exported file remains a partial contribution until the coordinator adjudicates the frozen set.
