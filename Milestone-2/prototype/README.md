# Audience Fit · Prototype Milestone 2

Prototype web (React + Vite + TypeScript + Tailwind CSS) untuk pipeline RAG Milestone 2:
**deskripsi target event → rujukan korpus → karakteristik event → input model M1 → ranking kandidat sintetis → penjelasan dan keterbatasan.**

Skor dan urutan selalu berasal dari `rank_audience` Milestone 1 (XGBoost, atau aturan Frekuensi bila format belum diketahui). Retrieval hanya menafsirkan deskripsi, generation hanya menjelaskan. Data peserta bersifat sintetis.

## Mode

| Mode | Butuh | Isi |
|---|---|---|
| **Vercel + Groq** | akun Vercel dan API key Groq (keduanya gratis) | Satu URL untuk halaman dan API; penjelasan disusun Groq |
| **API lokal** | Python 3.12 | Deskripsi baru apa pun, jawab klarifikasi format, kuota, kebijakan lokasi |
| **Demo (offline)** | tidak ada | 7 eksekusi tersimpan dari notebook (S1–S6 + DEMO) dari `public/data/demo_bundle.json` |

Mode dipilih otomatis: aplikasi memanggil `GET /api/health`. Bila API tidak menjawab, tombol **Sambungkan ulang** muncul di kanan atas dan skenario tersimpan tetap dapat ditelusuri.

## Deploy gratis ke Vercel

1. Buat API key di <https://console.groq.com/keys>.
2. Dari folder `Milestone-2` (bukan `prototype`):

```bash
npx vercel login
npx vercel link                              # buat proyek baru; Root Directory = folder ini
npx vercel env add GROQ_API_KEY production   # tempel kunci saat diminta; jangan ditulis di kode
npx vercel deploy --prod
```

Lewat GitHub: *Add New Project* → pilih repo → **Root Directory = `Milestone-2`** → isi `GROQ_API_KEY` → Deploy. Pengaturan build dibaca dari `vercel.json`.

Periksa `https://<domain>/api/health`: `llm_available` harus `true`. Panggilan pertama setelah lama tidak dipakai lebih lambat karena memuat model.

| Variabel | Fungsi |
|---|---|
| `GROQ_API_KEY` | Mengaktifkan penjelasan LLM. Tanpa kunci, kuota habis, atau Groq gagal → template deterministik, skor tidak berubah |
| `GROQ_MODELS` | Opsional, urutan model. Bawaan `openai/gpt-oss-120b,openai/gpt-oss-20b` |

### Apa yang berbeda dari notebook

`../api/index.py` menjalankan `../service/audiencefit` (hasil notebook) tanpa perubahan, termasuk klien Groq dan guardrail. Hanya embedding di `../hosted/` yang diganti: model E5 (± 1,1 GB) tidak dimuat. Kueri baku per facet memakai vektor E5 yang dihitung di muka (`query_vectors.npz`); teks bebas di luar itu memakai BM25 (dicatat di `target.notes` pada respons API). Bila index atau aturan pemetaan berubah: `python -m hosted.build_query_vectors`.

Groq hanya menulis alasan kandidat; ringkasan target, asumsi, dan keterbatasan disusun dari data. Guardrail memulihkan urutan model dan mengganti alasan yang menyebut profesi, kehadiran, faktor di luar bukti, atau angka yang tidak cocok dengan labelnya. Pengujian tanpa jaringan: `python -m pytest tests -q` dari `Milestone-2`.

## Menjalankan lokal

```bash
# 1) API (terminal pertama), dari Milestone-2
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r api/requirements.txt uvicorn
$env:GROQ_API_KEY="..."           # opsional; macOS/Linux: export GROQ_API_KEY=...
uvicorn api.index:app --port 8000

# 2) Halaman (terminal kedua), dari Milestone-2/prototype
npm install
npm run dev                       # http://localhost:5173 (proksi /api → 127.0.0.1:8000)
```

Layanan notebook asli dengan model E5 penuh (LLM: Groq atau Claude) tetap tersedia di `../service` (`uvicorn app:app --port 8000`).

| Perintah | Fungsi |
|---|---|
| `npm run sync-data` | Salin `../exports/demo_bundle.json` dan `../service/artifacts/corpus/chunks.jsonl` ke `public/data/` (otomatis sebelum `dev` dan `build`) |
| `npm run build` | Build statis ke `dist/` (dapat di-hosting tanpa backend = mode demo) |
| `npm run preview` | Menyajikan `dist/` dengan proksi `/api` yang sama |
| `npm run lint` | oxlint |

Variabel lingkungan (opsional): `API_PROXY_TARGET` (target proksi dev/preview, bawaan `http://127.0.0.1:8000`), `VITE_API_BASE` (URL backend lain saat build statis; backend perlu mengizinkan origin tersebut lewat `CORS_ORIGINS`).

## Struktur halaman

- **Rekomendasi** — panel masukan dan skenario di kiri; jalur berstasiun di atas hasil (klik stasiun untuk melompat). Bagian: Ringkasan · Rujukan dokumen · Karakteristik event (asal setiap nilai) · Input model · Peringkat kandidat + detail (faktor TreeSHAP, riwayat registrasi) · Alasan rekomendasi.

Halaman hanya menampilkan yang dibutuhkan penyelenggara. Temuan guardrail, `generation.error`, dan versi index tetap ada di respons `/api/recommend` dan log notebook. Skenario tersimpan dan alasan non-LLM ditulis ulang dari data ranking oleh `src/lib/text.ts`; label Groq hanya muncul bila teks memang disusun Groq.

- **Evaluasi** — skenario uji, kualitas retrieval, uji pada 6 event terdahulu.
- **Korpus** — 10 PDF, pencarian 132 chunk (termasuk 5 slide company profile hasil transkripsi VLM), taksonomi topik, karakteristik yang dikenali.

Glyph asal nilai: ● eksplisit · ◉ pemetaan dokumen · ◌ (putus-putus jingga) asumsi · ◌ (titik abu) tidak diketahui.

## Kode

```
src/
  App.tsx                    state, mode API/offline, navigasi
  lib/api.ts                 /api/health, /api/recommend, pesan kesalahan
  lib/audiencefit-types.ts   tipe dari notebook (disalin otomatis)
  lib/types.ts, meta.ts      tipe bundle, label & warna per tahap
  lib/text.ts                bahasa antarmuka untuk catatan pipeline
  components/RouteStrip.tsx  jalur pipeline berstasiun
  components/*Section.tsx    bagian-bagian hasil
  components/ChunkDrawer.tsx lembar baca teks chunk
  views/                     Rekomendasi, Evaluasi, Korpus
```
