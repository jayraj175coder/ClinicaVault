import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import { type RuleRegistry } from '../types'

export function RuleRegistryPanel() {
  const [registry, setRegistry] = useState<RuleRegistry | null>(null)
  const [tab, setTab] = useState<'units' | 'medications' | 'conditions'>('units')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    fetch('/api/rules')
      .then(r => {
        if (!r.ok) throw new Error('Could not load rule registry.')
        return r.json()
      })
      .then(setRegistry)
      .catch(e => setError((e as Error).message))
  }, [])

  const q = search.trim().toLowerCase()
  const unitRows = (registry?.units ?? []).filter(
    u => !q || u.code.toLowerCase().includes(q) || u.canonical_unit.toLowerCase().includes(q),
  )
  const medRows = (registry?.medications ?? []).filter(
    m => !q || m.code.toLowerCase().includes(q) || m.generic.toLowerCase().includes(q),
  )
  const condRows = (registry?.conditions ?? []).filter(c => !q || c.toLowerCase().includes(q))

  return (
    <section className="section" aria-label="Clinical rule and unit registry">
      <div className="section-head">
        <div>
          <h2 className="section-title">Canonical rule &amp; unit registry</h2>
          <p className="section-sub">
            Pure non-identifying ontology driving ingestion — zero patient records or counts
          </p>
        </div>
        {registry && (
          <span className="badge badge-neutral">
            {registry.counts.observations} LOINC · {registry.counts.medications} RxNorm · {registry.counts.conditions} SNOMED
          </span>
        )}
      </div>

      <div className="sheet">
        <div className="sheet-top">
          <div className="seg-bar" role="group" aria-label="Ontology category">
            <button
              type="button"
              className="seg-btn"
              aria-pressed={tab === 'units'}
              onClick={() => setTab('units')}
            >
              Units ({registry?.counts.observations ?? '—'})
            </button>
            <button
              type="button"
              className="seg-btn"
              aria-pressed={tab === 'medications'}
              onClick={() => setTab('medications')}
            >
              Drugs ({registry?.counts.medications ?? '—'})
            </button>
            <button
              type="button"
              className="seg-btn"
              aria-pressed={tab === 'conditions'}
              onClick={() => setTab('conditions')}
            >
              Conditions ({registry?.counts.conditions ?? '—'})
            </button>
          </div>
          <div className="filter-wrap" style={{ width: 220 }}>
            <Search size={12} aria-hidden="true" />
            <input
              type="text"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search code, unit, drug…"
              aria-label="Filter rule registry"
            />
          </div>
        </div>

        {error && (
          <div className="empty-block">
            <p>{error}</p>
          </div>
        )}

        {!registry && !error && (
          <div className="empty-block">
            <p>Loading rule registry…</p>
          </div>
        )}

        {registry && tab === 'units' && (
          <div className="table-wrapper" style={{ maxHeight: 320 }} tabIndex={0} role="region" aria-label="Canonical LOINC unit registry">
            <table className="data-table stackable">
              <thead>
                <tr>
                  <th>LOINC Code</th>
                  <th>Canonical Unit</th>
                  <th>Allowed Source Units</th>
                  <th>Policy</th>
                </tr>
              </thead>
              <tbody>
                {unitRows.slice(0, 60).map(u => (
                  <tr key={u.code}>
                    <th>
                      <span className="file-name">{u.code}</span>
                    </th>
                    <td className="mono" data-label="Canonical Unit">
                      {u.canonical_unit || '—'}
                    </td>
                    <td className="mono" data-label="Allowed Units">
                      {u.allowed_units.length ? u.allowed_units.join(', ') : 'none'}
                    </td>
                    <td data-label="Policy">
                      <span className={`badge ${u.override ? 'badge-accent' : 'badge-neutral'}`}>
                        {u.override ? 'Explicit override' : 'Dominant unit'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {registry && tab === 'medications' && (
          <div className="table-wrapper" style={{ maxHeight: 320 }} tabIndex={0} role="region" aria-label="Generic medication rules">
            <table className="data-table stackable">
              <thead>
                <tr>
                  <th>RxNorm Code</th>
                  <th>Normalized Generic Label</th>
                  <th>Provenance</th>
                </tr>
              </thead>
              <tbody>
                {medRows.slice(0, 60).map(m => (
                  <tr key={`${m.code}-${m.generic}`}>
                    <th>
                      <span className="file-name">{m.code}</span>
                    </th>
                    <td className="mono" data-label="Generic">
                      {m.generic}
                    </td>
                    <td data-label="Provenance" style={{ fontSize: 12 }}>
                      {m.provenance}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {registry && tab === 'conditions' && (
          <div className="sheet-pad" style={{ maxHeight: 280, overflow: 'auto' }}>
            <div className="schema-cols" style={{ gap: 6 }}>
              {condRows.map(code => (
                <span
                  key={code}
                  className={`badge ${code === '44054006' ? 'badge-accent' : 'badge-neutral'}`}
                  style={{ fontFamily: 'var(--font-mono)' }}
                >
                  {code}
                  {code === '44054006' ? ' · Diabetes' : ''}
                </span>
              ))}
            </div>
          </div>
        )}

        <div className="sheet-foot">
          <span>{registry?.note ?? 'Non-identifying vocabulary ontology.'}</span>
          {tab !== 'conditions' && (
            <span className="mono" style={{ fontSize: 11 }}>
              Showing first {Math.min(60, tab === 'units' ? unitRows.length : medRows.length)} of{' '}
              {tab === 'units' ? unitRows.length : medRows.length} matches
            </span>
          )}
        </div>
      </div>
    </section>
  )
}
