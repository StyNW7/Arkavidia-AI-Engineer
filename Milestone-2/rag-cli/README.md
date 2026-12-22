<a name="readme-top"></a>

<!-- PROJECT SHIELDS -->
<div align="center">

[![Python][python-shield]][python-url]
[![Pytest][pytest-shield]][pytest-url]
[![FAISS][faiss-shield]][faiss-url]
[![CatBoost][catboost-shield]][catboost-url]
[![Status][status-shield]][status-url]

</div>

<!-- PROJECT HERO -->
<br />
<div align="center">
  <h2 align="center">Telkom AI Connect — AI-Powered Audience Fit (Milestone 2)</h2>

  <p align="center">
    Hybrid RAG + Deterministic Audience-Fit Ranking pipeline untuk menerjemahkan deskripsi target <em>event</em> berbahasa sehari-hari menjadi input model Milestone 1 (<code>C_Pruned_6TPP</code>), lengkap dengan sitasi dokumen, <em>typed PII redaction</em>, guardrail keamanan, dan CLI interaktif pengukur TTFT.
    <br />
    <a href="notebooks/RAG_Pipeline_M2.ipynb"><strong>Buka Notebook RAG »</strong></a>
    ·
    <a href="docs/Laporan_Evaluasi_Kualitatif_M2.md">Laporan Evaluasi</a>
    ·
    <a href="docs/KNOWLEDGE_MAP.md">Knowledge Map</a>
    ·
    <a href="src/m2_chat.py">Terminal Chat MVP</a>
  </p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#about-the-project">About The Project</a>
      <ul>
        <li><a href="#architecture">Architecture</a></li>
        <li><a href="#built-with">Built With</a></li>
      </ul>
    </li>
    <li><a href="#project-structure">Project Structure</a></li>
    <li>
      <a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#acknowledgments--references">Acknowledgments &amp; References</a></li>
  </ol>
</details>

<!-- ABOUT THE PROJECT -->
## About The Project

**Academya Arkavidia 11.0 · Path Project AI Engineer · Kelompok 3**

Tim penyelenggara **Telkom AI Connect** membutuhkan prioritas undangan personal (Luma) yang relevan ketika kuota terbatas. **Milestone 1** membangun model deterministik `C_Pruned_6TPP` (5-seed `CatBoostClassifier`, cutoff `H-7`). **Milestone 2** menambahkan lapisan **Retrieval-Augmented Generation (RAG)** sehingga penyelenggara cukup menulis target kegiatan dalam bahasa sehari-hari, lalu sistem:

1. Menjalankan **Input Guardrail & Privacy/HITL Gate** sebelum menyentuh retrieval maupun LLM.
2. Melakukan **Hybrid Retrieval** (`BM25Okapi` + `FAISS IndexFlatIP` `intfloat/multilingual-e5-small` + `RRF k=60`) atas **346 chunk** bersih dari 10 PDF resmi Telkom AI Connect (`0` kebocoran PII).
3. Memetakan target ke kontrak fitur Milestone 1 dan memisahkan `ranking_request` vs `info_qa` vs `clarify` vs `insufficient_evidence`.
4. Menjalankan **Scoring Model M1 deterministik** secara paralel (`~0.65 s`, **`MAX ABS DIFF = 0.0`** pada 1.441/1.441 baris holdout `Q3 2026`).
5. Menyusun penjelasan ringkas dengan **negation-aware citation validator** (`doc_id` + `page_number`) dan **hard gate** yang menahan tabel M1 bila bukti tidak memadai atau pertanyaan bersifat non-ranking.

> **Disclaimer Data:** Seluruh identitas peserta (`G0001` dst.) adalah **data sintetis**. Tidak ada PII mentah (nomor HP, email, link Zoom, handle IG, nama narasumber/PIC) yang disimpan di index RAG maupun laporan audit.

### Architecture

```mermaid
flowchart LR
    subgraph OFFLINE["Offline Plane (src/m2_ingest.py)"]
        PDF["10 PDF Korpus<br/>(9 teks/tabel + 1 slide VLM)"] --> PII["Typed PII Redaction<br/>+ Stitch Tabel"] --> CHUNK["346 Chunks<br/>data/processed/"]
    end
    subgraph ONLINE["Online Plane (src/m2_chat.py · src/m2_pipeline.py)"]
        Q(["User Input"]) --> G["01. Guardrail &<br/>Privacy/HITL Gate"]
        G --> R["02. Hybrid Retrieval<br/>BM25 + FAISS E5 + RRF"]
        R --> M["03. Intent Router &<br/>Context Budgeter"]
        M --> L["04. Streaming LLM<br/>(Ollama/Gemini/Groq) + TTFT"]
        M -.->|"paralel"| M1["Model M1 CatBoost<br/>(diff == 0.0)"]
        L --> V["05. Validator Python<br/>(STATUS, Negasi, Loop, Sitasi)"]
        M1 --> GATE{"Hard Gate<br/>ranking_request?"}
        V --> GATE --> OUT(["Jawaban + Tabel M1"])
    end
    CHUNK --> R
```

### Built With

* `Python 3.11+` · `pandas` · `numpy` · `scikit-learn` · `catboost`
* `pdfplumber` · `pymupdf` · `pymupdf4llm` (structure-aware PDF parsing & VLM slide cache)
* `faiss-cpu` · `transformers` · `torch` (`intfloat/multilingual-e5-small`)
* `pytest` · `jupyter` · `nbconvert`
* Optional LLM Serving: **Ollama** (`qwen2.5:3b` / `llama3.2:3b` / `gemma2:2b`), **Gemini API** (`gemini-2.5-flash`), atau **Groq API** (`llama-3.3-70b-versatile`); intent gate default `TF-IDF+LogReg` (`mDeBERTa` opt-in via `USE_NLI=true`)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- PROJECT STRUCTURE -->
## Project Structure

Mengikuti konvensi `python-data-science-template` (selaras dengan struktur Milestone 1):

```text
path-project-Milestone2/
├── artifacts/
│   ├── archive/                    # Artefak eksplorasi awal (parsed_preview, parsed_tables)
│   ├── corpus_index/               # Cache dense embeddings FAISS & index_meta.json
│   ├── runs/                       # Log runtime JSONL, benchmark, & arsip v1_baseline/
│   └── vlm_cache/                  # Cache transkripsi VLM slide DOC_03
├── data/
│   ├── processed/                  # corpus_chunks.jsonl, events_kv.json, manifest, pii_audit
│   └── raw/                        # Korpus Dokumen Pengetahuan (10 PDF resmi partner)
├── docs/
│   ├── Guideline Milestone 2 - AI Engineering.md
│   ├── KNOWLEDGE_MAP.md            # Pemetaan 4 modul Dicoding + buku RAG + Arkavidia Day 3/4/6
│   └── Laporan_Evaluasi_Kualitatif_M2.md
├── notebooks/
│   ├── nb_path.py                  # Helper resolusi root proyek & sys.path src/
│   ├── PDF-Parsing.ipynb           # Audit Offline Plane (Stage 1)
│   └── RAG_Pipeline_M2.ipynb       # Demo end-to-end Milestone 2 (Deliverable 5.1)
├── requirements/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── src/
│   ├── __init__.py
│   ├── m2_ingest.py                # Ingestion, VLM cache, typed PII redaction, KV split
│   ├── m2_retrieve.py              # BM25Okapi + FAISS E5 + RRF + routing + metric boost
│   ├── m2_embed_onnx.py            # Export & kuantisasi ONNX INT8 untuk E5-small
│   ├── m2_intent.py                # Hybrid intent gate (hard rules + TF-IDF LogReg)
│   ├── m2_nli_gate.py              # Intent gate: TF-IDF+LogReg default; mDeBERTa ONNX opt-in (USE_NLI=true)
│   ├── m2_m1_metadata.py           # Export & load kontrak metadata serta grafik statis M1
│   ├── m2_chart_tool.py            # Tool grafik hasil M1 (ASCII terminal + PNG matplotlib)
│   ├── m2_pipeline.py              # Guardrail, intent router, M1 scoring core, validator
│   ├── m2_chat.py                  # Interactive terminal MVP + TTFT & context budgeting
│   ├── run_eval_suite.py           # Clean TEST_SUITE runner (tanpa JSON wrapper leakage)
│   └── run_stress_100.py           # 100-prompt stress/fuzz test & 20-prompt live LLM check
├── tests/
│   ├── test_m2_ingest.py
│   ├── test_m2_retrieve.py
│   ├── test_m2_pipeline.py
│   ├── test_m2_chat.py
│   ├── test_m2_dicoding_upgrades.py
│   └── test_m2_new_features.py
├── .env.example
├── .gitignore
├── .gitleaks.toml
├── pyproject.toml
└── README.md
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- GETTING STARTED -->
## Getting Started

### Prerequisites

* Python **3.11+**
* Artefak Milestone 1 di `../path-project-Milestone1/` (`artifacts/tpp_catboost_pipeline.pkl`, `src/pipeline_utils.py`, `data/Participants of Telkom AI Connect Events (Syhthesized).xlsx`)
* *(Opsional, disarankan untuk demo TTFT & natural language)*: [Ollama](https://ollama.com/) dengan `ollama pull qwen2.5:3b`

### Installation

```sh
cd Milestone-2/rag-cli
pip install -r requirements/requirements-dev.txt
copy .env.example .env   # opsional: isi OLLAMA_MODEL atau GEMINI_API_KEY
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- USAGE -->
## Usage

```sh
# 1. Ingestion korpus 10 PDF -> data/processed/
python src/m2_ingest.py

# 2. Uji Hybrid Retrieval (BM25 + FAISS E5 + RRF)
python src/m2_retrieve.py

# 3. Interactive Terminal MVP (streaming + TTFT + multi-turn memory)
python src/m2_chat.py                          # auto: ollama -> gemini -> offline-template
python src/m2_chat.py --model qwen2.5:3b       # Ollama lokal (recommended)
python src/m2_chat.py --model cloud            # Gemini/Groq API fallback
python src/m2_chat.py --bench --repeats 3      # Benchmark latensi p50/p95

# 4. Clean evaluation suite (tanpa kebocoran wrapper JSON)
python src/run_eval_suite.py

# 5. Automated tests
python -m pytest tests/ -v
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ROADMAP -->
## Roadmap

- [x] Offline Plane: parsing 10 PDF, VLM cache `DOC_03`, *typed PII redaction*, & `version_conflicts` manifest
- [x] Hybrid Retrieval: `BM25Okapi` + `FAISS E5` + `RRF` + metric-fact pairing (`DOC_09` & `DOC_03`)
- [x] Exact M1 Integration: `C_Pruned_6TPP` paralel (`~0.65 s`, `MAX ABS DIFF = 0.0`)
- [x] Interactive Terminal MVP (`src/m2_chat.py`): TTFT, context budgeting, neutral few-shot, negation-aware validator, hard gate M1, multi-turn memory
- [x] Template refactoring (`python-data-science-template` + `Best-README-template`) & `KNOWLEDGE_MAP.md`
- [x] Run v2 clean benchmark dengan Ollama `qwen2.5:3b` (untuk perbandingan *before–after* laporan BAB 4.5.3)
- [x] 100-prompt stress & fuzz suite (`src/run_stress_100.py`)
- [ ] Finalisasi Deck gabungan M1 + M2 (`AI_M2_Kelompok3_Deck.pdf`) sebelum **Jumat, 25 Desember 2026, 23.59 WIB**

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ACKNOWLEDGMENTS -->
## Acknowledgments & References

* **Academya Arkavidia 11.0 — AI Engineer** (*Session 3: Deep Learning*, *Session 4: LLM & Prompt Engineering*, *Session 6: Model Serving & RAG*)
* **Dicoding Indonesia — *Belajar Fundamental Deep Learning*** (NLP, Sistem Rekomendasi, Generative AI, Konversi Model ML) — lihat rincian di [`docs/KNOWLEDGE_MAP.md`](docs/KNOWLEDGE_MAP.md)
* **Datasans (2026)** — *Panduan Lengkap RAG* & kode pendamping `ragkit/`
* **Cormack et al. (2009)** — *Reciprocal Rank Fusion* (SIGIR 2009)
* **Wang et al. (2024)** — *Multilingual E5 Text Embeddings* (`intfloat/multilingual-e5-small`)
* Template referensi: `Best-README-template` & `python-data-science-template`

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[python-shield]: https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[pytest-shield]: https://img.shields.io/badge/Pytest-Passing-2ea44f?style=for-the-badge&logo=pytest&logoColor=white
[pytest-url]: https://docs.pytest.org/
[faiss-shield]: https://img.shields.io/badge/FAISS-Hybrid_RRF-009688?style=for-the-badge
[faiss-url]: https://github.com/facebookresearch/faiss
[catboost-shield]: https://img.shields.io/badge/Model_M1-CatBoost_5--Seed-FFCC00?style=for-the-badge
[catboost-url]: https://catboost.ai/
[status-shield]: https://img.shields.io/badge/Milestone_2-In_Progress-blue?style=for-the-badge
[status-url]: docs/Laporan_Evaluasi_Kualitatif_M2.md
