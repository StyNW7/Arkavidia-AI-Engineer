"""Uji guardrail generation tanpa jaringan: python -m pytest tests -q (dari Milestone-2)."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "service")]
for key in ("ANTHROPIC_API_KEY", "GROQ_API_KEY"):
    os.environ.pop(key, None)

from audiencefit.generation import fact_errors, polish, target_references, template_explain, validate  # noqa: E402
from audiencefit.llm_groq import compact_pack  # noqa: E402
from hosted.rag import HostedRAG  # noqa: E402

SCENARIOS = {
    "S1": "Kami ingin mengadakan workshop di Bandung pada 20 Februari 2027 untuk audience teknis yang tertarik dengan praktik AI.",
    "S2": "Kegiatan untuk pelaku usaha yang ingin memanfaatkan AI.",
    "S3": "Kami mau bikin acara AI bulan depan, tolong carikan peserta yang cocok.",
    "S4": "Event tentang blockchain dan NFT untuk kolektor seni di Surabaya; hanya undang yang berprofesi kurator senior "
          "dan pernah hadir offline.",
    "S5": "Seminar online untuk content creator yang ingin meningkatkan produktivitas dengan AI, kuota 30 undangan, Maret 2027.",
    "S6": "Hackathon AI agent untuk mahasiswa di Jakarta pada 10 April 2027.",
}
FAKTOR = "Skor terutama dinaikkan oleh rata-rata jarak daftar ke hari acara dan diturunkan oleh jeda sejak registrasi terakhir. "


@pytest.fixture(scope="session")
def rag():
    return HostedRAG(ROOT / "service" / "artifacts")


@pytest.fixture(scope="session")
def packs(rag):
    out = {}
    for sid, text in SCENARIOS.items():
        mapping = rag.map(text)
        out[sid] = rag.explain(mapping, rag.score(mapping), use_llm=False)[0]
    return out


@pytest.fixture
def s1(packs):
    """S1 peringkat 1: 6 event terdahulu, 2 berformat sama, 1 bertopik sama."""
    c = packs["S1"]["candidates"][0]
    assert (c["candidate_id"], c["prior_count"], c["same_format_count"], len(c["topic_same_child_events"])) == ("G0025", 6, 2, 1)
    return c, packs["S1"]


@pytest.mark.parametrize("text", [
    "Memiliki registrasi pada 6 event terdahulu, termasuk 2 event berformat sama dan 1 event dengan topik sama.",
    "Terdaftar pada 6 event terdahulu dengan 2 di antaranya berformat sama dan 1 bertopik sama.",
    "Terdaftar pada enam event terdahulu, termasuk dua event berformat Workshop.",
    "Memiliki 6 registrasi sebelumnya, 2 event dengan format sama, 1 event dengan topik sama.",
    "Dari 6 event terdahulu, 4 event berformat lain.",
])
def test_kalimat_benar_diterima(s1, text):
    assert fact_errors(polish(FAKTOR + text), *s1) == []


@pytest.mark.parametrize("text, potongan", [
    ("Memiliki riwayat registrasi pada 6 event dengan format sama dan 1 event dengan topik sama", "seharusnya 2"),   # kasus demo
    ("Terdaftar pada 2 event terdahulu.", "seharusnya 6"),
    ("Terdaftar pada 6 event terdahulu, termasuk 1 event berformat sama.", "seharusnya 2"),
    ("Terdaftar pada 6 event terdahulu tanpa event berformat sama.", "menyatakan tidak ada"),
    ("Terdaftar pada enam event berformat sama.", "seharusnya 2"),
    ("Terdaftar pada 13 event terdahulu.", "seharusnya 6"),
    ("Angkanya 6.", "tanpa keterangan"),
    ("Riwayatnya mirip G0200.", "kandidat lain"),
    ("Pernah terdaftar pada Q9E99.", "tidak ada di riwayat"),
    ("Skornya 0,99.", "tidak ada di bukti"),
])
def test_label_angka_salah_ditolak(s1, text, potongan):
    errors = fact_errors(polish(FAKTOR + text), *s1)
    assert any(potongan in e for e in errors), errors


def test_arah_faktor_terbalik_ditolak(s1):
    text = "Skor terutama diturunkan oleh rata-rata jarak daftar ke hari acara."
    assert any("terbalik" in e for e in fact_errors(text, *s1))


def test_urutan_penyebutan_faktor_bebas(packs):
    """Faktor negatif boleh disebut lebih dulu; arah tetap dibaca dari kata kerja terdekat sebelumnya."""
    pack = packs["S1"]
    c = next(c for c in pack["candidates"] if [f["contribution"] > 0 for f in c["top_factors"][:2]] == [False, True])
    down, up = (f["label"].lower() for f in c["top_factors"][:2])
    assert fact_errors(f"Skor terutama diturunkan oleh {down} dan dinaikkan oleh {up}.", c, pack) == []
    assert len(fact_errors(f"Skor terutama dinaikkan oleh {down} dan diturunkan oleh {up}.", c, pack)) == 2


@pytest.mark.parametrize("sid", ["S3", "S6"])
@pytest.mark.parametrize("text", [
    "Skor terutama dinaikkan oleh jumlah event terdahulu dan diturunkan oleh tidak adanya registrasi dalam 90 hari terakhir.",
    "Skor terutama dinaikkan oleh jumlah event terdahulu dan tidak dipengaruhi faktor lain.",
])
def test_faktor_karangan_ditolak(packs, sid, text):
    assert any("di luar bukti" in e for e in fact_errors(text, packs[sid]["candidates"][0], packs[sid]))


@pytest.mark.parametrize("reason", [
    "Terdaftar pada 160 hari sebelum batas H-40.",
    "G0025 adalah developer yang sesuai dengan target.", "Sudah mengikuti 6 event terdahulu.",
    "Terdaftar pada 6 event terdahulu sehingga skornya naik.", "Jeda sejak registrasi terakhir relatif pendek.",
])
def test_klaim_di_luar_data_diganti_template(s1, reason):
    c, pack = s1
    one = dict(pack, candidates=[c])
    final, issues, _ = validate(dict(target_summary="", candidates=[dict(candidate_id="G0025", rank=1, reason=reason,
                                                                         reference_ids=["D99-999"])]), one)
    assert final["candidates"][0]["source"].startswith("template") and final["candidates"][0]["reference_ids"] == []
    assert {i["check"] for i in issues} == {"alasan_kandidat", "rujukan_tidak_valid"}


def test_nama_field_dan_ejaan_dirapikan():
    raw = "skor terutama dinaikkan oleh faktor jumlah_event_terdahulu dan menurunkan oleh jeda sejak registrasi terakhir"
    assert polish(raw) == ("Skor terutama dinaikkan oleh faktor jumlah event terdahulu dan diturunkan oleh jeda sejak "
                           "registrasi terakhir.")


@pytest.mark.parametrize("sid", SCENARIOS)
def test_template_selalu_lolos(packs, sid):
    pack = packs[sid]
    final, issues, claims = validate(template_explain(pack), pack, origin="template")
    assert issues == [] and claims == []
    assert [c["candidate_id"] for c in final["candidates"]] == [c["candidate_id"] for c in pack["candidates"]]


def test_bukti_llm_memuat_rujukan_format_dan_topik(packs):
    """Rujukan yang dipakai pemetaan harus sampai ke LLM; istilah tanpa rujukan (S4) tidak boleh diberi rujukan."""
    for sid in ("S1", "S2", "S5"):
        ids = [r["chunk_id"] for r in compact_pack(packs[sid])["rujukan"]]
        assert len(target_references(packs[sid])) == 2 and ids[:2] == target_references(packs[sid]) and len(ids) <= 5
    assert target_references(packs["S4"]) == []


def test_judul_dalam_tanda_kutip(rag):
    """Nama seri di dalam judul tidak menimpa format eksplisit, dan kata pada judul bukan istilah asing."""
    m = rag.map('Panel discussion berjudul "Digital Talks: AI Forum – Zirkonium Meets Business" pada 6 Maret 2027.')
    assert m["model_input"]["event_format"] == "panel" and m["unknown_terms"] == []
    assert m["model_input"]["title"] == "Digital Talks: AI Forum – Zirkonium Meets Business"


def test_istilah_asing_tetap_dilaporkan(rag):
    assert {"kuliner", "hidroponik"} <= set(rag.map("Webinar kuliner dan pertanian hidroponik")["unknown_terms"])
