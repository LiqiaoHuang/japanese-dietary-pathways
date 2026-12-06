"""Group means and group ranges for the additional disease-risk models."""
import numpy as np
import pandas as pd

from health import DISEASES


def curve_log_rr(amounts, curve, extend):
    x = curve.g_day.to_numpy()
    y = np.log(curve.RR.to_numpy())
    if len(x) < 2 or not np.all(np.diff(x) > 0):
        raise ValueError("Dose-response knots must have distinct increasing doses")
    values = np.interp(amounts, x, y)
    if extend:
        values += np.minimum(amounts - x[0], 0) * (y[1] - y[0]) / (x[1] - x[0])
        values += np.maximum(amounts - x[-1], 0) * (y[-1] - y[-2]) / (x[-1] - x[-2])
    return values


def sensitivity_results(baskets, pathways, primary, extra, curves):
    keys = ["scenario", "sex", "age"]
    data = baskets[baskets.scenario.isin(pathways)]
    old, new = [data.pivot(index=keys, columns="id", values=c) for c in ["baseline_g", "grams"]]
    models = ["main", "separate_incidence_FV", "Afshin_legumes", "add_red_CHD",
              "fish_stroke_CRC", "add_poultry_T2D", "expanded_pairs", "tail_loglinear"]
    profiles = []
    for model in models:
        terms = primary.copy()
        if model == "separate_incidence_FV":
            terms = terms[terms.exposure != "fruit_veg"]
        additional = extra[extra.models.str.split("|", regex=False).map(lambda names: model in names)]
        terms = pd.concat([terms, additional], ignore_index=True)
        for disease in DISEASES:
            log_change = np.zeros(len(old))
            for term in terms[terms.outcome == disease].itertuples():
                ids = [int(i) for i in term.NHNS_ids.split(",")]
                a, b = [table[ids].sum(axis=1).to_numpy() for table in (old, new)]
                if pd.notna(term.cap_g_day):
                    a, b = np.minimum(a, term.cap_g_day), np.minimum(b, term.cap_g_day)
                if pd.notna(term.dose_g_day):
                    log_change += (b - a) * np.log(term.estimate) / term.dose_g_day
                else:
                    curve = curves[(curves.disease == disease) & (curves.food == term.exposure)].sort_values("g_day")
                    extend = model == "tail_loglinear"
                    log_change += curve_log_rr(b, curve, extend) - curve_log_rr(a, curve, extend)
            profiles.append(old.index.to_frame(index=False).assign(
                model=model, disease=disease, PIF_pct=-100 * np.expm1(log_change)))
    group = pd.concat(profiles, ignore_index=True)
    summary = group.groupby(["model", "scenario", "disease"], as_index=False).agg(
        PIF_pct=("PIF_pct", "mean"), group_min=("PIF_pct", "min"), group_max=("PIF_pct", "max"))
    assert len(summary) == len(models) * len(pathways) * len(DISEASES)
    return summary, group
