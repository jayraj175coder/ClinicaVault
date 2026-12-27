# Source inspection and initial decisions

The complete supplied ZIP was profiled with `scripts/profile_dataset.py`. Measured results are in `dataset-profile.json`. Both pages of the official PDF were read and visually reviewed. There are 1,891,032 source rows across the four files; all four counts match the PDF.

| File | Rows | Exact duplicate rows | Unknown patient references |
|---|---:|---:|---:|
| patients.csv | 3,539 | 0 | Not applicable |
| conditions.csv | 35,874 | 0 | 0 |
| medications.csv | 371,210 | 0 | 0 |
| observations.csv | 1,480,409 | 1,249 | 0 |

No malformed CSV rows or invalid nonblank ISO dates were detected. This does not establish clinical plausibility or correctness of values. Full schemas, blank counts and date format counts are recorded in the JSON.

## Actual clinical fields

- patients: `Id`, `BIRTHDATE`, optional `DEATHDATE`, plus direct identifiers, locations and financial fields. Only a keyed subject token and birth date are necessary for the official query. Other identifying fields must be discarded, not merely renamed.
- conditions: `START`, optional `STOP`, `PATIENT`, `ENCOUNTER`, `CODE`, `DESCRIPTION`. Diagnosis code `44054006` has description `Diabetes` and 382 source rows. A diagnosis at any date qualifies.
- medications: `START`/`STOP` are timestamps. The supplied data has one metformin description: `24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet`, code `860975`, 28,065 source rows. This is evidence for this data, not an exhaustive RxNorm mapping. Alternate compatible folders may contain additional forms; mapping rules need explicit coverage and failure behavior.
- observations: `DATE` is a timestamp. HbA1c code `4548-4` has 31,234 rows, all numeric and all `%`; 14,212 source rows have a value strictly above 5.7. These are observation counts, **not the research patient count**.

## Normalization decisions to implement and verify

1. Parse the complete date/timestamp, then retain its written calendar date. Never convert to UTC before extracting the date. Blank optional STOP/DEATHDATE values become NULL; absent mandatory dates reject the row.
2. Remove exact normalized duplicate clinical events with a ledger entry. Raw full-row duplicate counts are a baseline and may differ from normalized-event duplicate counts. Ignore encounter/payer identifiers in published tables.
3. Require known accepted patient references. Conflicting repeated patient identities need explicit handling; never pick an arbitrary birth date.
4. Normalize generic names from dataset descriptions with a versioned rule registry. Do not silently infer generic ingredients from brand-only strings. Unknown forms need an explicit rejection reason or curated rule.
5. Use one canonical unit per code and reject unverified alternatives. Five observed codes have multiple units: `33914-3` (`mL/min/{1.73_m2}`, `mL/min`), `10834-0` (`g/L`, `g/dL`), and `6768-6`, `1742-6`, `1920-8` (`U/L`, `[iU]/L`). The two filtration-rate units must not be treated as interchangeable without body-surface-area evidence. No conversion equivalence has been clinically verified here.
6. Missing observation units need interpretation by TYPE/code: 51,831 are empty and 1,539 literally `null`. Text/categorical observations can be unitless; missing numeric laboratory units must not be silently accepted as percent.
7. Stable keyed pseudonyms are not anonymization. Precise dates and longitudinal health histories remain sensitive; only aggregate endpoints should expose results.

## Initial verification and open work

- Full archive profiling completed successfully; reported elapsed time was 75.117 seconds for this environment/run.
- Profile output includes no source patient identifiers or patient-row previews. Code/description frequencies are dataset profiling evidence, not a public research API.
- The profile has not computed the official patient answer. Independent SQL/reference agreement and bad-input tests remain implementation work.
- No human verification has taken place. Do not describe these findings as clinical validation.
- Source: Coherent Data Set, MITRE, CC BY 4.0, as attributed in the official challenge. Do not submit the dataset archive or extracted files.
