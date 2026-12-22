"""FastAPI HTTP & SSE server untuk Milestone 2 (Hugging Face Spaces / Cloud ready)."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import queue
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parent
SRC_DIR = ROOT / "src"
MODELS_DIR = ROOT / "artifacts" / "models"
CHARTS_DIR = ROOT / "artifacts" / "charts"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

_m1_dir_env = os.environ.get("M1_DIR", "").strip()
if not _m1_dir_env and (ROOT / "m1_artifacts").is_dir():
    _m1_dir_env = str(ROOT / "m1_artifacts")
if _m1_dir_env:
    _m1_path = Path(_m1_dir_env)
    for _cand in (_m1_path, _m1_path / "src"):
        if _cand.is_dir() and str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))

import m2_chat  # noqa: E402
import m2_m1_metadata as M1Meta  # noqa: E402
import m2_nli_gate as NLIGate  # noqa: E402
import m2_pipeline as P  # noqa: E402

logger = logging.getLogger("arkavidia.m2.api")
_DEFAULT_ENGINE_LOCK = threading.Lock()
_ENGINE_INIT_LOCK = threading.Lock()


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2500)
    top_n: int = Field(default=5, ge=1, le=20)
    show_debug: bool = False

    @field_validator("query")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("query tidak boleh kosong")
        return value


class ChatResponse(BaseModel):
    status: str
    answer: str
    table_md: str
    metrics: dict[str, Any]
    validator: dict[str, Any]
    chart_url: str | None = None


def _ensure_onnx_models() -> None:
    """Unduh model ONNX INT8 dari HF Hub bila HF_MODEL_REPO_ID diset dan file lokal belum ada."""
    repo_id = os.environ.get("HF_MODEL_REPO_ID", "").strip()
    if not repo_id:
        return

    required = ("e5_small_int8.onnx", "mdeberta_xnli_int8.onnx")
    missing = [name for name in required if not (MODELS_DIR / name).is_file()]
    if not missing:
        return

    try:
        from huggingface_hub import hf_hub_download
    except Exception as exc:
        logger.warning("huggingface_hub tidak tersedia untuk mengunduh model ONNX: %s", exc)
        return

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for fname in (*missing, "mdeberta_xnli_labels.json"):
        target = MODELS_DIR / fname
        if target.is_file():
            continue
        try:
            hf_hub_download(repo_id=repo_id, filename=fname, local_dir=str(MODELS_DIR))
            logger.info("Model/metadata %s berhasil diunduh dari %s", fname, repo_id)
        except Exception as exc:
            if fname in missing:
                logger.warning("Gagal mengunduh %s dari %s (lanjutkan dengan fallback): %s", fname, repo_id, exc)


def _resolve_m1_scorer() -> P.M1ScoringCore | None:
    m1_dir_str = os.environ.get("M1_DIR", "").strip()
    if not m1_dir_str and (ROOT / "m1_artifacts").is_dir():
        m1_dir_str = str(ROOT / "m1_artifacts")
    if not m1_dir_str:
        return None

    m1_dir = Path(m1_dir_str)
    if not m1_dir.is_dir():
        return None

    M1Meta.M1_ARTIFACTS = (m1_dir / "artifacts") if (m1_dir / "artifacts").is_dir() else m1_dir
    bundle = next(
        (
            cand
            for cand in (
                m1_dir / "tpp_catboost_pipeline.pkl",
                m1_dir / "artifacts" / "tpp_catboost_pipeline.pkl",
            )
            if cand.is_file()
        ),
        None,
    )
    if bundle is None:
        return None
    M1Meta.M1_ARTIFACTS = bundle.parent

    excel_name = "Participants of Telkom AI Connect Events (Syhthesized).xlsx"
    data_candidates = (m1_dir / excel_name, m1_dir / "data" / excel_name, P.M1_DATA)
    data_path = next((p for p in data_candidates if p.is_file()), None)
    if data_path is None:
        return None
    return P.M1ScoringCore(bundle_path=bundle, data_path=data_path)


def _build_engine() -> m2_chat.ChatEngine:
    _ensure_onnx_models()
    runtime_mode = os.environ.get("M2_RUNTIME_MODE", "cloud").strip() or "cloud"
    use_nli = os.environ.get("USE_NLI", "false").strip().lower() in {"1", "true", "yes", "on"}

    _, provider, notes = m2_chat.resolve_profile(runtime_mode, None, None)
    for note in notes:
        logger.info("Runtime note: %s", note)

    nli_gate = NLIGate.ZeroShotNLIGate(use_nli=use_nli)
    scorer = _resolve_m1_scorer()
    return m2_chat.ChatEngine(provider, scorer=scorer, nli_gate=nli_gate)


@asynccontextmanager
async def lifespan(application: FastAPI):
    if getattr(application.state, "engine_lock", None) is None:
        application.state.engine_lock = threading.Lock()
    if getattr(application.state, "engine", None) is None:
        application.state.engine = _build_engine()
        application.state._owns_engine = True
    try:
        yield
    finally:
        if getattr(application.state, "_owns_engine", False):
            eng = getattr(application.state, "engine", None)
            if eng is not None and hasattr(eng, "close"):
                eng.close()


app = FastAPI(
    title="Arkavidia M2 Audience Fit API",
    version="0.2.0",
    lifespan=lifespan,
)

_cors_raw = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
_cors_origins = [o.strip() for o in _cors_raw.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials="*" not in _cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_engine(request: Request) -> Any:
    eng = getattr(request.app.state, "engine", None)
    if eng is None:
        with _ENGINE_INIT_LOCK:
            eng = getattr(request.app.state, "engine", None)
            if eng is None:
                eng = _build_engine()
                request.app.state.engine = eng
                request.app.state._owns_engine = True
    return eng


def _get_lock(request: Request) -> threading.Lock:
    lock = getattr(request.app.state, "engine_lock", None)
    if lock is None:
        lock = _DEFAULT_ENGINE_LOCK
        request.app.state.engine_lock = lock
    return lock


def _allowed_chart_roots() -> list[Path]:
    roots: list[Path] = [CHARTS_DIR]
    m1_artifacts = getattr(M1Meta, "M1_ARTIFACTS", None)
    if isinstance(m1_artifacts, Path):
        roots.append(m1_artifacts)
    m1_dir_str = os.environ.get("M1_DIR", "").strip()
    if m1_dir_str:
        m1_dir = Path(m1_dir_str)
        roots.extend([m1_dir, m1_dir / "artifacts"])
    elif (ROOT / "m1_artifacts").is_dir():
        roots.append(ROOT / "m1_artifacts")

    deduped: list[Path] = []
    seen: set[Path] = set()
    for r in roots:
        try:
            rr = r.resolve()
        except Exception:
            continue
        if rr not in seen:
            seen.add(rr)
            deduped.append(rr)
    return deduped


def _resolve_chart_url(chart_png: Any) -> str | None:
    if not chart_png:
        return None
    try:
        resolved = Path(str(chart_png)).resolve()
    except Exception:
        return None
    if resolved.suffix.lower() != ".png":
        return None
    for root in _allowed_chart_roots():
        if resolved.is_relative_to(root):
            return f"/api/charts/{resolved.name}"
    return None


def _sanitize_metrics(raw_metrics: dict[str, Any] | None) -> tuple[dict[str, Any], str | None]:
    metrics = dict(raw_metrics or {})
    chart_png = metrics.pop("chart_png", None)
    llm_error = metrics.pop("llm_error", None)
    if llm_error:
        logger.warning("LLM error suppressed from response metrics: %s", llm_error)
    return metrics, _resolve_chart_url(chart_png)


def _run_ask_locked(engine: Any, lock: threading.Lock, req: ChatRequest, on_token=None):
    with lock:
        has_top_n = hasattr(engine, "top_n")
        prev_top_n = getattr(engine, "top_n", 5)
        if has_top_n:
            engine.top_n = req.top_n
        try:
            return engine.ask(req.query, on_token=on_token, show_debug=req.show_debug)
        finally:
            if has_top_n:
                engine.top_n = prev_top_n


def _sse_frame(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@app.get("/")
def root() -> dict[str, str]:
    return {
        "service": "Arkavidia M2 Audience Fit API",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health(request: Request) -> dict[str, Any]:
    engine = _get_engine(request)
    retriever = getattr(engine, "retriever", None)
    nli_gate = getattr(engine, "nli_gate", None)
    provider = getattr(engine, "provider", None)
    profile = getattr(engine, "profile", None)
    scorer = getattr(engine, "scorer", None)
    m1_meta = getattr(engine, "m1_meta", None)

    if provider is not None and hasattr(provider, "providers"):
        llm_providers = [getattr(p, "name", "unknown") for p in provider.providers]
    elif provider is not None:
        llm_providers = [getattr(provider, "name", "unknown")]
    else:
        llm_providers = []

    m1_model_id = getattr(scorer, "model_id", None)
    if not m1_model_id and isinstance(m1_meta, dict):
        m1_model_id = m1_meta.get("model_id")

    return {
        "status": "ok",
        "embed_provider": getattr(retriever, "embed_provider", "unknown"),
        "index_version": getattr(retriever, "index_version", "unknown"),
        "nli_ready": bool(getattr(nli_gate, "ready", False)),
        "llm_mode": getattr(profile, "key", None) or getattr(provider, "name", "unknown"),
        "llm_providers": llm_providers,
        "m1_model_id": m1_model_id or "unknown",
    }


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest, request: Request) -> ChatResponse:
    try:
        engine = _get_engine(request)
        lock = _get_lock(request)
        turn = _run_ask_locked(engine, lock, req)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unhandled error during /api/chat")
        raise HTTPException(status_code=500, detail="Terjadi kesalahan internal saat memproses permintaan.")
    metrics, chart_url = _sanitize_metrics(turn.metrics)
    return ChatResponse(
        status=turn.status,
        answer=turn.answer,
        table_md=turn.table_md or "",
        metrics=metrics,
        validator=dict(turn.validator or {}),
        chart_url=chart_url,
    )


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest, request: Request) -> StreamingResponse:
    engine = _get_engine(request)
    lock = _get_lock(request)
    ev_queue: queue.Queue[tuple[str, Any]] = queue.Queue()

    def _worker() -> None:
        try:
            turn = _run_ask_locked(
                engine,
                lock,
                req,
                on_token=lambda tok: ev_queue.put(("token", tok)),
            )
            ev_queue.put(("result", turn))
        except Exception:
            logger.exception("Unhandled error during /api/chat/stream")
            ev_queue.put(("error", "Terjadi kesalahan internal saat memproses permintaan."))
        finally:
            ev_queue.put(("eof", None))

    threading.Thread(target=_worker, daemon=True).start()

    async def _event_stream():
        while True:
            try:
                kind, payload = ev_queue.get_nowait()
            except queue.Empty:
                await asyncio.sleep(0.01)
                continue

            if kind == "token":
                if payload:
                    yield _sse_frame("token", {"text": str(payload)})
            elif kind == "result":
                turn = payload
                metrics, chart_url = _sanitize_metrics(turn.metrics)
                if turn.table_md:
                    yield _sse_frame("table", {"table_md": turn.table_md})
                yield _sse_frame(
                    "meta",
                    {
                        "status": turn.status,
                        "metrics": metrics,
                        "validator": dict(turn.validator or {}),
                        "chart_url": chart_url,
                    },
                )
                yield _sse_frame("done", {"status": turn.status})
            elif kind == "error":
                yield _sse_frame("error", {"detail": str(payload)})
                yield _sse_frame("done", {"status": "error"})
            elif kind == "eof":
                break

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/charts/{filename}")
def get_chart(filename: str) -> FileResponse:
    if not filename or Path(filename).name != filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid chart filename")
    if Path(filename).suffix.lower() != ".png":
        raise HTTPException(status_code=400, detail="Only .png charts are supported")

    for root in _allowed_chart_roots():
        target = (root / filename).resolve()
        if not target.is_relative_to(root):
            raise HTTPException(status_code=400, detail="Invalid chart path")
        if target.is_file():
            return FileResponse(path=target, media_type="image/png", filename=filename)

    raise HTTPException(status_code=404, detail="Chart not found")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api:app", host="0.0.0.0", port=int(os.environ.get("PORT", "7860")))
