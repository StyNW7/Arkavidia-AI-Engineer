import type { Source, Status } from './types'

export type StageId = 'desc' | 'retr' | 'map' | 'model' | 'rank' | 'expl'

/** Warna jalur per tahap. Ranking dan input model berbagi jalur model M1. */
export const STAGES: Record<StageId, { name: string; color: string; ink: string; tint: string; changesModel: boolean }> = {
  desc: { name: 'Deskripsi', color: 'var(--color-st-desc)', ink: 'var(--color-ink-2)', tint: 'var(--color-rail)', changesModel: false },
  retr: { name: 'Retrieval', color: 'var(--color-st-retr)', ink: 'var(--color-st-retr-ink)', tint: 'var(--color-st-retr-tint)', changesModel: false },
  map: { name: 'Pemetaan', color: 'var(--color-st-map)', ink: 'var(--color-st-map-ink)', tint: 'var(--color-st-map-tint)', changesModel: true },
  model: { name: 'Input model', color: 'var(--color-st-model)', ink: 'var(--color-st-model-ink)', tint: 'var(--color-st-model-tint)', changesModel: true },
  rank: { name: 'Ranking M1', color: 'var(--color-st-model)', ink: 'var(--color-st-model-ink)', tint: 'var(--color-st-model-tint)', changesModel: true },
  expl: { name: 'Penjelasan', color: 'var(--color-st-expl)', ink: 'var(--color-st-expl-ink)', tint: 'var(--color-st-expl-tint)', changesModel: false },
}

export const STATUS_META: Record<Status, { label: string; short: string; color: string; tint: string; detail: string }> = {
  ready: {
    label: 'Siap',
    short: 'siap',
    color: 'var(--color-ok)',
    tint: 'var(--color-ok-tint)',
    detail: 'Format, tanggal, dan judul tersedia tanpa asumsi. Ranking memakai model terlatih XGBoost M1.',
  },
  ready_with_assumptions: {
    label: 'Siap dengan asumsi',
    short: 'asumsi',
    color: 'var(--color-warn)',
    tint: 'var(--color-warn-tint)',
    detail: 'Nilai kritis tersedia, sebagian dari asumsi berbasis dokumen. Periksa asumsi dan pertanyaan konfirmasi.',
  },
  needs_clarification: {
    label: 'Perlu klarifikasi',
    short: 'klarifikasi',
    color: 'var(--color-stop)',
    tint: 'var(--color-stop-tint)',
    detail: 'Format belum dapat ditentukan. Ranking di bawah bersifat SEMENTARA (aturan Frekuensi M1, tidak membaca format/judul).',
  },
}

export const SOURCE_META: Record<Source, { label: string; detail: string }> = {
  eksplisit: { label: 'Eksplisit', detail: 'Ditulis langsung oleh penyelenggara.' },
  pemetaan_dokumen: { label: 'Pemetaan dokumen', detail: 'Istilah diterjemahkan dengan rujukan korpus.' },
  asumsi: { label: 'Asumsi', detail: 'Disimpulkan dari dokumen atau aturan bawaan; perlu konfirmasi.' },
  tidak_diketahui: { label: 'Tidak diketahui', detail: 'Belum dapat ditentukan; sistem meminta klarifikasi.' },
}

export const FIELD_LABELS: Record<string, string> = {
  audience_segment: 'Segmen audience',
  event_format: 'Format',
  topic: 'Topik',
  event_title: 'Judul kerja',
  event_date: 'Tanggal acara',
  top_k: 'Kuota tampil',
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
  if (facet.startsWith('limitation')) return { name: 'Batasan data', hint: 'Rujukan tentang atribut yang tidak tercatat' }
  const map: Record<string, { name: string; hint: string }> = {
    audience: { name: 'Segmen audience', hint: 'Definisi segmen pada Targeting / Strategy' },
    format: { name: 'Format program', hint: 'Definisi format pada Program Types / ToR' },
    topic: { name: 'Topik', hint: 'Kode topik pada Event Topic Taxonomy' },
    location: { name: 'Lokasi', hint: 'Aturan pemakaian lokasi pada FAQ / Strategy' },
    clarify_format: { name: 'Pilihan format', hint: 'Rujukan untuk pertanyaan klarifikasi format' },
    clarify_topic: { name: 'Pilihan topik', hint: 'Rujukan untuk pertanyaan klarifikasi topik' },
    unknown_terms: { name: 'Istilah tanpa rujukan', hint: 'Pencarian istilah yang tidak ada di kosakata korpus' },
  }
  return map[facet] ?? { name: facet, hint: '' }
}

export const RELATION_LABELS: Record<string, string> = {
  same_child: 'topik sama',
  same_parent: 'parent sama',
  different_parent: 'topik lain',
  unknown: 'topik tak diketahui',
}

export const POLICY_LABELS: Record<string, { name: string; detail: string }> = {
  flag: { name: 'Tandai', detail: 'Urutan model tetap; kandidat berdomisili sama diberi penanda.' },
  filter: { name: 'Saring', detail: 'Hanya kandidat berdomisili di lokasi target yang ditampilkan.' },
  ignore: { name: 'Abaikan', detail: 'Lokasi tidak dipakai sama sekali.' },
}

export const EXAMPLES = [
  'Workshop hands-on AI coding di Bandung pada 6 Maret 2027 untuk developer dan mahasiswa teknik, kuota 25 undangan.',
  'AI Clinic untuk pemilik UMKM yang ingin memakai AI untuk pemasaran, 12 Mei 2027.',
  'Webinar etika AI untuk mahasiswa dan profesional muda, April 2027.',
]
