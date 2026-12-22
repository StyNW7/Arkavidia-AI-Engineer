import { useEffect, useState } from 'react'
import type { RecommendResult } from '../lib/types'
import { STAGES, STATUS_META, type StageId } from '../lib/meta'
import { formatName, scoringOf } from '../lib/text'
import { cx } from '../lib/format'

type Health = 'ok' | 'stop' | 'idle'
interface Station {
  id: StageId
  metric: string
  health: Health
}

function stationsFor(r: RecommendResult): Station[] {
  const supported = new Set(Object.values(r.retrieval).flatMap((b) => b.rows.filter((x) => x.supported).map((x) => x.chunk_id)))
  const filled = Object.values(r.target.fields).filter((f) => f.source !== 'tidak_diketahui').length
  const sc = scoringOf(r)
  const format = r.model_input.event_format
  return [
    { id: 'desc', metric: STATUS_META[r.status].label, health: 'ok' },
    { id: 'retr', metric: `${supported.size} rujukan`, health: 'ok' },
    { id: 'map', metric: `${filled} karakteristik`, health: 'ok' },
    { id: 'model', metric: format ? formatName(format).split(' / ')[0] : 'Pilih format', health: format ? 'ok' : 'stop' },
    { id: 'rank', metric: `${sc.n_shown} dari ${sc.n_candidates}`, health: sc.provisional ? 'stop' : 'ok' },
    { id: 'expl', metric: `${r.explanation.candidates.length} alasan`, health: 'ok' },
  ]
}

const SHORT: Record<StageId, string> = { desc: 'Teks', retr: 'Rujukan', map: 'Peta', model: 'Input', rank: 'Ranking', expl: 'Alasan' }

/** Jalur pipeline: satu stasiun per tahap. Klik stasiun untuk melompat ke bagiannya. */
export function RouteStrip({ result, runKey, loading }: { result: RecommendResult | null; runKey: string; loading?: boolean }) {
  const stations: Station[] = result
    ? stationsFor(result)
    : (['desc', 'retr', 'map', 'model', 'rank', 'expl'] as StageId[]).map((id) => ({ id, metric: '…', health: 'idle' as Health }))
  const active = useActiveSection(runKey)
  const provisional = stations[4].health === 'stop'

  return (
    <nav aria-label="Tahapan pipeline" className="panel relative overflow-hidden px-3 pt-5 pb-4 sm:px-6">
      <ol key={runKey} className="relative grid grid-cols-6">
        {/* Satu lapisan rel utuh di bawah stasiun: 12 setengah-kolom; tiap ruas antar-stasiun berwarna tahap tujuannya. */}
        <div aria-hidden className={cx('pointer-events-none absolute inset-x-0 top-[13px] flex h-[7px]', !loading && result && 'route-draw')}>
          {Array.from({ length: 12 }).map((_, j) => {
            const to = Math.ceil(j / 2) // setengah kiri stasiun k & setengah kanan stasiun k-1 menuju stasiun k
            if (j === 0 || j === 11) return <span key={j} className="flex-1" />
            const color = STAGES[stations[to].id].color
            const dashed = provisional && stations[to].id === 'rank'
            return (
              <span
                key={j}
                className="-mx-px flex-1"
                style={{
                  background: loading
                    ? 'var(--color-line-1)'
                    : dashed
                      ? `repeating-linear-gradient(90deg, ${color} 0 9px, transparent 9px 15px)`
                      : color,
                }}
              />
            )
          })}
        </div>
        {stations.map((st, i) => {
          const s = STAGES[st.id]
          const isActive = active === st.id
          return (
            <li key={st.id} className="relative flex flex-col items-center text-center">
              <a
                href={`#sec-${st.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  document.getElementById(`sec-${st.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                }}
                className="group relative z-10 flex flex-col items-center rounded-lg px-1 outline-offset-4"
                aria-current={isActive ? 'step' : undefined}
              >
                <span
                  className={cx('relative block h-[33px] w-[33px] rounded-full border-[7px] transition-[background-color,transform] duration-200 group-hover:scale-110', result && !loading && 'station-in', loading && 'pulse-dot')}
                  style={{
                    borderColor: loading ? 'var(--color-line-2)' : s.color,
                    background: isActive ? s.color : '#fff',
                    animationDelay: `${i * 60}ms`,
                  }}
                >
                  {st.health === 'stop' && !loading && (
                    <span className="absolute -top-2 -right-2.5 h-[15px] w-[15px] rounded-full bg-stop shadow-[0_0_0_2.5px_#fff]" aria-hidden />
                  )}
                </span>
                <span className="mt-2 text-[0.72rem] leading-tight font-extrabold sm:hidden">{SHORT[st.id]}</span>
                <span className="mt-2 hidden text-[0.86rem] leading-tight font-extrabold sm:block">{s.name}</span>
                <span className="mt-0.5 hidden text-[0.78rem] leading-tight text-ink-3 sm:block tnum">{st.metric}</span>
                {st.health === 'stop' && <span className="sr-only"> (perlu klarifikasi)</span>}
              </a>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

/** Tahap yang sedang terlihat (untuk mengisi stasiun aktif). */
function useActiveSection(runKey: string): StageId | null {
  const [active, setActive] = useState<StageId | null>(null)
  useEffect(() => {
    const ids: StageId[] = ['desc', 'retr', 'map', 'model', 'rank', 'expl']
    const els = ids.map((id) => document.getElementById(`sec-${id}`)).filter(Boolean) as HTMLElement[]
    if (!els.length) return
    const seen = new Map<string, number>()
    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => seen.set(e.target.id, e.isIntersecting ? e.intersectionRatio : 0))
        let best: string | null = null
        let bestRatio = 0
        for (const id of ids) {
          const v = seen.get(`sec-${id}`) ?? 0
          if (v > bestRatio) {
            bestRatio = v
            best = id
          }
        }
        setActive(best as StageId | null)
      },
      { threshold: [0, 0.15, 0.3, 0.5, 0.75, 1], rootMargin: '-140px 0px -35% 0px' },
    )
    els.forEach((el) => obs.observe(el))
    return () => obs.disconnect()
  }, [runKey])
  return active
}
