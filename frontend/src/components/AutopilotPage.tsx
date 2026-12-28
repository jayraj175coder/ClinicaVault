import { useState } from 'react'
import { Check, CheckCircle2, FolderInput, Play, RefreshCw } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Button } from './ui/button'
import { RuleRegistryPanel } from './RuleRegistryPanel'
import {
  type Dataset,
  type PageId,
  type SchemaTable,
  type Status,
  fmtCount,
  fmtShort,
  getTableOrder,
  totalFieldRows,
  totalSourceRows,
} from '../types'

type Props = {
  dataset: Dataset | null
  status: Status | null
  schemas: SchemaTable[] | null
  folder: string
  dryRun: boolean
  shiftDates: boolean
  busy: boolean
  onFolderChange: (val: string) => void
  onDryRunChange: (val: boolean) => void
  onShiftDatesChange: (val: boolean) => void
  onImport: () => void
  onNavigate: (page: PageId) => void
}

const examples: Record<'date' | 'drug' | 'identity', { label: string; before: string; after: string; why: string }> = {
  date: {
    label: 'Date',
    before: '2020-01-01T23:00:00-05:00',
    after: '2020-01-01',
    why: 'Validate the full ISO timestamp first, then keep the written calendar date without UTC conversion.',
  },
  drug: {
    label: 'Medication',
    before: '24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet',
    after: 'metformin hydrochloride',
    why: 'Extract explicitly named generic ingredients only. No brand-to-generic inference or unverified mapping.',
  },
  identity: {
    label: 'Pseudonym',
    before: 'synthetic-person-001',
    after: 'HMAC-SHA256(local_secret, "synthetic-person-001")',
    why: 'Joins tables across runs using a local random secret. Direct identifiers are excluded from DuckDB.',
  },
}

const stageList = [
  { name: 'Preflight', desc: 'Headers & canonical units' },
  { name: 'Normalize', desc: 'Dates, drugs, dedupe' },
  { name: 'Pseudonymize', desc: 'Keyed tokens only' },
  { name: 'Verify', desc: 'SQL vs raw CSV Python' },
  { name: 'Publish', desc: 'Atomic DuckDB swap' },
]

export function AutopilotPage({
  dataset,
  status,
  schemas,
  folder,
  dryRun,
  shiftDates,
  busy,
  onFolderChange,
  onDryRunChange,
  onShiftDatesChange,
  onImport,
  onNavigate,
}: Props) {
  const [transform, setTransform] = useState<'date' | 'drug' | 'identity'>('date')
  const totalIn = totalSourceRows(dataset)
  const totalAcc = totalFieldRows(dataset, 'accepted')
  const totalRej = totalFieldRows(dataset, 'rejected')
  const totalDup = totalFieldRows(dataset, 'duplicates')

  const chartData = dataset
    ? getTableOrder.map(name => ({
        name,
        accepted: dataset.tables[name].accepted.count ?? 0,
        removed: (dataset.tables[name].rejected.count ?? 0) + (dataset.tables[name].duplicates.count ?? 0),
      }))
    : []

  const issues = dataset
    ? getTableOrder.flatMap(table =>
        Object.entries(dataset.tables[table].reasons).map(([reason, count]) => ({
          table,
          reason,
          count,
        })),
      )
    : []

  const stageTiming = (idx: number) => {
    const s = dataset?.stages[idx]
    return s ? `at ${s.elapsed_seconds.toFixed(1)} s` : null
  }

  return (
    <>
      <section className="section">
        <div className="sheet">
          <div className="sheet-pad">
            <form
              className="import-bar"
              onSubmit={e => {
                e.preventDefault()
                if (!busy && !status?.running) onImport()
              }}
            >
              <div>
                <label className="field-label" htmlFor="folder-input">
                  Compatible local CSV folder (leave blank for supplied dataset)
                </label>
                <input
                  id="folder-input"
                  type="text"
                  className="mono"
                  value={folder}
                  onChange={e => onFolderChange(e.target.value)}
                  placeholder="data/source/coherent-clinical-data-csv"
                />
              </div>
              <Button type="submit" disabled={busy || status?.running}>
                {status?.running ? <RefreshCw size={14} className="spin" /> : <FolderInput size={14} />}
                {busy
                  ? 'Starting…'
                  : status?.running
                    ? 'Running…'
                    : dryRun
                      ? 'Run dry-run preflight'
                      : 'Validate & import'}
              </Button>
            </form>
            <div className="import-options">
              <label className="check-pill">
                <input
                  type="checkbox"
                  checked={dryRun}
                  onChange={e => onDryRunChange(e.target.checked)}
                />
                <span>Dry-run only <small>(preflight without replacing live DB)</small></span>
              </label>
              <label className="check-pill">
                <input
                  type="checkbox"
                  checked={shiftDates}
                  onChange={e => onShiftDatesChange(e.target.checked)}
                />
                <span>Shift dates <small>(HMAC ±4k-yr / 1,461-day invariant shift)</small></span>
              </label>
            </div>
            {status?.dry_run_result && (
              <div className="dry-run-banner" role="status">
                <CheckCircle2 size={15} />
                <div>
                  <strong>Dry-run passed (live database unchanged)</strong>
                  <span>
                    version {status.dry_run_result.dataset_version} · {status.dry_run_result.elapsed_seconds.toFixed(1)}s ·
                    reference {status.dry_run_result.reference_matches ? 'matched' : 'disagreed'} ·
                    date-shifted: {status.dry_run_result.date_shifted ? 'yes' : 'no'}
                  </span>
                </div>
              </div>
            )}
            {status?.running && (
              <p className="diff-note" style={{ marginTop: 10 }}>
                <strong>{status.stage}</strong> — {status.processed.toLocaleString()} rows processed in batches of 50,000.
              </p>
            )}
          </div>

          <div className="stage-track" aria-label="Ingestion pipeline stages">
            {stageList.map((st, i) => {
              const done = Boolean(dataset && !status?.running)
              const t = i < 4 ? stageTiming(i) : dataset ? `${dataset.elapsed_seconds.toFixed(1)} s total` : null
              return (
                <div className="stage-node" key={st.name}>
                  <div className="stage-top">
                    <span className="stage-idx">0{i + 1}</span>
                    {done && <Check size={14} className="stage-check" aria-label="Completed" />}
                  </div>
                  <strong>{st.name}</strong>
                  <small>{st.desc}</small>
                  {t && <small className="mono" style={{ marginTop: 6 }}>{t}</small>}
                </div>
              )
            })}
          </div>

          {dataset?.gates && dataset.gates.length > 0 && (
            <div className="sheet-pad" style={{ borderTop: '1px solid var(--line)', paddingTop: 14, paddingBottom: 14 }}>
              <div className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 8 }}>
                Publication gates · active version {dataset.dataset_version}
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {dataset.gates.map(g => (
                  <span
                    key={g.id}
                    className={`badge ${g.status === 'passed' ? 'badge-ok' : 'badge-neutral'}`}
                  >
                    {g.status === 'passed' ? '✓ ' : ''}{g.label}
                    {g.status === 'skipped_dry_run' ? ' (dry-run)' : ''}
                  </span>
                ))}
              </div>
            </div>
          )}

          {schemas && schemas.length > 0 && (
            <details className="cv-details">
              <summary>View required CSV schemas &amp; foreign-key contract (4 files)</summary>
              <div className="details-body">
                <div className="schema-grid">
                  {schemas.map(t => (
                    <div className="schema-card" key={t.name}>
                      <strong>{t.name}.csv</strong>
                      <p>{t.relationship}</p>
                      <div className="schema-cols">
                        {t.required.map(c => (
                          <span className="schema-col" key={c}>
                            {c}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </details>
          )}
        </div>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Row accounting</h2>
            <p className="section-sub">Invariant enforced per table: input = accepted + rejected + duplicates</p>
          </div>
          {dataset && (
            <span className="badge badge-accent">
              {dataset.mapping_count} vocabulary mappings · {dataset.rule_version}
              {dataset.unit_conversions ? ` · ${dataset.unit_conversions.toLocaleString()} exact conversions` : ''}
            </span>
          )}
        </div>

        <div className="sheet">
          {dataset ? (
            <div
              className="table-wrapper"
              tabIndex={0}
              role="region"
              aria-label="Row accounting matrix"
            >
              <table className="data-table stackable">
                <thead>
                  <tr>
                    <th>Table</th>
                    <th className="num">Input</th>
                    <th className="num">Accepted</th>
                    <th className="num">Rejected</th>
                    <th className="num">Duplicates</th>
                    <th className="num">Yield</th>
                  </tr>
                </thead>
                <tbody>
                  {getTableOrder.map(name => {
                    const t = dataset.tables[name]
                    const inp = t.input.count
                    const acc = t.accepted.count
                    const y = inp && acc !== null && inp > 0 ? `${((acc / inp) * 100).toFixed(2)}%` : '—'
                    return (
                      <tr key={name}>
                        <th>{name}.csv</th>
                        <td className="num" data-label="Input">{fmtCount(t.input)}</td>
                        <td className="num" data-label="Accepted">{fmtCount(t.accepted)}</td>
                        <td className="num" data-label="Rejected">{fmtCount(t.rejected)}</td>
                        <td className="num" data-label="Duplicates">{fmtCount(t.duplicates)}</td>
                        <td className="num" data-label="Yield">{y}</td>
                      </tr>
                    )
                  })}
                  {totalIn !== null && totalAcc !== null && totalRej !== null && totalDup !== null && (
                    <tr className="total-row">
                      <th>Total</th>
                      <td className="num" data-label="Input">{totalIn.toLocaleString()}</td>
                      <td className="num" data-label="Accepted">{totalAcc.toLocaleString()}</td>
                      <td className="num" data-label="Rejected">{totalRej.toLocaleString()}</td>
                      <td className="num" data-label="Duplicates">{totalDup.toLocaleString()}</td>
                      <td className="num" data-label="Yield">
                        {totalIn > 0 ? `${((totalAcc / totalIn) * 100).toFixed(2)}%` : '—'}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-block">
              <h3>No published dataset yet</h3>
              <p>Run validation above to populate balanced accounting.</p>
            </div>
          )}
          <div className="sheet-foot">
            <span>Small accounting cells below 10 are withheld in the UI; exact per-row reasons remain in the private ledger.</span>
            <Button variant="outline" size="sm" onClick={() => onNavigate('research')} disabled={!dataset}>
              <Play size={12} /> Query published store
            </Button>
          </div>
        </div>
      </section>

      <div className="split-even section">
        <section>
          <div className="section-head">
            <div>
              <h2 className="section-title">Accepted record volume</h2>
              <p className="section-sub">Accepted rows by clinical table</p>
            </div>
          </div>
          <div className="sheet sheet-pad">
            {dataset ? (
              <div style={{ height: 224 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chartData}
                    layout="vertical"
                    margin={{ top: 4, right: 20, bottom: 4, left: 8 }}
                  >
                    <CartesianGrid horizontal={false} stroke="#ece9e1" />
                    <XAxis
                      type="number"
                      tick={{ fontSize: 11, fill: '#69727e', fontFamily: 'ui-monospace, monospace' }}
                      tickFormatter={fmtShort}
                      axisLine={{ stroke: '#e0ddd5' }}
                      tickLine={false}
                    />
                    <YAxis
                      type="category"
                      dataKey="name"
                      width={92}
                      tick={{ fontSize: 11.5, fill: '#16191d', fontFamily: 'ui-monospace, monospace' }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      cursor={{ fill: '#f2f0eb' }}
                      formatter={(val: number) => [val.toLocaleString(), 'Accepted rows']}
                      contentStyle={{
                        background: '#ffffff',
                        border: '1px solid #cfc9bd',
                        borderRadius: 5,
                        fontSize: 12,
                        fontFamily: 'ui-monospace, monospace',
                      }}
                    />
                    <Bar dataKey="accepted" radius={[0, 4, 4, 0]} barSize={20}>
                      {chartData.map((d, i) => (
                        <Cell
                          key={d.name}
                          fill={i === 3 ? '#1c7870' : i === 2 ? '#3d8f88' : i === 1 ? '#79b3ad' : '#b2d3cf'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="empty-block">
                <p>Import a dataset to render volume by clinical domain.</p>
              </div>
            )}
          </div>
        </section>

        <section>
          <div className="section-head">
            <div>
              <h2 className="section-title">Normalization diff</h2>
              <p className="section-sub">Illustrative synthetic examples — no raw patient rows shown</p>
            </div>
          </div>
          <div className="sheet sheet-pad">
            <div className="seg-bar" role="group" aria-label="Transformation example">
              {(['date', 'drug', 'identity'] as const).map(key => (
                <button
                  type="button"
                  key={key}
                  className="seg-btn"
                  aria-pressed={transform === key}
                  onClick={() => setTransform(key)}
                >
                  {examples[key].label}
                </button>
              ))}
            </div>
            <div className="diff-box">
              <div className="diff-line diff-del">
                <span className="diff-gutter" aria-hidden="true">−</span>
                <span className="diff-code">{examples[transform].before}</span>
              </div>
              <div className="diff-line diff-add">
                <span className="diff-gutter" aria-hidden="true">+</span>
                <span className="diff-code">{examples[transform].after}</span>
              </div>
            </div>
            <p className="diff-note">{examples[transform].why}</p>
          </div>
        </section>
      </div>

      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Quarantine &amp; deduplication decisions</h2>
            <p className="section-sub">Conservative policy: ambiguous or incompatible records are never guessed</p>
          </div>
        </div>
        <div className="sheet">
          {issues.length > 0 ? (
            issues.map(({ table, reason, count }) => (
              <div className="issue-row" key={`${table}-${reason}`}>
                <div>
                  <div className="issue-title">
                    {reason.replaceAll('_', ' ')}
                    <span className="badge badge-neutral">{table}.csv</span>
                  </div>
                  <p className="issue-body">
                    {reason === 'normalized_duplicate'
                      ? 'Kept one canonical event at calendar-day resolution; removed repeated normalized entry.'
                      : reason === 'incompatible_unit'
                        ? 'Quarantined row with non-canonical unit. Unverified conversions are never applied.'
                        : 'Quarantined invalid row before publication to preserve clinical eligibility accuracy.'}
                  </p>
                  <div className="issue-meta">
                    Audit: source table, CSV line number and reason stored privately (no raw values).
                  </div>
                </div>
                <span className="badge badge-warn">{fmtCount(count)} rows</span>
              </div>
            ))
          ) : (
            <div className="empty-block">
              <p>{dataset ? 'No unsuppressed quarantine categories to display.' : 'Import a dataset to inspect quality decisions.'}</p>
            </div>
          )}
        </div>
      </section>

      <RuleRegistryPanel />
    </>
  )
}
