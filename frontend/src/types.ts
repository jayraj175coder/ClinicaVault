export type Count = {
  count: number | null
  suppressed: boolean
  minimum: number
}

export type TableAccounting = Record<'input' | 'accepted' | 'rejected' | 'duplicates', Count> & {
  reasons: Record<string, Count>
}

export type Dataset = {
  dataset_version: string
  rule_version: string
  elapsed_seconds: number
  reference_matches: boolean
  mapping_count: number
  published: boolean
  date_shifted?: boolean
  dry_run?: boolean
  tables: Record<string, TableAccounting>
  stages: { name: string; elapsed_seconds: number }[]
}

export type Status = {
  running: boolean
  stage: string
  processed: number
  available: boolean
  error: string | null
  minimum_cohort: number
  rule_version: string
  dry_run_result?: Dataset | null
}

export type RuleRegistry = {
  rule_version: string
  units: { code: string; canonical_unit: string; allowed_units: string[]; override: boolean }[]
  medications: { code: string; generic: string; provenance: string }[]
  conditions: string[]
  counts: { observations: number; medications: number; conditions: number }
  note: string
}

export type Result = {
  count: number | null
  suppressed: boolean
  minimum: number
  elapsed_ms: number
  dataset_version: string
  rule_version: string
  reference_matches: boolean | null
  definition: Record<string, unknown>
  sql: string
  parameters: unknown[]
  evidence: string
  software_version?: string
  privacy_policy?: Record<string, unknown>
  limitations?: string[]
}

export type LabCase = {
  name: string
  input: string
  expected: unknown
  observed: unknown
  passed: boolean
}

export type Lab = {
  cases: LabCase[]
  passed: number
  total: number
  differencing: Record<string, string>
}

export type SchemaTable = {
  name: string
  required: string[]
  relationship: string
}

export type QueryHistoryItem = {
  id: string
  mode: string
  label: string
  count: number | null
  suppressed: boolean
  elapsed_ms: number
  timestamp: string
}

export type PageId = 'overview' | 'autopilot' | 'research' | 'privacy' | 'evidence'

export const fmtCount = (n: Count | undefined) =>
  n?.count == null ? 'Withheld' : n.count.toLocaleString()

export const fmtShort = (n: number) =>
  n >= 1_000_000 ? `${(n / 1_000_000).toFixed(2)}M` : n >= 1_000 ? `${(n / 1_000).toFixed(n >= 10_000 ? 0 : 1)}k` : String(n)

export const totalSourceRows = (dataset: Dataset | null): number | null => {
  if (!dataset) return null
  const values = Object.values(dataset.tables)
  return values.every(t => t.input.count !== null)
    ? values.reduce((sum, t) => sum + (t.input.count ?? 0), 0)
    : null
}

export const totalFieldRows = (
  dataset: Dataset | null,
  field: 'accepted' | 'rejected' | 'duplicates',
): number | null => {
  if (!dataset) return null
  const values = Object.values(dataset.tables)
  return values.every(t => t[field].count !== null)
    ? values.reduce((sum, t) => sum + (t[field].count ?? 0), 0)
    : null
}

export const getTableOrder = ['patients', 'conditions', 'medications', 'observations'] as const

export const tableMeta: Record<string, { domain: string; code: string; desc: string }> = {
  patients: { domain: 'Demographics', code: 'HMAC', desc: 'Birth dates and keyed pseudonyms' },
  conditions: { domain: 'Diagnoses', code: 'SNOMED', desc: 'Coded conditions linked by subject' },
  medications: { domain: 'Prescriptions', code: 'RxNorm', desc: 'Explicit generic names and dates' },
  observations: { domain: 'Measurements', code: 'LOINC', desc: 'Canonical units and decimal values' },
}

export const modeLabels: Record<string, string> = {
  official: 'Official cohort',
  diagnosis: 'Diagnosis only',
  drug: 'Medication only',
  lab: 'HbA1c lab only',
}
