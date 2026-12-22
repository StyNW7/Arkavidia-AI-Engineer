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
  if (!res.ok) throw new Error('Muat ulang halaman untuk mencoba lagi.')
  return res.json()
}

export async function loadChunks(): Promise<Chunk[]> {
  const res = await fetch('/data/chunks.json')
  if (!res.ok) return []
  return res.json()
}

/** Pesan kesalahan yang menyebut masalah dan jalan keluarnya. */
export function explainError(err: unknown): { title: string; detail: string; disconnected?: boolean } {
  if (err instanceof ApiError) {
    if (err.status === 422 && /periode pelatihan/i.test(err.message)) {
      return { title: 'Tanggal acara terlalu awal', detail: 'Gunakan tanggal setelah 16 April 2026, misalnya 20 Februari 2027.' }
    }
    if (err.status === 422) {
      return { title: 'Deskripsi belum dapat diproses', detail: `${err.message.replace(/\.$/, '')}. Periksa deskripsi dan kuota, lalu coba lagi.` }
    }
    if (err.status === 408) return { title: 'Proses terlalu lama', detail: 'Jalankan sekali lagi.' }
    if (err.status === 0 || err.status >= 500) {
      return { title: 'Koneksi terputus', detail: 'Tunggu beberapa detik, lalu sambungkan ulang.', disconnected: true }
    }
    return { title: 'Permintaan gagal', detail: err.message }
  }
  return { title: 'Terjadi kesalahan', detail: String((err as Error)?.message ?? err) }
}
