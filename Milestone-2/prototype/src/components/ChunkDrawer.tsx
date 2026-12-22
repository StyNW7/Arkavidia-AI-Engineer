import { useEffect, useRef } from 'react'
import { CheckCircle2, FileText, ShieldAlert, X, XCircle } from 'lucide-react'
import type { Chunk } from '../lib/types'
import type { ChunkRequest } from '../lib/chunkContext'
import { facetLabel } from '../lib/meta'

/** Lembar samping untuk membaca teks sumber satu chunk (rujukan dapat ditelusuri ke PDF asal). */
export function ChunkDrawer({ req, chunks, onClose }: { req: ChunkRequest | null; chunks: Map<string, Chunk>; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (req && !d.open) d.showModal()
    if (!req && d.open) d.close()
  }, [req])

  const c = req ? chunks.get(req.id) : undefined
  const row = req?.row
  const pages = c ? (c.page_start === c.page_end ? `hlm. ${c.page_start}` : `hlm. ${c.page_start}–${c.page_end}`) : row?.pages

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      className="m-0 ml-auto h-dvh max-h-dvh w-full max-w-[560px] bg-paper p-0 text-ink shadow-[0_0_0_1px_var(--color-line-1),-24px_0_60px_-20px_rgba(21,35,59,.35)]"
      aria-labelledby="chunk-title"
    >
      {req && (
        <div className="flex h-full flex-col">
          <div className="flex items-start gap-3 border-b border-line-1 px-6 pt-5 pb-4">
            <FileText className="mt-1 shrink-0 text-st-retr" size={20} aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="chip-id text-st-retr-ink">{req.id}</p>
              <h2 id="chunk-title" className="mt-0.5 text-[1.1rem] leading-snug font-extrabold">
                {c?.doc_title ?? row?.doc_title ?? 'Chunk korpus'}
              </h2>
              <p className="mt-1 text-[0.9rem] text-ink-3">
                {c?.section ?? row?.section} · {pages}
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1.5 text-ink-3 hover:bg-rail hover:text-ink"
              aria-label="Tutup"
              autoFocus
            >
              <X size={20} />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-5">
            {row && (
              <div
                className="mb-5 rounded-lg border px-4 py-3"
                style={{
                  borderColor: row.supported ? '#9fd8cd' : 'var(--color-line-2)',
                  background: row.supported ? 'var(--color-st-retr-tint)' : 'var(--color-ground)',
                }}
              >
                <p className="flex items-center gap-2 text-[0.9rem] font-bold">
                  {row.supported ? (
                    <CheckCircle2 size={16} className="text-st-retr-ink" aria-hidden />
                  ) : (
                    <XCircle size={16} className="text-ink-4" aria-hidden />
                  )}
                  {row.supported ? 'Lolos uji dukungan' : 'Tidak lolos uji dukungan (tidak dikutip)'}
                  {req.facet && <span className="font-semibold text-ink-3">· facet {facetLabel(req.facet).name}</span>}
                </p>
                <p className="mt-1 text-[0.88rem] text-ink-2">{row.support_reason}</p>
                <dl className="mt-3 grid grid-cols-4 gap-2 text-[0.78rem]">
                  {[
                    ['Peringkat', `#${row.rank}`],
                    ['Fusi RRF', row.score.toFixed(4)],
                    ['Dense', row.dense === null ? '–' : row.dense.toFixed(3)],
                    ['BM25', row.bm25.toFixed(2)],
                  ].map(([k, v]) => (
                    <div key={k}>
                      <dt className="text-ink-3">{k}</dt>
                      <dd className="font-mono font-semibold tnum">{v}</dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-3 text-[0.8rem] text-ink-3">
                  Kueri: <span className="text-ink-2 italic">“{row.query}”</span>
                </p>
              </div>
            )}

            <p className="label-caps mb-2">Teks chunk</p>
            <p className="max-w-[68ch] text-[0.98rem] leading-[1.7] whitespace-pre-line text-ink-2">
              {c?.text ?? row?.snippet ?? 'Teks lengkap tidak tersedia di mode ini.'}
            </p>

            <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-2 border-t border-line-1 pt-4 text-[0.84rem]">
              <div>
                <dt className="text-ink-3">Berkas PDF</dt>
                <dd className="font-semibold break-words">{c?.file ?? '—'}</dd>
              </div>
              <div>
                <dt className="text-ink-3">Jenis dokumen</dt>
                <dd className="font-semibold">{c?.doc_type ?? '—'}</dd>
              </div>
              <div>
                <dt className="text-ink-3">Panjang</dt>
                <dd className="font-mono font-semibold tnum">{c ? `${c.chars} karakter` : '—'}</dd>
              </div>
              <div>
                <dt className="text-ink-3">Bagian ke</dt>
                <dd className="font-mono font-semibold tnum">{c?.part ?? '—'}</dd>
              </div>
            </dl>
            {c && c.pii_redacted > 0 && (
              <p className="mt-4 flex items-center gap-2 text-[0.84rem] text-ink-3">
                <ShieldAlert size={15} aria-hidden /> {c.pii_redacted} pola kontak disamarkan sebelum diindeks.
              </p>
            )}
          </div>
        </div>
      )}
    </dialog>
  )
}
