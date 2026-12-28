# AI usage log

## Phase 1: requirements and dataset profiling (2026-12-27 IST)

- AI read the user's pasted request and both pages of the official PDF, then rendered and visually inspected both pages. PDF requirements were treated as source evidence.
- AI created REQUIREMENTS.md, a streaming ZIP profiler, and .gitignore. No application code existed at the start.
- Profiler reads every CSV row and outputs only schemas and aggregate profiles; source identifiers stay in process memory. It does not extract the data into the repository.
- The first PDF text extraction stopped on Windows terminal encoding. Correction: set UTF-8 output and repeat extraction; both complete pages were then available. This was a tooling error, not evidence of invalid source content.
- Important distinction: exact-row duplicates are different from repeated clinical events. The initial profiler measures exact duplicates only; ingestion must define and test normalized event deduplication independently.
- No external medical mapping was generated or fetched. Dataset-derived mapping will need explicit coverage and provenance; unfamiliar drug strings must not be assigned invented generic ingredients.
- Human verification: none yet. AI inspection and automated checks must not be represented as human sign-off.
- Research answer: not computed in phase 1. Counts, runtimes and test passes must come from actual execution.
- Environment: empty Git workspace; system Python includes FastAPI, Pytest, HTTPX and Uvicorn; bundled document Python differs and lacks those packages. DuckDB installation is being checked.
- Phase completion and measured profile results will be appended after the profiler finishes.

## Phases 2-4: pipeline, privacy and research

- Full archive profile completed: all official row counts confirmed; 1,249 exact observation duplicates. Generated non-identifying profiling documentation. Exact date extrema were subsequently removed from the profile output to minimize unnecessary date disclosure.
- AI presented the implementation sequence before generating application code. Implemented a small Python/FastAPI/DuckDB architecture rather than microservices.
- AI wrote streaming normalization, patient-reference checks, conflict preflight, generic-label extraction, canonical-unit policy, normalized-event deduplication, keyed pseudonyms, rejection ledger and atomic publication.
- Medication parser mistake: initial rule rejected NDA-prefixed albuterol/epinephrine labels and `24hr nicotine transdermal patch`. Inspection of actual failed descriptions led to explicit prefix rules and removal of formulation text for nicotine. No external drug mapping or brand inference was used. The first run rejected 7,576 labels that the corrected rule can parse; these were never silently dropped.
- Deduplication correction: numeric observation digests now use normalized numeric representations, so `6.0` and `6.00` do not create distinct otherwise identical events. Text digests retain source-value differentiation without publishing the payload.
- Unit handling rejects unverified alternate units, including body-surface-area-normalized versus unnormalized filtration rates. This conservative policy is not a medical equivalence claim.
- Official SQL was implemented independently from a raw-CSV Python set calculation. Both returned 66 on the supplied data. No patient IDs or answer constants were introduced into implementation code.
- Added suppression of zero and all counts below 10; no intermediate cohort counts are returned. Fixed FastAPI's default validation-error echo to avoid exposing submitted identifying values.
- An initial 14-test Pytest run passed; boundary coverage subsequently expanded. Final counts/results are recorded in delivery evidence.
- Optional date shifting was deliberately deferred: naive date shifts can change age/birthday boundaries. This limitation is stated rather than claiming query invariance without proof.

## Phases 5-7: API, UI, evidence and executable demos

- Implemented folder import/status, schemas, sanitized accounting, parameterized aggregate queries, executable synthetic tests and evidence export.
- Built all seven React screens with Tailwind, Lucide, Recharts and a reusable Radix/CVA button following the shadcn pattern. No medical imagery or patient-row previews were used.
- TypeScript and the Vite production build passed. The initial bundle exceeded the chunk warning threshold; chart code was split into a separate chunk. External font loading was removed so the interface does not depend on a third-party font request.
- Local browser initially could not reach the sandbox preview on port 8000. An approved local-only preview on port 8001 resolved connectivity; no public hosting was created.
- Browser interactions confirmed: overview counts from API, official query displays 66, a restrictive modified query returns Withheld, and Testing Lab executes 14/14 synthetic checks. Inspected quality reasons and transformation controls. This is AI browser verification, not human review.
- The regulatory boundary and differencing risk are explained openly. Authentication, overlap-aware budgets, general terminology validation and differential privacy remain proposed or omitted.

## Phase 8: delivery

- Added setup, one-command folder ingestion, architecture/limits, phase reports, demo script and reproducible evidence generator.
- Git ignore checks confirmed source CSVs, local pseudonym key, database, virtual environment and node_modules are excluded from submission.
- Final normalization rule version is calendar-v1.2; a new actual-data run and final automated checks are required after that change. Measured final results are recorded in docs/verification.json and the closing phase report.
- Human verification: none. The user should review the mapping/unit policies, privacy limits and demo before submission. No clinical or regulatory validation is claimed.
- Expanded boundary testing found a genuine empty-dataset bug: DuckDB cannot sniff a zero-byte staging CSV. Correction: create the typed table, then skip COPY when accepted rows are zero. Re-run the complete test suite, including 0/1/9/10 API boundaries, after this fix.
- Final executed results: 19 Pytest tests passed in 8.54 seconds; one third-party multipart deprecation warning remains. Final production build passed. Rule v1.2 full-data run took 125.272 seconds, accounted for every source row and retained independent agreement on 66 patients. Evidence generation also executed 14/14 synthetic lab checks successfully.
- Final overview screenshot was saved after measured counts loaded and visually inspected. The local-only application is left available on port 8001. No remote deployment, data upload, credential publication or human sign-off occurred.

## Final revision audit
AI audited the application with separate synthetic fixtures and an independent raw-CSV Decimal calculation. Corrected binary precision at 5.7, unstable free-text normalization, code vocabulary validation, inactive query-field leakage, complementary accounting, and failed verification ledger persistence. Redesigned the five pages and inspected 15 viewport captures. Final full publication v1.4 processed 1,891,032 rows in 114.278 seconds and returned 66. Twenty regression tests and fourteen synthetic lab cases passed. Final browser JSON export validated. No human clinical review.

## Disclosure and precision hardening
Implemented a persistent membership partition release guard and decimal request thresholds. Synthetic lab now executes 18 checks including overlap, complement and repeat release. Initial guard test exposed a Windows file handle cleanup bug; fixed by explicitly closing SQLite connections. Final 21 tests passed and full publication verification still returns 66.

## Cross-version disclosure hardening
Extended the persistent partition from individual publication versions to all historical releases in the same store. New subjects form a separate class and old subject classes are retained. Added reimport API and multi-step/new-subject adversarial tests. Final 23 tests passed in 9.57 seconds; twenty executable lab cases passed; official full-store verification returned 66. Remaining risks include denied-query signals, timing, ledger/key loss and outside knowledge.

## Final UI refinement & Live Attack Simulator
- Synced stale wording in `DESIGN.md` and `REQUIREMENTS.md` (`five-screen` UI) and refreshed `docs/final-browser-evidence.json` from the live local API (`66`, string threshold `"5.7"`, `20/20` synthetic checks, updated `overlap_risk` text).
- Redesigned the frontend into a modular floating top-dock workspace (`frontend/src/types.ts`, `CommandPalette.tsx`, `OverviewPage.tsx`, `AutopilotPage.tsx`, `ResearchPage.tsx`, `PrivacyLabPage.tsx`, `EvidencePage.tsx`) featuring an interactive SVG lineage flow, donut/proportional/threshold KPI cards, `All / Flagged` expandable Source Tables, diagnostics runtime chart, and `⌘K` command palette. Kept all labels honest (real CSV names, `Overlap guard` instead of unimplemented differential privacy).
- Added the **Live Attack Simulator** (`backend/sandbox.py`, `POST /api/guard-sandbox`, `frontend/src/components/GuardSandbox.tsx`): replays fixed synthetic 24-person scenarios (`query_a`, `query_b_overlap`, `query_c_complement`, `query_d_reimport_drop1`, `query_e_repeat_a`) against the real `approve_release()` SQLite partition engine in a short-lived temp directory without touching `clinical.duckdb`. Added `test_guard_sandbox_api_blocks_overlap_complement_and_reimport` (`24/24` Pytest passing).
- Verified live in Chrome via Playwright (`0` console/page errors, `0` horizontal overflow at `1440px` and `390px`, `Query A → Released (12)`, `Query B → Blocked` with `[12, 11, 1]` split preview). No human sign-off claimed.

## Optional differentiator sprint (all 5 features)
- **Canonical Rule & Unit Registry Explorer** (`GET /api/rules`, `frontend/src/components/RuleRegistryPanel.tsx`): exposes pure non-identifying LOINC canonical units (`4548-4 → %` explicit override), RxNorm generic mappings, and SNOMED condition codes with live search.
- **Deterministic Per-Patient Date Shifting** (`--shift-dates`, `backend/core.py:patient_shift_days/shift_iso_date`, `backend/pipeline.py`, `backend/cli.py`): opt-in HMAC-derived multiple of 1,461 days (`4k` Gregorian years inside `1901..2099`) keeping month/day, `Feb 29`, completed age, and relative day ordering invariant. Trade-off (day-of-year modulo 4 preserved) documented in `DESIGN.md`.
- **Dry-Run Preflight Mode** (`--dry-run` on CLI + checkbox on `AutopilotPage` + `dry_run` on `POST /api/import`): validates headers, normalization, accounting, and independent raw-CSV agreement without replacing `clinical.duckdb`.
- **Plain-English → Structured Cohort Composer** (`ResearchPage.tsx`): zero-LLM deterministic local regex parser populating validated query inputs for explicit human confirmation before running.
- **Printable 1-Page Clinical Audit Sheet** (`EvidencePage.tsx` + `@media print` CSS): zero-dependency IRB-style summary printout (`Print / Save PDF`).
- Verified: **`27/27` Pytest passing** (including leap-day invariance, dry-run no-publish, and `/api/rules` non-identifying tests), clean TypeScript/Vite build, and live Chrome check (`0` console errors). No human review claimed.

## Principal hardening sprint — Phases 1–9 (`calendar-v1.5`)
- **Privacy Firewall (`backend/disclosure.py`):** Added fail-closed JSON/disjointness validation (`_validate_groups`), serialized concurrent release tests (`ThreadPoolExecutor`), 3+ overlapping query cumulative tests, corrupted-ledger fail-closed tests, and explicit collusion/external-knowledge/key-management documentation.
- **Dual Independent Verification (`backend/reference.py`, `backend/research.py`, `backend/api.py`):**
  - Layer 1 compares exact private subject sets and first metformin dates (raw CSV vs staged DuckDB) before atomic publish.
  - Layer 2 independently evaluates accepted DuckDB tables in pure Python for **all 4 query modes** (`official`, `diagnosis`, `drug`, `lab`) and blocks release on disagreement.
  - Replaced regex drug matching with exact `' + '` ingredient-token matching (`DRUG_MATCH_SQL` / `matches_ingredient`) supporting combination drugs and salts without substring leaks.
- **Normalization & Unit Conversions (`backend/core.py`, `backend/pipeline.py`):** Added explicit exact-Decimal `UNIT_CONVERSIONS` for unambiguous SI/UCUM pairs (`10834-0` `g/dL ↔ g/L` × `10`, `6768-6`/`1742-6`/`1920-8` `[iU]/L ↔ U/L` × `1`), recovering **40 real valid records** on the supplied dataset (`1,874,647` accepted / `14,710` rejected / `1,675` duplicates). Unverified BSA conversion (`33914-3`) and non-`%` HbA1c remain strictly quarantined. Hardened `shift_iso_date()` to reject out-of-range years (`1901..2099`).
- **Publication Gates & Performance (`backend/pipeline.py`):** Switched hot CSV ingestion loop from `csv.DictReader` to indexed `csv.reader` (full publish improved to **110.38 s / 17,132 rows/s**). Added 6 structured gates in `metadata.gates` and `active_dataset_version` in `/api/status`.
- **Research Evidence Certificates (`backend/certificate.py`, `backend/verify_certificate.py`, `POST /api/certificate/verify`):** Canonical SHA-256 tamper-evident certificates containing all required metadata with zero raw identifiers or membership hashes; verified offline CLI exits `0` (valid) and `1` (tampered).
- **Scalability Benchmarks (`scripts/benchmark.py`, `docs/benchmarks.json`):** Measured `official-1.89M` (124.6 s, 15,177/s, SQL 72.2/75.5 ms), `synthetic-1M` (40.7 s, 24,588/s), `synthetic-3M` (132.6 s, 22,619/s), and `synthetic-5M` (214.8 s, 23,277/s). Caught and fixed two real issues during execution: `tracemalloc` overhead made benchmarks 5–10× slower (replaced with zero-overhead OS Peak Working Set RSS) and a 64-bit Windows `ctypes` handle signature bug caused `0.0` RSS in the saved 4-tier pass (fixed, verified at `27.8 MB` baseline, honestly displayed as `n/a` in UI and noted in `docs/benchmarks.json`).
- **Tests & Audit:** Updated `test_conflicting_parent_rejects_all` (new `reference.py` now properly quarantines conflicting births too) and added `test_layer1_mismatch_refuses_publication` plus `tests/test_hardening.py` (**39/39 Pytest passing**). Live Chrome checks confirmed 0 console errors, 6 gates, `40 exact conversions`, Layer 1 + Layer 2 exact match, `Certificate SHA-256`, and real benchmark table. No human clinical review claimed.
