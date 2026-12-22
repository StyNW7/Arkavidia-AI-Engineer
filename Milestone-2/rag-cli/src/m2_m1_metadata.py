"""Milestone 2 - Export & Load Structured Metadata Model M1 untuk Tool Harness.

Menghasilkan `data/processed/m1_model_metadata.json` agar harness (mapping, chart tool,
validator, & prompt) membaca kontrak fitur, enum kategori, cutoff, serta katalog grafik
M1 secara dinamis dari artefak asli (bukan hardcode).
"""
from __future__ import annotations

import json
import os
import sys
import warnings
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
_m1_dir_env = os.environ.get("M1_DIR", "").strip()
M1_ROOT = Path(_m1_dir_env) if _m1_dir_env else (ROOT.parent / "path-project-Milestone1")
M1_SRC = M1_ROOT / "src" if (M1_ROOT / "src").is_dir() else M1_ROOT
M1_ARTIFACTS = M1_ROOT / "artifacts" if (M1_ROOT / "artifacts").is_dir() else M1_ROOT
M1_BUNDLE = M1_ARTIFACTS / "tpp_catboost_pipeline.pkl"
M1_DATA = (
    M1_ROOT / "data" / "Participants of Telkom AI Connect Events (Syhthesized).xlsx"
    if (M1_ROOT / "data" / "Participants of Telkom AI Connect Events (Syhthesized).xlsx").is_file()
    else M1_ROOT / "Participants of Telkom AI Connect Events (Syhthesized).xlsx"
)
M1_Q3_REF = M1_ARTIFACTS / "q3_scoring_results.csv"
META_OUT = ROOT / "data" / "processed" / "m1_model_metadata.json"

STATIC_CHART_CATALOG = {
    "shap": {
        "file": "catboost_feature_importance_shap.png",
        "title": "Feature Importance (SHAP) — Model M1 C_Pruned_6TPP",
        "description": "Kontribusi fitur utama model CatBoost 5-seed terhadap skor Audience Fit.",
    },
    "correlation": {
        "file": "feature_correlation_heatmap.png",
        "title": "Feature Correlation Heatmap — Panel Pra-Event M1",
        "description": "Korelasi antar 29 fitur numerik panel pra-event (cutoff H-7).",
    },
    "scatter_k35": {
        "file": "scatter_raw_vs_classification_k35.png",
        "title": "Scatter Skor vs Klasifikasi (Kuota K=35)",
        "description": "Perbandingan skor probabilitas mentah vs cut-off kuota undangan K=35.",
    },
    "scatter_raw": {
        "file": "scatter_raw_vs_classification.png",
        "title": "Scatter Skor Mentah vs Klasifikasi",
        "description": "Distribusi skor Audience Fit terhadap label registrasi aktual Q3 2026.",
    },
}

UNSUPPORTED_ATTRIBUTES = [
    "profesi / pekerjaan",
    "jabatan / level senioritas",
    "gaji / penghasilan",
    "sertifikasi eksternal (mis. Kubernetes, AWS, GCP)",
    "status kehadiran aktual (data hanya mencatat registrasi)",
]


def export_m1_metadata(out_path: Path = META_OUT) -> dict[str, Any]:
    if str(M1_SRC) not in sys.path:
        sys.path.insert(0, str(M1_SRC))
    import pipeline_utils as pu

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bundle = joblib.load(M1_BUNDLE)
    events_raw, regs_raw = pu.load_excel_dataset(M1_DATA)
    events, regs = pu.clean_events_and_regs(events_raw, regs_raw)

    # Reproducibility check
    panel, _ = pu.build_pre_event_panel(events, regs, cutoff_days=7)
    panel = pu.add_stateless_features(panel, events, regs)
    q3 = panel[panel["quarter"] == "Q3 2026"].reset_index(drop=True)
    fe_out = bundle["fe"].transform(q3).reset_index(drop=True)
    q3_fe = pd.concat([q3, fe_out], axis=1)
    q3_fe = q3_fe.loc[:, ~q3_fe.columns.duplicated()]
    X = bundle["pre"].transform(q3_fe[bundle["num_cols"] + bundle["cat_cols"]])
    q3_fe["pred"] = np.mean([m.predict_proba(X)[:, 1] for m in bundle["models"]], axis=0)
    ref = pd.read_csv(M1_Q3_REF)
    merged = q3_fe[["event_id", "user_id", "pred"]].merge(ref[["event_id", "user_id", "score_prod"]], on=["event_id", "user_id"])
    max_diff = float(np.abs(merged["pred"] - merged["score_prod"]).max())

    static_charts: dict[str, dict[str, Any]] = {
        key: dict(info) for key, info in STATIC_CHART_CATALOG.items()
    }

    meta: dict[str, Any] = {
        "model_id": f"C_Pruned_6TPP_5seed_CatBoost ({M1_BUNDLE.name})",
        "n_ensemble_models": len(bundle["models"]),
        "observation_cutoff_days": 7,
        "dataset_summary": {
            "total_events": int(len(events)),
            "total_registrations": int(len(regs)),
            "unique_synthetic_users": int(regs["user_id"].nunique()),
            "last_event_date": str(events["event_date"].max().date()),
            "last_events": [
                {
                    "event_id": str(r["event_id"]),
                    "event_date": str(r["event_date"].date()),
                    "format_clean": str(r["format_clean"]),
                }
                for _, r in events.sort_values("event_date").tail(2).iterrows()
            ],
            "synthetic_disclaimer": "Seluruh identitas kandidat (G0001 dst.) bersifat sintetis.",
        },
        "feature_contract": {
            "num_cols": list(bundle["num_cols"]),
            "cat_cols": list(bundle["cat_cols"]),
            "n_num_cols": len(bundle["num_cols"]),
            "n_cat_cols": len(bundle["cat_cols"]),
            "supported_formats": sorted(events["format_clean"].dropna().unique().tolist()),
            "supported_regions": sorted(regs["region_group"].dropna().unique().tolist()),
            "unsupported_attributes": UNSUPPORTED_ATTRIBUTES,
        },
        "reproducibility": {
            "q3_holdout_rows": int(len(merged)),
            "max_abs_diff_vs_m1": max_diff,
        },
        "static_charts": static_charts,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return _resolve_static_charts(meta)


def _resolve_static_charts(meta: dict[str, Any]) -> dict[str, Any]:
    env_dir = os.environ.get("M1_DIR", "").strip()
    m1_dir = Path(env_dir) if env_dir else M1_ROOT
    search_dirs = [M1_ARTIFACTS, m1_dir, m1_dir / "artifacts", m1_dir / "data"]
    for info in meta.get("static_charts", {}).values():
        fname = info.get("file")
        if not fname:
            continue
        found = next((d / fname for d in search_dirs if (d / fname).is_file()), None)
        p = found if found is not None else (M1_ARTIFACTS / fname)
        info["path"] = str(p)
        info["exists"] = p.is_file()
    return meta


def load_m1_metadata(path: Path = META_OUT) -> dict[str, Any]:
    if path.exists():
        return _resolve_static_charts(json.loads(path.read_text(encoding="utf-8")))
    return export_m1_metadata(path)


if __name__ == "__main__":
    m = export_m1_metadata()
    print(json.dumps({k: v for k, v in m.items() if k != "feature_contract"}, ensure_ascii=False, indent=2))
    print("Formats:", m["feature_contract"]["supported_formats"])
    print("Regions:", m["feature_contract"]["supported_regions"])
