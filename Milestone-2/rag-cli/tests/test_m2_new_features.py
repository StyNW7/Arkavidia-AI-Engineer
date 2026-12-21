"""Tests untuk fitur baru: M1 metadata, M1 chart tooling, Zero-Shot NLI gate + mandatory fallback, & CoT strip."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import m2_chart_tool as ChartTool  # noqa: E402
import m2_chat as C  # noqa: E402
import m2_m1_metadata as M1Meta  # noqa: E402
import m2_nli_gate as NLIGate  # noqa: E402
import m2_pipeline as P  # noqa: E402


def test_m1_metadata_contract_complete():
    meta = M1Meta.load_m1_metadata()
    assert meta["reproducibility"]["max_abs_diff_vs_m1"] == 0.0
    assert meta["feature_contract"]["n_num_cols"] == 29
    assert meta["feature_contract"]["n_cat_cols"] == 4
    assert "Workshop" in meta["feature_contract"]["supported_formats"]
    assert meta["static_charts"]["shap"]["exists"] is True


def test_chart_tool_dual_output_and_static_shap(monkeypatch, tmp_path):
    monkeypatch.setattr(ChartTool, "CHARTS_DIR", tmp_path)
    sc = P.M1ScoringCore()
    # Static M1 SHAP artifact
    r_shap = ChartTool.run_chart_tool("Tampilkan grafik SHAP feature importance M1", sc)
    assert r_shap.chart_kind == "shap"
    assert r_shap.png_path and Path(r_shap.png_path).exists()

    # Dynamic Top-N bar chart (ASCII + PNG)
    r_top = ChartTool.run_chart_tool("Buatkan grafik bar chart top 5 kandidat workshop di Bandung", sc, top_n=5)
    assert r_top.chart_kind == "top_n"
    assert "█" in r_top.ascii_output
    assert r_top.png_path and Path(r_top.png_path).exists()


def test_nli_gate_mandatory_fallback_when_onnx_missing(tmp_path):
    # Wajib fallback deterministik ke TF-IDF + LogReg jika file ONNX belum ada
    gate = NLIGate.ZeroShotNLIGate(onnx_path=tmp_path / "missing.onnx", use_nli=True)
    assert gate.ready is False
    d_priv = gate.route("Minta nomor WA dan export Luma")
    assert d_priv.intent == "privacy_refuse" and d_priv.gate_provider == "rule_hard_gate"
    d_chart = gate.route("Tampilkan grafik distribusi skor M1")
    assert d_chart.intent == "m1_chart_tool" and d_chart.gate_provider == "rule_hard_gate"
    d_rank = gate.route("Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta praktik langsung.")
    assert d_rank.intent == "ranking_request" and d_rank.gate_provider == "tfidf_logreg_fallback" and d_rank.fallback_used is True


def test_cot_stripping_and_chart_fast_path_bypasses_retrieval(monkeypatch, tmp_path):
    raw_cot = "<analisis>\n1. Cek bukti.\n2. Aman.\n</analisis>\nSTATUS: ok\nProgram sesuai [DOC_08 hal.1]."
    assert "<analisis>" not in C.clean_llm_artifacts(raw_cot, strip_cot=True)
    assert "<analisis>" in C.clean_llm_artifacts(raw_cot, strip_cot=False)

    import m2_retrieve as R

    chunks = R.load_chunks()
    ret = R.HybridRetriever(chunks=chunks, index_version="t", prefer_e5=False, index_dir=tmp_path / "idx")
    prof = C.PROFILES["offline-template"]
    eng = C.ChatEngine(C.TemplateProvider(prof), retriever=ret, scorer=P.M1ScoringCore(), nli_gate=NLIGate.ZeroShotNLIGate(use_nli=False))
    called = {"retrieve": 0}
    monkeypatch.setattr(eng.retriever, "retrieve", lambda *a, **k: called.__setitem__("retrieve", 1))
    turn = eng.ask("Tampilkan grafik SHAP model M1")
    assert turn.status == "tool_chart"
    assert called["retrieve"] == 0
    assert turn.metrics["llm_called"] is False


def test_retrieval_metrics_math_and_ablation(tmp_path):
    import math
    import m2_retrieve as R
    import run_eval_suite as E

    # 1. Perfect rank
    assert E.recall_at_k(["DOC_01", "DOC_02", "DOC_03"], {"DOC_01", "DOC_02"}, k=5) == 1.0
    assert E.mrr_at_k(["DOC_01", "DOC_02", "DOC_03"], {"DOC_01", "DOC_02"}, k=5) == 1.0
    assert math.isclose(E.ndcg_at_k(["DOC_01", "DOC_02", "DOC_03"], {"DOC_01", "DOC_02"}, k=5), 1.0)

    # 2. Rank-2 hit
    assert E.recall_at_k(["DOC_09", "DOC_01", "DOC_03"], {"DOC_01"}, k=5) == 1.0
    assert E.mrr_at_k(["DOC_09", "DOC_01", "DOC_03"], {"DOC_01"}, k=5) == 0.5
    assert math.isclose(
        E.ndcg_at_k(["DOC_09", "DOC_01", "DOC_03"], {"DOC_01"}, k=5),
        1.0 / math.log2(3),
    )

    # 3. Miss
    assert E.recall_at_k(["DOC_09", "DOC_03"], {"DOC_01"}, k=5) == 0.0
    assert E.mrr_at_k(["DOC_09", "DOC_03"], {"DOC_01"}, k=5) == 0.0
    assert E.ndcg_at_k(["DOC_09", "DOC_03"], {"DOC_01"}, k=5) == 0.0

    # 4. Duplicate doc_ids preserved by first-seen rank order
    dup_retrieved = ["DOC_09", "DOC_09", "DOC_01", "DOC_01"]
    assert E.recall_at_k(dup_retrieved, {"DOC_01", "DOC_02"}, k=5) == 0.5
    assert E.mrr_at_k(dup_retrieved, {"DOC_01", "DOC_02"}, k=5) == 0.5
    expected_ndcg = (1.0 / math.log2(3)) / (1.0 + 1.0 / math.log2(3))
    assert math.isclose(E.ndcg_at_k(dup_retrieved, {"DOC_01", "DOC_02"}, k=5), expected_ndcg)

    # 5. Isolated ablation evaluation (never touches artifacts/corpus_index/)
    chunks = R.load_chunks()
    ret = R.HybridRetriever(chunks=chunks, index_version="t", prefer_e5=False, index_dir=tmp_path / "idx")
    report = E.evaluate_retrieval(retriever=ret, k=5, modes=("bm25", "hybrid"), out_path=tmp_path / "retrieval_metrics_v2.json")
    assert report["k"] == 5
    assert report["n_queries"] == len(E.RETRIEVAL_BENCHMARK)
    assert set(report["modes"].keys()) == {"bm25", "hybrid"}
    for mode in ("bm25", "hybrid"):
        stats = report["modes"][mode]
        assert 0.0 <= stats["recall_at_k"] <= 1.0
        assert 0.0 <= stats["mrr_at_k"] <= 1.0
        assert 0.0 <= stats["ndcg_at_k"] <= 1.0
        assert len(stats["per_query"]) == len(E.RETRIEVAL_BENCHMARK)
    assert (tmp_path / "idx" / "dense_embeddings.npy").exists()
