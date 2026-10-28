# Dish identity / stage scoring: closed decision experiment

**Do not deploy these variants.** They fail the pre-frozen improvement screen.
See [results](../../../docs/research/dish-stage-results.md) and [protocol](protocol.md).
The freeze commit is `f0c0f4d`; scoring followed that commit. Work is isolated from
serving, the existing selector, Phase 1, accounts and protected study material.

From `backend/`, with the existing CPU environment:

```powershell
python -m research.dish_stage.verify
python -m research.dish_stage.analyze
# Optional full inference replay; outputs to a separate file, not history:
python -m research.dish_stage.experiment --model-dir .source-aware-model --output replay.json.gz
```

The replay uses the existing pinned local MiniLM and source NLI models, not
runtime downloads. It reproduces Ordinary rankings exactly, reuses the 48
historical current-mode observations (including timeouts), and runs new NLI
comparisons only for the new controls. Timings/fallbacks may vary with CPU load.
`verify` independently rebuilds field rankings and all aggregate metrics without
inference. I/D full replay needs the encoder; their assisted plans are not a
runtime feature. All 365 complete rankings retain 884 eligible IDs.

Artifacts contain public licensed snapshot sources and synthetic queries only.
Source attribution/licenses remain in the expanded catalog snapshot and original
research inputs. No customer, private code or study material was sent to AGY.
Four substantive `gemini-3.8-flash-high` tasks cover architecture critique,
query-only interpretations, adversarial authorship and results challenge. Raw
responses and invocation hashes are retained. Text in the manifest uses LF
normalization for cross-platform checks; provider hashes describe invocation
bytes. The empty methods response is a failed five-minute attempt and is never
counted as a substantive contribution. Its failure and an interrupted earlier
file-reading attempt remain documented in `delegation-notes.json`.

The 48 Qwen grades are already consumed AI diagnostics, not human validation.
The 25 source-conditioned tests are synthetic component tests, not new user
evidence. Two requests trigger existing restriction guidance and retain Phase 1
ordering in every variant. All other catalog recipes in these controls are
unjudged, including most returned cards. No broad safety or completeness claim
can be inferred from avoiding the two inspected recipes.

`audit-input.json` selects the first four changed first-result requests for C
and D in frozen query order, then includes baseline and candidate (16 cards,
including repeated sources). `audit-primary.json` is an implementer source audit,
not a blind independent review and not a replacement for old teacher labels.
AGY's results critique is independent of these primary source grades; agreement
with its recommendation is not an independent replication.
