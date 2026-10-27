# Complete craving diagnosis

Offline research only. No serving hook, recipe edits, new training, infrastructure
or private study input. Read the [protocol](../../../docs/research/craving-bottleneck-protocol.md)
and [findings](../../../docs/research/craving-bottleneck-results.md).

All old held-out outcomes used here are **consumed exploratory diagnostics**.
The observed-pool oracle is not catalog ground truth. All existing labels remain
unchanged; unjudged items remain unknown.

From `backend/`, with the existing environment:

```powershell
python -m research.craving_diagnosis.diagnose --output <scratch>/opportunity.json.gz
python -m research.craving_diagnosis.scope --output <scratch>/scope.json
python -m research.craving_diagnosis.probe --model-directory .semantic-model --output <scratch>/probes.json
python -m research.craving_diagnosis.source_audit --output <scratch>/source-audit.json
python -m research.craving_diagnosis.reproduce
python -m pytest tests/test_craving_diagnosis.py -q
```

`diagnose` uses frozen CPU-distillation and known-item artifacts. `scope` hydrates
the public frozen catalog and calls unchanged Phase 1 in memory at its captured
timestamp; no database, network or source mutation is involved. `probe` directly
uses the existing checksummed ONNX encoder, not query routing or a serving change.
`source_audit` validates both AI reviews' case membership and exact quotes and
measures selected supporting-span visibility with the pinned local tokenizer.
The latter two commands require the existing model/tokenizer, never download it.
Use new scratch output paths rather than overwriting provider observations.

`reproduce` recomputes the opportunity and scope reports, validates canonical-LF
artifact hashes and AGY provenance, and checks source membership/quotes. Optional
`--models` also recomputes the CPU probes and source-window audit with absolute
score tolerance 1e-6 for CPU/platform roundoff. It needs no GPU or external service.
There is no experiment-selected model, ranker or deployment candidate to install.

`probes.json` was committed as `6a76fb3` before scoring. It is an implementer-authored
stress test with twelve pairs, not random queries or independent confirmation.
Both corresponding document preferences must be correct; zero margins fail.
Actual serving guards are recorded alongside direct component scores. Source
claims are selected from eight familiar recipes and two publishers; 17/18 AI
agreement is not human gold accuracy. The source and license URLs accompany each
case. The primary unknown/contradicted disagreement is retained unchanged.

`agy/` preserves the public-only generic research prompt/memo and source-audit
prompt/response, model identity and hashes. No private repository code, customer
data or human query/grade was transmitted. The initial oversized source-audit
command failed Windows process creation; its provider retry read a single
authorized public file. Normal permission review remained enabled. The CLI's
plan-mode warning is recorded rather than claiming an enforced execution mode.
Raw CLI account/debug logs stay outside Git. AGY's speculative architecture,
physics rules and unverified citations are not project decisions.
The independent memo is archived as `independent-response.txt.gz`, preserving
its original bytes, including provider-authored Markdown whitespace.
