"""Milestone 2 - Export & Quantize E5-small -> ONNX CPU INT8 (Dicoding/KonversiModel-ML).

Menghasilkan:
  artifacts/models/e5_small_fp32.onnx
  artifacts/models/e5_small_int8.onnx
  artifacts/runs/e5_onnx_bench.json   (ukuran file, cosine agreement vs PyTorch FP32, latensi p50/p95)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "artifacts" / "models"
FP32_ONNX = MODELS_DIR / "e5_small_fp32.onnx"
INT8_ONNX = MODELS_DIR / "e5_small_int8.onnx"
BENCH_OUT = ROOT / "artifacts" / "runs" / "e5_onnx_bench.json"
DEFAULT_MODEL = "intfloat/multilingual-e5-small"


class _MeanPoolWrapper(torch.nn.Module):
    def __init__(self, base_model: torch.nn.Module):
        super().__init__()
        self.base = base_model

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
        out = self.base(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).expand(out.size()).float()
        pooled = (out * mask).sum(dim=1) / torch.clamp(mask.sum(dim=1), min=1e-9)
        return torch.nn.functional.normalize(pooled, p=2, dim=1)


def _load_from_pretrained(loader_cls, model_name: str):
    try:
        return loader_cls.from_pretrained(model_name, local_files_only=True)
    except Exception:
        return loader_cls.from_pretrained(model_name)


def export_and_quantize(model_name: str = DEFAULT_MODEL, force: bool = False) -> tuple[Path, Path]:
    from onnxruntime.quantization import QuantType, quantize_dynamic

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if not FP32_ONNX.exists() or force:
        tok = _load_from_pretrained(AutoTokenizer, model_name)
        base = _load_from_pretrained(AutoModel, model_name).eval()
        wrapper = _MeanPoolWrapper(base).eval()
        dummy = tok("query: workshop AI di Bandung", return_tensors="pt", padding=True, truncation=True, max_length=64)
        torch.onnx.export(
            wrapper,
            (dummy["input_ids"], dummy["attention_mask"]),
            str(FP32_ONNX),
            input_names=["input_ids", "attention_mask"],
            output_names=["embeddings"],
            dynamic_axes={
                "input_ids": {0: "batch", 1: "seq"},
                "attention_mask": {0: "batch", 1: "seq"},
                "embeddings": {0: "batch"},
            },
            opset_version=14,
            dynamo=False,
        )
    if not INT8_ONNX.exists() or force:
        quantize_dynamic(
            model_input=str(FP32_ONNX),
            model_output=str(INT8_ONNX),
            weight_type=QuantType.QInt8,
        )
    return FP32_ONNX, INT8_ONNX


def _pctl(vals: list[float], p: float) -> float:
    v = sorted(vals)
    k = (len(v) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return round(v[lo] + (v[hi] - v[lo]) * (k - lo), 2)


def benchmark(model_name: str = DEFAULT_MODEL, repeats: int = 10) -> dict:
    import onnxruntime as ort

    export_and_quantize(model_name)
    tok = _load_from_pretrained(AutoTokenizer, model_name)
    base = _load_from_pretrained(AutoModel, model_name).eval()
    wrapper = _MeanPoolWrapper(base).eval()

    queries = [
        "query: Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta yang tertarik praktik langsung.",
        "query: Kami mau buat kegiatan untuk pelaku usaha UMKM yang ingin memanfaatkan AI untuk bisnis.",
        "query: Apa bedanya Digital Talks dengan AI Clinic for Business?",
        "query: Berapa total digital talent dan talenta tersertifikasi Telkom AI Connect?",
    ]

    # PyTorch FP32 reference embeddings & latency
    pt_vecs, pt_ms = [], []
    with torch.no_grad():
        for q in queries:
            enc = tok(q, return_tensors="pt", truncation=True, max_length=256)
            pt_vecs.append(wrapper(enc["input_ids"], enc["attention_mask"]).numpy()[0])
        for _ in range(repeats):
            for q in queries:
                t0 = time.perf_counter()
                enc = tok(q, return_tensors="pt", truncation=True, max_length=256)
                wrapper(enc["input_ids"], enc["attention_mask"])
                pt_ms.append((time.perf_counter() - t0) * 1000)

    # ONNX INT8 embeddings & latency
    sess = ort.InferenceSession(str(INT8_ONNX), providers=["CPUExecutionProvider"])
    ort_vecs, ort_ms = [], []
    for q in queries:
        enc = tok(q, return_tensors="np", truncation=True, max_length=256)
        v = sess.run(None, {"input_ids": enc["input_ids"].astype(np.int64), "attention_mask": enc["attention_mask"].astype(np.int64)})[0][0]
        ort_vecs.append(v)
    for _ in range(repeats):
        for q in queries:
            t0 = time.perf_counter()
            enc = tok(q, return_tensors="np", truncation=True, max_length=256)
            sess.run(None, {"input_ids": enc["input_ids"].astype(np.int64), "attention_mask": enc["attention_mask"].astype(np.int64)})
            ort_ms.append((time.perf_counter() - t0) * 1000)

    cos_agreements = [float(np.dot(a, b)) for a, b in zip(pt_vecs, ort_vecs)]
    res = {
        "model_name": model_name,
        "fp32_onnx_mb": round(FP32_ONNX.stat().st_size / (1024 * 1024), 2),
        "int8_onnx_mb": round(INT8_ONNX.stat().st_size / (1024 * 1024), 2),
        "compression_ratio": round(FP32_ONNX.stat().st_size / max(INT8_ONNX.stat().st_size, 1), 2),
        "cosine_agreement_mean": round(float(np.mean(cos_agreements)), 5),
        "cosine_agreement_min": round(float(np.min(cos_agreements)), 5),
        "pytorch_fp32_latency_ms": {"p50": _pctl(pt_ms, 0.5), "p95": _pctl(pt_ms, 0.95)},
        "onnx_int8_latency_ms": {"p50": _pctl(ort_ms, 0.5), "p95": _pctl(ort_ms, 0.95)},
        "speedup_p50": round(_pctl(pt_ms, 0.5) / max(_pctl(ort_ms, 0.5), 1e-6), 2),
    }
    BENCH_OUT.parent.mkdir(parents=True, exist_ok=True)
    BENCH_OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


if __name__ == "__main__":
    print(json.dumps(benchmark(), ensure_ascii=False, indent=2))
