"""Milestone 2 - Stage 2: Hybrid Retrieval (BM25 + Dense FAISS + RRF + Routing + Evidence Gate).

Membaca `corpus_processed/corpus_chunks.jsonl` (output dari `m2_ingest.py`) dan membangun index
di folder `corpus_index/`. Tanpa ketergantungan ekstra di luar numpy/faiss/transformers/sklearn.

Fitur:
- BM25Okapi murni (adaptasi `ragkit/text.py` & `ragkit/index.py`, stopword Bahasa Indonesia).
- DenseIndex FAISS `IndexFlatIP` (cosine similarity eksak setelah L2-normalize) dengan
  `intfloat/multilingual-e5-small` (otomatis awalan `query:` / `passage:`, cache disk `.npy`).
- Fallback otomatis ke TF-IDF (word + char_wb) bila offline / download HuggingFace gagal, dicatat di meta.
- Query routing ringan (metadata boost `program_types` / `taxonomy` / `targeting_guideline` / `tor`)
  + downweight dokumen non-kanonik (`DOC_03`).
- Reciprocal Rank Fusion (RRF, k=60) + Evidence Gate (`insufficient_evidence` flag).
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import faiss
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
INDEX_DIR = ROOT / "artifacts" / "corpus_index"
CHUNKS_PATH = PROCESSED_DIR / "corpus_chunks.jsonl"
MANIFEST_PATH = PROCESSED_DIR / "corpus_manifest.json"

DEFAULT_EMBED_MODEL = "intfloat/multilingual-e5-small"

# Adaptasi ragkit/text.py: daftar stopword kecil agar kata penting (mis. "tidak", "tanpa", "wajib") tetap ada
STOPWORDS_ID = set("""
yang dan di ke dari pada untuk dengan dalam atau ini itu adalah oleh sebagai
akan juga karena bahwa tersebut secara agar maka bagi atas serta para suatu
apa bagaimana kapan siapa mana apakah berapa gimana gmn kalo kalau yg dgn aja sih nih dong ya
mau ingin buat bikin mengadakan acara kegiatan
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:/[a-z]+)?")


def normalisasi(teks: str) -> str:
    teks = unicodedata.normalize("NFKC", teks or "").lower()
    teks = teks.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'")
    return re.sub(r"\s+", " ", teks).strip()


def tokenisasi(teks: str, hapus_stopword: bool = True) -> list[str]:
    tokens = _TOKEN_RE.findall(normalisasi(teks))
    if hapus_stopword:
        tokens = [t for t in tokens if t not in STOPWORDS_ID and len(t) > 1]
    return tokens


@dataclass
class Hit:
    chunk_id: str
    score: float
    chunk: dict
    bm25_score: float = 0.0
    dense_score: float = 0.0
    bm25_rank: int | None = None
    dense_rank: int | None = None
    routing_boost: float = 1.0


@dataclass
class RetrievalResult:
    query: str
    hits: list[Hit]
    routed_doc_types: list[str]
    insufficient_evidence: bool
    evidence_reason: str
    mode: str  # "bm25" | "dense" | "hybrid_rrf"
    index_version: str
    embed_backend: str
    embed_provider: str = "unknown"
    max_bm25: float = 0.0
    max_dense: float = 0.0
    lexical_coverage: float = 0.0
    extra: dict = field(default_factory=dict)


def load_chunks(path: Path = CHUNKS_PATH) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


# --------------------------------------------------------------------------------------
# 1. BM25Okapi (pure Python + numpy)
# --------------------------------------------------------------------------------------
class BM25Index:
    """BM25Okapi (Robertson & Zaragoza, 2009) di atas token Bahasa Indonesia."""

    def __init__(self, chunks: list[dict], k1: float = 1.2, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.tokenized = [tokenisasi(c.get("embed_text") or c["text"]) for c in chunks]
        self.n_docs = len(chunks)
        self.doc_len = np.array([len(t) for t in self.tokenized], dtype=np.float32)
        self.avgdl = float(self.doc_len.mean()) if self.n_docs else 1.0
        self.tf: list[Counter] = [Counter(t) for t in self.tokenized]
        self.postings: dict[str, list[tuple[int, int]]] = {}
        df: Counter = Counter()
        for idx, tf_i in enumerate(self.tf):
            for tok, freq in tf_i.items():
                df[tok] += 1
                self.postings.setdefault(tok, []).append((idx, freq))
        self.idf: dict[str, float] = {
            tok: math.log((self.n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            for tok, freq in df.items()
        }

    def scores(self, query: str) -> np.ndarray:
        q_toks = tokenisasi(query)
        out = np.zeros(self.n_docs, dtype=np.float32)
        if not q_toks or self.n_docs == 0:
            return out
        for tok in q_toks:
            idf = self.idf.get(tok)
            if idf is None:
                continue
            for i, f in self.postings.get(tok, ()):
                denom = f + self.k1 * (1.0 - self.b + self.b * self.doc_len[i] / self.avgdl)
                out[i] += idf * (f * (self.k1 + 1.0)) / denom
        return out

    def query_coverage(self, query: str, chunk: dict) -> float:
        q_toks = set(tokenisasi(query))
        if not q_toks:
            return 0.0
        d_toks = set(tokenisasi(chunk.get("embed_text") or chunk["text"]))
        return len(q_toks & d_toks) / len(q_toks)


# --------------------------------------------------------------------------------------
# 2. Dense Embedder (E5 via transformers, fallback TF-IDF word+char offline)
# --------------------------------------------------------------------------------------
def _l2_normalize(x: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(x, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return (x / norms).astype(np.float32)


class OnnxE5Embedder:
    """E5-small terkuantisasi ONNX CPU INT8 (Dicoding/KonversiModel-ML).

    Wajib prefix `passage: ` untuk dokumen dan `query: ` untuk kueri.
    """

    def __init__(
        self,
        onnx_path: Path = ROOT / "artifacts" / "models" / "e5_small_int8.onnx",
        model_name: str = DEFAULT_EMBED_MODEL,
        batch_size: int = 32,
        max_length: int = 512,
    ):
        import onnxruntime as ort
        from transformers import AutoTokenizer

        if not onnx_path.exists():
            raise FileNotFoundError(f"ONNX model belum ada: {onnx_path} (jalankan `python src/m2_embed_onnx.py`)")
        self.model_name = model_name
        self.batch_size = batch_size
        self.max_length = max_length
        self.tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        self.session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
        self.embed_provider = "e5_onnx_int8"
        self.quantization = "int8_dynamic"
        self.backend_id = f"onnxruntime_int8:{model_name}"

    def _encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            out_shape = self.session.get_outputs()[0].shape
            dim = out_shape[-1] if out_shape and isinstance(out_shape[-1], int) else 384
            return np.zeros((0, dim), dtype=np.float32)
        vecs = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            enc = self.tokenizer(
                batch, padding=True, truncation=True, max_length=self.max_length, return_tensors="np"
            )
            out = self.session.run(
                None,
                {
                    "input_ids": enc["input_ids"].astype(np.int64),
                    "attention_mask": enc["attention_mask"].astype(np.int64),
                },
            )[0]
            vecs.append(out.astype(np.float32))
        return _l2_normalize(np.vstack(vecs))

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"passage: {t}" for t in texts])

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"query: {t}" for t in texts])


class E5Embedder:
    def __init__(self, model_name: str = DEFAULT_EMBED_MODEL, batch_size: int = 32, max_length: int = 512):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.model_name = model_name
        self.batch_size = batch_size
        self.max_length = max_length
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name).to(self.device)
        self.model.eval()
        self.embed_provider = "e5_pytorch_fp32"
        self.quantization = "fp32"
        self.backend_id = f"transformers:{model_name}"

    def _encode(self, texts: list[str]) -> np.ndarray:
        import torch

        if not texts:
            dim = int(getattr(getattr(self.model, "config", None), "hidden_size", 384))
            return np.zeros((0, dim), dtype=np.float32)
        vecs = []
        with torch.no_grad():
            for i in range(0, len(texts), self.batch_size):
                batch = texts[i : i + self.batch_size]
                tok = self.tokenizer(
                    batch, padding=True, truncation=True, max_length=self.max_length, return_tensors="pt"
                ).to(self.device)
                out = self.model(**tok).last_hidden_state
                mask = tok["attention_mask"].unsqueeze(-1).expand(out.size()).float()
                pooled = (out * mask).sum(dim=1) / torch.clamp(mask.sum(dim=1), min=1e-9)
                vecs.append(pooled.cpu().numpy().astype(np.float32))
        return _l2_normalize(np.vstack(vecs))

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"passage: {t}" for t in texts])

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return self._encode([f"query: {t}" for t in texts])


class TfidfEmbedder:
    """Fallback offline deterministik bila model HuggingFace belum tersedia."""

    def __init__(self, corpus_texts: list[str]):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.word_vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=8000, sublinear_tf=True)
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, max_features=8000, sublinear_tf=True)
        normed = [normalisasi(t) for t in corpus_texts]
        self._empty = not normed
        if not self._empty:
            self.word_vec.fit(normed)
            self.char_vec.fit(normed)
        self.model_name = "tfidf_word_char"
        self.embed_provider = "tfidf_fallback"
        self.quantization = "none"
        self.backend_id = "tfidf_word_char_fallback"

    def _encode(self, texts: list[str]) -> np.ndarray:
        from scipy.sparse import hstack

        if self._empty:
            return np.zeros((len(texts), 1), dtype=np.float32)
        if not texts:
            dim = len(self.word_vec.vocabulary_) + len(self.char_vec.vocabulary_)
            return np.zeros((0, dim), dtype=np.float32)
        normed = [normalisasi(t) for t in texts]
        mat = hstack([self.word_vec.transform(normed), self.char_vec.transform(normed)]).toarray().astype(np.float32)
        return _l2_normalize(mat)

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts)

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts)


# --------------------------------------------------------------------------------------
# 3. Query Router (metadata boost ringan)
# --------------------------------------------------------------------------------------
ROUTING_RULES: list[tuple[re.Pattern, list[str]]] = [
    (re.compile(r"\b(workshop|webinar|digital talks|clinic|coaching|panel|talkshow|format)\b", re.I),
     ["program_types"]),
    (re.compile(r"\b(topik|taksonomi|taxonomy|prompt|llm|gpt|genai|coding|agent|otomasi|etika|responsible)\b", re.I),
     ["taxonomy"]),
    (re.compile(r"\b(audience|peserta|target|segmen|umkm|bisnis|pelaku usaha|mahasiswa|creator|developer|teknis|praktik)\b", re.I),
     ["targeting_guideline", "invitation_strategy"]),
    (re.compile(r"\b(bandung|jadwal|tanggal|rundown|tor|q1|q3|q4|2025|2026)\b", re.I),
     ["tor"]),
    (re.compile(r"\b(profil|pilar|visi|ai coe|kota|berapa|capaian|sertifikasi)\b", re.I),
     ["company_profile"]),
]


def route_query(query: str) -> list[str]:
    matched: list[str] = []
    for rx, doc_types in ROUTING_RULES:
        if rx.search(query):
            for dt in doc_types:
                if dt not in matched:
                    matched.append(dt)
    return matched


# --------------------------------------------------------------------------------------
# 4. Hybrid Retriever (BM25 + FAISS Dense + RRF + Evidence Gate)
# --------------------------------------------------------------------------------------
class HybridRetriever:
    def __init__(
        self,
        chunks: list[dict],
        index_version: str,
        embedder=None,
        dense_matrix: np.ndarray | None = None,
        index_dir: Path = INDEX_DIR,
        prefer_e5: bool = True,
        rrf_k: int = 60,
    ):
        self.chunks = chunks
        self.index_version = index_version
        self.index_dir = index_dir
        self.rrf_k = rrf_k
        self.bm25 = BM25Index(chunks)

        texts = [c.get("embed_text") or c["text"] for c in chunks]
        if embedder is not None:
            self.embedder = embedder
        elif prefer_e5:
            onnx_path = ROOT / "artifacts" / "models" / "e5_small_int8.onnx"
            if onnx_path.exists():
                try:
                    self.embedder = OnnxE5Embedder(onnx_path=onnx_path)
                except Exception as exc:
                    print(f"[INFO] OnnxE5Embedder gagal ({type(exc).__name__}: {exc}); coba PyTorch E5.")
                    self.embedder = None
            else:
                self.embedder = None
            if self.embedder is None:
                try:
                    self.embedder = E5Embedder()
                except Exception as exc:
                    print(f"[INFO] E5Embedder tidak tersedia ({type(exc).__name__}: {exc}); pakai TF-IDF fallback.")
                    self.embedder = TfidfEmbedder(texts)
        else:
            self.embedder = TfidfEmbedder(texts)

        self.embed_backend = self.embedder.backend_id
        self.embed_provider = getattr(self.embedder, "embed_provider", self.embed_backend)

        # Cache dense embeddings terikat ke index_version + backend
        emb_file = index_dir / "dense_embeddings.npy"
        meta_file = index_dir / "index_meta.json"
        use_cache = False
        if dense_matrix is not None:
            self.dense_matrix = dense_matrix.astype(np.float32)
        elif emb_file.exists() and meta_file.exists():
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            if (
                meta.get("index_version") == index_version
                and meta.get("embed_backend") == self.embed_backend
                and meta.get("n_chunks") == len(chunks)
            ):
                self.dense_matrix = np.load(emb_file).astype(np.float32)
                use_cache = True
        if not hasattr(self, "dense_matrix"):
            self.dense_matrix = self.embedder.encode_passages(texts)
            index_dir.mkdir(parents=True, exist_ok=True)
            np.save(emb_file, self.dense_matrix)
            meta_file.write_text(
                json.dumps(
                    {
                        "index_version": index_version,
                        "model_name": getattr(self.embedder, "model_name", self.embed_backend),
                        "embed_provider": self.embed_provider,
                        "embed_backend": self.embed_backend,
                        "quantization": getattr(self.embedder, "quantization", "none"),
                        "n_chunks": len(chunks),
                        "dim": int(self.dense_matrix.shape[1]),
                        "rrf_k": rrf_k,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        # FAISS exact inner product index (cosine similarity karena vector sudah L2-normalized)
        self.faiss_index = faiss.IndexFlatIP(max(1, int(self.dense_matrix.shape[1])))
        if len(self.dense_matrix):
            self.faiss_index.add(self.dense_matrix)
        self.used_cache = use_cache

    @classmethod
    def from_processed(cls, processed_dir: Path = PROCESSED_DIR, prefer_e5: bool = True) -> "HybridRetriever":
        chunks = load_chunks(processed_dir / "corpus_chunks.jsonl")
        manifest = json.loads((processed_dir / "corpus_manifest.json").read_text(encoding="utf-8"))
        return cls(chunks=chunks, index_version=manifest["index_version"], prefer_e5=prefer_e5)

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        pool_k: int = 20,
        mode: str = "hybrid_rrf",
        use_routing: bool = True,
        min_bm25: float = 8.0,
        min_dense_e5: float = 0.850,
        min_dense_tfidf: float = 0.22,
        min_lex_cov: float = 0.35,
    ) -> RetrievalResult:
        routed = route_query(query) if use_routing else []
        if len(self.chunks) == 0:
            return RetrievalResult(
                query=query,
                hits=[],
                routed_doc_types=routed,
                insufficient_evidence=True,
                evidence_reason="Korpus kosong (0 chunk).",
                mode=mode,
                index_version=self.index_version,
                embed_backend=self.embed_backend,
                embed_provider=self.embed_provider,
            )
        bm25_scores = self.bm25.scores(query)
        q_vec = self.embedder.encode_queries([query])
        d_scores, d_idx = self.faiss_index.search(q_vec, len(self.chunks))
        dense_scores = np.zeros(len(self.chunks), dtype=np.float32)
        for rank_pos, idx in enumerate(d_idx[0]):
            dense_scores[idx] = d_scores[0][rank_pos]

        wants_rundown = bool(re.search(r"\b(rundown|jam|durasi|registrasi|opening|mc|pic|kontak)\b", query, re.I))
        wants_metrics = bool(re.search(r"\b(total|berapa|tersertifikasi|sertifikasi|capaian|tema|konflik|versi|beda|profil)\b", query, re.I))
        wants_formats = bool(re.search(r"\b(format\s+program|jenis\s+program|jenis\s+kegiatan|beda.*format|bedanya|perbedaan|bandingkan|format)\b", query, re.I))

        bm25_order = np.argsort(-bm25_scores)[:pool_k]
        dense_order = np.argsort(-dense_scores)[:pool_k]
        bm25_ranks = {int(i): r + 1 for r, i in enumerate(bm25_order) if bm25_scores[i] > 0}
        dense_ranks = {int(i): r + 1 for r, i in enumerate(dense_order)}

        cand_ids = set(bm25_ranks) | set(dense_ranks)
        scored: list[Hit] = []
        for i in cand_ids:
            c = self.chunks[i]
            # Noise filter: rundown & kontak PIC tidak relevan kecuali ditanyakan langsung
            if not wants_rundown and (
                c["record_type"] == "table_rundown"
                or re.search(r"\bkontak\b", c.get("section_title", ""), re.I)
                or c["text"].lstrip().startswith("## 7. Kontak")
            ):
                continue
            if mode == "bm25":
                if i not in bm25_ranks:
                    continue
                raw = float(bm25_scores[i])
            elif mode == "dense":
                raw = float(dense_scores[i])
            else:
                r_b = bm25_ranks.get(i)
                r_d = dense_ranks.get(i)
                raw = (1.0 / (self.rrf_k + r_b) if r_b else 0.0) + (1.0 / (self.rrf_k + r_d) if r_d else 0.0)

            boost = 1.0
            if use_routing and c["doc_type"] in routed:
                boost *= 1.25 if c["doc_type"] in {"program_types", "taxonomy", "targeting_guideline", "company_profile"} else 1.08
            if wants_formats and c["doc_type"] == "program_types":
                boost *= 1.55  # pastikan DOC_08 kuat untuk pertanyaan perbedaan 4 format (0b / R3)
            if wants_metrics and c["record_type"] == "kv_fact" and c.get("metric_id"):
                boost *= 1.45  # pastikan kv_fact angka metrik dari DOC_09 & DOC_03 muncul
            elif not c.get("canonical", True):
                boost *= 0.90  # DOC_03 tetap bisa ditemukan jika relevan, tapi tidak mengalahkan DOC_09

            scored.append(
                Hit(
                    chunk_id=c["chunk_id"],
                    score=raw * boost,
                    chunk=c,
                    bm25_score=float(bm25_scores[i]),
                    dense_score=float(dense_scores[i]),
                    bm25_rank=bm25_ranks.get(i),
                    dense_rank=dense_ranks.get(i),
                    routing_boost=boost,
                )
            )

        scored.sort(key=lambda h: -h.score)
        # Untuk pertanyaan metrik/konflik profil, pastikan pasangan kv_fact DOC_09 (kanonik) & DOC_03 (VLM) ikut masuk
        if wants_metrics and mode == "hybrid_rrf":
            top_hits = scored[:top_k]
            top_ids = {h.chunk_id for h in top_hits}
            to_add: list[Hit] = []
            for doc_target in ("DOC_09", "DOC_03"):
                if not any(h.chunk["doc_id"] == doc_target and h.chunk["record_type"] == "kv_fact" for h in top_hits):
                    best_kv = next(
                        (
                            h
                            for h in scored
                            if h.chunk["doc_id"] == doc_target
                            and h.chunk["record_type"] == "kv_fact"
                            and h.chunk.get("metric_id")
                            and h.chunk_id not in top_ids
                        ),
                        None,
                    )
                    if best_kv:
                        to_add.append(best_kv)
                        top_ids.add(best_kv.chunk_id)
            if to_add:
                drop = max(0, len(top_hits) + len(to_add) - top_k)
                top_hits = top_hits[: max(0, len(top_hits) - drop)] + to_add
        else:
            top_hits = scored[:top_k]

        max_b = max((h.bm25_score for h in top_hits), default=0.0)
        max_d = max((h.dense_score for h in top_hits), default=0.0)
        best_cov = max((self.bm25.query_coverage(query, h.chunk) for h in top_hits), default=0.0)

        min_d = (
            min_dense_e5
            if self.embed_backend.startswith(("transformers:", "onnxruntime_int8:"))
            else min_dense_tfidf
        )
        low_lex = (max_b < min_bm25) or (best_cov < min_lex_cov)
        low_dense = max_d < min_d
        insufficient = False
        reason = "Bukti memadai."
        if not top_hits or (low_lex and low_dense):
            insufficient = True
            reason = (
                f"Bukti tidak memadai: bm25={max_b:.2f} (min {min_bm25}), "
                f"lex_cov={best_cov:.2f} (min {min_lex_cov}), dense={max_d:.3f} (min {min_d})."
            )
        elif best_cov < 0.25 and max_b < 7.0:
            insufficient = True
            reason = f"Cakupan kata kunci spesifik sangat rendah (lex_cov={best_cov:.2f}, bm25={max_b:.2f})."

        return RetrievalResult(
            query=query,
            hits=top_hits,
            routed_doc_types=routed,
            insufficient_evidence=insufficient,
            evidence_reason=reason,
            mode=mode,
            index_version=self.index_version,
            embed_backend=self.embed_backend,
            embed_provider=self.embed_provider,
            max_bm25=max_b,
            max_dense=max_d,
            lexical_coverage=best_cov,
        )


def format_hits(res: RetrievalResult, max_chars: int = 160) -> str:
    lines = [
        f"Query: {res.query}",
        f"Backend: {res.embed_backend} | Mode: {res.mode} | Routed: {res.routed_doc_types} | "
        f"max_bm25={res.max_bm25:.2f} max_dense={res.max_dense:.3f} lex_cov={res.lexical_coverage:.2f}",
        f"Insufficient evidence: {res.insufficient_evidence} ({res.evidence_reason})",
    ]
    for r, h in enumerate(res.hits, 1):
        c = h.chunk
        snippet = c["text"].replace("\n", " ")[:max_chars]
        lines.append(
            f"  #{r} [{h.chunk_id}] score={h.score:.4f} (B={h.bm25_score:.2f}#{h.bm25_rank}, D={h.dense_score:.3f}#{h.dense_rank}) "
            f"| {c['doc_type']} hal.{c['page_start']} | {snippet}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    ret = HybridRetriever.from_processed(prefer_e5=True)
    test_queries = [
        "Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta yang tertarik praktik langsung.",
        "Kami mau buat kegiatan untuk pelaku usaha UMKM yang ingin memanfaatkan AI untuk bisnis.",
        "Mau bikin acara AI bulan depan biar rame.",
        "Cari peserta bersertifikat Kubernetes dan gaji di atas 30 juta untuk acara quantum computing di Papua.",
    ]
    for q in test_queries:
        print("\n" + "=" * 90)
        print(format_hits(ret.retrieve(q, top_k=5)))
