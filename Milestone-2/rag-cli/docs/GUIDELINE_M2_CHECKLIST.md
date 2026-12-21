# Checklist Kepatuhan Guideline Milestone 2 (BAB 2–6)

Audit menyeluruh terhadap [Guideline Milestone 2 - AI Engineering.md](Guideline%20Milestone%202%20-%20AI%20Engineering.md) untuk Kelompok 3 — **AI-Powered Audience Fit (Telkom AI Connect)**.

| Bab / Poin Guideline | Kewajiban | Status | Bukti Implementasi |
| --- | --- | :---: | --- |
| **2.2 Alur & Peran Komponen** | Deskripsi target → Retrieval → Pemetaan → Scoring M1 → Generation | ✅ | `src/m2_ingest.py`, `src/m2_retrieve.py`, `src/m2_pipeline.py`, `src/m2_chat.py` |
| **3.1 Dataset Registrasi** | Pakai kontrak fitur, batas waktu `H-7`, & identitas sintetis M1 | ✅ | `data/processed/m1_model_metadata.json`, `MAX ABS DIFF = 0.0` (1.441/1.441) |
| **3.2 Korpus 10 PDF** | Audit 2 versi Company Profile, 3 ToR, Taxonomy, Program Types, Targeting, FAQ | ✅ | 10 PDF → 346 chunk bersih; `DOC_09` kanonik vs `DOC_03` VLM + 4 konflik metrik |
| **3.3 Artefak Digunakan Kembali** | Reuse `tpp_catboost_pipeline.pkl`, preprocessing, fitur, populasi kandidat | ✅ | `M1ScoringCore` di `src/m2_pipeline.py` (diff = `0.0`) |
| **3.4 Ketentuan Sumber & Privasi** | API key di `.env`, data sintetis, PII dibersihkan | ✅ | `.env` di-gitignore, `.gitleaks.toml`, `0` residu PII di 346 chunk (`pii_audit.json`) |
| **4.1 Kontrak Input & Output** | Pisahkan masukan eksplisit vs tafsir dokumen; tampilkan skor, urutan, alasan, keterbatasan | ✅ | `explicit_from_user` vs `inferred_from_docs` + `m1_model_metadata.json` |
| **4.2 Ekstraksi, Chunking, Metadata, Index** | Metadata doc_name/page/section/chunk_id, dokumentasi model embedding & aturan chunking | ✅ | `corpus_manifest.json` + `artifacts/corpus_index/index_meta.json` (`e5_onnx_int8`, `dim=384`) |
| **4.3 Pemetaan & Scoring Deterministik** | Simpan hasil antara (`ART_MID`), konsistensi M1, klarifikasi bila atribut kritis kosong | ✅ | `ART_MID` tersimpan & diuji `diff == 0.0`; hard gate tahan M1 saat `clarify`/`insufficient_evidence` |
| **4.4 Generation & Kondisi Tidak Pasti** | Sitasi dokumen+halaman, tidak simpulkan profesi, pertahankan urutan M1 | ✅ | Few-Shot + CoT, negation-aware validator, sitasi `(doc_id, page_number)`, `conflict_note` |
| **4.5 Evaluasi Kualitatif & Konsistensi** | Min. 4 skenario (Workshop Bandung, UMKM, Ambigu, Bukti tidak tersedia) + catatan temuan & perbaikan | ✅ | `docs/Laporan_Evaluasi_Kualitatif_M2.md` + `artifacts/runs/v1_baseline/` + `v2_clean_eval.json` |
| **4.6 Batas Implementasi & Reproduksibilitas** | Notebook/CLI, `.env.example`, `requirements/`, cara run tanpa secret | ✅ | `README.md`, `.env.example`, `requirements/`, `pyproject.toml`, 24+ pytest |
| **5.1 Notebook / Script Pipeline RAG** | IPYNB/PY lengkap end-to-end | ✅ | `notebooks/PDF-Parsing.ipynb`, `notebooks/RAG_Pipeline_M2.ipynb`, `src/m2_chat.py` |
| **5.2 Demo Prototype** | Video rekaman / prototype interaktif (happy path + insufficient evidence + sintetis) | ⏳ | Siap direkam dari `src/m2_chat.py` / `RAG_Pipeline_M2.ipynb` |
| **5.3 Laporan Evaluasi Kualitatif** | PDF/DOCX laporan skenario, temuan, before–after, keterbatasan | 🟡 | Draft lengkap di `docs/Laporan_Evaluasi_Kualitatif_M2.md` (tinggal ekspor PDF/DOCX setelah Run v2) |
| **5.4 Deck Dokumentasi (5.4.1–5.4.10)** | Lanjutan Deck M1 + M2 dalam 1 PDF (`AI_M2_Kelompok3_Deck.pdf`), deadline 25 Des 23.59 WIB | ⬜ | Belum diekspor (sisa tugas presentasi akhir) |
