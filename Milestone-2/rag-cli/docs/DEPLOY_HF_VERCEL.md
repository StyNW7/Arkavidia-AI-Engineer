# Panduan Deploy Gratis: Hugging Face Spaces (Backend) + Vercel (Frontend)

Panduan singkat untuk men-deploy backend **Milestone 2 Audience Fit RAG** (`api.py`) ke **Hugging Face Spaces (Docker)** dan menghubungkannya dengan frontend **Next.js di Vercel**.

---

## 1. Arsitektur Split Gratis

- **Frontend (Vercel — Free Hobby Tier):** Next.js App Router / Pages yang hanya merender UI chat, tabel ranking M1, dan grafik PNG dari backend.
- **Backend (Hugging Face Spaces — Free CPU Basic, 2 vCPU / 16 GB RAM):** Menjalankan container Docker FastAPI (`uvicorn api:app` di port `7860`), model ONNX INT8 (`e5-small` + `mDeBERTa XNLI`), FAISS/BM25, dan CatBoost 5-seed M1.
- **Keamanan API Key:** `GEMINI_API_KEY` dan `GROQ_API_KEY` disimpan **hanya di Hugging Face Spaces Secrets**, **JANGAN** pernah ditaruh di Vercel (atau variabel `NEXT_PUBLIC_*`) agar tidak bocor ke browser pengguna.

```
[Browser] ---> [Vercel (Next.js)] ---> HTTPS/SSE ---> [HF Spaces Docker :7860 (FastAPI + ONNX + M1)]
                                                            |---> Gemini 2.5 Flash (primary)
                                                            |---> Groq Llama 3.3 70B (fallback)
                                                            |---> Offline Template (fallback aman)
```

---

## 2. Membuat Hugging Face Space Baru

1. Buka [huggingface.co/new-space](https://huggingface.co/new-space).
2. Isi **Space name** (misal `arkavidia-m2-audience-fit`), pilih **License** sesuai proyek.
3. Pilih **Space SDK**: **Docker** → template **Blank**.
4. Pilih **Space hardware**: **CPU basic · 2 vCPU · 16 GB RAM · FREE**.
5. Pastikan `README.md` di root Space repo memiliki frontmatter port `7860`:
   ```yaml
   ---
   title: Arkavidia M2 Audience Fit API
   sdk: docker
   app_port: 7860
   ---
   ```

---

## 3. Menyiapkan Model ONNX & Artefak Milestone 1

### A. Model ONNX INT8 (`artifacts/models/`)
Total ukuran dua file ONNX ~987 MB (`e5_small_int8.onnx` **112.7 MB** + `mdeberta_xnli_int8.onnx` **874.2 MB**). Pilih salah satu cara:

1. **Opsi 1 (Disarankan): Hosting di HF Model Repo terpisah (`HF_MODEL_REPO_ID`)**
   - Buat model repo baru di Hugging Face (misal `username/arkavidia-m2-onnx`), lalu upload:
     - `e5_small_int8.onnx` (112.7 MB)
     - `mdeberta_xnli_int8.onnx` (874.2 MB)
     - `mdeberta_xnli_labels.json`
   - Set variabel environment `HF_MODEL_REPO_ID=username/arkavidia-m2-onnx` di HF Space. Saat startup, `_ensure_onnx_models()` di `api.py` akan mengunduh otomatis jika file belum ada di `artifacts/models/`.
2. **Opsi 2: Push langsung ke HF Space dengan Git LFS**
   - Jalankan `git lfs track "*.onnx"` sebelum commit & push `artifacts/models/*.onnx` ke repo Space.

### B. Artefak Milestone 1 (`m1_artifacts/`)
Karena container Docker di HF Spaces tidak memiliki folder `../path-project-Milestone1`, salin file M1 berikut ke folder `m1_artifacts/` di root Space repo (sudah diarahkan lewat `M1_DIR=/app/m1_artifacts` di `Dockerfile`):
- `tpp_catboost_pipeline.pkl`
- `Participants of Telkom AI Connect Events (Syhthesized).xlsx`
- `pipeline_utils.py` (dari `path-project-Milestone1/src/pipeline_utils.py`)
- 4 grafik PNG statis M1:
  - `catboost_feature_importance_shap.png`
  - `feature_correlation_heatmap.png`
  - `scatter_raw_vs_classification.png`
  - `scatter_raw_vs_classification_k35.png`

---

## 4. Daftar Secrets & Variables (HF Spaces vs Vercel)

### Hugging Face Spaces → **Settings → Variables and secrets**
| Tipe | Nama | Nilai Contoh / Keterangan |
| :--- | :--- | :--- |
| **Secret** | `GEMINI_API_KEY` | Kunci Google AI Studio (utama) |
| **Secret** | `GROQ_API_KEY` | Kunci Groq API (fallback otomatis bila Gemini gagal/limit) |
| **Variable** | `GROQ_MODEL` | `llama-3.3-70b-versatile` |
| **Variable** | `M2_RUNTIME_MODE` | `cloud` (lewati probing Ollama lokal) |
| **Variable** | `USE_NLI` | `true` (ubah ke `false` untuk mematikan gate NLI sementara) |
| **Variable** | `CORS_ORIGINS` | `http://localhost:3000,https://your-app.vercel.app` |
| **Variable** | `HF_MODEL_REPO_ID` | `username/arkavidia-m2-onnx` (kosongkan jika pakai Git LFS) |

### Vercel → **Project Settings → Environment Variables**
| Nama | Nilai Contoh |
| :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | `https://<hf-username>-<space-name>.hf.space` |

> **Catatan:** Jangan simpan `GEMINI_API_KEY` atau `GROQ_API_KEY` di Vercel.

---

## 5. Contoh Snippet TypeScript (`fetch()`) untuk Next.js di Vercel

### A. Request JSON standar (`POST /api/chat`)
```ts
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL!;

export interface ChatResponse {
  status: string;
  answer: string;
  table_md: string;
  metrics: Record<string, unknown>;
  validator: { passed?: boolean; issues?: string[] };
  chart_url: string | null;
}

export async function askAudienceFit(query: string, topN = 5): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_n: topN, show_debug: false }),
  });
  if (!res.ok) {
    throw new Error(`API error ${res.status}: ${await res.text()}`);
  }
  return res.json();
}
```

### B. Streaming SSE (`POST /api/chat/stream`)
```ts
export async function streamAudienceFit(
  query: string,
  topN: number,
  handlers: {
    onToken: (chunk: string) => void;
    onTable?: (tableMd: string) => void;
    onMeta?: (meta: { status: string; metrics: Record<string, unknown>; chart_url: string | null }) => void;
    onDone?: () => void;
  }
) {
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_n: topN }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Stream error ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      let event = "message";
      let dataStr = "";
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
      }
      if (!dataStr) continue;
      const payload = JSON.parse(dataStr);
      if (event === "token") handlers.onToken(payload.text ?? "");
      else if (event === "table") handlers.onTable?.(payload.table_md ?? "");
      else if (event === "meta") handlers.onMeta?.(payload);
      else if (event === "done") handlers.onDone?.();
    }
  }
}
```

Jika `chart_url` tidak `null` (mis. `"/api/charts/m1_top5_workshop_....png"`), tampilkan di Next.js sebagai `${API_BASE}${chart_url}`.

---

## 6. Cold Start Tier Gratis & Tes Lokal

- **Cold start HF Spaces gratis:** Space gratis akan masuk mode *sleep* setelah ~48 jam tidak ada trafik. Request pertama setelah *sleep* membutuhkan **~30–60 detik** untuk boot container, memuat model ONNX (~987 MB), dan inisialisasi CatBoost M1. Di frontend Next.js, tampilkan indikator *"Menyiapkan server AI..."* bila `/api/health` lambat merespons.
- **Tes lokal sebelum deploy:**
  ```bash
  uvicorn api:app --host 0.0.0.0 --port 7860 --reload
  ```
  Lalu cek:
  - `http://127.0.0.1:7860/api/health`
  - `http://127.0.0.1:7860/docs` (Swagger UI interaktif)
