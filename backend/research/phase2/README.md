# Phase 2 reproducibility package

This package contains preliminary source-property diagnostics and a separate
AI-assisted qualitative review. Neither is independent human validation.

Run from `backend`, with Python 3.11+ and `pip install -e ".[dev]"`:

```powershell
python -m research.phase2.run
python -m pytest tests/test_semantic.py
```

The normal evaluation uses committed vectors and a frozen development snapshot;
it requires no database, model download, credentials or external inference.
`tests/test_semantic.py` recomputes and compares the complete diagnostic results.
Outputs are `results.json`, `judgments.json` and the blank `human_review.csv`.
The last file pools the top five candidates from all seven methods, in fixed
hash order without method names or diagnostic labels. Preserve independent
reviewer responses separately before rerunning, which regenerates the blank sheet.

Recipe vectors for this historical experiment are frozen in `recipe_vectors.json.gz`
(file SHA-256 `1fe64a00481f8bda2d0d21687cc3e810dc5be8d0d2cd47144676e8786ae0bc07`).
Catalog expansion uses a separate serving index and reuses unchanged source hashes.
Quantized inference can depend on batch composition, so regenerating old vectors
as part of a larger batch is not an exact reproduction of these research inputs.

For local inference and the performance/constraint benchmark:

```powershell
python -m app.data.prepare_semantic --download --model-dir .semantic-model
python -m research.phase2.verify
```

The first command explicitly downloads checksum-pinned model files to ignored
`.semantic-model/`. To intentionally rebuild `app/data/semantic_vectors.json.gz`,
also pass `--snapshot research/phase2/catalog.json.gz`; a newly reviewed export
can replace that path. Download alone never regenerates the committed index.
Use `python -m research.phase2.run --encode` only when intentionally regenerating
the frozen query/title encodings with the pinned local encoder. Performance
numbers vary by host; feasible-set assertions must still pass. The verifier
freezes price freshness to snapshot time and reuses the independent Phase 1
oracle, without changing its implementation or original snapshot.

The uncompressed catalog SHA-256 is
`ab4c5eebe639b727fbdf5346decfa2544f9735158a6de29bf6d2891fa3050a34`.
The normalized UTF-8 query text SHA-256 is
`c506c1305f24c3f8b82fdd9d80dc4ea0bea36a24654e38ecb18ead3b63b5052c`.
The catalog contains recipe/source/ingredient/price facts, with source credits
and change notices; it contains no accounts, sessions or customer preferences.
Original source terms still apply. Model license and notice are in `app/data/`.

Read the [protocol](../../../docs/research/phase2-protocol.md),
[results](../../../docs/research/phase2-results.md),
[AI review](ai-review.md) and [runtime contract](../../../docs/semantic-cravings.md).
