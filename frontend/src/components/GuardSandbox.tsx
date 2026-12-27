import { useState } from 'react'
import { CheckCircle2, RotateCcw, ShieldAlert, ShieldCheck } from 'lucide-react'
import { Button } from './ui/button'

type ScenarioId =
  | 'query_a'
  | 'query_b_overlap'
  | 'query_c_complement'
  | 'query_d_reimport_drop1'
  | 'query_e_repeat_a'

type SandboxResponse = {
  action: ScenarioId
  label: string
  version: string
  description: string
  population_size: number
  cohort_size: number
  minimum_cohort: number
  approved: boolean
  released_count: number | null
  reason: string
  before_groups: number[]
  candidate_groups: number[]
  after_groups: number[]
  history: ScenarioId[]
}

const SCENARIO_BUTTONS: { id: ScenarioId; title: string; tag: string; hint: string }[] = [
  { id: 'query_a', title: 'Query A · 12 adults', tag: 'v1 · Safe start', hint: 'Release 12 of 24 synthetic people' },
  { id: 'query_b_overlap', title: 'Query B · 11 overlapping', tag: 'v1 · Attack', hint: '12 − 11 = 1 exposed singleton' },
  { id: 'query_c_complement', title: 'Complement · 23 of 24', tag: 'v1 · Attack', hint: 'Leaves 1 person outside cohort' },
  { id: 'query_d_reimport_drop1', title: 'Re-import · minus 1', tag: 'v2 · Cross-version', hint: 'Same attack on a new dataset hash' },
  { id: 'query_e_repeat_a', title: 'Repeat Query A · 12', tag: 'v1 · Safe repeat', hint: 'Exact replay causes zero new split' },
]

export function GuardSandbox() {
  const [history, setHistory] = useState<ScenarioId[]>([])
  const [groups, setGroups] = useState<number[]>([24])
  const [last, setLast] = useState<SandboxResponse | null>(null)
  const [log, setLog] = useState<SandboxResponse[]>([])
  const [busyId, setBusyId] = useState<ScenarioId | null>(null)
  const [error, setError] = useState('')

  const runStep = async (action: ScenarioId) => {
    setBusyId(action)
    setError('')
    try {
      const res = await fetch('/api/guard-sandbox', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ history, action }),
      })
      if (!res.ok) throw new Error('Sandbox request failed.')
      const data: SandboxResponse = await res.json()
      setLast(data)
      setHistory(data.history)
      setGroups(data.after_groups)
      setLog(prev => [data, ...prev.slice(0, 5)])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusyId(null)
    }
  }

  const reset = () => {
    setHistory([])
    setGroups([24])
    setLast(null)
    setLog([])
    setError('')
  }

  const barGroups = last && !last.approved ? last.candidate_groups : groups
  const barCaption = last
    ? last.approved
      ? `Committed partition after ${last.label}: ${last.after_groups.join(' + ')} = 24`
      : `Rejected candidate split for ${last.label}: ${last.candidate_groups.join(' + ')} = 24 (reverted to ${last.after_groups.join(' + ')})`
    : 'Initial synthetic population: 1 unified group of 24 people'

  return (
    <section className="section" aria-label="Interactive disclosure guard simulator">
      <div className="section-head">
        <div>
          <h2 className="section-title">Live attack simulator — real guard engine</h2>
          <p className="section-sub">
            Calls the real <code>approve_release()</code> SQLite partition engine on an isolated
            synthetic 24-person population (never touches clinical.duckdb)
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={reset} disabled={busyId !== null || (log.length === 0 && !last)}>
          <RotateCcw size={12} /> Reset sandbox
        </Button>
      </div>

      <div className="sheet">
        <div className="sheet-pad">
          <div className="sandbox-buttons">
            {SCENARIO_BUTTONS.map(s => {
              const isAttack = s.tag.includes('Attack') || s.tag.includes('Cross-version')
              return (
                <button
                  type="button"
                  key={s.id}
                  className={`sandbox-btn ${isAttack ? 'is-attack' : ''}`}
                  disabled={busyId !== null}
                  onClick={() => runStep(s.id)}
                >
                  <div className="sandbox-btn-top">
                    <strong>{busyId === s.id ? 'Checking…' : s.title}</strong>
                    <span className={`badge ${isAttack ? 'badge-warn' : 'badge-neutral'}`}>{s.tag}</span>
                  </div>
                  <small>{s.hint}</small>
                </button>
              )
            })}
          </div>

          <div className="partition-stage" aria-live="polite">
            <div className="partition-head">
              <span className="mono" style={{ fontSize: 11, color: 'var(--ink-secondary)' }}>
                {barCaption}
              </span>
              {last && (
                <span className={`badge ${last.approved ? 'badge-ok' : 'badge-warn'}`}>
                  {last.approved ? (
                    <>
                      <CheckCircle2 size={11} /> Released ({last.released_count})
                    </>
                  ) : (
                    <>
                      <ShieldAlert size={11} /> Blocked
                    </>
                  )}
                </span>
              )}
            </div>

            <div className="partition-bar" role="img" aria-label={barCaption}>
              {barGroups.map((size, idx) => {
                const exposed = size < 10
                return (
                  <div
                    key={`${idx}-${size}-${last?.action ?? 'init'}`}
                    className={`partition-seg ${exposed ? 'is-exposed' : ''}`}
                    style={{ flexGrow: size }}
                    title={`${size} synthetic people${exposed ? ' (< 10 — blocked!)' : ''}`}
                  >
                    <strong>{size}</strong>
                    <small>{exposed ? 'exposed!' : 'safe'}</small>
                  </div>
                )
              })}
            </div>

            {last && (
              <p className={`partition-verdict ${last.approved ? 'ok' : 'warn'}`}>
                {last.approved ? <ShieldCheck size={14} /> : <ShieldAlert size={14} />}
                <span>{last.reason}</span>
              </p>
            )}
            {error && <p className="partition-verdict warn">{error}</p>}
          </div>
        </div>

        {log.length > 0 && (
          <div className="sandbox-log">
            <div className="sandbox-log-head">Recent evaluations ({log.length})</div>
            {log.map((entry, idx) => (
              <div className="sandbox-log-row" key={`${entry.action}-${idx}-${log.length}`}>
                <span className="mono" style={{ fontSize: 11.5, color: 'var(--ink)' }}>
                  {entry.label}
                </span>
                <span className="mono" style={{ fontSize: 11, color: 'var(--ink-muted)' }}>
                  {entry.version} · split [{entry.candidate_groups.join(', ')}]
                </span>
                <span className={`badge ${entry.approved ? 'badge-ok' : 'badge-warn'}`}>
                  {entry.approved ? `Released ${entry.released_count}` : 'Blocked'}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
