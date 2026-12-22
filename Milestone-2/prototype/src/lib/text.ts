import type { RankingRow, RecommendResult, ScoringSummary, TargetField } from './types'
import { FORMAT_LABELS } from './meta'
import { fmtDate } from './format'

/** Menerjemahkan catatan pipeline (gaya log notebook) ke kalimat antarmuka. Fakta dan angkanya tetap dari hasil. */

export const scoringOf = (r: RecommendResult) => r.scoring as unknown as ScoringSummary

export const formatName = (key: string | null | undefined) => (key ? (FORMAT_LABELS[key] ?? key) : 'Belum ditentukan')

export function fieldValue(key: string, f: TargetField): string {
  if (f.label === '-') return 'Belum disebut'
  if (f.label === 'tidak didukung') return 'Belum dikenal model'
  return key === 'event_date' ? fmtDate(f.label) : f.label
}

export function assumptionText(a: string, r: RecommendResult): string {
  if (a.startsWith('Tanggal acara')) return `Tanggal acara memakai ${fmtDate(r.target.fields.event_date?.label)}.`
  if (a.startsWith('Judul tidak diketahui')) return `Judul acara memakai “${r.target.fields.event_title?.label}”.`
  return a
}

/** "menyebut ['workshop', 'ai connect'] dan ..." → "Menyebut workshop, ai connect dan ..." */
export function supportText(reason: string): string {
  const s = reason.replace(/\[([^\]]*)\]/g, (_, inner: string) => inner.replace(/['"]/g, ''))
  return s.charAt(0).toUpperCase() + s.slice(1)
}

export const attributeName = (a: string) => a.split(' (')[0]

/** Alasan dari LLM dipakai apa adanya; selain itu disusun dari data baris ranking. */
export function candidateReason(r: RecommendResult, x: RankingRow): string {
  const given = r.explanation.candidates.find((c) => c.candidate_id === x.pid)
  if (given?.source.startsWith('llm')) return given.reason
  const out: string[] = []
  const format = r.model_input.event_format
  const same: string[] = []
  if (format && x.same_format_count) same.push(`${x.same_format_count} berformat ${formatName(format)}`)
  if (x.topic_same_child > 0) same.push(`${x.topic_same_child} bertopik sama`)
  out.push(`Terdaftar pada ${x.prior_count} event terdahulu${same.length ? `, termasuk ${same.join(' dan ')}` : ''}. Registrasi terakhir ${x.recency_days} hari sebelum batas H-40.`)
  const up = x.factors.filter((f) => f.contribution > 0).sort((a, b) => b.contribution - a.contribution)[0]
  if (up && !scoringOf(r).provisional) out.push(`Skor terutama dinaikkan oleh faktor ${up.label.toLowerCase()}.`)
  return out.join(' ')
}
