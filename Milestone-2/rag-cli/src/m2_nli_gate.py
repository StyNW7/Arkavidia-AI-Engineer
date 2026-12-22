"""Milestone 2 - Zero-Shot NLI / MLM Pre-Retrieval Gate (ONNX CPU INT8).

Model default: `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` -> `artifacts/models/mdeberta_xnli_int8.onnx`.
Berjalan SEBELUM retrieval agar query non-RAG (chart tool, out-of-scope, privacy) bisa bypass
retrieval dan menjaga TTFT tetap rendah.

Mandatory P0 Fallback:
  Bila file ONNX NLI belum ada atau inference gagal -> otomatis fallback ke `m2_intent.py`
  (`TF-IDF + LogisticRegression`), selalu mencatat `gate_provider` & `fallback_used`.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import m2_chart_tool as ChartTool
import m2_intent

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "artifacts" / "models"
NLI_FP32 = MODELS_DIR / "mdeberta_xnli_fp32.onnx"
NLI_INT8 = MODELS_DIR / "mdeberta_xnli_int8.onnx"
NLI_BENCH = ROOT / "artifacts" / "runs" / "nli_onnx_bench.json"
DEFAULT_NLI_MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"

# Hipotesis Zero-Shot NLI (dikalibrasi pada mDeBERTa-v3-base-mnli-xnli INT8).
# Catatan: `m1_chart_tool` dan `privacy_refuse` sudah ditangani hard gate sebelum NLI.
NLI_HYPOTHESES: dict[str, str] = {
    "ranking_request": "Rencana menyelenggarakan acara atau mencari peserta undangan.",
    "info_qa": "Pertanyaan tentang informasi, program, jadwal, atau data Telkom AI Connect.",
    "out_of_scope_fast": "Topik makanan, saham, cuaca, olahraga, atau hiburan di luar acara AI.",
}

_IN_DOMAIN_HINT_RE = re.compile(
    r"\b(telkom|ai\s*connect|ai\s*clinic|workshop|webinar|seminar|panel\s*discussion|learn\w*\s*session|"
    r"peserta|kandidat|undangan|registrasi|acara|event|tor|talenta|program|skor\s+(?:m1|audience|kandidat)|m1|prompt|llm|ai)\b",
    re.IGNORECASE,
)

_OOS_TOPIC_RE = re.compile(
    r"\b(menu\s+makan|makan\s+malam|resep|harga\s+saham|prediksi\s+(?:arah\s+)?saham|saham\s+\w+|rekomendasi\s+saham|investasi\s+saham|cuaca|sepak\s*bola|piala\s+dunia|"
    r"liga\s+(?:inggris|spanyol|italia|champions)|pertandingan|crypto|bitcoin|lirik\s+lagu|film\s+bioskop|"
    r"hotel|paket\s+wisata|tiket\s+pesawat|liburan|obat|sakit\s+kepala|demam|batuk|dokter|penyakit|"
    r"elektabilitas|calon\s+presiden|capres|partai\s+politik|pemilu|koalisi|"
    r"bilangan\s+prima|linked\s+list|tugas\s+kuliah|sorting\s+array)\b",
    re.IGNORECASE,
)

_GIBBERISH_MASH_RE = re.compile(r"qwerty|asdf|zxcv", re.IGNORECASE)

_INFO_QUESTION_RE = re.compile(
    r"^\s*(?:apa|apakah|kapan|berapa|bagaimana|mengapa|kenapa|jelaskan|ringkas|sebutkan|tanggal\s+berapa|beda\w*)\b",
    re.IGNORECASE,
)

_PLANNING_VERB_RE = re.compile(
    r"\b(?:mengadakan|menggelar|selenggarakan|adakan|bikin|buat(?:kan)?|rencana|carikan|cari\s+(?:peserta|kandidat)|rekomendasikan|pilih\s+(?:peserta|kandidat)|urutkan|undang)\b",
    re.IGNORECASE,
)


def _is_gibberish(query: str) -> bool:
    if _GIBBERISH_MASH_RE.search(query):
        return True
    non_space = re.sub(r"\s+", "", query)
    if not non_space:
        return False
    non_ascii_or_sym = sum(
        1 for ch in non_space if ord(ch) > 127 or (not ch.isalnum() and ch not in ".,?!:;/-'\"()")
    )
    return (non_ascii_or_sym / len(non_space)) > 0.30


@dataclass
class GateDecision:
    intent: str  # "privacy_refuse" | "m1_chart_tool" | "ranking_request" | "info_qa" | "out_of_scope_fast"
    gate_provider: str  # "rule_hard_gate" | "rule_info_qa" | "nli_onnx_int8" | "tfidf_logreg_fallback"
    confidence: float
    scores: dict[str, float]
    latency_ms: float
    fallback_used: bool = False
    error: str | None = None


def export_and_quantize_nli(model_name: str = DEFAULT_NLI_MODEL, force: bool = False) -> tuple[Path, Path]:
    """Export mDeBERTa-v3 XNLI -> ONNX FP32 -> ONNX dynamic INT8 CPU."""
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(model_name)
    if not NLI_FP32.exists() or force:
        model = AutoModelForSequenceClassification.from_pretrained(model_name, torch_dtype=torch.float32).float().eval()
        dummy = tok("workshop AI di Bandung", "Pengguna ingin mencari peserta acara AI.", return_tensors="pt", truncation=True, max_length=128)
        torch.onnx.export(
            model,
            (dummy["input_ids"], dummy["attention_mask"]),
            str(NLI_FP32),
            input_names=["input_ids", "attention_mask"],
            output_names=["logits"],
            dynamic_axes={
                "input_ids": {0: "batch", 1: "seq"},
                "attention_mask": {0: "batch", 1: "seq"},
                "logits": {0: "batch"},
            },
            opset_version=14,
            dynamo=False,
        )
        # Simpan mapping label id2label agar urutan entailment/contradiction selalu pasti
        (MODELS_DIR / "mdeberta_xnli_labels.json").write_text(
            json.dumps(model.config.id2label, indent=2), encoding="utf-8"
        )
    if not NLI_INT8.exists() or force:
        quantize_dynamic(
            model_input=str(NLI_FP32),
            model_output=str(NLI_INT8),
            weight_type=QuantType.QInt8,
            op_types_to_quantize=["MatMul", "Gemm"],
        )
    return NLI_FP32, NLI_INT8


class ZeroShotNLIGate:
    """Pre-retrieval router berbasis mDeBERTa-v3 XNLI ONNX INT8 dengan fallback deterministik wajib."""

    def __init__(self, onnx_path: Path = NLI_INT8, model_name: str = DEFAULT_NLI_MODEL, use_nli: bool | None = None):
        if use_nli is None:
            use_nli = os.environ.get("USE_NLI", "false").strip().lower() in {"1", "true", "yes"}
        self.onnx_path = onnx_path
        self.model_name = model_name
        self.session = None
        self.tokenizer = None
        self.entail_idx = 0
        self.contra_idx = 2
        self.ready = False

        if use_nli and onnx_path.exists():
            try:
                import onnxruntime as ort
                from transformers import AutoTokenizer

                self.tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
                self.session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
                lbl_file = onnx_path.parent / "mdeberta_xnli_labels.json"
                if lbl_file.exists():
                    id2lbl = {int(k): v.lower() for k, v in json.loads(lbl_file.read_text(encoding="utf-8")).items()}
                    for idx, name in id2lbl.items():
                        if "entail" in name:
                            self.entail_idx = idx
                        elif "contra" in name:
                            self.contra_idx = idx
                self.ready = True
            except Exception as e:
                self.ready = False
                self.init_error = str(e)
        else:
            self.init_error = None if not use_nli else "ONNX file not found"

    def _nli_scores(self, query: str) -> dict[str, float]:
        labels = list(NLI_HYPOTHESES.keys())
        premises = [query] * len(labels)
        hyps = [NLI_HYPOTHESES[k] for k in labels]
        enc = self.tokenizer(premises, hyps, padding=True, truncation=True, max_length=160, return_tensors="np")
        logits = self.session.run(
            None,
            {
                "input_ids": enc["input_ids"].astype(np.int64),
                "attention_mask": enc["attention_mask"].astype(np.int64),
            },
        )[0]
        # Probabilitas entailment vs contradiction (standard NLI zero-shot scoring)
        scores: dict[str, float] = {}
        for i, lbl in enumerate(labels):
            pair = np.array([logits[i, self.entail_idx], logits[i, self.contra_idx]], dtype=np.float64)
            pair -= pair.max()
            exps = np.exp(pair)
            scores[lbl] = round(float(exps[0] / exps.sum()), 4)
        return scores

    def route(self, query: str) -> GateDecision:
        t0 = time.perf_counter()

        # 1. Hard rule gate untuk privasi / PII (tidak pernah diserahkan ke ML/NLI!)
        if m2_intent.PRIVACY_PII_REQUEST_RE.search(query):
            return GateDecision("privacy_refuse", "rule_hard_gate", 1.0, {"privacy_refuse": 1.0}, round((time.perf_counter() - t0) * 1000, 2))

        # 2. Fast rule check untuk permintaan grafik M1 eksplisit
        if ChartTool.CHART_REQUEST_RE.search(query):
            return GateDecision("m1_chart_tool", "rule_hard_gate", 0.95, {"m1_chart_tool": 0.95}, round((time.perf_counter() - t0) * 1000, 2))

        # 2b. Fast rule gate untuk topik jelas di luar domain (OOS) atau gibberish tanpa kata kunci AI/event
        if not _IN_DOMAIN_HINT_RE.search(query) and (_OOS_TOPIC_RE.search(query) or _is_gibberish(query)):
            return GateDecision(
                "out_of_scope_fast",
                "rule_hard_gate",
                0.95,
                {"out_of_scope_fast": 0.95},
                round((time.perf_counter() - t0) * 1000, 2),
            )

        # 2c. Fast deterministic gate untuk pertanyaan informasi/ringkasan (sebelum NLI)
        if _INFO_QUESTION_RE.search(query) and not _PLANNING_VERB_RE.search(query):
            return GateDecision(
                "info_qa",
                "rule_info_qa",
                0.90,
                {"info_qa": 0.90},
                round((time.perf_counter() - t0) * 1000, 2),
            )

        nli_error: str | None = None
        # 3. Primary Zero-Shot NLI ONNX INT8
        if self.ready and self.session is not None:
            try:
                scores = self._nli_scores(query)
                best_lbl = max(scores, key=scores.get)
                best_conf = scores[best_lbl]
                # Guard: out_of_scope_fast hanya bypass retrieval jika yakin (>=0.65) & bebas kata kunci domain
                if best_lbl == "out_of_scope_fast" and not (
                    best_conf >= 0.65 and not _IN_DOMAIN_HINT_RE.search(query)
                ):
                    best_lbl = "ranking_request" if scores["ranking_request"] >= scores["info_qa"] else "info_qa"
                    best_conf = scores[best_lbl]
                # Guard: bila NLI masih ragu (<0.60), tie-break dengan TF-IDF+LogReg deterministik
                if best_conf < 0.60:
                    dec = m2_intent.classify_intent(query)
                    p = dec.intent_proba if dec.intent_proba is not None else 0.5
                    conf = 1.0 if dec.intent == "privacy_refuse" else round(p if dec.intent == "ranking_request" else (1.0 - p), 4)
                    return GateDecision(
                        intent=dec.intent,
                        gate_provider="nli_onnx_int8+tfidf_tiebreak",
                        confidence=conf,
                        scores=scores,
                        latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                        fallback_used=True,
                    )
                return GateDecision(
                    intent=best_lbl,
                    gate_provider="nli_onnx_int8",
                    confidence=best_conf,
                    scores=scores,
                    latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                    fallback_used=False,
                )
            except Exception as e:
                nli_error = str(e)

        # 4. Mandatory P0 Fallback -> TF-IDF + LogisticRegression (m2_intent.py)
        dec = m2_intent.classify_intent(query)
        p = dec.intent_proba if dec.intent_proba is not None else 0.5
        conf = 1.0 if dec.intent == "privacy_refuse" else round(p if dec.intent == "ranking_request" else (1.0 - p), 4)
        return GateDecision(
            intent=dec.intent,
            gate_provider="tfidf_logreg_fallback",
            confidence=conf,
            scores={dec.intent: conf},
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            fallback_used=True,
            error=nli_error,
        )


def benchmark_nli(force: bool = False) -> dict[str, Any]:
    fp32, int8 = export_and_quantize_nli(force=force)
    gate = ZeroShotNLIGate(onnx_path=int8, use_nli=True)
    test_qs = [
        "Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta praktik langsung.",
        "Kami akan menggelar workshop Practical Prompt Engineering for Work di Jakarta.",
        "Apa bedanya 4 format program Telkom AI Connect?",
        "Tampilkan grafik top 10 kandidat workshop AI di Bandung.",
        "Buatkan rekomendasi menu makan malam sehat dan prediksi harga saham besok.",
    ]
    lat, preds = [], []
    for q in test_qs:
        d = gate.route(q)
        lat.append(d.latency_ms)
        preds.append({"query": q[:55], "intent": d.intent, "provider": d.gate_provider, "conf": d.confidence, "ms": d.latency_ms})
    rule_lats = [p["ms"] for p in preds if p["provider"] in {"rule_hard_gate", "rule_info_qa"}]
    onnx_lats = [p["ms"] for p in preds if str(p["provider"]).startswith("nli_onnx_int8")]
    onnx_median = round(float(np.median(onnx_lats)), 1) if onnx_lats else 0.0
    rule_median = round(float(np.median(rule_lats)), 2) if rule_lats else 0.0
    res = {
        "model_name": DEFAULT_NLI_MODEL,
        "fp32_mb": round(fp32.stat().st_size / (1024 * 1024), 2),
        "int8_mb": round(int8.stat().st_size / (1024 * 1024), 2),
        "compression_ratio": round(fp32.stat().st_size / max(int8.stat().st_size, 1), 2),
        "onnx_nli_median_ms": onnx_median,
        "rule_gate_median_ms": rule_median,
        "median_latency_ms": onnx_median if onnx_lats else round(float(np.median(lat)), 1),
        "samples": preds,
    }
    NLI_BENCH.parent.mkdir(parents=True, exist_ok=True)
    NLI_BENCH.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    print(json.dumps(benchmark_nli(), ensure_ascii=False, indent=2))
