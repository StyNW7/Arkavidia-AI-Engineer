"""Milestone 2 - Corpus ingestion: parse -> clean -> redact PII -> split key/value -> chunk.

Stage "Offline Plane" pada flowchart RAG. Notebook `PDF-Parsing.ipynb` hanya memanggil fungsi di sini
dan menampilkan hasil audit; logika yang perlu dites ada di modul ini (lihat tests/test_m2_ingest.py).

Output (folder `corpus_processed/`):
  corpus_chunks.jsonl    semua chunk siap-embed (narrative | qa | kv_event | kv_fact | table_row | table_rundown | vlm_slide)
  corpus_events_kv.json  record event terstruktur dari ToR (key -> value), nama orang sudah di-redact
  ingestion_audit.csv    audit per dokumen/halaman (kata, halaman kosong, tabel, redaksi)
  pii_audit.json         ringkasan PII per tipe/dokumen/halaman + antrean review (tanpa nilai asli)
  corpus_manifest.json   versi index (hash) + jumlah chunk, dipakai sebagai `index_version` di run log
"""
from __future__ import annotations

import csv
import difflib
import hashlib
import json
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS_DIR = ROOT / "data" / "raw" / "Korpus Dokumen Pengetahuan"
OUT_DIR = ROOT / "data" / "processed"
VLM_CACHE = ROOT / "artifacts" / "vlm_cache" / "company_profile_slides.json"
M1_EVENT_XLSX = (
    ROOT.parent / "path-project-Milestone1" / "data"
    / "Participants of Telkom AI Connect Events (Syhthesized).xlsx"
)

LOW_TEXT_THRESHOLD = 30  # kata/halaman; di bawah ini ditandai (cover / gambar / scan)
MAX_CHUNK_WORDS = 170  # aman untuk multilingual-e5-small (512 token)
MIN_CHUNK_WORDS = 25

# --------------------------------------------------------------------------------------
# 1. Registry dokumen (versi yang dipakai dicatat di sini - Guideline 4.2.1)
# --------------------------------------------------------------------------------------
DOC_META: dict[str, dict] = {
    "Audience Invitation Strategy Guideline_Telkom AI Connect Program.pdf": dict(
        doc_id="DOC_01", doc_type="invitation_strategy", version="guideline", canonical=True),
    "Audience Targetting Guideline_Telkom AI Connect Program.pdf": dict(
        doc_id="DOC_02", doc_type="targeting_guideline", version="guideline", canonical=True),
    "COMPANY PROFILE TELKOM AI CONNECT.pdf": dict(
        doc_id="DOC_03", doc_type="company_profile", version="visual_slide", canonical=False,
        extraction="vlm", note="Slide gambar (0 kata terbaca). Dibaca via VLM; angka berbeda dari DOC_09."),
    "Event Topic Taxonomy_Telkom AI Connect Program.pdf": dict(
        doc_id="DOC_04", doc_type="taxonomy", version="guideline", canonical=True),
    "FAQ Knowledge Base_Telkom AI Connect Program.pdf": dict(
        doc_id="DOC_05", doc_type="faq", version="guideline", canonical=True),
    "INT_ ToR AI Connect Bandung.pdf": dict(
        doc_id="DOC_06", doc_type="tor", version="Q1_2026", canonical=True,
        source_tor="ToR – AI Connect Bandung: From Idea to Income"),
    "INT_ ToR How AI Fits You (Q3 Event) (3).pdf": dict(
        doc_id="DOC_07", doc_type="tor", version="Q3_2026", canonical=True,
        source_tor="ToR – How AI Fits You"),
    "Program Types Guideline_Telkom AI Connect Program.pdf": dict(
        doc_id="DOC_08", doc_type="program_types", version="guideline", canonical=True),
    "Teks Company Profile_Telkom AI Connect.pdf": dict(
        doc_id="DOC_09", doc_type="company_profile", version="text_summary", canonical=True,
        note="Versi kanonik company profile (teks)."),
    "ToR _AI Connect _ Empowering the Next Generation of AI Talent_.pdf": dict(
        doc_id="DOC_10", doc_type="tor", version="Q4_2025", canonical=True,
        source_tor="ToR – Empowering the Next Generation of AI Talent"),
}

RUNNING_HEADERS = {"KORPUS DATA PENGETAHUAN", "AI-POWERED AUDIENCE FIT", "Academya Arkavidia 11.0"}

# --------------------------------------------------------------------------------------
# 2. Normalisasi teks
# --------------------------------------------------------------------------------------
_BULLETS = "●•▪■◦○"


def normalize_text(s: str) -> str:
    """NFKC (ﬁ->fi, ﬄ->ffl), buang karakter tak terlihat, seragamkan bullet & spasi."""
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u00ad", "").replace("\u200b", "").replace("\ufeff", "")
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    out = []
    for ln in s.split("\n"):
        ln = ln.strip()
        if ln and ln[0] in _BULLETS:
            ln = ("  - " if ln[0] in "◦○" else "- ") + ln[1:].strip()
        out.append(ln)
    return "\n".join(out)


def join_wrapped_urls(s: str) -> str:
    """Link Zoom sering terpotong di akhir baris: `.../j/871333\\n21627` -> satu URL utuh."""
    return re.sub(r"(zoom\.us/j/\d+)\s*\n\s*(\d{1,8})(?!\d*[.:])", r"\1\2", s)


# --------------------------------------------------------------------------------------
# 3. PII redaction (bertipe, deterministik, tanpa menyimpan nilai asli)
# --------------------------------------------------------------------------------------
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<![\d])(?:\+62|62|0)[\s-]?8\d{1,3}[\s-]?\d{3,4}[\s-]?\d{3,5}(?![\d])")
ZOOM_RE = re.compile(r"https?://[\w.-]*zoom\.us/\S+", re.I)
HANDLE_RE = re.compile(r"(?<![\w/@])@[A-Za-z0-9_.]{3,}[A-Za-z0-9_]")
PERSONAL_SOCIAL_URL_RE = re.compile(r"https?://(?:www\.)?(?:instagram|linkedin|tiktok|x|twitter)\.com/\S+", re.I)
ALLOWED_URLS = ("indigo.id", "instagram.com/indigo.telkom", "ai-connect.id")  # milik organisasi
TBC_RE = re.compile(r"\(\s*(?:to be confirmed|tbc)\s*\)", re.I)

ROLE_WORDS = (
    "Co-Founder|Founder|CEO|CTO|COO|Chief|Head|Director|Lead|Manager|Content|Copywriting|"
    "Business|Marketing|Solution|AI Engineer|AI Content|Program|Country|Product|Senior|"
    "Freelancer|Creator|Dosen|Praktisi|Executive|Specialist"
)
_ROLE_SPLIT_RE = re.compile(rf"^(?P<name>(?:[A-Z][\w.'’]*\.?\s+){{1,4}}?)(?P<role>(?:{ROLE_WORDS})\b.*)$")
PERSON_LABEL_RE = re.compile(r"^(?:-\s*)?(?P<label>Narasumber|Moderator|Pembicara|Speaker)\s*:\s*(?P<val>.*)$", re.I)
NAME_TOKEN_RE = re.compile(r"^[A-Z][\w.'’-]*\.?$")


def mask_preview(name: str) -> str:
    return " ".join(w[0] + "*" * (len(w) - 1) for w in name.split())


def parse_person(value: str) -> dict | None:
    """'Rizky Fahmi Hidayat | Content Creator @x' -> {name, role, ambiguous}. None bila bukan orang."""
    v = TBC_RE.sub("", value).strip(" -–|")
    v = re.sub(r"\s+", " ", v)
    if not v:
        return None
    m = re.match(r"^(?P<name>[^|]+?)\s*(?:\||\s[-–]\s)\s*(?P<role>.+)$", v)
    if m:
        name, role = m.group("name").strip(), m.group("role").strip()
    else:
        m2 = _ROLE_SPLIT_RE.match(v)
        if m2:
            name, role = m2.group("name").strip(), m2.group("role").strip()
        else:  # tanpa peran -> kemungkinan organisasi / nama panggung: jangan redact, antre review
            return {"name": v, "role": "", "ambiguous": True}
    toks = name.split()
    if len(toks) == 1 and NAME_TOKEN_RE.match(toks[0]):
        return {"name": name, "role": role, "ambiguous": True}
    if not (2 <= len(toks) <= 5) or not all(NAME_TOKEN_RE.match(t) for t in toks):
        return None
    return {"name": name, "role": role, "ambiguous": False}


def collect_people(texts: list[tuple[str, int, str]]) -> tuple[list[dict], list[dict]]:
    """Kumpulkan nama orang dari field berlabel (Narasumber/Moderator) + blok Kontak.

    texts: [(doc_id, page, text_normalized)]. Return (people, review_queue).
    """
    people: list[dict] = []
    review: list[dict] = []

    def add(doc_id, page, p, ctx):
        if p is None:
            return
        if p["ambiguous"]:
            review.append(dict(doc_id=doc_id, page=page, type="AMBIGUOUS_ORG_OR_PERSON",
                               preview=mask_preview(p["name"]), context=ctx))
        else:
            people.append(dict(doc_id=doc_id, page=page, name=p["name"], role=p["role"]))

    for doc_id, page, text in texts:
        lines = text.split("\n")
        i = 0
        while i < len(lines):
            ln = lines[i].strip()
            m = PERSON_LABEL_RE.match(ln)
            if m:
                val = m.group("val").strip()
                j = i + 1
                if val.endswith(("|", "-", "–")) or (val and j < len(lines) and re.match(r"^(?:to be|\(to be|konfirmasi)", lines[j], re.I)):
                    val = (val + " " + lines[j].strip()).strip()
                if val:
                    add(doc_id, page, parse_person(val), "label")
                else:  # daftar di bawah label
                    while j < len(lines) and re.match(r"^(?:[-•]|\d+[.)])\s+\S", lines[j].strip()):
                        item = re.sub(r"^(?:[-•]|\d+[.)])\s+", "", lines[j].strip())
                        add(doc_id, page, parse_person(item), "label-list")
                        j += 1
            if re.match(r"^\d*\.?\s*Kontak\s*$", ln, re.I):  # blok kontak: nama / jabatan / telepon
                k = i + 1
                while k + 1 < len(lines) and not re.match(r"^\d+\.\s", lines[k].strip()):
                    cur, nxt = lines[k].strip(), lines[k + 1].strip()
                    toks = cur.split()
                    if (2 <= len(toks) <= 5 and all(NAME_TOKEN_RE.match(t) for t in toks)
                            and re.search(r"Lead|Support|Manager|Officer|Business|Community", nxt)):
                        people.append(dict(doc_id=doc_id, page=page, name=cur, role=nxt))
                    k += 1
            i += 1
    return people, review


class PersonRegistry:
    """Pseudonim konsisten lintas dokumen. Ejaan mirip (Damayanty/Damayanti) -> ID sama."""

    def __init__(self) -> None:
        self.names: dict[str, str] = {}  # nama_normal -> [PERSON_nn]
        self._compiled: list[tuple[re.Pattern, str]] | None = None

    @staticmethod
    def _key(n: str) -> str:
        return re.sub(r"\s+", " ", n.strip().lower())

    def register(self, name: str) -> str:
        k = self._key(name)
        if k in self.names:
            return self.names[k]
        for other, pid in self.names.items():
            if difflib.SequenceMatcher(None, k, other).ratio() >= 0.92:
                self.names[k] = pid
                self._compiled = None
                return pid
        pid = f"[PERSON_{len(set(self.names.values())) + 1:02d}]"
        self.names[k] = pid
        self._compiled = None
        return pid

    def _patterns(self) -> list[tuple[re.Pattern, str]]:
        if self._compiled is None:
            self._compiled = [
                (
                    re.compile(r"(?<!\w)" + r"\s+".join(map(re.escape, key.split())) + r"(?!\w)", re.I),
                    self.names[key],
                )
                for key in sorted(self.names, key=len, reverse=True)
            ]
        return self._compiled

    def apply(self, text: str) -> tuple[str, int]:
        n = 0
        for pat, pid in self._patterns():
            text, c = pat.subn(pid, text)
            n += c
        return text, n


def redact_pii(text: str, registry: PersonRegistry | None = None) -> tuple[str, Counter]:
    """Return (teks_bersih, hitungan per tipe). Urutan: email -> zoom -> HP -> handle -> nama."""
    counts: Counter = Counter()
    text = join_wrapped_urls(text)

    def sub(rx, tag, t, key):
        t, c = rx.subn(tag, t)
        counts[key] += c
        return t

    text = sub(EMAIL_RE, "[EMAIL]", text, "EMAIL")
    text = sub(ZOOM_RE, "[ZOOM_URL]", text, "ZOOM_URL")
    text = sub(PHONE_RE, "[PHONE]", text, "PHONE")

    def _social(m):
        if any(a in m.group(0).lower() for a in ALLOWED_URLS):
            return m.group(0)
        counts["SOCIAL_URL"] += 1
        return "[SOCIAL_URL]"
    text = PERSONAL_SOCIAL_URL_RE.sub(_social, text)
    text = sub(HANDLE_RE, "[SOCIAL_HANDLE]", text, "SOCIAL_HANDLE")
    if registry is not None:
        text, c = registry.apply(text)
        counts["PERSON"] += c
    text = TBC_RE.sub("(belum dikonfirmasi)", text)
    return text, +counts


PII_RESIDUE = {
    "EMAIL": EMAIL_RE, "PHONE": PHONE_RE, "ZOOM_URL": ZOOM_RE, "SOCIAL_HANDLE": HANDLE_RE,
}


def pii_residue(text: str) -> list[str]:
    return [k for k, rx in PII_RESIDUE.items() if rx.search(text)]


# --------------------------------------------------------------------------------------
# 4. Ekstraksi halaman: tabel (di-stitch lintas halaman) + teks naratif (di luar tabel)
# --------------------------------------------------------------------------------------
def clean_cell(v) -> str:
    return " ".join(normalize_text(str(v or "")).split())


_TIME_RE = re.compile(r"\d{1,2}[.:]\d{2}\s*[–-]")
HEADER_MAX = 45


def looks_like_header(row: list[str]) -> bool:
    """Baris header = semua sel terisi, pendek, bukan angka/jam/ID event."""
    if len(row) < 2 or not all(row):
        return False
    return all(
        len(c) <= HEADER_MAX and not re.match(r"^(?:\d|Q\d)", c) and not _TIME_RE.search(c)
        and not c.endswith(".")
        for c in row
    )


def classify_table(header: list[str] | None, ncols: int) -> str:
    h = [c.lower() for c in (header or [])]
    if "child topic" in h:
        return "taxonomy"
    if "primary topic" in h:
        return "event_topic_map"
    if "jenis kegiatan" in h:
        return "program_types"
    if h[:1] == ["segmen"]:
        return "audience_segments"
    if h[:3] == ["waktu", "durasi", "kegiatan"]:
        return "rundown"
    if h[:2] == ["aspek", "deskripsi"] or (header is None and ncols == 2):
        return "kv_table"
    return "generic_table"


def stitch_tables(raw: list[dict]) -> list[dict]:
    """Gabungkan potongan tabel lintas halaman menjadi tabel logis.

    raw: [{"page": int, "rows": list[list[str]], "caption": str}] berurutan per dokumen.
    Aturan: (1) baris pertama bukan header + tabel pertama di halaman + tabel logis sebelumnya
    berakhir di halaman sebelumnya + jumlah kolom sama -> lanjutan; (2) sel kunci kosong di dua
    kolom pertama (potongan baris) -> digabung ke baris sebelumnya; (3) sel pertama kosong tapi sel
    lain terisi (merged cell vertikal) -> forward-fill.
    Return: [{"kind","header","rows","page_start","page_end","caption"}]
    """
    logical: list[dict] = []
    seen_on_page: Counter = Counter()
    for t in raw:
        rows = [[clean_cell(c) for c in r] for r in t["rows"]]
        rows = [r for r in rows if any(r)]
        if not rows:
            continue
        ncols = len(rows[0])
        first_on_page = seen_on_page[t["page"]] == 0
        seen_on_page[t["page"]] += 1
        header = rows[0] if (looks_like_header(rows[0]) and "aspek deskripsi" not in t.get("caption", "").lower()) else None
        prev = logical[-1] if logical else None
        is_cont = (header is None and first_on_page and prev is not None
                   and prev["page_end"] == t["page"] - 1 and prev["ncols"] == ncols)
        if is_cont:
            cur = prev
            body = rows
            cur["page_end"] = t["page"]
        else:
            cur = dict(kind=classify_table(header, ncols), header=header, rows=[], ncols=ncols,
                       page_start=t["page"], page_end=t["page"], top_start=t.get("top", 0.0),
                       caption=t.get("caption", ""))
            logical.append(cur)
            body = rows[1:] if header else rows
        for r in body:
            r = r + [""] * (cur["ncols"] - len(r))
            if cur["rows"] and cur["ncols"] >= 3 and not r[0] and not r[1] and any(r):
                last = cur["rows"][-1]  # potongan baris dari halaman sebelumnya -> gabung per sel
                cur["rows"][-1] = [(a + " " + b).strip() for a, b in zip(last, r)]
                continue
            if cur["rows"] and not r[0] and any(r[1:]):
                r[0] = cur["rows"][-1][0]  # merged cell vertikal (Parent Topic)
            cur["rows"].append(r)
    for t in logical:
        t.pop("ncols", None)
    return logical


def render_table_rows(t: dict) -> list[str]:
    """Satu baris tabel -> satu kalimat 'Header: nilai | ...' lengkap dengan kolom headernya."""
    hdr = t["header"] or [f"kolom_{i + 1}" for i in range(len(t["rows"][0]))] if t["rows"] else []
    if t["kind"] == "kv_table":
        return [f"{r[0]}: {r[1]}" for r in t["rows"]]
    return [" | ".join(f"{h}: {v}" for h, v in zip(hdr, r) if v) for r in t["rows"]]


@dataclass
class Line:
    page: int
    text: str
    size: float
    bold: bool
    top: float
    bottom: float


def _in_bboxes(obj, boxes) -> bool:
    cx, cy = (obj["x0"] + obj["x1"]) / 2, (obj["top"] + obj["bottom"]) / 2
    return any(b[0] <= cx <= b[2] and b[1] <= cy <= b[3] for b in boxes)


def extract_lines(page, page_no: int, exclude_boxes) -> list[Line]:
    flt = page.filter(lambda o: o.get("object_type") != "char" or not _in_bboxes(o, exclude_boxes))
    words = flt.extract_words(extra_attrs=["size", "fontname"], x_tolerance=1.5, y_tolerance=3)
    words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[Line] = []
    bucket: list[dict] = []

    def flush():
        if not bucket:
            return
        txt = " ".join(w["text"] for w in sorted(bucket, key=lambda w: w["x0"]))
        sizes = [w["size"] for w in bucket if re.search(r"\w", w["text"])] or [bucket[0]["size"]]
        bold = sum("bold" in w["fontname"].lower() for w in bucket) / len(bucket) > 0.6
        lines.append(Line(page_no, txt, statistics.median(sizes), bold,
                          min(w["top"] for w in bucket), max(w["bottom"] for w in bucket)))
        bucket.clear()

    for w in words:
        if bucket and abs(w["top"] - bucket[0]["top"]) > 3:
            flush()
        bucket.append(w)
    flush()
    for ln in lines:
        ln.text = normalize_text(ln.text)
    return [ln for ln in lines if ln.text and ln.text not in RUNNING_HEADERS and not re.fullmatch(r"\d{1,2}", ln.text)]


_MARKER_RE = re.compile(r"^(?:-\s|\d+[.)]\s|[a-z][.)]\s|[A-Z][.)]\s|[ivx]+[.)]\s)")
_LABEL_RE = re.compile(r"^[A-Za-z&/ ]{3,25}\s*:\s")


@dataclass
class Block:
    kind: str  # heading | bullet | para
    text: str
    page: int
    section_path: str = ""
    level: int = 0
    top: float = 0.0


def lines_to_blocks(lines: list[Line], body_size: float) -> list[Block]:
    blocks: list[Block] = []
    path: list[tuple[float, str]] = []
    prev: Line | None = None
    for ln in lines:
        is_bullet_cont = bool(
            blocks and blocks[-1].kind == "bullet" and prev and prev.page == ln.page
            and ln.top - prev.bottom < 0.9 * max(ln.size, 1)
            and not _MARKER_RE.match(ln.text) and not ln.text.isupper() and not ln.text.endswith(":")
        )
        is_heading = (
            not is_bullet_cont
            and len(ln.text) <= 110 and not ln.text.lstrip().startswith("- ")
            and (ln.size >= body_size + 1.0 or (ln.bold and not ln.text.endswith((".", ",", ";"))))
        )
        if is_heading:
            while path and path[-1][0] <= ln.size:
                path.pop()
            path.append((ln.size, ln.text))
            can_merge = (
                blocks and blocks[-1].kind == "heading" and prev and prev.page == ln.page
                and abs(prev.size - ln.size) < 0.6 and ln.top - prev.bottom < 0.9 * ln.size
                and not _MARKER_RE.match(ln.text)
                and not prev.text.endswith(":")
                and not ln.text.isupper()
                and not prev.text.isupper()
            )
            if can_merge:
                blocks[-1].text += " " + ln.text  # judul yang terpotong dua baris
                path[-1] = (ln.size, blocks[-1].text)
            else:
                blocks.append(Block("heading", ln.text, ln.page, level=len(path), top=ln.top))
        else:
            starter = bool(_MARKER_RE.match(ln.text) or _LABEL_RE.match(ln.text))
            gap = (ln.top - prev.bottom) if prev and prev.page == ln.page else 99
            max_gap = 0.9 if blocks and blocks[-1].kind == "bullet" else 0.55
            joinable = (blocks and blocks[-1].kind in {"para", "bullet"} and not starter
                        and prev is not None and prev.page == ln.page and gap < max_gap * max(ln.size, 1))
            if joinable:
                blocks[-1].text += " " + ln.text
            else:
                blocks.append(Block("bullet" if starter else "para", ln.text, ln.page, top=ln.top))
        blocks[-1].section_path = " > ".join(p[1] for p in path)
        prev = ln
    return blocks


# --------------------------------------------------------------------------------------
# 5. Key-Value event dari ToR
# --------------------------------------------------------------------------------------
_MONTHS = {m: i for i, m in enumerate(
    ["januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus", "september",
     "oktober", "november", "desember"], 1)}
_MONTHS.update({"january": 1, "february": 2, "march": 3, "may": 5, "june": 6, "july": 7, "august": 8,
                "october": 10, "december": 12})
DATE_RE = re.compile(
    r"(?P<dow>Senin|Selasa|Rabu|Kamis|Jumat|Jum'at|Sabtu|Minggu),?\s+(?P<d>\d{1,2})\s+(?P<m>[A-Za-z]+)\s+(?P<y>\d{4})"
    r"(?:\s*\([^)]*\))?(?:\s*,?\s*(?P<t1>\d{1,2}[.:]\d{2})\s*[–-]\s*(?P<t2>\d{1,2}[.:]\d{2}))?")


def norm_title(t: str) -> str:
    t = re.sub(r"^(?:[-•]\s*|\d+[.)]\s*|[A-Z][.)]\s+)", "", t.strip())
    t = re.sub(r"\(.*?\)", "", t)
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def best_match(title: str, candidates: list[str], thr: float = 0.72) -> str | None:
    nt = norm_title(title)
    best, score = None, 0.0
    for c in candidates:
        s = difflib.SequenceMatcher(None, nt, norm_title(c)).ratio()
        if s > score:
            best, score = c, s
    return best if score >= thr else None


def infer_format_clean(desc: str, title: str) -> str:
    """Peta ke enum `format_clean` model M1: Workshop | Webinar | Panel Discussion | AI Clinic."""
    d, t = desc.lower(), title.lower()
    if "coaching clinic" in d or "konsultasi" in d or t.startswith("ai clinic"):
        return "AI Clinic"
    if "panel discussion" in d or "panel discussion" in t or "talkshow" in t:
        return "Panel Discussion"
    if "workshop" in d:
        return "Workshop"
    if "webinar" in d or t.startswith("digital talks") or t.startswith("digital taks"):
        return "Webinar"
    if t.startswith("ai connect") and "panel" not in t:
        return "Workshop"
    return "unknown"


def _time(t: str | None) -> str | None:
    return t.replace(".", ":") if t else None


def extract_events(doc_id: str, lines: list[tuple[int, str]]) -> list[dict]:
    """lines: [(page, normalized_text_line)] untuk 1 dokumen ToR. Menghasilkan record event."""
    texts = [t for _, t in lines]
    events: dict[str, dict] = {}

    def ev(title: str, page: int) -> dict:
        key = best_match(title, list(events)) or title
        if key not in events:
            events[key] = dict(doc_id=doc_id, event_title=re.sub(r"^(?:[-•]\s*|\d+[.)]\s*|[A-Z][.)]\s+)", "", title).strip(),
                               pages=set(), date_text=None, date_iso=None, weekday=None, time_start=None,
                               time_end=None, location_mode=None, format_raw="", format_clean="unknown",
                               speaker_roles=[], speaker_count=0)
        events[key]["pages"].add(page)
        return events[key]

    # (a) tanggal: judul + baris tanggal (daftar jadwal) atau label Tanggal/Waktu per-event
    group_format = None
    last_heading = None
    for i, (pg, ln) in enumerate(lines):
        mg = re.match(r"^(?:AI Connect\s*[-:]\s*)?(Digital Talks|Panel Discussion)[^\n]*\((Webinar|Talkshow)[^)]*\)", ln)
        if mg:
            group_format = "Webinar" if mg.group(2) == "Webinar" else "Panel Discussion"
        if re.match(r"^[A-Z]\.\s+\S", ln) and not re.match(r"^[A-Z]\.\s+Lokasi", ln):
            last_heading = i
        m = DATE_RE.search(ln)
        if not m:
            continue
        title_parts: list[str] = []
        label_style = re.match(r"^Tanggal\s*:", ln) is not None
        if label_style and last_heading is not None:
            j = last_heading
            while j < i and not PERSON_LABEL_RE.match(texts[j]) and not re.match(r"^(Lokasi|Tanggal|Waktu)\s*:", texts[j]):
                title_parts.append(texts[j]); j += 1
        else:
            prefix = ln[:m.start()].strip(" -•")
            if re.match(r"^(?:[-•]\s*)?(?:AI Connect|AI Clinic|Digital Talks|Digital Taks|\d+[.)]\s)", prefix):
                title_parts.insert(0, prefix)
            elif not label_style:
                if prefix:
                    title_parts.insert(0, prefix)
                j = i - 1
                while j >= 0 and len(title_parts) < 4 and not DATE_RE.search(texts[j]):
                    prev_ln = texts[j].strip()
                    if not prev_ln or re.match(r"^(?:\d+\.\s*(?:Tanggal|Waktu|Tempat)|DETAIL PELAKSANAAN|Nama Acara)", prev_ln, re.I):
                        break
                    title_parts.insert(0, prev_ln)
                    if _MARKER_RE.match(prev_ln) or re.match(r"^(?:AI Connect|AI Clinic|Digital Talks|Digital Taks)", prev_ln):
                        break
                    j -= 1
        title = " ".join(title_parts).strip()
        title = re.sub(r"^\s*Tanggal\s*:.*$", "", title).strip()
        if not title or len(title) > 220:
            continue
        e = ev(title, pg)
        mon = _MONTHS.get(m.group("m").lower())
        e["date_text"] = f'{m.group("dow")}, {m.group("d")} {m.group("m")} {m.group("y")}'
        e["weekday"] = m.group("dow")
        e["date_iso"] = f'{m.group("y")}-{mon:02d}-{int(m.group("d")):02d}' if mon else None
        e["time_start"], e["time_end"] = _time(m.group("t1")), _time(m.group("t2"))
        if label_style:
            for k in range(i + 1, min(i + 4, len(texts))):
                mw = re.match(r"^Waktu\s*:\s*(\d{1,2}[.:]\d{2})\s*[–-]\s*(\d{1,2}[.:]\d{2})", texts[k])
                if mw:
                    e["time_start"], e["time_end"] = _time(mw.group(1)), _time(mw.group(2))
                ml = re.match(r"^Lokasi\s*:\s*(.+)$", texts[k])
                if ml and "zoom" in ml.group(1).lower():
                    e["location_mode"] = "online"
            e["format_clean"] = group_format or e["format_clean"]
        for k in range(i - 6, i):
            if k >= 0 and re.match(r"^Lokasi\s*:\s*.*zoom", texts[k], re.I):
                e["location_mode"] = "online"

    # (b) offline vs online dari bagian "Tempat Pelaksanaan"
    try:
        i_off = next(i for i, t in enumerate(texts) if re.match(r"^-?\s*Offline\s*:", t, re.I))
        i_on = next(i for i, t in enumerate(texts) if i > i_off and re.match(r"^-?\s*Online\s*:", t, re.I))
        i_end = next((i for i, t in enumerate(texts) if i > i_on and re.match(r"^3\.\s", t)), len(texts))
        for e in events.values():
            if best_match(e["event_title"], [t for t in texts[i_off + 1:i_on] if len(t) > 15], 0.8):
                e["location_mode"] = e["location_mode"] or "offline"
            if best_match(e["event_title"], [t for t in texts[i_on + 1:i_end] if len(t) > 15], 0.8):
                e["location_mode"] = "online"
    except StopIteration:
        pass

    # (c) deskripsi format program -> format_clean
    try:
        i_fmt = next(i for i, t in enumerate(texts) if re.match(r"^\d+\.\s*Format Program", t))
        i_stop = next((i for i, t in enumerate(texts) if i > i_fmt and re.match(r"^(TUJUAN|DAMPAK|\d+\.\s+(?!Format))", t)), len(texts))
        cur_title, cur_desc = None, []
        for t in texts[i_fmt + 1:i_stop] + ["- __END__"]:
            if t.startswith("- "):
                if cur_title:
                    e = events.get(best_match(cur_title, list(events)) or "")
                    if e:
                        e["format_raw"] = " ".join(cur_desc)[:300]
                        e["format_clean"] = infer_format_clean(e["format_raw"], e["event_title"])
                cur_title, cur_desc = t[2:], []
            elif cur_title:
                cur_desc.append(t)
    except StopIteration:
        pass

    # (d) pembicara -> hanya PERAN (nama sudah dipseudonim di tahap redaksi)
    cur = None
    for pg, ln in lines:
        if (ln.startswith("- ") and not PERSON_LABEL_RE.match(ln) and "|" not in ln) or re.match(r"^[A-Z]\.\s+\S", ln):
            cur = ln[2:] if ln.startswith("- ") else ln
        mp = PERSON_LABEL_RE.match(ln) or re.match(r"^-\s+(?P<val>\[PERSON_\d+\].*)$", ln)
        if mp and cur:
            e = events.get(best_match(cur, list(events)) or "")
            val = mp.group("val") if "val" in mp.groupdict() else ""
            role = re.sub(r"^\[PERSON_\d+\]\s*[|\-–]?\s*", "", val).strip()
            if e is not None and val:
                e["speaker_count"] += 1
                if role:
                    e["speaker_roles"].append(role)
    for e in events.values():
        e["pages"] = sorted(e["pages"])
    # Deduplikasi event pada tanggal yang sama di dokumen yang sama
    # (termasuk DOC_10 beda judul isi ToR vs rundown: Creative AI / Grow with GPT)
    merged: list[dict] = []
    for e in events.values():
        dup = next(
            (
                m
                for m in merged
                if e["date_iso"]
                and m["date_iso"] == e["date_iso"]
                and (
                    norm_title(e["event_title"]) in norm_title(m["event_title"])
                    or norm_title(m["event_title"]) in norm_title(e["event_title"])
                    or (e["format_clean"] == "unknown" or m["format_clean"] == "unknown")
                    and (
                        best_match(e["event_title"], [m["event_title"]], 0.45) is not None
                        or (
                            len(set(norm_title(e["event_title"]).split()) & set(norm_title(m["event_title"]).split())) >= 2
                        )
                    )
                )
            ),
            None,
        )
        if dup is None:
            merged.append(e)
            continue
        if len(e["event_title"]) > len(dup["event_title"]) and (dup["format_clean"] == "unknown" or e["format_clean"] != "unknown"):
            dup["event_title"] = e["event_title"]
        for k in ("time_start", "time_end", "location_mode", "format_raw"):
            if not dup.get(k) and e.get(k):
                dup[k] = e[k]
        if dup["format_clean"] == "unknown" and e["format_clean"] != "unknown":
            dup["format_clean"] = e["format_clean"]
        dup["pages"] = sorted(set(dup["pages"]) | set(e["pages"]))
        dup["speaker_count"] = max(dup["speaker_count"], e["speaker_count"])
        if len(e["speaker_roles"]) > len(dup["speaker_roles"]):
            dup["speaker_roles"] = e["speaker_roles"]
    return merged


def fill_event_location_from_tables(events: list[dict], tables: list[dict]) -> None:
    """Isi location_mode='online' dari tabel Link Zoom (yang tidak masuk ke lines naratif)."""
    zoom_titles: list[str] = []
    for t in tables:
        hdr = [c.lower() for c in (t.get("header") or [])]
        if any("zoom" in h for h in hdr):
            for r in t.get("rows", []):
                if r and r[0]:
                    zoom_titles.append(r[0])
    for e in events:
        if e.get("location_mode"):
            continue
        if zoom_titles and best_match(e["event_title"], zoom_titles, 0.72):
            e["location_mode"] = "online"
        elif e.get("format_clean") == "AI Clinic":
            e["location_mode"] = "offline"
        elif e.get("format_clean") in {"Webinar", "Panel Discussion"}:
            e["location_mode"] = "online"


def link_m1_events(events: list[dict], xlsx: Path = M1_EVENT_XLSX) -> None:
    """Tautkan event ToR ke Event ID M1 lewat kemiripan nama, dengan fallback tanggal unik."""
    try:
        import pandas as pd

        master = pd.read_excel(xlsx, sheet_name="01_Event_Master")
    except Exception:
        return
    names = dict(zip(master["Event Name"], master["Event ID"]))
    date_groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for _, r in master.iterrows():
        dt = pd.to_datetime(r["Event Date"]).strftime("%Y-%m-%d")
        date_groups[dt].append((str(r["Event ID"]), str(r["Event Name"])))

    for e in events:
        m = best_match(e["event_title"], list(names), 0.72)
        if m:
            e["m1_event_id"] = names[m]
            continue
        dt = e.get("date_iso")
        if dt and len(date_groups.get(dt, [])) == 1:
            e["m1_event_id"] = date_groups[dt][0][0]
        else:
            e["m1_event_id"] = None


def render_event(e: dict) -> str:
    parts = [f'Event: {e["event_title"]}']
    for k, lab in [("date_text", "Tanggal"), ("format_clean", "Format"), ("location_mode", "Lokasi")]:
        if e.get(k) and e[k] != "unknown":
            parts.append(f"{lab}: {e[k]}")
    if e.get("time_start"):
        parts.append(f'Waktu: {e["time_start"]}-{e.get("time_end") or "?"} WIB')
    if e.get("speaker_roles"):
        parts.append("Narasumber (peran): " + "; ".join(e["speaker_roles"]))
    if e.get("m1_event_id"):
        parts.append(f'M1 event_id: {e["m1_event_id"]}')
    return " | ".join(parts)



# --------------------------------------------------------------------------------------
# 6. Parsing satu PDF -> halaman, tabel logis, baris fisik, blok
# --------------------------------------------------------------------------------------
def _caption_above(page, top: float) -> str:
    if top < 24:
        return ""
    try:
        txt = page.crop((0, max(top - 48, 0), page.width, top)).extract_text() or ""
    except Exception:
        return ""
    ls = [normalize_text(x) for x in txt.split("\n")]
    ls = [x for x in ls if x and x not in RUNNING_HEADERS]
    return " ".join(ls[-2:])[:200]


@dataclass
class ParsedDoc:
    name: str
    meta: dict
    total_pages: int
    page_words: dict[int, int] = field(default_factory=dict)
    page_tables: Counter = field(default_factory=Counter)
    lines: list[Line] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)


def parse_pdf(pdf_path: Path) -> ParsedDoc:
    import pdfplumber

    meta = DOC_META[pdf_path.name]
    raw_tables: list[dict] = []
    all_lines: list[Line] = []
    with pdfplumber.open(pdf_path) as pdf:
        doc = ParsedDoc(pdf_path.name, meta, len(pdf.pages))
        for pno, page in enumerate(pdf.pages, start=1):
            found = page.find_tables()
            boxes = [t.bbox for t in found]
            for t in found:
                raw_tables.append(dict(page=pno, top=t.bbox[1], rows=t.extract(), caption=_caption_above(page, t.bbox[1])))
            doc.page_tables[pno] = len(found)
            doc.page_words[pno] = len((page.extract_text() or "").split())
            all_lines += extract_lines(page, pno, boxes)
    doc.lines = all_lines
    doc.tables = stitch_tables(raw_tables)
    sizes = Counter()
    for ln in all_lines:
        sizes[round(ln.size, 1)] += len(ln.text)
    body = sizes.most_common(1)[0][0] if sizes else 11.0
    doc.blocks = lines_to_blocks(all_lines, body)
    return doc


# --------------------------------------------------------------------------------------
# 7. VLM untuk slide gambar (DOC_03). Cache-first agar notebook reproducible tanpa API key.
# --------------------------------------------------------------------------------------
VLM_PROMPT = (
    "Transkripsikan slide ini ke Bahasa Indonesia/Inggris sesuai teks aslinya. Balas JSON: "
    '{"title": str, "narrative": str (paragraf utuh, tanpa mengarang), "facts": [{"key": str, "value": str}]}. '
    "Jangan menambah informasi yang tidak tertulis di slide; abaikan logo dan dekorasi."
)


def load_vlm_slides(cache: Path = VLM_CACHE, pdf_path: Path | None = None, force: bool = False) -> list[dict]:
    """Baca hasil transkripsi VLM dari cache; bila tidak ada & GEMINI_API_KEY tersedia, panggil Gemini."""
    if cache.exists() and not force:
        return json.loads(cache.read_text(encoding="utf-8"))["slides"]
    import os

    key = os.environ.get("GEMINI_API_KEY")
    if not key or pdf_path is None:
        raise RuntimeError("vlm_cache tidak ada dan GEMINI_API_KEY belum diset (simpan di .env, jangan di-commit).")
    import pymupdf
    from google import genai  # pip install google-genai

    client = genai.Client(api_key=key)
    slides = []
    for i, pg in enumerate(pymupdf.open(pdf_path), start=1):
        png = pg.get_pixmap(dpi=110).tobytes("png")
        r = client.models.generate_content(
            model=os.environ.get("VLM_MODEL", "gemini-2.5-flash"),
            contents=[genai.types.Part.from_bytes(data=png, mime_type="image/png"), VLM_PROMPT],
            config={"response_mime_type": "application/json", "temperature": 0},
        )
        d = json.loads(r.text)
        d.update(page=i, provenance={"method": "gemini_vlm", "model": os.environ.get("VLM_MODEL", "gemini-2.5-flash")})
        slides.append(d)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"slides": slides}, ensure_ascii=False, indent=2), encoding="utf-8")
    return slides


# --------------------------------------------------------------------------------------
# 8. Chunking
# --------------------------------------------------------------------------------------
def _wc(s: str) -> int:
    return len(s.split())


def _clean_table_caption(cap: str) -> str:
    """Bersihkan caption tabel dari potongan kalimat prosa; ekstrak judul bernomor bila ada."""
    s = re.sub(r"\s+Aspek Deskripsi$", "", (cap or "").strip(), flags=re.I).strip()
    s = re.sub(r"^RUNDOWN ACARA\s+", "", s).strip()
    if not s:
        return ""
    m = re.search(r"(?:^|[.!?\"”]\s+)((?:\d+|[A-Z])\.\s+[A-Z0-9].{2,100})$", s)
    if m:
        return m.group(1).strip()
    if s[0].islower() or s.startswith("- ") or (s.endswith((".", "”", '"')) and _wc(s) > 7):
        return ""
    return s


def chunk_narrative(blocks: list[Block]) -> list[dict]:
    """Paragraf per section; heading menempel ke isi; potong di batas blok saat > MAX_CHUNK_WORDS."""
    # Buang orphan heading kosong yang langsung diikuti heading lain (atau di akhir) tanpa isi di antaranya
    blocks = [
        b for i, b in enumerate(blocks)
        if b.kind != "heading" or (i + 1 < len(blocks) and blocks[i + 1].kind != "heading")
    ]
    out: list[dict] = []
    cur: dict | None = None

    def start(b: Block) -> dict:
        return dict(section_path=b.section_path, section_title=(b.section_path.split(" > ")[-1] if b.section_path else ""),
                    page_start=b.page, page_end=b.page, parts=[], words=0)

    def flush():
        nonlocal cur
        if cur and cur["parts"]:
            out.append(cur)
        cur = None

    for b in blocks:
        w = _wc(b.text)
        if cur is None:
            cur = start(b)
        elif b.kind == "heading" and cur["words"] >= MIN_CHUNK_WORDS:
            flush(); cur = start(b)
        elif cur["words"] + w > MAX_CHUNK_WORDS and cur["words"] >= MIN_CHUNK_WORDS and not cur["parts"][-1].startswith("## "):
            flush(); cur = start(b)
        cur["parts"].append(b.text if b.kind != "heading" else f"## {b.text}")
        cur["words"] += w
        cur["page_end"] = b.page
        if b.kind == "heading":
            cur["section_title"] = b.text
            cur["section_path"] = b.section_path
    flush()
    # chunk yang terlalu pendek digabung ke tetangganya
    merged: list[dict] = []
    for c in out:
        if merged and c["words"] < MIN_CHUNK_WORDS and merged[-1]["words"] + c["words"] <= MAX_CHUNK_WORDS * 1.3:
            merged[-1]["parts"] += c["parts"]; merged[-1]["words"] += c["words"]; merged[-1]["page_end"] = c["page_end"]
        else:
            merged.append(c)
    return [c for c in merged if any(not p.startswith("## ") for p in c["parts"])]


_QA_RE = re.compile(r"^(?P<n>\d+)\.\s+(?P<q>.+?\?)\s+(?P<a>\S.*)$", re.S)


def split_faq(blocks: list[Block]) -> tuple[list[dict], list[Block]]:
    """Pasangkan heading pertanyaan ('1. ...?') dengan blok jawaban di bawahnya."""
    qa, rest = [], []
    qh_re = re.compile(r"^(?P<n>\d+)\.\s+(?P<q>.+?\?)\s*$")
    i = 0
    while i < len(blocks):
        b = blocks[i]
        m = _QA_RE.match(b.text) if b.kind in {"bullet", "para"} else None
        if m and len(m.group("q")) < 200:
            qa.append(dict(n=int(m.group("n")), q=m.group("q"), a=m.group("a"), page=b.page,
                           section_path=b.section_path))
            i += 1
            continue
        mh = qh_re.match(b.text) if b.kind == "heading" else None
        if mh:
            ans_parts = []
            j = i + 1
            while j < len(blocks) and blocks[j].kind != "heading":
                ans_parts.append(blocks[j].text)
                j += 1
            if ans_parts:
                qa.append(dict(n=int(mh.group("n")), q=mh.group("q"), a=" ".join(ans_parts), page=b.page,
                               section_path=b.section_path))
                i = j
                continue
        rest.append(b)
        i += 1
    return qa, rest


METRIC_IDS = {"digital talent yang telah dihasilkan": "digital_talent", "talenta tersertifikasi": "certified_talent",
              "total tema kegiatan": "themes_or_events", "cakupan wilayah": "cities"}


# --------------------------------------------------------------------------------------
# 9. Orkestrasi end-to-end
# --------------------------------------------------------------------------------------
def run(out_dir: Path = OUT_DIR, write: bool = True, use_m1_link: bool = True) -> dict:
    pdfs = sorted(CORPUS_DIR.glob("*.pdf"))
    unknown = [p.name for p in pdfs if p.name not in DOC_META]
    if unknown:
        raise ValueError(f"PDF belum terdaftar di DOC_META: {unknown}")

    parsed: dict[str, ParsedDoc] = {}
    for p in pdfs:
        if DOC_META[p.name].get("extraction") == "vlm":
            continue
        parsed[p.name] = parse_pdf(p)
    vlm_name = next(n for n, m in DOC_META.items() if m.get("extraction") == "vlm")
    slides = load_vlm_slides(pdf_path=CORPUS_DIR / vlm_name)

    # --- pass 1: kumpulkan nama orang lintas dokumen -> registry pseudonim konsisten
    texts = [(d.meta["doc_id"], ln.page, ln.text) for d in parsed.values() for ln in d.lines]
    by_page: dict[tuple[str, int], list[str]] = defaultdict(list)
    for i, p, t in texts:
        by_page[(i, p)].append(t)
    people, review = collect_people([(i, p, "\n".join(ts)) for (i, p), ts in sorted(by_page.items())])
    registry = PersonRegistry()
    for pe in people:
        registry.register(pe["name"])

    chunks: list[dict] = []
    audit: list[dict] = []
    pii_by_doc: dict[str, Counter] = defaultdict(Counter)
    pii_by_page: dict[tuple[str, int], Counter] = defaultdict(Counter)
    all_events: list[dict] = []
    seq: Counter = Counter()
    seen_texts: set[tuple[str, str, str]] = set()

    def red(doc_id: str, page: int, s: str) -> str:
        s2, c = redact_pii(s, registry)
        pii_by_doc[doc_id].update(c)
        pii_by_page[(doc_id, page)].update(c)
        return s2

    def emit(d_meta: dict, name: str, rtype: str, page_start: int, page_end: int, section_title: str,
             section_path: str, text: str, **extra) -> None:
        doc_id = d_meta["doc_id"]
        norm_key = (doc_id, rtype, " ".join(text.split()).lower())
        if norm_key in seen_texts:
            return  # buang exact duplicate chunk di dokumen yang sama
        seen_texts.add(norm_key)
        sec_clean = (section_title or "").strip() or f"{d_meta['doc_type']} hal.{page_start}"
        seq[(doc_id, rtype)] += 1
        cid = f"{doc_id}-{rtype}-{seq[(doc_id, rtype)]:03d}"
        first_ln = text.lstrip().splitlines()[0].strip() if text.strip() else ""
        first_plain = re.sub(r"^#+\s*", "", first_ln).strip()
        if first_plain.lower() == sec_clean.lower():
            embed_text = f"[{d_meta['doc_type']}] {text}"
        else:
            embed_text = f"[{d_meta['doc_type']}] {sec_clean}\n{text}"
        chunks.append(dict(
            chunk_id=cid, doc_id=doc_id, doc_name=name, doc_type=d_meta["doc_type"], version=d_meta["version"],
            canonical=d_meta["canonical"], record_type=rtype, page_start=page_start, page_end=page_end,
            section_title=sec_clean, section_path=section_path or sec_clean, text=text, embed_text=embed_text,
            word_count=_wc(text), pii_redacted=True, **extra))

    for name, d in parsed.items():
        m, doc_id = d.meta, d.meta["doc_id"]
        # --- teks naratif
        red_blocks = [Block(b.kind, red(doc_id, b.page, b.text), b.page, b.section_path, b.level, b.top) for b in d.blocks]
        red_blocks = [Block(b.kind, b.text, b.page, red(doc_id, b.page, b.section_path), b.level, b.top) for b in red_blocks]
        heading_blocks = [b for b in red_blocks if b.kind == "heading" and b.text.lower() != "aspek deskripsi"]
        if m["doc_type"] == "faq":
            qa, red_blocks = split_faq(red_blocks)
            for q in qa:
                sec = q["section_path"].split(" > ")[-1] if q["section_path"] else ""
                emit(m, name, "qa", q["page"], q["page"], sec, q["section_path"],
                     f'Pertanyaan: {q["q"]}\nJawaban: {q["a"]}', question=q["q"], qa_no=q["n"])
        for c in chunk_narrative(red_blocks):
            emit(m, name, "narrative", c["page_start"], c["page_end"], c["section_title"], c["section_path"],
                 "\n".join(c["parts"]))
        # --- tabel (sudah di-stitch) -> 1 baris = 1 chunk (rundown: 1 tabel = 1 chunk)
        for t in d.tables:
            cap_raw = red(doc_id, t["page_start"], t["caption"])
            cap_clean = _clean_table_caption(cap_raw)
            t_pos = (t["page_start"], t.get("top_start", 0.0))
            nearest_h = next((b for b in reversed(heading_blocks) if (b.page, b.top) < t_pos), None)
            rows = [red(doc_id, t["page_start"], r) for r in render_table_rows(t)]
            hdr = [red(doc_id, t["page_start"], h) for h in (t["header"] or [])]
            if t["kind"] == "rundown":
                r_title = cap_clean or (nearest_h.text if nearest_h else "")
                r_path = cap_clean or (nearest_h.section_path if nearest_h else "")
                emit(m, name, "table_rundown", t["page_start"], t["page_end"], r_title, r_path, "\n".join(rows),
                     table_kind="rundown", n_rows=len(rows))
                continue
            sec_title = (nearest_h.text if nearest_h else "") or cap_clean or (hdr[0] if hdr else "Tabel")
            sec_path = (nearest_h.section_path if nearest_h else "") or sec_title
            for r_text, r_raw in zip(rows, t["rows"]):
                extra = dict(table_kind=t["kind"], header=hdr)
                rtype = "kv_fact" if t["kind"] == "kv_table" else "table_row"
                if t["kind"] == "kv_table":
                    extra.update(key=red(doc_id, t["page_start"], r_raw[0]), value=red(doc_id, t["page_start"], r_raw[1]))
                    mid = METRIC_IDS.get(r_raw[0].lower())
                    if mid:
                        extra["metric_id"] = mid
                emit(m, name, rtype, t["page_start"], t["page_end"], sec_title, sec_path, r_text, **extra)
        # --- key-value event (hanya ToR)
        if m["doc_type"] == "tor":
            rl = [(ln.page, red(doc_id, ln.page, ln.text)) for ln in d.lines]
            evs = extract_events(doc_id, rl)
            fill_event_location_from_tables(evs, d.tables)
            if use_m1_link:
                link_m1_events(evs)
            for e in evs:
                e["doc_name"], e["source_tor"] = name, m.get("source_tor")
                all_events.append(e)
                emit(m, name, "kv_event", e["pages"][0], e["pages"][-1], e["event_title"], "",
                     render_event(e), event=e)
        # --- audit per halaman
        for pno in range(1, d.total_pages + 1):
            c = pii_by_page.get((doc_id, pno), Counter())
            audit.append(dict(doc_id=doc_id, doc_name=name, doc_type=m["doc_type"], version=m["version"],
                              canonical=m["canonical"], method="pdfplumber", page=pno, words=d.page_words[pno],
                              low_text=d.page_words[pno] < LOW_TEXT_THRESHOLD, n_tables=d.page_tables[pno],
                              pii=json.dumps(dict(c), ensure_ascii=False)))

    # --- DOC_03 (VLM)
    vm = DOC_META[vlm_name]
    for s in slides:
        pno = s["page"]
        narr = red(vm["doc_id"], pno, s.get("narrative", ""))
        if narr.strip():
            emit(vm, vlm_name, "vlm_slide", pno, pno, s.get("title", f"Slide {pno}"), s.get("title", ""),
                 narr, extraction="vlm", provenance=s.get("provenance", {}))
        for f in s.get("facts", []):
            k, v = red(vm["doc_id"], pno, f["key"]), red(vm["doc_id"], pno, f["value"])
            emit(vm, vlm_name, "kv_fact", pno, pno, s.get("title", f"Slide {pno}"), s.get("title", ""),
                 f"{k}: {v}", key=k, value=v, metric_id=f.get("metric_id"), extraction="vlm",
                 provenance=s.get("provenance", {}))
        audit.append(dict(doc_id=vm["doc_id"], doc_name=vlm_name, doc_type=vm["doc_type"], version=vm["version"],
                          canonical=vm["canonical"], method="vlm", page=pno, words=_wc(s.get("narrative", "")),
                          low_text=False, n_tables=0,
                          pii=json.dumps(dict(pii_by_page.get((vm["doc_id"], pno), {})))))

    conflicts = find_metric_conflicts(chunks)
    # Resolusi manual untuk 3 entri ambigu di review_queue (semua bukan nama orang pribadi)
    REVIEW_RESOLUTIONS = {
        ("DOC_07", 7, "D****** T***** A* C****** B**** Y*** B*** S******"): "resolved_not_pii: judul event, bukan nama orang",
        ("DOC_07", 7, "G***** S****"): "resolved_not_pii: nama program/organisasi (Garuda Spark)",
        ("DOC_10", 5, "N***** A*"): "resolved_not_pii: nama organisasi (Nortis AI)",
    }
    for item in review:
        item["resolution"] = REVIEW_RESOLUTIONS.get(
            (item["doc_id"], item["page"], item["preview"]), "pending_manual_review"
        )
    pii_report = dict(
        policy="typed placeholders; nilai asli tidak disimpan; nama orang -> [PERSON_nn] konsisten lintas dokumen",
        totals={k: sum(c[k] for c in pii_by_doc.values()) for k in {k for c in pii_by_doc.values() for k in c}},
        per_doc={k: dict(v) for k, v in pii_by_doc.items()},
        persons_registered=len(set(registry.names.values())),
        review_queue=review,
    )
    result = dict(chunks=chunks, events=all_events, audit=audit, pii=pii_report, conflicts=conflicts)
    problems = validate_corpus(chunks)
    result["problems"] = problems
    result["manifest"] = build_manifest(chunks, audit, conflicts)
    if write:
        write_outputs(result, out_dir)
    return result


def find_metric_conflicts(chunks: list[dict]) -> list[dict]:
    seen: dict[str, dict[str, str]] = defaultdict(dict)
    for c in chunks:
        if c.get("metric_id"):
            seen[c["metric_id"]][f'{c["doc_id"]}({c["version"]})'] = c["value"]
    return [dict(metric=k, values=v) for k, v in seen.items() if len(set(v.values())) > 1]


def validate_corpus(chunks: list[dict]) -> list[str]:
    probs, ids = [], set()
    req = ["chunk_id", "doc_id", "doc_name", "doc_type", "record_type", "page_start", "text", "section_title"]
    for c in chunks:
        if any(k not in c for k in req):
            probs.append(f"{c.get('chunk_id')}: metadata kurang")
        if c["chunk_id"] in ids:
            probs.append(f"{c['chunk_id']}: ID duplikat")
        ids.add(c["chunk_id"])
        if not c["text"].strip():
            probs.append(f"{c['chunk_id']}: teks kosong")
        if c["word_count"] > MAX_CHUNK_WORDS * 2 and c["record_type"] != "table_rundown":
            probs.append(f"{c['chunk_id']}: terlalu panjang ({c['word_count']} kata)")
        res = pii_residue(c["text"])
        if res:
            probs.append(f"{c['chunk_id']}: sisa PII {res}")
    return probs


def build_manifest(chunks: list[dict], audit: list[dict], conflicts: list[dict]) -> dict:
    h = hashlib.sha1("\n".join(c["chunk_id"] + c["text"] for c in chunks).encode("utf-8")).hexdigest()[:12]
    return dict(index_version=h, n_chunks=len(chunks),
                by_record_type=dict(Counter(c["record_type"] for c in chunks)),
                by_doc=dict(Counter(c["doc_id"] for c in chunks)),
                canonical_company_profile="DOC_09 (text_summary); DOC_03 (visual_slide) dibaca via VLM dan ditandai non-kanonik",
                version_conflict_policy="Gunakan DOC_09 sebagai angka kanonik utama; tampilkan angka DOC_03 sebagai pembanding bila user menanyakan total/capaian/konflik versi.",
                version_conflicts=conflicts, max_chunk_words=MAX_CHUNK_WORDS, min_chunk_words=MIN_CHUNK_WORDS)


def write_outputs(res: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "corpus_chunks.jsonl").open("w", encoding="utf-8") as f:
        for c in res["chunks"]:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    (out_dir / "corpus_events_kv.json").write_text(
        json.dumps(res["events"], ensure_ascii=False, indent=2, default=list), encoding="utf-8")
    (out_dir / "pii_audit.json").write_text(json.dumps(res["pii"], ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "corpus_manifest.json").write_text(json.dumps(res["manifest"], ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "ingestion_audit.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res["audit"][0]))
        w.writeheader(); w.writerows(res["audit"])


if __name__ == "__main__":
    r = run()
    print(json.dumps(r["manifest"], ensure_ascii=False, indent=2))
    print("PROBLEMS:", r["problems"] or "none")
