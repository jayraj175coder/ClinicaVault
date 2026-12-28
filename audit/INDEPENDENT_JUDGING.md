# Independent judging audit of checkpoint 49f205c

**Historical independent assessment of checkpoint `49f205c`: 79/100.** This report predates newer fixes, date shifting, dry-run and frontend enhancements. It is not a score for the submitted `03e5226` implementation. This is a strict provisional judge score, not the prior self-assessment or an official placement prediction. No competing entries were available to score directly.

## Evidence and requirements

| Requirement | Independently observed outcome |
|---|---|
| Four CSVs, reusable folder option | Fresh extracted ZIP, documented Python environment and npm ci succeeded; CLI ingested all supplied CSVs in 229.74 seconds. |
| All removals accounted | 1,891,032 = 1,874,607 accepted + 14,750 rejected + 1,675 duplicates. |
| Dates, generic drugs, lab units, blanks, duplicate handling and known patient references | Full run and 23 tests pass; malformed relevant records may stop publication, vocabulary scope and calendar-day deduplication remain limited. |
| Stable private IDs, no identifiers in outputs | Synthetic ledger contains only 64-character HMAC tokens, no original synthetic IDs; four direct/traversal HTTP paths returned 404. Ledger and key share local trust boundary and are joinable by local access. |
| Aggregate research counts, suppress below 10 | Official 66 verified; five independently checked questions below; tested suppression and reimport behavior. |
| Explain differencing | UI explains historical membership guard and denial risk. Actual denial oracle reproduced. |
| Three bad inputs | Browser executed 20/20 checks, clean pytest 23/23; impossible dates, wrong units, unknown subjects and duplicates tested. |
| One-command setup and pipeline | Fresh isolated installation, production build 29.17s, tests 42.66s, full folder ingestion 229.74s; two dependency/config warnings. |
| Short demo + one-page design and AI log | DEMO.md, SUBMISSION.md, DESIGN.md and AI_USAGE_LOG.md present; no recorded demo or human rehearsal. |
| Data/secret exclusion | ZIP integrity passed, 56 entries, no CSV, DuckDB, SQLite, key or nested ZIP; text scan no private-key headers, obvious credential literals or UUIDs. |
| Optional original feature | Persistent release guard/evidence workflow implemented; guard has limitations. |
| Optional patient-consistent date shifting | **Absent.** Code has calendar normalization, not a shifting mechanism. No invariance evidence; no bonus credit. |

## Five unseen questions

Independent calculation streams source CSVs and uses Decimal, written dates and patient sets; separate isolated ledger for each initial query. The second drug code was initially omitted from the audit oracle and corrected after inspecting source labels.

| Question | Independent count | API result |
|---|---:|---:|
| Diagnosis 15777000 at any date | 1516 | 1516 |
| Lisinopril any start | 830 | 830 |
| HbA1c strictly above 7.2% | 34 | 34 |
| Official criteria with HbA1c strictly above 6.1% | 12 | 12 |
| Official criteria age at least 45 at treatment | 19 | 19 |

Same-ledger sequence released first two counts, then withheld the last three. This is an intentional utility tradeoff, not proof of calculation error. Full fixture evidence in final-independent-results.json. Original official 66 displayed in clean browser; final evidence JSON downloaded and verified (judge-browser-export.json).

## Five strongest rejection reasons

1. **High — denial oracle and reimport disclosure.** backend/disclosure.py and API. Synthetic 24-person population, release 12 cohort, repeat unchanged => allowed; remove one member => withheld. An attacker who knows two candidates can distinguish them. Expected: limit or mediate adversarial adaptive releases. Actual: count withheld but decision leaks. Improve approved query release policy (fixed, reviewed templates or privacy budget) and uniform response/error policy; no claim of differential privacy. Privacy/safety.
2. **High — local trust boundary and private ledger.** backend/disclosure.py, api.py. Inspect isolated SQLite: 12+12 token groups are persisted; tested HTTP paths all 404 and raw IDs absent. Local operator with key and input can link them, and no authenticated access, encryption or integrity binding prevents deletion or independent stores. Expected protected ledger. Actual filesystem trust only. Add explicit key/ledger continuity, fail-closed integrity checking and local access controls; document residual external linkage and rollback. Privacy/safety.
3. **High — clinical data failure and vocabulary limits.** backend/reference.py, pipeline.py and vocabulary.json. Change one qualifying medication STOP to before START; pipeline quarantines it, independent source calculation still counts it; import fails with reference disagreement. Failed ledger retained. Expected validated eligible inputs independently agree or report specific inconsistency. Actual otherwise compatible folder refuses publication. Fix independent reference to apply documented validity eligibility, retain separate diagnostic verification; curate code registry extensions. Correctness/code.
4. **Medium — query utility and confusing UI provenance.** Five-query sequence withheld last three despite their individual results being >=10. UI does not explain history-dependent decision or let users plan an approved query. Screens professional and legible, but generic cards, repetitive headings and technical codes require context; not demonstrably distinctive versus unknown competitors. Provide plain-language guard decision explanation and query-policy guide. Originality/demo.
5. **Medium — submission evidence drift and optional omission.** ZIP includes browser report with 14 lab cases vs 20 in current verification, inconsistent snapshots and score history. Fresh browser export confirms 20. No recorded short demo, no date shift, no human review. Update package evidence and preserve frozen source hash; distinguish reproducible live demo from recording; no optional credit. Demo/code/originality.

## Browser screenshots

All five pages opened on clean preview. Browser returned images at 1440x1061 despite requested full-height capture. These are viewport evidence, not verified full-page screenshots. Research returned 66 and Lab 20/20; Evidence and Impact showed actual 229.74s, 8,231 rows/s, 310.794ms. Final export verified. No exhaustive security proof or full interaction coverage claimed.

- [Overview](judge-full-overview.png)
- [Autopilot](judge-full-data-autopilot.png)
- [Research](judge-full-research-studio.png)
- [Privacy](judge-full-privacy-and-testing-lab.png)
- [Evidence](judge-full-evidence-and-impact.png)

## Score

| Criterion | Marks | Rationale |
|---|---:|---|
| Data correctness | 21/25 | 66 plus five independent matches; reference eligibility and terminology limits |
| Privacy and safety | 19/25 | Keyed tokens, suppression and reimport guard; denial side channel and local ledger exposure risk |
| Code quality | 16/20 | Fresh install, build, tests and full CLI; dense UI, fragile failure/ledger state |
| Original thinking | 11/15 | Persistent membership guard and evidence trail, modest UI distinction |
| Demo/explanation | 12/15 | Five pages, real export, documented limitations; stale evidence and no recorded demo/human rehearsal |
| Total | 79/100 | Provisional independent assessment |

Checkpoint source unchanged throughout audit. Later user authorization permits separate fixes after this report. Official PDF read both pages. All tests used provided synthetic data and synthetic fixtures; no real patient records accessed.
