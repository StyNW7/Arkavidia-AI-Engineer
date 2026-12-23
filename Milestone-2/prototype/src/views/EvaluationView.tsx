import { ArrowRight } from 'lucide-react'
import type { DemoBundle, ScoringSummary } from '../lib/types'
import { StatusBadge } from '../components/primitives'
import { cx } from '../lib/format'
import { scenarioName } from '../lib/meta'
import { formatName } from '../lib/text'

export function EvaluationView({ bundle, onOpenScenario }: { bundle: DemoBundle; onOpenScenario: (id: string) => void }) {
  const scen = bundle.scenarios.filter((s) => s.id !== 'DEMO')
  const ab = bundle.retrieval_ablation
  const best = ab.length - 1
  const rp = bundle.replay_evaluation
  const sum = (k: 'hits_m1_terstruktur' | 'hits_dari_deskripsi' | 'hits_deskripsi_berjudul' | 'hits_frekuensi' | 'pendaftar_dalam_cakupan') => rp.reduce((a, x) => a + x[k], 0)
  const count = (k: 'format_cocok' | 'topik_cocok' | 'tanggal_cocok') => `${rp.filter((x) => x[k]).length} dari ${rp.length}`
  const metrics: { key: 'prec3' | 'hit3' | 'mrr' | 'support3'; label: string; hint: string }[] = [
    { key: 'prec3', label: 'Precision@3', hint: 'porsi 3 chunk teratas yang relevan' },
    { key: 'hit3', label: 'Hit@3', hint: 'ada ≥ 1 chunk relevan di 3 teratas' },
    { key: 'mrr', label: 'MRR', hint: 'kebalikan peringkat chunk relevan pertama' },
    { key: 'support3', label: 'Relevan@3', hint: 'porsi chunk yang benar-benar mendukung nilai' },
  ]

  return (
    <div className="mx-auto max-w-[1280px] space-y-12 pb-20">
      <header className="-mb-5 pt-2">
        <h1 className="text-[1.6rem] font-extrabold tracking-[-0.015em]">Evaluasi</h1>
      </header>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Skenario uji</h2>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[860px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.8rem] text-ink-3 [&>th]:font-semibold">
                <th className="py-2.5 pl-5">Skenario</th>
                <th className="py-2.5">Deskripsi</th>
                <th className="py-2.5">Status</th>
                <th className="py-2.5">Metode</th>
                <th className="py-2.5 text-right">Rujukan</th>
                <th className="py-2.5 pr-5" />
              </tr>
            </thead>
            <tbody>
              {scen.map((s) => {
                const r = s.result
                const rows = Object.values(r.retrieval).flatMap((b) => b.rows)
                const sc = r.scoring as unknown as ScoringSummary
                return (
                  <tr key={s.id} className="border-t border-line-1 align-top">
                    <td className="py-3 pl-5">
                      <span className="font-mono text-[0.8rem] font-semibold text-ink-3">{s.id}</span>
                      <span className="block max-w-[200px] font-bold leading-snug">{scenarioName(s)}</span>
                    </td>
                    <td className="max-w-[360px] py-3 pr-4 leading-snug text-ink-2">{r.input}</td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="py-3 pr-3 whitespace-nowrap">
                      {sc.primary_method}
                    </td>
                    <td className="py-3 text-right font-mono tnum">
                      {new Set(rows.filter((x) => x.supported).map((x) => x.chunk_id)).size}
                    </td>
                    <td className="py-3 pr-5 text-right">
                      <button
                        type="button"
                        onClick={() => onOpenScenario(s.id)}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[0.84rem] font-bold whitespace-nowrap text-st-model-ink hover:bg-st-model-tint"
                      >
                        Buka <ArrowRight size={14} aria-hidden />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Kualitas retrieval</h2>
        <p className="mt-1 max-w-[72ch] text-[0.92rem] text-ink-3">
          Precision@3 naik dari {ab[0].prec3.toFixed(2)} menjadi {ab[best].prec3.toFixed(2)} pada 12 kueri uji.
        </p>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[860px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.8rem] text-ink-3 [&>th]:font-semibold">
                <th className="py-2.5 pl-5">Konfigurasi</th>
                {metrics.map((m) => (
                  <th key={m.key} className="py-2.5 pr-5" title={m.hint}>
                    {m.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ab.map((row, i) => (
                <tr key={row.system} className={cx('border-t border-line-1', i === best && 'bg-st-retr-tint')}>
                  <td className="py-3 pl-5 pr-4">
                    <span className={cx('inline-block first-letter:uppercase', i === best && 'font-bold')}>{row.system.replace(/^[A-Z]: /, '').replace(/\b[A-E] \+/, (m) => (m.startsWith('B') ? 'kueri facet, dense +' : 'kueri facet, hibrida + routing +')).replace(' (pipeline)', '')}</span>
                    {i === best && <span className="ml-2 rounded bg-paper px-1.5 py-px text-[0.7rem] font-bold text-st-retr-ink">dipakai</span>}
                  </td>
                  {metrics.map((m) => (
                    <td key={m.key} className="py-3 pr-5" title={`${row.system} · ${m.label}: ${row[m.key].toFixed(3)}`}>
                      <span className="flex items-center gap-2.5">
                        <span className="block h-2 w-full max-w-[120px] rounded-full bg-rail" aria-hidden>
                          <span className="block h-full rounded-full bg-st-retr" style={{ width: `${row[m.key] * 100}%` }} />
                        </span>
                        <span className="w-11 text-right font-mono text-[0.82rem] tnum">{row[m.key].toFixed(2)}</span>
                      </span>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Uji pada {rp.length} event terdahulu</h2>
        <p className="mt-1 max-w-[72ch] text-[0.92rem] leading-relaxed text-ink-3">
          Format terpetakan benar pada {count('format_cocok')}, topik pada {count('topik_cocok')}, dan tanggal pada {count('tanggal_cocok')} event. Angka di tabel adalah jumlah kandidat yang
          tercatat mendaftar di antara 20 teratas.
        </p>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[760px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.8rem] text-ink-3 [&>th]:font-semibold">
                <th className="py-2.5 pl-5">Event</th>
                <th className="py-2.5">Format</th>
                <th className="py-2.5">Topik</th>
                <th className="py-2.5">Judul</th>
                <th className="py-2.5 text-right">Judul asli</th>
                <th className="py-2.5 text-right">Dari deskripsi</th>
                <th className="py-2.5 pr-5 text-right">Aturan Frekuensi</th>
              </tr>
            </thead>
            <tbody>
              {rp.map((x) => (
                <tr key={x.event} className="border-t border-line-1">
                  <td className="py-2.5 pl-5 font-mono font-semibold">{x.event}</td>
                  <td className="py-2.5 pr-3">
                    {formatName(x.format_peta)}
                  </td>
                  <td className="py-2.5 pr-3">
                    {x.topik_peta}
                  </td>
                  <td className="py-2.5 pr-3 text-ink-2">{x.judul_kerja}</td>
                  <td className="py-2.5 text-right font-mono tnum">{x.hits_m1_terstruktur}</td>
                  <td className="py-2.5 text-right font-mono tnum">{x.hits_dari_deskripsi}</td>
                  <td className="py-2.5 pr-5 text-right font-mono tnum">{x.hits_frekuensi}</td>
                </tr>
              ))}
              <tr className="border-t-2 border-line-2 font-bold">
                <td className="py-2.5 pl-5" colSpan={4}>
                  Total dari {rp.length * 20} posisi
                </td>
                <td className="py-2.5 text-right font-mono tnum">{sum('hits_m1_terstruktur')}</td>
                <td className="py-2.5 text-right font-mono tnum">{sum('hits_dari_deskripsi')}</td>
                <td className="py-2.5 pr-5 text-right font-mono tnum">{sum('hits_frekuensi')}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="mt-3 max-w-[72ch] text-[0.9rem] leading-relaxed text-ink-3">
          Selisih “Judul asli” dan “Dari deskripsi” berasal dari judul: deskripsi memakai nama topik, bukan judul event yang sebenarnya.
          Bila judul ditulis dalam tanda kutip pada deskripsi, hasilnya {sum('hits_deskripsi_berjudul')}.
        </p>
      </section>
    </div>
  )
}
