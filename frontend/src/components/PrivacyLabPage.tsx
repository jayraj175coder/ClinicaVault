import { useState } from 'react'
import { CheckCircle2, Info, LockKeyhole, Play, RefreshCw, ShieldCheck } from 'lucide-react'
import { Button } from './ui/button'
import { GuardSandbox } from './GuardSandbox'
import { type Dataset, type Lab, type PageId } from '../types'

type Props = {
  dataset: Dataset | null
  lab: Lab | null
  labBusy: boolean
  onRunTests: () => void
  onNavigate: (page: PageId) => void
}

export function PrivacyLabPage({ dataset, lab, labBusy, onRunTests, onNavigate }: Props) {
  const [filter, setFilter] = useState<'all' | 'pass' | 'fail'>('all')

  const keyPassed = lab
    ? lab.cases.filter(c => ['Stable keyed pseudonym', 'Key separation'].includes(c.name) && c.passed).length
    : null
  const suppPassed = lab
    ? lab.cases.filter(c => c.name.startsWith('Suppression boundary') && c.passed).length
    : null
  const guardPassed = lab
    ? lab.cases.filter(c => /overlap|complement|cross-version|identical release|first safe/i.test(c.name) && c.passed).length
    : null

  const visibleCases = lab
    ? lab.cases.filter(c => (filter === 'all' ? true : filter === 'pass' ? c.passed : !c.passed))
    : []

  const controls = [
    {
      title: 'Keyed HMAC-SHA256 pseudonyms',
      badge: keyPassed === 2 ? 'Verified' : 'Pending',
      tone: keyPassed === 2 ? 'badge-ok' : 'badge-neutral',
      icon: LockKeyhole,
      body: 'Source patient IDs are replaced with deterministic HMAC tokens using a local secret key. Direct identifiers, encounter IDs and payer IDs are dropped at ingestion.',
      proof: keyPassed !== null ? `${keyPassed}/2 stability & key-separation checks passed` : 'Run suite to verify',
      ok: keyPassed === 2,
    },
    {
      title: 'Small-cohort suppression (k < 10)',
      badge: suppPassed === 4 ? 'Verified' : 'Pending',
      tone: suppPassed === 4 ? 'badge-ok' : 'badge-neutral',
      icon: ShieldCheck,
      body: 'Every count below 10 — including zero — is suppressed server-side. No patient lists, exact dates, intermediate cohorts or percentages leak through the API.',
      proof: suppPassed !== null ? `${suppPassed}/4 boundary checks (0, 1, 9, 10) passed` : 'Run suite to verify',
      ok: suppPassed === 4,
    },
    {
      title: 'Cross-version disclosure guard',
      badge: guardPassed !== null && guardPassed >= 5 ? 'Verified' : 'Pending',
      tone: guardPassed !== null && guardPassed >= 5 ? 'badge-ok' : 'badge-neutral',
      icon: ShieldCheck,
      body: 'A persistent SQLite partition ledger tracks released membership classes across reimports under the same key and blocks queries creating nonempty groups below 10.',
      proof: guardPassed !== null ? `${guardPassed} overlap & cross-version checks passed` : 'Run suite to verify',
      ok: guardPassed !== null && guardPassed >= 5,
    },
    {
      title: 'Local parameterized boundary',
      badge: dataset?.reference_matches ? 'Verified' : 'Pending',
      tone: dataset?.reference_matches ? 'badge-ok' : 'badge-neutral',
      icon: Info,
      body: 'Bound to 127.0.0.1 with strict Pydantic validation and sanitized error responses. Official SQL is checked against a separate raw-CSV Python calculation before publish.',
      proof: dataset?.reference_matches ? 'Publication verified; no auth or RBAC in prototype' : 'Import dataset to verify',
      ok: Boolean(dataset?.reference_matches),
    },
  ]

  return (
    <>
      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Implemented privacy controls</h2>
            <p className="section-sub">Local pseudonymized records remain sensitive; no regulatory compliance is claimed</p>
          </div>
        </div>
        <div className="control-grid">
          {controls.map(c => (
            <div className="control-cell" key={c.title}>
              <div className="control-head">
                <span className="control-title">
                  <c.icon size={15} /> {c.title}
                </span>
                <span className={`badge ${c.tone}`}>{c.badge}</span>
              </div>
              <p className="control-copy">{c.body}</p>
              <div className={`control-proof ${c.ok ? 'ok' : ''}`}>
                {c.ok ? <CheckCircle2 size={13} /> : <Info size={13} />}
                {c.proof}
              </div>
            </div>
          ))}
        </div>
      </section>

      <GuardSandbox />

      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Executable synthetic verification suite</h2>
            <p className="section-sub">Runs isolated fixtures in-memory and temp directories — never touches or prints source patients</p>
          </div>
          <Button onClick={onRunTests} disabled={labBusy}>
            {labBusy ? <RefreshCw size={13} className="spin" /> : <Play size={13} />}
            {labBusy ? 'Running checks…' : lab ? 'Re-run suite' : 'Run 20 synthetic checks'}
          </Button>
        </div>

        <div className="sheet">
          {lab && (
            <>
              <div className="pass-track" aria-hidden="true">
                <div className="pass-fill" style={{ width: `${(lab.passed / lab.total) * 100}%` }} />
              </div>
              <div
                className="sheet-pad"
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 12,
                  paddingBlock: 12,
                  borderBottom: '1px solid var(--line)',
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span className={`badge ${lab.passed === lab.total ? 'badge-ok' : 'badge-warn'}`}>
                    {lab.passed} / {lab.total} passed
                  </span>
                  <span style={{ fontSize: 12, color: 'var(--ink-muted)' }}>
                    Synthetic fixtures executed live against normalization, privacy &amp; guard modules
                  </span>
                </div>
                <div className="seg-bar" role="group" aria-label="Filter test results">
                  {(['all', 'pass', 'fail'] as const).map(f => (
                    <button
                      type="button"
                      key={f}
                      className="seg-btn"
                      aria-pressed={filter === f}
                      onClick={() => setFilter(f)}
                    >
                      {f === 'all' ? `All (${lab.total})` : f === 'pass' ? `Pass (${lab.passed})` : `Fail (${lab.total - lab.passed})`}
                    </button>
                  ))}
                </div>
              </div>
            </>
          )}

          {labBusy ? (
            <div className="empty-block" role="status">
              <RefreshCw size={20} className="spin" style={{ margin: '0 auto' }} />
              <p>Executing date, unit, reference, suppression and cross-version overlap assertions…</p>
            </div>
          ) : lab ? (
            <div className="table-wrapper" tabIndex={0} role="region" aria-label="Synthetic test results">
              <table className="data-table stackable">
                <thead>
                  <tr>
                    <th>Scenario</th>
                    <th>Expected</th>
                    <th>Observed</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleCases.map(c => (
                    <tr key={c.name}>
                      <th>
                        {c.name}
                        <span className="cell-sub">{c.input}</span>
                      </th>
                      <td className="mono" data-label="Expected">{JSON.stringify(c.expected)}</td>
                      <td className="mono" data-label="Observed">{JSON.stringify(c.observed)}</td>
                      <td data-label="Status">
                        <span className={`badge ${c.passed ? 'badge-ok' : 'badge-warn'}`}>
                          {c.passed ? 'Pass' : 'Fail'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-block">
              <h3>No test run in this session</h3>
              <p>Run the suite to verify impossible dates, unknown patients, wrong units, duplicates, suppression and differencing.</p>
            </div>
          )}

          <div className="sheet-foot">
            <span>Complements the 23-test Pytest suite; does not replace full CI regression testing.</span>
            <Button variant="outline" size="sm" onClick={() => onNavigate('evidence')}>
              Open Evidence &amp; Impact →
            </Button>
          </div>
        </div>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2 className="section-title">Why threshold suppression alone fails (differencing)</h2>
            <p className="section-sub">Illustrative synthetic numbers — demonstrates the multi-query disclosure threat</p>
          </div>
        </div>
        <div className="sheet">
          <div className="sheet-pad">
            <div className="diff-equation">
              <div className="eq-card">
                <div className="eq-label">Synthetic release A</div>
                <div className="eq-val">12</div>
                <div className="eq-sub">Passes k ≥ 10 rule</div>
              </div>
              <span className="eq-op" aria-hidden="true">−</span>
              <div className="eq-card">
                <div className="eq-label">Synthetic release B</div>
                <div className="eq-val">11</div>
                <div className="eq-sub">Passes k ≥ 10 rule</div>
              </div>
              <span className="eq-op" aria-hidden="true">=</span>
              <div className="eq-card exposed">
                <div className="eq-label">Inferred singleton</div>
                <div className="eq-val">1 person</div>
                <div className="eq-sub">Blocked by partition guard</div>
              </div>
            </div>
          </div>
          <div className="risk-columns">
            <div className="risk-col">
              <h3>Implemented</h3>
              <p>
                {lab?.differencing.implemented ??
                  'Minimum cohort 10; persistent membership partition checks across versions; allowlisted aggregate criteria only.'}
              </p>
            </div>
            <div className="risk-col">
              <h3>Residual risks</h3>
              <p>
                {lab?.differencing.remaining ??
                  'Requires keeping pseudonym.key and disclosure.sqlite together. Denial signals, timing, external linkage and independent stores remain risks.'}
              </p>
            </div>
            <div className="risk-col">
              <h3>Proposed future work</h3>
              <p>
                {lab?.differencing.proposed ??
                  'Authentication, audited approvals, overlap-aware query budgets, stable approved cohort releases and calibrated differential privacy.'}
              </p>
            </div>
          </div>
        </div>
      </section>
    </>
  )
}
