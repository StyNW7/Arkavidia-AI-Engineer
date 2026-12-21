import { useState } from 'react'
import { Ban, CheckCircle2, ChevronDown, CircleHelp, Copy, Check, MapPin, SearchX, XCircle } from 'lucide-react'
import type { RecommendResult, ScoringSummary, Source } from '../lib/types'
import { FIELD_LABELS, FIELD_ORDER, FORMAT_LABELS, POLICY_LABELS, STATUS_META, facetLabel } from '../lib/meta'
import { cx, fmtDate, fmtScore, shortDoc } from '../lib/format'
import { ChunkChip, KV, ProvenanceGlyph, ProvenanceLegend, SectionHead, SourceTag, StageSection, StatusBadge } from './primitives'

/* ====================== 1. Deskripsi, status, dan ringkasan ====================== */
export function DescriptionSection({
  r,
  origin,
  canRefine,
  onRefine,
  onSelect,
}: {
  r: RecommendResult
  origin: string
  canRefine: boolean
  onRefine: (addition: string) => void
  onSelect: (pid: string) => void
}) {
  const m = STATUS_META[r.status]
  const sc = r.scoring as unknown as ScoringSummary
  const clarifyFormat = r.status === 'needs_clarification'
  const modelKeys = ['event_format', 'event_title', 'event_date'].filter((k) => k in r.target.fields)
  const ctxKeys = ['topic', 'audience_segment', 'location'].filter((k) => k in r.target.fields)
  const top = r.ranking.slice(0, 5)
  const maxScore = Math.max(...r.ranking.map((x) => x.score), 1e-9)
  return (
    <StageSection id="desc" stage="desc">
      <SectionHead stage="desc" title="Ringkasan target dan hasil" />
      <div className="panel overflow-hidden">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-3" style={{ background: m.tint }}>
          <StatusBadge status={r.status} large />
          <p className="min-w-0 flex-1 basis-[32ch] text-[0.92rem] leading-snug text-ink-2">{m.detail}</p>
        </div>
        <blockquote className="border-t border-line-1 px-5 pt-4 text-[1rem] leading-relaxed font-semibold lg:hidden">“{r.input}”</blockquote>

        <div className="grid gap-0 md:grid-cols-2">
          <div className="px-5 py-4 md:border-r md:border-line-1">
            <p className="label-caps">Yang dibaca model M1</p>
            <dl className="mt-2 space-y-1.5">
              {modelKeys.map((k) => {
                const f = r.target.fields[k]
                return (
                  <div key={k} className="grid grid-cols-[104px_minmax(0,1fr)] items-start gap-2 text-[0.92rem]">
                    <dt className="text-ink-3">{FIELD_LABELS[k]}</dt>
                    <dd className="flex min-w-0 items-start gap-1.5 font-semibold">
                      <span className="mt-[3px]">
                        <ProvenanceGlyph source={f.source as Source} size={14} />
                      </span>
                      <span className={cx('min-w-0', f.source === 'tidak_diketahui' && 'font-normal text-ink-4 italic')}>
                        {f.source === 'tidak_diketahui' && (f.label === '-' || f.label === 'tidak didukung') ? `${f.label === '-' ? 'tidak diketahui' : f.label}` : f.label}
                      </span>
                    </dd>
                  </div>
                )
              })}
            </dl>
            <p className="label-caps mt-4">Konteks (bukan fitur)</p>
            <dl className="mt-2 space-y-1.5">
              {ctxKeys.map((k) => {
                const f = r.target.fields[k]
                return (
                  <div key={k} className="grid grid-cols-[104px_minmax(0,1fr)] items-start gap-2 text-[0.9rem]">
                    <dt className="text-ink-3">{FIELD_LABELS[k]}</dt>
                    <dd className="flex min-w-0 items-start gap-1.5 text-ink-2">
                      <span className="mt-[3px]">
                        <ProvenanceGlyph source={f.source as Source} size={14} />
                      </span>
                      <span className={cx(f.source === 'tidak_diketahui' && 'text-ink-4 italic')}>{f.label === '-' ? 'tidak diketahui' : f.label}</span>
                    </dd>
                  </div>
                )
              })}
            </dl>
          </div>
          <div className="border-t border-line-1 px-5 py-4 md:border-t-0">
            <div className="flex items-baseline justify-between gap-3">
              <p className="label-caps">
                5 teratas · {sc.primary_method}
                {sc.provisional && <span className="ml-1.5 text-stop">sementara</span>}
              </p>
              <a
                href="#sec-rank"
                onClick={(e) => {
                  e.preventDefault()
                  document.getElementById('sec-rank')?.scrollIntoView({ behavior: 'smooth' })
                }}
                className="text-[0.82rem] font-bold text-st-model-ink hover:underline"
              >
                {r.ranking.length} kandidat →
              </a>
            </div>
            <ol className="mt-2 space-y-1">
              {top.map((x) => (
                <li key={x.pid}>
                  <button
                    type="button"
                    onClick={() => onSelect(x.pid)}
                    className="grid w-full grid-cols-[22px_58px_minmax(0,1fr)_56px] items-center gap-2 rounded-md px-1 py-1 text-left text-[0.88rem] hover:bg-st-model-tint"
                    title={`Lihat faktor dan riwayat ${x.pid}`}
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
            <p className="mt-2 text-[0.78rem] leading-snug text-ink-3">
              {sc.n_candidates} kandidat historis dinilai pada batas H-40 {fmtDate(sc.cutoff)}. ID sintetis; skor = urutan relatif, bukan peluang hadir.
            </p>
          </div>
        </div>

        {(r.target.assumptions.length > 0 || r.target.clarifications.length > 0) && (
          <div className="grid gap-5 border-t border-line-1 px-5 py-4 md:grid-cols-2">
            {r.target.assumptions.length > 0 && (
              <div>
                <p className="label-caps mb-2 flex items-center gap-2">
                  <ProvenanceGlyph source="asumsi" size={14} /> Asumsi yang dipakai
                </p>
                <ul className="space-y-1.5 text-[0.9rem] leading-relaxed text-ink-2">
                  {r.target.assumptions.map((a) => (
                    <li key={a} className="flex gap-2">
                      <span className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-st-map" aria-hidden />
                      {a}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {r.target.clarifications.length > 0 && (
              <div>
                <p className="label-caps mb-2 flex items-center gap-2">
                  <CircleHelp size={14} className="text-stop" aria-hidden /> Pertanyaan untuk penyelenggara
                </p>
                <ul className="space-y-1.5 text-[0.9rem] leading-relaxed text-ink-2">
                  {r.target.clarifications.map((a) => (
                    <li key={a} className="flex gap-2">
                      <span className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-stop" aria-hidden />
                      {a}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {clarifyFormat && (
          <div className="border-t border-line-1 px-5 py-4">
            <p className="text-[0.9rem] font-bold">Jawab klarifikasi format dan jalankan ulang</p>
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
            {!canRefine && <p className="mt-2 text-[0.82rem] text-ink-3">Butuh backend FastAPI yang aktif untuk menjalankan ulang.</p>}
          </div>
        )}

        {(r.target.unsupported.length > 0 || r.target.unknown_terms.length > 0) && (
          <div className="grid gap-3 border-t border-line-1 px-5 py-4 md:grid-cols-2">
            {r.target.unsupported.length > 0 && (
              <div className="rounded-lg border border-line-1 bg-ground px-4 py-3">
                <p className="flex items-center gap-2 text-[0.9rem] font-bold">
                  <Ban size={15} className="text-stop" aria-hidden /> Tidak dapat diterapkan: tidak tercatat di data
                </p>
                <ul className="mt-2 space-y-1 text-[0.88rem] text-ink-2">
                  {r.target.unsupported.map((u) => (
                    <li key={u.attribute}>
                      <span className="font-semibold">{u.attribute}</span> <span className="text-ink-3">dari kata “{u.span}”</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {r.target.unknown_terms.length > 0 && (
              <div className="rounded-lg border border-line-1 bg-ground px-4 py-3">
                <p className="flex items-center gap-2 text-[0.9rem] font-bold">
                  <SearchX size={15} className="text-stop" aria-hidden /> Istilah tanpa rujukan di korpus
                </p>
                <p className="mt-2 flex flex-wrap gap-1.5">
                  {r.target.unknown_terms.map((t) => (
                    <span key={t} className="rounded bg-paper px-2 py-0.5 text-[0.85rem] font-semibold text-ink-2 ring-1 ring-line-1">
                      {t}
                    </span>
                  ))}
                </p>
                <p className="mt-2 text-[0.82rem] text-ink-3">Tidak ada chunk yang dikutip untuk istilah ini.</p>
              </div>
            )}
          </div>
        )}
        <p className="border-t border-line-1 px-5 py-2.5 text-[0.78rem] text-ink-4">
          {origin} · run <span className="font-mono">{r.run_id}</span> · index <span className="font-mono">{r.provenance.index_version}</span> · tanggal acuan {fmtDate(r.provenance.reference_date)}
        </p>
      </div>
    </StageSection>
  )
}

/* ====================== 2. Retrieval ====================== */
export function RetrievalSection({ r }: { r: RecommendResult }) {
  const facets = Object.entries(r.retrieval)
  const rows = facets.flatMap(([, b]) => b.rows)
  const nOk = rows.filter((x) => x.supported).length
  return (
    <StageSection id="retr" stage="retr">
      <SectionHead
        stage="retr"
        title="Rujukan korpus per facet"
        aside={
          <span className="text-[0.86rem] text-ink-3 tnum">
            {nOk} dari {rows.length} hasil lolos uji dukungan
          </span>
        }
      >
        Deskripsi dipecah menjadi kueri per facet, dicari secara hibrida (embedding e5 + BM25, fusi RRF), lalu setiap chunk diuji: hanya chunk yang
        benar-benar menjelaskan kebutuhan yang dikutip. Chunk yang hanya menyinggung AI atau nama kota ditolak.
      </SectionHead>
      <div className="space-y-4">
        {facets.map(([facet, block]) => (
          <FacetBlock key={facet} facet={facet} block={block} />
        ))}
      </div>
    </StageSection>
  )
}

function FacetBlock({ facet, block }: { facet: string; block: RecommendResult['retrieval'][string] }) {
  const [open, setOpen] = useState(false)
  const [showRejected, setShowRejected] = useState(false)
  const f = facetLabel(facet)
  const ok = block.rows.filter((x) => x.supported).length
  const rejected = block.rows.filter((x) => !x.supported)
  const visible = showRejected || ok === 0 ? block.rows : block.rows.filter((x) => x.supported)
  const value = Array.isArray(block.value) ? block.value.join(', ') : block.value == null ? '' : String(block.value)
  return (
    <div className="panel overflow-hidden">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-3">
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="flex min-w-0 items-center gap-x-3 rounded-md text-left"
        >
          <ChevronDown size={18} className={cx('shrink-0 text-ink-3 transition-transform', open ? 'rotate-0' : '-rotate-90')} aria-hidden />
          <span className="text-[0.98rem] font-extrabold">{f.name}</span>
          {value && <span className="rounded bg-st-retr-tint px-2 py-0.5 text-[0.8rem] font-bold text-st-retr-ink">{value}</span>}
          <span className="text-[0.84rem] whitespace-nowrap text-ink-3 tnum">
            {ok}/{block.rows.length} lolos
          </span>
        </button>
        <span className="flex flex-wrap gap-1 md:ml-auto">
          {block.rows
            .filter((x) => x.supported)
            .map((x) => (
              <ChunkChip key={x.chunk_id} id={x.chunk_id} row={x} facet={facet} />
            ))}
          {ok === 0 && <span className="text-[0.82rem] text-ink-3">tidak ada chunk yang dikutip</span>}
        </span>
        {open && <span className="basis-full text-[0.84rem] text-ink-3 italic">Kueri: “{block.query}”</span>}
      </div>
      {open && (
        <div className="overflow-x-auto border-t border-line-1">
          <table className="w-full min-w-[760px] table-fixed text-[0.88rem]">
            <colgroup>
              <col className="w-[52px]" />
              <col className="w-[96px]" />
              <col />
              <col className="w-[118px]" />
              <col className="w-[38%]" />
            </colgroup>
            <thead>
              <tr className="text-left text-[0.74rem] font-bold tracking-wide text-ink-3 uppercase">
                <th className="py-2 pl-5 font-bold">#</th>
                <th className="py-2 font-bold">Chunk</th>
                <th className="py-2 font-bold">Dokumen · bagian · halaman</th>
                <th className="py-2 font-bold">Skor fusi</th>
                <th className="py-2 pr-5 font-bold">Uji dukungan</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.chunk_id + row.rank} className={cx('border-t border-line-1 align-top', !row.supported && 'text-ink-3')}>
                  <td className="py-2.5 pl-5 font-mono tnum">{row.rank}</td>
                  <td className="py-2.5">
                    <ChunkChip id={row.chunk_id} row={row} facet={facet} tone={row.supported ? 'retr' : 'muted'} />
                  </td>
                  <td className="py-2.5 pr-4">
                    <span className={cx('font-semibold', row.supported ? 'text-ink' : 'text-ink-3')}>{shortDoc(row.doc_title)}</span>
                    <span className="block text-[0.82rem] leading-snug">
                      {row.section} · {row.pages}
                    </span>
                  </td>
                  <td className="py-2.5 pr-4">
                    <span className="font-mono text-[0.82rem] tnum">{row.score.toFixed(4)}</span>
                    <span className="mt-1 block h-1.5 w-full max-w-[90px] rounded-full bg-rail" aria-hidden>
                      <span
                        className="block h-full rounded-full"
                        style={{ width: `${Math.min(1, row.score / 0.05) * 100}%`, background: row.supported ? 'var(--color-st-retr)' : 'var(--color-line-2)' }}
                      />
                    </span>
                  </td>
                  <td className="py-2.5 pr-5">
                    <span className="flex gap-1.5">
                      {row.supported ? (
                        <CheckCircle2 size={16} className="mt-px shrink-0 text-st-retr" aria-label="lolos" />
                      ) : (
                        <XCircle size={16} className="mt-px shrink-0 text-ink-4" aria-label="tidak lolos" />
                      )}
                      <span className="leading-snug">{row.support_reason}</span>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {ok > 0 && rejected.length > 0 && (
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 border-t border-line-1 bg-[#fafbf8] px-5 py-2.5 text-[0.84rem] text-ink-3">
              <XCircle size={15} className="text-ink-4" aria-hidden />
              <span>{rejected.length} hasil tidak lolos uji, tidak dikutip:</span>
              {!showRejected && rejected.map((x) => <ChunkChip key={x.chunk_id} id={x.chunk_id} row={x} facet={facet} tone="muted" />)}
              <button type="button" onClick={() => setShowRejected((v) => !v)} className="ml-auto font-bold text-ink-2 underline underline-offset-2 hover:text-ink">
                {showRejected ? 'Sembunyikan' : 'Tampilkan alasannya'}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/* ====================== 3. Pemetaan ====================== */
export function MappingSection({ r }: { r: RecommendResult }) {
  const keys = [...FIELD_ORDER.filter((k) => k in r.target.fields), ...Object.keys(r.target.fields).filter((k) => !FIELD_ORDER.includes(k))]
  return (
    <StageSection id="map" stage="map">
      <SectionHead stage="map" title="Karakteristik event hasil pemetaan" aside={<ProvenanceLegend className="text-[0.8rem]" />}>
        Setiap nilai membawa asalnya. Hanya baris bertanda <strong className="font-bold text-st-model-ink">fitur M1</strong> yang dibaca model; sisanya
        menjadi konteks, penanda cakupan, atau keterbatasan.
      </SectionHead>
      <div className="panel overflow-x-auto">
        <table className="w-full min-w-[820px] text-[0.9rem]">
          <thead>
            <tr className="text-left text-[0.74rem] font-bold tracking-wide text-ink-3 uppercase">
              <th className="py-2.5 pl-5">Karakteristik</th>
              <th className="py-2.5">Nilai</th>
              <th className="py-2.5">Asal</th>
              <th className="py-2.5">Bukti</th>
              <th className="py-2.5 pr-5">Rujukan</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => {
              const f = r.target.fields[k]
              const unknown = f.source === 'tidak_diketahui'
              return (
                <tr key={k} className={cx('border-t border-line-1 align-top', f.model_feature && 'bg-[#f8faff]')}>
                  <td className="py-3 pl-5">
                    <span className="font-bold">{FIELD_LABELS[k] ?? k}</span>
                    {f.model_feature ? (
                      <span className="mt-1 block w-fit rounded bg-st-model-tint px-1.5 py-px text-[0.7rem] font-bold text-st-model-ink">fitur M1</span>
                    ) : (
                      <span className="mt-1 block w-fit rounded bg-rail px-1.5 py-px text-[0.7rem] font-bold text-ink-3">konteks</span>
                    )}
                  </td>
                  <td className={cx('max-w-[260px] py-3 pr-4', unknown ? 'text-ink-4 italic' : 'font-semibold')}>
                    {unknown && f.label === '-' ? 'tidak diketahui' : f.label}
                    {f.note && <span className="mt-1 block text-[0.8rem] font-normal text-ink-3 not-italic">{f.note}</span>}
                  </td>
                  <td className="py-3 pr-4 whitespace-nowrap">
                    <SourceTag source={f.source as Source} />
                    {f.confidence && <span className="mt-1 block text-[0.78rem] text-ink-3">keyakinan {f.confidence}</span>}
                  </td>
                  <td className="max-w-[340px] py-3 pr-4 leading-snug text-ink-2">{f.evidence}</td>
                  <td className="py-3 pr-5">
                    <span className="flex flex-wrap gap-1">
                      {f.chunk_ids.length ? f.chunk_ids.map((id) => <ChunkChip key={id} id={id} />) : <span className="text-ink-4">—</span>}
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {r.target.notes.length > 0 && (
        <ul className="mt-3 space-y-1 text-[0.86rem] text-ink-3">
          {r.target.notes.map((n) => (
            <li key={n}>• {n}</li>
          ))}
        </ul>
      )}
    </StageSection>
  )
}

/* ====================== 4. Input model ====================== */
export function ModelInputSection({ r }: { r: RecommendResult }) {
  const sc = r.scoring as unknown as ScoringSummary
  const [copied, setCopied] = useState(false)
  const json = JSON.stringify(r.model_input, null, 2)
  const policy = POLICY_LABELS[sc.location_policy]
  return (
    <StageSection id="model" stage="model">
      <SectionHead stage="model" title="Input yang dikirim ke model M1">
        Persis argumen <code className="rounded bg-rail px-1 font-mono text-[0.86em]">rank_audience()</code> Milestone 1. Model hanya membaca format,
        judul, dan tanggal (melalui batas H-40); kontrak fitur M1 tidak diubah.
      </SectionHead>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[1.1fr_1fr]">
        <div className="panel relative overflow-hidden">
          <div className="flex items-center justify-between border-b border-line-1 px-5 py-2.5">
            <span className="text-[0.84rem] font-bold text-ink-2">model_input.json</span>
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(json)
                setCopied(true)
                window.setTimeout(() => setCopied(false), 1400)
              }}
              className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-[0.8rem] font-semibold text-ink-3 hover:bg-rail hover:text-ink"
            >
              {copied ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />} {copied ? 'Tersalin' : 'Salin'}
            </button>
          </div>
          <pre className="overflow-x-auto bg-[#0f1a2e] px-5 py-4 font-mono text-[0.86rem] leading-[1.7] text-[#dfe7f5]">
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
        <div className="panel px-5 py-3">
          <dl>
            <KV k="Tanggal acara → batas H-40" v={`${fmtDate(sc.event_date)} → ${fmtDate(sc.cutoff)}`} />
            <KV k="Akhir periode latih model" v={fmtDate(sc.fit_until)} />
            <KV
              k="Metode utama"
              v={
                <span>
                  {sc.primary_method}
                  {sc.provisional && <span className="ml-1.5 rounded bg-stop-tint px-1.5 py-px text-[0.72rem] font-bold text-stop">SEMENTARA</span>}
                </span>
              }
            />
            <KV k="Kandidat historis dinilai" v={sc.n_candidates} mono />
            <KV k="Ditampilkan" v={sc.n_shown} mono />
            <KV k="Irisan dengan 20 besar Frekuensi" v={`${sc.overlap_with_operational} kandidat`} />
            <KV
              k="Lokasi"
              v={
                sc.location ? (
                  <span className="inline-flex items-center gap-1">
                    <MapPin size={13} aria-hidden /> {sc.location} · {policy?.name.toLowerCase()}
                  </span>
                ) : (
                  'tidak ada batasan'
                )
              }
            />
            {sc.location && sc.n_domicile_match != null && (
              <KV k="Domisili sama (semua / tampil)" v={`${sc.n_domicile_match} / ${sc.n_domicile_match_in_top ?? 0}`} mono />
            )}
            <KV k="Riwayat singkat (≤ 1 event) di daftar" v={sc.n_limited_history_in_top} mono />
          </dl>
          {sc.location && <p className="mt-2 text-[0.8rem] leading-snug text-ink-3">{policy?.detail} Lokasi bukan fitur model M1.</p>}
        </div>
      </div>
    </StageSection>
  )
}
