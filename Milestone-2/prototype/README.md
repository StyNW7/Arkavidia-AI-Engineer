# Audience Fit · Prototype Milestone 2

Prototype web (React + Vite + TypeScript + Tailwind CSS) untuk pipeline RAG Milestone 2:
**deskripsi target event → rujukan korpus → karakteristik event → input model M1 → ranking kandidat sintetis → penjelasan dan keterbatasan.**

Skor dan urutan selalu berasal dari `rank_audience` Milestone 1 (XGBoost, atau aturan Frekuensi bila format belum diketahui). Retrieval hanya menafsirkan deskripsi, generation hanya menjelaskan. Data peserta bersifat sintetis.

## Dua mode

| Mode | Butuh | Isi |
|---|---|---|
| **API langsung** | layanan FastAPI dari notebook (`../service`) | Deskripsi baru apa pun, jawab klarifikasi format, kuota, kebijakan lokasi, teks chunk lengkap |
| **Demo (offline)** | tidak ada | 7 eksekusi tersimpan dari notebook (S1–S6 + DEMO) dari `public/data/demo_bundle.json` |

Mode dipilih otomatis: saat halaman dibuka, aplikasi memanggil `GET /api/health`. Bila backend tidak menjawab, penanda di kanan atas berubah menjadi **Mode demo (offline)** dan skenario tersimpan tetap dapat ditelusuri.

## Menjalankan

```bash
# 1) Backend (terminal pertama) — dari Milestone-2/service
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --port 8000       # panggilan pertama memuat model embedding (± 30 detik)

# 2) Frontend (terminal kedua) — dari Milestone-2/prototype
npm install
npm run dev                       # http://localhost:5173 (proksi /api → 127.0.0.1:8000)
```

Penjelasan dengan Claude bersifat opsional: set `ANTHROPIC_API_KEY` di terminal backend sebelum `uvicorn` (jangan menulis kunci di kode). Tanpa kunci, penjelasan memakai template deterministik yang sama-sama terikat bukti.

| Perintah | Fungsi |
|---|---|
| `npm run sync-data` | Salin `../exports/demo_bundle.json` dan `../service/artifacts/corpus/chunks.jsonl` ke `public/data/` (otomatis sebelum `dev` dan `build`) |
| `npm run build` | Build statis ke `dist/` (dapat di-hosting tanpa backend = mode demo) |
| `npm run preview` | Menyajikan `dist/` dengan proksi `/api` yang sama |
| `npm run lint` | oxlint |

Variabel lingkungan (opsional): `API_PROXY_TARGET` (target proksi dev/preview, bawaan `http://127.0.0.1:8000`), `VITE_API_BASE` (URL backend lain saat build statis; backend perlu mengizinkan origin tersebut lewat `CORS_ORIGINS`).

## Struktur halaman

- **Rekomendasi** — panel masukan dan skenario di kiri; jalur berstasiun di atas hasil (klik stasiun untuk melompat). Bagian: Deskripsi & status · Rujukan korpus per facet (uji dukungan, chunk yang ditolak) · Karakteristik hasil pemetaan (asal setiap nilai, fitur M1 vs konteks) · Input model M1 · Ranking + detail kandidat (faktor TreeSHAP, riwayat registrasi) · Penjelasan, keterbatasan, guardrail.
- **Evaluasi** — matriks skenario uji, ablation retrieval, putar ulang 6 acara uji M1 dari deskripsi bahasa sehari-hari.
- **Korpus & kontrak** — inventaris 10 PDF, penjelajah 127 chunk, Event Topic Taxonomy, kontrak input dan status.

Glyph asal nilai: ● eksplisit · ◉ pemetaan dokumen · ◌ (putus-putus jingga) asumsi · ◌ (titik abu) tidak diketahui.

## Kode

```
src/
  App.tsx                    state, mode API/offline, navigasi
  lib/api.ts                 /api/health, /api/recommend, pesan kesalahan
  lib/audiencefit-types.ts   tipe dari notebook (disalin otomatis)
  lib/types.ts, meta.ts      tipe bundle, label & warna per tahap
  components/RouteStrip.tsx  jalur pipeline berstasiun
  components/*Section.tsx    bagian-bagian hasil
  components/ChunkDrawer.tsx lembar baca teks chunk
  views/                     Rekomendasi, Evaluasi, Korpus & kontrak
```
