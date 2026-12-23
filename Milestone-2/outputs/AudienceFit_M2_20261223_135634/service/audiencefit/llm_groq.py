"""Generation dengan Groq (paket gratis), dipakai notebook dan prototype web. HANYA menyusun teks alasan.

Paket gratis Groq membatasi ± 8.000 token per menit per model, jadi paket bukti diringkas dan
LLM hanya diminta menulis alasan kandidat. Ringkasan target tidak ditulis LLM: pada uji dengan Groq asli,
LLM menyebut domisili dan topik sebagai penentu skor, padahal keduanya bukan fitur model M1.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from .generation import SYSTEM_PROMPT, factor_phrase, history_phrase, target_references

URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODELS = "openai/gpt-oss-120b,openai/gpt-oss-20b"
MAX_OUTPUT_TOKENS = 3000

EXTRA_RULES = """
7. Susun reason sebagai dua kalimat lengkap. Kalimat 1: "Skor terutama " diikuti isi `arah_skor` apa adanya, tanpa
   menambah faktor lain. Kalimat 2: "Terdaftar pada " diikuti isi `riwayat`, lalu bila berguna ditutup dengan
   ", dengan " dan isi `registrasi_terakhir` atau `registrasi_90_hari`.
8. Setiap angka harus tetap menempel pada keterangannya. Contoh: riwayat "6 event terdahulu, termasuk 2 event berformat
   sama" TIDAK boleh ditulis "6 event berformat sama". Jangan menjumlahkan, membulatkan, atau menghitung angka baru.
9. arah_skor berisi pengaruh fitur, BUKAN nilai fiturnya. Jangan menyimpulkan fitur itu tinggi, rendah, dekat, jauh, atau
   baru. Topik bukan faktor skor. Jangan menghubungkan riwayat dengan skor memakai kata "sehingga" atau "karena".
10. Tulis bahasa Indonesia yang wajar. Jangan menulis nama kunci JSON, garis bawah, atau chunk_id di dalam kalimat.
11. Data hanya mencatat REGISTRASI. Tulis "terdaftar pada" atau "memiliki registrasi pada". Jangan memakai kata
    mengikuti, ikut, menghadiri, hadir, atau berpartisipasi untuk kandidat."""

SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {"type": "array", "items": {
            "type": "object",
            "properties": {"candidate_id": {"type": "string"}, "rank": {"type": "integer"}, "reason": {"type": "string"}},
            "required": ["candidate_id", "rank", "reason"], "additionalProperties": False}},
    },
    "required": ["candidates"],
    "additionalProperties": False,
}


class GroqError(RuntimeError):
    pass


def models():
    return [m.strip() for m in os.environ.get("GROQ_MODELS", DEFAULT_MODELS).split(",") if m.strip()]


def top_references(pack, n):
    """Rujukan yang dikirim ke LLM: penjelas format dan topik lebih dulu, lalu sisanya."""
    first = target_references(pack)
    return sorted(pack["references"], key=lambda r: first.index(r["chunk_id"]) if r["chunk_id"] in first else len(first))[:n]


def compact_pack(pack, max_refs=5, ref_chars=260):
    """Ringkas paket bukti tanpa menambah fakta baru. Angka riwayat dikirim bersama labelnya dalam satu frasa."""
    m = pack["model"]
    cands = []
    for c in pack["candidates"]:
        row = {"candidate_id": c["candidate_id"], "rank": c["rank"], "arah_skor": factor_phrase(c, m["provisional"]),
               "riwayat": history_phrase(c),
               "registrasi_terakhir": f"registrasi terakhir {c['recency_days']} hari sebelum batas H-40"}
        if c["recent_90_count"]:
            row["registrasi_90_hari"] = f"{c['recent_90_count']} registrasi dalam 90 hari terakhir"
        if c["limited_history"]:
            row["catatan"] = "riwayat terbatas"
        cands.append(row)
    return {
        "input_penyelenggara": pack["input"][:600],
        "target": {k: {"nilai": v["value"], "asal": v["source"]} for k, v in pack["target"].items()},
        "asumsi": pack["assumptions"], "atribut_tidak_tercatat": pack["unsupported"],
        "istilah_tanpa_rujukan": pack["unknown_terms"],
        "rujukan": [{"chunk_id": r["chunk_id"], "sumber": r["citation"], "teks": r["text"][:ref_chars]}
                    for r in top_references(pack, max_refs)],
        "model": {"metode": m["primary_method"], "urutan_sementara": m["provisional"], "batas_H_40": m["cutoff"],
                  "jumlah_kandidat": m["n_candidates"], "arti_skor": m["score_meaning"]},
        "kandidat": cands,
    }


def _post(body, key, timeout, wait_until=0.0):
    """Satu permintaan. Batas per menit (429) ditunggu selama masih dalam `wait_until`."""
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "python-client/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as exc:
        pause = float(exc.headers.get("retry-after") or 5) + 1
        if exc.code == 429 and time.monotonic() + pause < wait_until:
            time.sleep(pause)
            return _post(body, key, timeout, wait_until)
        reason = {401: "API key Groq tidak valid", 413: "paket bukti melebihi batas token",
                  429: "batas pemakaian gratis Groq tercapai"}.get(exc.code, "permintaan ditolak Groq")
        raise GroqError(f"HTTP {exc.code}: {reason}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise GroqError(f"Groq tidak dapat dihubungi ({type(exc).__name__})") from exc


def call_groq(pack, key, system=SYSTEM_PROMPT, rules=EXTRA_RULES, budget_s=40, max_wait_s=None, model_list=None):
    """Coba model berurutan; mengembalikan (keluaran mentah, usage) atau melempar GroqError.

    `max_wait_s` (env GROQ_MAX_WAIT_S): lama menunggu saat batas token per menit tercapai. 0 di web, > 0 di notebook."""
    max_wait_s = float(os.environ.get("GROQ_MAX_WAIT_S", 0)) if max_wait_s is None else max_wait_s
    user = "Paket bukti (JSON):\n" + json.dumps(compact_pack(pack), ensure_ascii=False, separators=(",", ":"))
    errors, start = [], time.monotonic()
    for model in model_list or models():
        left = budget_s + max_wait_s - (time.monotonic() - start)
        if left < 5:
            break
        body = dict(model=model, temperature=0.2, max_completion_tokens=MAX_OUTPUT_TOKENS,
                    messages=[{"role": "system", "content": system + rules}, {"role": "user", "content": user}],
                    response_format={"type": "json_schema",
                                     "json_schema": {"name": "penjelasan", "strict": True, "schema": SCHEMA}})
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"
        try:
            res = _post(body, key, min(left, 25), start + max_wait_s)
            choice = res["choices"][0]
            if choice.get("finish_reason") == "length":
                raise GroqError("jawaban terpotong")
            raw = json.loads(choice["message"]["content"])
            if not isinstance(raw.get("candidates"), list):
                raise GroqError("struktur jawaban tidak sesuai skema")
            for c in raw["candidates"]:
                c["reference_ids"] = target_references(pack)      # dari pemetaan, bukan pilihan LLM
            u = res.get("usage") or {}
            return raw, dict(model=res.get("model", model), input_tokens=u.get("prompt_tokens"),
                             output_tokens=u.get("completion_tokens"))
        except GroqError as exc:
            errors.append(f"{model}: {exc}")
            if "401" in str(exc):
                break
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            errors.append(f"{model}: jawaban tidak dapat dibaca ({type(exc).__name__})")
    raise GroqError("; ".join(errors) or "waktu habis")
