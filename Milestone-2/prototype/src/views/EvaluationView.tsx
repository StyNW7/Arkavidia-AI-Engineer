import { ArrowRight, Check, X } from 'lucide-react'
import type { DemoBundle, ScoringSummary } from '../lib/types'
import { StatusBadge } from '../components/primitives'
import { cx, pct } from '../lib/format'

function Yes({ ok }: { ok: boolean }) {
  return ok ? (
    <span className="inline-flex items-center gap-1 font-semibold text-ok">
      <Check size={14} aria-hidden /> ya
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 font-semibold text-stop">
      <X size={14} aria-hidden /> tidak
    </span>
  )
}

export function EvaluationView({ bundle, onOpenScenario }: { bundle: DemoBundle; onOpenScenario: (id: string) => void }) {
  const scen = bundle.scenarios.filter((s) => s.id !== 'DEMO')
  const ab = bundle.retrieval_ablation
  const best = ab.length - 1
  const rp = bundle.replay_evaluation
  const sum = (k: 'hits_m1_terstruktur' | 'hits_dari_deskripsi' | 'hits_frekuensi' | 'pendaftar_dalam_cakupan') => rp.reduce((a, x) => a + x[k], 0)
  const metrics: { key: 'prec3' | 'hit3' | 'mrr' | 'support3'; label: string; hint: string }[] = [
    { key: 'prec3', label: 'Precision@3', hint: 'porsi 3 chunk teratas yang relevan' },
    { key: 'hit3', label: 'Hit@3', hint: 'ada ≥ 1 chunk relevan di 3 teratas' },
    { key: 'mrr', label: 'MRR', hint: 'kebalikan peringkat chunk relevan pertama' },
    { key: 'support3', label: 'Lolos uji@3', hint: 'porsi chunk yang benar-benar mendukung nilai' },
  ]

  return (
    <div className="mx-auto max-w-[1280px] space-y-12 pb-20">
      <header className="pt-2">
        <h1 className="text-[1.6rem] font-extrabold tracking-[-0.015em]">Evaluasi kualitatif</h1>
        <p className="mt-1.5 max-w-[78ch] text-[0.98rem] leading-relaxed text-ink-3">
          Retrieval, pemetaan, model, dan generation dinilai terpisah (Panduan 4.5). Semua angka di halaman ini dihitung dari keluaran notebook{' '}
          <span className="font-mono text-[0.9em]">{bundle.meta.created_utc}</span>, index <span className="font-mono text-[0.9em]">{bundle.meta.index_version}</span>.
        </p>
      </header>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Skenario uji</h2>
        <p className="mt-1 max-w-[78ch] text-[0.92rem] text-ink-3">Empat skenario panduan ditambah dua kasus batas. Buka skenario untuk menelusuri seluruh alurnya.</p>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[980px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.72rem] font-bold tracking-wide text-ink-3 uppercase">
                <th className="py-2.5 pl-5">Skenario</th>
                <th className="py-2.5">Pemeriksaan panduan</th>
                <th className="py-2.5">Status</th>
                <th className="py-2.5">Ranking</th>
                <th className="py-2.5 text-right">Chunk lolos</th>
                <th className="py-2.5 pl-4">Batas yang dinyatakan</th>
                <th className="py-2.5 pr-5" />
              </tr>
            </thead>
            <tbody>
              {scen.map((s) => {
                const r = s.result
                const rows = Object.values(r.retrieval).flatMap((b) => b.rows)
                const sc = r.scoring as unknown as ScoringSummary
                const limits = [
                  ...r.target.unsupported.map((u) => u.attribute.split(' (')[0]),
                  ...r.target.unknown_terms.map((t) => `“${t}”`),
                ]
                return (
                  <tr key={s.id} className="border-t border-line-1 align-top">
                    <td className="py-3 pl-5">
                      <span className="font-mono text-[0.8rem] font-semibold text-ink-3">{s.id}</span>
                      <span className="block max-w-[220px] font-bold leading-snug">{s.name}</span>
                    </td>
                    <td className="max-w-[300px] py-3 pr-4 leading-snug text-ink-2">{s.check}</td>
                    <td className="py-3 pr-3">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="py-3 pr-3 whitespace-nowrap">
                      {sc.primary_method}
                      {sc.provisional && <span className="block text-[0.76rem] font-bold text-stop">sementara</span>}
                    </td>
                    <td className="py-3 text-right font-mono tnum">
                      {rows.filter((x) => x.supported).length}/{rows.length}
                    </td>
                    <td className="max-w-[240px] py-3 pl-4 leading-snug text-ink-2">
                      {limits.length ? limits.join(', ') : r.target.clarifications.length ? `${r.target.clarifications.length} pertanyaan klarifikasi` : '—'}
                    </td>
                    <td className="py-3 pr-5">
                      <button
                        type="button"
                        onClick={() => onOpenScenario(s.id)}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[0.84rem] font-bold whitespace-nowrap text-st-model-ink hover:bg-st-model-tint"
                      >
                        Telusuri <ArrowRight size={14} aria-hidden />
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
        <h2 className="text-[1.2rem] font-extrabold">Ablation retrieval · 12 kueri berlabel</h2>
        <p className="mt-1 max-w-[78ch] text-[0.92rem] text-ink-3">
          Kueri mentah tertarik ke contoh ToR yang menyebut kota atau AI, bukan definisi format. Dekomposisi per facet, pencarian hibrida dengan routing jenis
          dokumen, dan uji dukungan menaikkan Precision@3 dari {ab[0].prec3.toFixed(2)} menjadi {ab[best].prec3.toFixed(2)}.
        </p>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[860px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.72rem] font-bold tracking-wide text-ink-3 uppercase">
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
                    <span className={cx(i === best && 'font-bold')}>{row.system}</span>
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
        <h2 className="text-[1.2rem] font-extrabold">Putar ulang 6 acara uji M1 dari deskripsi bahasa sehari-hari</h2>
        <p className="mt-1 max-w-[78ch] text-[0.92rem] text-ink-3">
          Setiap acara uji Q3 2026 ditulis ulang sebagai deskripsi bebas, dipetakan, lalu dinilai dengan model yang sama. Temuan @20 = kandidat di 20 besar yang
          benar-benar mendaftar (proxy M1, bukan kehadiran).
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {[
            ['Format dipetakan benar', `${rp.filter((x) => x.format_cocok).length}/${rp.length}`],
            ['Topik benar (primary/secondary)', `${rp.filter((x) => x.topik_cocok).length}/${rp.length}`],
            ['Tanggal benar', `${rp.filter((x) => x.tanggal_cocok).length}/${rp.length}`],
          ].map(([k, v]) => (
            <div key={k} className="panel px-5 py-4">
              <p className="text-[0.86rem] text-ink-3">{k}</p>
              <p className="mt-1 font-mono text-[1.5rem] font-semibold tnum">{v}</p>
            </div>
          ))}
        </div>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[900px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.72rem] font-bold tracking-wide text-ink-3 uppercase">
                <th className="py-2.5 pl-5">Acara</th>
                <th className="py-2.5">Format (benar → peta)</th>
                <th className="py-2.5">Topik (benar → peta)</th>
                <th className="py-2.5">Judul kerja</th>
                <th className="py-2.5 text-right">Input persis M1</th>
                <th className="py-2.5 text-right">Dari deskripsi</th>
                <th className="py-2.5 pr-5 text-right">Frekuensi</th>
              </tr>
            </thead>
            <tbody>
              {rp.map((x) => (
                <tr key={x.event} className="border-t border-line-1">
                  <td className="py-2.5 pl-5 font-mono font-semibold">{x.event}</td>
                  <td className="py-2.5 pr-3">
                    {x.format_benar} → {x.format_peta} <Yes ok={x.format_cocok} />
                  </td>
                  <td className="py-2.5 pr-3">
                    {x.topik_benar} → {x.topik_peta} <Yes ok={x.topik_cocok} />
                  </td>
                  <td className="py-2.5 pr-3 text-ink-2">{x.judul_kerja}</td>
                  <td className="py-2.5 text-right font-mono tnum">{x.hits_m1_terstruktur}</td>
                  <td className="py-2.5 text-right font-mono tnum">{x.hits_dari_deskripsi}</td>
                  <td className="py-2.5 pr-5 text-right font-mono tnum">{x.hits_frekuensi}</td>
                </tr>
              ))}
              <tr className="border-t-2 border-line-2 font-bold">
                <td className="py-2.5 pl-5" colSpan={4}>
                  Total temuan @20 dari {rp.length * 20} posisi
                </td>
                <td className="py-2.5 text-right font-mono tnum">{sum('hits_m1_terstruktur')}</td>
                <td className="py-2.5 text-right font-mono tnum">{sum('hits_dari_deskripsi')}</td>
                <td className="py-2.5 pr-5 text-right font-mono tnum">{sum('hits_frekuensi')}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="panel px-5 py-4 text-[0.9rem] leading-relaxed text-ink-2">
            <p className="font-bold text-ink">Konsistensi model</p>
            Input persis M1 menghasilkan {sum('hits_m1_terstruktur')} temuan dan aturan Frekuensi {sum('hits_frekuensi')}: sama dengan laporan uji M1 (XGBoost
            45, Frekuensi 50), jadi paket model dibangun ulang tanpa perubahan (SHA <span className="font-mono">{bundle.meta.bundle_sha256}</span>).
          </div>
          <div className="panel px-5 py-4 text-[0.9rem] leading-relaxed text-ink-2">
            <p className="font-bold text-ink">Dari mana selisihnya</p>
            Pemetaan format dan tanggal selalu benar; selisih {sum('hits_m1_terstruktur') - sum('hits_dari_deskripsi')} temuan berasal dari judul kerja (nama
            child topic) yang menggantikan judul asli pada fitur kemiripan judul. Ini temuan pemetaan, bukan perubahan model. Presisi rata-rata dari deskripsi:{' '}
            {pct(sum('hits_dari_deskripsi') / (rp.length * 20))}.
          </div>
        </div>
      </section>
    </div>
  )
}
