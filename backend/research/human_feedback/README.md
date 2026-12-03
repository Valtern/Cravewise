# Human feedback analysis and offline prototypes

This package adds reproducible analysis and **offline-only** prototypes. It is
not imported by application or study serving. Read the
[findings](../../../docs/research/human-feedback-results.md),
[audit protocol](../../../docs/research/human-feedback-protocol.md) and
[fixed comparison plan](../../../docs/research/retrieval-polish-protocol.md).

## Protected human export

Use the documented local researcher dashboard/export in `study/OPERATIONS.md`.
Never put an access key in a command line, log or Git. Preserve the initial
manifest, one original search response per search, closing manifest, acquisition
timestamps and SHA256 hashes in owner-restricted storage; make a separate analysis
copy. The analyzer accepts that directory (`manifest.json`, `closing-manifest.json`,
`search-*.json.gz`) or the documented manifest-first JSONL/gzip download.

Freeze query-validity labels before joining outcomes, in manifest search order:
`{"labels":[{"row":"S001","category":"food"}]}`. Categories are `food`,
`mixed` and `non_food`. The local output includes per-person diagnostics and is
**private**. Run from `backend`, supplying actual protected absolute paths:

```powershell
.\.venv\Scripts\python.exe -m research.human_feedback.analysis `
  --export-directory <protected-analysis-directory> `
  --validity <protected-validity-file> --output <protected-aggregate-file>
```

For publication call `publication_summary(result)` and review its output. It
removes per-person outcomes and event sequences, retaining aggregate histograms.
`human-aggregate.json` is the reviewed seven-search aggregate, not raw evidence.
It cannot independently reproduce the private export or source checks. Research
consent does not imply training consent. Recheck withdrawal markers and the
90-day retention boundary before reuse; delete/restrict local records and derived
outputs as required. No private records are test fixtures or sent to external AI.

### Replaying historical questions

The December replay used the original wording and preferences on 942 recipes. From
the backend directory, `python -m research.human_feedback.retrospective` takes
`--export-directory`, `--current-manifest` and `--results`. Supply protected paths
and a newly fetched study manifest. The `cohort` subcommand writes
`cohort.json.gz` into an existing owner-only results directory. Use that file
with the four-arm runner's `--cohort` option and the dated catalog. Run all
models locally. The `score` subcommand also takes `--original-snapshot`,
`--snapshot` and `--output`. It publishes aggregate bounds after checking
recorded preferences, recipe identity, displayed fields and eligibility.
Apply the original study's retention and withdrawal rules to private replays.
The archived public result contains no search-level records.

## Offline comparison reproduction

No database, model download, GPU, paid service or private participant data is
required. Existing development artifacts under `research/stage_aware/` supply
public recipe evidence and **already-consumed AI labels**.

```powershell
.\.venv\Scripts\python.exe -m research.human_feedback.benchmark evaluate
.\.venv\Scripts\python.exe -m research.human_feedback.catalog_diagnostics
.\.venv\Scripts\python.exe -m pytest -q tests/test_human_feedback_analysis.py tests/test_retrieval_polish.py
```

Evaluation checks frozen source/policy/input hashes, exact quoted evidence and
complete pooled top-five grade coverage, then reproduces `polish-metrics.json`.
Ranks, labels, counts and structure are exact; calculated floats have a `1e-12`
absolute comparison tolerance for Python 3.11/3.12 summation differences.
Synthetic analysis tests exercise invalid/missing records;
prototype integration tests call real Phase 1 filtering. Source hashes normalize
text checkout line endings so Windows CRLF does not invalidate unchanged code.

To independently reconstruct inputs and rankings without overwriting the frozen
experiment, use `benchmark prepare --output-dir <fresh-empty-directory>`.
Timing fields vary; compare ranking permutations and audit cards, not compressed
output bytes containing new runtimes. The preparation refuses nonempty folders.
Do not regenerate human labels, rerun on the seven private queries or represent
reconstruction as a new independent experiment.

| Artifact | Purpose |
|---|---|
| `analysis.py`, `human-aggregate.json` | Consent-aware local analysis and reviewed public aggregate |
| `fusion.py` | Fixed full-query RRF60 policy; all three variants rejected for serving |
| `polish-input.json.gz`, `polish-freeze.json` | Selected 24 consumed development groups and provenance hashes |
| `polish-output.json.gz` | Full baseline/variant/reference permutations and original measured timings |
| `polish-audit-cards.json.gz`, `polish-audit-mapping.json` | System/rank-blinded public-source cards and join keys |
| `polish-source-audit.json` | Primary Codex AI assessment of 89 new and eight calibration pairs |
| `polish-metrics.json` | Pooled comparisons, coverage, stability and conditional bootstrap |
| `presentation.py`, `catalog_diagnostics.py` | Offline display formatting and read-only catalog audit |
| `ingredient-preview.html`, `ingredient-preview.json`, `catalog-diagnostics.json` | Twelve deterministic public-source examples and aggregate diagnostics |

Audit SHA256:
`2dbdd49b5a595283e0d27c31da3bbe67417786565821697ac45f14a9c35c131c`.
The original calibration labels are retained even when a new assessment differs.
The new source audit is development AI evidence, never independent human validation.
The preview preserves canonical identity and original text, reuses only supported
existing catalog amounts and leaves unknown amounts unknown. It does not translate
source quantities. No current UI, ranking policy, source catalog or GPU worker
changes. See the [proposed separate follow-up](../../../docs/research/human-feedback-follow-up.md).
