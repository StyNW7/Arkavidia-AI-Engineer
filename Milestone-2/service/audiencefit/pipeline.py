"""Orkestrasi end-to-end: deskripsi -> retrieval -> pemetaan -> scoring M1 -> generation -> guardrail.

Kelas `AudienceFitRAG` memuat seluruh artefak dari satu folder sehingga notebook,
endpoint FastAPI, dan prototype web memakai kode dan artefak yang sama.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .corpus import citation, page_label
from .generation import SYSTEM_PROMPT, call_claude, evidence_pack, template_explain, validate
from .llm_groq import call_groq
from .mapping import map_target
from .retrieval import Embedder, Retriever
from .scoring import score_target

RANK_COLUMNS = ["display_rank", "rank", "pid", "score", "percentile", "operational_rank", "prior_count",
                "recency_days", "recent_90_count", "same_format_count", "title_similarity_max", "domicile",
                "domicile_match", "limited_history", "topic_same_child", "topic_same_parent", "factors", "history"]


def jsonable(obj):
    """Ubah objek numpy/pandas menjadi tipe JSON standar."""
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if (obj is None or math.isnan(obj)) else round(float(obj), 6)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return obj.isoformat()[:10]
    if obj is pd.NA or obj is pd.NaT:
        return None
    return obj


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class AudienceFitRAG:
    def __init__(self, art_dir, embedder=None):
        import faiss
        import joblib

        self.art = Path(art_dir)
        self.config = json.loads((self.art / "config.json").read_text(encoding="utf-8"))
        self.chunks = [json.loads(l) for l in (self.art / "corpus/chunks.jsonl").read_text(encoding="utf-8").splitlines()]
        self.by_id = {c["chunk_id"]: c for c in self.chunks}
        self.index_config = json.loads((self.art / "index/index_config.json").read_text(encoding="utf-8"))
        self.embedder = embedder or Embedder(self.index_config["embed_model"])
        self.index = faiss.read_index(str(self.art / "index/faiss.index"))
        self.retriever = Retriever(self.chunks, self.index, self.embedder, **self.index_config["retrieval"])
        self.kb = json.loads((self.art / "knowledge/kb.json").read_text(encoding="utf-8"))
        self.topic_vectors = np.load(self.art / "knowledge/taxonomy_vectors.npy")
        self.bundle = joblib.load(self.art / "model/audience_fit.joblib")
        self.bundle_sha = file_sha(self.art / "model/audience_fit.joblib")
        self.history = pd.read_csv(self.art / "model/history.csv", parse_dates=["date", "registered"])
        self.domicile = pd.read_csv(self.art / "model/domicile.csv")

    # ---- komponen terpisah (dipakai notebook untuk demonstrasi per tahap) -------------------
    def map(self, description, reference_date=None):
        ref = date.fromisoformat(reference_date or self.config["reference_date"])
        return map_target(description, self.retriever, self.kb, ref, self.embedder, self.topic_vectors,
                          default_top_k=self.config["default_top_k"], k_chunks=self.config["k_chunks"])

    def score(self, mapping, location_policy=None, top_k=None):
        f = mapping["fields"]
        policy = location_policy or self.config["location_policy"]
        location = None if policy == "ignore" else f["location"]["value"]
        return score_target(mapping["model_input"], self.bundle, self.history, self.domicile, self.kb,
                            topic=f["topic"]["value"], location=location, location_policy=policy,
                            top_k=top_k or mapping["model_input"]["top_k"])

    @staticmethod
    def provider():
        """LLM yang siap dipakai menurut kunci di variabel lingkungan: Claude bila ada, lalu Groq (gratis)."""
        for name, env in (("anthropic", "ANTHROPIC_API_KEY"), ("groq", "GROQ_API_KEY")):
            if os.environ.get(env, "").strip():
                return name
        return None

    def call_llm(self, pack, provider, system):
        if provider == "anthropic":
            return call_claude(pack, model=self.config["llm_model"], effort=self.config["llm_effort"], system=system)
        return call_groq(pack, os.environ["GROQ_API_KEY"].strip(), system=system)

    def explain(self, mapping, scored, use_llm=None, system=None):
        pack = evidence_pack(mapping, scored, self.by_id, citation, self.config["n_explain"])
        use_llm = self.config["use_llm"] if use_llm is None else use_llm
        meta = dict(mode="template", model=None, provider=None, usage=None, error=None)
        raw = template_explain(pack)
        provider = self.provider()
        if use_llm and pack["candidates"]:
            if provider is None:
                meta["error"] = "API key LLM tidak diatur; memakai template deterministik."
            else:
                try:
                    llm, usage = self.call_llm(pack, provider, system or SYSTEM_PROMPT)
                    # Groq hanya menulis alasan; ringkasan, asumsi, keterbatasan, dan klarifikasi tetap dari bukti.
                    raw = llm if provider == "anthropic" else dict(raw, candidates=llm["candidates"])
                    meta.update(mode="llm", provider=provider, model=usage["model"], usage=usage)
                except Exception as exc:                  # jaringan, kuota, atau penolakan -> template
                    meta["error"] = f"LLM gagal, memakai template. {type(exc).__name__}: {str(exc)[:200]}"
        final, issues, summary_claims = validate(raw, pack, origin=meta["mode"])
        if summary_claims:
            issues.append(dict(stage="generation", check="ringkasan_target", detail=" | ".join(summary_claims)))
        return pack, raw, final, issues, meta

    # ---- alur lengkap ------------------------------------------------------------------------
    def run(self, description, top_k=None, location_policy=None, use_llm=None, reference_date=None, scenario=None):
        t0 = datetime.now(timezone.utc)
        mapping = self.map(description, reference_date)
        if top_k:
            mapping["model_input"]["top_k"] = int(top_k)
        scored = self.score(mapping, location_policy, top_k)
        pack, raw, final, issues, meta = self.explain(mapping, scored, use_llm)
        ranking = scored["ranking"]
        cols = [c for c in RANK_COLUMNS if c in ranking.columns]
        retrieval = {}
        for facet, block in mapping["retrieval"].items():
            rows = []
            for r in block["rows"]:
                c = self.by_id[r["chunk_id"]]
                rows.append(dict(r, citation=citation(c), doc_title=c["doc_title"], section=c["section"],
                                 pages=page_label(c), snippet=c["text"][:280]))
            retrieval[facet] = dict(query=block["query"], value=block["value"], rows=rows)
        result = dict(
            run_id=f"run-{t0:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}", created_utc=t0.isoformat(timespec="seconds"),
            scenario=scenario, input=description, status=mapping["status"],
            target=dict(fields=mapping["fields"], assumptions=mapping["assumptions"],
                        clarifications=mapping["clarifications"], unsupported=mapping["unsupported"],
                        unknown_terms=mapping["unknown_terms"], notes=mapping["notes"]),
            retrieval=retrieval, model_input=mapping["model_input"], scoring=scored["summary"],
            ranking=ranking[cols].to_dict("records") if len(ranking) else [],
            operational=scored["operational"][["pid", "rank", "score"]].to_dict("records")
            if len(scored["operational"]) else [],
            explanation=final, explanation_raw=raw, guardrail=issues, generation=meta,
            provenance=dict(index_version=self.index_config["index_version"], embed_model=self.index_config["embed_model"],
                            model=f"M1 {self.bundle['trained']} (+ {self.bundle['choice']} operasional)",
                            bundle_sha256=self.bundle_sha[:16], m1_protocol=self.bundle["protocol"],
                            reference_date=mapping["reference_date"]),
        )
        return jsonable(result)

    @staticmethod
    def record(result):
        """Satu catatan evaluasi per eksekusi skenario (Panduan 4.5.3)."""
        refs = sorted({r["citation"] for b in result["retrieval"].values() for r in b["rows"] if r["supported"]})
        f = result["target"]["fields"]
        return dict(
            run_id=result["run_id"], scenario=result["scenario"], input=result["input"],
            index_version=result["provenance"]["index_version"], sources=refs,
            mapped={k: dict(value=v["label"], source=v["source"]) for k, v in f.items()},
            model=result["provenance"]["model"], bundle_sha256=result["provenance"]["bundle_sha256"],
            primary_method=result["scoring"].get("primary_method"), n_candidates=result["scoring"].get("n_candidates"),
            n_shown=result["scoring"].get("n_shown"), status=result["status"],
            top5=[r["pid"] for r in result["ranking"][:5]], generation=result["generation"]["mode"],
            guardrail_issues=len(result["guardrail"]), output_summary=result["explanation"]["target_summary"][:300],
        )
