# 1,085-recipe research run

This is a frozen development evaluation, with no human ratings. The evaluated compressed catalog SHA-256 is `7e6f0e9afe261de0a669b1c578fe65e4a4a6f9e7342b0eebaede2a9f2000a5ae`; its uncompressed SHA-256 is `76685e661147d5c1cee3573fb0919250a12250c8756ea5818559e52cf8c6d3eb`. The full snapshot may be held for additional corrections. These research results stand for this exact SHA, not for a subsequently corrected catalog or a serving release.

`cards.json.gz`, `manifest.json` and `correction-audit.json` preserve the final compiled cards and their history. `hybrid.json.gz` is the evaluated hybrid index. `baseline.json.gz`, `cpu-arms.json.gz` and `arm3-checkpoint.json.gz` preserve the original inputs named in `review-manifest.json`; `four-arm-run.json.gz` preserves all four complete orders and actual actions. The original packet and mapping are unchanged; keep the mapping away from reviewers. The 50-card faithfulness packet and key are blank and have not been reviewed. Proxy files contain historical AI-grade bounds, not human outcomes. API and ranking timings are local measurements, not Railway observations.

`sha256.json` hashes archived bytes and repository references, including the evaluated catalog, cohort, runner and public-source evidence archives. The manifest additionally pins ordered canonical source hashes, card bytes, compiler provenance and model files. The original full catalog is referenced rather than duplicated at `backend/research/everyday_sources/reviewed-1085-catalog.json.gz`. Existing repository code and pinned model artifacts are needed to rerun computations; this archive alone is not a self-contained model distribution.

From `backend`, using the project's Python environment with `numpy`, `tokenizers` and application dependencies installed:

```powershell
.\.venv\Scripts\python.exe -m research.culinary_cards.results-1085.verify
```

The check verifies byte hashes, all 1,085 canonical source/card bindings, the four complete eligible-set permutations for all 124 requests, baseline/CPU/checkpoint provenance, all blind pools and the exact regenerated 50-card audit including stratification. It requires the pinned MiniLM tokenizer at `backend/.semantic-model/tokenizer.json`. Hash references to code will fail if those files subsequently change; preserve matching historical versions to reproduce the run.

`ceiling-context.json` was recomputed with `ceiling_context.py` against the archived baseline and local pinned Qwen tokenizer directories. Its full-eligible scan is an upper-scope diagnostic: 73 of 77,189 eligible pairs for unguarded requests exceed the reranker limit, while none exceeds the verifier limit. The comparator only reranks up to 80 and verifies up to 20 per request, so those 73 are not a measured number of truncated actual comparator calls. The models themselves are not included.

Build the development-only, blank offline assignments from the repository root:

```powershell
python backend/research/culinary_review_tool/review_tool.py build --packet backend/research/culinary_cards/results-1085/review-packet.json.gz --output study/.sites-runtime/culinary-build/review-kit-1085
```

The kit has 1,303 unique pairs, 195 assigned twice (14.965% of unique pairs), and 1,498 assignments: 374, 375, 375 and 374 per reviewer. It does not measure agreement or review time, establish full-scope answerability, or authorize recruitment. Follow the kit instructions and distribute only each reviewer's own assignment if review is separately authorized.

## Follow-up measurements

The coarse Qwen reranker received 6,588 actual query and recipe pairs. Eleven exceeded its 1,536-token limit. Repeating those eleven requests with a 2,048-token limit changed nine complete rankings. The displayed top five stayed in the same order for all eleven. The other 113 requests had identical comparator inputs or followed the existing guard. The sensitivity report includes the two top-five lists and complete replacement orders.

The same-session end-to-end benchmark measured warm hybrid API p95 of 1,455 ms before the serving optimization and 1,042 ms after it. Ordinary moved from 1,295 ms to 1,109 ms. These were sequential local ASGI requests against SQLite. The earlier 2,638 ms hybrid p95 comes from a different session. The 26 response comparisons cover pagination, restrictions, price changes and fallback.

The original cohort bytes are preserved in `cohort-input.json.gz`. The verifier compares their byte digest to the ranking baseline and their decoded requests to the project cohort, regardless of checkout line endings.
