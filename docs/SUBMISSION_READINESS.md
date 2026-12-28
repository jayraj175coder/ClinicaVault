# Final Dumroo submission readiness audit

## Verdict

**Current submission status:** local hackathon prototype evaluated against the official requirements. The historical self-assessment and independent assessment describe different checkpoints and are not official judge scores. The independent checkpoint audit is retained in `audit/INDEPENDENT_JUDGING.md`. All mandatory challenge capabilities were exercised within the documented supported clinical vocabulary. No production authentication, clinical terminology certification or human review is claimed.

## Mandatory coverage

| Official requirement | Final evidence | Status |
|---|---|---|
| Load four CSVs into one store | v1.4 full publication and alternate browser import | Verified |
| Account for rejected and removed rows | 1,891,032 inputs = 1,874,607 accepted + 14,750 rejected + 1,675 duplicates; private per-row ledger | Verified on supplied run and synthetic cases |
| Normalize dates, generic medications and units; handle blanks and duplicates | Written calendar dates, local code vocabulary, exact decimal values, one canonical unit per code, explicit rejection rules | Verified within supported vocabulary |
| Known patient references | Unknown-reference and conflict fixtures | Verified |
| Stable pseudonymization and no identifying detail in released records | Keyed tokens, minimized schema, restricted vocabulary, keyed text digests, sanitized validation, sentinel test | Verified for tested outputs |
| Aggregate counts by diagnosis, lab or drug; refuse below 10 | API modes and boundary tests 0/1/9/10; browser Withheld | Verified |
| Written multi-query disclosure mitigation | Privacy Firewall and DESIGN.md describe synthetic 12 minus 11 and proposed governance | Verified; mitigation implementation optional |
| Three or more bad inputs | 14 executable lab cases covering dates, unknown patients, wrong units, duplicates and suppression | Verified |
| Official research question | DuckDB, independent submitted Python and separate raw CSV Decimal calculation using supplied RxNorm 860975 all return 66 | Verified |
| Reusable folder pipeline and setup | Original full folder run, alternative fixture, isolated clean dependency environment tests/build | Verified |
| Short demonstration | DEMO.md and five-page browser walkthrough | Verified |
| One-page design/limits and AI log | SUBMISSION.md, DESIGN.md, AI_USAGE_LOG.md | Verified |
| Only provided synthetic data; no dataset or secrets in submission | Explicit allowlist packaging with archive verification | Verified |
| Optional date shifting | Implemented via `--shift-dates`; synthetic invariance test passes | Full-corpus verification evidence follows below |

## Measured evidence

- Dataset fingerprint `aec1a103d0106f77`, rules `calendar-v1.4`. Full ingestion took **114.278 s**, about **16,548 rows/s**. All four source tables match the official row totals.
- 70 invalid medication intervals and 14,680 incompatible observation units quarantined. 94 medication and 1,581 observation duplicates removed. No silent row removal observed in the measured run.
- Official result **66**. Browser query measured 303.72 ms. Alternate fixture returned 12. Restrictive threshold produced Withheld. Invalid folder preserved prior publication.
- Final isolated clean environment: **20 tests passed** in 26.97 s; two dependency/config warnings. Build passed in 33.27 s. Original environment: 20 passed in 7.02 s; build passed in 22.96 s. Lab 14/14. Final evidence generator confirms balanced accounting and independent agreement.
- Final browser export parsed and checked for result 66, rule version, fingerprint, privacy policy, software version, limitations and executed lab outcomes. See [final-browser-evidence.json](final-browser-evidence.json).
- 15 responsive captures across 1440, 1280 and 390 CSS pixels, without page-level horizontal overflow. No captured browser console errors. Sidebar collapse/expand verified.

| Page | Desktop | Mobile |
|---|---|---|
| Overview | [1440](redesign-1440-overview.png) / [1280](redesign-1280-overview.png) | [390](redesign-390-overview.png) |
| Data Autopilot | [1440](redesign-1440-data-autopilot.png) / [1280](redesign-1280-data-autopilot.png) | [390](redesign-390-data-autopilot.png) |
| Research Studio | [1440](redesign-1440-research-studio.png) / [1280](redesign-1280-research-studio.png) | [390](redesign-390-research-studio.png) |
| Privacy and Testing Lab | [1440](redesign-1440-privacy-and-testing-lab.png) / [1280](redesign-1280-privacy-and-testing-lab.png) | [390](redesign-390-privacy-and-testing-lab.png) |
| Evidence and Impact | [1440](redesign-1440-evidence-and-impact.png) / [1280](redesign-1280-evidence-and-impact.png) | [390](redesign-390-evidence-and-impact.png) |

## Remaining limitations

- The vocabulary covers supplied data codes. New terminology is quarantined pending explicit review. Dominant-unit policy and date-level deduplication are conservative; dose frequency and clinical equivalence research require refinement.
- Numeric precision is fixed at DECIMAL(38,20); unsupported precision/range is rejected. Modified API thresholds entered through JSON numbers remain bounded by the client/server number representation.
- Independent raw-source verification applies to the official preset; disagreement on malformed relevant source data stops publication and retains failure rejection evidence. Background runs are not durable or multi-user safe.
- Repeated overlapping aggregate releases can disclose individual differences. Authentication, disclosure budgets, and differential privacy are future work, as the challenge allows. Detailed local pseudonymized records remain sensitive.
- Optional date shifting is implemented within the documented supported calendar range; generalized terminology services are omitted. No human clinical review or finalist live call has occurred. Exhaustive interaction and adversarial privacy testing is not claimed.

## Historical development self-assessment (before independent audit)

| Criterion | Marks | Judging rationale |
|---|---:|---|
| Data correctness | 23/25 | Full balanced run, independent 66, exact decimal boundary, alternate fixture. Deduct for limited vocabulary, conservative unit policy and incomplete malformed-data coverage. |
| Privacy and safety | 24/25 | Suppression, fixed vocabulary, keyed IDs and digests, executable bad inputs. Deduct for overlapping disclosure and local access limitations. |
| Code quality | 18/20 | CLI, reproducible clean test/build and readable backend. Deduct for dense frontend components and background job durability. |
| Original thinking | 13/15 | Autopilot, TrustLens, Firewall and evidence trail. Deduct for limited independent verification of modified queries and no optional date shift. |
| Demo and explanation | 13/15 | Five-page responsive journey, verified export, measured outcomes and honest AI log. Deduct for no recorded demo video or human rehearsal. |
| **Total** | **91/100** | Historical development estimate only; superseded for submission purposes by the independent audit of its identified checkpoint. |

Sources: supplied Dumroo official two-page challenge, Coherent Data Set (MITRE, CC BY 4.0), current repository and measured audit evidence.

## Final hardening follow-up
- Persistent SQLite membership partition guard checks every released exact count against previous groups. New nonempty groups below ten are refused, including complements. Repeat releases remain possible; no patient lists are returned. Tests verify overlapping, complementary and repeated releases.
- Decimal request thresholds are preserved as strings by the frontend and parsed as Decimal by the API with an explicit precision limit. Exact values reach parameterized SQL without float conversion.
- Final regression 21 passed in 9.04 seconds; synthetic lab 18/18; final full-store evidence generation confirms accounting and 66 with independent agreement. Earlier browser screenshots and browser export represent v1.4 before guard changes. Final hardening evidence is docs/verification.json and docs/research-evidence.json.
- Residual cross-version, denied-query signal, timing, external linkage and local access limitations remain. At this earlier checkpoint the provisional score was 89/100. The later cross-version tests below supersede that assessment.

## Cross-version adversarial verification
- Historical membership partition persists across dataset fingerprints and rule versions within the same key/ledger. Legacy per-version partitions are migrated. New subjects enter a separate class; old subjects remain in historical classes.
- Reimport test: prior released 12-patient cohort, changed observation for one subject, second release withheld. Multi-step test: two overlapping releases form four groups of ten; later singleton split refused. One new subject cannot create a singleton release. Stable repeated cohort across versions permitted.
- Final regression **23 passed in 9.57 s**; full-store verification returned 66, independent agreement, balanced accounting and **20/20 lab checks**. Latest evidence: verification.json and research-evidence.json.
- Historical development estimate **91/100** (23 correctness, 24 privacy, 18 code, 13 originality, 13 demo). Extra marks reflect tested cross-version persistence, migration and adversarial behavior. No official score or human judging guarantee.
- Remaining limits: key/ledger continuity is required; old pre-guard releases cannot be retroactively protected. Exact query denial and timing may reveal information. Dataset accounting is operational row-level aggregate evidence and independent stores are outside this guard. No differential privacy or production access control.
- `docs/final-browser-evidence.json` was later refreshed against the live local API (`GET /api/dataset`, `POST /api/research`, `POST /api/tests`) using the same JSON schema exported by Evidence and Impact: result 66, string threshold `"5.7"`, updated cross-version `overlap_risk` policy text, and 20/20 synthetic checks (API refresh, not a new human click-through).
