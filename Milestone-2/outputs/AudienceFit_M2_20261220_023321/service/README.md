# Layanan AI-Powered Audience Fit (Milestone 2)

    python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=...                             # opsional; tanpa kunci = template deterministik
    uvicorn app:app --reload --port 8000

Endpoint: GET /api/health, GET /api/meta, GET /api/scenarios, POST /api/recommend, GET /api/chunks/{id}, GET /api/taxonomy.
Contoh: curl -X POST localhost:8000/api/recommend -H "Content-Type: application/json" \
             -d '{"description": "Workshop AI coding di Bandung untuk audience teknis, 20 Februari 2027"}'

Variabel lingkungan: ANTHROPIC_API_KEY (opsional), AUDIENCEFIT_ARTIFACTS (bawaan ./artifacts),
CORS_ORIGINS (bawaan http://localhost:5173). Tipe TypeScript: ../exports/audiencefit-types.ts.
Index idx-b0a0743374cb, model embedding intfloat/multilingual-e5-base, paket model SHA fd4a2deef50bcdf3. Data peserta sintetis.
