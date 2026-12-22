"""Generation dengan Groq (paket gratis). HANYA menyusun teks; skor dan urutan tetap dari model M1.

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

URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODELS = "openai/gpt-oss-120b,openai/gpt-oss-20b"
MAX_OUTPUT_TOKENS = 3000

EXTRA_RULES = """
7. Susun reason sebagai dua kalimat terpisah. Kalimat 1: faktor_model beserta arahnya. Kalimat 2: fakta riwayat, dengan
   jumlah event berformat sama dan jumlah event bertopik sama disebut sendiri-sendiri. Topik BUKAN faktor skor.
   Jangan menghubungkan riwayat dengan skor memakai kata "sehingga" atau "karena".
8. reason: 1-2 kalimat yang spesifik untuk kandidat itu, tidak menyalin kalimat yang sama untuk semua kandidat.
   Tulis bilangan dengan angka, jangan membulatkan, dan jangan menghitung angka baru.
9. reference_ids: 0-2 chunk_id dari paket yang membahas format atau topik event.
10. Jangan menyebut nama field JSON atau chunk_id di dalam teks; chunk_id hanya untuk reference_ids.
11. Data hanya mencatat REGISTRASI. Tulis "terdaftar pada" atau "memiliki registrasi pada"; jangan memakai kata
    mengikuti, ikut, menghadiri, hadir, atau berpartisipasi untuk kandidat.
12. faktor_model berisi arah pengaruh sebuah fitur terhadap skor, BUKAN nilai fiturnya. Tulis misalnya "skor terutama
    dinaikkan oleh faktor X". Jangan menyimpulkan X itu tinggi, rendah, dekat, jauh, sering, atau baru dari faktor ini."""

ATTENDANCE = re.compile(r"\b(mengikuti|diikuti|ikut|menghadiri|dihadiri|hadir|kehadiran|berpartisipasi|partisipasi)\b", re.I)
# Kata sifat nilai yang ditempelkan pada nama faktor, mis. "jarak daftar ... relatif dekat": kontribusi dibaca sebagai nilai.
FACTOR_AS_VALUE = re.compile(r"\b(jarak|jeda|kemiripan|proporsi|frekuensi|aktivitas)\b[^.;,]{0,60}?"
                             r"\b(tinggi|rendah|dekat|jauh|besar|kecil|pendek|singkat|panjang|lama)\b", re.I)

CAUSAL = re.compile(r"\b(sehingga|karena|oleh sebab itu)\b", re.I)


def unsupported_wording(text):
    """Klaim yang tidak didukung data registrasi atau salah membaca faktor model."""
    out = []
    if m := ATTENDANCE.search(text):
        out.append(f"menyiratkan kehadiran ('{m.group(0)}'), data hanya registrasi")
    if m := FACTOR_AS_VALUE.search(text):
        out.append(f"kontribusi faktor dibaca sebagai nilai ('{m.group(0)}')")
    if m := CAUSAL.search(text):
        out.append(f"menghubungkan riwayat dengan skor sebagai sebab-akibat ('{m.group(0)}')")
    return out


def clean(text):
    """Samakan tanda hubung dan spasi khusus keluaran LLM agar pemeriksaan angka dan tampilan konsisten."""
    return re.sub(r"[\u00a0\u202f\u2009]", " ", re.sub(r"[\u2010\u2011]", "-", text)).strip()

SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {"type": "array", "items": {
            "type": "object",
            "properties": {"candidate_id": {"type": "string"}, "rank": {"type": "integer"},
                           "reason": {"type": "string"},
                           "reference_ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["candidate_id", "rank", "reason", "reference_ids"], "additionalProperties": False}},
    },
    "required": ["candidates"],
    "additionalProperties": False,
}


class GroqError(RuntimeError):
    pass


def models():
    return [m.strip() for m in os.environ.get("GROQ_MODELS", DEFAULT_MODELS).split(",") if m.strip()]


def compact_pack(pack, max_refs=5, ref_chars=260):
    """Ringkas paket bukti tanpa menambah fakta baru."""
    m = pack["model"]
    cands = []
    for c in pack["candidates"]:
        row = {"candidate_id": c["candidate_id"], "rank": c["rank"], "jumlah_event_terdahulu": c["prior_count"],
               "hari_sejak_registrasi_terakhir_sebelum_batas": c["recency_days"],
               "registrasi_90_hari_terakhir": c["recent_90_count"],
               }
        if not m["provisional"]:
            row["faktor_model"] = [f"{f['label']}: {'menaikkan' if f['contribution'] >= 0 else 'menurunkan'} skor"
                                   for f in c["top_factors"][:2]]
        if c["same_format_count"] is not None:
            row["jumlah_event_format_sama"] = c["same_format_count"]
            row["contoh_event_format_sama"] = c["same_format_events"][:2]
        if c["topic_same_child_events"]:
            row["jumlah_event_topik_sama"] = len(c["topic_same_child_events"])
            row["contoh_event_topik_sama"] = c["topic_same_child_events"][:2]
        if c["topic_same_parent_events"]:
            row["jumlah_event_topik_serumpun"] = len(c["topic_same_parent_events"])
        if c["limited_history"]:
            row["riwayat_terbatas"] = True
        cands.append(row)
    return {
        "input_penyelenggara": pack["input"][:600],
        "target": {k: {"nilai": v["value"], "asal": v["source"]} for k, v in pack["target"].items()},
        "asumsi": pack["assumptions"], "atribut_tidak_tercatat": pack["unsupported"],
        "istilah_tanpa_rujukan": pack["unknown_terms"],
        "rujukan": [{"chunk_id": r["chunk_id"], "sumber": r["citation"], "teks": r["text"][:ref_chars]}
                    for r in pack["references"][:max_refs]],
        "model": {"metode": m["primary_method"], "urutan_sementara": m["provisional"], "batas_H_40": m["cutoff"],
                  "jumlah_kandidat": m["n_candidates"], "arti_skor": m["score_meaning"]},
        "kandidat": cands,
    }


def _post(body, key, timeout):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "python-client/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as exc:
        reason = {401: "API key Groq tidak valid", 413: "paket bukti melebihi batas token",
                  429: "batas pemakaian gratis Groq tercapai"}.get(exc.code, "permintaan ditolak Groq")
        raise GroqError(f"HTTP {exc.code}: {reason}") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise GroqError(f"Groq tidak dapat dihubungi ({type(exc).__name__})") from exc


def call_groq(pack, system, key, budget_s=40):
    """Coba model berurutan; mengembalikan (keluaran mentah, usage) atau melempar GroqError."""
    user = "Paket bukti (JSON):\n" + json.dumps(compact_pack(pack), ensure_ascii=False, separators=(",", ":"))
    errors, start = [], time.monotonic()
    for model in models():
        left = budget_s - (time.monotonic() - start)
        if left < 5:
            break
        body = dict(model=model, temperature=0.2, max_completion_tokens=MAX_OUTPUT_TOKENS,
                    messages=[{"role": "system", "content": system + EXTRA_RULES}, {"role": "user", "content": user}],
                    response_format={"type": "json_schema",
                                     "json_schema": {"name": "penjelasan", "strict": True, "schema": SCHEMA}})
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"
        try:
            res = _post(body, key, min(left, 25))
            choice = res["choices"][0]
            if choice.get("finish_reason") == "length":
                raise GroqError("jawaban terpotong")
            raw = json.loads(choice["message"]["content"])
            if not isinstance(raw.get("candidates"), list):
                raise GroqError("struktur jawaban tidak sesuai skema")
            for c in raw["candidates"]:
                c["reason"] = clean(c["reason"])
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
