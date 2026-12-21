import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, HelpCircle } from 'lucide-react'
import type { RetrievalRow, Source, Status } from '../lib/types'
import { useOpenChunk } from '../lib/chunkContext'
import { SOURCE_META, STAGES, STATUS_META, type StageId } from '../lib/meta'
import { cx } from '../lib/format'

/* ---------- Glyph asal nilai: bahasa simbol halte ---------- */
export function ProvenanceGlyph({ source, size = 16 }: { source: Source; size?: number }) {
  const r = size / 2 - 2
  const c = size / 2
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden className="shrink-0">
      {source === 'eksplisit' && <circle cx={c} cy={c} r={r} fill="var(--color-ink)" />}
      {source === 'pemetaan_dokumen' && (
        <>
          <circle cx={c} cy={c} r={r} fill="#fff" stroke="var(--color-st-retr)" strokeWidth={3} />
          <circle cx={c} cy={c} r={r / 2.6} fill="var(--color-st-retr)" />
        </>
      )}
      {source === 'asumsi' && (
        <circle cx={c} cy={c} r={r} fill="#fff" stroke="var(--color-st-map)" strokeWidth={2.6} strokeDasharray="3.2 2.2" />
      )}
      {source === 'tidak_diketahui' && (
        <circle cx={c} cy={c} r={r} fill="none" stroke="var(--color-ink-4)" strokeWidth={1.6} strokeDasharray="1.4 2.2" />
      )}
    </svg>
  )
}

export function SourceTag({ source }: { source: Source }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[0.8rem] font-semibold text-ink-2" title={SOURCE_META[source].detail}>
      <ProvenanceGlyph source={source} size={14} />
      {SOURCE_META[source].label}
    </span>
  )
}

export function ProvenanceLegend({ className }: { className?: string }) {
  return (
    <div className={cx('flex flex-wrap items-center gap-x-4 gap-y-1.5', className)}>
      {(Object.keys(SOURCE_META) as Source[]).map((s) => (
        <SourceTag key={s} source={s} />
      ))}
    </div>
  )
}

/* ---------- Status ---------- */
export function StatusBadge({ status, large }: { status: Status; large?: boolean }) {
  const m = STATUS_META[status]
  const Icon = status === 'ready' ? CheckCircle2 : status === 'ready_with_assumptions' ? AlertTriangle : HelpCircle
  return (
    <span
      className={cx('inline-flex items-center gap-1.5 rounded-md font-bold', large ? 'px-2.5 py-1 text-sm' : 'px-2 py-0.5 text-xs')}
      style={{ color: m.color, background: m.tint }}
    >
      <Icon size={large ? 16 : 13} strokeWidth={2.4} aria-hidden />
      {m.label}
    </span>
  )
}

/* ---------- Bagian berjalur: rel vertikal menyambung cincin stasiun ke bagian berikutnya ---------- */
export function StageSection({ id, stage, last, children }: { id: StageId; stage: StageId; last?: boolean; children: ReactNode }) {
  return (
    <section id={`sec-${id}`} className="relative scroll-mt-[250px] pl-10 sm:pl-12">
      {!last && (
        <span
          aria-hidden
          className="absolute top-[30px] bottom-[-38px] left-[12px] w-[6px] rounded-full"
          style={{ background: STAGES[stage].color }}
        />
      )}
      {children}
    </section>
  )
}

export function SectionHead({
  stage,
  title,
  aside,
  children,
}: {
  stage: StageId
  title: string
  aside?: ReactNode
  children?: ReactNode
}) {
  const s = STAGES[stage]
  return (
    <header className="mb-4">
      <span className="absolute top-0 left-0 block h-[30px] w-[30px] rounded-full border-[7px] bg-white" style={{ borderColor: s.color }} aria-hidden />
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 className="text-[1.25rem] leading-tight font-extrabold tracking-[-0.015em] sm:text-[1.45rem]">{title}</h2>
        <span
          className="rounded px-1.5 py-0.5 text-[0.7rem] font-bold uppercase tracking-wider"
          style={{ color: s.changesModel ? 'var(--color-st-model-ink)' : 'var(--color-ink-3)', background: s.changesModel ? 'var(--color-st-model-tint)' : 'var(--color-rail)' }}
          title={s.changesModel ? 'Tahap ini menentukan nilai yang masuk ke model M1.' : 'Tahap ini tidak pernah mengubah skor atau urutan.'}
        >
          {s.changesModel ? 'Mengubah input model' : 'Hanya penjelasan'}
        </span>
        {aside && <div className="ml-auto">{aside}</div>}
      </div>
      {children && <p className="mt-1.5 max-w-[72ch] text-[0.94rem] leading-relaxed text-ink-3">{children}</p>}
    </header>
  )
}

export function ChunkChip({ id, row, facet, tone = 'retr' }: { id: string; row?: RetrievalRow; facet?: string; tone?: 'retr' | 'muted' }) {
  const open = useOpenChunk()
  return (
    <button
      type="button"
      onClick={() => open({ id, row, facet })}
      className={cx(
        'chip-id inline-flex shrink-0 items-center rounded-md border px-1.5 py-[3px] leading-none whitespace-nowrap transition-colors',
        tone === 'retr'
          ? 'border-[#9fd8cd] bg-st-retr-tint text-st-retr-ink hover:border-st-retr hover:bg-[#d2eee8]'
          : 'border-line-1 bg-ground text-ink-3 hover:border-line-2 hover:text-ink',
      )}
      title={`Buka chunk ${id}`}
    >
      {id}
    </button>
  )
}

export function Meter({ value, max = 1, color, className }: { value: number; max?: number; color: string; className?: string }) {
  const w = Math.max(0, Math.min(1, max ? value / max : 0))
  return (
    <span className={cx('block h-2 w-full overflow-hidden rounded-full bg-rail', className)} aria-hidden>
      <span className="block h-full rounded-full" style={{ width: `${w * 100}%`, background: color }} />
    </span>
  )
}

export function KV({ k, v, mono }: { k: string; v: ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-t border-line-1 py-2 first:border-t-0">
      <dt className="text-[0.86rem] text-ink-3">{k}</dt>
      <dd className={cx('text-right text-[0.9rem] font-semibold', mono && 'font-mono tnum')}>{v}</dd>
    </div>
  )
}
