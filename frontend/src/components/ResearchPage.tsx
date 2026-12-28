import { useState } from 'react'
import { Check, CheckCircle2, Copy, FileText, LockKeyhole, Play, RotateCcw, Sparkles } from 'lucide-react'
import { Button } from './ui/button'
import {
  type Dataset,
  type PageId,
  type QueryHistoryItem,
  type Result,
  type Status,
  modeLabels,
} from '../types'

type Props = {
  dataset: Dataset | null
  status: Status | null
  result: Result | null
  busy: boolean
  mode: string
  diagnosis: string
  drug: string
  threshold: string
  age: string
  history: QueryHistoryItem[]
  onModeChange: (v: string) => void
  onDiagnosisChange: (v: string) => void
  onDrugChange: (v: string) => void
  onThresholdChange: (v: string) => void
  onAgeChange: (v: string) => void
  onReset: () => void
  onRun: () => void
  onExport: () => void
  onNavigate: (page: PageId) => void
}

export function ResearchPage({
  dataset,
  status,
  result,
  busy,
  mode,
  diagnosis,
  drug,
  threshold,
  age,
  history,
  onModeChange,
  onDiagnosisChange,
  onDrugChange,
  onThresholdChange,
  onAgeChange,
  onReset,
  onRun,
  onExport,
  onNavigate,
}: Props) {
  const [copied, setCopied] = useState(false)
  const [prompt, setPrompt] = useState('')
  const [parsedNote, setParsedNote] = useState('')

  const parsePlainEnglish = () => {
    const text = prompt.trim().toLowerCase()
    if (!text) return
    const ageMatch = text.match(/(?:age|aged|over|>=|≥|above)\s*(\d{1,3})/)
    const hbaMatch = text.match(/(?:hba1c|a1c)[^0-9]{0,20}(\d{1,2}(?:\.\d{1,4})?)/)
    const numMatch = text.match(/(?:>|above|over)\s*(\d{1,2}\.\d{1,4})/)
    const codeMatch = text.match(/\b(\d{6,10})\b/)
    const knownDrugs = ['metformin', 'lisinopril', 'insulin', 'atorvastatin', 'aspirin', 'amlodipine', 'losartan', 'glipizide']
    const matchedDrug = knownDrugs.find(d => text.includes(d))

    const changes: string[] = []
    const wantsDiagOnly = text.includes('diagnosis only') || (text.includes('diabetes') && !matchedDrug && !hbaMatch)
    const wantsDrugOnly = text.includes('drug only') || text.includes('medication only')
    const wantsLabOnly = text.includes('lab only') || (Boolean(hbaMatch) && !matchedDrug && !text.includes('diabetes'))

    if (wantsDiagOnly) {
      onModeChange('diagnosis')
      onDiagnosisChange(codeMatch?.[1] ?? '44054006')
      changes.push(`mode=diagnosis (${codeMatch?.[1] ?? '44054006'})`)
    } else if (wantsDrugOnly && matchedDrug) {
      onModeChange('drug')
      onDrugChange(matchedDrug)
      changes.push(`mode=drug (${matchedDrug})`)
    } else if (wantsLabOnly && (hbaMatch || numMatch)) {
      const th = hbaMatch?.[1] ?? numMatch?.[1] ?? '5.7'
      onModeChange('lab')
      onThresholdChange(th)
      changes.push(`mode=lab (>${th}%)`)
    } else {
      onModeChange('official')
      if (codeMatch) {
        onDiagnosisChange(codeMatch[1])
        changes.push(`diagnosis=${codeMatch[1]}`)
      } else if (text.includes('diabetes')) {
        onDiagnosisChange('44054006')
        changes.push('diagnosis=44054006')
      }
      if (matchedDrug) {
        onDrugChange(matchedDrug)
        changes.push(`drug=${matchedDrug}`)
      }
      if (ageMatch) {
        onAgeChange(ageMatch[1])
        changes.push(`min_age=${ageMatch[1]}`)
      }
      const th = hbaMatch?.[1] ?? numMatch?.[1]
      if (th) {
        onThresholdChange(th)
        changes.push(`HbA1c>${th}%`)
      }
    }
    setParsedNote(
      changes.length
        ? `Mapped deterministically (no LLM, no raw SQL): ${changes.join(', ')}. Review below and click Run query.`
        : 'No recognized fields matched. Try: "adults over 45 on metformin with HbA1c above 6.5".',
    )
  }

  const copySql = async () => {
    if (!result) return
    try {
      await navigator.clipboard.writeText(result.sql)
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      /* ignore clipboard denial */
    }
  }

  const downloadCertificate = () => {
    if (!result?.certificate) return
    const url = URL.createObjectURL(new Blob([JSON.stringify(result.certificate, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `clinicavault-certificate-${result.certificate.certificate_id.slice(0, 8)}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  const diagActive = mode === 'official' || mode === 'diagnosis'
  const drugActive = mode === 'official' || mode === 'drug'
  const ageActive = mode === 'official'
  const labActive = mode === 'official' || mode === 'lab'

  return (
    <div className="split-research">
      <div>
        <div
          className="sheet"
          onKeyDown={e => {
            if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && dataset && !busy && !status?.running) {
              e.preventDefault()
              onRun()
            }
          }}
        >
          <form
            className="nl-bar"
            onSubmit={e => {
              e.preventDefault()
              parsePlainEnglish()
            }}
          >
            <Sparkles size={14} className="nl-icon" aria-hidden="true" />
            <input
              type="text"
              value={prompt}
              onChange={e => setPrompt(e.target.value)}
              placeholder='Plain English → rules, e.g. "adults over 45 on metformin with HbA1c above 6.5"'
              aria-label="Plain English cohort parser"
            />
            <Button type="submit" variant="outline" size="sm">
              Parse rules
            </Button>
          </form>
          {parsedNote && <div className="nl-note">{parsedNote}</div>}

          <div className="sheet-pad" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <div className="seg-bar" role="group" aria-label="Query mode">
              {(['official', 'diagnosis', 'drug', 'lab'] as const).map(m => (
                <button
                  type="button"
                  key={m}
                  className="seg-btn"
                  aria-pressed={mode === m}
                  onClick={() => onModeChange(m)}
                >
                  {modeLabels[m]}
                </button>
              ))}
            </div>
            <Button variant="ghost" size="sm" onClick={onReset}>
              <RotateCcw size={13} /> Reset preset
            </Button>
          </div>

          <div className="rule-list">
            <div className={`rule-row ${diagActive ? '' : 'is-inactive'}`}>
              <span className="rule-num">01</span>
              <div>
                <div className="rule-title">
                  {diagnosis === '44054006' ? 'Type 2 diabetes mellitus' : 'Diagnosis code'}
                </div>
                <div className="rule-hint">SNOMED code present at any recorded date</div>
              </div>
              <div className="rule-input-wrap">
                <label htmlFor="diag-code">SNOMED code</label>
                <input
                  id="diag-code"
                  type="text"
                  disabled={!diagActive}
                  value={diagnosis}
                  onChange={e => onDiagnosisChange(e.target.value)}
                />
              </div>
            </div>

            <div className={`rule-row ${drugActive ? '' : 'is-inactive'}`}>
              <span className="rule-num">02</span>
              <div>
                <div className="rule-title">First medication start</div>
                <div className="rule-hint">Earliest START across matching generic ingredient rows</div>
              </div>
              <div className="rule-input-wrap">
                <label htmlFor="drug-name">Generic name</label>
                <input
                  id="drug-name"
                  type="text"
                  disabled={!drugActive}
                  value={drug}
                  onChange={e => onDrugChange(e.target.value)}
                />
              </div>
            </div>

            <div className={`rule-row ${ageActive ? '' : 'is-inactive'}`}>
              <span className="rule-num">03</span>
              <div>
                <div className="rule-title">Minimum age at index date</div>
                <div className="rule-hint">Completed calendar years on earliest start date</div>
              </div>
              <div className="rule-input-wrap">
                <label htmlFor="min-age">Years (≥)</label>
                <input
                  id="min-age"
                  type="number"
                  min={0}
                  max={120}
                  disabled={!ageActive}
                  value={age}
                  onChange={e => onAgeChange(e.target.value)}
                />
              </div>
            </div>

            <div className={`rule-row ${labActive ? '' : 'is-inactive'}`}>
              <span className="rule-num">04</span>
              <div>
                <div className="rule-title">HbA1c laboratory result</div>
                <div className="rule-hint">LOINC 4548-4 in % units only (exact decimal compare)</div>
              </div>
              <div className="rule-input-wrap">
                <label htmlFor="lab-threshold">Strictly greater than (%)</label>
                <input
                  id="lab-threshold"
                  type="number"
                  step="0.1"
                  min="0"
                  max="30"
                  disabled={!labActive}
                  value={threshold}
                  onChange={e => onThresholdChange(e.target.value)}
                />
              </div>
            </div>
          </div>

          {mode === 'official' && (
            <div className="temporal-band" aria-label="Temporal constraint">
              <div className="temporal-caption">Temporal relationship</div>
              <div className="temporal-axis">
                <div className="temporal-node">
                  <span className="temporal-dot" />
                  <div>
                    <strong>First {drug || 'drug'} start</strong>
                    <small>Age ≥ {age || 0} evaluated here</small>
                  </div>
                </div>
                <div className="temporal-span">
                  <span>strictly later calendar day</span>
                </div>
                <div className="temporal-node">
                  <span className="temporal-dot open" />
                  <div>
                    <strong>HbA1c &gt; {threshold || '0'}%</strong>
                    <small>LOINC 4548-4</small>
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="sheet-foot">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <LockKeyhole size={13} /> Aggregate only · k &lt; 10 withheld · overlap guard active
            </span>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <span className="mono" style={{ fontSize: 10.5, color: 'var(--ink-muted)' }}>Ctrl+Enter</span>
              <Button onClick={onRun} disabled={busy || !dataset || status?.running}>
                <Play size={13} /> {busy ? 'Running…' : 'Run query'}
              </Button>
            </div>
          </div>
        </div>

        {history.length > 0 && (
          <div className="history-strip" aria-label="Queries executed this session">
            {history.map(item => (
              <span className="history-chip" key={item.id}>
                <span>{item.label}</span>
                <strong>{item.suppressed ? 'Withheld' : item.count?.toLocaleString()}</strong>
                <span>{item.elapsed_ms.toFixed(0)}ms</span>
              </span>
            ))}
          </div>
        )}

        <div style={{ marginTop: 18 }}>
          <button type="button" className="text-action" onClick={() => onNavigate('privacy')}>
            Verify privacy controls &amp; overlap guard in Privacy Lab →
          </button>
        </div>
      </div>

      <aside
        className={`result-sheet ${result?.suppressed ? 'is-suppressed' : ''}`}
        aria-live="polite"
      >
        {result ? (
          <>
            <div className="result-figure-wrap">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <span className={`badge ${result.suppressed ? 'badge-warn' : 'badge-ok'}`}>
                  {result.suppressed ? (
                    'Privacy withheld'
                  ) : result.reference_matches ? (
                    <>
                      <CheckCircle2 size={11} /> Verified cohort
                    </>
                  ) : result.layer2_verified ? (
                    <>
                      <CheckCircle2 size={11} /> Layer 2 verified
                    </>
                  ) : (
                    'Aggregate released'
                  )}
                </span>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {result.certificate && (
                    <Button variant="outline" size="sm" onClick={downloadCertificate}>
                      <FileText size={12} /> Certificate
                    </Button>
                  )}
                  <Button variant="outline" size="sm" onClick={onExport}>
                    <FileText size={12} /> JSON
                  </Button>
                </div>
              </div>
              <div className={`result-figure ${result.suppressed ? 'is-suppressed' : ''}`}>
                {result.suppressed ? 'Withheld' : result.count?.toLocaleString()}
              </div>
              <p className="result-caption">
                {result.suppressed
                  ? 'Refused by minimum cohort threshold or persistent cross-version overlap guard.'
                  : 'Distinct patients matching all active cohort criteria.'}
              </p>
            </div>

            <dl className="result-meta">
              <div className="result-meta-cell">
                <dt>Latency</dt>
                <dd>{result.elapsed_ms.toFixed(1)} ms</dd>
              </div>
              <div className="result-meta-cell">
                <dt>Rule version</dt>
                <dd>{result.rule_version}</dd>
              </div>
              <div className="result-meta-cell">
                <dt>Dataset hash</dt>
                <dd>{result.dataset_version}</dd>
              </div>
              <div className="result-meta-cell">
                <dt>Threshold</dt>
                <dd>{String(result.definition.threshold ?? '—')}%</dd>
              </div>
              <div className="result-meta-cell full">
                <dt>Dual verification</dt>
                <dd>
                  {result.reference_matches === true
                    ? 'Layer 1 (raw CSV) + Layer 2 (SQL↔Python) exact match'
                    : result.layer2_verified
                      ? 'Layer 2 (SQL↔Python membership) exact match'
                      : 'Layer 1 applies to official preset only'}
                  {result.verification_ms !== undefined ? ` · verify ${result.verification_ms.toFixed(1)} ms` : ''}
                  {result.privacy_ms !== undefined ? ` · guard ${result.privacy_ms.toFixed(1)} ms` : ''}
                </dd>
              </div>
              {result.certificate && (
                <div className="result-meta-cell full">
                  <dt>Certificate SHA-256</dt>
                  <dd style={{ fontSize: 10.5 }}>{result.certificate.certificate_sha256}</dd>
                </div>
              )}
            </dl>

            <details className="cv-details">
              <summary>Inspect parameterized SQL &amp; definition</summary>
              <div className="details-body">
                <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 8 }}>
                  <Button variant="outline" size="sm" onClick={copySql}>
                    {copied ? <Check size={12} /> : <Copy size={12} />}
                    {copied ? 'Copied SQL' : 'Copy SQL'}
                  </Button>
                </div>
                <pre className="code-block">
                  {JSON.stringify(
                    {
                      definition: result.definition,
                      parameters: result.parameters,
                      sql: result.sql,
                      evidence: result.evidence,
                    },
                    null,
                    2,
                  )}
                </pre>
              </div>
            </details>
          </>
        ) : (
          <div className="result-placeholder">
            <h3>{dataset ? 'Ready to run cohort' : 'No dataset published'}</h3>
            <p>
              {dataset
                ? 'Execute the cohort specification to inspect the aggregate count, latency and SQL provenance.'
                : 'Import a compatible CSV folder in Data Autopilot first.'}
            </p>
          </div>
        )}
      </aside>
    </div>
  )
}
