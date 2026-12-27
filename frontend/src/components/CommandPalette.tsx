import { useEffect, useRef, useState } from 'react'
import {
  FileCheck2,
  FlaskConical,
  Layers,
  LayoutGrid,
  Play,
  Search,
  ShieldCheck,
  TestTube2,
  X,
} from 'lucide-react'
import { type PageId } from '../types'

type Props = {
  open: boolean
  onClose: () => void
  onNavigate: (page: PageId) => void
  onRunCohort: () => void
  onRunTests: () => void
  onExport: () => void
  canExport: boolean
  hasDataset: boolean
}

export function CommandPalette({
  open,
  onClose,
  onNavigate,
  onRunCohort,
  onRunTests,
  onExport,
  canExport,
  hasDataset,
}: Props) {
  const ref = useRef<HTMLDialogElement | null>(null)
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [query, setQuery] = useState('')

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) {
      setQuery('')
      dialog.showModal()
      requestAnimationFrame(() => inputRef.current?.focus())
    } else if (!open && dialog.open) {
      dialog.close()
    }
  }, [open])

  const actions = [
    { id: 'overview', label: 'Go to Overview', hint: 'Page', icon: LayoutGrid, run: () => onNavigate('overview') },
    { id: 'autopilot', label: 'Go to Data Autopilot', hint: 'Page', icon: Layers, run: () => onNavigate('autopilot') },
    { id: 'research', label: 'Go to Research Studio', hint: 'Page', icon: FlaskConical, run: () => onNavigate('research') },
    { id: 'privacy', label: 'Go to Privacy & Testing Lab', hint: 'Page', icon: ShieldCheck, run: () => onNavigate('privacy') },
    { id: 'evidence', label: 'Go to Evidence & Impact', hint: 'Page', icon: FileCheck2, run: () => onNavigate('evidence') },
    ...(hasDataset
      ? [{ id: 'run', label: 'Run official cohort query', hint: 'Action', icon: Play, run: onRunCohort }]
      : []),
    { id: 'tests', label: 'Run 20 synthetic privacy checks', hint: 'Action', icon: TestTube2, run: onRunTests },
    ...(canExport
      ? [{ id: 'export', label: 'Export evidence JSON dossier', hint: 'Export', icon: FileCheck2, run: onExport }]
      : []),
  ].filter(a => a.label.toLowerCase().includes(query.trim().toLowerCase()))

  return (
    <dialog
      ref={ref}
      className="cmd-dialog"
      aria-label="Quick command palette"
      onCancel={e => {
        e.preventDefault()
        onClose()
      }}
      onClick={e => {
        if (e.target === ref.current) onClose()
      }}
    >
      <div className="cmd-head">
        <Search size={16} aria-hidden="true" />
        <input
          ref={inputRef}
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="Jump to a view or run an action…"
          aria-label="Filter commands"
        />
        <button type="button" className="expand-btn" onClick={onClose} aria-label="Close palette">
          <X size={15} />
        </button>
      </div>
      <div className="cmd-list" role="menu">
        {actions.map(action => {
          const Icon = action.icon
          return (
            <button
              type="button"
              key={action.id}
              className="cmd-item"
              role="menuitem"
              onClick={() => {
                onClose()
                action.run()
              }}
            >
              <span className="cmd-item-left">
                <Icon size={15} aria-hidden="true" />
                {action.label}
              </span>
              <span className="cmd-item-hint">{action.hint}</span>
            </button>
          )
        })}
        {actions.length === 0 && (
          <div style={{ padding: 20, textAlign: 'center', fontSize: 12.5, color: 'var(--ink-muted)' }}>
            No matching commands for “{query}”.
          </div>
        )}
      </div>
    </dialog>
  )
}
