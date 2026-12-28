import { useEffect, useState } from 'react'
import { Check, CheckCircle2, Copy, FileText, Play, Printer } from 'lucide-react'
import { Button } from './ui/button'
import { type BenchmarksPayload, type Dataset, type Lab, type PageId, type Result, totalSourceRows } from '../types'

type Props = {
  dataset: Dataset | null
  result: Result | null
  lab: Lab | null
  manualMinutes: string
  onManualMinutesChange: (v: string) => void
  onExport: () => void
  onNavigate: (page: PageId) => void
}

export function EvidencePage({
  dataset,
  result,
  lab,
  manualMinutes,
  onManualMinutesChange,
  onExport,
  onNavigate,
}: Props) {
  const [copiedSummary, setCopiedSummary] = useState(false)
  const [benchmarks, setBenchmarks] = useState<BenchmarksPayload | null>(null)

  useEffect(() => {
    fetch('/api/benchmarks')
      .then(r => (r.ok ? r.json() : null))
      .then(d => {
        if (d) setBenchmarks(d)
      })
      .catch(() => {})
  }, [])
  const totalIn = totalSourceRows(dataset)
  const throughput =
    dataset && totalIn !== null && dataset.elapsed_seconds > 0
      ? `${Math.round(totalIn / dataset.elapsed_seconds).toLocaleString()}/s`
      : '—'
  const pipelineMin = dataset ? dataset.elapsed_seconds / 60 : null
  const manualNum = Math.max(0, Number(manualMinutes) || 0)
  const maxMin = Math.max(manualNum, pipelineMin ?? 0, 1)

  const copySummary = async () => {
    const line = [
      `ClinicaVault (${dataset?.rule_version ?? 'unpublished'})`,
      totalIn !== null ? `rows=${totalIn.toLocaleString()}` : null,
      dataset ? `ingest=${dataset.elapsed_seconds.toFixed(2)}s` : null,
      result ? `official=${result.suppressed ? 'Withheld' : result.count} (${result.elapsed_ms.toFixed(1)}ms)` : null,
      lab ? `lab=${lab.passed}/${lab.total}` : null,
    ]
      .filter(Boolean)
      .join(' · ')
    try {
      await navigator.clipboard.writeText(line)
      setCopiedSummary(true)
      setTimeout(() => setCopiedSummary(false), 1800)
    } catch {
      /* ignore clipboard denial */
    }
  }

  return (
    <>
      <div className="kpi-cards cols-5" role="region" aria-label="Measured run metrics">
        <div className="kpi-card is-stack">
          <div className="kpi-label">Source rows</div>
          <div className="kpi-val">{totalIn !== null ? totalIn.toLocaleString() : '—'}</div>
          <div className="kpi-note">Balanced across 4 CSVs</div>
        </div>
        <div className="kpi-card is-stack">
          <div className="kpi-label">Ingestion time</div>
          <div className="kpi-val">{dataset ? `${dataset.elapsed_seconds.toFixed(1)}s` : '—'}</div>
          <div className="kpi-note">Full normalize + verify</div>
        </div>
        <div className="kpi-card is-stack">
          <div className="kpi-label">Throughput</div>
          <div className="kpi-val">{throughput}</div>
          <div className="kpi-note">Observed rows / second</div>
        </div>
        <div className="kpi-card is-stack">
          <div className="kpi-label">Last query</div>
          <div className="kpi-val">{result ? `${result.elapsed_ms.toFixed(0)}ms` : '—'}</div>
          <div className="kpi-note">Aggregate DuckDB SQL</div>
        </div>
        <div className="kpi-card is-stack">
          <div className="kpi-label">Synthetic suite</div>
          <div className="kpi-val">{lab ? `${lab.passed}/${lab.total}` : '—'}</div>
          <div className="kpi-note">Executed this session</div>
        </div>
      </div>

      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Reproducible evidence dossier</h2>
            <p className="section-sub">Exports aggregate result, rule version, dataset hash, SQL and lab outcomes</p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }} className="no-print">
            <Button variant="outline" size="sm" onClick={() => window.print()}>
              <Printer size={12} /> Print / Save PDF
            </Button>
            <Button variant="outline" size="sm" onClick={copySummary} disabled={!dataset}>
              {copiedSummary ? <Check size={12} /> : <Copy size={12} />}
              {copiedSummary ? 'Copied line' : 'Copy summary'}
            </Button>
            <Button size="sm" onClick={onExport} disabled={!result}>
              <FileText size={12} /> Export JSON
            </Button>
          </div>
        </div>
        <div className="sheet">
          {result ? (
            <>
              <div className="sheet-pad">
                <pre className="code-block">
                  {JSON.stringify(
                    {
                      dataset_version: result.dataset_version,
                      rule_version: result.rule_version,
                      reference_matches: result.reference_matches,
                      result: result.suppressed ? 'Withheld' : result.count,
                      elapsed_ms: result.elapsed_ms,
                      privacy_policy: result.privacy_policy ?? { minimum_cohort: result.minimum },
                      synthetic_tests: lab ? `${lab.passed}/${lab.total} passed` : 'Not executed in this session',
                    },
                    null,
                    2,
                  )}
                </pre>
              </div>
              <div className="sheet-foot">
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <CheckCircle2 size={13} style={{ color: 'var(--ok)' }} /> No patient identifiers or raw CSV values included in export
                </span>
                <span className="mono" style={{ fontSize: 11 }}>
                  Verify offline: python -m backend.verify_certificate &lt;cert.json&gt;
                </span>
              </div>
            </>
          ) : (
            <div className="empty-block">
              <h3>Run a cohort query to assemble the dossier</h3>
              <p>The JSON export captures the executed SQL, parameters, dataset fingerprint and verification status.</p>
              <div style={{ marginTop: 14 }}>
                <Button variant="outline" size="sm" onClick={() => onNavigate('research')}>
                  <Play size={12} /> Open Research Studio
                </Button>
              </div>
            </div>
          )}
        </div>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Scalability &amp; performance benchmarks</h2>
            <p className="section-sub">
              Measured wall-clock time, throughput, peak Python memory, query latency and overhead across real stress fixtures
            </p>
          </div>
          {benchmarks?.environment && (
            <span className="badge badge-neutral">
              Python {benchmarks.environment.python} · DuckDB {benchmarks.environment.duckdb} · {benchmarks.environment.cpu_count} CPUs
            </span>
          )}
        </div>
        <div className="sheet">
          {benchmarks?.available && benchmarks.runs.length > 0 ? (
            <>
              <div className="table-wrapper" tabIndex={0} role="region" aria-label="Scalability benchmarks table">
                <table className="data-table stackable">
                  <thead>
                    <tr>
                      <th>Dataset Tier</th>
                      <th className="num">Rows</th>
                      <th className="num">Wall Time</th>
                      <th className="num">Rows / s</th>
                      <th className="num">Peak RSS</th>
                      <th className="num">SQL Med / p95</th>
                      <th className="num">L2 Verify</th>
                      <th className="num">Guard</th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchmarks.runs.map(run => (
                      <tr key={run.label}>
                        <th>{run.label}</th>
                        <td className="num" data-label="Rows">{run.total_rows.toLocaleString()}</td>
                        <td className="num" data-label="Wall Time">{run.ingest_wall_seconds.toFixed(1)} s</td>
                        <td className="num" data-label="Rows / s">{Math.round(run.rows_per_second).toLocaleString()}</td>
                        <td className="num" data-label="Peak RSS">
                          {run.peak_python_memory_mb > 0 ? `${run.peak_python_memory_mb.toFixed(1)} MB` : 'n/a'}
                        </td>
                        <td className="num" data-label="SQL Med / p95">
                          {run.query_sql_median_ms.toFixed(1)} / {run.query_sql_p95_ms.toFixed(1)} ms
                        </td>
                        <td className="num" data-label="L2 Verify">{run.layer2_verify_median_ms.toFixed(1)} ms</td>
                        <td className="num" data-label="Guard">{run.privacy_guard_median_ms.toFixed(1)} ms</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="sheet-foot">
                <span>{benchmarks.methodology}</span>
              </div>
            </>
          ) : (
            <div className="empty-block">
              <p>No benchmark run recorded yet. Run <code>python scripts/benchmark.py</code> to generate real measurements.</p>
            </div>
          )}
        </div>
      </section>

      <section className="section no-print">
        <div className="section-head">
          <div>
            <h2 className="section-title">Illustrative preparation time comparison</h2>
            <p className="section-sub">Adjustable scenario assumption — not a measured business ROI claim</p>
          </div>
        </div>
        <div className="sheet sheet-pad">
          <div className="estimator-grid">
            <div>
              <label className="field-label" htmlFor="manual-minutes">
                Assumed manual prep time (minutes)
              </label>
              <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
                <input
                  id="manual-minutes"
                  type="range"
                  min={5}
                  max={180}
                  step={5}
                  value={Math.min(180, Math.max(5, manualNum))}
                  onChange={e => onManualMinutesChange(e.target.value)}
                  style={{ flex: 1, accentColor: 'var(--accent)' }}
                />
                <input
                  type="number"
                  min={0}
                  value={manualMinutes}
                  onChange={e => onManualMinutesChange(e.target.value)}
                  aria-label="Manual prep minutes"
                  style={{ width: 84, fontFamily: 'var(--font-mono)' }}
                />
              </div>
              <p className="diff-note">
                {pipelineMin !== null
                  ? `Difference vs measured pipeline: ${Math.max(0, manualNum - pipelineMin).toFixed(1)} min (excludes human clinical review and setup).`
                  : 'Import a dataset to compare against measured runtime.'}
              </p>
            </div>
            <div>
              <div className="compare-bar-row">
                <div className="compare-bar-head">
                  <span>Manual assumption</span>
                  <strong>{manualNum.toFixed(1)} min</strong>
                </div>
                <div className="compare-track">
                  <div className="compare-fill" style={{ width: `${(manualNum / maxMin) * 100}%` }} />
                </div>
              </div>
              <div className="compare-bar-row">
                <div className="compare-bar-head">
                  <span>Measured pipeline</span>
                  <strong>{pipelineMin !== null ? `${pipelineMin.toFixed(2)} min` : '—'}</strong>
                </div>
                <div className="compare-track">
                  <div
                    className="compare-fill accent"
                    style={{ width: pipelineMin !== null ? `${Math.max(2, (pipelineMin / maxMin) * 100)}%` : '0%' }}
                  />
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="print-only audit-sheet">
        <div className="audit-sheet-head">
          <div>
            <h2>ClinicaVault — Aggregate Clinical Audit Summary</h2>
            <p>Synthetic dataset: Coherent Data Set (MITRE, CC BY 4.0) · Local prototype</p>
          </div>
          <span>{dataset?.rule_version ?? 'unpublished'}</span>
        </div>
        <dl className="audit-sheet-meta">
          <div><dt>Dataset fingerprint</dt><dd>{dataset?.dataset_version ?? '—'}</dd></div>
          <div><dt>Official cohort</dt><dd>{result ? (result.suppressed ? 'Withheld' : `${result.count} distinct patients`) : 'Not executed'}</dd></div>
          <div><dt>Raw-CSV verification</dt><dd>{dataset?.reference_matches ? 'Exact agreement' : 'Pending'}</dd></div>
          <div><dt>Synthetic test suite</dt><dd>{lab ? `${lab.passed}/${lab.total} passed` : 'Not executed'}</dd></div>
          <div><dt>Privacy policy</dt><dd>k ≥ 10 · HMAC-SHA256 · cross-version overlap guard</dd></div>
          <div><dt>Date shifting</dt><dd>{dataset?.date_shifted ? 'Enabled (1,461-day invariant)' : 'Off (optional --shift-dates)'}</dd></div>
        </dl>
        <p className="audit-sheet-foot">
          No patient identifiers, raw CSV rows, or intermediate cohorts appear in this dossier.
          Prototype without authentication, regulatory certification, or differential privacy.
        </p>
      </section>
    </>
  )
}
