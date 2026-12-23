"""Pemetaan deskripsi target -> karakteristik event yang diterima model Milestone 1.

INI ADALAH TAHAP YANG MENGUBAH INPUT MODEL. Semua aturan deterministik (tanpa LLM),
sehingga input model yang sama selalu menghasilkan skor yang sama. Setiap nilai
membawa asal-usul: `eksplisit`, `pemetaan_dokumen`, `asumsi`, atau `tidak_diketahui`.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date, timedelta

import numpy as np

from .contract import CONTRACT, FORMAT_LABELS  # noqa: F401  (diekspor ulang untuk API)
from .retrieval import LIMIT_QUERIES, support_check, tokenize

# Label yang sama persis dengan data latih (eksplisit).
FORMAT_EXPLICIT = [
    (r"hands[- ]?on workshop|workshop|lokakarya", "workshop"),
    (r"webinar", "webinar"),
    (r"ai clinic|klinik ai|clinic|klinik", "clinic"),
    (r"panel discussion|diskusi panel|panel", "panel"),
    (r"learning session", "learning"),
]
# Istilah dokumen yang belum ada di label data latih -> kategori yang didukung (Program Types Guideline).
FORMAT_DOC_SYNONYMS = [
    (r"digital talks?", "webinar", "Program Types: Digital Talks = Seminar atau Webinar"),
    (r"seminar", "webinar", "Program Types: Digital Talks = Seminar atau Webinar"),
    (r"talk ?show", "panel", "Program Types: Panel Discussion / Talkshow"),
    (r"konsultasi|coaching|pendampingan|mentoring|1[- ]on[- ]1|one[- ]on[- ]one", "clinic",
     "Program Types: AI Clinic for Business = Konsultasi bisnis 1-on-1 dengan expert"),
    (r"praktik langsung|hands[- ]on|kelas praktik|pelatihan praktis", "workshop",
     "Program Types: AI Connect = Workshop (pendekatan hands-on)"),
    (r"sesi pembelajaran", "learning", "ToR Q1 2026: 'Sesi pembelajaran' (Learning Session)"),
]
FORMAT_UNSUPPORTED = r"hackathon|bootcamp|meetup|community gathering|gathering|university visit|kunjungan kampus|" \
                     r"sertifikasi|certification|lomba|kompetisi|expo|pameran|konferensi"
SEGMENTS = {
    "Developer / Technical": r"developer|teknis|technical|programmer|engineer|pengembang|software|coder",
    "Business Owner": r"pelaku usaha|pemilik usaha|pemilik bisnis|business owner|umkm|ukm|founder|pengusaha|wirausaha",
    "Student": r"mahasiswa|pelajar|student|siswa",
    "Creator": r"kreator|creator|content creator|pembuat konten|konten kreator",
    "Professional": r"profesional|professional|karyawan|pekerja kantoran|pekerja",
}
UNSUPPORTED = [
    (r"berprofesi|profesinya|profesi|pekerjaannya|bekerja sebagai|jabatan", "profesi/jabatan individu"),
    (r"\bsenior\b|\bjunior\b|tingkat keahlian|level keahlian|\bexpert\b|\bahli\b|berpengalaman", "tingkat keahlian"),
    (r"pernah hadir|kehadiran|benar-benar hadir|yang hadir|datang langsung|attendance", "kehadiran (hanya registrasi yang tercatat)"),
    (r"\busia\b|\bumur\b|gender|perempuan|laki-laki|wanita|pria", "atribut demografis"),
    (r"penghasilan|pendapatan|gaji|omzet", "atribut finansial"),
    (r"email|nomor telepon|nomor hp|whatsapp|kontak pribadi", "data kontak pribadi"),
]
DELIVERY = [(r"online|daring|zoom|virtual|webinar", "online"), (r"offline|luring|tatap muka|onsite|on-site", "offline")]
MONTHS = {"januari": 1, "january": 1, "jan": 1, "februari": 2, "february": 2, "feb": 2, "maret": 3, "march": 3,
          "mar": 3, "april": 4, "apr": 4, "mei": 5, "may": 5, "juni": 6, "june": 6, "jun": 6, "juli": 7,
          "july": 7, "jul": 7, "agustus": 8, "august": 8, "agu": 8, "aug": 8, "september": 9, "sep": 9,
          "oktober": 10, "october": 10, "okt": 10, "oct": 10, "november": 11, "nov": 11, "desember": 12,
          "december": 12, "des": 12, "dec": 12}
TOPIC_LEXICON = {
    "1.1": ["konsep ai", "cara kerja ai", "dasar-dasar ai", "demystifying", "pengenalan ai"],
    "1.2": ["everyday ai", "literasi ai", "ai literacy", "ai sehari-hari", "ai untuk pemula"],
    "1.3": ["tren ai", "ai trends", "masa depan ai", "perkembangan ai"],
    "2.1": ["llm", "gpt", "chatgpt", "chatbot", "large language model", "model bahasa"],
    "2.2": ["prompt engineering", "prompting", "prompt"],
    "2.3": ["multimodal", "generasi gambar", "image generation", "video ai"],
    "2.4": ["generative ai", "genai", "aplikasi generative"],
    "3.1": ["ide konten", "ideasi", "content ideation", "brainstorming"],
    "3.2": ["produksi konten", "content production", "pembuatan konten", "membuat konten"],
    "3.3": ["creative workflow", "alur kerja kreatif"],
    "3.4": ["creator economy", "monetisasi konten", "monetisasi"],
    "4.1": ["ai coding", "coding", "pemrograman", "programming", "ngoding", "debugging", "code generation"],
    "4.2": ["aplikasi ai", "pengembangan aplikasi", "membangun aplikasi", "app development"],
    "4.3": ["ai agent", "agen ai", "agentic", "otomatisasi", "otomasi", "automation"],
    "4.4": ["prototyping", "prototipe", "prototype", "mvp"],
    "5.1": ["produktivitas kerja", "workplace productivity", "produktivitas"],
    "5.2": ["use case bisnis", "business use case", "masalah bisnis", "permasalahan bisnis", "kebutuhan bisnis"],
    "5.3": ["strategi ai", "ai strategy", "transformasi digital", "transformasi"],
    "5.4": ["pertumbuhan bisnis", "growth", "decision support", "pengambilan keputusan"],
    "6.1": ["karier", "karir", "career", "talenta digital", "digital talent"],
    "6.2": ["future of work", "masa depan kerja", "dunia kerja"],
    "6.3": ["pengembangan profesional", "professional development", "pengembangan diri"],
    "6.4": ["gig economy", "freelance", "freelancer", "pekerja lepas"],
    "7.1": ["etika", "ethics", "responsible ai", "bertanggung jawab"],
    "7.2": ["human-centered", "berpusat pada manusia"],
    "7.3": ["privasi", "privacy", "ai safety", "keamanan ai", "fairness"],
    "7.4": ["ai & society", "dampak sosial", "masyarakat"],
    "8.1": ["peluang ai", "ai opportunity", "menemukan use case", "identifikasi use case"],
    "8.2": ["ide produk", "product ideation"],
    "8.3": ["startup", "entrepreneur", "kewirausahaan"],
    "8.4": ["implementasi ai", "adopsi ai", "ai adoption"],
    "9.1": ["kualitas data", "data quality", "persiapan data", "data preparation"],
    "9.2": ["prediksi", "predictive", "forecasting", "analitik prediktif"],
    "9.3": ["decision intelligence"],
    "9.4": ["eksperimen ai", "experimentation", "evaluasi model"],
}
GENERIC_TERMS = set("""berjudul judul memakai menggunakan session sesi ai artificial intelligence kegiatan acara event audience peserta orang tertarik ingin bikin
mengadakan membuat adakan untuk cocok undang undangan carikan tolong mohon kami saya bulan depan minggu tahun
target sasaran yang dengan praktik memanfaatkan manfaat menggunakan belajar tentang terkait mau kandidat kuota
daftar prioritas paling relevan baru sebuah suatu buat agar bisa dapat lebih hanya""".split())


def _find(pattern, text):
    m = re.search(pattern, text, re.I)
    return m.group(0) if m else None


def _field(value, source, evidence, chunk_ids=(), confidence=None, label=None, model_feature=False, note=""):
    return dict(value=value, label=label if label is not None else value, source=source, evidence=evidence,
                chunk_ids=list(chunk_ids), confidence=confidence, model_feature=model_feature, note=note)


# ---- Basis pengetahuan terstruktur (dibangun sekali dari korpus + tabel acara) -----------
def build_kb(chunks, taxonomy_children, taxonomy_events, events, domicile_cities, profile_cities):
    """Hubungkan dokumen dengan data: segmen -> contoh event -> format & topik."""
    tax = {c["code"]: c for c in taxonomy_children}
    ev_topic = {e["event"]: e for e in taxonomy_events}
    ev_rows = {r.event: dict(event=r.event, title=r.title, fmt=r.fmt, date=str(r.date.date()))
               for r in events.itertuples()}
    # Teks bagian "2. Kategori Audience" dari Audience Targeting Guideline.
    seg_chunks = [c for c in chunks if c["doc_type"] == "targeting" and c["section"].startswith("2.")]
    seg_text = " ".join(c["text"] for c in seg_chunks)
    names = ["Student", "Creator", "Developer / Technical", "Business Owner", "Professional"]
    pos = [seg_text.find(n, seg_text.find("Contoh Event")) for n in names]
    segments = {}
    for i, n in enumerate(names):
        end = pos[i + 1] if i + 1 < len(names) else len(seg_text)
        slice_ = seg_text[pos[i]:end]
        items = [s.strip() for s in re.split(r"[;.]", slice_) if len(s.strip()) >= 8 and len(s.split()) >= 2]
        matched = []
        for it in items:
            key = it.lower()
            for e in ev_rows.values():
                if key in e["title"].lower() and e["event"] not in [m["event"] for m in matched]:
                    matched.append(dict(event=e["event"], phrase=it))
        fmts = Counter(ev_rows[m["event"]]["fmt"] for m in matched)
        tops = Counter(ev_topic[m["event"]]["primary"] for m in matched)
        segments[n] = dict(examples=matched, formats=dict(fmts), topics=dict(tops),
                           chunk_ids=[c["chunk_id"] for c in seg_chunks if n.split(" /")[0] in c["text"]])
    vocab = set()
    for c in chunks:
        vocab.update(tokenize(c["text"]))
    cities = sorted(set(domicile_cities) | set(profile_cities))
    return dict(taxonomy=tax, event_topics=ev_topic, events=ev_rows, segments=segments,
                cities=cities, vocab=sorted(vocab))


# ---- Ekstraksi eksplisit -----------------------------------------------------------------
def parse_date(text, ref: date):
    t = text.lower()
    m = re.search(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))), "eksplisit", m.group(0)
    m = re.search(r"\b(\d{1,2})\s+([a-z]{3,9})\s+(20\d\d)\b", t)
    if m and m.group(2) in MONTHS:
        return date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1))), "eksplisit", m.group(0)
    m = re.search(r"\b([a-z]{3,9})\s+(20\d\d)\b", t)
    if m and m.group(1) in MONTHS:
        return date(int(m.group(2)), MONTHS[m.group(1)], 15), "asumsi", f"{m.group(0)} -> tanggal 15 (asumsi)"
    if "minggu depan" in t:
        return ref + timedelta(days=7), "asumsi", "'minggu depan' -> acuan + 7 hari"
    if "bulan depan" in t:
        return ref + timedelta(days=30), "asumsi", "'bulan depan' -> acuan + 30 hari"
    return ref + timedelta(days=60), "asumsi", "tanggal tidak disebut -> acuan + 60 hari"


def parse_quota(text):
    m = re.search(r"(?:kuota|slot|undang(?:an)?|top)\D{0,12}(\d{1,3})\b", text, re.I) or \
        re.search(r"\b(\d{1,3})\s*(?:orang|undangan|kandidat|calon|slot)\b", text, re.I)
    return (int(m.group(1)), m.group(0)) if m else (None, None)


def parse_title(text):
    m = re.search(r"[“\"']([^”\"']{6,90})[”\"']", text) or re.search(r"berjudul\s+(.{6,80}?)(?:[,.;]|$)", text, re.I)
    return m.group(1).strip() if m else None


def explicit_format(text):
    found = []
    for pat, fmt in FORMAT_EXPLICIT:
        m = re.search(r"\b(" + pat + r")\b", text, re.I)
        if m:
            found.append((fmt, m.group(0), "eksplisit", "label sama dengan data latih"))
    for pat, fmt, why in FORMAT_DOC_SYNONYMS:
        m = re.search(r"\b(" + pat + r")\b", text, re.I)
        if m:
            found.append((fmt, m.group(0), "pemetaan_dokumen", why))
    unsupported = _find(r"\b(" + FORMAT_UNSUPPORTED + r")\b", text)
    return found, unsupported


def topic_matches(text):
    t = text.lower()
    scores = {}
    for code, terms in TOPIC_LEXICON.items():
        hit = [w for w in terms if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", t)]
        if hit:
            scores[code] = (sum(len(w.split()) for w in hit), hit)
    return sorted(scores.items(), key=lambda kv: (-kv[1][0], kv[0]))


# ---- Pemetaan utama ------------------------------------------------------------------------
def map_target(description, retriever, kb, reference_date, embedder=None, topic_vectors=None,
               default_top_k=20, k_chunks=3):
    """Terjemahkan deskripsi menjadi karakteristik terstruktur + asal setiap nilai + rujukan."""
    text = " ".join(description.split())
    low = text.lower()
    tax = kb["taxonomy"]
    fields, assumptions, clarifications, unsupported, notes = {}, [], [], [], []
    retrieval = {}

    def retrieve(facet, query, value=None, key=None):
        rows = retriever.search(query, facet=facet, k=6)
        for r in rows:
            ok, why = support_check(retriever.by_id[r["chunk_id"]], facet, value, tax)
            r.update(supported=ok, support_reason=why, query=query)
        retrieval[key or facet] = dict(query=query, value=value, rows=rows, facet=facet)
        return [r["chunk_id"] for r in rows if r["supported"]][:k_chunks]

    # (a) Audience segment (eksplisit)
    segs = [s for s, pat in SEGMENTS.items() if re.search(r"\b(" + pat + r")\b", low)]
    if segs:
        ids = retrieve("audience", f"segmen audience {segs[0]}: definisi, karakteristik kebutuhan, dan contoh event relevan",
                       segs[0])
        fields["audience_segment"] = _field(segs, "eksplisit", f"kata pada input -> segmen {', '.join(segs)}", ids,
                                            "tinggi", ", ".join(segs),
                                            note="Profil target event, bukan atribut individu kandidat.")
    else:
        fields["audience_segment"] = _field(None, "tidak_diketahui", "segmen tidak disebut", label="-")

    # (b) Format
    title = parse_title(text)
    found, unsup_fmt = explicit_format(text)
    if title and len({f for f, *_ in found}) > 1:         # nama seri di dalam judul kalah dari format yang ditulis di luar judul
        outside = explicit_format(text.replace(title, " "))[0]
        found = outside or found
    fmts = list(dict.fromkeys(f for f, *_ in found))
    seg_info = kb["segments"].get(segs[0]) if segs else None
    if len(fmts) == 1:
        fmt, span, src, why = found[0]
        ids = retrieve("format", f"format kegiatan {FORMAT_LABELS[fmt]}: pengertian dan karakteristik program", fmt)
        fields["event_format"] = _field(fmt, src, f"'{span}' -> {fmt} ({why})", ids, "tinggi", FORMAT_LABELS[fmt], True)
        if not ids:
            notes.append(f"Tidak ada chunk yang menjelaskan format {fmt}; nilai tetap dari input eksplisit.")
    elif len(fmts) > 1:
        clar = retrieve("clarify_format", "pilihan jenis program dan format kegiatan: Digital Talks, AI Connect workshop, "
                                  "AI Clinic for Business, Panel Discussion", None)
        fields["event_format"] = _field(None, "tidak_diketahui", f"lebih dari satu format disebut: {fmts}", clar,
                                        label="ambigu", model_feature=True)
        clarifications.append(f"Format mana yang dipakai: {', '.join(FORMAT_LABELS[f] for f in fmts)}?")
    elif unsup_fmt:
        clar = retrieve("clarify_format", "pilihan jenis program dan format kegiatan: Digital Talks, AI Connect workshop, "
                                  "AI Clinic for Business, Panel Discussion", None)
        fields["event_format"] = _field(None, "tidak_diketahui",
                                        f"'{unsup_fmt}' tidak ada di label data latih maupun Program Types", clar,
                                        label="tidak didukung", model_feature=True)
        clarifications.append(f"Format '{unsup_fmt}' belum dikenal model. Pilih format terdekat: "
                              + ", ".join(FORMAT_LABELS.values()) + ".")
    elif seg_info and seg_info["formats"]:
        fmt, n = Counter(seg_info["formats"]).most_common(1)[0]
        share = n / sum(seg_info["formats"].values())
        if share >= .6:
            ids = retrieve("format", f"format kegiatan {FORMAT_LABELS[fmt]}: pengertian dan karakteristik program", fmt)
            ex = ", ".join(e["event"] for e in seg_info["examples"])
            fields["event_format"] = _field(fmt, "asumsi",
                                            f"Targeting Guideline: contoh event segmen {segs[0]} ({ex}) "
                                            f"{n}/{sum(seg_info['formats'].values())} berformat {fmt}",
                                            fields["audience_segment"]["chunk_ids"][:1] + ids, "sedang",
                                            FORMAT_LABELS[fmt], True)
            assumptions.append(f"Format diasumsikan {FORMAT_LABELS[fmt]} dari contoh event segmen {segs[0]}.")
            clarifications.append(f"Konfirmasi format: apakah {FORMAT_LABELS[fmt]} sesuai?")
        else:
            clar = retrieve("clarify_format", "pilihan jenis program dan format kegiatan: Digital Talks, AI Connect workshop, "
                                  "AI Clinic for Business, Panel Discussion", None)
            fields["event_format"] = _field(None, "tidak_diketahui",
                                            f"contoh event segmen {segs[0]} berformat campuran {seg_info['formats']}",
                                            clar, label="-", model_feature=True)
            clarifications.append("Format belum dapat disimpulkan. Pilih: " + ", ".join(FORMAT_LABELS.values()) + ".")
    else:
        clar = retrieve("clarify_format", "pilihan jenis program dan format kegiatan: Digital Talks, AI Connect workshop, "
                                  "AI Clinic for Business, Panel Discussion", None)
        fields["event_format"] = _field(None, "tidak_diketahui", "format tidak disebut", clar, label="-",
                                        model_feature=True)
        clarifications.append("Format belum disebut. Pilih: " + ", ".join(FORMAT_LABELS.values()) + ".")

    # (c) Topik taksonomi
    tm = topic_matches(text)
    topic, topic_src, topic_ev, topic_conf, secondary = None, "tidak_diketahui", "topik tidak dapat dipetakan", None, []
    if tm:
        topic = tm[0][0]
        secondary = [c for c, _ in tm[1:3]]
        topic_src, topic_conf = "pemetaan_dokumen", "tinggi"
        topic_ev = f"kata {tm[0][1][1]} -> Taxonomy {topic} {tax[topic]['name']}"
    elif seg_info and seg_info["topics"]:
        code, n = Counter(seg_info["topics"]).most_common(1)[0]
        share = n / sum(seg_info["topics"].values())
        if share >= .5 and list(seg_info["topics"].values()).count(n) == 1:
            topic, topic_src, topic_conf = code, "asumsi", "sedang"
            topic_ev = (f"Targeting Guideline: contoh event segmen {segs[0]} -> Taxonomy primary topic "
                        f"{dict(seg_info['topics'])}")
            assumptions.append(f"Topik diasumsikan {code} {tax[code]['name']} dari contoh event segmen {segs[0]}.")
    if topic is None and embedder is not None and topic_vectors is not None:
        q = embedder.queries([text])[0]
        sims = topic_vectors @ q
        order = np.argsort(-sims)
        z = (sims[order[0]] - sims.mean()) / (sims.std() + 1e-9)
        margin = sims[order[0]] - sims[order[1]]
        codes = list(tax)
        if z >= 3.5 and margin >= .02:
            topic, topic_src, topic_conf = codes[order[0]], "pemetaan_dokumen", "sedang"
            topic_ev = f"kemiripan embedding ke taksonomi (z={z:.2f}, selisih={margin:.3f})"
        else:
            topic_ev += f" (embedding tidak meyakinkan: z={z:.2f}, selisih={margin:.3f})"
    if topic:
        ids = retrieve("topic", f"topik {topic} {tax[topic]['name']}: {tax[topic]['scope']}", topic)
        fields["topic"] = _field(topic, topic_src, topic_ev, ids, topic_conf, f"{topic} {tax[topic]['name']}",
                                 note=f"Parent: {tax[topic]['parent']}. Sekunder: {secondary or '-'}")
    else:
        clar = retrieve("clarify_topic", "struktur taxonomy topik AI: parent topic dan child topic", None)
        fields["topic"] = _field(None, "tidak_diketahui", topic_ev, clar, label="-")
        clarifications.append("Topik utama belum jelas. Sebutkan tema acara (mis. AI coding, konten kreator, "
                              "AI untuk bisnis, etika AI).")

    # (d) Judul
    if title:
        fields["event_title"] = _field(title, "eksplisit", "judul dalam tanda kutip", (), "tinggi", title, True)
    elif topic:
        fields["event_title"] = _field(tax[topic]["name"], topic_src if topic_src != "pemetaan_dokumen" else "pemetaan_dokumen",
                                       f"nama child topic {topic} sebagai judul kerja", fields["topic"]["chunk_ids"],
                                       topic_conf, tax[topic]["name"], True,
                                       note="Judul kerja memengaruhi fitur title_similarity_max.")
    else:
        fields["event_title"] = _field("AI Connect Event", "asumsi", "judul netral; kemiripan judul ≈ 0", (), "rendah",
                                       "AI Connect Event", True)
        assumptions.append("Judul tidak diketahui; dipakai judul netral sehingga fitur kemiripan judul tidak berkontribusi.")

    # (e) Tanggal dan kuota
    d, dsrc, dev = parse_date(text, reference_date)
    fields["event_date"] = _field(d.isoformat(), dsrc, dev, (), "tinggi" if dsrc == "eksplisit" else "rendah",
                                  d.isoformat(), True)
    if dsrc != "eksplisit":
        assumptions.append(f"Tanggal acara: {dev}.")
    q, qspan = parse_quota(text)
    fields["top_k"] = _field(q or default_top_k, "eksplisit" if q else "asumsi",
                             f"'{qspan}'" if q else f"kuota bawaan M1 = {default_top_k}", (), None, str(q or default_top_k))

    # (f) Lokasi dan mode
    city = next((c for c in kb["cities"] if re.search(r"\b" + re.escape(c) + r"\b", text, re.I)), None)
    if city:
        ids = retrieve("location", "apakah lokasi kota peserta boleh dipakai sebagai fitur audience fit", None)
        fields["location"] = _field(city, "eksplisit", f"kota '{city}' pada input", ids, "tinggi", city,
                                    note="Bukan fitur model M1; diterapkan sebagai kebijakan cakupan domisili.")
    else:
        fields["location"] = _field(None, "tidak_diketahui", "lokasi tidak disebut", label="-")
    mode = next(((m, _find(p, low)) for p, m in DELIVERY if _find(p, low)), None)
    fields["delivery_mode"] = _field(mode[0] if mode else None, "eksplisit" if mode else "tidak_diketahui",
                                     f"'{mode[1]}'" if mode else "tidak disebut", label=mode[0] if mode else "-")

    # (g) Atribut yang tidak tercatat
    for pat, what in UNSUPPORTED:
        m = re.search(r"\b(" + pat + r")\b", low)
        if m:
            unsupported.append(dict(attribute=what, span=m.group(0)))
    limit_ids = []
    for i, u in enumerate(unsupported):
        limit_ids += retrieve("limitation", LIMIT_QUERIES[u["attribute"]], u["attribute"], key=f"limitation:{i + 1}")
    fields["unsupported_constraints"] = _field([u["attribute"] for u in unsupported] or None,
                                               "eksplisit" if unsupported else "tidak_diketahui",
                                               "; ".join(f"'{u['span']}'" for u in unsupported) or "-",
                                               (), label=", ".join(u["attribute"] for u in unsupported) or "-")
    fields["unsupported_constraints"]["chunk_ids"] = list(dict.fromkeys(limit_ids))

    # (h) Istilah yang tidak punya rujukan di korpus
    vocab = set(kb["vocab"])
    known = {w for pats in TOPIC_LEXICON.values() for p in pats for w in p.split()}
    named = text.replace(title, " ") if title else text        # judul adalah nama acara, bukan istilah yang perlu rujukan
    content = [w for w in tokenize(named) if len(w) > 3 and not w.isdigit() and w not in GENERIC_TERMS
               and w not in MONTHS and not re.fullmatch(r"20\d\d", w)]
    city_tokens = {w.lower() for c in kb["cities"] for w in c.split()}
    attr_tokens = {w for u in unsupported for w in tokenize(u["span"])} | {"berprofesi", "profesinya"}
    unknown_terms = [w for w in content if w not in vocab and w not in known and w not in city_tokens
                     and w not in attr_tokens]
    if unknown_terms:
        retrieve("unknown_terms", text, unknown_terms)
        notes.append("Istilah tanpa rujukan di korpus: " + ", ".join(unknown_terms))

    # (i) Status dan input model
    fmt_ok = fields["event_format"]["value"] is not None
    if not fmt_ok:
        status = "needs_clarification"
    elif assumptions:
        status = "ready_with_assumptions"
    else:
        status = "ready"
    model_input = dict(event_id="M2-NEW", event_date=fields["event_date"]["value"],
                       event_format=fields["event_format"]["value"], title=fields["event_title"]["value"],
                       top_k=int(fields["top_k"]["value"]))
    return dict(input=description, reference_date=reference_date.isoformat(), fields=fields, model_input=model_input,
                status=status, assumptions=assumptions, clarifications=clarifications, unsupported=unsupported,
                unknown_terms=unknown_terms, notes=notes, retrieval=retrieval)
