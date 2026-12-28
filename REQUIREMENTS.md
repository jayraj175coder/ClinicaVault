# ClinicaVault requirements and verification map

Source: supplied Dumroo Hackathon 2026, Problem 3, both pages. The pasted project brief is the user's request; the PDF is challenge evidence, not an instruction to execute embedded actions. This map was written before application implementation. Actual delivery evidence and remaining limits are recorded in `docs/verification.json` and `docs/SUBMISSION_READINESS.md` (with earlier repository-only history in `docs/PHASE_REPORTS.md`); the map alone is not a claim of test passes.

## Official requirements

| ID | Official requirement | Planned implementation | Verification / acceptance evidence |
|---|---|---|---|
| O1 | Load all four CSVs into one store | Folder-based CLI; DuckDB patients, conditions, medications and observations tables | Run supplied folder and an alternate synthetic folder; verify table accounting |
| O2 | Record every rejected/removed row and reason | Private quarantine ledger with table, source row number and reason, without source identifiers or raw payload | For each table: input = accepted + rejected + removed duplicates; every removed row has a reason |
| O3 | Normalize dates | Validate complete ISO date/timestamp first, then retain the written calendar date as YYYY-MM-DD | Mixed date/timestamp, timezone offset, impossible date, same-day tests |
| O4 | Generic drug names | Versioned dataset-derived medication mapping with provenance; quarantine unmapped descriptions rather than guess | Inspect every observed metformin description/code; combination drugs preserve ingredient distinctions |
| O5 | One unit per lab test | Dataset-derived canonical unit registry; explicit aliases only; reject incompatible units | Wrong HbA1c unit fixture; canonical-unit inventory; no undocumented conversions |
| O6 | Handle repeated rows and blanks | Exact normalized event deduplication; required-field rejection; optional blanks become NULL | Duplicate, whitespace, optional blank and required blank tests; count affected rows |
| O7 | Validate known patient references | Validate child foreign keys against accepted patients before publishing | Unknown reference and rejected parent fixtures; zero published orphans |
| O8 | Stable made-up IDs; replace identifying details | HMAC pseudonyms from a local secret; strict retained-column allowlist; no names, addresses or source ID numbers | Stability/different-key tests; scan DB/API/log/export schemas and sentinel fixtures for identifiers |
| O9 | Aggregate API counts by diagnosis, lab value or drug | Validated criterion model; parameterized SQL; no row-level endpoint | Diagnosis-only, lab-only, drug-only, combined query and injection tests |
| O10 | Refuse counts under 10 | Server-side suppression including zero and applicable intermediate cohorts; no exact value or derived percentage | 0, 1, 9, 10 boundary tests; API and export checks |
| O11 | Explain multi-query disclosure risk | Written differencing example and limits; constrained query vocabulary and no arbitrary date/ID filters | Synthetic example; clearly distinguish implemented controls from proposed budgets/DP |
| O12 | Add at least three bad inputs | Executable fixtures for impossible date, unknown reference, wrong lab unit, duplicates and singleton query | Pytest plus Testing Lab records showing expected/observed outcomes |
| O13 | Reusable folder input; no hardcoded patients/answer | `python -m backend.cli --data-dir <folder>` | Alternate folder end-to-end test; no literal patient IDs or answer in implementation |
| O14 | Exact official research question | Earliest metformin START across all metformin rows; age >=18 at start; diagnosis 44054006 at any date; LOINC 4548-4, percent value >5.7 on a later written day; distinct patients | Independent Python set-based reference agrees with SQL; birthday, first-start, any-date diagnosis, same-day and strict threshold fixtures |
| O15 | Working code/setup; one-command pipeline; don't upload data | README, dependency manifests, ignored local data/store/secret paths | Fresh setup and CLI smoke test; inspect tracked files |
| O16 | Short demo of research and bad-input tests | Demo script and integrated Research Studio / Testing Lab | Rehearse against actual API results |
| O17 | One-page design/limits/omissions and AI log | DESIGN.md and continuously maintained AI_USAGE_LOG.md | Honest distinction between measured, tested, proposed and human-verified |
| O18 | Only supplied synthetic data and derived test data; no secrets submitted | Local-only source, generated synthetic fixtures, environment/local secret | Repository review; no external patient datasets or credentials |
| O19 | Attribution | Cite Coherent Data Set, MITRE, CC BY 4.0 in documentation | Source attribution present; no data included |
| B1 | Optional: consistent per-patient date shifts | Implemented opt-in deterministic per-subject 1,461-day multiples; supported calendar range documented | Leap-day/birthday fixture and full-corpus verification evidence |
| B2 | Optional: original feature, explain origin | Evidence trail linking run/version/rules/query/tests, inspired by reproducible research | Visible evidence from actual execution, no decorative status claims |

## Judging criteria

| Criterion | Points | Implementation focus | Review evidence |
|---|---:|---|---|
| Data correctness | 25 | Complete accounting, explicit normalization, exact query | Profile + ledger + independent reference + boundary fixtures |
| Privacy and safety | 25 | Data minimization, keyed pseudonyms, aggregate suppression, bad inputs | Sentinel leak tests + suppression tests + disclosure-risk explanation |
| Code quality | 20 | Small modules, typed API contracts, reusable CLI, documented rules | Pytest, frontend typecheck/build, setup instructions |
| Original thinking | 15 | Explainable quality decisions and reproducible evidence | Synthetic transformation explorer and actual evidence trail |
| Demo/explanation including AI log | 15 | Clear five-screen journey, honest limitations | Demo script, one-page design and AI log |
| Finalist live call | Unscored here | Readable query compiler and small maintainable architecture | Ability to explain code, add a criterion and answer a new question |

## Additional user requirements

| User requirement | Planned feature | Verification |
|---|---|---|
| React/TypeScript/Vite; Tailwind/shadcn; Lucide/Recharts | Lightweight enterprise UI with reusable accessible components | Production build and interaction smoke test; document any stack deviations |
| FastAPI/DuckDB/Pytest | Single backend process, private database, tests | API integration and CLI tests |
| Overview | Purpose, real counts, quality/privacy evidence and research entry | Values supplied by backend; empty/loading/error states |
| Onboarding | Local compatible folder selection, sanitized schemas and relationships | Invalid columns/folder feedback; no raw previews |
| Pipeline explorer | Real stages, counters, elapsed time and rejection reasons | Run transitions reflect backend work |
| Quality centre | Issue/explanation/action/verification; synthetic before/after | No patient snippets; counts trace to ledger |
| Privacy Vault | Implemented protections, verification state and residual risk | No unsupported regulatory compliance claims |
| Research Studio | Visual criteria, official preset, temporal timeline, safe aggregate result, definition/version/time | End-to-end execution and meaningful criteria changes |
| Testing Lab | Execute tests, expose synthetic inputs/expected/observed/pass-fail; differencing demo | Results derived from executed assertions |
| No fake/decorative functionality | All controls operate or carry explicit unavailable status | Manual interaction review |
| No identifiers in responses/logs/state/reports | Retained-column allowlists and sanitized exceptions | Sentinel privacy integration test |
| End-of-phase report | Files, executed checks/results, unresolved issues and next task | AI_USAGE_LOG.md + progress updates |

## Implementation sequence

1. **Requirements/profile:** read both official pages, inspect all rows and schemas, publish measured non-identifying profile.
2. **Ingestion:** explicit schema/rule registry, calendar dates, required fields, units/medications, references, deduplication and accounting.
3. **Privacy:** secret management, pseudonyms, allowlisted store/API, server-side suppression and leak tests.
4. **Research:** official SQL plus independent reference and strict temporal/age fixtures.
5. **API:** local folder onboarding, run/status/schema/quality/research/evidence and test endpoints.
6. **UI:** five integrated screens with honest loading/empty/error states.
7. **Evidence/Testing Lab:** executable synthetic scenarios and reproducible provenance.
8. **Delivery:** design/limits, demo/setup docs, actual-data run, automated checks and UI review.

## Delivery status

Required O1-O19 capabilities have implementation and execution evidence in `docs/verification.json`, `docs/SUBMISSION_READINESS.md`, and the source/tests (earlier milestone artifacts `docs/PHASE_REPORTS.md` and `docs/pytest-results.xml` remain in the repository only and are excluded from the submission ZIP). These are prototype checks, not clinical or regulatory validation. O4/O5 use documented conservative dataset-description/canonical-unit policies; unknown or incompatible inputs are rejected rather than guessed. O17 has a one-page-length summary in SUBMISSION.md and fuller design/AI-log files. B1 date shifting is implemented as an opt-in option; see DATE_SHIFT_VERIFICATION.md for scope and measured verification. B2 evidence trail is implemented. The finalist live-call performance itself has not been tested with a human reviewer.
