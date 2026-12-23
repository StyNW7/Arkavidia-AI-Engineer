"""FastAPI endpoint untuk prototype web AI-Powered Audience Fit (React + Vite + TypeScript).

Jalankan dari folder service:
    pip install -r requirements.txt
    export GROQ_API_KEY=...             # opsional (gratis), atau ANTHROPIC_API_KEY; tanpa kunci = template deterministik
    uvicorn app:app --reload --port 8000

Endpoint:
    GET  /api/health                 status, versi index, identitas model
    GET  /api/meta                   konfigurasi, kontrak input, inventaris dokumen
    GET  /api/scenarios              hasil skenario evaluasi yang sudah dihitung (demo statis)
    POST /api/recommend              deskripsi target -> pemetaan, rujukan, ranking, penjelasan
    GET  /api/chunks/{chunk_id}      teks lengkap chunk beserta metadata rujukan
    GET  /api/taxonomy               taksonomi topik dan pemetaan acara historis
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from audiencefit.corpus import citation, page_label
from audiencefit.contract import CONTRACT
from audiencefit.pipeline import AudienceFitRAG

ART = Path(os.environ.get("AUDIENCEFIT_ARTIFACTS", Path(__file__).resolve().parent / "artifacts"))
app = FastAPI(title="AI-Powered Audience Fit — Milestone 2", version="2.0.0")
app.add_middleware(CORSMiddleware,
                   allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
                   allow_methods=["*"], allow_headers=["*"])
_state: dict = {}


def rag() -> AudienceFitRAG:
    if "rag" not in _state:
        _state["rag"] = AudienceFitRAG(ART)
    return _state["rag"]


class RecommendRequest(BaseModel):
    description: str = Field(min_length=5, max_length=2000, description="Deskripsi target event (bahasa sehari-hari)")
    top_k: Optional[int] = Field(default=None, ge=1, le=100)
    location_policy: Literal["flag", "filter", "ignore"] = "flag"
    use_llm: Optional[bool] = None
    reference_date: Optional[str] = Field(default=None, description="YYYY-MM-DD; bawaan dari config.json")


@app.get("/api/health")
def health():
    r = rag()
    return dict(status="ok", index_version=r.index_config["index_version"], embed_model=r.index_config["embed_model"],
                model=f"M1 {r.bundle['trained']} + {r.bundle['choice']}", bundle_sha256=r.bundle_sha[:16],
                llm_available=r.provider() is not None)


@app.get("/api/meta")
def meta():
    r = rag()
    inventory = json.loads((ART / "corpus/inventory.json").read_text(encoding="utf-8"))
    return dict(config=r.config, contract=CONTRACT, documents=inventory, n_chunks=len(r.chunks),
                index=r.index_config)


@app.get("/api/scenarios")
def scenarios():
    path = ART / "demo_bundle.json"
    if not path.exists():
        raise HTTPException(404, "demo_bundle.json belum dibuat")
    return json.loads(path.read_text(encoding="utf-8"))


@app.post("/api/recommend")
def recommend(req: RecommendRequest):
    try:
        return rag().run(req.description, top_k=req.top_k, location_policy=req.location_policy,
                         use_llm=req.use_llm, reference_date=req.reference_date, scenario="api")
    except ValueError as exc:                       # mis. tanggal sebelum periode latih berakhir
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/chunks/{chunk_id}")
def chunk(chunk_id: str):
    c = rag().by_id.get(chunk_id)
    if not c:
        raise HTTPException(404, f"chunk {chunk_id} tidak ditemukan")
    return dict(c, citation=citation(c), pages=page_label(c))


@app.get("/api/taxonomy")
def taxonomy():
    kb = rag().kb
    return dict(children=list(kb["taxonomy"].values()), event_topics=list(kb["event_topics"].values()),
                segments=kb["segments"])
