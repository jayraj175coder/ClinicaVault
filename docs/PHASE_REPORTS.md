# Phase reports

All results below are from actual execution. No human verification has occurred.

| Phase | Files changed | Executed checks and actual results | Unresolved / next task |
|---|---|---|---|
| 1 Requirements/profile | REQUIREMENTS.md; scripts/profile_dataset.py; docs/PROFILING.md; docs/dataset-profile.json; .gitignore; AI_USAGE_LOG.md | Both PDF pages extracted/rendered/inspected; all 1,891,032 source rows profiled; counts agree with official PDF; 1,249 exact observation duplicates; no unknown references or invalid nonblank ISO dates | Normalized-event duplicates still needed ingestion-level definition; next: pipeline |
| 2 Ingestion/normalization | backend/core.py; pipeline.py; cli.py; requirements.txt | Initial actual-data run completed; accounting held; identified three unsupported medication patterns; added observed NDA/duration rules; rerun published with 70 invalid medication intervals, 14,680 incompatible observation units, 94 medication duplicates and 1,581 observation duplicates accounted | Unit policy is conservative and not a curated ontology; next: privacy verification |
| 3 Privacy | backend/core.py; api.py; tests/test_platform.py | Stability/key-separation and 0/1/9/10 suppression cases executed; API sentinel checks pass; validation responses changed to avoid echoing submitted values | Production authentication and overlap-aware budgets absent; next: research boundaries |
| 4 Research | backend/research.py; reference.py; tests/test_platform.py | Official DuckDB result 66 agrees with independent raw-source Python calculation; strict threshold, same-day, birthday, underage, earliest start and duplicate tests pass | Independent verification applies to official query, not all modified queries; next: API |
| 5 API | backend/api.py | FastAPI TestClient verifies diagnosis/drug/lab aggregate modes, suppression and rejected fields; dataset metadata returns 200 | Local-only service; background jobs are not durable; next: UI |
| 6 Frontend | frontend/ React, TypeScript, Vite, Tailwind, Radix/CVA button, Lucide and Recharts files | TypeScript and Vite production build passed; initial output warned about a large chart/application chunk | Browser preview connectivity being verified; next: evidence/tests |
| 7 Evidence/Testing Lab | backend/lab.py; frontend integrated screens; docs/research-evidence.json | 14 Pytest tests passed; executable synthetic lab checks include date/reference/unit/duplicate/suppression cases; official aggregate evidence exported | UI interaction verification still in progress; next: final documentation/checks |
| 8 Delivery | README.md; DESIGN.md; DEMO.md; this report; AI_USAGE_LOG.md | Setup, one-command folder ingestion, design limits and demo documented; source data, database and key confirmed ignored by Git | Final verification evidence will be appended after browser review |

## Measured full-data publication after mapping correction

- Dataset version: `aec1a103d0106f77`; rules: `calendar-v1.1`.
- Source: 3,539 patients; 35,874 conditions; 371,210 medications; 1,480,409 observations.
- Accepted: 3,539 patients; 35,874 conditions; 371,046 medications; 1,464,148 observations.
- Rejected: 70 medications (`stop_before_start`); 14,680 observations (`incompatible_unit`).
- Removed duplicates: 94 medication and 1,581 observation normalized events.
- Runtime: 119.116 seconds for this measured run. Runtime varies by environment/load.
- Research: 66 distinct patients; independent source reference agreed. A measured API query took 108.246 ms. This is a single-run measurement, not a performance guarantee.

## Final delivery verification

- Final publication uses `calendar-v1.2`; measured pipeline time **125.272 seconds**. All table accounting above remains unchanged. Numeric formatting-equivalent observations now share a normalized digest, and nicotine formulation text is removed from its generic label.
- Expanded automated suite: **19 passed**, one third-party multipart deprecation warning, **8.54 seconds**. JUnit evidence: `docs/pytest-results.xml`. Added empty-input API suppression, 1/9/10 boundaries, combination second ingredient and numeric formatting duplicate cases. The empty-input test first failed and exposed a real COPY bug; typed empty tables now skip CSV loading.
- Frontend: final TypeScript/Vite build passed. Separate chart chunk (408.95 kB) and app chunk (273.87 kB); no large-chunk warning in the final build.
- Evidence generator passed: complete row accounting, official research count 66, independent agreement and **14/14 executable lab cases**. See `docs/verification.json` and `docs/research-evidence.json`.
- AI browser verification: overview loaded measured counts; official cohort rendered 66; restrictive modified cohort rendered Withheld without an exact count; Testing Lab rendered 14/14; quality screen rendered actual reason counts. Final overview screenshot saved and visually inspected at `docs/overview.png`.
- Preview: [local application](http://127.0.0.1:8001), bound only to loopback. Port 8000 was occupied/unreachable from the browser; local preview uses 8001. README's standard 8000 command can use any free local port.
- Mandatory challenge capabilities are implemented within the stated conservative normalization scope. Optional date shifting is deferred. Remaining limitations: no production authentication, clinically curated terminology service, overlap-aware disclosure budgets, durable background jobs or regulatory certification. Independent-reference disagreement blocks publication on incompatible source cases.
- No human verification has taken place. No source dataset, private database or local secret is included in Git's visible submission files.
