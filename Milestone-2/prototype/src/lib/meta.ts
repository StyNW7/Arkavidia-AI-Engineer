import type { Source, Status } from './types'

export type StageId = 'desc' | 'retr' | 'map' | 'model' | 'rank' | 'expl'

/** Warna jalur per tahap. Ranking dan input model berbagi jalur model M1. */
export const STAGES: Record<StageId, { name: string; color: string; ink: string; tint: string }> = {
  desc: { name: 'Deskripsi', color: 'var(--color-st-desc)', ink: 'var(--color-ink-2)', tint: 'var(--color-rail)' },
  retr: { name: 'Retrieval', color: 'var(--color-st-retr)', ink: 'var(--color-st-retr-ink)', tint: 'var(--color-st-retr-tint)' },
  map: { name: 'Pemetaan', color: 'var(--color-st-map)', ink: 'var(--color-st-map-ink)', tint: 'var(--color-st-map-tint)' },
  model: { name: 'Input model', color: 'var(--color-st-model)', ink: 'var(--color-st-model-ink)', tint: 'var(--color-st-model-tint)' },
  rank: { name: 'Ranking', color: 'var(--color-st-model)', ink: 'var(--color-st-model-ink)', tint: 'var(--color-st-model-tint)' },
  expl: { name: 'Penjelasan', color: 'var(--color-st-expl)', ink: 'var(--color-st-expl-ink)', tint: 'var(--color-st-expl-tint)' },
}

export const STATUS_META: Record<Status, { label: string; short: string; color: string; tint: string; detail: string }> = {
  ready: {
    label: 'Siap',
    short: 'siap',
    color: 'var(--color-ok)',
    tint: 'var(--color-ok-tint)',
    detail: 'Semua kebutuhan model terbaca dari deskripsi Anda.',
  },
  ready_with_assumptions: {
    label: 'Siap dengan asumsi',
    short: 'asumsi',
    color: 'var(--color-warn)',
    tint: 'var(--color-warn-tint)',
    detail: 'Sebagian nilai diisi otomatis. Ubah deskripsi bila ingin menggantinya.',
  },
  needs_clarification: {
    label: 'Perlu klarifikasi',
    short: 'klarifikasi',
    color: 'var(--color-stop)',
    tint: 'var(--color-stop-tint)',
    detail: 'Pilih format acara untuk menjalankan model. Urutan sementara memakai jumlah event terdahulu.',
  },
}

export const SOURCE_META: Record<Source, { label: string; detail: string }> = {
  eksplisit: { label: 'Eksplisit', detail: 'Ditulis langsung oleh penyelenggara.' },
  pemetaan_dokumen: { label: 'Pemetaan dokumen', detail: 'Istilah diterjemahkan dengan rujukan korpus.' },
  asumsi: { label: 'Asumsi', detail: 'Diisi otomatis dari dokumen atau nilai bawaan.' },
  tidak_diketahui: { label: 'Belum disebut', detail: 'Belum disebut dalam deskripsi.' },
}

export const FIELD_LABELS: Record<string, string> = {
  audience_segment: 'Segmen audience',
  event_format: 'Format',
  topic: 'Topik',
  event_title: 'Judul',
  event_date: 'Tanggal acara',
  top_k: 'Kuota',
  location: 'Lokasi',
  delivery_mode: 'Mode',
  unsupported_constraints: 'Atribut tak tercatat',
}

export const FIELD_ORDER = [
  'event_format',
  'event_title',
  'event_date',
  'topic',
  'audience_segment',
  'location',
  'delivery_mode',
  'top_k',
  'unsupported_constraints',
]

export const FORMAT_LABELS: Record<string, string> = {
  workshop: 'Workshop',
  webinar: 'Webinar / Digital Talks',
  clinic: 'AI Clinic',
  panel: 'Panel / Talkshow',
  learning: 'Learning Session',
}

export function facetLabel(facet: string): { name: string; hint: string } {
  if (facet.startsWith('limitation')) return { name: 'Cakupan data', hint: 'Rujukan tentang cakupan data peserta' }
  const map: Record<string, { name: string; hint: string }> = {
    audience: { name: 'Segmen audience', hint: 'Definisi segmen pada Targeting / Strategy' },
    format: { name: 'Format program', hint: 'Definisi format pada Program Types / ToR' },
    topic: { name: 'Topik', hint: 'Kode topik pada Event Topic Taxonomy' },
    location: { name: 'Lokasi', hint: 'Aturan pemakaian lokasi pada FAQ / Strategy' },
    clarify_format: { name: 'Pilihan format', hint: 'Rujukan untuk pertanyaan klarifikasi format' },
    clarify_topic: { name: 'Pilihan topik', hint: 'Rujukan untuk pertanyaan klarifikasi topik' },
    unknown_terms: { name: 'Istilah di luar korpus', hint: 'Pencarian istilah yang tidak ada di kosakata korpus' },
  }
  return map[facet] ?? { name: facet, hint: '' }
}

export const RELATION_LABELS: Record<string, string> = {
  same_child: 'topik sama',
  same_parent: 'topik serumpun',
  different_parent: 'topik lain',
  unknown: '',
}

export const POLICY_LABELS: Record<string, { name: string; detail: string }> = {
  flag: { name: 'Tandai', detail: 'Urutan model tetap; kandidat berdomisili sama diberi penanda.' },
  filter: { name: 'Saring', detail: 'Hanya kandidat berdomisili di lokasi target yang ditampilkan.' },
  ignore: { name: 'Abaikan', detail: 'Lokasi tidak dipakai sama sekali.' },
}

export const EXAMPLES = [
  { label: 'Workshop', text: 'Workshop hands-on AI coding di Bandung pada 6 Maret 2027 untuk developer dan mahasiswa teknik, kuota 25 undangan.' },
  { label: 'AI Clinic', text: 'AI Clinic untuk pemilik UMKM yang ingin memanfaatkan AI untuk bisnis, 12 Mei 2027.' },
  { label: 'Webinar', text: 'Webinar etika AI untuk mahasiswa dan profesional muda, April 2027.' },
]

/** Karakteristik event yang dikenali sistem, untuk halaman Korpus. */
export const INPUT_FIELDS: { key: string; values: string; model: boolean; fallback: string }[] = [
  { key: 'event_format', values: 'Workshop, Webinar, AI Clinic, Panel, Learning Session', model: true, fallback: 'Disimpulkan dari dokumen atau ditanyakan' },
  { key: 'event_title', values: 'Teks bebas', model: true, fallback: 'Nama topik' },
  { key: 'event_date', values: 'Tanggal setelah 16 April 2026', model: true, fallback: '60 hari dari tanggal acuan' },
  { key: 'topic', values: '35 topik pada Event Topic Taxonomy', model: false, fallback: 'Disimpulkan dari dokumen atau ditanyakan' },
  { key: 'audience_segment', values: 'Student, Creator, Developer / Technical, Business Owner, Professional', model: false, fallback: 'Dikosongkan' },
  { key: 'location', values: 'Nama kota', model: false, fallback: 'Semua kota' },
  { key: 'delivery_mode', values: 'Online, offline', model: false, fallback: 'Dikosongkan' },
  { key: 'top_k', values: '1–100 kandidat', model: false, fallback: '20 kandidat' },
]

const SCENARIO_NAMES: Record<string, string> = {
  DEMO: 'Workshop AI coding di Bandung',
  S1: 'Workshop untuk audience teknis',
  S2: 'Kegiatan untuk pelaku usaha',
  S3: 'Deskripsi masih luas',
  S4: 'Topik di luar korpus',
  S5: 'Seminar online untuk kreator',
  S6: 'Hackathon untuk mahasiswa',
}
export const scenarioName = (s: { id: string; name: string }) => SCENARIO_NAMES[s.id] ?? s.name
