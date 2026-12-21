import { useState } from 'react'
import { AlertOctagon, X } from 'lucide-react'
import type { ShownResult } from '../lib/types'
import { RouteStrip } from '../components/RouteStrip'
import { DescriptionSection, MappingSection, ModelInputSection, RetrievalSection } from '../components/EvidenceSections'
import { RankingSection } from '../components/RankingSection'
import { ExplanationSection } from '../components/ExplanationSection'

export function RecommendView({
  shown,
  running,
  error,
  onDismissError,
  canRefine,
  onRefine,
}: {
  shown: ShownResult | null
  running: boolean
  error: { title: string; detail: string } | null
  onDismissError: () => void
  canRefine: boolean
  onRefine: (addition: string) => void
}) {
  const r = shown?.result ?? null
  const runKey = r ? r.run_id : 'empty'
  // Kandidat terpilih dibagi antara ringkasan, tabel ranking, dan penjelasan; kembali ke #1 saat hasil berganti.
  const [picked, setPicked] = useState<{ run: string; pid: string } | null>(null)
  const sel = picked && picked.run === runKey ? picked.pid : (r?.ranking[0]?.pid ?? '')
  const select = (pid: string, scroll = true) => {
    setPicked({ run: runKey, pid })
    if (scroll) document.getElementById('sec-rank')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  const origin =
    shown?.origin === 'live'
      ? `Hasil langsung dari API · ${new Date(r!.created_utc.replace(/(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})/, '$1-$2-$3T$4:$5:$6Z')).toLocaleString('id-ID')}`
      : `Hasil tersimpan notebook · skenario ${shown?.scenarioId}`

  return (
    <div className="min-w-0">
      <div className="z-30 -mx-4 lg:sticky lg:top-[60px] bg-ground/95 px-4 pt-4 pb-3 backdrop-blur-[2px] sm:-mx-6 sm:px-6">
        <RouteStrip result={r} runKey={runKey} loading={running} />
      </div>

      {error && (
        <div role="alert" className="mt-2 flex items-start gap-3 rounded-[12px] border border-[#f1c0bb] bg-stop-tint px-4 py-3">
          <AlertOctagon size={20} className="mt-0.5 shrink-0 text-stop" aria-hidden />
          <div className="min-w-0 flex-1">
            <p className="font-bold text-stop">{error.title}</p>
            <p className="mt-0.5 text-[0.9rem] leading-relaxed text-ink-2">{error.detail}</p>
          </div>
          <button type="button" onClick={onDismissError} className="rounded p-1 text-ink-3 hover:text-ink" aria-label="Tutup pesan">
            <X size={18} />
          </button>
        </div>
      )}

      {running ? (
        <div className="mt-4 space-y-4" aria-busy="true" aria-label="Menjalankan pipeline">
          <div className="panel space-y-3 p-6">
            <div className="skeleton h-5 w-3/4" />
            <div className="skeleton h-10 w-full" />
          </div>
          <div className="panel space-y-2 p-6">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="skeleton h-7 w-full" />
            ))}
          </div>
          <p className="text-center text-[0.86rem] text-ink-3">Retrieval → pemetaan → scoring M1 → penjelasan…</p>
        </div>
      ) : r ? (
        <div key={runKey} className="mt-4 space-y-10 pb-16">
          <DescriptionSection r={r} origin={origin} canRefine={canRefine} onRefine={onRefine} onSelect={select} />
          <RetrievalSection r={r} />
          <MappingSection r={r} />
          <ModelInputSection r={r} />
          <RankingSection r={r} sel={sel} setSel={(pid) => select(pid, false)} />
          <ExplanationSection r={r} onSelect={select} />
        </div>
      ) : (
        <div className="mt-4 panel p-8 text-ink-3">Memuat skenario…</div>
      )}
    </div>
  )
}
