import { useMemo } from 'react'
import { Check, FileText, History, MapPin, Minus, Sparkles } from 'lucide-react'
import type { RankingRow, RecommendResult, ScoringSummary } from '../lib/types'
import { FORMAT_LABELS, RELATION_LABELS } from '../lib/meta'
import { cx, fmtDate, fmtScore, fmtSigned } from '../lib/format'
import { ChunkChip, SectionHead, StageSection } from './primitives'

export function RankingSection({ r, sel, setSel }: { r: RecommendResult; sel: string; setSel: (pid: string) => void }) {
  const sc = r.scoring as unknown as ScoringSummary
  const maxScore = useMemo(() => Math.max(...r.ranking.map((x) => x.score), 1e-9), [r.ranking])
  const selected = r.ranking.find((x) => x.pid === sel) ?? r.ranking[0]
  const isFreq = sc.primary_method === 'Frekuensi'
  const hasLoc = !!sc.location

  return (
    <StageSection id="rank" stage="rank">
      <SectionHead
        stage="rank"
        title={`Ranking kandidat · ${sc.primary_method}${sc.provisional ? ' (sementara)' : ''}`}
        aside={
          <span className="text-[0.86rem] text-ink-3 tnum">
            {r.ranking.length} ditampilkan dari {sc.n_candidates} kandidat historis
          </span>
        }
      >
        {isFreq
          ? 'Format belum diketahui, jadi model terlatih belum dijalankan. Urutan ini adalah aturan operasional Frekuensi M1 (jumlah event terdahulu) dan hanya sementara.'
          : 'Skor adalah predict_proba XGBoost M1. Skor hanya bermakna sebagai urutan dalam satu event, bukan peluang kehadiran. Pilih baris untuk melihat faktor model dan riwayat registrasi.'}
      </SectionHead>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1.55fr)_minmax(330px,1fr)]">
        <div className="panel self-start overflow-hidden">
          <div className="max-h-[640px] overflow-auto">
            <table className="w-full min-w-[460px] text-[0.88rem]">
              <thead className="sticky top-0 z-10 bg-paper shadow-[0_1px_0_var(--color-line-1)]">
                <tr className="text-left text-[0.72rem] font-bold tracking-wide text-ink-3 uppercase">
                  <th className="py-2.5 pl-4">#</th>
                  <th className="py-2.5">Kandidat</th>
                  <th className="py-2.5">Skor</th>
                  <th className="hidden py-2.5 text-right 2xl:table-cell" title="Peringkat menurut aturan Frekuensi M1">Frek.</th>
                  <th className="py-2.5 text-right" title="Jumlah event terdahulu sebelum batas H-40">Event</th>
                  <th className="py-2.5 text-right" title="Event terdahulu berformat sama">Format</th>
                  <th className="hidden py-2.5 text-right 2xl:table-cell" title="Hari sejak registrasi terakhir sampai batas H-40">Jeda</th>
                  <th className="py-2.5 pr-4 pl-4">{hasLoc ? 'Domisili' : 'Catatan'}</th>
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
                      <td className="py-2 pl-4 font-mono font-semibold tnum">{x.display_rank}</td>
                      <td className="py-2 font-mono font-semibold">{x.pid}</td>
                      <td className="w-[150px] py-2 pr-3">
                        <span className="flex items-center gap-2">
                          <span className="block h-2 flex-1 rounded-full bg-rail" aria-hidden>
                            <span className="block h-full rounded-full bg-st-model" style={{ width: `${(x.score / maxScore) * 100}%` }} />
                          </span>
                          <span className="w-[52px] text-right font-mono text-[0.8rem] tnum">{fmtScore(x.score, sc.primary_method)}</span>
                        </span>
                      </td>
                      <td className="hidden py-2 text-right font-mono text-[0.82rem] text-ink-3 tnum 2xl:table-cell">{x.operational_rank}</td>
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
                            <span className="text-[0.78rem] text-ink-3">topik sama ×{x.topic_same_child}</span>
                          )}
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <p className="border-t border-line-1 px-4 py-2.5 text-[0.78rem] leading-snug text-ink-3">
            ID kandidat sintetis. Frek. = peringkat aturan Frekuensi; Event = event terdahulu; Format = event berformat sama; Jeda = hari sejak registrasi terakhir sampai batas H-40 {fmtDate(sc.cutoff)}.
          </p>
        </div>

        {selected && <CandidatePanel r={r} x={selected} />}
      </div>
    </StageSection>
  )
}

function CandidatePanel({ r, x }: { r: RecommendResult; x: RankingRow }) {
  const sc = r.scoring as unknown as ScoringSummary
  const reason = r.explanation.candidates.find((c) => c.candidate_id === x.pid)
  const maxAbs = Math.max(...x.factors.map((f) => Math.abs(f.contribution)), 1e-9)
  const targetFmt = r.model_input.event_format
  return (
    <aside className="panel self-start p-5 xl:sticky xl:top-[124px]" aria-label={`Detail kandidat ${x.pid}`}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-2">
          <p className="font-mono text-[1.6rem] leading-none font-semibold">{x.pid}</p>
          <span className="rounded bg-rail px-1.5 py-0.5 text-[0.72rem] font-bold text-ink-3">sintetis</span>
        </div>
        <div className="text-right">
          <p className="font-mono text-[1.6rem] leading-none font-semibold tnum">#{x.display_rank}</p>
          <p className="mt-1 text-[0.8rem] text-ink-3 tnum">
            skor {fmtScore(x.score, sc.primary_method)} · persentil {Math.round(x.percentile * 100)}
          </p>
        </div>
      </div>
      <p className="mt-3 rounded-lg bg-ground px-3 py-2 text-[0.84rem] text-ink-2">
        Peringkat menurut aturan Frekuensi M1: <span className="font-mono font-semibold tnum">{x.operational_rank}</span>
        {x.operational_rank <= 20 ? ' (juga di 20 besar).' : ' (di luar 20 besar).'}
      </p>

      <h3 className="mt-5 text-[0.95rem] font-extrabold">Faktor model</h3>
      <p className="text-[0.8rem] text-ink-3">
        {sc.primary_method === 'Frekuensi'
          ? 'Aturan Frekuensi hanya memakai jumlah event terdahulu.'
          : 'Kontribusi TreeSHAP per fitur; positif menaikkan skor relatif, negatif menurunkannya.'}
      </p>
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

      {reason && (
        <div className="mt-5 rounded-lg border border-[#e6c5d6] bg-st-expl-tint px-3.5 py-3">
          <p className="flex items-center gap-1.5 text-[0.8rem] font-bold text-st-expl-ink">
            {reason.source.startsWith('llm') ? <Sparkles size={14} aria-hidden /> : <FileText size={14} aria-hidden />} Alasan ({reason.source})
          </p>
          <p className="mt-1 text-[0.88rem] leading-relaxed text-ink-2">{reason.reason}</p>
          {reason.reference_ids.length > 0 && (
            <p className="mt-2 flex flex-wrap gap-1">
              {reason.reference_ids.map((id) => (
                <ChunkChip key={id} id={id} />
              ))}
            </p>
          )}
        </div>
      )}

      <h3 className="mt-5 flex items-center gap-1.5 text-[0.95rem] font-extrabold">
        <History size={16} aria-hidden /> Riwayat registrasi tercatat
      </h3>
      <p className="text-[0.8rem] text-ink-3">
        {x.prior_count} event sebelum batas H-40 · terakhir {x.recency_days} hari sebelum batas · {x.recent_90_count} dalam 90 hari.
      </p>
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
                {h.topic && ` · ${h.topic} ${RELATION_LABELS[h.relation]}`}
              </span>
            </span>
            {targetFmt && (
              <span
                className={cx('inline-flex items-center gap-0.5 rounded px-1 py-px text-[0.7rem] font-bold', h.same_format ? 'bg-st-model-tint text-st-model-ink' : 'text-ink-4')}
                title={h.same_format ? 'Format sama dengan target' : 'Format berbeda'}
              >
                {h.same_format ? <Check size={11} aria-hidden /> : <Minus size={11} aria-hidden />}
                format
              </span>
            )}
          </li>
        ))}
      </ol>
      <p className="mt-3 text-[0.78rem] leading-snug text-ink-3">
        Data hanya mencatat registrasi. Profesi, keahlian, dan kehadiran tidak tercatat sehingga tidak disimpulkan.
      </p>
    </aside>
  )
}
