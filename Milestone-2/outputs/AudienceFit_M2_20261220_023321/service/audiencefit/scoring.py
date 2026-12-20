"""Scoring dan ranking dengan model Milestone 1 + bukti yang dapat ditelusuri.

Skor dan urutan HANYA berasal dari `rank_audience` M1. Modul ini menambahkan bukti
(faktor TreeSHAP, riwayat registrasi, relasi taksonomi) tanpa mengubah urutan.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .corpus import topic_relation
from .m1_core import features, ordered, rank_audience

FACTOR_LABELS = {
    "log_frequency": "Frekuensi registrasi", "log_recency": "Jeda sejak registrasi terakhir",
    "recent_90_count": "Aktivitas 90 hari terakhir", "mean_lead_days": "Rata-rata jarak daftar ke hari acara",
    "same_format_count": "Jumlah event berformat sama", "same_format_ratio": "Proporsi event berformat sama",
    "title_similarity_max": "Kemiripan judul", "target_format": "Format sasaran",
}
RELATION_LABELS = {"same_child": "child topic sama", "same_parent": "parent topic sama (sibling)",
                   "different_parent": "parent berbeda", "unknown": "topik tidak diketahui"}


def shap_factors(pipe, x, columns):
    """Kontribusi TreeSHAP (pred_contribs) pada log-odds, diverifikasi terhadap skor model."""
    import xgboost

    prep = pipe.named_steps["prep"]
    z = prep.transform(x[columns])
    booster = pipe.named_steps["model"].get_booster()
    with threadpool_limits(limits=1):
        parts = booster.predict(xgboost.DMatrix(z, nthread=1), pred_contribs=True)
    names = [s.split("__")[-1] for s in prep.get_feature_names_out()]
    prob = 1 / (1 + np.exp(-parts.sum(axis=1)))
    return pd.DataFrame(parts, columns=names + ["bias"], index=x.index), prob


def score_target(model_input, bundle, history, domicile, kb, topic=None, location=None,
                 location_policy="flag", top_k=None):
    """Jalankan model M1 untuk input terstruktur dan susun tabel bukti kandidat.

    Mengembalikan dict berisi ranking (DataFrame), operational (DataFrame), kandidat lengkap, ringkasan.
    """
    mi = dict(model_input)
    top_k = int(top_k or mi.get("top_k") or 20)
    date = pd.Timestamp(mi["event_date"]).normalize()
    cutoff = date - pd.Timedelta(days=bundle["days"])
    fmt = bundle["formats"].get(mi["event_format"], mi["event_format"]) if mi.get("event_format") else None
    summary = dict(event_date=str(date.date()), cutoff=str(cutoff.date()), fit_until=bundle["fit_until"],
                   trained_model=bundle["trained"], operational_model=bundle["choice"], top_k=top_k,
                   location=location, location_policy=location_policy if location else "none")

    # Kandidat historis = semua ID dengan ≥ 1 registrasi sebelum batas H-40 (aturan M1).
    x = features(history, mi["event_id"], date, fmt or "webinar", mi.get("title") or "AI Connect Event", bundle["days"])
    summary["n_candidates"] = int(len(x))
    if x.empty:
        return dict(summary=summary, ranking=pd.DataFrame(), operational=pd.DataFrame(), candidates=pd.DataFrame())

    n = len(x)
    oper = rank_audience(bundle, history, mi["event_id"], date, fmt or "webinar", mi.get("title") or "AI Connect Event",
                         n, operational=True)
    oper_rank = dict(zip(oper.pid, oper["rank"]))
    if fmt is None:
        # Format belum diketahui: model terlatih tidak dijalankan, hanya urutan operasional sementara.
        primary = oper.copy()
        primary_method = bundle["choice"]
        summary["provisional"] = True
    else:
        primary = rank_audience(bundle, history, mi["event_id"], date, fmt, mi["title"], n)
        primary_method = bundle["trained"]
        summary["provisional"] = False
    summary["primary_method"] = primary_method

    cand = x.merge(primary[["pid", "rank", "score"]], on="pid", validate="1:1")
    check = ordered(x, primary_method, bundle["models"].get(primary_method), bundle["features"][primary_method])
    assert check.pid.tolist() == primary.pid.tolist(), "Urutan berbeda dari fungsi M1"
    cand["operational_rank"] = cand.pid.map(oper_rank)
    cand["percentile"] = 1 - (cand["rank"] - 1) / n
    cand = cand.merge(domicile, on="pid", how="left")
    cand["domicile_match"] = cand.domicile.str.lower().eq(str(location).lower()) if location else np.nan
    cand["limited_history"] = cand.prior_count.le(1)
    if fmt is None:                                   # format tidak diketahui: fitur format tidak bermakna
        cand[["same_format_count", "same_format_ratio"]] = np.nan
    cand = cand.sort_values("rank").reset_index(drop=True)

    # Faktor model untuk kandidat yang ditampilkan (hanya model terlatih yang punya faktor).
    if primary_method == bundle["trained"]:
        pipe = bundle["models"][primary_method]
        contrib, prob = shap_factors(pipe, cand, bundle["features"][primary_method])
        np.testing.assert_allclose(prob, cand.score, atol=2e-6)
        cand["shap_bias"] = contrib["bias"].to_numpy()
        fcols = [c for c in contrib.columns if c != "bias"]
        cand["factors"] = [
            [dict(feature=f, label=FACTOR_LABELS.get(f, FACTOR_LABELS["target_format"] if f.startswith("target_format")
                                                    else f),
                  contribution=round(float(row[f]), 4)) for f in row[fcols].abs().sort_values(ascending=False).index[:4]]
            for _, row in contrib.iterrows()
        ]
    else:
        cand["factors"] = [[dict(feature="prior_count", label="Jumlah event terdahulu (aturan Frekuensi)",
                                 contribution=float(v))] for v in cand.prior_count]

    # Bukti riwayat registrasi + relasi taksonomi (dokumen) untuk setiap kandidat.
    visible = history.loc[(history.registered < cutoff) & (history.date < date)]
    ev_topic = kb["event_topics"]
    hist = {}
    for pid, g in visible.groupby("pid"):
        rows = []
        for r in g.sort_values("date").itertuples():
            prim = ev_topic.get(r.event, {}).get("primary")
            rows.append(dict(event=r.event, title=r.title, format=r.fmt, date=str(r.date.date()),
                             topic=prim, relation=topic_relation(topic, prim),
                             same_format=bool(fmt and r.fmt == fmt)))
        hist[pid] = rows
    cand["history"] = cand.pid.map(hist)
    for rel in ("same_child", "same_parent"):
        cand[f"topic_{rel}"] = cand.history.map(lambda h, rel=rel: sum(e["relation"] == rel for e in h))

    view = cand
    if location and location_policy == "filter":
        view = cand.loc[cand.domicile_match.eq(True)].copy()
        view["display_rank"] = np.arange(1, len(view) + 1)
    else:
        view = cand.copy()
        view["display_rank"] = view["rank"]
    ranking = view.head(top_k).reset_index(drop=True)
    summary.update(
        n_shown=int(len(ranking)),
        n_domicile_match=int(cand.domicile_match.eq(True).sum()) if location else None,
        n_domicile_match_in_top=int(cand.head(top_k).domicile_match.eq(True).sum()) if location else None,
        overlap_with_operational=int(len(set(cand.head(top_k).pid) & set(oper.head(top_k).pid))),
        n_limited_history_in_top=int(ranking.limited_history.sum()),
    )
    return dict(summary=summary, ranking=ranking, operational=oper.head(top_k), candidates=cand)
