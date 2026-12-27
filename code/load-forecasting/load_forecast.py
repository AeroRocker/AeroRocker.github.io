"""
Day-ahead electricity load forecasting for the IIT Kanpur campus network (Aug 2022).

Question: can a machine learning model forecast tomorrow's campus load well enough to
schedule a battery, and does it beat simple rules that a grid operator would use anyway?

Why day-ahead: in my feeder study, a battery on a fixed midday charging timer caused 6 hours
of undervoltage because campus load peaks in the afternoon. Charging to a forecast needs a
forecast made the day before, so every feature here is known by midnight of the previous day.

Data: measured 5-minute load (kW), IIT Kanpur campus distribution network,
Mendeley Data, DOI 10.17632/dyd858nvmc.1.
Run in Colab or locally:  pip install pandas scikit-learn matplotlib ; python load_forecast.py
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

CSV = "IITK_Load_Profile_Data.csv"
STEP = "15min"           # forecast resolution
PER_DAY = 96             # 15-minute steps per day
TEST_DAYS = 7            # last 7 complete days are forecast one day at a time
SEED = 0


# ---------------------------------------------------------------- 1. load and clean
def load_clean(path):
    if not os.path.exists(path):
        try:
            from google.colab import files
            print("Choose IITK_Load_Profile_Data.csv in the upload box...")
            path = next(iter(files.upload()))
        except ImportError:
            sys.exit(f"{path} not found")
    d = pd.read_csv(path, header=None, dtype=str)
    d = d[d[0].str.match(r"\d\d-\d\d-\d{4}", na=False)]           # drop summary rows
    t = pd.to_datetime(d[0], format="%d-%m-%Y %H:%M")
    kw = pd.to_numeric(d[d.columns[-1]].str.replace(",", "").str.strip(), errors="coerce")
    s = pd.Series(kw.values, index=t).sort_index()
    s = s[~s.index.duplicated()]
    n_raw = len(s)
    # Meter faults: the same reading repeated for 1 hour or more is a frozen meter, not real load
    run = (s.diff() != 0).cumsum()
    frozen = s.groupby(run).transform("size") >= 12
    s = s[~frozen & s.notna() & (s > 0)]
    q = s.resample(STEP).mean()
    # keep only days with at least 90% of 15-minute slots after cleaning
    ok = q.groupby(q.index.normalize()).transform("count") >= 0.9 * PER_DAY
    q = q.where(ok)
    q = q.interpolate(limit=2)                                   # fill gaps of up to 30 minutes
    report = {"raw_readings": int(n_raw), "frozen_removed": int(frozen.sum()),
              "days_total": int(q.index.normalize().nunique()),
              "days_usable": int(q.groupby(q.index.normalize()).count().ge(PER_DAY).sum())}
    return q, report


# ---------------------------------------------------------------- 2. features known the day before
def features(q):
    f = pd.DataFrame({"load": q})
    slot = (q.index.hour * 60 + q.index.minute) / 15
    f["tod_sin"] = np.sin(2 * np.pi * slot / PER_DAY)
    f["tod_cos"] = np.cos(2 * np.pi * slot / PER_DAY)
    f["dow"] = q.index.dayofweek
    f["weekend"] = (f["dow"] >= 5).astype(int)
    f["lag_1d"] = q.shift(PER_DAY)                               # same time yesterday
    f["lag_2d"] = q.shift(2 * PER_DAY)
    f["lag_7d"] = q.shift(7 * PER_DAY)                           # same time last week
    f["mean_3d"] = (q.shift(PER_DAY) + q.shift(2 * PER_DAY) + q.shift(3 * PER_DAY)) / 3
    # yesterday's daily mean and peak, which are known at midnight
    daily_mean = q.groupby(q.index.normalize()).transform("mean")
    daily_max = q.groupby(q.index.normalize()).transform("max")
    f["yday_mean"] = daily_mean.shift(PER_DAY)
    f["yday_max"] = daily_max.shift(PER_DAY)
    # lag_7d is kept only for the "same time last week" rule: as a model input it would need a full
    # extra week of history, and with 22 clean days that would leave about 5 days to train on.
    return f.dropna(subset=["load"] + FEATS)


FEATS = ["tod_sin", "tod_cos", "dow", "weekend", "lag_1d", "lag_2d", "mean_3d",
         "yday_mean", "yday_max"]


def models():
    return {
        "Linear (ridge)": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "Gradient boosting": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05,
                                                           max_leaf_nodes=15, random_state=SEED),
    }


def metrics(y, p):
    e = p - y
    return {"MAE_kW": float(np.mean(np.abs(e))),
            "MAPE_pct": float(np.mean(np.abs(e) / y) * 100),
            "peak_err_pct": float(np.mean(
                [abs(p[i:i + PER_DAY].max() - y[i:i + PER_DAY].max()) / y[i:i + PER_DAY].max()
                 for i in range(0, len(y), PER_DAY)]) * 100)}


# ---------------------------------------------------------------- 3. walk-forward evaluation
def evaluate(f):
    days = sorted(set(f.index.normalize()))
    # test days must be complete and have last week's load, so both simple rules can be scored
    full = [d for d in days if (f.index.normalize() == d).sum() == PER_DAY
            and f.loc[f.index.normalize() == d, "lag_7d"].notna().all()]
    test_days = full[-TEST_DAYS:]
    preds = {k: [] for k in ["Same time yesterday", "Same time last week", *models()]}
    ys, idx = [], []
    for d in test_days:                     # retrain every day on everything before it
        tr = f[f.index < d]
        te = f[f.index.normalize() == d]
        ys.append(te["load"].values); idx.append(te.index)
        preds["Same time yesterday"].append(te["lag_1d"].values)
        preds["Same time last week"].append(te["lag_7d"].values)
        for name, m in models().items():
            m.fit(tr[FEATS], tr["load"])
            preds[name].append(m.predict(te[FEATS]))
    y = np.concatenate(ys)
    res = {k: metrics(y, np.concatenate(v)) for k, v in preds.items()}
    return res, y, {k: np.concatenate(v) for k, v in preds.items()}, np.concatenate(idx), test_days, f[f.index < test_days[0]]


def main():
    q, rep = load_clean(CSV)
    f = features(q)
    res, y, P, idx, test_days, train = evaluate(f)
    print("Cleaning:", rep)
    print(f"Training days before test: {train.index.normalize().nunique()}, "
          f"test days: {len(test_days)} ({test_days[0]:%d %b} to {test_days[-1]:%d %b})\n")
    print(f"{'model':22}{'MAE (kW)':>10}{'MAPE %':>9}{'daily peak err %':>18}")
    for k, v in res.items():
        print(f"{k:22}{v['MAE_kW']:10.0f}{v['MAPE_pct']:9.1f}{v['peak_err_pct']:18.1f}")
    best = min((k for k in res if k not in ("Same time yesterday", "Same time last week")),
               key=lambda k: res[k]["MAE_kW"])
    base = min(res["Same time yesterday"]["MAE_kW"], res["Same time last week"]["MAE_kW"])
    gain = (1 - res[best]["MAE_kW"] / base) * 100
    print(f"\nBest model: {best}, {gain:.0f}% lower MAE than the best simple rule.")

    # what drives the forecast (permutation importance on the final training window)
    gb = models()["Gradient boosting"].fit(train[FEATS], train["load"])
    test = f[f.index.normalize().isin(test_days)]
    imp = permutation_importance(gb, test[FEATS], test["load"], n_repeats=10, random_state=SEED,
                                 scoring="neg_mean_absolute_error")
    order = np.argsort(-imp.importances_mean)
    print("Most useful inputs (gradient boosting, increase in MAE when shuffled, kW):")
    for i in order[:5]:
        print(f"  {FEATS[i]:10} {imp.importances_mean[i]:7.0f}")

    # one panel position per test day, so gaps between non-consecutive days are not drawn as lines
    fig, ax = plt.subplots(figsize=(11, 4))
    x = np.arange(len(y)) / PER_DAY
    for i in range(len(test_days)):
        sl = slice(i * PER_DAY, (i + 1) * PER_DAY)
        ax.plot(x[sl], y[sl], color="black", lw=1.4, label="Measured" if i == 0 else None)
        ax.plot(x[sl], P["Same time yesterday"][sl], color="#999", lw=1, ls="--",
                label="Same time yesterday" if i == 0 else None)
        ax.plot(x[sl], P[best][sl], color="#d6336c", lw=1.3, label=best if i == 0 else None)
        ax.axvline(i, color="#eee", lw=0.8)
    ax.set_xticks(np.arange(len(test_days)) + 0.5, [f"{d:%a %d %b}" for d in test_days])
    ax.set_ylabel("Campus load (kW)"); ax.set_title("Day-ahead forecasts on 7 test days (IIT Kanpur, Aug 2022)")
    ax.legend(frameon=False, ncol=3, loc="upper left"); fig.tight_layout(); fig.savefig("forecast_test_week.png", dpi=150)
    json.dump({"cleaning": rep, "results": res, "best": best, "gain_vs_best_rule_pct": gain,
               "importance": {FEATS[i]: float(imp.importances_mean[i]) for i in order}},
              open("results.json", "w"), indent=2)
    print("\nSaved forecast_test_week.png and results.json")


if __name__ == "__main__":
    main()
