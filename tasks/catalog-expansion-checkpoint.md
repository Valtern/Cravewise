# Catalog milestone checkpoint 12 October 2026

This record is saved before the final evidence commit and main integration.
Check PR 32 and current CI/deployments before repeating any remaining action:
https://github.com/Valtern/Cravewise/pull/32

## Authorization

Work only on existing experimental; no new or switched branches. The user has
explicitly authorized merging to main after successful final CI and Railway
checks, followed by waiting for main CI/CD and fixing/repeating failures.
Keep the existing automatic Android release workflow; do not publish manually,
change production data, or add paid services. Record published source licenses
without a separate permissions project. AI review is not independent human or
chef sensory validation.

## Completed and activated

- Starting experimental 0bc97ad; commits f199fb3 and bbc90ab implement the pager,
  discovery and 395 reviewed additions. Public release at start was 0.7.0+19;
  source/local signed APK is 0.7.1+20.
- 694 candidates: 395 accepted, 69 rejected, 230 quarantined. USDA113, NIH101,
  BasedCooking181. Full reasons, provenance and original evidence are frozen.
- Guarded DEVELOPMENT activation is COMPLETE: 702 active, 698 browseable,
  335 meals, 708 ingredients, 100 inactive fixtures. Added zero prices.
- Existing 307 recipes, 307 ingredient records and 781 captured price/evidence
  records are exactly preserved. Archived prices must be checked by ID against
  stored rows, not by equating filtered customer relationship lists.
- Quantity estimates updated 367 new recipes, 3477 estimates total. Repeat
  activation and quantity promotion both return zero changes. Do not re-import.
- Live ordinary and semantic traversal returns the same 698 unique IDs in seven
  batches, stable revisions and changed order. Page140 has three cards; the UI
  mounts at most five with one numbered pager. Constraints remain authoritative.
- Empty/staple pantry 300 TWD coverage: all82/110, meals14/21; only two new meals
  fit the staple scenario. Unknown amounts/prices stay explicit.
- Serving index702 vectors; exact reuse of307 historical vectors plus395 new.
  Historical research remains unchanged. Expanded repeated source-property
  nDCG@5=.646575 versus historical .800095; P@5=.508333 versus .466667.
  This is a limitation, not improved human relevance. New ranking audit reproduces.
- Full backend617 tests, Ruff lint/format, Flutter analysis/tests176, Android
  safety92 and signed local APK pass. Correct identity/certificate/farmer assets.
  No physical Android device was connected.
- Implementation push38243754901, PR CI38244289893 and Android38244289973 passed.
  Railway dev deployment b1580e30-71da-4a87-bf54-0fe4ccbef49c serves exact bbc90ab.
- Required Word log appended ONCE, visually verified: 56 pages with all54 old
  pages pixel-identical, all702 original paragraphs and other ZIP parts unchanged.
  Final DOCX SHA256 d3a3d7ac4038b96597e8cfaab756e26cd3aa88e0e5f2efe47be560a63355caab.
  Do not append a duplicate entry.
- Reports: docs/research/catalog-expansion.md and development-verification.md;
  backend/research/catalog_expansion contains reproducible audits and live evidence.

## Integration sequence after this checkpoint commit

1. Commit/push final ranking audit and evidence on experimental. Wait for that
   exact head's push/PR/Android checks and Railway development deployment.
2. With checks green, merge PR32 using its expected head SHA; authorization exists.
3. Wait for main CI and existing automated Android release; inspect applicable
   Railway API/price-worker deployment source/status. Fix failures on experimental
   and repeat checked integration if required. Do not switch branches or edit prod.
4. Verify public release manifest, API health/semantic counts and clean Git state;
   give the final quantitative report with merge/release/deployment links.

## Development target and runtime

Neon project mute-resonance-49513350, branch br-jolly-violet-b33yo61k, neondb;
expected host ep-jolly-forest-b3r3tnoz.c-4.ap-southeast-1.aws.neon.tech.
Neon's default branch is production: never use it implicitly.
API https://cravewise-api-development.up.railway.app.
Railway project9a6f549a-5d78-433a-a864-7ba6888b099e, env2ffeec12-12f1-4cee-b542-f48bbf473298,
API ee319ba6-f456-4683-a2a9-c34822a4e558, price worker cd5afaf6-c9f7-4fab-bd6f-778596e82e58.
CUA railwayTab is bound to tab1/browser2; reread browser documentation after compaction.
Backend .venv/Scripts/python.exe; Flutter C:/flutter/bin/flutter.bat.
Word/runtime helpers and source originals are outside Git at
C:/Users/anton/.codex/visualizations/2026/10/12/01a12e65-98a2-7101-a00c-fbac51083532.
No task-owned command remains running at this checkpoint. Review agents hit their
usage limit; root completed curation. Do not retry agents to bypass that limit.
