"""`AudienceFitRAG` untuk serverless: komponen inti sama, embedding dan LLM diganti versi hosted."""
from __future__ import annotations

import hashlib
import json
import os
from collections import OrderedDict
from datetime import date

from audiencefit.corpus import citation
from audiencefit.generation import SYSTEM_PROMPT, evidence_pack, template_explain, template_reason, validate
from audiencefit.mapping import map_target, parse_date, topic_matches
from audiencefit.pipeline import AudienceFitRAG

from .embedding import HostedEmbedder, HostedRetriever
from .groq import GroqError, call_groq, compact_pack, unsupported_wording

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

    def explain(self, mapping, scored, use_llm=None, system=None):
        pack = evidence_pack(mapping, scored, self.by_id, citation, self.config["n_explain"])
        base = template_explain(pack)
        meta = dict(mode="template", model=None, provider=None, usage=None, error=None)
        key = os.environ.get("GROQ_API_KEY", "").strip()
        raw = base
        if use_llm is not False and pack["candidates"]:
            if not key:
                meta["error"] = "GROQ_API_KEY tidak diatur; memakai template deterministik."
            else:
                digest = hashlib.sha256(json.dumps(compact_pack(pack), sort_keys=True).encode()).hexdigest()
                try:
                    if digest not in self._explained:
                        self._explained[digest] = call_groq(pack, system or SYSTEM_PROMPT, key)
                        if len(self._explained) > 128:
                            self._explained.popitem(last=False)
                    llm, usage = self._explained[digest]
                    # LLM hanya menulis alasan; ringkasan, asumsi, keterbatasan, rujukan, klarifikasi tetap dari bukti.
                    raw = dict(base, candidates=llm["candidates"])
                    meta.update(mode="llm", provider="groq", model=usage["model"], usage=usage)
                except GroqError as exc:
                    meta["error"] = f"Groq gagal, memakai template. {exc}"
        final, issues, claims = validate(raw, pack, origin=meta["mode"])
        if meta["mode"] == "llm":
            by_id = {c["candidate_id"]: c for c in pack["candidates"]}
            for c in final["candidates"]:
                wrong = unsupported_wording(c["reason"]) if c["source"] == "llm" else []
                if wrong:
                    issues.append(dict(stage="generation", check="alasan_kandidat", candidate=c["candidate_id"],
                                       detail="; ".join(wrong)))
                    c.update(reason=template_reason(by_id[c["candidate_id"]], pack),
                             source="template (alasan LLM ditolak guardrail)")
        if claims:
            issues.append(dict(stage="generation", check="ringkasan_target", detail=" | ".join(claims)))
        return pack, raw, final, issues, meta
