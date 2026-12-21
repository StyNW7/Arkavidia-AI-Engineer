"""Automated verification for Milestone 2 ingestion (PII redaction, KV split, VLM & version conflicts)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import m2_ingest  # noqa: E402


def test_pii_redaction_typed_placeholders():
    reg = m2_ingest.PersonRegistry()
    pid1 = reg.register("Lusia Elsa Dika Damayanty")
    pid2 = reg.register("Lusia Elsa Dika Damayanti")  # variant spelling
    assert pid1 == pid2 == "[PERSON_01]"

    raw = (
        "Kontak: Lusia Elsa Dika Damayanty (+62 821 1835 5676), email test@example.com, "
        "Zoom https://indigo-id.zoom.us/j/871333\n21627, IG @solusiremaja.ai, "
        "resmi https://www.instagram.com/indigo.telkom/"
    )
    cleaned, counts = m2_ingest.redact_pii(raw, reg)
    assert "[PERSON_01]" in cleaned
    assert "[PHONE]" in cleaned and "1835" not in cleaned
    assert "[EMAIL]" in cleaned and "test@example.com" not in cleaned
    assert "[ZOOM_URL]" in cleaned and "87133321627" not in cleaned
    assert "[SOCIAL_HANDLE]" in cleaned and "@solusiremaja.ai" not in cleaned
    assert "indigo.telkom" in cleaned  # org social URL preserved
    assert m2_ingest.pii_residue(cleaned) == []
    assert counts["PERSON"] == 1


def test_corpus_outputs_clean_and_complete():
    res = m2_ingest.run(write=True, use_m1_link=True)
    chunks = res["chunks"]
    assert res["problems"] == []
    assert len(chunks) >= 300

    # All 10 PDFs represented
    doc_ids = {c["doc_id"] for c in chunks}
    assert doc_ids == {f"DOC_{i:02d}" for i in range(1, 11)}

    # Key record types exist
    rtypes = {c["record_type"] for c in chunks}
    assert {"narrative", "qa", "table_row", "table_rundown", "kv_event", "kv_fact", "vlm_slide"} <= rtypes

    # Version conflicts between DOC_09 (canonical) and DOC_03 (VLM) are surfaced
    conflict_metrics = {c["metric"] for c in res["conflicts"]}
    assert {"digital_talent", "certified_talent", "themes_or_events"} <= conflict_metrics

    # Zero PII residue across all chunks
    for c in chunks:
        assert m2_ingest.pii_residue(c["text"]) == [], c["chunk_id"]
        assert not re.search(r"\b(Lusia Elsa|Rizky Fahmi|Dinda Maharani|Zamaludin Abdulah)\b", c["text"], re.I), c["chunk_id"]

    # DOC_06 has all 8 events (Q1E01..Q1E08)
    q1_ids = {e["m1_event_id"] for e in res["events"] if e["doc_id"] == "DOC_06"}
    assert q1_ids == {f"Q1E0{i}" for i in range(1, 9)}

    # DOC_07 keeps Q3E05 and Q3E06 separate
    q3_ids = {e["m1_event_id"] for e in res["events"] if e["doc_id"] == "DOC_07" and e.get("m1_event_id")}
    assert "Q3E05" in q3_ids and "Q3E06" in q3_ids

    # Manifest saved cleanly
    assert (m2_ingest.OUT_DIR / "corpus_manifest.json").exists()
    manifest = json.loads((m2_ingest.OUT_DIR / "corpus_manifest.json").read_text(encoding="utf-8"))
    assert manifest["n_chunks"] == len(chunks)
