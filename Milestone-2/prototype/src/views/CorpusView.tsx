import { useMemo, useState } from 'react'
import { Search } from 'lucide-react'
import type { Chunk, DemoBundle } from '../lib/types'
import { ChunkChip } from '../components/primitives'
import { STATUS_META } from '../lib/meta'
import { cx, shortDoc } from '../lib/format'

export function CorpusView({ bundle, chunks }: { bundle: DemoBundle; chunks: Chunk[] }) {
  const [q, setQ] = useState('')
  const [doc, setDoc] = useState('all')
  const [limit, setLimit] = useState(12)
  const perDoc = useMemo(() => {
    const m = new Map<string, number>()
    chunks.forEach((c) => m.set(c.doc_id, (m.get(c.doc_id) ?? 0) + 1))
    return m
  }, [chunks])
  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase()
    return chunks.filter(
      (c) =>
        (doc === 'all' || c.doc_id === doc) &&
        (!needle || c.text.toLowerCase().includes(needle) || c.section.toLowerCase().includes(needle) || c.chunk_id.toLowerCase().includes(needle)),
    )
  }, [chunks, q, doc])
  const tax = bundle.taxonomy
  const parents = useMemo(() => {
    const m = new Map<string, { name: string; children: typeof tax.children }>()
    tax.children.forEach((c) => {
      if (!m.has(c.parent_code)) m.set(c.parent_code, { name: c.parent, children: [] })
      m.get(c.parent_code)!.children.push(c)
    })
    return [...m.entries()]
  }, [tax])
  const eventsByTopic = useMemo(() => {
    const m = new Map<string, string[]>()
    tax.event_topics.forEach((e) => m.set(e.primary, [...(m.get(e.primary) ?? []), e.event]))
    return m
  }, [tax])

  return (
    <div className="mx-auto max-w-[1280px] space-y-12 pb-20">
      <header className="pt-2">
        <h1 className="text-[1.6rem] font-extrabold tracking-[-0.015em]">Korpus, taksonomi, dan kontrak</h1>
        <p className="mt-1.5 max-w-[78ch] text-[0.98rem] leading-relaxed text-ink-3">
          Sumber retrieval: 10 PDF Telkom AI Connect, diekstrak per halaman, dipecah per bagian (≤ 900 karakter, overlap satu kalimat), lalu diindeks dengan{' '}
          <span className="font-mono text-[0.9em]">{bundle.meta.embed_model}</span> (FAISS) dan BM25. Bagian logistik dan kontak tidak diindeks.
        </p>
      </header>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Inventaris dokumen</h2>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[900px] text-[0.88rem]">
            <thead>
              <tr className="text-left text-[0.72rem] font-bold tracking-wide text-ink-3 uppercase">
                <th className="py-2.5 pl-5">ID</th>
                <th className="py-2.5">Dokumen</th>
                <th className="py-2.5">Peran dalam prototype</th>
                <th className="py-2.5 text-right">Halaman</th>
                <th className="py-2.5 text-right">Chunk</th>
                <th className="py-2.5 pr-5 pl-4">Status</th>
              </tr>
            </thead>
            <tbody>
              {bundle.documents.map((d) => {
                const indexed = d.status === 'diindeks'
                return (
                  <tr key={d.doc_id} className="border-t border-line-1 align-top">
                    <td className="py-3 pl-5 font-mono font-semibold">{d.doc_id}</td>
                    <td className="py-3 pr-4">
                      <span className="font-bold">{d.title}</span>
                      <span className="block text-[0.8rem] text-ink-3">{d.group}</span>
                    </td>
                    <td className="max-w-[360px] py-3 pr-4 leading-snug text-ink-2">{d.role}</td>
                    <td className="py-3 text-right font-mono tnum">
                      {d.text_pages}/{d.pages}
                    </td>
                    <td className="py-3 text-right font-mono tnum">{perDoc.get(d.doc_id) ?? 0}</td>
                    <td className="py-3 pr-5 pl-4">
                      <span
                        className={cx('rounded px-1.5 py-0.5 text-[0.76rem] font-bold', indexed ? 'bg-ok-tint text-ok' : 'bg-rail text-ink-3')}
                      >
                        {indexed ? 'diindeks' : 'tanpa lapisan teks'}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-2 max-w-[90ch] text-[0.84rem] leading-relaxed text-ink-3">
          Versi slide company profile berupa gambar dan memuat angka skala program yang berbeda dari versi teks. Versi teks yang dipakai, dan angka skala
          program tidak disebut dalam penjelasan.
        </p>
      </section>

      <section>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <h2 className="text-[1.2rem] font-extrabold">Penjelajah chunk</h2>
            <p className="mt-1 text-[0.92rem] text-ink-3">
              {filtered.length} dari {chunks.length} chunk · klik ID untuk membaca teks lengkap.
            </p>
          </div>
          <div className="ml-auto flex flex-wrap gap-2">
            <label className="relative">
              <span className="sr-only">Cari teks chunk</span>
              <Search size={16} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-ink-4" aria-hidden />
              <input
                value={q}
                onChange={(e) => {
                  setQ(e.target.value)
                  setLimit(12)
                }}
                placeholder="Cari: workshop, Business Owner, lokasi…"
                className="h-10 w-[300px] rounded-lg border-[1.5px] border-line-2 bg-paper pr-3 pl-9 text-[0.9rem] focus:border-ink focus:outline-none"
              />
            </label>
            <select
              value={doc}
              onChange={(e) => {
                setDoc(e.target.value)
                setLimit(12)
              }}
              aria-label="Saring dokumen"
              className="h-10 rounded-lg border-[1.5px] border-line-2 bg-paper px-3 text-[0.9rem] focus:border-ink focus:outline-none"
            >
              <option value="all">Semua dokumen</option>
              {bundle.documents
                .filter((d) => perDoc.get(d.doc_id))
                .map((d) => (
                  <option key={d.doc_id} value={d.doc_id}>
                    {d.doc_id} · {shortDoc(d.title)}
                  </option>
                ))}
            </select>
          </div>
        </div>
        <ul className="panel mt-4 divide-y divide-line-1">
          {filtered.slice(0, limit).map((c) => (
            <li key={c.chunk_id} className="grid gap-x-4 gap-y-1 px-5 py-3 sm:grid-cols-[92px_minmax(0,1fr)]">
              <span>
                <ChunkChip id={c.chunk_id} />
              </span>
              <div className="min-w-0">
                <p className="text-[0.86rem] font-bold">
                  {shortDoc(c.doc_title)} <span className="font-normal text-ink-3">· {c.section} · hlm. {c.page_start === c.page_end ? c.page_start : `${c.page_start}–${c.page_end}`}</span>
                </p>
                <p className="mt-0.5 line-clamp-2 max-w-[110ch] text-[0.86rem] leading-relaxed text-ink-2">{c.text}</p>
              </div>
            </li>
          ))}
          {filtered.length > limit && (
            <li className="px-5 py-3 text-center">
              <button type="button" onClick={() => setLimit((n) => n + 24)} className="rounded-lg px-3 py-1.5 text-[0.88rem] font-bold text-st-retr-ink hover:bg-st-retr-tint">
                Tampilkan lebih banyak ({filtered.length - limit} lagi)
              </button>
            </li>
          )}
          {!filtered.length && <li className="px-5 py-8 text-center text-[0.9rem] text-ink-3">Tidak ada chunk yang memuat “{q}”. Coba kata lain atau pilih “Semua dokumen”.</li>}
        </ul>
      </section>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Event Topic Taxonomy</h2>
        <p className="mt-1 max-w-[78ch] text-[0.92rem] text-ink-3">
          {tax.children.length} child topic dalam {parents.length} parent, diverifikasi terhadap teks PDF. Kode acara historis menunjukkan primary topic-nya.
        </p>
        <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {parents.map(([code, p]) => (
            <div key={code} className="panel p-4">
              <p className="font-extrabold">
                <span className="mr-1.5 font-mono text-ink-3">{code}</span>
                {p.name}
              </p>
              <ul className="mt-2 space-y-1.5">
                {p.children.map((c) => (
                  <li key={c.code} className="text-[0.84rem] leading-snug" title={c.scope}>
                    <span className="mr-1.5 font-mono font-semibold text-ink-3">{c.code}</span>
                    {c.name}
                    {eventsByTopic.get(c.code)?.map((e) => (
                      <span key={e} className="ml-1.5 rounded bg-rail px-1 font-mono text-[0.72rem] text-ink-3">
                        {e}
                      </span>
                    ))}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="text-[1.2rem] font-extrabold">Kontrak input dan status (Panduan 4.1)</h2>
        <div className="panel mt-4 overflow-x-auto">
          <table className="w-full min-w-[980px] text-[0.86rem]">
            <thead>
              <tr className="text-left text-[0.72rem] font-bold tracking-wide text-ink-3 uppercase">
                <th className="py-2.5 pl-5">Karakteristik</th>
                <th className="py-2.5">Tipe & nilai</th>
                <th className="py-2.5">Dipakai model</th>
                <th className="py-2.5 pr-5">Bila tidak tersedia</th>
              </tr>
            </thead>
            <tbody>
              {bundle.contract.map((c) => (
                <tr key={c.field} className="border-t border-line-1 align-top">
                  <td className="py-3 pl-5 font-mono font-semibold">{c.field}</td>
                  <td className="max-w-[260px] py-3 pr-4 leading-snug">
                    <span className="font-semibold">{c.type}</span>
                    <span className="block text-ink-3">{c.values}</span>
                  </td>
                  <td className={cx('max-w-[280px] py-3 pr-4 leading-snug', c.model_use.startsWith('YA') ? 'font-semibold text-st-model-ink' : 'text-ink-2')}>
                    {c.model_use}
                  </td>
                  <td className="max-w-[360px] py-3 pr-5 leading-snug text-ink-2">{c.missing}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {bundle.statuses.map((s) => (
            <div key={s.status} className="panel p-4">
              <span className="inline-block rounded px-2 py-0.5 text-[0.78rem] font-bold" style={{ color: STATUS_META[s.status].color, background: STATUS_META[s.status].tint }}>
                {STATUS_META[s.status].label}
              </span>
              <p className="mt-2 text-[0.88rem] leading-relaxed text-ink-2">{s.meaning}</p>
              <p className="mt-1.5 text-[0.84rem] leading-relaxed text-ink-3">{s.system_response}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
