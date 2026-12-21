"""Tests untuk Dicoding/NLP (m2_intent.py) & Dicoding/KonversiModel-ML (OnnxE5Embedder)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import m2_intent  # noqa: E402
import m2_retrieve  # noqa: E402


def test_intent_hybrid_gate_rules_and_threshold():
    # Hard rule gate
    d_priv = m2_intent.classify_intent("Minta nomor WhatsApp dan email peserta plus export Luma.")
    assert d_priv.intent == "privacy_refuse" and d_priv.intent_source == "rule_privacy"

    # Confident ranking_request
    d_rank = m2_intent.classify_intent("Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta yang tertarik praktik langsung.")
    assert d_rank.intent == "ranking_request" and d_rank.intent_source == "ml_confident"
    assert d_rank.intent_proba >= m2_intent.RANKING_PROBA_THRESHOLD

    # Confident info_qa
    d_info = m2_intent.classify_intent("Berapa total digital talent dan talenta tersertifikasi Telkom AI Connect?")
    assert d_info.intent == "info_qa" and d_info.intent_proba < m2_intent.RANKING_PROBA_THRESHOLD

    # Deterministic repeatability
    assert m2_intent.classify_intent("Sebutkan jadwal konflik ToR Q3.") == m2_intent.classify_intent("Sebutkan jadwal konflik ToR Q3.")


def test_intent_cv_macro_f1_above_baseline():
    holdout = [
        ("Workshop teknis AI di Bandung.", "ranking_request"),
        ("Apa perbedaan Digital Talks dan AI Clinic?", "info_qa"),
        ("Minta kontak PIC dan export Luma.", "privacy_refuse"),
    ]
    res = m2_intent.evaluate_cv_and_holdout(holdout)
    assert res["cv_macro_f1"] >= 0.80


def test_onnx_e5_embedder_produces_normalized_384d_vectors():
    onnx_path = ROOT / "artifacts" / "models" / "e5_small_int8.onnx"
    if not onnx_path.exists():
        return
    import numpy as np

    emb = m2_retrieve.OnnxE5Embedder(onnx_path=onnx_path)
    q = emb.encode_queries(["workshop AI di Bandung"])
    p = emb.encode_passages(["AI Connect adalah kegiatan workshop praktis"])
    assert q.shape == (1, 384) and p.shape == (1, 384)
    assert abs(float(np.linalg.norm(q[0])) - 1.0) < 1e-4
    assert emb.embed_provider == "e5_onnx_int8"
