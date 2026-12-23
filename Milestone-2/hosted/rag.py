"""`AudienceFitRAG` untuk serverless: seluruh komponen inti sama, hanya embedding yang diganti versi hosted."""
from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from datetime import date

from audiencefit.llm_groq import compact_pack
from audiencefit.mapping import map_target, parse_date, topic_matches
from audiencefit.pipeline import AudienceFitRAG

from .embedding import HostedEmbedder, HostedRetriever

BM25_NOTE = ("Embedding untuk teks bebas tidak tersedia di layanan ini, sehingga pencarian istilah/topik di luar kamus "
             "memakai BM25 saja. Kueri baku per facet tetap memakai vektor E5.")


class HostedRAG(AudienceFitRAG):
    def __init__(self, art_dir):
        config = json.loads((art_dir / "index/index_config.json").read_text(encoding="utf-8"))
        super().__init__(art_dir, embedder=HostedEmbedder(config["embed_model"]))
        self.retriever = HostedRetriever(self.chunks, self.index, self.embedder, **config["retrieval"])
        self._explained: OrderedDict[str, tuple] = OrderedDict()

    def map(self, description, reference_date=None):
        try:
            ref = date.fromisoformat(reference_date or self.config["reference_date"])
            parse_date(" ".join(description.split()), ref)
        except ValueError as exc:
            raise ValueError("Tanggal tidak valid (mis. 31 Februari)") from exc
        text = " ".join(description.split())
        needs_topic = not topic_matches(text)             # kemiripan embedding hanya dipakai bila leksikon kosong
        embedder = self.embedder if needs_topic and self.embedder.can(text) else None
        out = map_target(description, self.retriever, self.kb, ref, embedder, self.topic_vectors,
                         default_top_k=self.config["default_top_k"], k_chunks=self.config["k_chunks"])
        free_text = out["unknown_terms"] or (needs_topic and out["fields"]["topic"]["value"] is None)
        if free_text and not self.embedder.can(text):
            out["notes"].append(BM25_NOTE)
        return out

    def score(self, mapping, location_policy=None, top_k=None):
        scored = super().score(mapping, location_policy, top_k)
        if not scored["summary"]["n_candidates"]:         # tanggal terlalu awal: belum ada riwayat yang terlihat
            raise ValueError("Tanggal acara berada sebelum akhir periode pelatihan model M1.")
        return scored

    def call_llm(self, pack, provider, system):
        """Permintaan yang sama persis tidak dikirim dua kali ke paket gratis Groq."""
        digest = hashlib.sha256(json.dumps([compact_pack(pack), system], sort_keys=True).encode()).hexdigest()
        if digest not in self._explained:
            self._explained[digest] = super().call_llm(pack, provider, system)
            if len(self._explained) > 128:
                self._explained.popitem(last=False)
        return self._explained[digest]
