from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import api  # noqa: E402
import m2_chat  # noqa: E402


class _FakeEngine:
    def __init__(self) -> None:
        self.top_n = 5
        self.retriever = SimpleNamespace(embed_provider="e5_onnx_int8", index_version="v_test_idx")
        self.nli_gate = SimpleNamespace(ready=True)
        self.profile = SimpleNamespace(key="gemini-2.5-flash")
        self.provider = SimpleNamespace(
            name="gemini",
            providers=[SimpleNamespace(name="gemini"), SimpleNamespace(name="groq")],
        )
        self.scorer = SimpleNamespace(model_id="C_Pruned_6TPP_5seed_CatBoost (test)")
        self.m1_meta = {"model_id": "C_Pruned_6TPP_5seed_CatBoost (test)"}
        self.calls: list[tuple[str, int, bool]] = []

    def ask(self, raw_query: str, on_token=None, show_debug: bool = False):
        self.calls.append((raw_query, self.top_n, show_debug))
        tokens = ["STATUS: ok\n", "Rekomendasi ", "kandidat ", "siap."]
        if on_token is not None:
            for tok in tokens:
                on_token(tok)
        chart_path = str(ROOT / "artifacts" / "charts" / "fake_chart.png")
        return m2_chat.Turn(
            status="ok",
            answer="".join(tokens),
            table_md="| # | ID |\n| 1 | G0001 |",
            metrics={"total_ms": 12.3, "top_n_used": self.top_n, "chart_png": chart_path},
            validator={"passed": True, "issues": []},
            plan=None,
        )


@pytest.fixture()
def client():
    fake = _FakeEngine()
    prev_engine = getattr(api.app.state, "engine", None)
    prev_owns = getattr(api.app.state, "_owns_engine", False)
    api.app.state.engine = fake
    api.app.state._owns_engine = False
    try:
        with TestClient(api.app) as tc:
            yield tc, fake
    finally:
        api.app.state.engine = prev_engine
        api.app.state._owns_engine = prev_owns


def test_health_endpoint(client):
    tc, _ = client
    resp = tc.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    for key in (
        "embed_provider",
        "index_version",
        "nli_ready",
        "llm_mode",
        "llm_providers",
        "m1_model_id",
    ):
        assert key in data
    assert data["embed_provider"] == "e5_onnx_int8"
    assert data["nli_ready"] is True
    assert data["llm_providers"] == ["gemini", "groq"]


def test_chat_validation_and_response(client):
    tc, fake = client
    bad = tc.post("/api/chat", json={"query": ""})
    assert bad.status_code == 422

    blank = tc.post("/api/chat", json={"query": "   "})
    assert blank.status_code == 422

    ok = tc.post("/api/chat", json={"query": "Workshop AI di Bandung", "top_n": 8})
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "ok"
    assert "Rekomendasi" in body["answer"]
    assert body["metrics"]["top_n_used"] == 8
    assert "chart_png" not in body["metrics"]
    assert "llm_error" not in body["metrics"]
    assert body["chart_url"] == "/api/charts/fake_chart.png"
    assert fake.top_n == 5


def test_chat_stream_sse(client):
    tc, _ = client
    with tc.stream("POST", "/api/chat/stream", json={"query": "Workshop AI Bandung", "top_n": 5}) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")
        raw_text = "".join(resp.iter_text())
    assert "event: token" in raw_text
    assert "event: table" in raw_text
    assert "event: meta" in raw_text
    assert "event: done" in raw_text


def test_charts_path_traversal_and_extension_blocked(client):
    tc, _ = client
    r1 = tc.get("/api/charts/..%2F..%2Fetc%2Fpasswd")
    assert r1.status_code in (400, 404)

    r2 = tc.get("/api/charts/bad.txt")
    assert r2.status_code in (400, 404)


def test_groq_provider_available_env(monkeypatch):
    prof = m2_chat.PROFILES["groq-llama3.3-70b"]
    prov = m2_chat.GroqProvider(prof)

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    ok, _ = prov.available()
    assert ok is False

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_dummy_key")
    ok2, _ = prov.available()
    assert ok2 is True


def test_fallback_chain_failover_gemini_to_groq():
    class _FailingGemini(m2_chat.LLMProvider):
        name = "gemini"

        def available(self):
            return True, "ok"

        def stream(self, messages):
            raise RuntimeError("429 ResourceExhausted")
            yield  # pragma: no cover

    class _WorkingGroq(m2_chat.LLMProvider):
        name = "groq"

        def available(self):
            return True, "ok"

        def stream(self, messages):
            yield "STATUS: ok\n"
            yield "Dari Groq fallback."

    chain = m2_chat.FallbackChainProvider(
        [
            _FailingGemini(m2_chat.PROFILES["gemini-2.5-flash"]),
            _WorkingGroq(m2_chat.PROFILES["groq-llama3.3-70b"]),
        ]
    )
    out = "".join(chain.stream([{"role": "user", "content": "test"}]))
    assert "Dari Groq fallback." in out
    assert chain.active_name == "groq"
    assert chain.profile.serve_ctx == m2_chat.PROFILES["groq-llama3.3-70b"].serve_ctx


def test_groq_provider_stream_sse_parsing(monkeypatch):
    class _FakeResp:
        def __init__(self, lines: list[bytes]) -> None:
            self._lines = lines

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def __iter__(self):
            return iter(self._lines)

    seen_auth: list[str] = []

    def _fake_urlopen(req, timeout=60):
        seen_auth.append(req.get_header("Authorization"))
        return _FakeResp(
            [
                b": keep-alive\n",
                b"data:\n",
                b"data:   \n",
                b"data: keepalive-non-json\n",
                b'data: {"choices": [{"delta": {"content": "Halo "}}]}\n',
                b'data: {"choices": [{"delta": {"content": "dunia"}}], "x_groq": {"usage": {"prompt_tokens": 11, "completion_tokens": 2}}}\n',
                b"data: [DONE]\n",
                b'data: {"choices": [{"delta": {"content": "ignored"}}]}\n',
            ]
        )

    monkeypatch.setenv("GROQ_API_KEY", "  gsk_spaced_key  ")
    monkeypatch.setattr(m2_chat.urllib.request, "urlopen", _fake_urlopen)

    prov = m2_chat.GroqProvider(m2_chat.PROFILES["groq-llama3.3-70b"])
    assert prov.available() == (True, "ok")
    text = "".join(prov.stream([{"role": "user", "content": "hi"}]))
    assert text == "Halo dunia"
    assert seen_auth == ["Bearer gsk_spaced_key"]
    assert prov.stats == {"prompt_tokens": 11, "out_tokens": 2}

    monkeypatch.setenv("GROQ_API_KEY", "   ")
    assert prov.available()[0] is False


def test_fallback_chain_raises_when_all_providers_fail():
    class _FailProv(m2_chat.LLMProvider):
        def __init__(self, profile, name):
            super().__init__(profile)
            self.name = name

        def stream(self, messages):
            raise RuntimeError(f"{self.name} down")
            yield  # pragma: no cover

    chain = m2_chat.FallbackChainProvider(
        [
            _FailProv(m2_chat.PROFILES["gemini-2.5-flash"], "gemini"),
            _FailProv(m2_chat.PROFILES["groq-llama3.3-70b"], "groq"),
        ]
    )
    with pytest.raises(RuntimeError, match="Semua provider gagal"):
        list(chain.stream([{"role": "user", "content": "test"}]))


def test_resolve_m1_scorer_missing_m1_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("M1_DIR", str(tmp_path / "does_not_exist"))
    assert api._resolve_m1_scorer() is None


def test_resolve_profile_preserves_partial_cloud_notes(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_only_groq")
    prof, prov, notes = m2_chat.resolve_profile("cloud", None, None)
    assert prov.name == "groq"
    assert prof.key == "groq-llama3.3-70b"
    assert any("gemini-2.5-flash" in n for n in notes)


def test_chat_sanitizes_llm_error_and_serves_m1_static_chart(monkeypatch, tmp_path):
    m1_dir = tmp_path / "m1_flat"
    m1_dir.mkdir()
    static_png = m1_dir / "catboost_feature_importance_shap.png"
    static_png.write_bytes(b"\x89PNG\r\n\x1a\n")

    monkeypatch.setenv("M1_DIR", str(m1_dir))
    monkeypatch.setattr(api.M1Meta, "M1_ARTIFACTS", m1_dir)

    class _ErrChartEngine(_FakeEngine):
        def ask(self, raw_query: str, on_token=None, show_debug: bool = False):
            return m2_chat.Turn(
                status="ok",
                answer="Ringkasan aman",
                table_md="",
                metrics={
                    "total_ms": 5.0,
                    "chart_png": str(static_png),
                    "llm_error": "RuntimeError: secret stacktrace",
                },
                validator={"passed": True, "issues": []},
                plan=None,
            )

    prev_engine = getattr(api.app.state, "engine", None)
    prev_owns = getattr(api.app.state, "_owns_engine", False)
    api.app.state.engine = _ErrChartEngine()
    api.app.state._owns_engine = False
    try:
        with TestClient(api.app) as tc:
            resp = tc.post("/api/chat", json={"query": "Tampilkan SHAP M1"})
            assert resp.status_code == 200
            body = resp.json()
            assert "chart_png" not in body["metrics"]
            assert "llm_error" not in body["metrics"]
            assert body["chart_url"] == "/api/charts/catboost_feature_importance_shap.png"

            img = tc.get(body["chart_url"])
            assert img.status_code == 200
            assert img.headers.get("content-type") == "image/png"
    finally:
        api.app.state.engine = prev_engine
        api.app.state._owns_engine = prev_owns
