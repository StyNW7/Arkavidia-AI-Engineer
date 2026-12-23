// Tipe hasil pipeline. Skema dasar dibuat otomatis oleh notebook M2 (audiencefit-types.ts, disalin oleh
// scripts/sync-data.mjs); berkas ini hanya menambahkan tipe untuk demo_bundle.json dan korpus.
import type { RecommendResult as BaseResult, RetrievalRow as BaseRow, Source, Status } from './audiencefit-types'

export type {
  CandidateReason,
  Explanation,
  Factor,
  GuardrailIssue,
  HistoryEvent,
  RankingRow,
  RecommendRequest,
  Source,
  Status,
  TargetField,
} from './audiencefit-types'

/** `dense` kosong bila teks bebas dicari dengan BM25 saja (layanan hosted tanpa model embedding). */
export type RetrievalRow = Omit<BaseRow, 'dense'> & { dense: number | null }

export type RecommendResult = Omit<BaseResult, 'retrieval' | 'generation'> & {
  retrieval: Record<string, Omit<BaseResult['retrieval'][string], 'rows'> & { rows: RetrievalRow[] }>
  generation: BaseResult['generation'] & { provider?: string | null }
}

export interface ScoringSummary {
  event_date: string
  cutoff: string
  fit_until: string
  trained_model: string
  operational_model: string
  top_k: number
  location: string | null
  location_policy: 'flag' | 'filter' | 'ignore'
  n_candidates: number
  provisional: boolean
  primary_method: string
  n_shown: number
  n_domicile_match: number | null
  n_domicile_match_in_top: number | null
  overlap_with_operational: number
  n_limited_history_in_top: number
}

export interface ContractRow {
  field: string
  type: string
  values: string
  model_use: string
  missing: string
}

export interface StatusRow {
  status: Status
  meaning: string
  system_response: string
}

export interface DocumentRow {
  doc_id: string
  file: string
  doc_type: string
  group: string
  role: string
  pages: number
  text_pages: number
  chars: number
  status: string
  title: string
}

export interface TaxonomyChild {
  code: string
  name: string
  parent_code: string
  parent: string
  scope: string
}

export interface EventTopic {
  event: string
  primary: string
  secondary: string[]
}

export interface AblationRow {
  system: string
  hit3: number
  mrr: number
  prec3: number
  support3: number
}

export interface ReplayRow {
  event: string
  format_benar: string
  format_peta: string
  format_cocok: boolean
  topik_benar: string
  topik_peta: string
  topik_cocok: boolean
  judul_kerja: string
  tanggal_cocok: boolean
  hits_m1_terstruktur: number
  hits_dari_deskripsi: number
  hits_deskripsi_berjudul: number
  hits_frekuensi: number
  pendaftar_dalam_cakupan: number
}

export interface Scenario {
  id: string
  name: string
  check: string
  result: RecommendResult
}

export interface DemoBundle {
  meta: {
    version: string
    created_utc: string
    index_version: string
    embed_model: string
    model: string
    bundle_sha256: string
    reference_date: string
    synthetic_data: boolean
    generation_mode: 'llm' | 'template'
  }
  contract: ContractRow[]
  statuses: StatusRow[]
  documents: DocumentRow[]
  taxonomy: { children: TaxonomyChild[]; event_topics: EventTopic[] }
  retrieval_ablation: AblationRow[]
  scenarios: Scenario[]
  replay_evaluation: ReplayRow[]
}

export interface Chunk {
  chunk_id: string
  doc_id: string
  file: string
  doc_type: string
  doc_title: string
  section: string
  page_start: number
  page_end: number
  part: number
  text: string
  chars: number
  pii_redacted: number
}

export interface Health {
  status: string
  index_version: string
  embed_model: string
  model: string
  bundle_sha256: string
  llm_available: boolean
  /** Hanya dikirim layanan hosted (Milestone-2/api). */
  llm_provider?: string
  llm_model?: string | null
  llm_key_name?: string
}

export type ApiState =
  | { kind: 'connecting' }
  | { kind: 'live'; health: Health }
  | { kind: 'offline'; reason: string }

/** Satu hasil yang sedang ditampilkan, beserta asalnya. */
export interface ShownResult {
  result: RecommendResult
  origin: 'live' | 'scenario'
  scenarioId?: string
}

export const SOURCES: Source[] = ['eksplisit', 'pemetaan_dokumen', 'asumsi', 'tidak_diketahui']
