import { useMemo } from 'react'
import { MapPin, Sparkles } from 'lucide-react'
import type { RankingRow, RecommendResult } from '../lib/types'
import { FORMAT_LABELS, RELATION_LABELS } from '../lib/meta'
import { cx, fmtDate, fmtScore, fmtSigned } from '../lib/format'
import { candidateReason, scoringOf } from '../lib/text'
import { SectionHead, StageSection } from './primitives'

export function RankingSection({ r, sel, setSel }: { r: RecommendResult; sel: string; setSel: (pid: string) => void }) {
  const sc = scoringOf(r)
  const maxScore = useMemo(() => Math.max(...r.ranking.map((x) => x.score), 1e-9), [r.ranking])
  const selected = r.ranking.find((x) => x.pid === sel) ?? r.ranking[0]
  const hasLoc = !!sc.location

  return (
    <StageSection id="rank" stage="rank">
      <SectionHead
        stage="rank"
        title={sc.provisional ? 'Peringkat kandidat (sementara)' : 'Peringkat kandidat'}
        aside={
          <span className="text-[0.86rem] text-ink-3 tnum">
            {r.ranking.length} dari {sc.n_candidates} kandidat
          </span>
        }
      >
        {sc.provisional
          ? 'Skor adalah jumlah event terdahulu. Pilih format acara untuk peringkat dari model.'
          : 'Skor menunjukkan urutan prioritas untuk event ini, bukan peluang hadir.'}
      </SectionHead>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(300px,1fr)]">
        <div className="panel self-start overflow-hidden">
          <div className="max-h-[640px] overflow-auto">
            <table className="w-full min-w-[420px] text-[0.88rem]">
              <thead className="sticky top-0 z-10 bg-paper shadow-[0_1px_0_var(--color-line-1)]">
                <tr className="text-left text-[0.8rem] text-ink-3 [&>th]:font-semibold">
                  <th className="py-2.5 pl-4">#</th>
                  <th className="py-2.5">Kandidat</th>
                  <th className="py-2.5">Skor</th>
                  <th className="py-2.5 text-right" title="Jumlah event terdahulu">Event</th>
                  <th className="py-2.5 text-right" title="Event terdahulu berformat sama">Format sama</th>
                  <th className="hidden py-2.5 text-right 2xl:table-cell" title="Hari sejak registrasi terakhir">Jeda (hari)</th>
                  <th className="py-2.5 pr-4 pl-4">{hasLoc ? 'Domisili' : 'Topik'}</th>
                </tr>
              </thead>
              <tbody>
                {r.ranking.map((x) => {
                  const on = x.pid === selected?.pid
                  return (
                    <tr
                      key={x.pid}
                      onClick={() => setSel(x.pid)}
                      onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), setSel(x.pid))}
                      tabIndex={0}
                      aria-selected={on}
                      className={cx(
                        'cursor-pointer border-t border-line-1 transition-colors outline-none focus-visible:bg-st-model-tint',
                        on ? 'bg-[#e9eefb] shadow-[inset_0_0_0_2px_var(--color-ink)]' : 'hover:bg-[#f7f8fb]',
                      )}
                    >
                      <td className="py-2 pr-4 pl-4 font-mono text-ink-3 tnum">{x.display_rank}</td>
                      <td className="py-2 font-mono font-semibold">{x.pid}</td>
                      <td className="py-2 pr-3 2xl:w-[170px]">
                        <span className="flex items-center gap-2">
                          <span className="hidden h-2 flex-1 rounded-full bg-rail 2xl:block" aria-hidden>
                            <span className="block h-full rounded-full bg-st-model" style={{ width: `${(x.score / maxScore) * 100}%` }} />
                          </span>
                          <span className="w-[52px] font-mono text-[0.8rem] tnum">{fmtScore(x.score, sc.primary_method)}</span>
                        </span>
                      </td>
                      <td className="py-2 text-right font-mono text-[0.82rem] tnum">{x.prior_count}</td>
                      <td className="py-2 text-right font-mono text-[0.82rem] tnum">{x.same_format_count ?? '—'}</td>
                      <td className="hidden py-2 text-right font-mono text-[0.82rem] tnum 2xl:table-cell">{x.recency_days}</td>
                      <td className="py-2 pr-4 pl-4">
                        <span className="flex flex-wrap items-center gap-1">
                          {hasLoc && (
                            <span className={cx('inline-flex items-center gap-1 text-[0.8rem]', x.domicile_match ? 'font-bold text-ink' : 'text-ink-3')}>
                              {x.domicile_match && <MapPin size={12} aria-hidden />}
                              {x.domicile ?? '—'}
                            </span>
                          )}
                          {x.limited_history && (
                            <span className="rounded bg-warn-tint px-1.5 py-px text-[0.7rem] font-bold text-warn">riwayat singkat</span>
                          )}
                          {!hasLoc && !x.limited_history && x.topic_same_child > 0 && (
                            <span className="text-[0.78rem] text-ink-3">{x.topic_same_child} topik sama</span>
                          )}
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>

        {selected && <CandidatePanel r={r} x={selected} />}
      </div>
    </StageSection>
  )
}

function CandidatePanel({ r, x }: { r: RecommendResult; x: RankingRow }) {
  const sc = scoringOf(r)
  const fromLlm = r.explanation.candidates.find((c) => c.candidate_id === x.pid)?.source.startsWith('llm')
  const maxAbs = Math.max(...x.factors.map((f) => Math.abs(f.contribution)), 1e-9)
  const targetFmt = r.model_input.event_format
  return (
    <aside className="panel self-start p-5 xl:sticky xl:top-[124px]" aria-label={`Detail kandidat ${x.pid}`}>
      <div className="flex items-start justify-between gap-4">
        <p className="font-mono text-[1.6rem] leading-none font-semibold">{x.pid}</p>
        <div className="text-right">
          <p className="font-mono text-[1.6rem] leading-none font-semibold tnum">#{x.display_rank}</p>
          <p className="mt-1 text-[0.8rem] text-ink-3 tnum">
            skor {fmtScore(x.score, sc.primary_method)}
          </p>
        </div>
      </div>
      <p className="mt-4 text-[0.92rem] leading-relaxed text-ink-2">
        {fromLlm && <Sparkles size={14} className="mr-1.5 inline align-[-2px] text-st-expl" aria-hidden />}
        {candidateReason(r, x)}
      </p>

      <h3 className="mt-5 text-[0.95rem] font-extrabold">Pengaruh terhadap skor</h3>
      <ul className="mt-3 space-y-2">
        {x.factors.map((f) => {
          const w = (Math.abs(f.contribution) / maxAbs) * 50
          const pos = f.contribution >= 0
          return (
            <li key={f.feature} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)_52px] items-center gap-3" title={`${f.feature}: ${fmtSigned(f.contribution, 4)}`}>
              <span className="text-[0.82rem] leading-tight text-ink-2">{f.label}</span>
              <span className="relative block h-3" aria-hidden>
                <span className="absolute top-[-3px] bottom-[-3px] left-1/2 w-px bg-line-2" />
                <span
                  className="absolute top-0 h-3"
                  style={{
                    left: pos ? '50%' : `${50 - w}%`,
                    width: `${w}%`,
                    background: pos ? 'var(--color-pos)' : 'var(--color-neg)',
                    borderRadius: pos ? '0 4px 4px 0' : '4px 0 0 4px',
                  }}
                />
              </span>
              <span className="text-right font-mono text-[0.8rem] font-semibold tnum">{fmtSigned(f.contribution)}</span>
            </li>
          )
        })}
      </ul>

      <h3 className="mt-6 text-[0.95rem] font-extrabold">
        Riwayat registrasi
      </h3>
      <ol className="mt-2 max-h-[260px] space-y-1 overflow-y-auto pr-1">
        {[...x.history].reverse().map((h) => (
          <li key={h.event} className="grid grid-cols-[56px_minmax(0,1fr)_auto] items-start gap-2 border-t border-line-1 py-1.5 text-[0.8rem] first:border-t-0">
            <span className="font-mono font-semibold">{h.event}</span>
            <span className="min-w-0">
              <span className="block truncate text-ink-2" title={h.title}>
                {h.title}
              </span>
              <span className="text-ink-3">
                {fmtDate(h.date)} · {FORMAT_LABELS[h.format] ?? h.format}
                {(h.relation === 'same_child' || h.relation === 'same_parent') && ` · ${RELATION_LABELS[h.relation]}`}
              </span>
            </span>
            {targetFmt && h.same_format && (
              <span className="rounded bg-st-model-tint px-1.5 py-px text-[0.72rem] font-bold text-st-model-ink">Format sama</span>
            )}
          </li>
        ))}
      </ol>
    </aside>
  )
}
