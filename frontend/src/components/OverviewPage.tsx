import { Fragment, useState } from 'react'
import {
  ArrowRight,
  ChevronDown,
  Clock,
  Cpu,
  Database,
  Search,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  type Dataset,
  type PageId,
  type Result,
  type Status,
  fmtCount,
  fmtShort,
  getTableOrder,
  tableMeta,
  totalFieldRows,
  totalSourceRows,
} from '../types'

type Props = {
  dataset: Dataset | null
  status: Status | null
  result: Result | null
  onNavigate: (page: PageId) => void
  onQuickRun: () => void
  titleRef: React.RefObject<HTMLHeadingElement | null>
}

export function OverviewPage({
  dataset,
  status,
  result,
  onNavigate,
  onQuickRun,
  titleRef,
}: Props) {
  const [hovered, setHovered] = useState<string | null>(null)
  const [tab, setTab] = useState<'all' | 'anomalies'>('all')
  const [filter, setFilter] = useState('')
  const [expanded, setExpanded] = useState<string | null>(null)

  const totalIn = totalSourceRows(dataset)
  const totalAcc = totalFieldRows(dataset, 'accepted')
  const obsIn = dataset?.tables.observations.input.count ?? 0
  const obsRej = dataset?.tables.observations.rejected.count ?? 0
  const obsFlagPct = obsIn > 0 ? ((obsRej / obsIn) * 100).toFixed(2) : null
  const validPct = totalIn && totalAcc !== null && totalIn > 0 ? (totalAcc / totalIn) * 100 : null

  const anomalyTables = getTableOrder.filter(name => {
    const t = dataset?.tables[name]
    return (t?.rejected.count ?? 0) > 0 || (t?.duplicates.count ?? 0) > 0
  })

  const filteredTables = getTableOrder.filter(name => {
    if (tab === 'anomalies' && !anomalyTables.includes(name)) return false
    if (!filter.trim()) return true
    const q = filter.toLowerCase()
    return (
      name.includes(q) ||
      tableMeta[name].desc.toLowerCase().includes(q) ||
      tableMeta[name].code.toLowerCase().includes(q)
    )
  })

  const throughput =
    dataset && totalIn !== null && dataset.elapsed_seconds > 0
      ? `${Math.round(totalIn / dataset.elapsed_seconds).toLocaleString()}/s`
      : '—'

  const shortStage: Record<string, string> = {
    patients: 'Pat',
    conditions: 'Cond',
    medications: 'Meds',
    observations: 'Obs',
  }
  const stageChartData = dataset?.stages.map(s => ({
    name: shortStage[s.name] ?? s.name.slice(0, 4),
    full: s.name,
    sec: Number(s.elapsed_seconds.toFixed(1)),
  })) ?? []

  // Balanced check across unsuppressed tables
  const allBalanced = dataset
    ? getTableOrder.every(name => {
        const t = dataset.tables[name]
        if (
          t.input.count === null ||
          t.accepted.count === null ||
          t.rejected.count === null ||
          t.duplicates.count === null
        ) {
          return true // suppressed cells kept private
        }
        return t.input.count === t.accepted.count + t.rejected.count + t.duplicates.count
      })
    : false

  const flowY = [40, 96, 152, 208]
  const patPct = dataset?.tables.patients.input.count && dataset.tables.patients.accepted.count
    ? (dataset.tables.patients.accepted.count / dataset.tables.patients.input.count) * 100
    : 100

  return (
    <>
      <section className="hero-split">
        <div className="hero-copy">
          <h1 className="hero-title" ref={titleRef} tabIndex={-1}>
            Coherent clinical cohort, normalized locally.
          </h1>
          <p className="hero-sub">
            Four synthetic CSV tables converted into a pseudonymized DuckDB store with balanced
            accounting and aggregate-only queries.
          </p>
          <div className="meta-chips" aria-label="Platform architecture">
            <span className="meta-chip">Local Sandbox</span>
            <span className="meta-chip">HMAC-SHA256</span>
            <span className="meta-chip">k ≥ 10 Guard</span>
          </div>
        </div>

        <div className="flow-card" role="region" aria-label="Interactive ingestion and lineage flow">
          <div className="flow-head">
            <span className="flow-title">Interactive Visual Flow &amp; Lineage</span>
            <span className="flow-hint">
              {hovered ? `Inspecting ${hovered}.csv → click to open` : 'Hover a table to trace flow'}
            </span>
          </div>
          <div className="flow-svg-wrap">
            <svg viewBox="0 0 740 248" className="flow-svg" aria-label="Data pipeline lineage diagram">
              <defs>
                <filter id="cohortGlow" x="-15%" y="-15%" width="130%" height="130%">
                  <feDropShadow dx="0" dy="2" stdDeviation="4" floodColor="#1c7c72" floodOpacity="0.12" />
                </filter>
              </defs>

              {/* Edges: Sources -> Hub (warm base track + harmonious animated dashes) */}
              {getTableOrder.map((name, i) => {
                const y = flowY[i]
                const active = hovered === name
                const dim = hovered !== null && !active
                const hasFlag = (dataset?.tables[name].rejected.count ?? 0) > 0
                const d = `M 148 ${y} C 194 ${y}, 190 124, 232 124`
                return (
                  <g key={`e-in-${name}`} className={dim ? 'flow-dim' : ''}>
                    <path d={d} className="flow-track" />
                    <path
                      d={d}
                      className={`flow-dash ${hasFlag ? 'is-amber' : 'is-emerald'} ${active ? 'is-fast' : ''}`}
                      style={{ animationDuration: `${active ? 0.65 : 1.35 + i * 0.14}s` }}
                    />
                  </g>
                )
              })}

              {/* Edges: Hub -> DuckDB / Privacy */}
              <g className={hovered ? 'flow-bright' : ''}>
                <path d="M 384 124 C 414 124, 412 80, 444 80" className="flow-track" />
                <path d="M 384 124 C 414 124, 412 80, 444 80" className="flow-dash is-emerald" />
              </g>
              <g className={hovered ? 'flow-bright' : ''}>
                <path d="M 384 124 C 414 124, 412 168, 444 168" className="flow-track" />
                <path d="M 384 124 C 414 124, 412 168, 444 168" className="flow-dash is-slate" style={{ animationDelay: '-0.35s' }} />
              </g>

              {/* Edges: DuckDB / Privacy -> Output */}
              <g>
                <path d="M 594 80 C 618 80, 616 124, 632 124" className="flow-track" />
                <path d="M 594 80 C 618 80, 616 124, 632 124" className="flow-dash is-emerald" style={{ animationDelay: '-0.5s' }} />
              </g>
              <g>
                <path d="M 594 168 C 618 168, 616 124, 632 124" className="flow-track" />
                <path d="M 594 168 C 618 168, 616 124, 632 124" className="flow-dash is-slate" style={{ animationDelay: '-0.2s' }} />
              </g>

              {/* Left: 4 Source CSV Nodes */}
              {getTableOrder.map((name, i) => {
                const y = flowY[i]
                const cnt = dataset?.tables[name].input.count
                const hasFlag = (dataset?.tables[name].rejected.count ?? 0) > 0
                const isHov = hovered === name
                return (
                  <g
                    key={name}
                    className="flow-node"
                    onMouseEnter={() => setHovered(name)}
                    onMouseLeave={() => setHovered(null)}
                    onClick={() => onNavigate('autopilot')}
                    role="button"
                    tabIndex={0}
                    aria-label={`${name}.csv source table`}
                    onKeyDown={e => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        onNavigate('autopilot')
                      }
                    }}
                  >
                    <rect
                      x="6"
                      y={y - 21}
                      width="142"
                      height="42"
                      rx="9"
                      fill={isHov ? '#faf9f5' : '#ffffff'}
                      stroke={isHov ? (hasFlag ? '#b8741e' : '#1c7c72') : hasFlag ? '#e8cfa0' : '#dfdcd3'}
                      strokeWidth="1.2"
                    />
                    <rect
                      x="14"
                      y={y - 11}
                      width="20"
                      height="22"
                      rx="5"
                      fill={hasFlag ? '#fbf1dd' : '#e8f3f0'}
                      stroke={hasFlag ? '#e4c48b' : '#b8d8d1'}
                      strokeWidth="0.8"
                    />
                    <text
                      x="24"
                      y={y + 3}
                      fontSize="6.5"
                      fontFamily="monospace"
                      fontWeight="700"
                      textAnchor="middle"
                      fill={hasFlag ? '#9c6010' : '#18645a'}
                    >
                      CSV
                    </text>
                    <text x="41" y={y - 3} fontSize="10.8" fontFamily="monospace" fontWeight="600" fill="#161d24">
                      {name}.csv
                    </text>
                    <text x="41" y={y + 11} fontSize="9.8" fontFamily="monospace" fill={hasFlag ? '#a66412' : '#6e7884'}>
                      {cnt !== undefined && cnt !== null ? fmtShort(cnt) : '—'} · {hasFlag ? 'flagged' : 'verified'}
                    </text>
                  </g>
                )
              })}

              {/* Center Hub: Ingestion & Verification */}
              <g
                className="flow-node"
                onClick={() => onNavigate('autopilot')}
                role="button"
                tabIndex={0}
                aria-label="Open Data Autopilot"
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    onNavigate('autopilot')
                  }
                }}
              >
                <rect x="232" y="92" width="152" height="64" rx="12" fill="#faf9f6" stroke="#d3cfc4" strokeWidth="1.25" />
                <text x="247" y="116" fontSize="11.5" fontWeight="650" fill="#161d24">
                  Ingestion &amp; Checks
                </text>
                <text x="247" y="132" fontSize="10" fontFamily="monospace" fill="#1b6b57">
                  {validPct !== null ? `${validPct.toFixed(2)}% accepted` : 'Awaiting run'}
                </text>
                {/* Restrained pulsing signal bars */}
                {[18, 24, 30, 38, 30].map((h, idx) => (
                  <rect
                    key={idx}
                    x={338 + idx * 6.5}
                    y={146 - h * 0.55}
                    width="3.6"
                    height={h * 0.55}
                    rx="1.8"
                    fill={idx >= 3 ? '#1c7c72' : '#96c2bc'}
                    className="flow-eq-bar"
                    style={{ animationDelay: `${idx * 0.2}s` }}
                  />
                ))}
              </g>

              {/* Branch 1: DuckDB Engine */}
              <g className="flow-node" onClick={() => onNavigate('autopilot')}>
                <rect x="444" y="54" width="150" height="52" rx="11" fill="#ffffff" stroke="#d8d4ca" strokeWidth="1.2" />
                <circle cx="462" cy="80" r="8.5" fill="#e8f3f0" stroke="#1c7c72" strokeWidth="1.3" />
                <circle cx="462" cy="80" r="2.7" fill="#18645a" />
                <text x="477" y="77" fontSize="11" fontWeight="650" fill="#161d24">
                  DuckDB Local
                </text>
                <text x="477" y="91" fontSize="9.5" fill="#6e7884">
                  Minimized store
                </text>
                <text x="519" y="122" fontSize="9.5" fontFamily="monospace" textAnchor="middle" fill="#6e7884">
                  {throughput}
                </text>
              </g>

              {/* Branch 2: Privacy Guard */}
              <g className="flow-node" onClick={() => onNavigate('privacy')}>
                <rect x="444" y="142" width="150" height="52" rx="11" fill="#f5f8fa" stroke="#c4d3dd" strokeWidth="1.2" />
                <path
                  d="M462 159 L455 162 V167.5 C455 171.5 458 174.8 462 176 C466 174.8 469 171.5 469 167.5 V162 Z"
                  fill="#e6eef3"
                  stroke="#285873"
                  strokeWidth="1.3"
                />
                <text x="477" y="165" fontSize="11" fontWeight="650" fill="#161d24">
                  Privacy Guard
                </text>
                <text x="477" y="179" fontSize="9.5" fontFamily="monospace" fill="#285873">
                  k ≥ 10 · overlap
                </text>
                <text x="519" y="211" fontSize="9.5" textAnchor="middle" fill={dataset?.reference_matches ? '#1b6b57' : '#6e7884'}>
                  {dataset?.reference_matches ? 'Raw CSV match verified' : 'Pending verification'}
                </text>
              </g>

              {/* Terminal Node: Cohort Output */}
              <g
                className="flow-node"
                onClick={dataset ? onQuickRun : () => onNavigate('research')}
                role="button"
                tabIndex={0}
                aria-label="Run official cohort query"
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    if (dataset) onQuickRun()
                    else onNavigate('research')
                  }
                }}
              >
                <rect
                  x="632"
                  y="94"
                  width="102"
                  height="60"
                  rx="11"
                  fill="#eef6f4"
                  stroke="#1c7c72"
                  strokeWidth="1.4"
                  filter="url(#cohortGlow)"
                />
                <text x="683" y="117" fontSize="10" fontWeight="650" textAnchor="middle" fill="#18645a">
                  Official Cohort
                </text>
                <text x="683" y="137" fontSize="13.5" fontFamily="monospace" fontWeight="700" textAnchor="middle" fill="#142f42">
                  {result ? (result.suppressed ? 'Withheld' : `${result.count} pts`) : 'Run →'}
                </text>
              </g>
            </svg>
          </div>
        </div>
      </section>

      {/* 4 Sculpted KPI Cards */}
      <div className="kpi-cards" role="region" aria-label="Published dataset metrics">
        <div className="kpi-card">
          <div className="kpi-main">
            <div className="kpi-label">Patients in Source</div>
            <div className="kpi-val">{dataset ? fmtCount(dataset.tables.patients.input) : '—'}</div>
            <div className="kpi-note">Pseudonymized via local HMAC</div>
          </div>
          <div className="kpi-visual">
            <div className="donut-wrap" aria-label={`${Math.round(patPct)}% accepted`}>
              <svg width="60" height="60" viewBox="0 0 60 60" aria-hidden="true">
                <circle cx="30" cy="30" r="24" fill="none" stroke="#e5f3f0" strokeWidth="5.5" />
                <circle
                  cx="30"
                  cy="30"
                  r="24"
                  fill="none"
                  stroke="#1c7c72"
                  strokeWidth="5.5"
                  strokeLinecap="round"
                  strokeDasharray={`${(patPct / 100) * 150.8} 150.8`}
                  transform="rotate(-90 30 30)"
                />
              </svg>
              <span className="donut-center">
                <strong>{dataset ? `${Math.round(patPct)}%` : '—'}</strong>
                <small>accepted</small>
              </span>
            </div>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-main">
            <div className="kpi-label">Input Records</div>
            <div className="kpi-val">{totalIn !== null ? totalIn.toLocaleString() : '—'}</div>
            <div className="kpi-note">
              {totalAcc !== null ? `${fmtShort(totalAcc)} accepted across 4 CSVs` : 'Across 4 clinical CSV tables'}
            </div>
          </div>
          <div className="kpi-visual" aria-hidden="true">
            <svg width="78" height="36" viewBox="0 0 78 36">
              {[
                { h: 6, fill: '#b8c9d4' },
                { h: 12, fill: '#7da0b5' },
                { h: 20, fill: '#3d6e8c' },
                { h: 32, fill: '#142f42' },
              ].map((b, i) => (
                <rect key={i} x={i * 19 + 4} y={34 - b.h} width="12" height={b.h} rx="2.5" fill={b.fill} />
              ))}
            </svg>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-main">
            <div className="kpi-label">Obs. Quarantined</div>
            <div className="kpi-val is-warn">
              {dataset ? fmtCount(dataset.tables.observations.rejected) : '—'}
            </div>
            <div className="kpi-note">Incompatible units · obs.csv</div>
          </div>
          <div className="kpi-visual">
            {obsFlagPct && (
              <span className="badge badge-warn">
                <TriangleAlert size={10} /> {obsFlagPct}% Flagged
              </span>
            )}
            <button type="button" className="anomaly-link" onClick={() => onNavigate('autopilot')}>
              Review <ArrowRight size={11} />
            </button>
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-main">
            <div className="kpi-label">Privacy Threshold</div>
            <div className="kpi-val">{status ? `k ≥ ${status.minimum_cohort}` : '—'}</div>
            <div className="kpi-note">Smaller counts withheld · overlap guard</div>
          </div>
          <div className="kpi-visual" aria-hidden="true">
            <svg width="76" height="38" viewBox="0 0 76 38">
              <path
                d="M2 34 C 14 34, 22 6, 38 6 C 54 6, 62 34, 74 34 Z"
                fill="rgba(28, 124, 114, 0.14)"
              />
              <path
                d="M2 34 C 14 34, 22 6, 38 6 C 54 6, 62 34, 74 34"
                fill="none"
                stroke="#1c7c72"
                strokeWidth="1.8"
              />
              <line x1="22" y1="6" x2="22" y2="34" stroke="#d48824" strokeWidth="1.2" strokeDasharray="2 2" />
            </svg>
          </div>
        </div>
      </div>

      {/* Bottom Split: Source Tables + Real Diagnostics */}
      <div className="overview-bottom">
        <div className="sheet">
          <div className="sheet-top">
            <div>
              <h2 className="section-title">Source Tables</h2>
              <p className="section-sub">Ingested into local DuckDB · click any row to inspect counts</p>
            </div>
            <div className="filter-group">
              <div className="seg-bar" role="group" aria-label="Filter tables by status">
                <button
                  type="button"
                  className="seg-btn"
                  aria-pressed={tab === 'all'}
                  onClick={() => setTab('all')}
                >
                  All ({getTableOrder.length})
                </button>
                <button
                  type="button"
                  className="seg-btn"
                  aria-pressed={tab === 'anomalies'}
                  onClick={() => setTab('anomalies')}
                >
                  Flagged ({anomalyTables.length})
                </button>
              </div>
              <div className="filter-wrap">
                <Search size={12} aria-hidden="true" />
                <input
                  type="text"
                  placeholder="Search…"
                  aria-label="Search source tables"
                  value={filter}
                  onChange={e => setFilter(e.target.value)}
                />
              </div>
            </div>
          </div>

          <div className="table-wrapper" tabIndex={0} role="region" aria-label="Source tables accounting">
            <table className="data-table stackable">
              <thead>
                <tr>
                  <th>Table</th>
                  <th className="num">Records</th>
                  <th>Ingestion Status</th>
                  <th>Method &amp; Details</th>
                  <th>Status</th>
                  <th aria-label="Expand details" />
                </tr>
              </thead>
              <tbody>
                {filteredTables.map(name => {
                  const t = dataset?.tables[name]
                  const meta = tableMeta[name]
                  const inp = t?.input.count ?? null
                  const acc = t?.accepted.count ?? null
                  const rej = t?.rejected.count ?? null
                  const dup = t?.duplicates.count ?? null
                  const accPct = inp && acc !== null && inp > 0 ? (acc / inp) * 100 : 0
                  const rejPct = inp && rej !== null && inp > 0 ? (rej / inp) * 100 : 0
                  const hasRej = rej !== null && rej > 0
                  const isOpen = expanded === name

                  const detailText =
                    name === 'patients'
                      ? 'HMAC keyed pseudonyms · valid schema'
                      : name === 'conditions'
                        ? 'SNOMED-CT dictionary normalized'
                        : hasRej && name === 'observations'
                          ? `${rej.toLocaleString()} incompatible units flagged`
                          : hasRej && name === 'medications'
                            ? `${rej.toLocaleString()} stop-before-start quarantined`
                            : 'Explicit generic drug labels'

                  return (
                    <Fragment key={name}>
                      <tr
                        className="is-expandable"
                        onClick={() => setExpanded(isOpen ? null : name)}
                      >
                        <th>
                          <span className="file-name">{name}.csv</span>
                          <span className="cell-sub">{meta.domain}</span>
                        </th>
                        <td className="num" data-label="Records">
                          {dataset ? fmtCount(t?.input) : '—'}
                        </td>
                        <td data-label="Ingestion Status">
                          <div className="status-bar-cell">
                            <div className="dual-track" aria-hidden="true">
                              <span className="dual-ok" style={{ width: dataset ? `${accPct}%` : '0%' }} />
                              {hasRej && (
                                <span
                                  className="dual-warn"
                                  style={{ width: `${Math.max(1.8, rejPct)}%` }}
                                />
                              )}
                            </div>
                            <div className="dual-caption">
                              {dataset
                                ? `${accPct.toFixed(accPct === 100 ? 0 : 2)}% Accepted`
                                : 'Pending'}
                              {hasRej && (
                                <span className="warn-inline">
                                  {' '}· {rej.toLocaleString()} quarantined
                                </span>
                              )}
                            </div>
                          </div>
                        </td>
                        <td data-label="Method & Details" style={{ fontSize: 12.5 }}>
                          {detailText}
                        </td>
                        <td data-label="Status">
                          <span className={`badge ${hasRej ? 'badge-warn' : 'badge-ok'}`}>
                            {hasRej ? 'Review' : 'Ready'}
                          </span>
                        </td>
                        <td>
                          <button
                            type="button"
                            className={`expand-btn ${isOpen ? 'is-open' : ''}`}
                            aria-label={`${isOpen ? 'Collapse' : 'Expand'} ${name}.csv accounting`}
                            aria-expanded={isOpen}
                            onClick={e => {
                              e.stopPropagation()
                              setExpanded(isOpen ? null : name)
                            }}
                          >
                            <ChevronDown size={15} />
                          </button>
                        </td>
                      </tr>
                      {isOpen && t && (
                        <tr className="expanded-detail">
                          <td colSpan={6}>
                            <div className="detail-grid">
                              <div className="detail-kv">
                                <small>Accepted</small>
                                <strong>{fmtCount(t.accepted)}</strong>
                              </div>
                              <div className="detail-kv">
                                <small>Rejected</small>
                                <strong>{fmtCount(t.rejected)}</strong>
                              </div>
                              <div className="detail-kv">
                                <small>Duplicates removed</small>
                                <strong>{dup !== null ? dup.toLocaleString() : 'Withheld'}</strong>
                              </div>
                              <div style={{ textAlign: 'right' }}>
                                <button
                                  type="button"
                                  className="text-action"
                                  onClick={() => onNavigate('autopilot')}
                                >
                                  Open in Autopilot <ArrowRight size={12} />
                                </button>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>
          <div className="sheet-foot">
            <span>
              {dataset
                ? `Published ${dataset.dataset_version} · rules ${dataset.rule_version} · ${dataset.elapsed_seconds.toFixed(1)} s`
                : 'No dataset published yet.'}
            </span>
            <button type="button" className="text-action" onClick={() => onNavigate('autopilot')}>
              Full quarantine ledger <ArrowRight size={12} />
            </button>
          </div>
        </div>

        <aside className="sheet" aria-label="Pipeline and diagnostics summary">
          <div className="sheet-top" style={{ paddingBottom: 8 }}>
            <div>
              <h2 className="section-title">Pipeline &amp; Diagnostics</h2>
              <p className="section-sub">Cumulative runtime across 4 ingestion phases</p>
            </div>
          </div>

          <div style={{ height: 150, padding: '6px 14px 4px' }}>
            {stageChartData.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={stageChartData} margin={{ top: 8, right: 18, left: -16, bottom: 0 }}>
                  <defs>
                    <linearGradient id="stageFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#142f42" stopOpacity={0.18} />
                      <stop offset="95%" stopColor="#142f42" stopOpacity={0.01} />
                    </linearGradient>
                  </defs>
                  <XAxis
                    dataKey="name"
                    padding={{ left: 10, right: 10 }}
                    tick={{ fontSize: 10.5, fill: '#6e7884', fontFamily: 'ui-monospace, monospace' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 10, fill: '#6e7884', fontFamily: 'ui-monospace, monospace' }}
                    axisLine={false}
                    tickLine={false}
                    unit="s"
                  />
                  <Tooltip
                    formatter={(v: number) => [`${v} s`, 'Elapsed']}
                    contentStyle={{
                      background: '#fff',
                      border: '1px solid #d0cbc0',
                      borderRadius: 7,
                      fontSize: 11.5,
                      fontFamily: 'ui-monospace, monospace',
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="sec"
                    stroke="#142f42"
                    strokeWidth={2}
                    fill="url(#stageFill)"
                    isAnimationActive={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-block" style={{ padding: 24 }}>
                <p>No run telemetry yet.</p>
              </div>
            )}
          </div>

          <div className="diag-grid">
            <div className="diag-item">
              <Clock size={14} className="diag-icon" />
              <div>
                <div className="diag-label">Query Latency</div>
                <div className="diag-val">
                  {result ? `${result.elapsed_ms.toFixed(0)} ms` : 'Not run'}
                </div>
              </div>
            </div>
            <div className="diag-item">
              <Cpu size={14} className="diag-icon" />
              <div>
                <div className="diag-label">Throughput</div>
                <div className="diag-val">{throughput}</div>
              </div>
            </div>
            <div className="diag-item">
              <Database size={14} className={`diag-icon ${allBalanced ? 'ok' : ''}`} />
              <div>
                <div className="diag-label">Accounting</div>
                <div className="diag-val">{dataset ? (allBalanced ? '100% Balanced' : 'Check ledger') : '—'}</div>
              </div>
            </div>
            <div className="diag-item">
              <ShieldCheck size={14} className="diag-icon ok" />
              <div>
                <div className="diag-label">Privacy Guard</div>
                <div className="diag-val">k ≥ {status?.minimum_cohort ?? 10} Active</div>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </>
  )
}
