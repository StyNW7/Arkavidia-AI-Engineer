"""Milestone 2 - Tooling Grafik Hasil Model M1 (Dual Output: ASCII terminal + PNG matplotlib).

Dipanggil langsung oleh Fast-Path Gate saat end-user meminta grafik/visualisasi hasil M1
(tanpa harus lewat RAG retrieval -> TTFT ultra-cepat).

Jenis grafik yang didukung:
  1. `top_n`       : Grafik batang Top-N kandidat sintetis hasil scoring M1 (ASCII + PNG)
  2. `dist`        : Histogram distribusi skor seluruh kandidat M1 (ASCII + PNG)
  3. `region`      : Rata-rata skor & jumlah kandidat per region_group (ASCII + PNG)
  4. `shap`        : Artefak statis M1 `catboost_feature_importance_shap.png`
  5. `correlation` : Artefak statis M1 `feature_correlation_heatmap.png`
  6. `scatter_k35` : Artefak statis M1 `scatter_raw_vs_classification_k35.png`
"""
from __future__ import annotations

import re
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import m2_m1_metadata as M1Meta
import m2_pipeline as P

ROOT = Path(__file__).resolve().parent.parent
CHARTS_DIR = ROOT / "artifacts" / "charts"
HIST_BIN_EDGES = [0.0, 0.2, 0.35, 0.45, 0.55, 1.0]

CHART_REQUEST_RE = re.compile(
    r"\b(grafik|chart|plot|visualisasi|diagram|histogram|bar\s*chart|scatter|heatmap|shap|feature\s+importance|distribusi\s+skor)\b",
    re.I,
)


@dataclass
class ChartToolResult:
    chart_kind: str
    ascii_output: str
    png_path: str | None
    summary: str
    latency_ms: float


def parse_top_n(query: str, default: int = 10) -> int:
    m = re.search(r"\btop[\s-]*(\d+)\b", query, re.I)
    val = int(m.group(1)) if m else default
    return max(1, min(30, val))


def detect_chart_kind(query: str) -> str:
    q = query.lower()
    if re.search(r"\b(shap|feature\s+importance|fitur\s+terpenting|kontribusi\s+fitur)\b", q):
        return "shap"
    if re.search(r"\b(korelasi|correlation|heatmap)\b", q):
        return "correlation"
    if re.search(r"\b(scatter|k\s*=\s*35|kuota\s+35)\b", q):
        return "scatter_k35"
    if re.search(r"\b(distribusi|histogram|sebaran)\b", q):
        return "dist"
    if re.search(r"\b(region|wilayah|kota|daerah)\b", q) and re.search(r"\b(banding|per|sebaran|grafik|chart|plot)\b", q):
        return "region"
    return "top_n"


def _ascii_bar(items: list[tuple[str, float]], width: int = 28, title: str = "") -> str:
    if not items:
        return "(tidak ada data untuk digambarkan)"
    mx = max(v for _, v in items) or 1.0
    lines = [title, "-" * min(70, max(len(title), 48))] if title else []
    for label, val in items:
        n = int(round((val / mx) * width))
        bar = "█" * max(n, 1 if val > 0 else 0)
        lines.append(f"{label:<18} | {bar:<{width}} {val:.4f}")
    return "\n".join(lines)


def _save_bar_png(items: list[tuple[str, float]], title: str, xlabel: str, out_path: Path) -> str | None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        labels = [k for k, _ in items][::-1]
        vals = [v for _, v in items][::-1]
        fig, ax = plt.subplots(figsize=(8, max(3.5, 0.45 * len(labels) + 1.5)))
        bars = ax.barh(labels, vals, color="#2563eb", alpha=0.88)
        ax.set_xlabel(xlabel)
        ax.set_title(title)
        ax.set_xlim(0, max(vals) * 1.18 if vals else 1.0)
        ax.grid(axis="x", linestyle="--", alpha=0.4)
        for b, v in zip(bars, vals):
            ax.text(v + (max(vals) * 0.015), b.get_y() + b.get_height() / 2, f"{v:.4f}", va="center", fontsize=8)
        fig.tight_layout()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, dpi=140)
        plt.close(fig)
        return str(out_path)
    except Exception:
        return None


def _save_hist_png(scores: list[float], title: str, out_path: Path) -> str | None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(7.5, 4.0))
        ax.hist(scores, bins=HIST_BIN_EDGES, color="#16a34a", edgecolor="white", alpha=0.85)
        ax.set_xlabel("Skor Audience Fit M1")
        ax.set_ylabel("Jumlah Kandidat Sintetis")
        ax.set_title(title)
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        fig.tight_layout()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_path, dpi=140)
        plt.close(fig)
        return str(out_path)
    except Exception:
        return None


def run_chart_tool(
    query: str,
    scorer: P.M1ScoringCore,
    format_clean: str | None = None,
    region_filter: str | None = None,
    top_n: int | None = None,
) -> ChartToolResult:
    t0 = time.perf_counter()
    effective_top_n = parse_top_n(query, default=10) if top_n is None else max(1, min(30, top_n))
    kind = detect_chart_kind(query)
    meta = M1Meta.load_m1_metadata()

    # 1. Static M1 artifacts (SHAP / correlation / scatter K=35)
    if kind in meta.get("static_charts", {}):
        info = meta["static_charts"][kind]
        exists = info.get("exists", False)
        path_str = info["path"] if exists else None
        ascii_out = (
            f"📊 {info['title']}\n"
            f"- Deskripsi : {info['description']}\n"
            f"- Model M1  : {meta['model_id']}\n"
            f"- File PNG  : {path_str or '(belum ditemukan di artifacts M1)'}\n"
            f"- Data      : {meta['dataset_summary']['synthetic_disclaimer']}"
        )
        return ChartToolResult(kind, ascii_out, path_str, info["title"], round((time.perf_counter() - t0) * 1000, 1))

    # 2. Dynamic charts from M1 live scoring
    fmt = format_clean
    if fmt is None:
        for rx, val in P.FORMAT_MAP_RULES:
            if rx.search(query):
                fmt = val
                break
    fmt = fmt or "Workshop"

    reg = region_filter
    if reg is None:
        for rx, val in P.REGION_MAP_RULES:
            if rx.search(query):
                reg = val
                break

    score_top_n = 1000 if kind in ("dist", "region") else effective_top_n
    scoring = scorer.score_new_event(event_name=query, format_clean=fmt, region_filter=reg, top_n=score_top_n)
    cands = scoring.get("candidates", [])
    stamp = time.strftime("%Y%m%d_%H%M%S")

    if kind == "dist":
        scores = [c["score_m1"] for c in cands]
        edges = HIST_BIN_EDGES
        items = []
        for idx, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
            is_last = idx == len(edges) - 2
            cnt = sum((lo <= s <= hi) if is_last else (lo <= s < hi) for s in scores)
            items.append((f"{lo:.2f}–{hi:.2f}", float(cnt)))
        title = f"Distribusi Skor M1 ({fmt}{', ' + reg if reg else ''} | n={len(scores)} sintetis)"
        ascii_out = _ascii_bar(items, title=title)
        png = _save_hist_png(scores, title, CHARTS_DIR / f"m1_dist_{fmt.lower().replace(' ', '_')}_{stamp}.png")
    elif kind == "region":
        by_reg: dict[str, list[float]] = defaultdict(list)
        for c in cands:
            by_reg[c["region_group"]].append(c["score_m1"])
        items = sorted(
            [(f"{r[:14]} ({len(vs)})", sum(vs) / len(vs)) for r, vs in by_reg.items()],
            key=lambda x: -x[1],
        )
        title = f"Rata-rata Skor M1 per Region ({fmt} | sintetis)"
        ascii_out = _ascii_bar(items, title=title)
        png = _save_bar_png(items, title, "Rata-rata Skor M1", CHARTS_DIR / f"m1_region_{fmt.lower().replace(' ', '_')}_{stamp}.png")
    else:
        top = cands[:effective_top_n]
        items = [(f"#{c['rank']} {c['user_id']} ({c['region_group'][:7]})", c["score_m1"]) for c in top]
        title = f"Top-{len(top)} Kandidat Sintetis M1 ({fmt}{', ' + reg if reg else ''})"
        ascii_out = _ascii_bar(items, title=title)
        png = _save_bar_png(items, title, "Skor Audience Fit M1", CHARTS_DIR / f"m1_top{len(top)}_{fmt.lower().replace(' ', '_')}_{stamp}.png")

    summary = title
    if png:
        ascii_out += f"\n\n📁 Grafik PNG tersimpan di: {png}"
    else:
        warn = "Peringatan: ekspor grafik PNG gagal; menampilkan output ASCII saja."
        summary = f"{title} ({warn})"
        ascii_out += f"\n\n⚠️ {warn}"
    ascii_out += "\nCatatan: Data kandidat bersifat sintetis; skor M1 adalah prioritas relatif, bukan probabilitas hadir."
    return ChartToolResult(kind, ascii_out, png, summary, round((time.perf_counter() - t0) * 1000, 1))
