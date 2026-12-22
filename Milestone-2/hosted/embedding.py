"""Embedding kueri tanpa memuat model E5 (± 1,1 GB) di dalam fungsi serverless.

Hampir semua kueri retrieval adalah kalimat baku per facet (format, topik, segmen, batasan).
Vektornya dihitung sekali dengan model E5 yang sama (`build_query_vectors.py`) dan disimpan di
`query_vectors.npz`. Hanya teks bebas pengguna yang belum punya vektor; untuk itu retrieval memakai BM25
saja. Dampaknya terbatas pada topik di luar kamus dan daftar rujukan "istilah tak dikenal".
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audiencefit.retrieval import Retriever

VECTORS = Path(__file__).resolve().parent / "query_vectors.npz"


class EmbeddingUnavailable(RuntimeError):
    pass


class HostedEmbedder:
    """Pengganti `Embedder` dengan antarmuka `queries()` yang sama."""

    def __init__(self, name, path=VECTORS):
        data = np.load(path, allow_pickle=False)
        if str(data["model"]) != name:
            raise ValueError(f"query_vectors.npz dibuat untuk {data['model']}, bukan {name}")
        self.name = name
        self.known = dict(zip(data["queries"].tolist(), data["vectors"]))
        self.dim = data["vectors"].shape[1]

    def vector(self, text):
        if text in self.known:
            return self.known[text]
        raise EmbeddingUnavailable(text[:80])

    def queries(self, texts):
        return np.stack([self.vector(t) for t in texts]).astype("float32")

    def can(self, text):
        return text in self.known


class HostedRetriever(Retriever):
    """Sama dengan `Retriever`; hanya menambah jalur BM25 saat embedding teks bebas tidak tersedia."""

    def search(self, query, facet="general", k=5):
        if self.embedder.can(query):
            return super().search(query, facet=facet, k=k)
        rows = [dict(chunk_id=cid, dense=None, bm25=sc, rrf=1.0 / (self.rrf_k + r + 1), routed=False,
                     score=1.0 / (self.rrf_k + r + 1), rank=r + 1)
                for r, (cid, sc) in enumerate(self.lexical(query)[:k])]
        return rows
