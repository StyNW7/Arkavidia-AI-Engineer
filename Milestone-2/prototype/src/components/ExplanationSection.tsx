import { useMemo, useState } from 'react'
import { ChevronDown, Sparkles } from 'lucide-react'
import type { RecommendResult, RetrievalRow } from '../lib/types'
import { llmLabel, shortDoc } from '../lib/format'
import { candidateReason } from '../lib/text'
import { ChunkChip, SectionHead, StageSection } from './primitives'

export function ExplanationSection({ r, onSelect }: { r: RecommendResult; onSelect: (pid: string) => void }) {
  const e = r.explanation
  const [all, setAll] = useState(false)
  const rows = useMemo(() => {
    const m = new Map<string, RetrievalRow>()
    Object.values(r.retrieval).forEach((b) => b.rows.forEach((x) => !m.has(x.chunk_id) && m.set(x.chunk_id, x)))
    return m
  }, [r.retrieval])
  const explained = e.candidates.flatMap((c) => {
    const row = r.ranking.find((x) => x.pid === c.candidate_id)
    return row ? [{ c, row }] : []
  })
  return (
    <StageSection id="expl" stage="expl" last>
      <SectionHead
        stage="expl"
        title="Alasan rekomendasi"
        aside={
          r.generation.mode === 'llm' && (
            <span className="inline-flex items-center gap-1.5 text-[0.84rem] font-semibold text-st-expl-ink">
              <Sparkles size={14} aria-hidden /> {llmLabel(r.generation)}
            </span>
          )
        }
      />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
        <div className="panel px-5 py-2 sm:px-6">
          <ol className="divide-y divide-line-1">
            {(all ? explained : explained.slice(0, 3)).map(({ c, row }) => (
              <li key={c.candidate_id} className="grid grid-cols-[28px_minmax(0,1fr)] gap-x-3 py-4">
                <span className="font-mono text-[1rem] font-semibold text-ink-3 tnum">{c.rank}</span>
                <div>
                  <button
                    type="button"
                    onClick={() => onSelect(c.candidate_id)}
                    className="font-mono text-[1rem] font-semibold text-st-model-ink underline-offset-2 hover:underline"
                    title={`Lihat detail ${c.candidate_id}`}
                  >
                    {c.candidate_id}
                  </button>
                  <p className="mt-1 max-w-[72ch] text-[0.94rem] leading-relaxed text-ink-2">{candidateReason(r, row)}</p>
                  {c.reference_ids.length > 0 && (
                    <p className="mt-2 flex flex-wrap gap-1">
                      {c.reference_ids.map((id) => (
                        <ChunkChip key={id} id={id} row={rows.get(id)} />
                      ))}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ol>
          {explained.length > 3 && (
            <button
              type="button"
              onClick={() => setAll((v) => !v)}
              className="mb-2 -ml-2 inline-flex items-center gap-1 rounded-md px-2 py-1 text-[0.88rem] font-bold text-ink-2 hover:bg-rail"
              aria-expanded={all}
            >
              <ChevronDown size={16} className={all ? 'rotate-180' : ''} aria-hidden />
              {all ? 'Tampilkan 3 teratas' : `Lihat ${explained.length - 3} alasan lainnya`}
            </button>
          )}
        </div>

        <div className="panel self-start p-5">
          <h3 className="text-[0.95rem] font-extrabold">Sumber</h3>
          <ul className="mt-2.5 space-y-1.5">
            {e.references_used.map((ref) => {
              const row = rows.get(ref.chunk_id)
              return (
                <li key={ref.chunk_id} className="flex items-start gap-2 text-[0.86rem] leading-snug">
                  <ChunkChip id={ref.chunk_id} row={row} />
                  <span className="min-w-0 pt-0.5 text-ink-2">{row && `${shortDoc(row.doc_title)} · ${row.pages}`}</span>
                </li>
              )
            })}
            {!e.references_used.length && <li className="text-[0.88rem] text-ink-3">Tidak ada rujukan untuk permintaan ini.</li>}
          </ul>
        </div>
      </div>
    </StageSection>
  )
}
