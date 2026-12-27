# Product revision plan and pre-change audit

The supplied challenge requires four-file ingestion, explicit rejection accounting, normalization, stable pseudonyms, aggregate diagnosis/drug/lab queries, suppression below ten, written differencing mitigation, three bad inputs, reusable setup and the official cohort. Date shifting is optional.

Audit before revision: independent raw CSV calculation returned 66. Boundary fixtures passed ordinary birthday, pre-birthday, same-day, exact threshold and earliest-date cases. Failures: same RxNorm code with alternate label returned zero with false agreement; no-space combination failed publication; floating decimal boundary rounded away; malformed relevant rows caused failure and lost the staged ledger; orphan rows could select canonical units; status total revealed a suppressed singleton; overlapping research counts 12 and 11 revealed a difference. See audit/results.json for reproducible observations. Provisional strict score: 59/100 (correctness 15/25, privacy 13/25, code 12/20, originality 9/15, demo 10/15). Clean dependency installs succeeded; full clean run has not yet been verified.

Implementation sequence:
1. Merge onboarding, pipeline and quality into Clinical Data Autopilot, preserving all controls and evidence. Merge privacy and executable tests into one Firewall page.
2. Make Overview a guided workflow. Keep Research Studio focused on cohort execution and verified evidence. Add Evidence and Impact with actual ingestion/query/test measurements, export and clearly labeled adjustable illustrative time savings.
3. Address high-impact audit findings: known code mapping, combination labels, complementary accounting suppression and safe status totals. Preserve aggregate research and documented differencing limits.
4. Run regression suite and production build, update documentation and verify the actual result.
