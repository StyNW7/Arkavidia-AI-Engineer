import { useMemo, useState } from 'react'
import { AlertTriangle, ChevronDown, CircleHelp, FileText, ShieldCheck, ShieldAlert, Sparkles } from 'lucide-react'
import type { RecommendResult, RetrievalRow } from '../lib/types'
import { shortDoc } from '../lib/format'
import { ChunkChip, SectionHead, StageSection } from './primitives'

export function ExplanationSection({ r, onSelect }: { r: RecommendResult; onSelect: (pid: string) => void }) {
  const e = r.explanation
  const [all, setAll] = useState(false)
  const rows = useMemo(() => {
    const m = new Map<string, RetrievalRow>()
    Object.values(r.retrieval).forEach((b) => b.rows.forEach((x) => !m.has(x.chunk_id) && m.set(x.chunk_id, x)))
    return m
  }, [r.retrieval])
  const gen = r.generation
  return (
    <StageSection id="expl" stage="expl" last>
      <SectionHead
        stage="expl"
        title="Penjelasan dan keterbatasan"
        aside={
          <span className="inline-flex items-center gap-1.5 rounded-md bg-st-expl-tint px-2 py-1 text-[0.8rem] font-bold text-st-expl-ink">
            {gen.mode === 'llm' ? <Sparkles size={14} aria-hidden /> : <FileText size={14} aria-hidden />}
            {gen.mode === 'llm' ? `Claude ${gen.model ?? ''}` : 'Template deterministik'}
          </span>
        }
      >
        Teks disusun dari paket bukti (rujukan yang lolos uji + keluaran model). Generation tidak pernah mengubah skor atau urutan; guardrail memulihkan
        urutan model dan menolak klaim profesi atau angka yang tidak ada di bukti.
      </SectionHead>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="panel p-5 sm:p-6">
          <p className="label-caps">Ringkasan target</p>
          <p className="mt-1.5 max-w-[72ch] text-[1rem] leading-relaxed">{e.target_summary}</p>

          {e.assumptions_and_gaps.length > 0 && (
            <>
              <p className="label-caps mt-5">Asumsi dan celah</p>
              <ul className="mt-1.5 space-y-1 text-[0.92rem] leading-relaxed text-ink-2">
                {e.assumptions_and_gaps.map((a) => (
                  <li key={a} className="flex gap-2">
                    <span className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-st-map" aria-hidden />
                    {a}
                  </li>
                ))}
              </ul>
            </>
          )}

          <p className="label-caps mt-6">Alasan per kandidat · urutan model</p>
          <ol className="mt-2 divide-y divide-line-1">
            {(all ? e.candidates : e.candidates.slice(0, 3)).map((c) => (
              <li key={c.candidate_id} className="grid grid-cols-[40px_minmax(0,1fr)] gap-x-3 py-3">
                <span className="font-mono text-[1.05rem] font-semibold tnum">{c.rank}</span>
                <div>
                  <button
                    type="button"
                    onClick={() => onSelect(c.candidate_id)}
                    className="font-mono text-[0.95rem] font-semibold text-st-model-ink underline-offset-2 hover:underline"
                    title="Pilih kandidat ini di tabel ranking"
                  >
                    {c.candidate_id}
                  </button>
                  <p className="mt-0.5 max-w-[78ch] text-[0.9rem] leading-relaxed text-ink-2">{c.reason}</p>
                  <p className="mt-1.5 flex flex-wrap items-center gap-1 text-[0.76rem] text-ink-4">
                    {c.reference_ids.map((id) => (
                      <ChunkChip key={id} id={id} row={rows.get(id)} />
                    ))}
                    <span className="ml-1">sumber teks: {c.source}</span>
                  </p>
                </div>
              </li>
            ))}
          </ol>
          {e.candidates.length > 3 && (
            <button
              type="button"
              onClick={() => setAll((v) => !v)}
              className="mt-1 inline-flex items-center gap-1 rounded-md px-2 py-1 text-[0.86rem] font-bold text-ink-2 hover:bg-rail"
              aria-expanded={all}
            >
              <ChevronDown size={16} className={all ? 'rotate-180' : ''} aria-hidden />
              {all ? 'Tampilkan 3 teratas saja' : `Tampilkan ${e.candidates.length - 3} alasan lainnya`}
            </button>
          )}
        </div>

        <div className="space-y-4">
          <div className="panel p-5">
            <p className="label-caps flex items-center gap-1.5">
              <AlertTriangle size={14} aria-hidden /> Keterbatasan
            </p>
            <ul className="mt-2 space-y-2 text-[0.88rem] leading-relaxed text-ink-2">
              {e.limitations.map((l) => (
                <li key={l} className="flex gap-2">
                  <span className="mt-[8px] h-1.5 w-1.5 shrink-0 rounded-full bg-ink-4" aria-hidden />
                  {l}
                </li>
              ))}
            </ul>
          </div>

          {e.clarification_questions.length > 0 && (
            <div className="panel border-[#f1c0bb] p-5">
              <p className="label-caps flex items-center gap-1.5 text-stop">
                <CircleHelp size={14} aria-hidden /> Pertanyaan klarifikasi
              </p>
              <ul className="mt-2 space-y-2 text-[0.9rem] leading-relaxed">
                {e.clarification_questions.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="panel p-5">
            <p className="label-caps">Rujukan yang dipakai</p>
            <ul className="mt-2 space-y-1.5">
              {e.references_used.map((ref) => {
                const row = rows.get(ref.chunk_id)
                return (
                  <li key={ref.chunk_id} className="flex items-center gap-2 text-[0.84rem] leading-snug" title={ref.why}>
                    <ChunkChip id={ref.chunk_id} row={row} />
                    <span className="min-w-0 truncate text-ink-2">
                      {row ? `${shortDoc(row.doc_title)} · ${row.pages}` : ref.chunk_id}
                    </span>
                  </li>
                )
              })}
              {!e.references_used.length && <li className="text-[0.86rem] text-ink-3">Tidak ada rujukan yang relevan; tidak ada yang dikutip.</li>}
            </ul>
            <p className="mt-2 text-[0.78rem] text-ink-3">Klik ID untuk membaca teks sumber dan alasan uji dukungannya.</p>
          </div>

          <div className="panel p-5">
            <p className="label-caps flex items-center gap-1.5">
              {r.guardrail.length ? <ShieldAlert size={14} aria-hidden /> : <ShieldCheck size={14} aria-hidden />} Guardrail generation
            </p>
            {r.guardrail.length === 0 ? (
              <p className="mt-2 text-[0.88rem] text-ink-2">0 temuan. Urutan dan peringkat penjelasan sama dengan model; semua rujukan berasal dari paket bukti.</p>
            ) : (
              <ul className="mt-2 space-y-2 text-[0.86rem]">
                {r.guardrail.map((g, i) => (
                  <li key={i}>
                    <span className="font-bold">{g.check}</span>
                    {g.candidate && <span className="font-mono"> · {g.candidate}</span>}
                    <span className="block text-ink-3">{g.detail}</span>
                  </li>
                ))}
              </ul>
            )}
            {gen.error && <p className="mt-2 text-[0.8rem] text-ink-3">Catatan: {gen.error}</p>}
          </div>
        </div>
      </div>
    </StageSection>
  )
}
