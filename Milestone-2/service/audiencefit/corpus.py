"""Pemrosesan korpus: ekstraksi PDF, pembersihan, bagian dokumen, chunking, metadata.

Tahap ini HANYA menyiapkan sumber rujukan. Tidak ada nilai input model yang diubah di sini.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field, asdict
from pathlib import Path

# ---- Peran setiap dokumen (Panduan M2 Bab 3.2) ---------------------------------------
DOC_TYPES = [
    # (pola nama berkas, doc_type, kelompok, judul tampilan, peran dalam prototype)
    ("Program Types Guideline", "program_types", "Program Types & Taxonomy", "Program Types Guideline",
     "Menentukan pilihan format program (Digital Talks, AI Connect, AI Clinic, Panel)."),
    ("Event Topic Taxonomy", "taxonomy", "Program Types & Taxonomy", "Event Topic Taxonomy",
     "Label topik parent-child dan pemetaan 20 acara historis ke topik."),
    ("Audience Targetting Guideline", "targeting", "Audience Targeting & Strategy", "Audience Targeting Guideline",
     "Segmen audience (Student, Creator, Developer/Technical, Business Owner, Professional)."),
    ("Audience Invitation Strategy", "strategy", "Audience Targeting & Strategy",
     "Audience & Invitation Strategy Guideline", "Prinsip prioritas undangan, sinyal affinity, dan batas klaim."),
    ("FAQ Knowledge Base", "faq", "Company Profile & FAQ", "FAQ Knowledge Base",
     "Istilah, prinsip, dan batasan kasus (profesi, lokasi, LLM)."),
    ("Teks Company Profile", "profile", "Company Profile & FAQ", "Company Profile (versi teks)",
     "Konteks organisasi AI Connect (versi teks)."),
    ("COMPANY PROFILE TELKOM AI CONNECT", "profile_deck", "Company Profile & FAQ", "Company Profile (versi slide)",
     "Versi slide (gambar) dari company profile."),
    ("ToR AI Connect Bandung", "tor", "ToR event", "ToR AI Connect Bandung: From Idea to Income (Q1 2026)",
     "Contoh event Q1 2026 (Bandung)."),
    ("ToR How AI Fits You", "tor", "ToR event", "ToR AI Connect Bandung: How AI Fits You (Q3 2026)",
     "Contoh event Q3 2026 (How AI Fits You)."),
    ("Empowering the Next Generation", "tor", "ToR event",
     "ToR Digital Talks: Empowering the Next Generation of AI Talent (Q4 2025)", "Contoh event Q4 2025 (Digital Talks)."),
]
BOILERPLATE = {"KORPUS DATA PENGETAHUAN", "AI-POWERED AUDIENCE FIT", "Academya Arkavidia 11.0"}
# Bagian logistik yang tidak membantu pemetaan dan memuat data kontak/tautan rapat.
EXCLUDED_SECTIONS = re.compile(r"(RUNDOWN|^\d+\. Rundown|Kontak|PEMBICARA|Publications Media|"
                               r"Tempat Pelaksanaan|Tanggal & Waktu Pelaksanaan|Closing)", re.I)
PII_PATTERNS = [
    (re.compile(r"(\+62|\b0)8\d{1,3}[\s-]?\d{3,4}[\s-]?\d{3,5}"), "[TELEPON-DISAMARKAN]"),
    (re.compile(r"https?://\S*zoom\.us/j/\d+(?:\s\d{3,})?"), "[TAUTAN-ZOOM-DISAMARKAN]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL-DISAMARKAN]"),
    (re.compile(r"(?<![\w.@])@[A-Za-z0-9_.]{3,}[A-Za-z0-9_]"), "[AKUN-MEDSOS-DISAMARKAN]"),
]
_ZW = "\u200b\u200c\u200d\ufeff\u00a0\u2060"
_BULLETS = "\uf0b7●•○▪◦"
NUM_H = re.compile(r"^(\d{1,2})\.\s+(\S.*)$")
LET_H = re.compile(r"^([A-H])\.\s+(\S.*)$")


def doc_meta(filename: str):
    for pattern, dtype, group, title, role in DOC_TYPES:
        if pattern.lower().replace(" ", "") in filename.lower().replace("_", "").replace(" ", ""):
            return dtype, group, title, role
    return "other", "Lainnya", Path(filename).stem, "Tidak dikenali"


def norm_line(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    for z in _ZW:
        s = s.replace(z, " ")
    for b in _BULLETS:
        s = s.replace(b, " ")
    s = s.replace("\ufffd", "–")
    return re.sub(r"\s+", " ", s).strip()


def redact(text: str):
    """Samarkan data kontak. Mengembalikan (teks, jumlah penggantian)."""
    n = 0
    for pattern, repl in PII_PATTERNS:
        text, k = pattern.subn(repl, text)
        n += k
    return text, n


def _caps_heading(s: str) -> bool:
    letters = re.sub(r"[^A-Za-z]", "", s)
    return len(letters) >= 8 and s.upper() == s and len(s) <= 60 and not re.search(r"\d", s)


def _num_heading(s: str, last: int):
    m = NUM_H.match(s)
    if not m or int(m.group(1)) != last + 1 or not m.group(2)[0].isupper():
        return None
    body = m.group(2)
    if body.endswith("?"):
        return int(m.group(1))                      # pertanyaan FAQ
    if len(s) > 64 or re.search(r"[,.&:;]$", body) or re.search(r"\b20\d\d\b", body):
        return None                                 # butir daftar atau baris tabel terpotong
    return int(m.group(1))


@dataclass
class Section:
    doc_id: str
    title: str
    path: str
    page_start: int
    page_end: int
    lines: list = field(default_factory=list)

    @property
    def text(self):
        return " ".join(self.lines)


def extract_pdf(path: Path):
    """Ekstrak baris teks per halaman. Mengembalikan (lines[(page, text)], page_stats)."""
    import pymupdf

    doc = pymupdf.open(path)
    lines, stats = [], []
    for pno, page in enumerate(doc, 1):
        raw = page.get_text()
        kept = 0
        for r in raw.splitlines():
            s = norm_line(r)
            if not s or s in BOILERPLATE:
                continue
            lines.append((pno, s))
            kept += 1
        stats.append(dict(page=pno, chars=len(raw.strip()), lines=kept, images=len(page.get_images()),
                          has_text=len(raw.strip()) >= 40))
    return lines, stats


def sectionize(doc_id: str, doc_title: str, lines):
    """Pisahkan baris menjadi bagian berdasarkan judul bernomor, huruf, atau kapital."""
    sections = [Section(doc_id, doc_title, doc_title, lines[0][0] if lines else 1,
                        lines[0][0] if lines else 1)]
    num_last, let_last, top = 0, None, doc_title
    for pno, s in lines:
        n = _num_heading(s, num_last)
        lm = LET_H.match(s)
        is_letter = bool(lm) and lm.group(2)[0].isupper() and (
            (let_last is None and lm.group(1) == "A") or (let_last and ord(lm.group(1)) == ord(let_last) + 1))
        if _caps_heading(s):
            num_last, let_last, top = 0, None, s.title()
            sections.append(Section(doc_id, s.title(), s.title(), pno, pno, []))
            continue
        if n is not None:
            num_last, let_last = n, None
            top = s
            sections.append(Section(doc_id, s, s, pno, pno, [s]))
            continue
        if is_letter:
            let_last = lm.group(1)
            # Huruf adalah subbagian bila berada di bawah judul bernomor (ToR), atau grup (FAQ).
            path = f"{top} > {s}" if num_last else s
            sections.append(Section(doc_id, s, path, pno, pno, [s]))
            continue
        cur = sections[-1]
        cur.lines.append(s)
        cur.page_end = pno
    sections = [s for s in sections if s.lines]
    # Bagian yang hanya berisi judul (mis. "4. Format Acara") digabung ke bagian berikutnya.
    merged = []
    carry = None
    for sec in sections:
        if carry is not None:
            sec.lines = carry.lines + sec.lines
            sec.page_start = min(carry.page_start, sec.page_start)
            carry = None
        if len(sec.text) < 160 and sec is not sections[-1]:
            carry = sec
            continue
        merged.append(sec)
    return merged


def _sentences(text: str):
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"(])", text)
    return [p.strip() for p in parts if p.strip()]


def chunk_section(sec: Section, max_chars=900, min_chars=220, overlap_sentences=1):
    """Pecah satu bagian menjadi chunk ≤ max_chars pada batas kalimat, dengan overlap satu kalimat."""
    sents = _sentences(sec.text)
    chunks, cur = [], []
    for s in sents:
        if cur and len(" ".join(cur + [s])) > max_chars:
            chunks.append(" ".join(cur))
            cur = cur[-overlap_sentences:] if overlap_sentences else []
        cur.append(s)
    if cur:
        tail = " ".join(cur)
        if chunks and len(tail) < min_chars and len(chunks[-1]) + len(tail) <= max_chars * 1.35:
            chunks[-1] = chunks[-1] + " " + tail
        else:
            chunks.append(tail)
    return chunks


SLIDES_FILE = Path(__file__).with_name("company_profile_slides.json")


def slide_chunks(doc_id, file, dtype, title, slides_file=SLIDES_FILE):
    """Satu chunk per slide untuk PDF tanpa lapisan teks, dari transkripsi VLM yang sudah ditinjau manual."""
    out = []
    for s in json.loads(Path(slides_file).read_text(encoding="utf-8"))["slides"]:
        facts = [f"{f['key']}: {f['value']}" for f in s["facts"]]
        text = s["narrative"]
        if any("metric_id" in f for f in s["facts"]):
            text += " Capaian & ringkasan: " + "; ".join(facts) + "."
        elif facts:
            text += " " + ". ".join(facts) + "."
        text, n_pii = redact(text)
        out.append(dict(chunk_id=f"{doc_id}-{s['page']:03d}", doc_id=doc_id, file=file, doc_type=dtype, doc_title=title,
                        section=s["title"], page_start=s["page"], page_end=s["page"], part=1, text=text, chars=len(text),
                        pii_redacted=n_pii, duplicate_of=None, canonical=False, source="vlm_cache"))
    return out


def build_corpus(corpus_dir: Path, max_chars=900, min_chars=220, slides_file=SLIDES_FILE):
    """Proses seluruh PDF. Mengembalikan (inventory, chunks, excluded_sections, page_stats).

    PDF berisi gambar (company profile versi slide) memakai transkripsi VLM; chunk-nya diletakkan di akhir
    dan ditandai `canonical=False` karena versi teks tetap menjadi acuan utama."""
    inventory, chunks, excluded, pages, slides = [], [], [], [], []
    seen_text = {}
    files = sorted(Path(corpus_dir).glob("*.pdf"))
    for i, pdf in enumerate(files, 1):
        dtype, group, title, role = doc_meta(pdf.name)
        doc_id = f"D{i:02d}"
        raw_bytes = pdf.read_bytes()
        lines, stats = extract_pdf(pdf)
        for st in stats:
            pages.append(dict(doc_id=doc_id, file=pdf.name, **st))
        text_pages = sum(s["has_text"] for s in stats)
        status = "diindeks"
        deck = []
        if not text_pages:
            status = "tidak diindeks (tanpa lapisan teks)"
            if dtype == "profile_deck" and Path(slides_file).exists():
                deck = slide_chunks(doc_id, pdf.name, dtype, title, slides_file)
                slides += deck
                status = "diindeks (transkripsi VLM, ditinjau manual)"
        inventory.append(dict(doc_id=doc_id, file=pdf.name, doc_type=dtype, group=group, role=role,
                              pages=len(stats), text_pages=text_pages,
                              chars=sum(x["chars"] for x in (deck or stats)), sha256=hashlib.sha256(raw_bytes).hexdigest(),
                              status=status, title=title))
        if not text_pages:
            continue
        for sec in sectionize(doc_id, title, lines):
            if EXCLUDED_SECTIONS.search(sec.title):
                excluded.append(dict(doc_id=doc_id, file=pdf.name, section=sec.path, pages=f"{sec.page_start}-{sec.page_end}",
                                     chars=len(sec.text), reason="logistik/kontak; tidak membantu pemetaan"))
                continue
            for j, body in enumerate(chunk_section(sec, max_chars, min_chars), 1):
                body, n_pii = redact(body)
                key = re.sub(r"\W+", "", body.lower())
                if key in seen_text:                     # duplikat persis lintas dokumen: dicatat, tidak diindeks
                    excluded.append(dict(doc_id=doc_id, file=pdf.name, section=sec.path,
                                         pages=f"{sec.page_start}-{sec.page_end}", chars=len(body),
                                         reason=f"duplikat persis dari {seen_text[key]}"))
                    continue
                duplicate_of = None
                cid = f"{doc_id}-{len(chunks) + 1:03d}"
                seen_text[key] = cid
                chunks.append(dict(chunk_id=cid, doc_id=doc_id, file=pdf.name, doc_type=dtype, doc_title=title,
                                   section=sec.path, page_start=sec.page_start, page_end=sec.page_end,
                                   part=j, text=body, chars=len(body), pii_redacted=n_pii,
                                   duplicate_of=duplicate_of))
    return inventory, chunks + slides, excluded, pages


def page_label(c):
    return f"hlm. {c['page_start']}" if c["page_start"] == c["page_end"] else f"hlm. {c['page_start']}–{c['page_end']}"


def citation(c):
    """Rujukan yang dapat ditelusuri: [chunk] Dokumen, bagian, halaman."""
    return f"[{c['chunk_id']}] {c['file'].removesuffix('.pdf')} · {c['section']} · {page_label(c)}"


# ---- Taksonomi terstruktur dari Event Topic Taxonomy ----------------------------------
TAXONOMY_PARENTS = {
    "1": "AI Fundamentals & Literacy", "2": "Generative AI & AI Interaction",
    "3": "AI for Creativity & Content", "4": "AI for Software & Technical Development",
    "5": "AI for Business & Productivity", "6": "AI, Careers & Future of Work",
    "7": "Responsible AI & Society", "8": "AI Innovation, Entrepreneurship & Implementation",
    "9": "AI Data & Analytics",
}
TAXONOMY_CHILD_NAMES = {
    "1.1": "AI Concepts & Capabilities", "1.2": "Everyday AI & AI Literacy", "1.3": "AI Trends & Future Directions",
    "2.1": "Large Language Models & GPT", "2.2": "Prompt Engineering & AI Interaction",
    "2.3": "Multimodal & Generative AI", "2.4": "Generative AI Applications",
    "3.1": "AI for Content Ideation", "3.2": "AI-Assisted Content Production", "3.3": "AI for Creative Workflows",
    "3.4": "AI & Creator Economy", "4.1": "AI-Assisted Coding", "4.2": "AI Application Development",
    "4.3": "AI Agents & Automation", "4.4": "AI Product & Technical Prototyping",
    "5.1": "AI for Workplace Productivity", "5.2": "AI Business Use Cases", "5.3": "AI Strategy & Transformation",
    "5.4": "AI for Growth & Decision Support", "6.1": "AI-Powered Careers & Skills", "6.2": "AI & Future of Work",
    "6.3": "AI for Professional Development", "6.4": "AI & Gig Economy", "7.1": "AI Ethics & Responsible Use",
    "7.2": "Human-Centered AI", "7.3": "AI Safety, Privacy & Fairness", "7.4": "AI & Society",
    "8.1": "AI Opportunity Discovery", "8.2": "AI Product Ideation", "8.3": "AI Entrepreneurship & Startup",
    "8.4": "AI Implementation & Adoption", "9.1": "Data Foundations for AI", "9.2": "AI & Predictive Analytics",
    "9.3": "AI for Decision Intelligence", "9.4": "Applied AI Experimentation",
}


def _squash(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def parse_taxonomy(pdf_path: Path):
    """Ambil taksonomi parent-child dan pemetaan acara historis dari teks PDF.

    Nama child ditranskripsi lalu DIVERIFIKASI ada di teks PDF tepat setelah kodenya.
    Ruang lingkup child dan pemetaan acara (primary/secondary) diekstrak otomatis.
    """
    lines, _ = extract_pdf(pdf_path)
    pages_of = {}
    flat = []
    for pno, s in lines:
        flat.append(s)
        pages_of.setdefault(len(" ".join(flat)), pno)
    text = " ".join(s for _, s in lines)
    text = re.sub(r"(\d) ?\. ?(\d)\b", r"\1.\2", text)
    start = text.find("2. Taxonomy Topik AI")
    end = text.find("3. Prinsip Hubungan Antar-Topik")
    block = text[start:end]
    codes = list(TAXONOMY_CHILD_NAMES)
    children = []
    for code in codes:
        name = TAXONOMY_CHILD_NAMES[code]
        pos = block.find(code + " ")
        assert pos >= 0, f"Kode {code} tidak ditemukan"
        nxt = min([block.find(c + " ", pos + 4) for c in codes if block.find(c + " ", pos + 4) > pos] + [len(block)])
        seg = block[pos + len(code):nxt].strip()
        assert _squash(seg).startswith(_squash(name)), f"Nama {code} tidak cocok dengan PDF: {seg[:60]}"
        scope = seg[len(name):].strip()
        for pname in TAXONOMY_PARENTS.values():          # buang judul parent berikutnya yang menempel
            idx = _squash(scope).find(_squash(pname))
            if idx > 0 and scope.rstrip().endswith(pname.split()[-1]):
                scope = scope[: scope.rfind(re.split(r"[ ,&]", pname)[0])].strip()
        scope = re.sub(r"\s\d\.$", "", scope).strip()
        children.append(dict(code=code, name=name, parent_code=code.split(".")[0],
                             parent=TAXONOMY_PARENTS[code.split(".")[0]], scope=scope))
    # Pemetaan acara: blok di antara kode acara berturut-turut pada bagian 5.
    mstart = text.find("5. Pemetaan Event")
    mend = text.find("6. Cara Menggunakan Taxonomy")
    mblock = text[mstart:mend]
    ids = list(re.finditer(r"\b(Q[134]E0\d)\b", mblock))
    events = []
    for k, m in enumerate(ids):
        seg = mblock[m.end(): ids[k + 1].start() if k + 1 < len(ids) else len(mblock)]
        found = [c for c in re.findall(r"\b(\d\.\d)\b", seg) if c in TAXONOMY_CHILD_NAMES]
        assert found, f"Tidak ada kode topik untuk {m.group(1)}"
        events.append(dict(event=m.group(1), primary=found[0], secondary=list(dict.fromkeys(found[1:]))))
    return children, events


def topic_relation(target: str | None, other: str | None) -> str:
    """Hubungan taksonomi: same_child, same_parent, different_parent, unknown."""
    if not target or not other:
        return "unknown"
    if target == other:
        return "same_child"
    if target.split(".")[0] == other.split(".")[0]:
        return "same_parent"
    return "different_parent"


def to_records(objs):
    return [asdict(o) if hasattr(o, "__dataclass_fields__") else o for o in objs]
