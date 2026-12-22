import { Loader2, Play, RefreshCw, Wifi, WifiOff } from 'lucide-react'
import type { ApiState, DemoBundle } from '../lib/types'
import { EXAMPLES, POLICY_LABELS, STATUS_META } from '../lib/meta'
import { cx } from '../lib/format'

export type View = 'rekomendasi' | 'evaluasi' | 'korpus'
const VIEWS: { id: View; label: string; short: string }[] = [
  { id: 'rekomendasi', label: 'Rekomendasi', short: 'Rekomendasi' },
  { id: 'evaluasi', label: 'Evaluasi', short: 'Evaluasi' },
  { id: 'korpus', label: 'Korpus & kontrak', short: 'Korpus' },
]

export function BrandMark() {
  return (
    <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden>
      <rect width="32" height="32" rx="7" fill="#22324f" />
      <path d="M5 19h22" stroke="#00957F" strokeWidth="3" strokeLinecap="round" />
      <path d="M16 19h11" stroke="#2F5FD0" strokeWidth="3" strokeLinecap="round" />
      <circle cx="8.5" cy="19" r="3.4" fill="#fff" stroke="#00957F" strokeWidth="2.2" />
      <circle cx="16" cy="19" r="3.4" fill="#fff" stroke="#B87700" strokeWidth="2.2" />
      <circle cx="23.5" cy="19" r="3.4" fill="#fff" stroke="#2F5FD0" strokeWidth="2.2" />
      <path d="M8 10.5h16" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" opacity=".5" />
    </svg>
  )
}

export function TopBar({ view, onView, api, onRetry }: { view: View; onView: (v: View) => void; api: ApiState; onRetry: () => void }) {
  return (
    <header className="sticky top-0 z-40 bg-ink text-white">
      <div className="mx-auto flex max-w-[1680px] flex-wrap items-center gap-x-4 px-4 sm:h-[60px] sm:flex-nowrap sm:px-6">
        <a href="#rekomendasi" onClick={() => onView('rekomendasi')} className="flex h-[52px] items-center gap-2.5 rounded-md sm:h-auto">
          <BrandMark />
          <span className="block leading-tight">
            <span className="block text-[1.05rem] font-extrabold tracking-[-0.01em] whitespace-nowrap">Audience Fit</span>
            <span className="hidden text-[0.72rem] text-[#b8c3d6] md:block">Studi kasus Telkom AI Connect · Arkavidia 11.0 · Milestone 2</span>
          </span>
        </a>
        <nav className="order-last flex h-10 w-full min-w-0 items-stretch gap-0.5 overflow-x-auto border-t border-[#22324f] sm:order-none sm:ml-6 sm:h-full sm:w-auto sm:gap-1 sm:border-t-0" aria-label="Halaman">
          {VIEWS.map((v) => (
            <a
              key={v.id}
              href={`#${v.id}`}
              onClick={() => onView(v.id)}
              aria-current={view === v.id ? 'page' : undefined}
              className={cx(
                'relative flex items-center px-2 text-[0.84rem] font-semibold whitespace-nowrap transition-colors sm:px-3 sm:text-[0.88rem]',
                view === v.id ? 'text-white' : 'text-[#b8c3d6] hover:text-white',
              )}
            >
              <span className="hidden lg:inline">{v.label}</span>
              <span className="lg:hidden">{v.label === v.short ? v.label : v.short}</span>
              {view === v.id && <span className="absolute inset-x-2 bottom-0 h-[3px] rounded-t bg-white" aria-hidden />}
            </a>
          ))}
        </nav>
        <ApiPill api={api} onRetry={onRetry} />
      </div>
    </header>
  )
}

function ApiPill({ api, onRetry }: { api: ApiState; onRetry: () => void }) {
  if (api.kind === 'connecting')
    return (
      <span className="ml-auto inline-flex items-center gap-2 rounded-full bg-[#22324f] px-3 py-1.5 text-[0.78rem] font-semibold">
        <Loader2 size={14} className="animate-spin" aria-hidden /> <span>Menghubungkan…</span>
      </span>
    )
  if (api.kind === 'live')
    return (
      <span
        className="ml-auto inline-flex shrink-0 items-center gap-2 rounded-full bg-[#22324f] px-3 py-1.5 text-[0.78rem] font-semibold ring-1 ring-[#3b4d6e]"
        title={`${api.health.model} · ${api.health.embed_model} · paket ${api.health.bundle_sha256}`}
      >
        <span className="h-2 w-2 rounded-full bg-[#4fd08f]" aria-hidden />
        <Wifi size={14} aria-hidden /> <span>API langsung</span>
        <span className="hidden font-mono text-[#b8c3d6] md:inline">{api.health.index_version}</span>
      </span>
    )
  return (
    <button
      type="button"
      onClick={onRetry}
      title={api.reason}
      className="ml-auto inline-flex items-center gap-2 rounded-full bg-[#22324f] px-3 py-1.5 text-[0.78rem] font-semibold text-[#d5dceb] hover:bg-[#2d3f60]"
    >
      <WifiOff size={14} aria-hidden /> <span>Demo offline</span>
      <RefreshCw size={13} aria-hidden />
    </button>
  )
}

export interface FormState {
  description: string
  topK: string
  policy: 'flag' | 'filter' | 'ignore'
  useLlm: boolean
}

export function InputPanel({
  form,
  setForm,
  onRun,
  running,
  api,
  bundle,
  activeScenario,
  onScenario,
  onRetry,
}: {
  form: FormState
  setForm: (f: FormState) => void
  onRun: () => void
  running: boolean
  api: ApiState
  bundle: DemoBundle | null
  activeScenario?: string
  onScenario: (id: string) => void
  onRetry: () => void
}) {
  const live = api.kind === 'live'
  const llmAvailable = live && api.health.llm_available
  const provider = live ? (api.health.llm_provider ?? 'Claude') : 'LLM'
  const tooShort = form.description.trim().length < 5
  const k = form.topK === '' ? null : Number(form.topK)
  const badK = k !== null && (!Number.isInteger(k) || k < 1 || k > 100)
  return (
    <div className="flex flex-col gap-4 lg:gap-6">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (live && !tooShort && !badK && !running) onRun()
        }}
      >
        <label htmlFor="desc" className="label-caps">
          Deskripsi target event
        </label>
        <textarea
          id="desc"
          value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) (e.currentTarget.form as HTMLFormElement).requestSubmit()
          }}
          rows={4}
          maxLength={2000}
          placeholder="Contoh: Workshop AI coding di Bandung pada 20 Februari 2027 untuk developer, kuota 25 undangan."
          className="mt-2 h-[104px] w-full resize-y rounded-[10px] lg:h-auto border-[1.5px] border-line-2 bg-paper px-3.5 py-3 text-[0.98rem] leading-relaxed text-ink placeholder:text-ink-4 hover:border-ink-4 focus:border-ink focus:outline-none"
        />
        <p className="mt-1.5 hidden text-[0.78rem] leading-snug text-ink-3 lg:block">Tulis format, topik, tanggal, lokasi, atau kuota bila ada. Ctrl + Enter untuk menjalankan.</p>

        <div className="mt-3 grid grid-cols-[96px_minmax(0,1fr)] gap-3 lg:mt-4">
          <div>
            <label htmlFor="topk" className="text-[0.8rem] font-bold text-ink-2">
              Kuota
            </label>
            <input
              id="topk"
              type="number"
              min={1}
              max={100}
              inputMode="numeric"
              value={form.topK}
              placeholder="20"
              onChange={(e) => setForm({ ...form, topK: e.target.value })}
              aria-invalid={badK}
              className={cx(
                'mt-1 h-10 w-full rounded-lg border-[1.5px] bg-paper px-3 font-mono text-[0.92rem] tnum focus:border-ink focus:outline-none',
                badK ? 'border-stop' : 'border-line-2',
              )}
            />
          </div>
          <fieldset>
            <legend className="text-[0.8rem] font-bold text-ink-2">Kebijakan lokasi</legend>
            <div className="mt-1 grid h-10 grid-cols-3 rounded-lg border-[1.5px] border-line-2 bg-paper p-[3px]">
              {(Object.keys(POLICY_LABELS) as FormState['policy'][]).map((p) => (
                <label
                  key={p}
                  title={POLICY_LABELS[p].detail}
                  className={cx(
                    'flex cursor-pointer items-center justify-center rounded-md text-[0.8rem] font-semibold transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-st-model',
                    form.policy === p ? 'bg-ink text-white' : 'text-ink-2 hover:bg-ground',
                  )}
                >
                  <input type="radio" name="policy" value={p} checked={form.policy === p} onChange={() => setForm({ ...form, policy: p })} className="sr-only" />
                  {POLICY_LABELS[p].name}
                </label>
              ))}
            </div>
          </fieldset>
        </div>
        {badK && <p className="mt-1.5 text-[0.78rem] font-semibold text-stop">Kuota harus bilangan bulat 1–100.</p>}

        <label className={cx('mt-4 items-center gap-2.5 text-[0.86rem]', llmAvailable ? 'flex' : 'hidden lg:flex', !llmAvailable && 'text-ink-4')}>
          <input
            type="checkbox"
            checked={form.useLlm && llmAvailable}
            disabled={!llmAvailable}
            onChange={(e) => setForm({ ...form, useLlm: e.target.checked })}
            className="h-4 w-4 accent-[#15233b]"
          />
          <span>
            Susun penjelasan dengan {provider}
            <span className="block text-[0.76rem] text-ink-3">
              {llmAvailable ? 'Hanya teks penjelasan; skor tetap dari model M1.' : `Tidak aktif: ${(live && api.health.llm_key_name) || 'API key'} belum diatur di server. Penjelasan memakai template.`}
            </span>
          </span>
        </label>

        <button
          type="submit"
          disabled={!live || tooShort || badK || running}
          className="mt-4 flex h-12 w-full items-center lg:mt-5 justify-center gap-2 rounded-[10px] bg-ink text-[1rem] font-extrabold text-white transition-[background-color,transform] hover:bg-ink-2 active:scale-[.99] disabled:cursor-not-allowed disabled:bg-line-2 disabled:text-ink-3"
        >
          {running ? <Loader2 size={18} className="animate-spin" aria-hidden /> : <Play size={17} aria-hidden />}
          {running ? 'Menjalankan pipeline…' : 'Cari kandidat'}
        </button>
        {!live && (
          <p className="mt-2 rounded-lg bg-rail px-3 py-2 text-[0.8rem] leading-snug text-ink-2">
            {api.kind === 'connecting' ? (
              'Menghubungkan ke API. Panggilan pertama setelah lama tidak dipakai perlu memuat model (± 10–30 detik).'
            ) : (
              <>
                API tidak terhubung, jadi deskripsi baru belum dapat dijalankan. Pilih skenario tersimpan di bawah, atau{' '}
                <button type="button" onClick={onRetry} className="font-bold underline underline-offset-2">
                  coba hubungkan
                </button>
                .
              </>
            )}
          </p>
        )}
        {live && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {EXAMPLES.map((ex, i) => (
              <button
                key={ex}
                type="button"
                onClick={() => setForm({ ...form, description: ex })}
                className="rounded-md border border-line-1 bg-paper px-2 py-1 text-[0.76rem] font-semibold text-ink-3 hover:border-line-2 hover:text-ink"
                title={ex}
              >
                Contoh {i + 1}
              </button>
            ))}
          </div>
        )}
      </form>

      <div>
        <p className="label-caps">Skenario evaluasi tersimpan</p>
        <p className="mt-1 hidden text-[0.78rem] leading-snug text-ink-3 lg:block">Hasil eksekusi notebook, dapat dibuka tanpa backend.</p>
        <ul className="-mx-4 mt-2 flex gap-1.5 overflow-x-auto px-4 pb-1 lg:mx-0 lg:mt-2.5 lg:block lg:space-y-1.5 lg:overflow-visible lg:px-0 lg:pb-0">
          {bundle?.scenarios.map((s) => {
            const on = activeScenario === s.id
            const st = STATUS_META[s.result.status]
            return (
              <li key={s.id} className="shrink-0 lg:shrink">
                <button
                  type="button"
                  onClick={() => onScenario(s.id)}
                  aria-pressed={on}
                  className={cx(
                    'flex w-full items-center gap-2 rounded-[10px] border bg-paper px-3 py-2 text-left transition-colors lg:grid lg:grid-cols-[46px_minmax(0,1fr)_12px] lg:py-2.5',
                    on ? 'border-ink shadow-[inset_0_0_0_1px_var(--color-ink)]' : 'border-line-1 hover:border-line-2',
                  )}
                >
                  <span className="font-mono text-[0.78rem] font-semibold text-ink-3">{s.id}</span>
                  <span className="hidden truncate text-[0.86rem] font-semibold lg:block" title={s.name}>
                    {s.id === 'DEMO' ? 'Demo: workshop AI coding' : s.name}
                  </span>
                  <span className="h-2.5 w-2.5 rounded-full" style={{ background: st.color }} title={st.label} aria-label={st.label} />
                </button>
              </li>
            )
          }) ??
            Array.from({ length: 6 }).map((_, i) => (
              <li key={i} className="skeleton h-[42px] w-16 shrink-0 lg:w-auto" />
            ))}
        </ul>
      </div>

      <p className="hidden border-t border-line-1 pt-4 text-[0.76rem] lg:block leading-relaxed text-ink-3">
        Data peserta bersifat <strong>sintetis</strong> (ID G0001…). Keputusan akhir untuk mengundang tetap pada tim penyelenggara.
      </p>
    </div>
  )
}
