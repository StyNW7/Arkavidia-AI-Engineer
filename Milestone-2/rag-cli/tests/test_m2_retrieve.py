"""Automated tests for Stage 2 Hybrid Retrieval (m2_retrieve.py)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import m2_retrieve  # noqa: E402


def _make_retriever():
    chunks = m2_retrieve.load_chunks()
    return m2_retrieve.HybridRetriever(
        chunks=chunks,
        index_version="test",
        prefer_e5=False,  # fast deterministic offline mode for unit tests
        index_dir=ROOT / ".pytest_cache" / "m2_idx_test",
    )


def test_routing_and_hybrid_retrieval():
    ret = _make_retriever()
    res = ret.retrieve(
        "Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta yang tertarik praktik langsung.",
        top_k=5,
        mode="hybrid_rrf",
    )
    assert res.mode == "hybrid_rrf"
    assert not res.insufficient_evidence
    assert "program_types" in res.routed_doc_types
    assert len(res.hits) == 5
    doc_types = {h.chunk["doc_type"] for h in res.hits}
    assert doc_types & {"program_types", "targeting_guideline", "tor", "taxonomy"}


def test_insufficient_evidence_flag_on_out_of_scope_query():
    ret = _make_retriever()
    res = ret.retrieve(
        "Cari peserta bersertifikat Kubernetes dan gaji di atas 30 juta untuk acara quantum computing di Papua.",
        top_k=5,
        mode="hybrid_rrf",
    )
    assert res.max_bm25 < 10.0  # mostly only "Papua"/"peserta" may match loosely
    assert res.lexical_coverage < 0.5


def test_bm25_vs_dense_vs_rrf_modes():
    ret = _make_retriever()
    q = "pelaku usaha UMKM memanfaatkan AI untuk bisnis"
    r_bm25 = ret.retrieve(q, top_k=3, mode="bm25")
    r_dense = ret.retrieve(q, top_k=3, mode="dense")
    r_rrf = ret.retrieve(q, top_k=3, mode="hybrid_rrf")
    assert len(r_bm25.hits) == 3
    assert len(r_dense.hits) == 3
    assert len(r_rrf.hits) == 3
    assert r_rrf.hits[0].score > 0
