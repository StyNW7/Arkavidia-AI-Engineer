# Layanan AI-Powered Audience Fit (Milestone 2)

    python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export GROQ_API_KEY=...                                  # opsional (gratis), atau ANTHROPIC_API_KEY; tanpa kunci = template
    uvicorn app:app --reload --port 8000

Endpoint: GET /api/health, GET /api/meta, GET /api/scenarios, POST /api/recommend, GET /api/chunks/{id}, GET /api/taxonomy.
Contoh: curl -X POST localhost:8000/api/recommend -H "Content-Type: application/json" \
             -d '{"description": "Workshop AI coding di Bandung untuk audience teknis, 20 Februari 2027"}'

Variabel lingkungan: GROQ_API_KEY atau ANTHROPIC_API_KEY (opsional), GROQ_MODELS (opsional), AUDIENCEFIT_ARTIFACTS (bawaan ./artifacts),
CORS_ORIGINS (bawaan http://localhost:5173). Tipe TypeScript: ../exports/audiencefit-types.ts.
Index idx-81af1821d366, model embedding intfloat/multilingual-e5-base, paket model SHA 491c10a95110e757. Data peserta sintetis.
