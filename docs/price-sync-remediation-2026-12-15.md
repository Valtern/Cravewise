# Price imports through 15 December 2026

**Manual refresh complete. Automatic updates paused.** A manual import over an ordinary network connection in Taiwan refreshed all three feeds in development on 15 December. At 11:05 Taipei time, we cleared the daily schedule only on `cravewise-price-sync` and verified that both `cronSchedule` and `nextCronRunAt` were null. The service, source, environment and other settings remain in place. No software fix was applied. The cause of the connection failures remains unknown.

All times below are Taipei time unless marked UTC.

## Scheduled imports

The worker was scheduled for 22:30 daily (`30 14 * * *` UTC). The earliest incomplete fetch in the reviewed logs was on 7 December. The incident may have started earlier.

Each cell shows **rows fetched / daily references produced / activations**. The last row applies to each of five runs.

| December 2026 | Taichung | MOA trade | MOA rice |
| --- | ---: | ---: | ---: |
| 7 | 4,479 / 628 / 40 | 6,000 / 0 / 0 | 80 / 16 / 8 |
| 8 | 0 / 0 / 0 | 11,873 / 160 / 160 | 80 / 16 / 5 |
| 9 | 0 / 0 / 0 | 9,000 / 0 / 0 | 80 / 16 / 5 |
| 10–14, each day | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

An incomplete feed produces no daily references. Other feeds can still commit, and the worker exits with code 1 if any feed fails. Taichung timed out on 8 and 9 December. While paging through the four-day window, MOA trade hit a read timeout (`TimeoutError/TimeoutError`) after 6,000 rows on 7 December and 9,000 rows on 9 December. The 9 December failure occurred on the logical page `$skip=9000`. These intermittent failures remain unresolved. There is no evidence linking them to the later failures across all three feeds.

On 14 December, Railway created the US West (`sfo`) deployment at 22:33:24. The fetch ran from 22:35:27 to 22:38:06. All three feeds timed out on the initial connection (`URLError/TimeoutError`) and Railway marked the deployment `CRASHED`.

## Connection checks

The 14 December US West run and an isolated 15 December Singapore (`sin`) run used the same revision. The Singapore run had no database access. Both runs resolved both government hosts to IPv4 addresses. Each recorded six connection attempts, two per source, with repeated 74-byte TCP packets, 3,774 outbound bytes in total and zero reply bytes. This pattern is consistent with unanswered TCP SYNs. It does not establish where or why replies failed to arrive. The temporary Singapore service was deleted.

## Manual refresh in Taiwan

On 15 December, the 11:02 audit without database access took 28.875 seconds. The 11:03 live development import took 67.422 seconds. Both exited with code 0, reported no failures and returned matching row and reference counts. MOA trade completed nine pages through `$skip=8000`, so the refresh did not test the page at `$skip=9000` that timed out on 9 December.

| Feed | Rows | Daily references | Added | Activations | Newest date |
| --- | ---: | ---: | ---: | ---: | --- |
| Taichung | 4,502 | 641 | 281 | 202 | 15 Dec |
| MOA trade | 8,561 | 154 | 154 | 154 | 15 Dec |
| MOA rice | 20 | 4 | 4 | 4 | 14 Dec |

Activations count transitions during the import. After the refresh, 194 references were marked current, including 2 flagged as stale or future-dated. The archive held 9,049 references.

## Public API checks

All four requests to [the development API](https://cravewise-api-development.up.railway.app) returned HTTP 200 at 21:13 on 14 December and again after the refresh. Each anonymous Ordinary search requested one result with an empty pantry, no exclusions, no restrictions and no craving. Counts cover all pages.

| Request | 14 Dec | 15 Dec |
| --- | ---: | ---: |
| `GET /health` | `ok` | `ok` |
| `POST /api/v1/recommendations`, all categories, no limit | 938 | 938 |
| `POST /api/v1/recommendations`, Meals, NT$300 | 34 of 479 confirmed | 32 of 479 confirmed |
| `POST /api/v1/recommendations/incomplete-costs`, Meals, NT$300 | 412 | 409 |

After the refresh, the first exclusion reason was an unknown quantity for 318 meals, a missing price for 113 and a cost over budget for 16. The incomplete-cost search applies separate rules, including a requirement that the known subtotal fit the budget. Its count therefore differs from the total excluded.

Both budget routes returned the same `confirmed_price_revision` on each check.

| Check | Revision |
| --- | --- |
| 14 Dec | `cac7c7a3725c4d4341412f04d53d053700985e5705244703d7591c6359513598` |
| 15 Dec | `5ca83cb362f91d6190abba79fb04856cb34b700301057eec581639b8747ce880` |

## Keeping prices current

1. While the schedule is paused, run the audit without database access from a network that can reach all three feeds. Check for complete downloads and recent source dates before running a manual development import.
2. Check the import exit code, failure list, newest dates and current references. Repeat the public checks and compare the revision on both budget routes. A healthy API alone cannot confirm a successful import.
3. Observed prices linked to an observation or daily reference qualify at ages 0 through 30 days inclusive. Outside that window, the app uses an eligible fallback when available. Otherwise the ingredient remains unpriced and the app flags the total as incomplete.
4. Restore `30 14 * * *` UTC only after verifying that the scheduled worker can fetch all three feeds. Confirm the next scheduled import completes and review price coverage before declaring automatic updates restored.
