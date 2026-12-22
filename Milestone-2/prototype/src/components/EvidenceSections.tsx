import { useState } from 'react'
import { ArrowRight, Check, CheckCircle2, ChevronDown, Copy, MapPin, XCircle } from 'lucide-react'
import type { RecommendResult, Source } from '../lib/types'
import { FIELD_LABELS, FIELD_ORDER, FORMAT_LABELS, POLICY_LABELS, STATUS_META, facetLabel } from '../lib/meta'
import { cx, fmtDate, fmtScore, shortDoc } from '../lib/format'
import { assumptionText, attributeName, fieldValue, scoringOf, supportText } from '../lib/text'
import { ChunkChip, KV, SectionHead, SourceTag, StageSection, StatusBadge } from './primitives'

/* ====================== 1. Ringkasan ====================== */
export function DescriptionSection({
  r,
  canRefine,
  onRefine,
  onSelect,
}: {
  r: RecommendResult
  canRefine: boolean
  onRefine: (addition: string) => void
  onSelect: (pid: string) => void
}) {
  const m = STATUS_META[r.status]
  const sc = scoringOf(r)
  const askFormat = r.status === 'needs_clarification'
  const keys = ['event_format', 'topic', 'event_date', 'location', 'audience_segment'].filter((k) => k in r.target.fields)
  const maxScore = Math.max(...r.ranking.map((x) => x.score), 1e-9)
  // Pertanyaan format sudah diwakili tombol pilihan di bawah.
  const questions = r.target.clarifications.filter((q) => !(askFormat && q.startsWith('Format')))
  const notes: { title: string; items: string[] }[] = [
    { title: 'Diisi otomatis', items: r.target.assumptions.map((a) => assumptionText(a, r)) },
    { title: 'Perlu dilengkapi', items: questions },
    { title: 'Tidak tercatat di data', items: r.target.unsupported.map((u) => attributeName(u.attribute)) },
    { title: 'Di luar korpus', items: r.target.unknown_terms.length ? [r.target.unknown_terms.join(', ')] : [] },
  ].filter((n) => n.items.length)
  return (
    <StageSection id="desc" stage="desc">
      <SectionHead stage="desc" title="Ringkasan" />
      <div className="panel overflow-hidden">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 px-5 py-3" style={{ background: m.tint }}>
          <span className="-ml-2.5">
            <StatusBadge status={r.status} large />
          </span>
          <p className="min-w-0 flex-1 basis-[32ch] text-[0.92rem] leading-snug text-ink-2">{m.detail}</p>
        </div>

        {askFormat && (
          <div className="border-b border-line-1 px-5 py-4">
            <p className="text-[0.95rem] font-extrabold">Format acara</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {Object.entries(FORMAT_LABELS).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  disabled={!canRefine}
                  onClick={() => onRefine(`Format acara: ${key === 'clinic' ? 'AI Clinic' : key === 'learning' ? 'learning session' : key}.`)}
                  className="rounded-lg border border-line-2 bg-paper px-3 py-1.5 text-[0.88rem] font-semibold hover:border-ink hover:bg-ground disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="grid md:grid-cols-2">
          <div className="px-5 py-4 md:border-r md:border-line-1">
            <h3 className="text-[0.95rem] font-extrabold">Target event</h3>
            <dl className="mt-2.5 space-y-2">
              {keys.map((k) => {
                const f = r.target.fields[k]
                return (
                  <div key={k} className="grid grid-cols-[104px_minmax(0,1fr)] gap-2 text-[0.92rem]">
                    <dt className="text-ink-3">{FIELD_LABELS[k].replace(' audience', '').replace(' acara', '')}</dt>
                    <dd className={cx('min-w-0', f.source === 'tidak_diketahui' ? 'text-ink-4' : 'font-semibold')}>{fieldValue(k, f)}</dd>
                  </div>
                )
              })}
            </dl>
          </div>
          <div className="border-t border-line-1 px-5 py-4 md:border-t-0">
            <div className="flex items-baseline justify-between gap-3">
              <h3 className="text-[0.95rem] font-extrabold">5 kandidat teratas</h3>
              <a
                href="#sec-rank"
                onClick={(e) => {
                  e.preventDefault()
                  document.getElementById('sec-rank')?.scrollIntoView({ behavior: 'smooth' })
                }}
                className="inline-flex items-center gap-1 text-[0.84rem] font-bold whitespace-nowrap text-st-model-ink underline-offset-2 hover:underline"
              >
                Lihat {r.ranking.length} kandidat <ArrowRight size={14} aria-hidden />
              </a>
            </div>
            <ol className="mt-2 space-y-1">
              {r.ranking.slice(0, 5).map((x) => (
                <li key={x.pid}>
                  <button
                    type="button"
                    onClick={() => onSelect(x.pid)}
                    className="grid w-full grid-cols-[22px_58px_minmax(0,1fr)_56px] items-center gap-2 rounded-md px-1 py-1 text-left text-[0.88rem] hover:bg-st-model-tint"
                    title={`Lihat detail ${x.pid}`}
                  >
                    <span className="font-mono text-ink-3 tnum">{x.display_rank}</span>
                    <span className="font-mono font-semibold">{x.pid}</span>
                    <span className="block h-2 rounded-full bg-rail" aria-hidden>
                      <span className="block h-full rounded-full bg-st-model" style={{ width: `${(x.score / maxScore) * 100}%` }} />
                    </span>
                    <span className="text-right font-mono text-[0.8rem] tnum">{fmtScore(x.score, sc.primary_method)}</span>
                  </button>
                </li>
              ))}
            </ol>
          </div>
        </div>

        {notes.length > 0 && (
          <dl className="grid gap-x-8 gap-y-4 border-t border-line-1 px-5 py-4 md:grid-cols-2">
            {notes.map((n) => (
              <div key={n.title}>
                <dt className="text-[0.88rem] font-bold">{n.title}</dt>
                {n.items.map((a) => (
                  <dd key={a} className="mt-0.5 text-[0.9rem] leading-relaxed text-ink-2 first-letter:uppercase">
                    {a}
                  </dd>
                ))}
              </div>
            ))}
          </dl>
        )}
      </div>
    </StageSection>
  )
}

/* ====================== 2. Retrieval ====================== */
export function RetrievalSection({ r }: { r: RecommendResult }) {
  return (
    <StageSection id="retr" stage="retr">
      <SectionHead stage="retr" title="Rujukan dokumen" />
      <div className="panel divide-y divide-line-1 overflow-hidden">
        {Object.entries(r.retrieval).map(([facet, block]) => (
          <FacetBlock key={facet} facet={facet} block={block} />
        ))}
      </div>
    </StageSection>
  )
}

function FacetBlock({ facet, block }: { facet: string; block: RecommendResult['retrieval'][string] }) {
  const [open, setOpen] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const supported = block.rows.filter((x) => x.supported)
  const rest = block.rows.length - supported.length
  const visible = showAll ? block.rows : supported
  const raw = Array.isArray(block.value) ? block.value.join(', ') : block.value == null ? '' : String(block.value)
  const value = FORMAT_LABELS[raw] ?? attributeName(raw)
  return (
    <div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-3">
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 rounded-md text-left">
          <ChevronDown size={18} className={cx('shrink-0 text-ink-3 transition-transform', !open && '-rotate-90')} aria-hidden />
          <span className="text-[0.98rem] font-extrabold">{facetLabel(facet).name}</span>
          {value && <span className="text-[0.9rem] text-ink-3">{value}</span>}
        </button>
        <span className="flex flex-wrap gap-1 md:ml-auto">
          {supported.map((x) => (
            <ChunkChip key={x.chunk_id} id={x.chunk_id} row={x} facet={facet} />
          ))}
          {!supported.length && <span className="text-[0.86rem] text-ink-3">Tidak ada rujukan</span>}
        </span>
      </div>
      {open && (
        <div className="border-t border-line-1 bg-[#fafbf8]">
          <ul className="divide-y divide-line-1">
            {visible.map((row) => (
              <li key={row.chunk_id + row.rank} className="grid gap-x-5 gap-y-1 px-5 py-3 text-[0.88rem] md:grid-cols-[84px_minmax(0,1fr)_minmax(0,1fr)]">
                <span>
                  <ChunkChip id={row.chunk_id} row={row} facet={facet} tone={row.supported ? 'retr' : 'muted'} />
                </span>
                <span className="min-w-0">
                  <span className="font-semibold">{shortDoc(row.doc_title)}</span>
                  <span className="block text-[0.82rem] leading-snug text-ink-3">
                    {row.section} · {row.pages}
                  </span>
                </span>
                <span className="flex gap-1.5 leading-snug text-ink-2">
                  {row.supported ? (
                    <CheckCircle2 size={16} className="mt-px shrink-0 text-st-retr" aria-label="Relevan" />
                  ) : (
                    <XCircle size={16} className="mt-px shrink-0 text-ink-4" aria-label="Kurang relevan" />
                  )}
                  {supportText(row.support_reason)}
                </span>
              </li>
            ))}
          </ul>
          {rest > 0 && (
            <button
              type="button"
              onClick={() => setShowAll((v) => !v)}
              className={cx('w-full px-5 py-2.5 text-left text-[0.84rem] font-bold text-ink-2 hover:bg-rail', visible.length > 0 && 'border-t border-line-1')}
            >
              {showAll ? 'Sembunyikan hasil yang tidak dipakai' : `Lihat ${rest} hasil yang tidak dipakai`}
            </button>
          )}
        </div>
      )}
    </div>
  )
}

/* ====================== 3. Pemetaan ====================== */
export function MappingSection({ r }: { r: RecommendResult }) {
  const keys = FIELD_ORDER.filter((k) => {
    const f = r.target.fields[k]
    return f && k !== 'unsupported_constraints' && (f.model_feature || f.source !== 'tidak_diketahui')
  })
  return (
    <StageSection id="map" stage="map">
      <SectionHead stage="map" title="Karakteristik event" />
      <div className="panel overflow-x-auto">
        <table className="w-full min-w-[640px] text-[0.9rem]">
          <thead>
            <tr className="text-left text-[0.8rem] text-ink-3">
              <th className="py-2.5 pl-5 font-semibold">Karakteristik</th>
              <th className="py-2.5 font-semibold">Nilai</th>
              <th className="py-2.5 font-semibold">Asal</th>
              <th className="py-2.5 pr-5 font-semibold">Rujukan</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => {
              const f = r.target.fields[k]
              return (
                <tr key={k} className="border-t border-line-1 align-top">
                  <td className="py-3 pr-4 pl-5 whitespace-nowrap">
                    {FIELD_LABELS[k] ?? k}
                    {f.model_feature && <span className="ml-2 rounded bg-st-model-tint px-1.5 py-px text-[0.72rem] font-bold text-st-model-ink">Input model</span>}
                  </td>
                  <td className={cx('py-3 pr-4', f.source === 'tidak_diketahui' ? 'text-ink-4' : 'font-semibold')}>{fieldValue(k, f)}</td>
                  <td className="py-3 pr-4 whitespace-nowrap">
                    <SourceTag source={f.source as Source} />
                  </td>
                  <td className="py-3 pr-5">
                    <span className="flex flex-wrap gap-1">
                      {f.chunk_ids.map((id) => (
                        <ChunkChip key={id} id={id} />
                      ))}
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </StageSection>
  )
}

/* ====================== 4. Input model ====================== */
export function ModelInputSection({ r }: { r: RecommendResult }) {
  const sc = scoringOf(r)
  const [copied, setCopied] = useState(false)
  const json = JSON.stringify(r.model_input, null, 2)
  return (
    <StageSection id="model" stage="model">
      <SectionHead stage="model" title="Input model" />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[1.1fr_1fr]">
        <div className="relative overflow-hidden rounded-[14px] bg-[#0f1a2e]">
          <button
            type="button"
            onClick={() => {
              void navigator.clipboard?.writeText(json)
              setCopied(true)
              window.setTimeout(() => setCopied(false), 1400)
            }}
            className="absolute top-3 right-3 inline-flex items-center gap-1.5 rounded-md bg-[#22324f] px-2 py-1 text-[0.8rem] font-semibold text-[#dfe7f5] hover:bg-[#2d3f60]"
          >
            {copied ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />} {copied ? 'Tersalin' : 'Salin'}
          </button>
          <pre className="overflow-x-auto px-5 py-4 font-mono text-[0.86rem] leading-[1.7] text-[#dfe7f5]">
            {json.split('\n').map((line, i) => {
              const m = /^(\s*)"([^"]+)":\s(.*)$/.exec(line)
              if (!m) return <div key={i}>{line}</div>
              const val = m[3]
              return (
                <div key={i}>
                  {m[1]}
                  <span className="text-[#8fb3ff]">"{m[2]}"</span>:{' '}
                  <span className={val.startsWith('null') ? 'text-[#f3a37f]' : val.startsWith('"') ? 'text-[#9fe0c9]' : 'text-[#f6d48a]'}>{val}</span>
                </div>
              )
            })}
          </pre>
        </div>
        <dl className="panel self-start px-5 py-2">
          <KV k="Metode" v={sc.provisional ? 'Frekuensi (sementara)' : sc.primary_method} />
          <KV k="Tanggal acara" v={fmtDate(sc.event_date)} />
          <KV k="Riwayat dihitung sampai (H-40)" v={fmtDate(sc.cutoff)} />
          <KV k="Kandidat dinilai" v={sc.n_candidates} mono />
          {sc.location && (
            <KV
              k={`Domisili ${sc.location}`}
              v={
                <span className="inline-flex items-center gap-1">
                  <MapPin size={13} aria-hidden /> {sc.location_policy === 'ignore' ? POLICY_LABELS.ignore.name : `${sc.n_domicile_match_in_top ?? 0} dari ${sc.n_shown} teratas`}
                </span>
              }
            />
          )}
        </dl>
      </div>
    </StageSection>
  )
}
