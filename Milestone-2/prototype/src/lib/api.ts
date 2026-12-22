import type { Chunk, DemoBundle, Health, RecommendRequest, RecommendResult } from './types'

// Bawaan: jalur relatif /api (diproksikan Vite ke FastAPI). Untuk backend lain set VITE_API_BASE.
const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ?? ''

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init: RequestInit & { timeoutMs?: number } = {}): Promise<T> {
  const ctrl = new AbortController()
  const timer = window.setTimeout(() => ctrl.abort(), init.timeoutMs ?? 30000)
  try {
    const res = await fetch(`${API_BASE}${path}`, { ...init, signal: ctrl.signal })
    const type = res.headers.get('content-type') ?? ''
    if (!type.includes('application/json')) {
      // Vite mengembalikan index.html atau 5xx proxy ketika backend tidak berjalan.
      throw new ApiError(res.status || 503, 'API tidak menjawab.')
    }
    const body = await res.json()
    if (!res.ok) {
      const detail = typeof body?.detail === 'string' ? body.detail : JSON.stringify(body?.detail ?? body)
      throw new ApiError(res.status, detail)
    }
    return body as T
  } catch (err) {
    if (err instanceof ApiError) throw err
    if ((err as Error).name === 'AbortError') throw new ApiError(408, 'Permintaan melewati batas waktu.')
    throw new ApiError(0, 'Tidak dapat menghubungi backend.')
  } finally {
    window.clearTimeout(timer)
  }
}

/** Panggilan pertama memuat model embedding (± 30 detik), jadi batas waktunya longgar. */
export function fetchHealth(): Promise<Health> {
  return request<Health>('/api/health', { timeoutMs: 90000 })
}

export function recommend(body: RecommendRequest): Promise<RecommendResult> {
  return request<RecommendResult>('/api/recommend', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    timeoutMs: 180000,
  })
}

export async function loadBundle(): Promise<DemoBundle> {
  const res = await fetch('/data/demo_bundle.json')
  if (!res.ok) throw new Error('demo_bundle.json tidak ditemukan. Jalankan `npm run sync-data`.')
  return res.json()
}

export async function loadChunks(): Promise<Chunk[]> {
  const res = await fetch('/data/chunks.json')
  if (!res.ok) return []
  return res.json()
}

/** Pesan kesalahan yang menyebut masalah dan jalan keluarnya. */
export function explainError(err: unknown): { title: string; detail: string } {
  if (err instanceof ApiError) {
    if (err.status === 422 && /periode pelatihan/i.test(err.message)) {
      return {
        title: 'Tanggal acara terlalu awal untuk model M1',
        detail:
          'Model XGBoost dilatih sampai 7 Maret 2026, sehingga batas H-40 harus sesudah tanggal itu. Tulis tanggal acara setelah 16 April 2026 (mis. "20 Februari 2027"), atau hapus tanggal agar sistem memakai asumsi tanggal acuan + 60 hari.',
      }
    }
    if (err.status === 422) {
      return { title: 'Masukan belum dapat diproses', detail: `${err.message}. Periksa deskripsi (minimal 5 karakter) dan kuota (1–100).` }
    }
    if (err.status === 408) {
      return { title: 'Backend terlalu lama menjawab', detail: 'Coba jalankan lagi. Eksekusi pertama memuat model embedding dan dapat memakan waktu.' }
    }
    if (err.status === 0 || err.status >= 500) {
      return {
        title: 'Backend tidak terhubung',
        detail: import.meta.env.DEV
          ? 'Jalankan API (`uvicorn api.index:app --port 8000` di Milestone-2), lalu klik "coba hubungkan". Skenario tersimpan tetap dapat dibuka.'
          : 'Layanan mungkin sedang memuat model. Tunggu beberapa detik lalu klik "coba hubungkan". Skenario tersimpan tetap dapat dibuka.',
      }
    }
    return { title: `Kesalahan ${err.status}`, detail: err.message }
  }
  return { title: 'Terjadi kesalahan', detail: String((err as Error)?.message ?? err) }
}
