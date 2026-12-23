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
DENIAL = r"tidak tercatat|tidak tersedia|tidak diketahui|tidak dapat"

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


def _dec(x):
    return f"{x:+.2f}".replace(".", ",")


def factor_phrase(c, provisional=False, n=2, values=False):
    """Arah pengaruh faktor model terbesar, mis. "dinaikkan oleh A dan diturunkan oleh B"."""
    if provisional:
        return "dinaikkan oleh jumlah event terdahulu"
    top = c["top_factors"][:n]
    parts = []
    for verb, sign in (("dinaikkan oleh", 1), ("diturunkan oleh", -1)):
        names = [factor_name(f["label"]) + (f" ({_dec(f['contribution'])})" if values else "")
                 for f in top if (f["contribution"] >= 0) == (sign > 0)]
        if names:
            parts.append(f"{verb} {' dan '.join(names)}")
    return " dan ".join(parts)


def history_phrase(c, fmt=None, events=False):
    """Fakta riwayat dengan label di samping setiap angka, mis. "6 event terdahulu, termasuk 2 event berformat sama"."""
    bits = []
    for n, label, ids in ((c["same_format_count"], f"berformat {fmt or 'sama'}", c["same_format_events"]),
                          (len(c["topic_same_child_events"]), "bertopik sama", c["topic_same_child_events"]),
                          (len(c["topic_same_parent_events"]), "bertopik serumpun", c["topic_same_parent_events"])):
        if n:
            bits.append(f"{n} event {label}" + (f" ({_fmt_list(ids)})" if events else ""))
    joined = bits[0] if len(bits) == 1 else ", ".join(bits[:-1]) + f" dan {bits[-1]}" if bits else ""
    return f"{c['prior_count']} event terdahulu" + (f", termasuk {joined}" if bits else "")


def template_reason(c, pack):
    prov = pack["model"]["provisional"]
    parts = [f"Skor terutama {factor_phrase(c, prov, values=not prov)}.",
             f"Terdaftar pada {history_phrase(c, pack['target']['event_format']['value'], events=True)}.",
             f"Registrasi terakhir {c['recency_days']} hari sebelum batas H-40."]
    if c["limited_history"]:
        parts.append("Riwayatnya terbatas, hanya 1 registrasi.")
    if c["domicile_match"] is True:
        parts.append("Domisili tercatat sesuai lokasi target.")
    return " ".join(parts)


def target_references(pack):
    """Chunk teratas yang menjelaskan format dan topik target (sudah lolos uji dukungan saat pemetaan)."""
    return [next(r["chunk_id"] for r in pack["references"] if r["facet"] == facet)
            for facet in ("format", "topic") if any(r["facet"] == facet for r in pack["references"])]


def template_explain(pack):
    t = pack["target"]
    seg = t["audience_segment"]["value"]
    summary = (f"Target dipahami sebagai {t['event_format']['value'] if t['event_format']['value'] not in (None, '-') else 'format belum diketahui'}"
               f", topik {t['topic']['value']}, segmen {seg}, lokasi {t['location']['value']}, tanggal "
               f"{t['event_date']['value']} (batas H-40 {pack['model']['cutoff']}). Ranking memakai "
               f"{pack['model']['primary_method']} atas {pack['model']['n_candidates']} kandidat historis; "
               f"{len(pack['candidates'])} teratas dijelaskan.")
    cand_refs = target_references(pack)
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
# Setiap angka diperiksa BERSAMA labelnya: "6 event berformat sama" ditolak bila 6 adalah jumlah seluruh event.
_WORDS = dict(nol=0, satu=1, dua=2, tiga=3, empat=4, lima=5, enam=6, tujuh=7, delapan=8, sembilan=9, sepuluh=10)
FIELD_NAMES = {
    "prior_count": "jumlah event terdahulu", "recency_days": "jeda sejak registrasi terakhir",
    "recent_90_count": "registrasi 90 hari terakhir", "same_format_count": "jumlah event berformat sama",
    "topic_same_child_events": "event bertopik sama", "topic_same_parent_events": "event bertopik serumpun",
    "operational_rank": "peringkat Frekuensi", "top_factors": "faktor model", "limited_history": "riwayat terbatas",
}
ATTENDANCE = re.compile(r"\b(mengikuti|diikuti|ikut|menghadiri|dihadiri|hadir|kehadiran|berpartisipasi|partisipasi)\b", re.I)
CAUSAL = re.compile(r"\b(sehingga|karena|oleh sebab itu)\b", re.I)
# Kontribusi faktor dibaca sebagai nilainya, mis. "jarak daftar ... relatif dekat".
FACTOR_AS_VALUE = re.compile(r"\b(jarak|jeda|kemiripan|proporsi|frekuensi|aktivitas)\b[^.;,]{0,60}?"
                             r"\b(tinggi|rendah|dekat|jauh|besar|kecil|pendek|singkat|panjang|lama)\b", re.I)
_NEG = r"\b(?:tanpa|tidak ada|belum ada|tidak memiliki|belum memiliki|tidak terdaftar|belum terdaftar)\b"
_CUT = re.compile(_NEG + r"|,|\btermasuk\b|\btetapi\b|\bnamun\b|\bdan\b(?! (?:ber)?(?:topik|format))")
_UP, _DOWN = r"(?:dinaikkan|didorong|ditingkatkan)", r"(?:diturunkan|ditekan|dikurangi)"
_UP_ACT, _DOWN_ACT = r"(?:menaikkan|mendorong|meningkatkan)", r"(?:menurunkan|menekan|mengurangi)"
_FACTORS = ["jumlah event terdahulu", "frekuensi registrasi", "jeda sejak registrasi terakhir", "aktivitas 90 hari terakhir",
            "rata-rata jarak daftar ke hari acara", "jumlah event berformat sama", "proporsi event berformat sama",
            "kemiripan judul", "format sasaran"]

_FACTOR_FILLER = set("skor skornya ini kandidat terutama oleh faktor dan serta sedangkan sementara tetapi namun juga yang sedikit "
                     "sebagian model adalah utama dengan pengaruh lalu".split())


def factor_name(label):
    return re.sub(r"\s*\(.*\)$", "", label).lower()


def polish(text):
    """Rapikan ejaan keluaran LLM tanpa mengubah fakta: tanda hubung, nama field, kata kerja pasif, huruf kapital, titik."""
    text = re.sub(r"[\u00a0\u202f\u2009]", " ", re.sub(r"[\u2010\u2011]", "-", text))
    text = re.sub(r"\b[A-Za-z0-9]+(?:_[A-Za-z0-9]+)+\b", lambda m: FIELD_NAMES.get(m[0].lower(), m[0].replace("_", " ")), text)
    text = re.sub(r"\bmen(aikkan|urunkan) oleh\b", lambda m: "din" + m[1] + " oleh" if m[1] == "aikkan" else "diturunkan oleh",
                  text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m[1] + m[2].upper(), text)
    return text if not text or text[-1] in ".!?" else text + "."


def _labels(seg, fmt=None):
    """Jenis fakta yang disebut pada potongan kalimat di sekitar sebuah angka."""
    same = r"(?:yang )?(?:sama|serupa)"
    named = "|" + re.escape(fmt.lower()) if fmt else ""
    out = set()
    if "<r90>" in seg:
        return {"recent"}
    if re.search(r"format\w* (?:yang )?(?:berbeda|lain)", seg):
        out.add("other_format")
    if re.search(rf"format (?:(?:dan|maupun|atau|serta) (?:ber)?topik )?(?:{same}{named})", seg):
        out.add("format")
    if re.search(rf"topik (?:(?:dan|maupun|atau|serta) (?:ber)?format )?{same}", seg):
        out.add("topic")
    if re.search(r"serumpun", seg):
        out.add("parent")
    if out:
        return out
    if re.search(r"\bhari\b", seg):
        return {"recency"}
    if re.search(r"\b(event|acara|kegiatan|registrasi|pendaftaran|kali)\b", seg):
        return {"prior"}
    return out


def _expected(labels, c):
    sf, child, parent = c["same_format_count"], c["topic_same_child_events"], c["topic_same_parent_events"]
    value = dict(prior=c["prior_count"], recent=c["recent_90_count"], recency=c["recency_days"], format=sf,
                 other_format=None if sf is None else c["prior_count"] - sf, topic=len(child), parent=len(parent))
    if labels == {"topic", "parent"}:
        return len(child) + len(parent)
    if "format" in labels and len(labels) == 2 and labels & {"topic", "parent"}:     # irisan, bukan masing-masing
        return None if sf is None else len(set(c["same_format_events"]) & set(child if "topic" in labels else parent))
    return value[next(iter(labels))] if len(labels) == 1 else None


NAMES = dict(prior="event terdahulu", recent="registrasi 90 hari terakhir", recency="hari sejak registrasi terakhir",
             format="event berformat sama", other_format="event berformat lain", topic="event bertopik sama",
             parent="event bertopik serumpun")


def fact_errors(text, c, pack):
    """Angka, ID, dan arah faktor yang tidak sesuai dengan fakta kandidat `c`."""
    errors, prov = [], pack["model"]["provisional"]
    fmt = pack["target"]["event_format"]["value"]
    t = re.sub(r"\s+", " ", text.lower())
    for pid in set(re.findall(r"\bg\d{4}\b", t)) - {c["candidate_id"].lower()}:
        errors.append(f"menyebut kandidat lain ({pid.upper()})")
    for ev in set(re.findall(r"\bq\de\d+\b", t)) - {e.lower() for e in c["history_events"]}:
        errors.append(f"event {ev.upper()} tidak ada di riwayat kandidat")
    if re.search(r"\bd\d\d-\d+\b", t):
        errors.append("chunk_id ditulis di dalam kalimat")
    dates = {str(pack["model"]["cutoff"]), str(pack["target"]["event_date"]["value"])}
    for d in set(re.findall(r"\b20\d\d-\d\d-\d\d\b", t)) - dates:
        errors.append(f"tanggal {d} tidak ada di bukti")
    t = re.sub(r"\b(?:g\d{4}|q\de\d+|d\d\d-\d+|20\d\d-\d\d-\d\d)\b", " ", t)
    known = [c["score"], c["percentile"], *(f["contribution"] for f in c["top_factors"])]
    for raw in re.findall(r"\d+[.,]\d+", t):
        places = len(re.split(r"[.,]", raw)[1])
        if not any(f"{abs(v):.{places}f}" == raw.replace(",", ".") for v in known):
            errors.append(f"angka {raw} tidak ada di bukti")
    t = re.sub(r"[+-]?\d+[.,]\d+", " ", t)
    t = re.sub(r"\(\s*[,\s]*(?:dan lainnya)?\s*\)", " ", t)
    t = re.sub(r"\bh-40\b", " ", t)
    for sent in re.split(r"[.!?;]", t):
        verbs = [(m.start(), 1) for m in re.finditer(_UP, sent)] + [(m.start(), -1) for m in re.finditer(_DOWN, sent)]
        active = [(m.start(), 1) for m in re.finditer(_UP_ACT, sent)] + [(m.start(), -1) for m in re.finditer(_DOWN_ACT, sent)]
        if verbs or active:                                                       # kalimat faktor model
            sign = {factor_name(f["label"]): 1 if f["contribution"] >= 0 else -1 for f in c["top_factors"]}
            if prov:
                sign = {"jumlah event terdahulu": 1}
            for name in _FACTORS:
                for m in re.finditer(re.escape(name), sent):
                    before = [v for v in verbs if v[0] < m.start()]
                    after = [v for v in active if v[0] > m.start()]
                    said = max(before)[1] if before else min(after)[1] if after else None
                    if name not in sign:
                        errors.append(f"faktor '{name}' bukan faktor utama kandidat")
                    elif said and said != sign[name]:
                        errors.append(f"arah faktor '{name}' terbalik")
                sent = sent.replace(name, " " * len(name))            # panjang tetap: posisi kata kerja tidak bergeser
            for clause in re.split(rf"\b(?:{_UP}|{_DOWN}|{_UP_ACT}|{_DOWN_ACT})\b", sent):       # sisa kalimat hanya kata penghubung
                extra = set(re.findall(r"[a-z][a-z-]+", clause)) - _FACTOR_FILLER
                if extra:
                    errors.append(f"keterangan faktor di luar bukti ('{' '.join(clause.split())[:60]}')")
        sent = re.sub(r"\b(?:dalam |pada )?90 hari(?: terakhir)?", " <r90> ", sent)
        sent = re.sub(r"(?<!salah )\b(" + "|".join(_WORDS) + r")\b(?= (?:event|acara|kegiatan|registrasi|kali|di antaranya|hari|ber))",
                      lambda m: str(_WORDS[m[1]]), sent)
        nums = list(re.finditer(r"(?<![\w<])\d+(?![\w>])", sent))
        for i, m in enumerate(nums):
            after = sent[m.end():nums[i + 1].start() if i + 1 < len(nums) else len(sent)]
            before = sent[nums[i - 1].end() if i else 0:m.start()]
            n = int(m[0])
            if re.search(r"peringkat(?: ke| frekuensi| model)?[ -]*$", before):
                if n not in (c["rank"], c["model_rank"], c["operational_rank"]):
                    errors.append(f"peringkat {n} tidak ada di bukti")
                continue
            cut = _CUT.search(after)
            labels = _labels(after[:cut.start()] if cut else after, fmt) or _labels(before[-45:], fmt)
            if not labels:
                errors.append(f"angka {n} tanpa keterangan yang dapat diperiksa")
            elif (want := _expected(labels, c)) != n:
                what = " dan ".join(NAMES[x] for x in sorted(labels))
                errors.append(f"{n} {what}, seharusnya {'tidak diketahui' if want is None else want}")
        for m in re.finditer(_NEG + r"([^,\d]*)", sent):                             # "tanpa event berformat sama"
            seg = re.split(r"\btetapi\b|\bnamun\b", m[1])[0]
            for x in _labels(seg, fmt) - {"prior", "recency"}:
                if _expected({x}, c):
                    errors.append(f"menyatakan tidak ada {NAMES[x]}, seharusnya {_expected({x}, c)}")
    return list(dict.fromkeys(errors))


def wording_errors(text):
    """Klaim yang tidak didukung data registrasi atau salah membaca faktor model."""
    out = []
    if m := ATTENDANCE.search(text):
        out.append(f"menyiratkan kehadiran ('{m.group(0)}'), data hanya registrasi")
    if m := FACTOR_AS_VALUE.search(text):
        out.append(f"kontribusi faktor dibaca sebagai nilai ('{m.group(0)}')")
    if m := re.search(r"\b(?:terdaftar|registrasi) pada \d+ hari\b", text, re.I):
        out.append(f"jeda registrasi ditulis janggal ('{m.group(0)}')")
    if m := CAUSAL.search(text):
        out.append(f"menghubungkan riwayat dengan skor sebagai sebab-akibat ('{m.group(0)}')")
    return out


def role_claims(text, strict=False):
    """Kalimat yang menyebut peran/profesi. `strict` (alasan kandidat): hanya penyangkalan yang diterima."""
    safe = DENIAL if strict else SAFE_CONTEXT
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text)
            if re.search(r"\b(" + ROLE_TERMS + r")\b", s, re.I) and not re.search(safe, s, re.I)]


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
            reason = polish(reason)
            claims = role_claims(reason, strict=True)
            if claims:
                problems.append("klaim profesi/peran: " + " | ".join(claims))
            problems += wording_errors(reason)
            problems += fact_errors(reason, c, pack)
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
