"""Artefak Milestone 1 yang dipakai ulang tanpa perubahan aturan.

Isi modul ini disalin dari notebook Milestone 1 v2.1 (AI_M1_Audience_Fit.ipynb):
pembaca workbook (Section 3a), penyeragaman format dan aturan duplikat (4b),
fungsi fitur `tokens`, `similarity`, `features` (6c), pembentukan pasangan (6d),
estimator XGBoost terpilih (9a), `ordered` (9b), metrik `measure` (8a), dan
`rank_audience` (14a). Rumus fitur, batas H-40, aturan seri, dan parameter
model TIDAK diubah. Satu-satunya tambahan adalah fungsi pembungkus
`prepare`, `build_bundle`, dan `replay_test` agar artefak dapat dibangun ulang
secara deterministik dari workbook yang sama.
"""
from __future__ import annotations

import hashlib
import json
import re

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

# ---- Konstanta protokol Milestone 1 (dibekukan) -------------------------------
DAYS = 40
K = 20
SEED = 42
INPUT_SHA = "f1ed3e4b26219fbdd4b914de2386de98684dae8ad7d546b97c35d96fd36b1b26"
SNAP_SHA = "e00e09dfca264ca40aa45ff9d89d8b4221a8552aa0b3525e4f6e9fbaec1ec6ad"
M1_PROTOCOL_SHA16 = "6e2bcb09c23041be"
M1_CHOICE = "Frekuensi"          # metode operasional pilihan validasi M1
M1_TRAINED = "XGBoost"           # model terlatih pilihan validasi M1
M1_TEST_HITS = {"Frekuensi": 50, "XGBoost": 45}   # temuan uji @20 pada laporan M1

FORMAT_MAP = {
    "Webinar / Digital Talks": "webinar",
    "Workshop": "workshop",
    "Hands-on Workshop": "workshop",
    "AI Clinic / Business Consultation": "clinic",
    "Panel Discussion / Talkshow": "panel",
    "Panel Discussion": "panel",
    "Learning Session": "learning",
}
BASIC = ["log_frequency", "log_recency"]
AFFINITY = ["same_format_count", "same_format_ratio", "title_similarity_max"]
FULL = BASIC + ["recent_90_count", "mean_lead_days"] + AFFINITY + ["target_format"]
FIELDS = {"Frekuensi": BASIC, "XGBoost": FULL}
SPLIT_OF_QUARTER = {"Q4 2025": "Latih", "Q1 2026": "Validasi", "Q3 2026": "Uji"}


def digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


# ---- Section 3a M1: pembaca workbook ------------------------------------------
def read_excel_source(path):
    """Baca workbook Excel asli menjadi struktur yang sama dengan salinan bawaan M1."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    master = list(wb["01_Event_Master"].values)
    assert master[0][:7] == ("Event ID", "Quarter", "Event Date", "Event Name", "Format",
                             "Participant Count", "Repeat Guests in Event")
    events, records, meta, groups = [], [], [], {}
    for r in master[1:]:
        if not r or r[0] is None:
            continue
        events.append([r[0], r[1], r[2].date().isoformat(), r[3], r[4], int(r[5]), int(r[6])])
    for ws in wb.worksheets:
        if ws.title == "01_Event_Master":
            continue
        rows = list(ws.values)
        assert rows[4][:5] == ("Nama Peserta", "Kontak Peserta", "Tanggal Daftar",
                               "Approval Status", "Lokasi Domain Peserta")
        eid = rows[0][0]
        meta.append([eid, ws.title.split("_")[0], rows[2][3].date().isoformat(), rows[1][0],
                     rows[2][1], rows[2][5] if len(rows[2]) > 5 else None])
        for r in rows[5:]:
            if not any(r[:5]):
                continue
            name, pid, reg_time, status, city = r[:5]
            key = groups.setdefault(name, len(groups)) if name else None
            records.append([eid, pid, reg_time.date().isoformat() if reg_time else None,
                            status, city, key])
    wb.close()
    return dict(events=events, records=records, meta=meta)


def load_source(path):
    """Baca workbook dan verifikasi dua sidik SHA-256 versi studi M1."""
    from pathlib import Path

    path = Path(path)
    file_sha = digest(path.read_bytes())
    parsed = read_excel_source(path)
    raw = json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).encode()
    snap_sha = digest(raw)
    if snap_sha != SNAP_SHA:
        raise ValueError("Data berbeda dari versi studi Milestone 1.")
    return parsed, dict(workbook_sha256=file_sha, workbook_matches_m1=file_sha == INPUT_SHA,
                        snapshot_sha256=snap_sha, snapshot_matches_m1=True)


# ---- Section 4a-4b M1: tabel, format, duplikat ----------------------------------
def prepare(source, days=DAYS):
    """Tabel acara dan pendaftaran unik persis seperti Section 4 M1.

    Mengembalikan (events, reg, domicile). `domicile` (kota domisili tercatat per ID)
    tidak dipakai model; hanya untuk tampilan cakupan lokasi pada Milestone 2.
    """
    events = pd.DataFrame(source["events"],
                          columns=["event", "quarter", "date", "title", "raw_format", "total", "repeat"])
    raw_reg = pd.DataFrame(source["records"],
                           columns=["event", "pid", "registered", "status", "city", "name_key"])
    events["fmt"] = events.raw_format.map(FORMAT_MAP)
    events["date"] = pd.to_datetime(events.date)
    events = events.sort_values(["date", "event"]).reset_index(drop=True)
    raw_reg["registered"] = pd.to_datetime(raw_reg.registered)
    assert not events.isna().any().any() and not raw_reg.isna().any().any()
    unique = raw_reg.sort_values(["registered", "event", "pid"]).drop_duplicates(["event", "pid"])
    reg = (unique.merge(events[["event", "date", "fmt", "title"]], validate="m:1")
           .drop(columns="name_key"))
    reg["lead"] = (reg.date - reg.registered).dt.days
    assert reg.lead.between(1, days - 1).all()
    domicile = (raw_reg.groupby("pid").city.agg(lambda s: s.mode().iloc[0])
                .rename("domicile").reset_index())
    return events, reg, domicile


# ---- Section 6c M1: fungsi fitur (dipakai ulang saat inference) -----------------
def tokens(title):
    """Kata bermakna pada judul: huruf kecil, alfanumerik, tanpa kata umum."""
    stop = set("ai connect digital talks workshop learning session panel discussion talkshow clinic "
               "the a an to of in for with and on how your you from by at into using what is it".split())
    return set(re.findall("[a-z0-9]+", str(title).lower())) - stop


def similarity(a, b):
    """Kemiripan Jaccard |A ∩ B| / |A ∪ B|, bernilai 0 bila keduanya kosong."""
    union = a | b
    return len(a & b) / len(union) if union else 0.


def features(history, event, date, fmt, title, days=40):
    """Hitung fitur setiap kandidat historis untuk satu acara sasaran (M1 Section 6c)."""
    date = pd.Timestamp(date).normalize()
    cutoff = date - pd.Timedelta(days=days)
    visible = (history.registered < cutoff) & (history.date < date) & history.event.ne(event)
    h = history.loc[visible].copy()
    if h.empty:
        return pd.DataFrame()
    assert not h.duplicated(["pid", "event"]).any()
    h["match"] = h.fmt.eq(fmt).astype(int)
    h["recent"] = h.registered.ge(cutoff - pd.Timedelta(days=90)).astype(int)
    words = tokens(title)
    h["overlap"] = h.title.map({s: similarity(words, tokens(s)) for s in h.title.unique()})
    x = h.groupby("pid", sort=True).agg(
        prior_count=("event", "nunique"),
        last=("registered", "max"),
        last_event=("date", "max"),
        recent_90_count=("recent", "sum"),
        mean_lead_days=("lead", "mean"),
        same_format_count=("match", "sum"),
        title_similarity_max=("overlap", "max"),
    ).reset_index()
    x["recency_days"] = (cutoff - x["last"]).dt.days
    x["same_format_ratio"] = x.same_format_count / x.prior_count
    x["log_frequency"] = np.log1p(x.prior_count)
    x["log_recency"] = np.log1p(x.recency_days)
    return x.assign(event=event, date=date, cutoff=cutoff, target_format=fmt)


# ---- Section 6d M1: pasangan kandidat-acara dan label ---------------------------
def construct(events, reg, days=DAYS):
    """Bangun seluruh pasangan kandidat-acara beserta label proxy (dengan uji kebocoran)."""
    parts, rows = [], []
    for e in events.itertuples():
        cut = e.date - pd.Timedelta(days=days)
        x = features(reg, e.event, e.date, e.fmt, e.title, days)
        h = reg.loc[(reg.registered < cut) & (reg.date < e.date)]
        pd.testing.assert_frame_equal(x, features(h, e.event, e.date, e.fmt, e.title, days))
        registered = reg.loc[reg.event.eq(e.event)]
        assert registered.registered.ge(cut).all()
        positives = 0
        if len(x):
            x["y"] = x.pid.isin(registered.pid).astype(int)
            x["split"] = SPLIT_OF_QUARTER[e.quarter]
            positives = int(x.y.sum())
            parts.append(x)
        rows.append([e.event, e.date, cut, SPLIT_OF_QUARTER[e.quarter], len(x), positives,
                     len(x) - positives, len(registered) - positives])
    pairs = pd.concat(parts, ignore_index=True)
    coverage = pd.DataFrame(rows, columns=["event", "date", "cutoff", "split", "n", "pos", "neg", "outside"])
    return pairs, coverage


# ---- Section 9a M1: estimator XGBoost terpilih -----------------------------------
def xgboost_pipeline():
    """Pipeline preprocessing + XGBClassifier dengan parameter identik M1."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from xgboost import XGBClassifier

    boost = dict(n_estimators=70, max_depth=2, learning_rate=.05, min_child_weight=2,
                 reg_lambda=3., tree_method="hist", random_state=SEED, n_jobs=1)
    nums = [c for c in FULL if c != "target_format"]
    prep = ColumnTransformer([
        ("num", Pipeline([("median", SimpleImputer(strategy="median")), ("z", StandardScaler())]), nums),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["target_format"]),
    ])
    model = XGBClassifier(objective="binary:logistic", eval_metric="logloss", **boost)
    return Pipeline([("prep", prep), ("model", model)])


# ---- Section 8a dan 9b M1: metrik dan pengurutan ---------------------------------
def measure(labels, k):
    """Metrik ranking satu acara: label 0/1 yang sudah diurutkan dari skor tertinggi."""
    y = np.asarray(labels, dtype=int)
    n, ke, m = len(y), min(k, len(y)), int(y.sum())
    hits = int(y[:ke].sum())
    weights = 1 / np.log2(np.arange(2, ke + 2))
    return dict(k=k, ke=ke, n=n, pos=m, hits=hits, precision=hits / ke,
                recall=hits / m if m else np.nan,
                ndcg=float(y[:ke] @ weights / weights[:min(ke, m)].sum()) if m else np.nan)


def ordered(x, name, model, cols):
    """Beri skor dan urutkan kandidat di dalam setiap acara.

    Aturan seri: skor menurun, prior_count menurun, recency_days menaik, lalu pid menaik.
    """
    if name == "Frekuensi":
        score = x.prior_count.to_numpy(float)
    else:
        with threadpool_limits(limits=1):
            score = (model.predict(x[cols]) if name == "XGB Ranker"
                     else model.predict_proba(x[cols])[:, 1])
    assert np.isfinite(score).all()
    r = (x.assign(score=np.asarray(score, dtype=float), method=name)
          .sort_values(["event", "score", "prior_count", "recency_days", "pid"],
                       ascending=[True, False, False, True, True])
          .reset_index(drop=True))
    r["rank"] = r.groupby("event").cumcount() + 1
    return r


# ---- Section 14a M1: inference untuk acara baru -----------------------------------
def rank_audience(bundle, history, event_id, event_date, event_format, title,
                  top_k=20, operational=False):
    """Daftar prioritas undangan untuk satu acara (identik dengan M1 Section 14a)."""
    if not isinstance(top_k, int) or top_k < 1:
        raise ValueError("Kuota harus berupa bilangan bulat positif.")
    fmt = bundle["formats"].get(event_format, event_format)
    if fmt not in bundle["formats"].values() or not str(title).strip():
        raise ValueError("Periksa format dan judul acara.")
    date = pd.Timestamp(event_date).normalize()
    cut = date - pd.Timedelta(days=bundle["days"])
    name = bundle["choice"] if operational else bundle["trained"]
    if name != "Frekuensi" and cut <= pd.Timestamp(bundle["fit_until"]):
        raise ValueError("Gunakan model dengan periode pelatihan lebih awal.")
    if ((history.event == event_id) & (history.registered < cut)).any():
        raise ValueError("Pendaftaran sudah dibuka sebelum waktu prediksi.")
    x = features(history, event_id, date, fmt, title, bundle["days"])
    columns = ["event", "pid", "rank", "score", "method", "evidence"]
    if x.empty:
        return pd.DataFrame(columns=columns)
    result = ordered(x, name, bundle["models"].get(name), bundle["features"][name]).head(top_k).copy()
    result["evidence"] = [
        f"{r.prior_count} acara terdahulu, jeda {r.recency_days} hari, "
        f"{r.same_format_count} berformat serupa."
        for r in result.itertuples()
    ]
    return result[columns].reset_index(drop=True)


# ---- Tambahan M2: bangun ulang paket model secara deterministik -------------------
def build_bundle(events, reg, env=None):
    """Latih ulang XGBoost pada Latih+Validasi persis seperti M1 Section 11a.

    Mengembalikan (bundle, pairs, coverage). Struktur `bundle` sama dengan
    `models/audience_fit.joblib` M1 sehingga `rank_audience` dapat dipakai langsung.
    """
    pairs, coverage = construct(events, reg)
    train, val = [pairs.loc[pairs.split.eq(s)] for s in ("Latih", "Validasi")]
    dev = pd.concat([train, val], ignore_index=True)
    pipe = xgboost_pipeline()
    with threadpool_limits(limits=1):
        pipe.fit(dev[FULL], dev.y)
    bundle = dict(choice=M1_CHOICE, trained=M1_TRAINED, features=FIELDS, formats=FORMAT_MAP,
                  days=DAYS, fit_until=dev.date.max().date().isoformat(), env=env or {},
                  protocol=M1_PROTOCOL_SHA16, models={M1_TRAINED: pipe})
    return bundle, pairs, coverage


def replay_test(bundle, pairs, k=K):
    """Putar ulang evaluasi uji M1 (6 acara Q3 2026) untuk memastikan model identik."""
    test = pairs.loc[pairs.split.eq("Uji")]
    rows, ranks = [], []
    for name in (M1_CHOICE, M1_TRAINED):
        r = ordered(test, name, bundle["models"].get(name), bundle["features"][name])
        ranks.append(r)
        for eid, g in r.groupby("event", sort=False):
            rows.append(dict(method=name, event=eid, **measure(g.y, k)))
    per = pd.DataFrame(rows)
    summary = per.groupby("method", sort=False).agg(hits=("hits", "sum"), precision=("precision", "mean"),
                                                    recall=("recall", "mean")).reset_index()
    summary["m1_report_hits"] = summary.method.map(M1_TEST_HITS)
    summary["identical_to_m1"] = summary.hits.eq(summary.m1_report_hits)
    return summary, per, pd.concat(ranks, ignore_index=True)
