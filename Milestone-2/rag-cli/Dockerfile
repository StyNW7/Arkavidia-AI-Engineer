FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    M2_RUNTIME_MODE=cloud \
    USE_NLI=false \
    M1_DIR=/app/m1_artifacts \
    HOME=/home/user \
    HF_HOME=/home/user/.cache/huggingface

# Minimal runtime libs (libgomp1 dibutuhkan oleh CatBoost, ONNX Runtime, dan FAISS)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user wajib untuk Hugging Face Spaces (uid 1000)
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements/requirements-deploy.txt ./requirements/requirements-deploy.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements/requirements-deploy.txt

# Salin kode backend, data terproses, dan indeks korpus
COPY --chown=user:user api.py ./api.py
COPY --chown=user:user src/ ./src/
COPY --chown=user:user data/processed/ ./data/processed/
COPY --chown=user:user artifacts/corpus_index/ ./artifacts/corpus_index/

# Artefak Milestone 1 untuk deployment terpisah (set M1_DIR=/app/m1_artifacts):
# Sebelum push ke HF Spaces, buat folder `m1_artifacts/` dan tempatkan:
#   - tpp_catboost_pipeline.pkl
#   - Participants of Telkom AI Connect Events (Syhthesized).xlsx
#   - pipeline_utils.py (dari path-project-Milestone1/src/)
#   - 4 PNG statis (catboost_feature_importance_shap.png, feature_correlation_heatmap.png,
#     scatter_raw_vs_classification.png, scatter_raw_vs_classification_k35.png)
# Jika membangun Docker lokal tanpa folder `m1_artifacts/`, beri komentar baris COPY di bawah
# atau pastikan `.dockerignore` tidak mengecualikan `m1_artifacts/`.
COPY --chown=user:user m1_artifact[s]/ ./m1_artifacts/

RUN mkdir -p /app/artifacts/models /app/artifacts/charts /app/artifacts/runs /home/user/.cache/huggingface && \
    chown -R user:user /app /home/user

USER user

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD sh -c 'curl -fsS http://127.0.0.1:${PORT:-8080}/api/health || exit 1'

CMD ["sh", "-c", "exec uvicorn api:app --host 0.0.0.0 --port ${PORT:-8080}"]
