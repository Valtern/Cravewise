# Phase 2 development verification — 2026-10-12

Implementation: `4f8498a8e61433339941e8b9c59ac4faafc9f10f` on existing
`experimental`; source version `0.7.0+19`.
[PR 31](https://github.com/Valtern/Cravewise/pull/31) remains open and unmerged.
Public release remains `0.5.7+18`. This record is a documentation-only closeout
of the tested implementation; final branch-head checks are visible on the PR.

## Automated and local checks

- Backend: 606 tests; Ruff lint and formatting pass.
- Flutter: 173 tests; analysis clean.
- Android release-safety checks: 92 pass. A local signed release APK builds.
- Phase 1 independent oracle: 104 scenarios × three cravings = 312 complete-set
  comparisons, 3,936 returned instances, zero false positives/negatives and
  stable pagination. Inputs and results are committed in `backend/research/`.
- Linux [push CI](https://github.com/Valtern/Cravewise/actions/runs/38208064440)
  and [PR CI](https://github.com/Valtern/Cravewise/actions/runs/38208067904)
  both pass at the implementation commit.
- [Android verification](https://github.com/Valtern/Cravewise/actions/runs/38208067907)
  passes; public-release publishing is skipped for this development PR.

## Railway development smoke checks

Successful deployment `339e5127-b854-4e8d-b079-05105230adb2` was inspected in
Railway and its source commit matched the implementation above. The image builds
the pinned, checksum-verified model before startup. Existing migrations and
`/health` succeed; one replica, two vCPUs and 1 GB remain configured.

At `2026-10-12T05:34:37Z`, `/health` returned `{"status":"ok"}` and 19 read-only
recommendation requests passed against the development endpoint:

- Baseline and semantic all-scope results each contain the same 303 recipes,
  across four pages, with no duplicates and stable result revisions.
- Default meal scope preserves the same 95 feasible recipes.
- Chicken exclusion yields 66 recipes without chicken; vegan filtering yields
  eight; zero budget and empty-pantry cook-now each yield zero.
- Vague and restriction-like input return guidance with original ordering.
  Input exceeding 300 characters is rejected with HTTP 422.
- Dessert scope returns 53 recipes; the coconut-pudding query leads with Haupia.
  A TWD 100 budget returns six recipes, each within the existing budget gate.

Default baseline/semantic HTTP times were 3,517.039/3,706.165 ms. All-scope page
requests ranged 3,099.861–5,088.897 ms. These include network/TLS, database and
pricing work and do not isolate semantic overhead. Local CPU/RSS measurements
are separately reported in [results](phase2-results.md).

No catalog/price writes, production changes, billing changes or worker schedule
changes were performed. The existing main-sourced price worker was healthy.

## Android identity and mascot

APK package `com.cravewise.cravewise`, version name `0.7.0`, version code `19`;
min SDK 24, target SDK 36. Existing release certificate SHA-256:
`5ef00fdc584af963683125b4b417deff2fcc3675225968b56f3b76810c316657`.

All five legacy and five adaptive foreground density resources and the v26
adaptive XML are packaged. Generated sizes and the unchanged `AppIco.png`
SHA-256 (`5060f9ea8e4e4891fb143b3bbd43f886882accf9dc5fbcd3c8cd72df7f38b3e9`)
were checked. Circle, rounded-square and square previews were visually inspected.
No Android hardware or emulator was available; launcher inspection on a device
remains outstanding.

## Development log preservation

One 533-word entry (11 paragraphs) was appended to the existing Word development
log. Microsoft Word exported the before/after documents for visual verification:
53 pages became 54, all 53 historical pages were pixel-identical, all 691 prior
paragraphs were preserved, and all other DOCX ZIP parts were unchanged. The new
page was visually inspected. The final DOCX SHA-256 is
`e99414e666c50908e932cb90c289bb175388bd54afddf730ef1c116a1b749b81`.

The log includes the required functionality-preservation statement. Independent
human relevance ratings remain future work; the completed AI-assisted review is
explicitly unblinded and authored by the implementer.
