# ClinicaVault

A local clinical engineering workspace for Dumroo's Mini Clinical Data Platform challenge. Converts the four supplied synthetic CSV files into a pseudonymized DuckDB publication, accounts for removals, and runs aggregate clinical queries. The UI includes Overview, Data Autopilot, Research Studio, Privacy and Testing Lab, and Evidence and Impact.

## Setup (Windows PowerShell)

Requires Python 3.11+ and Node.js 20+. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
```

Extract the provided ZIP into a local directory. Do not commit or upload it. Run the pipeline on **any compatible folder** with one command:

```powershell
.\.venv\Scripts\python.exe -m backend.cli --data-dir 'C:\path\to\coherent-clinical-data-csv'
```

Run the built application:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Open [the local app](http://127.0.0.1:8000). The API docs are at [local API documentation](http://127.0.0.1:8000/api/docs). The frontend build must exist before the service starts. For frontend development, run `npm.cmd run dev` from `frontend` and keep the backend running separately; Vite proxies `/api` to port 8000.

Optional CLI flags: `--shift-dates` applies deterministic patient-consistent date shifts, and `--dry-run` validates without replacing the published database. For the full-corpus verification evidence, see [date shifting verification JSON](docs/date-shift-verification.json).

Verify a downloaded Research Evidence Certificate offline:

```powershell
.\.venv\Scripts\python.exe -m backend.verify_certificate path\to\certificate.json
```

Run scalability benchmarks (`official-1.89M` + `1M`/`3M`/`5M` synthetic stress fixtures, saved to `docs/benchmarks.json`):

```powershell
.\.venv\Scripts\python.exe scripts\benchmark.py --official-dir data\source\coherent-clinical-data-csv --sizes 1000000 3000000 5000000
```

The Data Autopilot screen accepts an absolute local folder. Leaving it empty selects `data/source/coherent-clinical-data-csv`. Folder import runs in the background and publishes only after independent verification. No raw patient values are previewed or uploaded to a remote service.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm.cmd run build
```

The Testing Lab button runs isolated synthetic scenarios and reports observed results. It does not substitute for the broader Pytest suite. Reproduce initial archive profiling without extracting data:

```powershell
python scripts/profile_dataset.py --archive 'C:\path\to\coherent-clinical-data-csv.zip' --output docs/dataset-profile.json
```

## Query semantics

The official preset counts distinct patients with SNOMED `44054006` at any date, completed age at least 18 at earliest metformin START, and at least one numeric LOINC `4548-4` result in `%`, strictly greater than 5.7, on a **later written calendar day**. Timestamp offsets are validated but not converted before extracting dates. Salts explicitly named after a drug are included; combination ingredient positions are recognized. No patient IDs or answers are hardcoded.

The aggregate API supports the combined cohort and separate diagnosis, drug and HbA1c-threshold counts. Additional lab units/codes need an explicit query-contract extension; arbitrary SQL, patient filters and date ranges are unavailable. Modified queries do not claim independent reference verification.

## Storage and privacy

- `data/state/clinical.duckdb`: minimized patient/condition/medication/observation tables, rejection ledger and publication metadata. All are private local artifacts.
- `data/state/pseudonym.key`: random local HMAC key. Preserve it for stable pseudonyms; rotating it changes subject tokens. Keep it secret. Never commit it.
- Per-row removals record source table, original CSV line and reason, without raw row contents or source IDs. Input equals accepted + rejected + removed duplicates for each table. Zero and other small counters are withheld in the UI; exact accounting remains private.
- Identifying patient columns and all encounter/payer identifiers are excluded. Text observation payloads are discarded; a digest preserves differentiation for deduplication, not text search. Digest values are private and are not anonymization.
- Counts below 10, including zero, return `count: null`. Intermediate cohorts are not exposed. Validation errors do not echo user input.
- Stable pseudonyms and threshold suppression **do not anonymize** detailed clinical histories. Filesystem permissions, key storage, authentication, cross-version release protection requires preserving the local key and ledger. A persistent disclosure guard partitions patient membership by prior successful releases and refuses any new release producing a nonempty group smaller than ten across publication versions under the same stable local key. Keep the private disclosure.sqlite ledger alongside the database.
- Bind only to `127.0.0.1`. This prototype has no authentication, authorization or regulatory compliance certification. Do not deploy it publicly.

Normalization is intentionally conservative: unit incompatibilities, invalid dates, conflicting patient births, unknown references and unparseable medication labels are rejected explicitly. Canonical units use the dominant observed source unit per code, with `%` mandatory for HbA1c. This is not a clinically curated unit ontology. Generic labels are derived from a bundled vocabulary of supplied synthetic-data clinical codes. Unknown codes are quarantined pending vocabulary review. Numeric observations use exact DECIMAL(38,20); values outside that representation are rejected. If the independent official source calculation disagrees after exclusions, publication fails safely and preserves the previous database.

## Submission evidence

- `REQUIREMENTS.md`: complete official/user requirement and judging map.
- `docs/PROFILING.md` and `docs/dataset-profile.json`: measured source inspection.
- `DESIGN.md`: compact design, limits and omissions.
- `SUBMISSION.md`: one-page-length submission summary, including AI use and corrections.
- `DEMO.md`: repeatable demo journey.
- `AI_USAGE_LOG.md`: suggestions, errors, corrections and verification provenance.
- `docs/final-browser-evidence.json`: verified final aggregate export.
- `docs/SUBMISSION_READINESS.md`: final judging audit and limitations.

The data is not part of the submission. Source attribution: **Coherent Data Set, MITRE, CC BY 4.0**, as identified in the official challenge. Use only supplied synthetic data and synthetic fixtures. The official challenge PDF and original ZIP remain outside the repository.
