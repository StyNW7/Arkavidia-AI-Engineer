"""Titik masuk Vercel Function: aplikasi FastAPI notebook M2 + embedding versi hosted."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "service")]

import app as service  # noqa: E402  (service/app.py, disalin dari notebook)
from audiencefit.llm_groq import models  # noqa: E402
from hosted.rag import HostedRAG  # noqa: E402

app = service.app
service._state["rag"] = HostedRAG(service.ART)
app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", None) != "/api/health"]


@app.get("/api/health")
def health():
    r = service.rag()
    ready = bool(os.environ.get("GROQ_API_KEY", "").strip())
    return dict(status="ok", index_version=r.index_config["index_version"], embed_model=r.index_config["embed_model"],
                model=f"M1 {r.bundle['trained']} + {r.bundle['choice']}", bundle_sha256=r.bundle_sha[:16],
                llm_available=ready, llm_provider="Groq", llm_model=models()[0] if ready else None,
                llm_key_name="GROQ_API_KEY")
