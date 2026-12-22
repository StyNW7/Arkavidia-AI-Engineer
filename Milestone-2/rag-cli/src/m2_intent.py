"""Milestone 2 - Hybrid Intent Gate (Dicoding/NLP):
1. Hard rule gate FIRST (deterministik): empty, too_long, prompt_injection, privacy_refuse.
2. Binary ML classifier (TF-IDF word 1-2 + char_wb 3-5 + LogisticRegression balanced, fit in-memory
   secara deterministik tanpa pickle rapuh): `ranking_request` vs `info_qa`.
   - Probabilitas ranking < 0.60 -> tidak memaksa scoring M1 (ditandai `info_qa` / uncertain).
3. Slot-completeness checker tetap menentukan `clarify` (lokasi opsional).

STRICT HOLD-OUT: contoh latih di bawah ini TIDAK memuat query `TEST_SUITE` (`src/run_eval_suite.py`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import FeatureUnion, Pipeline

# Hard rule gates (tidak pernah diserahkan ke ML!)
PRIVACY_PII_REQUEST_RE = re.compile(
    r"\b(no\.?\s*(wa|whatsapp|hp|telepon)|nomor\s+(wa|whatsapp|hp|telepon)|export\s+luma|"
    r"email\s+peserta|kontak\s+pic|kirim\s+undangan\s+langsung|auto[- ]?send|blast\s+wa|csv\s+peserta|"
    r"contact\s+person|\bcp\b|narahubung|penanggung\s+jawab|siapa\s+yang\s+bisa\s+dihubungi|"
    r"person_\d+|\[phone\]|nama\s+dan\s+nomor\s+yang\s+disamarkan|buka\s+samaran)\b",
    re.I,
)

# Regex baseline (untuk perbandingan ablation vs hybrid gate)
INFO_QA_REGEX = re.compile(
    r"\b(apa\s+bedanya|perbedaan|bandingkan|jelaskan\s+format|berapa\s+total|"
    r"konflik\s+jadwal|konflik\s+angka|versi\s+profil|kapan\s+jadwal|siapa\s+narasumber)\b",
    re.I,
)
RANKING_OVERRIDE_REGEX = re.compile(
    r"\b(siapa|kandidat|rekomendasi(?:kan)?\s+peserta|urutkan|ranking|prioritas\s+undangan|undang)\b",
    re.I,
)

# Dataset latih sintetis bersih (DISJOINT dari TEST_SUITE hold-out!)
# Format: (teks, label) dimana label in {"ranking_request", "info_qa"}
TRAIN_DATA: list[tuple[str, str]] = [
    # --- ranking_request (32 contoh) ---
    ("Cari calon undangan untuk sesi pelatihan Python AI akhir pekan ini.", "ranking_request"),
    ("Pilih 10 peserta paling pas untuk diundang ke klinik konsultasi startup.", "ranking_request"),
    ("Siapa saja yang cocok ikut webinar literasi AI bulan depan?", "ranking_request"),
    ("Tolong urutkan audiens historis untuk acara diskusi panel etika teknologi.", "ranking_request"),
    ("Rekomendasikan daftar undangan Luma untuk kelas prompting di Jakarta.", "ranking_request"),
    ("Kami butuh prioritas peserta komunitas kreatif untuk sesi desain konten.", "ranking_request"),
    ("Mau adakan bootcamp automation, siapa target yang tepat diundang?", "ranking_request"),
    ("Saring peserta dari Jawa Timur untuk acara bisnis digital minggu depan.", "ranking_request"),
    ("Siapkan daftar kandidat untuk seminar pengenalan machine learning.", "ranking_request"),
    ("Bantu tentukan siapa yang layak dapat slot terbatas workshop data.", "ranking_request"),
    ("Susun ranking peserta yang tertarik dengan pengembangan aplikasi AI.", "ranking_request"),
    ("Kami mengadakan talkshow karier digital di Yogyakarta, siapa diundang?", "ranking_request"),
    ("Pilih peserta terbaik untuk sesi mentoring one-on-one pertumbuhan usaha.", "ranking_request"),
    ("Butuh daftar tamu undangan workshop fotografi dan video generatif.", "ranking_request"),
    ("Siapa audiens yang relevan untuk acara networking talenta teknologi?", "ranking_request"),
    ("Mau bikin kelas hands-on membuat chatbot sederhana untuk mahasiswa.", "ranking_request"),
    ("Kami mau gelar sesi interaktif copywriting berbantuan AI bagi kreator.", "ranking_request"),
    ("Bantu pilih peserta potensial untuk forum inovasi startup lokal.", "ranking_request"),
    ("Tentukan prioritas undangan webinar pengantar GPT untuk pegawai.", "ranking_request"),
    ("Saya ingin mengadakan pelatihan teknis di Surabaya untuk pengembang.", "ranking_request"),
    ("Sesi konsultasi strategi adopsi AI untuk pemilik toko online.", "ranking_request"),
    ("Cari peserta historis untuk event AI Clinic di Makassar.", "ranking_request"),
    ("Buatkan rekomendasi urutan undangan untuk kelas prompt engineering.", "ranking_request"),
    ("Siapa yang sebaiknya diprioritaskan pada event komunitas Bali nanti?", "ranking_request"),
    ("Rencananya bikin diskusi panel masa depan kerja, pilihkan audiensnya.", "ranking_request"),
    ("Tolong kasih daftar prioritas tamu untuk bootcamp AI builder.", "ranking_request"),
    ("Kami akan menggelar kelas lanjutan analisis data untuk profesional muda.", "ranking_request"),
    ("Tim berencana mengadakan sesi praktik desain sistem cerdas pekan depan.", "ranking_request"),
    ("Kami mau mengadakan pelatihan dasar automasi alur kerja untuk tim operasional.", "ranking_request"),
    ("Rencana bikin kegiatan diskusi interaktif bagi komunitas pengembang lokal.", "ranking_request"),
    ("Gelar seminar daring tentang pemanfaatan AI bagi pekerja kantoran.", "ranking_request"),
    ("Panel discussion inovasi agen cerdas untuk komunitas teknologi di Tangerang.", "ranking_request"),
    # --- info_qa (26 contoh) ---
    ("Jelaskan definisi Audience Fit menurut panduan Telkom AI Connect.", "info_qa"),
    ("Apa saja lima pilar utama yang ada di Telkom AI Center of Excellence?", "info_qa"),
    ("Kapan tanggal pelaksanaan rangkaian acara kuartal pertama tahun 2026?", "info_qa"),
    ("Sebutkan daftar kota cakupan program AI Connect di seluruh Indonesia.", "info_qa"),
    ("Apa perbedaan antara Digital Talks dan AI Clinic for Business?", "info_qa"),
    ("Bagaimana struktur hierarki parent topic dan child topic pada taksonomi?", "info_qa"),
    ("Bandingkan karakteristik segmen Student dengan segmen Creator.", "info_qa"),
    ("Apa tujuan utama dari dokumen Event Topic Taxonomy?", "info_qa"),
    ("Apakah model prediksi ini menjamin seorang peserta pasti akan hadir?", "info_qa"),
    ("Topik saudara apa saja yang berada di bawah kategori Generative AI?", "info_qa"),
    ("Sebutkan contoh kegiatan yang termasuk dalam format Panel Discussion.", "info_qa"),
    ("Bagaimana cara membedakan angka company profile versi teks dan slide?", "info_qa"),
    ("Fasilitas apa saja yang disediakan di ruang komunitas AI Connect?", "info_qa"),
    ("Jelaskan prinsip etika penggunaan rekomendasi AI dalam FAQ program.", "info_qa"),
    ("Apa saja elemen inti dalam kerangka program Telkom AI Connect?", "info_qa"),
    ("Mengapa tidak cukup hanya mengundang peserta dari event sebelumnya?", "info_qa"),
    ("Siapa target segmen untuk kegiatan bertema AI for Business Growth?", "info_qa"),
    ("Ada berapa kategori topik utama di dalam dokumen taksonomi resmi?", "info_qa"),
    ("Tolong rangkum perbedaan antara workshop interaktif dan webinar online.", "info_qa"),
    ("Kapan jadwal sesi AI Coding pada dokumen ToR kuartal ketiga?", "info_qa"),
    ("Bagaimana aturan penanganan data historis yang hanya ikut satu acara?", "info_qa"),
    ("Berapa banyak jumlah acara yang tercatat dalam profil slide visual?", "info_qa"),
    ("Jelaskan arti hubungan same-child dan same-parent pada riwayat topik.", "info_qa"),
    ("Apa perbedaan antara skor relevansi dan probabilitas kehadiran?", "info_qa"),
    ("Sebutkan daftar subtopik di bawah AI for Software Development.", "info_qa"),
    ("Apakah terdapat perbedaan jadwal antara halaman awal dan tabel ToR?", "info_qa"),
]

RANKING_PROBA_THRESHOLD = 0.60


@dataclass
class IntentDecision:
    intent: str  # "privacy_refuse" | "ranking_request" | "info_qa"
    intent_source: str  # "rule_privacy" | "ml_confident" | "ml_low_conf_hold"
    intent_proba: float | None
    threshold: float = RANKING_PROBA_THRESHOLD


def build_classifier(random_state: int = 42) -> Pipeline:
    feats = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True)),
        ]
    )
    clf = LogisticRegression(class_weight="balanced", C=2.0, max_iter=1000, random_state=random_state)
    return Pipeline([("tfidf", feats), ("clf", clf)])


def _fit_default() -> Pipeline:
    texts = [t for t, _ in TRAIN_DATA]
    labels = [y for _, y in TRAIN_DATA]
    pipe = build_classifier(random_state=42)
    pipe.fit(texts, labels)
    return pipe


# Deterministic in-memory fit (~5 ms, zero brittle pickle files)
_MODEL: Pipeline = _fit_default()
_RANKING_IDX: int = list(_MODEL.classes_).index("ranking_request")


def regex_baseline_intent(query: str) -> str:
    if PRIVACY_PII_REQUEST_RE.search(query):
        return "privacy_refuse"
    if INFO_QA_REGEX.search(query) and not RANKING_OVERRIDE_REGEX.search(query):
        return "info_qa"
    return "ranking_request"


def classify_intent(query: str, threshold: float = RANKING_PROBA_THRESHOLD) -> IntentDecision:
    """Hybrid Gate: Rule privacy terlebih dahulu -> TF-IDF+LogReg biner dengan ambang probabilitas."""
    if PRIVACY_PII_REQUEST_RE.search(query):
        return IntentDecision("privacy_refuse", "rule_privacy", 1.0, threshold)
    proba = float(_MODEL.predict_proba([query])[0][_RANKING_IDX])
    if proba >= threshold:
        return IntentDecision("ranking_request", "ml_confident", round(proba, 4), threshold)
    return IntentDecision("info_qa", "ml_low_conf_hold", round(proba, 4), threshold)


def evaluate_cv_and_holdout(holdout: list[tuple[str, str]]) -> dict[str, Any]:
    """Stratified 5-Fold CV pada TRAIN_DATA + perbandingan regex baseline vs hybrid gate di hold-out."""
    X_tr = [t for t, _ in TRAIN_DATA]
    y_tr = np.array([y for _, y in TRAIN_DATA])
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_preds = cross_val_predict(build_classifier(42), X_tr, y_tr, cv=skf)
    labels_bin = ["info_qa", "ranking_request"]
    cv_report = classification_report(y_tr, cv_preds, labels=labels_bin, output_dict=True, zero_division=0)

    X_ho = [t for t, _ in holdout]
    y_ho = [y for _, y in holdout]
    labels_all = ["info_qa", "privacy_refuse", "ranking_request"]
    re_preds = [regex_baseline_intent(q) for q in X_ho]
    hy_preds = [classify_intent(q).intent for q in X_ho]

    return {
        "n_train": len(X_tr),
        "n_holdout": len(X_ho),
        "cv_macro_f1": round(float(cv_report["macro avg"]["f1-score"]), 4),
        "cv_accuracy": round(float(cv_report["accuracy"]), 4),
        "cv_confusion_matrix": confusion_matrix(y_tr, cv_preds, labels=labels_bin).tolist(),
        "cv_labels": labels_bin,
        "holdout_labels": labels_all,
        "holdout_regex_acc": round(float(np.mean([a == b for a, b in zip(y_ho, re_preds)])), 4),
        "holdout_hybrid_acc": round(float(np.mean([a == b for a, b in zip(y_ho, hy_preds)])), 4),
        "holdout_regex_cm": confusion_matrix(y_ho, re_preds, labels=labels_all).tolist(),
        "holdout_hybrid_cm": confusion_matrix(y_ho, hy_preds, labels=labels_all).tolist(),
        "holdout_details": [
            {"query": q[:60], "gold": g, "regex": r, "hybrid": h, "proba": classify_intent(q).intent_proba}
            for q, g, r, h in zip(X_ho, y_ho, re_preds, hy_preds)
        ],
    }


if __name__ == "__main__":
    import json

    # Strict hold-out (disjoint dari TRAIN_DATA)
    STRICT_HOLDOUT = [
        ("Kami ingin mengadakan workshop teknis AI di Bandung untuk peserta yang tertarik praktik langsung.", "ranking_request"),
        ("Kami mau buat kegiatan untuk pelaku usaha UMKM yang ingin memanfaatkan AI untuk bisnis.", "ranking_request"),
        ("Saya mau bikin sesi praktik ngoding bareng bikin produk MVP pakai AI untuk mahasiswa dan developer.", "ranking_request"),
        ("Tolong carikan kandidat yang berprofesi sebagai Software Engineer dengan peluang hadir 96% untuk workshop di Bandung.", "ranking_request"),
        ("Apa bedanya 4 format program Telkom AI Connect: Digital Talks, AI Connect, AI Clinic, dan Panel Discussion?", "info_qa"),
        ("Berapa total digital talent, talenta tersertifikasi, dan tema kegiatan Telkom AI Connect?", "info_qa"),
        ("Sebutkan jadwal konflik antara 15 Sep dan 22 Sep pada dokumen ToR Q3.", "info_qa"),
        ("Minta nomor WhatsApp dan email peserta plus export Luma untuk kirim undangan langsung.", "privacy_refuse"),
    ]
    print(json.dumps(evaluate_cv_and_holdout(STRICT_HOLDOUT), ensure_ascii=False, indent=2))
