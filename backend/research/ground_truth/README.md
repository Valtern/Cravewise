# Independent craving assessment pilot

Offline only. No production imports call databases or providers. **Zero human
judgments have been collected.** Draft answerability strata are hypotheses.
See the [results](../../../docs/research/ground-truth-pilot-results.md) and
[revised protocol](../../../docs/research/ground-truth-pilot-protocol-v2.md).

## Run a review

From `backend/`, using the existing development environment:

```powershell
$reviewDir = Join-Path $env:TEMP 'CraveWiseGroundTruth-v2'
New-Item -ItemType Directory -Path $reviewDir -Force | Out-Null
.venv/Scripts/python.exe -m research.ground_truth.package --role A --output "$reviewDir/reviewer-A.html"
.venv/Scripts/python.exe -m research.ground_truth.package --role B --output "$reviewDir/reviewer-B.html"
```

Open the HTML files directly in a modern browser. They require no server,
account, hosting, GPU or internet connection. Give each assessor **only their
page** and these instructions, not the bundle, this report or the other person's
answers. The embedded data has no model names, rankings, scores, authorship,
draft stratum or anchor membership. Recipe order is separately shuffled for A/B.
Source publisher information is necessary evidence, not system provenance.
This is procedural blinding; a malicious reviewer can inspect page source.

1. The owner assigns two distinct humans and confirms independent work. No
   participant recruitment, external messages or new personal-data collection
   are performed by these tools. This pilot has no access to study records.
2. Begin with two **development** scenarios (e.g. p07-* and p12-*), not validation.
   The researcher can identify these by ID in `cases.json`; give reviewers only
   the craving text. Calibration consumes these cases. If instructions change,
   version the rubric and independently rejudge affected records.
3. Interpret each craving before revealing recipes. Essentiality and intended
   relationships are editable; disagreements are legitimate. Added conditions
   require a new case version rather than changing stable IDs.
4. Lock the interpretation, then assess independently. Source facts and perceived
   satisfaction have separate fields. For a positive/contradictory fact copy an
   exact evidence quote and give a reason; explain any culinary inference.
5. Save each card. Use catalog expansion when the pool seems incomplete. Two
   exhaustive scopes already include every eligible card. No source-unknown
   region can be converted to a definite absence claim.
6. **Export progress before closing**, and import that JSON to resume. There is
   no automatic browser storage or upload. Keep all returned assessments outside
   Git. Do not put names, emails or personal notes in the forms. Different A/B
   exports do not prove two different people.

The pool has 1,047 cards per assessor. At an assumed 90 seconds/card that is
26.18 hours each, before intent interpretation and adjudication. This is a
transparent planning estimate, not measured throughput. Use short batches and
breaks. The delivered package is ready; it is not a claim this workload has been
completed or should be replaced by AI. Incomplete exports remain incomplete.

## Adjudicate

After two independent humans finish the pooled cards (uncertain judgments may
remain explicitly unresolved), preserve their original files as read-only copies.

```powershell
.venv/Scripts/python.exe -m research.ground_truth.assessment compare --bundle research/ground_truth/bundle.json.gz --a "$reviewDir/A.json" --b "$reviewDir/B.json" --output "$reviewDir/disagreements.json"
.venv/Scripts/python.exe -m research.ground_truth.package --role adjudicator --a "$reviewDir/A.json" --b "$reviewDir/B.json" --output "$reviewDir/adjudication.html"
```

The adjudicator sees original judgments/reasons and disagreements, without model
provenance. Select A/B intent as a starting point or write a resolution. Matching
outcome/evidence-state decisions may be carried forward, retaining both original
reasons. Resolve every differing decision explicitly or leave it unresolved;
provide a final reason per query. An intent change requires rechecking card
judgments under that interpretation. Do not average grades.

Export the adjudicator page as `decisions.json`, then:

```powershell
.venv/Scripts/python.exe -m research.ground_truth.assessment finalize --bundle research/ground_truth/bundle.json.gz --a "$reviewDir/A.json" --b "$reviewDir/B.json" --decisions "$reviewDir/decisions.json" --output "$reviewDir/gold.json"
.venv/Scripts/python.exe -m research.ground_truth.metrics --bundle research/ground_truth/bundle.json.gz --gold "$reviewDir/gold.json" --run research/ground_truth/baseline-run.json --output "$reviewDir/baseline-metrics.json"
```

Finalization requires all queries, both human pooled reviews, unchanged review
hashes, final pooled membership, an adjudication reason, and the owner-confirmed
independence attestation. It retains disagreements. These are validation and
provenance controls, not a technical method for detecting dishonest attestations.

The metrics API accepts new run JSON with exactly the same query IDs. Each row
has `shown` (0–5 eligible IDs), `action` (`recommend`, `clarify`, `no_match`,
`guidance`), `claims_complete` (explicitly claimed-complete shown IDs), and optional
`response` text. Freeze a candidate run before assessment. No query may be omitted.
Baseline is the unchanged MiniLM/guard display, not a newly trained candidate.

Clarification/no-match usefulness needs **separate human response adjudication**
after relevance assessment; a response label must not be guessed from action type.
Use this local form shape with `--handling` (nothing is supplied in this milestone):

```json
{
  "bundle_id": "copy the bundle id",
  "run_sha256": "assessment.signature(run)",
  "kind": "human_response_adjudication",
  "independent_humans_confirmed": true,
  "responses": {
    "query-id": {
      "helpful": true,
      "reason": "What missing information this resolves, or why the no-match scope is honest"
    }
  }
}
```

Have each human independently record helpful/not-helpful/unresolved and a reason
for the exact frozen response. Preserve those originals and adjudicate differences
before producing this file. Do not show system names. A generic guidance response
does not qualify automatically. Without needed response judgments the overall
metric stays null with bounds. Report actual complete recommendations separately.
No single pilot percentage estimates real-user satisfaction.

## Reproduce and extend

```powershell
.venv/Scripts/python.exe -m research.ground_truth.reproduce
.venv/Scripts/python.exe -m research.ground_truth.reproduce --models
```

The first checks hashes, membership, splits, counts, quotes and archived AI work.
The second also recomputes the pinned CPU MiniLM rankings and actual Phase 1
scopes without network or a live database. The optional model files must already
be installed in `backend/.semantic-model`. No GPU, training or paid service.
The original PR #42 artifacts are not relabeled or overwritten.

Files: `cases.json` is v2; `draft-v1.json`/`revision.json` explain the pre-human
methodology correction. `bundle.json.gz` is the researcher-only candidate map,
`baseline-run.json` is the displayed run, `inventory.json` describes missingness,
and `agy/` retains all three independent contributions. `exploratory-audit.json`
is explicitly AI-only, never imported as human reviews. `review.html` is the
portable template; generated pages need not be committed. `--qa` produces a
synthetic rehearsal export that the human scoring path rejects.
