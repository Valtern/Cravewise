# Cooking instructions presentation

The cooking sheet formats the stored method without changing recipe records,
measurements, warnings, attribution or recommendation costs. A read-only inspection
of the 300 active development recipes found 264 line-separated methods, two methods
with additional paragraph notes/timing, and 34 single-block methods. The longest
authored method is 1,895 characters. Stored source and import evidence remain intact.

## Formatting rules

`formatCookingInstructions` is a pure, deterministic presentation function:

- Existing numbered steps keep their authored ordinals, including skips/resets;
  wrapped continuations stay with their step. Decimal quantities are not markers.
- Unmarked source lines or blank-separated paragraphs become numbered primary
  steps. Top-level list markers become step badges; indented list items stay bullets.
- Section headings remain headings. Ingredients, preparation notes, safety warnings,
  timing and source/license notices are not counted as cooking steps.
- Known ingestion source footers remain source notices in their original order.
  The composition/restriction warning stays emphasized separately.
- One unmarked method block stays an intact paragraph: no sentence splitting or
  inferred cooking sequence. Unknown prose is retained, never rewritten.

Formatting removes only presentation markers/outer whitespace. Source fields stay
unchanged. Arbitrary future prose can still require editorial review; the formatter
does not understand cooking semantics or infer missing instructions.

## Rendering and performance

The stateful sheet caches formatted blocks and reparses only when instructions
change. Its existing lazy list with zero extra scroll cache renders nearby blocks;
each primary step has an accessible number badge and readable parchment styling.
One shared `SelectionArea` keeps text copyable without a separate editable text
state per step. Existing source links, tutorial handling and close navigation remain.

A 600-line Windows debug widget benchmark compared the previous sheet to this
layout. Three first-layout runs were 488.260/65.316/63.483 ms before and
500.744/77.295/63.030 ms after. Median across the three runs was 65.316 to
77.295 ms; cold startup dominates the first measurement. This is modest host
overhead, not evidence of an Android speedup. A 300-step scroll test reaches both
ends with fewer than 12 instruction blocks mounted. No usable Android device was
available; physical-device opening latency and frame performance remain unmeasured.

## Regression checks and reproduction

Nine dedicated tests cover all 300 pinned methods retaining every word/order,
existing numbering/continuations, nested lists/headings, metadata/ingredient sections,
plain fallback/empty methods, real Chocolate Mousse and Russian-style Waffle Cake
warnings, 320 px layouts at 1.8 text scale, copy selection/cache refresh and a long
lazy scroll. Existing source-credit, close/navigation and multi-width layout tests
also exercise the new presentation. Inverting the fallback condition caused its
regression test to fail; the source was restored before complete verification.

```powershell
flutter analyze --no-pub
flutter test --no-pub
./scripts/test-android-release.ps1
# From backend, using the existing environment:
python -m pytest -q
ruff check .
ruff format --check .
```

CI uses frozen source fixtures and requires no live price/source HTTP. This change
adds no dependencies, schema migration, shared database write or customer-time
source fetching. The 300-recipe catalog, continuous browsing and explicitly
approximate whole-TWD portion costs from PR #28 remain covered by their tests.
The prior activation audit in `practical-recommendations.md` records the pre-merge
development state. Delivery follows the existing main CI and automatic signed
Android release workflow; final merge/release/Railway results are recorded in the
appended development-document entry. The known MOA upstream fetching failure is
independent of this presentational change.
