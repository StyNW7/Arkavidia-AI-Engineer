const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso)
  if (!m) return iso
  return `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}`
}

export function fmtScore(v: number, method: string): string {
  return method === 'Frekuensi' ? v.toFixed(0) : v.toFixed(4)
}

export function fmtSigned(v: number, digits = 2): string {
  const s = Math.abs(v).toFixed(digits)
  return v >= 0 ? `+${s}` : `−${s}`
}

export function pct(v: number, digits = 0): string {
  return `${(v * 100).toFixed(digits)}%`
}

export function shortDoc(title: string): string {
  return title
    .replace('Audience & Invitation Strategy Guideline', 'Invitation Strategy')
    .replace('Audience Targeting Guideline', 'Targeting Guideline')
    .replace(/^ToR AI Connect Bandung: From Idea to Income.*/, 'ToR Bandung Q1 2026')
    .replace(/^ToR AI Connect Bandung: How AI Fits You.*/, 'ToR How AI Fits You Q3 2026')
    .replace(/^ToR Digital Talks: Empowering.*/, 'ToR Digital Talks Q4 2025')
}

export function cx(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(' ')
}

/** Label penyusun penjelasan, mis. "Groq · gpt-oss-120b" atau "Claude claude-opus-5-5". */
export const llmLabel = (gen: { model: string | null; provider?: string | null }) =>
  gen.provider === 'groq' ? `Groq · ${(gen.model ?? '').replace(/^.*\//, '')}` : `Claude ${gen.model ?? ''}`
