# Frozen Phase 1 evaluation v1

Read [protocol](../../../docs/research/phase1-protocol.md) and
[interpretation/tables](../../../docs/research/phase1-results.md). This directory
contains food evidence only, never customer/account data.

From `backend`, using the ordinary development environment:

```powershell
.venv/Scripts/python.exe -m research.phase1.run
.venv/Scripts/pytest.exe -q tests/test_phase1_research.py tests/test_cook_now.py
```

Linux: substitute `python` / `pytest` from the activated backend environment.
No live network, database, API key, ML package or external price download is
required. The evaluator freezes the captured clock, forbids socket connections,
hydrates transient ORM inputs and compares complete pagination with independent
plain-data expectations. `oracle.py` imports no application helpers. Only the
runner/hydrator import the production implementation for comparison.

Files:

- `catalog.json.gz`: frozen catalog/evidence, deterministic gzip timestamp.
  Uncompressed canonical JSON SHA-256:
  `022232be8421b3ad19ae1d2d3ba91316bad0bab02b6c4ab2450d0d4c0025155e`.
- `scenarios.json`: 104 exact inputs, pantry construction and frequency counts.
  `python -m research.phase1.scenarios` reconstructs the same file; it does not
  choose inputs based on favorable result counts.
- `expected.json`: independently derived ordered IDs, integer line/total costs,
  required counts and pantry coverage. CI recalculates and checks these values.
- `results.json`: production/reference comparison, denominators, blockers,
  reversed-input determinism, two gate ablations and five evidence sensitivities.
- `baseline.json`: original 25d761c implementation, 72 core scenarios, saved
  before product changes. `--baseline` reruns only that subset on the current
  implementation; preserve the original file when doing historical comparisons.
- `initial-diagnostics.json`: first expanded run before fixing the oracle's
  interpretation of 50-digit quantity serialization. See the interpretation.

For reproducibility, hash `results.json` and `expected.json`, rerun, and compare
bytes. The runner intentionally records frozen capture time, not wall-clock
execution time. The runner rejects changed snapshot/scenario hashes. A future
experiment with new evidence should use a new version,
snapshot hash and comparison, rather than silently overwriting this experiment.

Snapshot acquisition is an explicit, read-only development operation:

```powershell
.venv/Scripts/python.exe -m research.phase1.snapshot --expected-host YOUR_VERIFIED_DEV_HOST --output NEW_SNAPSHOT_PATH
```

It verifies the development target and runs a repeatable-read read-only
transaction. Never substitute a production host. No migration was introduced.
The snapshot is a research fixture and is excluded from the backend application
package; customer inference remains database-only.

The mutation regression temporarily patches the production monetary ceiling to
subtract one TWD per missing line, confirms independent disagreement, then
confirms agreement after restoration. No source/DB value is changed. Manual
truth vectors supplement the catalog cases; they are not extra market samples.
Quantity factor products allow at most 1e-40 serialization error before checking
the stored unrounded value's 0.001 ceiling. Monetary calculations have no
tolerance. Evidence sensitivity changes only the independent reference policy;
gate ablations run production with relaxed inputs and score against original
constraints. Neither is a claim of measured real-world price accuracy.
