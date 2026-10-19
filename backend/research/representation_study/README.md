# MiniLM representation study

Three bounded alternatives failed the preregistered development screen. Keep
serving/indexes unchanged; do not run held-out evaluation for a rejected candidate.
See [protocol](../../../docs/research/representation-study-protocol.md) and
[quantitative findings](../../../docs/research/representation-study-results.md).

Inputs reuse immutable `semantic_upgrade` snapshots, vectors, grouped development
queries and 1,421 previously blinded AI labels. No independent human judgments.
Corpus audit and qualitative examples also use the frozen `asian_catalog`
expanded snapshot. No source acquisition, provider call or database write occurs.

From `backend`, use the existing pinned `.semantic-model` directory:

```powershell
.venv/Scripts/python -m research.representation_study.study --cache <scratch>/representation-cache.json.gz
.venv/Scripts/python -m research.representation_study.examples --cache <scratch>/representation-cache.json.gz
.venv/Scripts/python -m pytest tests/test_representation_study.py
.venv/Scripts/ruff check .
.venv/Scripts/ruff format --check .
```

Put intermediate cache files outside the repository. The single-text encoding
batch preserves baseline int8 behavior. Model files are checked by the serving
encoder; hashes bind study code, snapshots, vectors, labels, development queries,
query manifest, encoder files and runtime versions. Examples refuse changed study
inputs. Research code reuses the existing metric implementation. `minilm_current`
is a compatibility key meaning the **current evidence/raw-cosine** baseline here;
all systems bypass query guards equally. Serving guards remain unchanged.

- `data-audit.json`: full active-catalog representation/metadata/token audit.
- `development-metrics.json`: conditional judged-pool metrics, group-bootstrap
  intervals, subgroup diagnostics, full-catalog precision bounds, correlations,
  dimensionality and lineage. Unknown relevance is never assumed negative.
- `development-conditional-rankings.json.gz`: matched judged-pool rerankings.
- `development-full-rankings.json.gz`: all original eligible IDs per query/system.
- `selection.json`: frozen rejection and best candidate for qualitative inspection;
  it authorizes no serving change and opens no held-out split.
- `expanded-examples.json.gz`: all 24 first-English development queries and each
  system's top-five source evidence on 884 browseable / 442 meal candidates.
  These are unblinded diagnostics, not additional relevance metrics.

Artifacts are generated deterministically (sorted JSON, gzip mtime zero).
Do not overwrite historical `phase2` or `semantic_upgrade` artifacts. A future
representation experiment needs a distinct protocol and outputs. Do not use
post-selection examples to quietly tune this completed comparison.

## Verification

Local validation passed 692 backend tests (including six new research boundary
tests), Ruff lint/format, Flutter analysis, 176 Flutter tests and 92 Android
release-safety checks. The full backend and Flutter runs needed normal host
execution after Windows app-sandbox stalls; the backend suite took 81.93 seconds.
The historical raw-cosine top ten reproduces for all 54 development queries.

The external development Word history received one six-paragraph entry on a new
page. All previous document XML bytes and 16 other ZIP members were preserved;
all 57 prior pages have identical extracted text and identical 96-dpi pixels.
The new page was visually reviewed using hidden Word PDF export and bundled
Poppler because the normal DOCX renderer had no LibreOffice on this Windows
runtime. The final document has 58 pages.

No serving, Flutter, index, dependency, schema or deployment configuration changed.
The Dockerfile copies `app`, not research modules. Final remote CI status is linked
on [PR #34](https://github.com/Valtern/Cravewise/pull/34). Seven read-only development
HTTP checks passed: health, 884 browseable / 442 meal counts, semantic ordering,
final-page four cards, and zero-budget exclusion with and without craving. No
runtime Docker input changed, so this research requires no serving activation.
`verification.json` records the local, reproduction, Word-preservation and
development-smoke evidence. No main merge or Android publication is part of this
change.
