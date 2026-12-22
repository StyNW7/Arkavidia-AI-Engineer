# Panduan Deploy \$0: Google Cloud Run (Backend) + Vercel (Frontend)

Panduan ini menyiapkan **full pipeline Milestone 2** (`e5_onnx_int8` + `mDeBERTa-v3 NLI ONNX INT8` + `CatBoost M1` + `Gemini 2.5 Flash` → fallback `Groq llama-3.3-70b-versatile` → `offline-template`) di **Google Cloud Run Free Tier** agar tetap **\$0** untuk demo/bootcamp, dan disambungkan ke frontend **Vercel** milik temanmu.

## 1. Kenapa Tetap \$0 di Cloud Run?
- **Scale-to-zero (`--min-instances 0`)**: biaya **\$0** saat tidak ada request.
- **Free tier bulanan GCP Cloud Run:** 2 juta request, 180.000 vCPU-detik, 360.000 GiB-detik RAM.
- **Tips aman:** pasang **Budget Alert \$1** di GCP Console (*Billing → Budgets & alerts*) dan batasi `--max-instances 2`.

## 2. Pembagian Secrets & Variables

| Platform | Nama | Tipe | Isi |
|---|---|---|---|
| **Cloud Run** | `GEMINI_API_KEY` | Secret / Env | Key Google AI Studio |
| **Cloud Run** | `GROQ_API_KEY` | Secret / Env | Key Groq Cloud |
| **Cloud Run** | `GROQ_MODEL` | Env | `llama-3.3-70b-versatile` |
| **Cloud Run** | `M2_RUNTIME_MODE` | Env | `cloud` |
| **Cloud Run** | `USE_NLI` | Env | `true` (atau `false` jika ingin startup < 5 detik & RAM 2 GiB) |
| **Cloud Run** | `CORS_ORIGINS` | Env | `https://<domain-teman>.vercel.app,http://localhost:3000` |
| **Cloud Run** | `HF_MODEL_REPO_ID` | Env | `<username-hf>/<repo-model-onnx>` (opsional, download otomatis `.onnx` gratis dari HF Model Hub) |
| **Vercel (temanmu)** | `NEXT_PUBLIC_API_BASE_URL` | Env | URL Cloud Run `https://m2-audience-fit-xxxx.a.run.app` (**jangan** taruh API key di Vercel!) |

## 3. Siapkan `m1_artifacts/` (1x sebelum deploy)
Salin file berikut dari `path-project-Milestone1/` ke `path-project-Milestone2/m1_artifacts/`:
- `artifacts/tpp_catboost_pipeline.pkl`
- `data/Participants of Telkom AI Connect Events (Syhthesized).xlsx`
- `src/pipeline_utils.py`
- 4 PNG statis: `catboost_feature_importance_shap.png`, `feature_correlation_heatmap.png`, `scatter_raw_vs_classification.png`, `scatter_raw_vs_classification_k35.png`

*(Opsional: upload `artifacts/models/e5_small_int8.onnx` dan `mdeberta_xnli_int8.onnx` + `mdeberta_xnli_labels.json` ke **Hugging Face Model Repo** gratis — bukan Space — lalu isi `HF_MODEL_REPO_ID` agar image Docker tetap ringan.)*

## 4. Perintah Deploy (Windows PowerShell)

1. Install Google Cloud SDK (`gcloud`) dari https://cloud.google.com/sdk/docs/install, lalu login:
   ```powershell
   gcloud auth login
   gcloud config set project <PROJECT_ID_GCP_KAMU>
   gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
   ```
2. Deploy dari folder `path-project-Milestone2`:
   ```powershell
   gcloud run deploy m2-audience-fit `
     --source . `
     --region asia-southeast2 `
     --allow-unauthenticated `
     --min-instances 0 `
     --max-instances 2 `
     --cpu 2 `
     --memory 4Gi `
     --timeout 120 `
     --set-env-vars "M2_RUNTIME_MODE=cloud,USE_NLI=true,GROQ_MODEL=llama-3.3-70b-versatile,CORS_ORIGINS=https://your-app.vercel.app,http://localhost:3000,HF_MODEL_REPO_ID=<user>/<model-repo>" `
     --set-env-vars "GEMINI_API_KEY=<ISI_KEY_GEMINI>,GROQ_API_KEY=<ISI_KEY_GROQ>"
   ```
   *(Lebih aman untuk produksi: simpan `GEMINI_API_KEY` dan `GROQ_API_KEY` di **Secret Manager** lalu pakai `--set-secrets`.)*
   *(Jika ingin startup super cepat & hemat kuota RAM, pakai `--memory 2Gi` dan `USE_NLI=false`.)*

3. Tes endpoint hasil deploy:
   ```powershell
   curl https://<URL_CLOUD_RUN>/api/health
   ```
   Lalu kirim URL `https://<URL_CLOUD_RUN>` ke temanmu untuk dipasang sebagai `NEXT_PUBLIC_API_BASE_URL` di **Vercel**.

## 5. Kontrak Endpoint untuk Frontend Vercel
- `GET /api/health` → cek status model, embedding, NLI, dan LLM chain.
- `POST /api/chat` → JSON `{ "query": "...", "top_n": 5 }`.
- `POST /api/chat/stream` → SSE (`text/event-stream`): event `token`, `table`, `meta`, `done`.
- `GET /api/charts/{filename}` → melayani grafik PNG M1 & dynamic chart.

*(Contoh snippet TypeScript Next.js `fetch()` & SSE tetap bisa dilihat di [DEPLOY_HF_VERCEL.md](DEPLOY_HF_VERCEL.md).)*
