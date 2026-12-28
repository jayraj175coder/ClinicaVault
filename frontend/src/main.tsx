import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  FileCheck2,
  FlaskConical,
  Layers,
  LayoutGrid,
  Play,
  RefreshCw,
  Search,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { Button } from './components/ui/button'
import { OverviewPage } from './components/OverviewPage'
import { AutopilotPage } from './components/AutopilotPage'
import { ResearchPage } from './components/ResearchPage'
import { PrivacyLabPage } from './components/PrivacyLabPage'
import { EvidencePage } from './components/EvidencePage'
import { CommandPalette } from './components/CommandPalette'
import {
  type Dataset,
  type Lab,
  type PageId,
  type QueryHistoryItem,
  type Result,
  type SchemaTable,
  type Status,
  fmtShort,
  modeLabels,
  totalSourceRows,
} from './types'
import './styles.css'

const NAV_ITEMS: { id: PageId; icon: React.ElementType; label: string; title: string; subtitle: string }[] = [
  {
    id: 'overview',
    icon: LayoutGrid,
    label: 'Overview',
    title: 'Coherent clinical cohort, normalized locally.',
    subtitle: 'Four synthetic CSV tables converted into a pseudonymized DuckDB store with balanced accounting and aggregate-only queries.',
  },
  {
    id: 'autopilot',
    icon: Layers,
    label: 'Autopilot',
    title: 'Data Autopilot',
    subtitle: 'Validate headers, normalize dates and generic names, quarantine incompatible units, and verify row accounting.',
  },
  {
    id: 'research',
    icon: FlaskConical,
    label: 'Studio',
    title: 'Research Studio',
    subtitle: 'Compose validated aggregate queries with exact decimal precision, temporal checks and SQL provenance.',
  },
  {
    id: 'privacy',
    icon: ShieldCheck,
    label: 'Privacy',
    title: 'Privacy & Testing Lab',
    subtitle: 'Inspect cryptographic pseudonymization, cross-version overlap protection and run isolated synthetic checks.',
  },
  {
    id: 'evidence',
    icon: FileCheck2,
    label: 'Evidence',
    title: 'Evidence & Impact',
    subtitle: 'Measured throughput, query latency, verification status and reproducible JSON dossier export.',
  },
]

async function request<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(
    `/api/${path}`,
    body !== undefined
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
      : undefined,
  )
  if (!res.ok) {
    let message = 'The request could not be completed.'
    try {
      const e = await res.json()
      if (typeof e.detail === 'string') message = e.detail
      else message = 'Check the query fields and try again.'
    } catch {
      /* keep fallback message */
    }
    throw new Error(message)
  }
  return res.json()
}

function BrandMark() {
  return (
    <svg width="28" height="28" viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill="#142F42" />
      <path d="M16 7.5V24.5M7.5 16H24.5" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="16" cy="16" r="3.6" fill="#142F42" stroke="#56B9AC" strokeWidth="2.2" />
    </svg>
  )
}

function App() {
  const [page, setPage] = useState<PageId>('overview')
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [status, setStatus] = useState<Status | null>(null)
  const [dataset, setDataset] = useState<Dataset | null>(null)
  const [schemas, setSchemas] = useState<SchemaTable[] | null>(null)
  const [error, setError] = useState('')
  const [folder, setFolder] = useState('')
  const [dryRun, setDryRun] = useState(false)
  const [shiftDates, setShiftDates] = useState(false)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Result | null>(null)
  const [history, setHistory] = useState<QueryHistoryItem[]>([])
  const [lab, setLab] = useState<Lab | null>(null)
  const [labBusy, setLabBusy] = useState(false)
  const [mode, setMode] = useState('official')
  const [diagnosis, setDiagnosis] = useState('44054006')
  const [drug, setDrug] = useState('metformin')
  const [threshold, setThreshold] = useState('5.7')
  const [age, setAge] = useState('18')
  const [manualMinutes, setManualMinutes] = useState('30')
  const headingRef = useRef<HTMLHeadingElement | null>(null)

  const load = async () => {
    try {
      const s = await request<Status>('status')
      setStatus(s)
      if (s.available) setDataset(await request<Dataset>('dataset'))
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  useEffect(() => {
    load()
    request<{ tables: SchemaTable[] }>('schemas')
      .then(d => setSchemas(d.tables))
      .catch(() => {})
    const timer = setInterval(load, 2500)
    return () => clearInterval(timer)
  }, [])

  // Keyboard shortcut Ctrl/Cmd + K for Command Palette
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen(o => !o)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const navigate = (next: PageId) => {
    if (next === page) return
    const apply = () => {
      setPage(next)
      setError('')
      window.scrollTo({ top: 0 })
    }
    const doc = document as Document & {
      startViewTransition?: (cb: () => void) => { finished: Promise<void> }
    }
    if (doc.startViewTransition && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const t = doc.startViewTransition(apply)
      t.finished.finally(() => headingRef.current?.focus({ preventScroll: true }))
    } else {
      apply()
      requestAnimationFrame(() => headingRef.current?.focus({ preventScroll: true }))
    }
  }

  const startImport = async () => {
    setBusy(true)
    setError('')
    try {
      await request('import', { folder, dry_run: dryRun, shift_dates: shiftDates })
      if (!dryRun) {
        setDataset(null)
        setResult(null)
      }
      await load()
      navigate('autopilot')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const runQuery = async (override?: { mode: string; diagnosis: string; drug: string; threshold: string; age: string }) => {
    const q = override ?? { mode, diagnosis, drug, threshold, age }
    setBusy(true)
    setResult(null)
    setError('')
    try {
      const res = await request<Result>('research', {
        mode: q.mode,
        diagnosis: q.diagnosis,
        drug: q.drug,
        lab: '4548-4',
        threshold: q.threshold,
        min_age: Number(q.age),
      })
      setResult(res)
      const label =
        q.mode === 'official'
          ? `official >${q.threshold}%`
          : q.mode === 'lab'
            ? `HbA1c >${q.threshold}%`
            : q.mode === 'drug'
              ? q.drug || 'drug'
              : q.diagnosis || 'diagnosis'
      setHistory(prev => [
        {
          id: `${Date.now()}`,
          mode: q.mode,
          label: label || modeLabels[q.mode],
          count: res.count,
          suppressed: res.suppressed,
          elapsed_ms: res.elapsed_ms,
          timestamp: new Date().toISOString(),
        },
        ...prev.slice(0, 5),
      ])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const runTests = async () => {
    setLabBusy(true)
    setError('')
    try {
      setLab(await request<Lab>('tests', {}))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLabBusy(false)
    }
  }

  const runOfficialCohort = () => {
    navigate('research')
    runQuery({ mode: 'official', diagnosis: '44054006', drug: 'metformin', threshold: '5.7', age: '18' })
  }

  const resetOfficial = () => {
    setMode('official')
    setDiagnosis('44054006')
    setDrug('metformin')
    setThreshold('5.7')
    setAge('18')
    setResult(null)
  }

  const exportEvidence = () => {
    if (!result) return
    const payload = {
      research: result,
      publication: dataset?.dataset_version === result.dataset_version ? dataset : null,
      synthetic_tests: lab,
    }
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = 'clinicavault-aggregate-evidence.json'
    a.click()
    URL.revokeObjectURL(url)
  }

  const current = NAV_ITEMS.find(n => n.id === page)!
  const totalIn = totalSourceRows(dataset)

  return (
    <div className="app-container">
      <header className="site-header">
        <div className="site-header-inner">
          <div className="header-left">
            <a
              href="#overview"
              className="brand-lockup"
              onClick={e => {
                e.preventDefault()
                navigate('overview')
              }}
            >
              <BrandMark />
              <span className="brand-wordmark">
                <strong>Clinica</strong><span>Vault</span>
              </span>
            </a>

            <nav className="top-tabs" aria-label="Primary navigation">
              {NAV_ITEMS.map(item => {
                const Icon = item.icon
                return (
                  <button
                    type="button"
                    key={item.id}
                    className="top-tab"
                    aria-current={page === item.id ? 'page' : undefined}
                    onClick={() => navigate(item.id)}
                  >
                    <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
                    <span>{item.label}</span>
                  </button>
                )
              })}
            </nav>
          </div>

          <div className="header-right">
            <button
              type="button"
              className="header-search-btn"
              onClick={() => setPaletteOpen(true)}
              aria-label="Open command palette"
              title="Quick jump (Ctrl+K)"
            >
              <Search size={14} aria-hidden="true" />
              <span className="header-kbd">⌘K</span>
            </button>

            <span
              className={`header-status ${status?.running ? 'is-busy' : dataset ? '' : 'is-idle'}`}
              aria-live="polite"
              title={dataset ? `Rules ${dataset.rule_version}` : 'No dataset published'}
            >
              <span className="status-dot" aria-hidden="true" />
              <span>
                {status?.running
                  ? 'Importing…'
                  : dataset
                    ? `${dataset.dataset_version.slice(0, 8)} · ${totalIn !== null ? fmtShort(totalIn) : 'live'}`
                    : 'No dataset'}
              </span>
            </span>

            <a className="header-text-link" href="/api/docs" target="_blank" rel="noreferrer">
              API Docs
            </a>

            <Button size="sm" disabled={!dataset || busy || status?.running} onClick={runOfficialCohort}>
              <Play size={12} /> Run cohort
            </Button>
          </div>
        </div>
      </header>

      <main className="main-content" id="main">
        {error && (
          <div className="notice" role="alert">
            <TriangleAlert size={16} />
            <span>{error}</span>
            <div className="notice-actions">
              <Button variant="outline" size="sm" onClick={load}>
                Retry
              </Button>
            </div>
          </div>
        )}

        {status?.error && (
          <div className="notice" role="alert">
            <TriangleAlert size={16} />
            <span>
              {status.error}
              {status.active_dataset_version
                ? ` Active version preserved: ${status.active_dataset_version}.`
                : ''}
            </span>
            <div className="notice-actions">
              <Button variant="outline" size="sm" onClick={() => navigate('autopilot')}>
                Review import
              </Button>
            </div>
          </div>
        )}

        {!status && !error && (
          <div className="empty-block" role="status">
            <RefreshCw size={18} className="spin" style={{ margin: '0 auto' }} />
            <p>Connecting to local clinical service…</p>
          </div>
        )}

        {page !== 'overview' && (
          <header className="inner-header">
            <div>
              <h1 className="page-title" ref={headingRef} tabIndex={-1}>
                {current.title}
              </h1>
              <p className="page-sub">{current.subtitle}</p>
            </div>
            {dataset && (
              <span className="badge badge-ok">
                {dataset.reference_matches ? 'Independent match verified' : 'Dataset published'}
              </span>
            )}
          </header>
        )}

        {page === 'overview' && (
          <OverviewPage
            dataset={dataset}
            status={status}
            result={result}
            onNavigate={navigate}
            onQuickRun={runOfficialCohort}
            titleRef={headingRef}
          />
        )}

        {page === 'autopilot' && (
          <AutopilotPage
            dataset={dataset}
            status={status}
            schemas={schemas}
            folder={folder}
            dryRun={dryRun}
            shiftDates={shiftDates}
            busy={busy}
            onFolderChange={setFolder}
            onDryRunChange={setDryRun}
            onShiftDatesChange={setShiftDates}
            onImport={startImport}
            onNavigate={navigate}
          />
        )}

        {page === 'research' && (
          <ResearchPage
            dataset={dataset}
            status={status}
            result={result}
            busy={busy}
            mode={mode}
            diagnosis={diagnosis}
            drug={drug}
            threshold={threshold}
            age={age}
            history={history}
            onModeChange={m => {
              setMode(m)
              setResult(null)
            }}
            onDiagnosisChange={v => {
              setDiagnosis(v)
              setResult(null)
            }}
            onDrugChange={v => {
              setDrug(v)
              setResult(null)
            }}
            onThresholdChange={v => {
              setThreshold(v)
              setResult(null)
            }}
            onAgeChange={v => {
              setAge(v)
              setResult(null)
            }}
            onReset={resetOfficial}
            onRun={() => runQuery()}
            onExport={exportEvidence}
            onNavigate={navigate}
          />
        )}

        {page === 'privacy' && (
          <PrivacyLabPage
            dataset={dataset}
            lab={lab}
            labBusy={labBusy}
            onRunTests={runTests}
            onNavigate={navigate}
          />
        )}

        {page === 'evidence' && (
          <EvidencePage
            dataset={dataset}
            result={result}
            lab={lab}
            manualMinutes={manualMinutes}
            onManualMinutesChange={setManualMinutes}
            onExport={exportEvidence}
            onNavigate={navigate}
          />
        )}
      </main>

      <footer className="workspace-footer">
        <span>ClinicaVault · Local prototype · Synthetic data (MITRE Coherent, CC BY 4.0)</span>
        <span>127.0.0.1 only · No authentication or regulatory certification</span>
      </footer>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        onNavigate={navigate}
        onRunCohort={runOfficialCohort}
        onRunTests={() => {
          navigate('privacy')
          runTests()
        }}
        onExport={exportEvidence}
        canExport={Boolean(result)}
        hasDataset={Boolean(dataset)}
      />
    </div>
  )
}

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
