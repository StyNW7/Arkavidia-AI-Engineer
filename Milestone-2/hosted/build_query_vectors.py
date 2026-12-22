"""Hitung vektor E5 untuk semua kueri baku. Jalankan ulang bila index atau mapping.py berubah.

    cd Milestone-2 && pip install -r service/requirements.txt && python -m hosted.build_query_vectors
"""
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "service"))
from audiencefit.mapping import TOPIC_LEXICON, map_target  # noqa: E402
from audiencefit.retrieval import FORMAT_TERMS, SEGMENT_TERMS, LIMIT_QUERIES  # noqa: E402

ART = ROOT / "service" / "artifacts"
# Contoh pada halaman (EXAMPLES di prototype/src/lib/meta.ts) ikut dihitung agar hasilnya sama persis dengan E5 penuh.
PAGE_EXAMPLES = [
    "Workshop hands-on AI coding di Bandung pada 6 Maret 2027 untuk developer dan mahasiswa teknik, kuota 25 undangan.",
    "AI Clinic untuk pemilik UMKM yang ingin memakai AI untuk pemasaran, 12 Mei 2027.",
    "Webinar etika AI untuk mahasiswa dan profesional muda, April 2027.",
]


class Recorder:
    """Retriever tiruan: mencatat kueri yang dibentuk map_target tanpa mencari apa pun."""

    def __init__(self):
        self.queries, self.by_id = {}, {}

    def search(self, query, facet="general", k=5):
        self.queries.setdefault(query, facet)
        return []


def fixed_queries(kb):
    rec = Recorder()

    def run(text):
        return map_target(text, rec, kb, date(2026, 12, 20))

    for text in ["kegiatan", *(FORMAT_TERMS.keys() - {"learning"}), "learning session", *(t[0] for t in SEGMENT_TERMS.values()), kb["cities"][0], "profesinya", "senior",
                 "kehadiran", "usia", "gaji", "email"]:
        run(text)
    for code, child in kb["taxonomy"].items():            # kalimat kueri topik sama untuk semua kode
        for term in TOPIC_LEXICON[code]:
            if run(term)["fields"]["topic"]["value"] == code:
                break
        else:
            raise SystemExit(f"topik {code} {child['name']} tidak terjangkau leksikon")
    facets = list(rec.queries.values())
    assert facets.count("topic") == len(kb["taxonomy"]) and facets.count("format") == len(FORMAT_TERMS)
    assert facets.count("audience") == len(SEGMENT_TERMS)
    assert set(LIMIT_QUERIES.values()) <= set(rec.queries)
    return [q for q, f in rec.queries.items() if f != "unknown_terms"]


def main():
    from audiencefit.retrieval import Embedder

    kb = json.loads((ART / "knowledge/kb.json").read_text(encoding="utf-8"))
    name = json.loads((ART / "index/index_config.json").read_text(encoding="utf-8"))["embed_model"]
    saved = [s["result"]["input"] for s in json.loads((ART / "demo_bundle.json").read_text(encoding="utf-8"))["scenarios"]]
    queries = list(dict.fromkeys(fixed_queries(kb) + [" ".join(t.split()) for t in saved + PAGE_EXAMPLES]))
    # Satu per satu, sama seperti Retriever.dense: padding batch menggeser angka di digit terakhir.
    embedder = Embedder(name)
    vectors = np.concatenate([embedder.queries([q]) for q in queries])
    np.savez_compressed(Path(__file__).parent / "query_vectors.npz", model=name, queries=np.array(queries), vectors=vectors)
    print(len(queries), "kueri,", vectors.shape)


if __name__ == "__main__":
    main()
