"""Kontrak masukan dan keluaran (Panduan M2 4.1). Dipakai pemetaan, notebook, dan API."""

# ---- 4.1.1 Kontrak input: karakteristik event yang diterima pipeline ------------------------------------------
CONTRACT = [
    dict(field="event_format", type="kategori", values="workshop | webinar | clinic | panel | learning",
         model_use="YA: target_format (one-hot), same_format_count, same_format_ratio",
         missing="Disimpulkan dari dokumen sebagai asumsi; bila tidak bisa, minta klarifikasi dan tampilkan "
                 "ranking operasional (Frekuensi) yang tidak memakai format."),
    dict(field="event_title", type="teks", values="bebas; judul baru diperbolehkan",
         model_use="YA: title_similarity_max (Jaccard kata judul)",
         missing="Nama child topic taksonomi; bila topik tidak diketahui dipakai judul netral "
                 "'AI Connect Event' sehingga kemiripan judul ≈ 0."),
    dict(field="event_date", type="tanggal ISO", values="> akhir periode latih (2026-03-07) + 40 hari",
         model_use="YA: batas H-40 menentukan riwayat yang terlihat, recency, aktivitas 90 hari",
         missing="Tanggal acuan + 60 hari (asumsi, dicatat)."),
    dict(field="top_k", type="bilangan bulat", values="≥ 1 (bawaan 20 = kuota utama M1)",
         model_use="TIDAK (hanya jumlah kandidat yang ditampilkan)", missing="20"),
    dict(field="topic", type="kode taksonomi child", values="35 child topic (1.1 … 9.4)",
         model_use="TIDAK langsung; membentuk judul dan bukti kedekatan topik riwayat",
         missing="tidak_diketahui; tidak ada bukti topik pada penjelasan."),
    dict(field="audience_segment", type="kategori (multi)",
         values="Student | Creator | Developer / Technical | Business Owner | Professional",
         model_use="TIDAK; konteks target, dasar inferensi format/topik", missing="tidak_diketahui"),
    dict(field="location", type="kota", values="nama kota",
         model_use="TIDAK (M1 mengeluarkan lokasi dari fitur); kebijakan cakupan flag/filter domisili",
         missing="tanpa batasan lokasi"),
    dict(field="delivery_mode", type="kategori", values="online | offline", model_use="TIDAK", missing="tidak_diketahui"),
    dict(field="unsupported_constraints", type="daftar", values="profesi, jabatan, keahlian, kehadiran, usia, …",
         model_use="TIDAK; tidak tercatat di data", missing="-"),
]

FORMAT_LABELS = {"workshop": "Workshop", "webinar": "Webinar / Digital Talks", "clinic": "AI Clinic / Business Consultation",
                 "panel": "Panel Discussion / Talkshow", "learning": "Learning Session"}

# ---- Status hasil pemetaan --------------------------------------------------------------
STATUSES = [
    dict(status="ready", meaning="Semua nilai kritis model (format, tanggal, judul) tersedia tanpa asumsi.",
         system_response="Ranking model terlatih (XGBoost M1) + penjelasan."),
    dict(status="ready_with_assumptions", meaning="Nilai kritis tersedia, sebagian dari asumsi berbasis dokumen.",
         system_response="Ranking model terlatih + daftar asumsi + pertanyaan konfirmasi."),
    dict(status="needs_clarification", meaning="Format belum dapat ditentukan (tidak disebut, ambigu, atau tidak didukung).",
         system_response="Pertanyaan klarifikasi + ranking SEMENTARA aturan Frekuensi M1 (tidak membaca format/judul)."),
]

# ---- 4.1.2 Keluaran untuk penyelenggara -------------------------------------------------
OUTPUT_SPEC = [
    dict(part="target", content="Ringkasan target: nilai, asal (eksplisit/pemetaan_dokumen/asumsi/tidak_diketahui), "
                                "bukti, chunk rujukan; asumsi; klarifikasi; atribut tak tercatat"),
    dict(part="retrieval", content="Per facet: kueri, chunk (dokumen, bagian, halaman), skor, lolos/tidak uji dukungan"),
    dict(part="model_input", content="Karakteristik terstruktur yang benar-benar masuk ke rank_audience M1"),
    dict(part="scoring", content="Batas H-40, jumlah kandidat, metode utama, kebijakan lokasi, irisan dengan aturan operasional"),
    dict(part="ranking", content="ID sintetis, peringkat, skor, persentil, peringkat operasional, faktor TreeSHAP, riwayat"),
    dict(part="explanation", content="Ringkasan, alasan per kandidat, rujukan yang dipakai, keterbatasan, pertanyaan klarifikasi"),
    dict(part="guardrail", content="Temuan validasi generation (urutan, rujukan, klaim profesi, angka)"),
    dict(part="provenance", content="Versi index, model embedding, identitas & SHA paket model, tanggal acuan"),
]
