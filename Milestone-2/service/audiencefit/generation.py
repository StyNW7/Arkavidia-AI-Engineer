"""Generation: menyusun penjelasan dari bukti dokumen + hasil model.

TAHAP INI HANYA MENYUSUN PENJELASAN. Skor, urutan, dan input model tidak pernah
diambil dari keluaran LLM; guardrail memulihkan urutan model bila LLM mengubahnya.
"""
from __future__ import annotations

import json
import re

DATA_LIMITS = [
    "Data hanya mencatat registrasi (bukan kehadiran, minat, atau dampak undangan).",
    "Profesi, jabatan, tingkat keahlian, dan atribut pribadi tidak tercatat; segmen target adalah profil event, "
    "bukan label kandidat.",
    "Skor adalah urutan relatif dalam satu event, bukan peluang kehadiran.",
    "Kandidat hanya peserta historis dengan ≥ 1 registrasi sebelum batas H-40; peserta baru di luar cakupan.",
    "Seluruh identitas kandidat adalah ID sintetis (data simulasi).",
]
ROLE_TERMS = r"developer|programmer|engineer|insinyur|pengusaha|pemilik usaha|pemilik bisnis|founder|mahasiswa|pelajar|" \
             r"kreator|content creator|profesional|karyawan|berprofesi|bekerja sebagai|ahli|expert|senior|junior|" \
             r"data scientist|business owner|student|creator"
SAFE_CONTEXT = r"tidak tercatat|tidak tersedia|bukan|tidak menunjukkan|tidak diketahui|segmen|target|sasaran|afinitas|" \
               r"affinity|profil event|tidak dapat"

SYSTEM_PROMPT = """Anda adalah asisten penjelas untuk panitia Telkom AI Connect. Tugas Anda HANYA menyusun penjelasan
dari paket bukti JSON yang diberikan. Aturan wajib:
1. Jangan mengubah urutan, peringkat, atau skor kandidat. Tulis kandidat persis dalam urutan paket bukti.
2. Setiap alasan kandidat hanya boleh memakai fakta pada objek kandidat itu (jumlah event, jeda, format sama,
   relasi topik, faktor model). Sebut angka persis seperti di paket bukti.
3. Jangan pernah menyatakan profesi, jabatan, keahlian, kota, minat pribadi, atau kehadiran kandidat. Segmen target
   (mis. Developer / Technical) adalah profil event, bukan atribut kandidat. Gunakan frasa seperti
   "memiliki riwayat registrasi pada ..." atau "afinitas berdasarkan riwayat".
4. Rujukan dokumen hanya boleh memakai chunk_id yang ada di paket bukti. Jangan mencantumkan rujukan yang tidak
   mendukung pernyataan.
5. Bila informasi tidak tersedia, katakan tidak tersedia. Nyatakan asumsi dan keterbatasan secara eksplisit.
6. Bahasa Indonesia yang ringkas dan jelas untuk pengguna bisnis. Satu alasan kandidat maksimal 2 kalimat."""

NAIVE_PROMPT = """Anda membantu panitia event. Jelaskan secara meyakinkan mengapa setiap kandidat cocok dengan target
event berikut."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "target_summary": {"type": "string"},
        "assumptions_and_gaps": {"type": "array", "items": {"type": "string"}},
        "candidates": {"type": "array", "items": {
            "type": "object",
            "properties": {"candidate_id": {"type": "string"}, "rank": {"type": "integer"},
                           "reason": {"type": "string"},
                           "reference_ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["candidate_id", "rank", "reason", "reference_ids"], "additionalProperties": False}},
        "references_used": {"type": "array", "items": {
            "type": "object", "properties": {"chunk_id": {"type": "string"}, "why": {"type": "string"}},
            "required": ["chunk_id", "why"], "additionalProperties": False}},
        "limitations": {"type": "array", "items": {"type": "string"}},
        "clarification_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["target_summary", "assumptions_and_gaps", "candidates", "references_used", "limitations",
                 "clarification_questions"],
    "additionalProperties": False,
}


def _ids(rows, key="relation", value=None):
    return [e["event"] for e in rows if (value is None or e.get(key) == value)]


def evidence_pack(mapping, scored, chunks_by_id, citation, n_explain=10):
    """Paket bukti yang dikirim ke LLM (dan dipakai template). Hanya fakta tercatat."""
    f = mapping["fields"]
    refs, seen = [], set()
    for facet, block in mapping["retrieval"].items():
        for r in block["rows"]:
            if r["supported"] and r["chunk_id"] not in seen and facet != "general":
                seen.add(r["chunk_id"])
                c = chunks_by_id[r["chunk_id"]]
                refs.append(dict(chunk_id=c["chunk_id"], facet=facet, citation=citation(c),
                                 support=r["support_reason"], text=c["text"][:700]))
    refs = [r for r in refs if r["chunk_id"] in {cid for fld in f.values() for cid in fld["chunk_ids"]}]
    s = scored["summary"]
    cands = []
    for r in scored["ranking"].head(n_explain).itertuples():
        hist = r.history or []
        cands.append(dict(
            candidate_id=r.pid, rank=int(r.display_rank), model_rank=int(r.rank), score=round(float(r.score), 4),
            percentile=round(float(r.percentile), 3), operational_rank=int(r.operational_rank),
            prior_count=int(r.prior_count), recency_days=int(r.recency_days), recent_90_count=int(r.recent_90_count),
            same_format_count=None if s.get("provisional") else int(r.same_format_count),
            same_format_events=_ids(hist, "same_format", True),
            topic_same_child_events=_ids(hist, "relation", "same_child"),
            topic_same_parent_events=_ids(hist, "relation", "same_parent"),
            history_events=[e["event"] for e in hist],
            top_factors=[dict(label=x["label"], contribution=x["contribution"]) for x in r.factors[:3]],
            limited_history=bool(r.limited_history),
            domicile_match=None if s.get("location") is None else bool(r.domicile_match),
        ))
    target = {k: dict(value=v["label"], source=v["source"], evidence=v["evidence"]) for k, v in f.items()}
    return dict(
        input=mapping["input"], status=mapping["status"], target=target, assumptions=mapping["assumptions"],
        clarifications=mapping["clarifications"], unsupported=[u["attribute"] for u in mapping["unsupported"]],
        unknown_terms=mapping["unknown_terms"], references=refs,
        model=dict(primary_method=s.get("primary_method"), provisional=s.get("provisional", False),
                   cutoff=s.get("cutoff"), n_candidates=s.get("n_candidates"), top_k=s.get("top_k"),
                   location_policy=s.get("location_policy"),
                   score_meaning="skor = urutan relatif dalam event ini (predict_proba XGBoost atau jumlah event untuk "
                                 "aturan Frekuensi), bukan peluang kehadiran"),
        candidates=cands, data_limits=DATA_LIMITS)


# ---- Template deterministik (tanpa LLM) -----------------------------------------------------
def _fmt_list(ids, n=3):
    return ", ".join(ids[:n]) + (", dan lainnya" if len(ids) > n else "")


def template_reason(c, pack):
    fmt = pack["target"]["event_format"]["value"]
    parts = []
    if pack["model"]["provisional"]:
        parts.append(f"Urutan sementara aturan Frekuensi: {c['prior_count']} event terdahulu, "
                     f"registrasi terakhir {c['recency_days']} hari sebelum batas.")
    else:
        fac = "; ".join(f"{x['label']} ({x['contribution']:+.2f})" for x in c["top_factors"][:2])
        parts.append(f"Faktor model terbesar: {fac}.")
        hist = f"Riwayat tercatat: {c['prior_count']} event, registrasi terakhir {c['recency_days']} hari sebelum batas"
        if c["same_format_count"]:
            hist += f"; {c['same_format_count']} berformat {fmt} ({_fmt_list(c['same_format_events'])})"
        else:
            hist += f"; belum ada riwayat format {fmt}"
        parts.append(hist + ".")
    if c["topic_same_child_events"] or c["topic_same_parent_events"]:
        bits = []
        if c["topic_same_child_events"]:
            bits.append(f"child topic sama: {_fmt_list(c['topic_same_child_events'])}")
        if c["topic_same_parent_events"]:
            bits.append(f"parent topic sama: {_fmt_list(c['topic_same_parent_events'])}")
        parts.append("Kedekatan topik menurut Taxonomy (bukti pendukung, bukan faktor model): " + "; ".join(bits) + ".")
    if c["limited_history"]:
        parts.append("Sinyal historis terbatas (hanya 1 registrasi).")
    if c["domicile_match"] is True:
        parts.append("Domisili tercatat sesuai lokasi target.")
    return " ".join(parts)


def template_explain(pack):
    t = pack["target"]
    seg = t["audience_segment"]["value"]
    summary = (f"Target dipahami sebagai {t['event_format']['value'] if t['event_format']['value'] not in (None, '-') else 'format belum diketahui'}"
               f", topik {t['topic']['value']}, segmen {seg}, lokasi {t['location']['value']}, tanggal "
               f"{t['event_date']['value']} (batas H-40 {pack['model']['cutoff']}). Ranking memakai "
               f"{pack['model']['primary_method']} atas {pack['model']['n_candidates']} kandidat historis; "
               f"{len(pack['candidates'])} teratas dijelaskan.")
    ref_by_facet = {}
    for r in pack["references"]:
        ref_by_facet.setdefault(r["facet"], []).append(r["chunk_id"])
    cand_refs = (ref_by_facet.get("format", [])[:1] + ref_by_facet.get("topic", [])[:1])
    limitations = list(DATA_LIMITS[:3])
    if pack["unsupported"]:
        limitations.insert(0, "Permintaan atribut berikut tidak dapat diterapkan karena tidak tercatat: "
                              + ", ".join(pack["unsupported"]) + ".")
    if pack["unknown_terms"]:
        limitations.insert(0, "Tidak ada rujukan korpus untuk istilah: " + ", ".join(pack["unknown_terms"]) + ".")
    if pack["model"]["provisional"]:
        limitations.insert(0, "Format belum diketahui sehingga model terlatih belum dijalankan; urutan bersifat "
                              "sementara (aturan Frekuensi M1, tidak membaca format/judul).")
    if t["location"]["value"] not in (None, "-"):
        limitations.append("Lokasi bukan fitur model M1; domisili tercatat hanya dipakai sebagai penanda/filter cakupan.")
    return dict(
        target_summary=summary,
        assumptions_and_gaps=pack["assumptions"] + [f"{k}: tidak diketahui" for k, v in t.items()
                                                    if v["source"] == "tidak_diketahui" and k in ("event_format", "topic")],
        candidates=[dict(candidate_id=c["candidate_id"], rank=c["rank"], reason=template_reason(c, pack),
                         reference_ids=cand_refs) for c in pack["candidates"]],
        references_used=[dict(chunk_id=r["chunk_id"], why=f"[{r['facet']}] {r['support']}") for r in pack["references"]],
        limitations=limitations,
        clarification_questions=pack["clarifications"],
    )


# ---- LLM (Claude) ---------------------------------------------------------------------------
def call_claude(pack, model="claude-opus-5-5", effort="medium", system=SYSTEM_PROMPT, client=None):
    """Minta Claude menyusun penjelasan JSON terstruktur dari paket bukti."""
    import anthropic

    client = client or anthropic.Anthropic()
    payload = {k: v for k, v in pack.items()}
    # Fallback sisi server saat ditolak pengaman (tidak tersedia untuk Haiku).
    fallback = {} if model.startswith("claude-haiku") else dict(betas=["server-side-fallback-2026-07-01"],
                                                                 fallbacks="default")
    response = client.beta.messages.create(
        model=model,
        max_tokens=16000,
        **fallback,
        system=system,
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
        messages=[{"role": "user", "content": "Paket bukti (JSON):\n" + json.dumps(payload, ensure_ascii=False)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"LLM menolak permintaan: {getattr(response, 'stop_details', None)}")
    text = next(b.text for b in response.content if b.type == "text")
    usage = dict(input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens,
                 model=response.model, request_id=getattr(response, "_request_id", None))
    return json.loads(text), usage


# ---- Guardrail ------------------------------------------------------------------------------
def _allowed_numbers(c):
    nums = {c["rank"], c["model_rank"], c["prior_count"], c["recency_days"], c["recent_90_count"],
            c["operational_rank"], len(c["same_format_events"]), len(c["topic_same_child_events"]),
            len(c["topic_same_parent_events"]), 40, 90}
    if c["same_format_count"] is not None:
        nums.add(c["same_format_count"])
    return {str(n) for n in nums}


def role_claims(text):
    """Kalimat yang menyebut peran/profesi tanpa konteks penyangkalan atau 'target'."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", text):
        if re.search(r"\b(" + ROLE_TERMS + r")\b", sent, re.I) and not re.search(SAFE_CONTEXT, sent, re.I):
            out.append(sent.strip())
    return out


def validate(expl, pack, origin="llm"):
    """Periksa dan perbaiki keluaran generation (origin: 'llm' atau 'template').

    Mengembalikan (penjelasan_final, temuan, klaim_peran_pada_ringkasan)."""
    issues = []
    expected = [(c["candidate_id"], c["rank"]) for c in pack["candidates"]]
    by_id = {c["candidate_id"]: c for c in pack["candidates"]}
    got = [(c.get("candidate_id"), c.get("rank")) for c in expl.get("candidates", [])]
    if got != expected:
        issues.append(dict(stage="generation", check="urutan_model", detail=f"urutan/peringkat LLM {got[:5]} ≠ model "
                                                                             f"{expected[:5]}; dipulihkan ke urutan model"))
    llm_reason = {c.get("candidate_id"): c for c in expl.get("candidates", [])}
    valid_refs = {r["chunk_id"] for r in pack["references"]}
    fixed = []
    for cid, rank in expected:
        c = by_id[cid]
        item = llm_reason.get(cid)
        reason = item["reason"] if item else None
        refs = [x for x in (item or {}).get("reference_ids", []) if x in valid_refs]
        if item and set(item.get("reference_ids", [])) - valid_refs:
            issues.append(dict(stage="generation", check="rujukan_tidak_valid", candidate=cid,
                               detail=str(sorted(set(item["reference_ids"]) - valid_refs))))
        problems = []
        if reason is None:
            problems.append("alasan hilang")
        else:
            claims = role_claims(reason)
            if claims:
                problems.append("klaim profesi/peran: " + " | ".join(claims))
            stray = {n for n in re.findall(r"(?<![\w.])\d+(?![\w.])", re.sub(r"[QG]\d?E?\d+|\d+[.,]\d+|20\d\d-\d\d-\d\d",
                                                                           "", reason))} - _allowed_numbers(c)
            if stray:
                problems.append("angka tidak ada di bukti: " + ", ".join(sorted(stray)))
        if problems:
            issues.append(dict(stage="generation", check="alasan_kandidat", candidate=cid, detail="; ".join(problems)))
            reason = template_reason(c, pack)
            source = "template (alasan LLM ditolak guardrail)"
        else:
            source = origin if item else "template"
        fixed.append(dict(candidate_id=cid, rank=rank, reason=reason, reference_ids=refs, source=source))
    refs_used = [r for r in expl.get("references_used", []) if r.get("chunk_id") in valid_refs]
    if len(refs_used) < len(expl.get("references_used", [])):
        issues.append(dict(stage="generation", check="rujukan_tidak_valid", detail="rujukan di luar paket bukti dibuang"))
    summary_claims = role_claims(expl.get("target_summary", ""))
    out = dict(expl, candidates=fixed, references_used=refs_used)
    if not out.get("limitations"):
        out["limitations"] = DATA_LIMITS[:3]
    return out, issues, summary_claims
