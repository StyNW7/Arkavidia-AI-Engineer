"""Embedding, index FAISS + BM25, retrieval hibrida per facet, dan pemeriksaan dukungan chunk.

Tahap ini HANYA mengambil rujukan. Hasilnya dipakai pemetaan (sebagai bukti) dan generation.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np

EMBED_MODEL = "intfloat/multilingual-e5-base"
STOP = set("""yang dan atau di ke dari untuk dengan pada dalam ini itu adalah sebagai juga dapat bisa akan tidak
bukan ada oleh karena agar serta tetap lebih sangat para kami kita saya mereka secara bagi tentang hanya sudah
belum telah seperti setiap satu dua tiga ingin mau buat kegiatan acara event the a an of to in for and on with is
are be as by or at from this that it its into how what yang""".split())

# Dokumen yang diutamakan untuk setiap facet (Panduan M2 Bab 3.2).
ROUTES = {
    "format": ["program_types", "tor"],
    "topic": ["taxonomy", "tor"],
    "audience": ["targeting", "strategy"],
    "location": ["faq", "strategy", "targeting"],
    "limitation": ["faq", "strategy", "targeting"],
    "general": [],
    "unknown_terms": [],
    "clarify_format": ["program_types"],
    "clarify_topic": ["taxonomy"],
}

# Kueri retrieval khusus per atribut yang tidak tercatat (perbaikan setelah evaluasi G12).
LIMIT_QUERIES = {
    "profesi/jabatan individu": "apakah sistem boleh menyimpulkan profesi seseorang dari riwayat event",
    "tingkat keahlian": "atribut profesi atau tingkat keahlian tidak boleh dianggap fakta bila tidak didukung data",
    "kehadiran (hanya registrasi yang tercatat)": "apa bedanya registration dengan attendance kehadiran peserta",
    "atribut demografis": "jangan menggunakan atribut sensitif atau informasi pribadi sebagai dasar segmentasi",
    "atribut finansial": "jangan menggunakan atribut sensitif atau informasi pribadi sebagai dasar segmentasi",
    "data kontak pribadi": "apakah peserta menerima nama, email, dan phone number guest",
}
FORMAT_TERMS = {
    "workshop": (["workshop", "ai connect"], ["praktik", "hands-on", "aplikatif", "interaktif", "latihan", "pembelajaran"]),
    "webinar": (["webinar", "digital talks", "seminar"], ["edukatif", "online", "wawasan", "awareness", "pengetahuan"]),
    "clinic": (["ai clinic", "clinic", "konsultasi", "coaching"], ["1-on-1", "konsultatif", "permasalahan", "bisnis", "usaha"]),
    "panel": (["panel", "talkshow"], ["narasumber", "diskusi", "perspektif", "moderator", "insight"]),
    "learning": (["sesi pembelajaran", "learning session"], ["strategi", "pembelajaran", "monetisasi"]),
}
SEGMENT_TERMS = {
    "Student": ["student", "mahasiswa", "pelajar"],
    "Creator": ["creator", "kreator", "konten"],
    "Developer / Technical": ["developer", "technical", "teknis", "coding", "pemrograman"],
    "Business Owner": ["business owner", "pelaku usaha", "pemilik usaha", "umkm", "founder", "bisnis"],
    "Professional": ["professional", "profesional", "pekerjaan", "karier"],
}
DESCRIPTORS = ["karakteristik", "cenderung tertarik", "kategori", "segmen", "definisi", "kebutuhan", "indikasi relevansi",
               "prioritaskan", "cari audience"]


def tokenize(text: str):
    return [t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)?", text.lower()) if t not in STOP and len(t) > 1]


def passage_text(c):
    """Teks yang di-embed: judul dokumen dan bagian ikut disertakan sebagai konteks."""
    return f"{c['doc_title']} | {c['section']}\n{c['text']}"


class Embedder:
    """Pembungkus sentence-transformers dengan prefiks E5 (query:/passage:)."""

    def __init__(self, name=EMBED_MODEL, device=None):
        from sentence_transformers import SentenceTransformer

        self.name = name
        self.model = SentenceTransformer(name, device=device)
        self.dim = self.model.get_sentence_embedding_dimension()

    def _encode(self, texts, prefix):
        vec = self.model.encode([prefix + t for t in texts], batch_size=16, normalize_embeddings=True,
                                show_progress_bar=False, convert_to_numpy=True)
        return vec.astype("float32")

    def passages(self, texts):
        return self._encode(texts, "passage: ")

    def queries(self, texts):
        return self._encode(texts, "query: ")


def index_version(chunks, embed_model, chunk_cfg):
    payload = json.dumps([[c["chunk_id"], c["text"]] for c in chunks] + [embed_model, chunk_cfg],
                         ensure_ascii=False, sort_keys=True).encode()
    return "idx-" + hashlib.sha256(payload).hexdigest()[:12]


def build_index(chunks, embedder):
    import faiss

    vectors = embedder.passages([passage_text(c) for c in chunks])
    index = faiss.IndexFlatIP(vectors.shape[1])      # cosine (vektor sudah dinormalisasi), pencarian eksak
    index.add(vectors)
    return index, vectors


class Retriever:
    """Retrieval dense, BM25, dan hibrida (RRF + preferensi jenis dokumen per facet)."""

    def __init__(self, chunks, index, embedder, rrf_k=60, route_boost=0.5):
        from rank_bm25 import BM25Okapi

        self.chunks = chunks
        self.by_id = {c["chunk_id"]: c for c in chunks}
        self.index = index
        self.embedder = embedder
        self.bm25 = BM25Okapi([tokenize(passage_text(c)) for c in chunks])
        self.rrf_k = rrf_k
        self.route_boost = route_boost

    # ---- dasar ---------------------------------------------------------------------
    def dense(self, query, k=None):
        k = k or len(self.chunks)
        q = self.embedder.queries([query])
        scores, ids = self.index.search(q, k)
        return [(self.chunks[i]["chunk_id"], float(s)) for s, i in zip(scores[0], ids[0])]

    def lexical(self, query):
        s = self.bm25.get_scores(tokenize(query))
        order = np.argsort(-s, kind="stable")
        return [(self.chunks[i]["chunk_id"], float(s[i])) for i in order]

    def search_v1(self, query, k=5):
        """Versi awal: dense saja, satu kueri mentah, tanpa routing."""
        return [dict(chunk_id=cid, dense=sc, score=sc, rank=r + 1) for r, (cid, sc) in enumerate(self.dense(query, k))]

    def search(self, query, facet="general", k=5):
        """Versi akhir: fusi RRF dense+BM25, lalu bobot preferensi jenis dokumen sesuai facet."""
        dense = self.dense(query)
        lex = self.lexical(query)
        dmap = dict(dense)
        lmap = dict(lex)
        fused = {}
        for ranked in (dense, lex):
            for r, (cid, _) in enumerate(ranked):
                fused[cid] = fused.get(cid, 0.0) + 1.0 / (self.rrf_k + r + 1)
        preferred = ROUTES.get(facet, [])
        rows = []
        for cid, sc in fused.items():
            routed = self.by_id[cid]["doc_type"] in preferred
            rows.append(dict(chunk_id=cid, dense=dmap[cid], bm25=lmap[cid], rrf=sc, routed=routed,
                             score=sc * (1 + self.route_boost * routed)))
        rows.sort(key=lambda r: (-r["score"], r["chunk_id"]))
        for r, row in enumerate(rows, 1):
            row["rank"] = r
        return rows[:k]


# ---- Pemeriksaan dukungan: apakah chunk benar-benar membahas kebutuhan? ----------------
def _has_any(text, terms):
    return [t for t in terms if t in text]


def support_check(chunk, facet, value=None, taxonomy=None):
    """Nilai apakah chunk MENDUKUNG pemetaan facet (bukan sekadar menyinggung AI/kota).

    Mengembalikan (supported: bool, alasan: str).
    """
    t = chunk["text"].lower()
    if facet == "format" and value in FORMAT_TERMS:
        names, desc = FORMAT_TERMS[value]
        n, d = _has_any(t, names), _has_any(t, desc)
        ok = bool(n) and len(d) >= 2
        return ok, (f"menyebut {n[:2]} dan menjelaskan karakteristik ({', '.join(d[:3])})" if ok
                    else f"tidak menjelaskan format {value} (nama: {n[:2] or '-'}, penjelas: {d[:2] or '-'})")
    if facet == "topic" and value and taxonomy:
        child = taxonomy[value]
        name_tokens = [w for w in tokenize(child["name"]) if w != "ai"]
        hits = [w for w in name_tokens if w in t]
        code_hit = value in chunk["text"]
        ok = code_hit or (name_tokens and len(hits) / len(name_tokens) >= .6)
        return ok, (f"memuat kode {value}" if code_hit else
                    (f"memuat {len(hits)}/{len(name_tokens)} kata nama topik" if ok else
                     f"tidak membahas topik {value} {child['name']}"))
    if facet == "audience" and value in SEGMENT_TERMS:
        n, d = _has_any(t, SEGMENT_TERMS[value]), _has_any(t, DESCRIPTORS)
        ok = bool(n) and bool(d)
        return ok, (f"mendefinisikan segmen {value} ({', '.join(d[:2])})" if ok
                    else f"tidak mendefinisikan segmen {value}")
    if facet == "location":
        ok = "lokasi" in t and bool(_has_any(t, ["tersedia", "valid", "fitur", "feature", "andal", "city-level"]))
        return ok, "menjelaskan aturan penggunaan lokasi" if ok else "tidak membahas aturan lokasi"
    if facet == "limitation":
        need = {"kehadiran": [["attendance", "kehadiran", "hadir"], ["registration", "registrasi"]],
                "kontak": [["email", "phone", "kontak", "pii"], ["tidak", "jangan", "internal"]],
                "demografis": [["sensitif", "pribadi"], ["jangan", "tidak"]],
                "finansial": [["sensitif", "pribadi"], ["jangan", "tidak"]]}
        rule = next((v for k, v in need.items() if value and k in value),
                    [["profesi", "keahlian", "atribut", "mengarang"], ["tidak", "bukan", "jangan"]])
        hits = [_has_any(t, group) for group in rule]
        ok = all(hits)
        return ok, (f"menjelaskan batas klaim ({', '.join(h[0] for h in hits)})" if ok
                    else f"tidak membahas batas klaim {value or ''}".strip())
    if facet == "clarify_format":
        names = _has_any(t, ["digital talks", "ai connect", "ai clinic", "panel", "workshop", "webinar", "talkshow"])
        ok = len(names) >= 3
        return ok, (f"menjelaskan beberapa pilihan format ({', '.join(names[:4])})" if ok
                    else "tidak memuat daftar pilihan format")
    if facet == "clarify_topic":
        codes = sorted(set(re.findall(r"\b\d\.\d\b", chunk["text"])))
        ok = len(codes) >= 3
        return ok, (f"memuat {len(codes)} kode topik taksonomi" if ok else "tidak memuat daftar topik")
    if facet == "unknown_terms" and value:
        hits = _has_any(t, [str(v).lower() for v in value])
        return bool(hits), (f"memuat istilah {hits}" if hits else "tidak memuat istilah yang diminta "
                            f"({', '.join(value[:4])}); hanya kemiripan umum")
    return True, "konteks umum"
