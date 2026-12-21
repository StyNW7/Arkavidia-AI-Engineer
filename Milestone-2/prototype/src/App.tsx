import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ApiState, Chunk, DemoBundle, ShownResult } from './lib/types'
import { explainError, fetchHealth, loadBundle, loadChunks, recommend } from './lib/api'
import { InputPanel, TopBar, type FormState, type View } from './components/Shell'
import { ChunkContext, type ChunkRequest } from './lib/chunkContext'
import { ChunkDrawer } from './components/ChunkDrawer'
import { RecommendView } from './views/RecommendView'
import { EvaluationView } from './views/EvaluationView'
import { CorpusView } from './views/CorpusView'

const VIEW_IDS: View[] = ['rekomendasi', 'evaluasi', 'korpus']
const viewFromHash = (): View => {
  const h = window.location.hash.replace('#', '') as View
  return VIEW_IDS.includes(h) ? h : 'rekomendasi'
}

export default function App() {
  const [view, setView] = useState<View>(viewFromHash)
  const [bundle, setBundle] = useState<DemoBundle | null>(null)
  const [bundleError, setBundleError] = useState<string | null>(null)
  const [chunks, setChunks] = useState<Chunk[]>([])
  const [api, setApi] = useState<ApiState>({ kind: 'connecting' })
  const [shown, setShown] = useState<ShownResult | null>(null)
  const [form, setForm] = useState<FormState>({ description: '', topK: '', policy: 'flag', useLlm: true })
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<{ title: string; detail: string } | null>(null)
  const [chunkReq, setChunkReq] = useState<ChunkRequest | null>(null)

  useEffect(() => {
    window.scrollTo({ top: 0 })
  }, [view])

  const chunkMap = useMemo(() => new Map(chunks.map((c) => [c.chunk_id, c])), [chunks])

  const probe = useCallback(() => {
    fetchHealth()
      .then((health) => setApi({ kind: 'live', health }))
      .catch((err) => setApi({ kind: 'offline', reason: explainError(err).detail }))
  }, [])
  const connect = useCallback(() => {
    setApi({ kind: 'connecting' })
    probe()
  }, [probe])

  const openScenario = useCallback(
    (id: string, b: DemoBundle | null = bundle, navigate = true) => {
      const s = b?.scenarios.find((x) => x.id === id)
      if (!s) return
      setShown({ result: s.result, origin: 'scenario', scenarioId: id })
      setForm((f) => ({ ...f, description: s.result.input, topK: '' }))
      setError(null)
      if (!navigate) return
      setView('rekomendasi')
      if (window.location.hash !== '#rekomendasi') window.history.replaceState(null, '', '#rekomendasi')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    },
    [bundle],
  )

  useEffect(() => {
    loadBundle()
      .then((b) => {
        setBundle(b)
        openScenario('S1', b, false)
      })
      .catch((e) => setBundleError(String(e.message ?? e)))
    loadChunks().then(setChunks)
    probe()
    const onHash = () => setView(viewFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const run = useCallback(
    async (description = form.description) => {
      setRunning(true)
      setError(null)
      setView('rekomendasi')
      try {
        const result = await recommend({
          description,
          top_k: form.topK === '' ? undefined : Number(form.topK),
          location_policy: form.policy,
          use_llm: api.kind === 'live' && api.health.llm_available ? form.useLlm : false,
        })
        setShown({ result, origin: 'live' })
        window.scrollTo({ top: 0, behavior: 'smooth' })
      } catch (err) {
        const e = explainError(err)
        setError(e)
        if (e.title === 'Backend tidak terhubung') setApi({ kind: 'offline', reason: e.detail })
      } finally {
        setRunning(false)
      }
    },
    [form, api],
  )

  const refine = (addition: string) => {
    const base = (shown?.result.input ?? form.description).trim()
    const next = `${base.replace(/\s*Format acara:[^.]*\.?$/, '')} ${addition}`.trim()
    setForm((f) => ({ ...f, description: next }))
    void run(next)
  }

  return (
    <ChunkContext.Provider value={setChunkReq}>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-paper focus:px-3 focus:py-2">
        Lewati ke konten
      </a>
      <TopBar view={view} onView={setView} api={api} onRetry={connect} />

      {bundleError ? (
        <div className="mx-auto mt-16 max-w-xl panel p-8">
          <h1 className="text-xl font-extrabold">Data demo belum tersedia</h1>
          <p className="mt-2 text-ink-2">{bundleError}</p>
        </div>
      ) : view === 'rekomendasi' ? (
        <div className="mx-auto grid max-w-[1680px] grid-cols-[minmax(0,1fr)] gap-6 px-4 sm:px-6 lg:grid-cols-[360px_minmax(0,1fr)]">
          <aside className="pt-5 lg:sticky lg:top-[60px] lg:-ml-6 lg:h-[calc(100dvh-60px)] lg:overflow-y-auto lg:border-r lg:border-line-1 lg:bg-rail lg:pr-5 lg:pb-6 lg:pl-6" aria-label="Masukan">
            <InputPanel
              form={form}
              setForm={setForm}
              onRun={() => void run()}
              running={running}
              api={api}
              bundle={bundle}
              activeScenario={shown?.origin === 'scenario' ? shown.scenarioId : undefined}
              onScenario={(id) => openScenario(id)}
              onRetry={connect}
            />
          </aside>
          <main id="main" className="min-w-0">
            <RecommendView
              shown={shown}
              running={running}
              error={error}
              onDismissError={() => setError(null)}
              canRefine={api.kind === 'live' && !running}
              onRefine={refine}
            />
          </main>
        </div>
      ) : (
        <main id="main" className="px-4 pt-8 sm:px-6">
          {!bundle ? (
            <div className="mx-auto max-w-[1280px] space-y-3">
              <div className="skeleton h-8 w-1/3" />
              <div className="skeleton h-64 w-full" />
            </div>
          ) : view === 'evaluasi' ? (
            <EvaluationView bundle={bundle} onOpenScenario={(id) => openScenario(id)} />
          ) : (
            <CorpusView bundle={bundle} chunks={chunks} />
          )}
        </main>
      )}

      <footer className="border-t border-line-1 px-6 py-5 text-center text-[0.78rem] text-ink-3">
        Prototype Milestone 2 · AI-Powered Audience Fit · data peserta sintetis · skor dan urutan hanya dari model Milestone 1
      </footer>

      <ChunkDrawer req={chunkReq} chunks={chunkMap} onClose={() => setChunkReq(null)} />
    </ChunkContext.Provider>
  )
}
