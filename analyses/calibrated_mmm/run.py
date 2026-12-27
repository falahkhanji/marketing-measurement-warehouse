"""One simulated world, end to end: fit, choose the channel to test, test it, refit, move the budget.

    python run.py --seed 20261227

Writes results/seed_<seed>.json. The main seed also writes the national table and test result robyn_fit.R reads.
Nothing here reads the true returns except the hypothetical precise test and the block marked SCORING.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

import meridian_fit as mf
from geo_test import run_geo_test
from simulate import load_config, modelling_frame, simulate

HERE = Path(__file__).resolve().parent


def summary(draws: np.ndarray) -> dict:
    lo, mid, hi = np.quantile(draws, [0.05, 0.5, 0.95], axis=0)
    return {"mean": draws.mean(0).tolist(), "median": mid.tolist(), "p05": lo.tolist(), "p95": hi.tolist()}


def quarter_outcome(m, df, channels, multipliers, last_weeks) -> np.ndarray:
    """Posterior revenue from paid media in the last weeks if every channel's spend is multiplied: draw x channel."""
    from meridian.analysis import analyzer, tensors
    media = np.asarray(m.input_data.media.values) * np.asarray(multipliers, dtype=float)[None, None, :]
    a = analyzer.Analyzer(model_context=m.model_context, inference_data=m.inference_data)
    weeks = sorted(df["time"].unique())[-last_weeks:]
    out = np.asarray(a.incremental_outcome(new_data=tensors.DataTensors(media=media.astype(np.float32)),
                                           selected_times=weeks))
    return out.reshape(-1, len(channels))


def optimise(m, df, cfg) -> list[float]:
    """Best split of the same budget, each channel within the allowed change. Returns spend multipliers."""
    from meridian.analysis import optimizer
    o, weeks = cfg["optimiser"], sorted(df["time"].unique())
    res = optimizer.BudgetOptimizer(m).optimize(
        start_date=weeks[-o["weeks"]], end_date=weeks[-1], fixed_budget=True,
        spend_constraint_lower=o["max_change"], spend_constraint_upper=o["max_change"])
    return (res.optimized_data.spend.values / res.nonoptimized_data.spend.values).tolist()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    seed = ap.parse_args().seed
    cfg, t0 = load_config(), time.time()
    channels, last = list(cfg["channels"]), cfg["optimiser"]["weeks"]
    w = simulate(cfg, seed)
    df = modelling_frame(w)
    spend = df[channels].sum()
    q_weeks = sorted(df["time"].unique())[-last:]
    q_spend = df[df["time"].isin(q_weeks)][channels].sum()
    out = {"seed": seed, "channels": channels, "spend_window": spend.tolist(), "spend_quarter": q_spend.tolist(),
           "revenue_window": float(df["revenue"].sum()), "models": {}}

    def record(name, m):
        draws = mf.roi_draws(m)
        mult = optimise(m, df, cfg)
        now, new = (quarter_outcome(m, df, channels, x, last) for x in (np.ones(len(channels)), mult))
        grid = np.round(np.arange(0, 2.01, 0.1), 2)
        curves = np.stack([quarter_outcome(m, df, channels, np.full(len(channels), g), last) for g in grid])
        out["models"][name] = {
            "roi": summary(draws), "diagnostics": mf.diagnostics(m), "multipliers": mult,
            "quarter_now": summary(now.sum(1)), "quarter_change": summary(new.sum(1) - now.sum(1)),
            "quarter_change_by_channel": summary(new - now),
            "prob_change_positive": float((new.sum(1) > now.sum(1)).mean()),
            "curves": {"multiplier": grid.tolist(), **{k: np.quantile(curves, q, axis=1).T.tolist()
                                                         for k, q in (("p05", .05), ("median", .5), ("p95", .95))}},
        }
        return draws

    draws = record("uncalibrated", mf.fit(df, cfg, seed))
    # Rule fixed in the prompt: widest 90% ROI interval times spend
    width = np.quantile(draws, 0.95, axis=0) - np.quantile(draws, 0.05, axis=0)
    out["selection_score"] = (width * spend.to_numpy()).tolist()
    test = run_geo_test(w, channels[int(np.argmax(out["selection_score"]))])
    out["geo_test"] = test
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    if seed == cfg["seed"]:
        nat = df.groupby("time").agg({"revenue": "sum", **{c: "sum" for c in channels}}).reset_index()
        idx = (df["demand_index"] * df["population"]).groupby(df["time"]).sum() / w.population.sum()
        nat["demand_index"] = idx.to_numpy()
        nat.to_csv(res / "national_weekly.csv", index=False)
        (res / "geo_test.json").write_text(json.dumps({"channels": channels, "geo_test": test}, indent=1))
    cal = mf.fit(df, cfg, seed, test)
    prior = np.asarray(cal.inference_data.prior["roi_m"]).reshape(-1, len(channels))
    out["calibrated_prior_roi"] = summary(prior)
    record("calibrated", cal)

    # Hypothetical: what a much more precise test of the same channel would do. Reads the truth by design.
    k = channels.index(test["channel"])
    window = slice(w.burn, w.burn + cfg["time"]["model_weeks"])
    true_roi = w.media_revenue(w.spend)[k][:, window].sum() / w.spend[k][:, window].sum()
    se = test["se"] / cfg["precise_test"]["se_divisor"]
    precise = {**test, "se": se, "roi": float(true_roi + se * np.random.default_rng([seed, 99]).normal())}
    out["precise_test"] = {"roi": precise["roi"], "se": se}
    record("precise", mf.fit(df, cfg, seed, precise))

    # ---------------- SCORING: the only place the answer key is read ----------------
    s = slice(w.burn, w.burn + cfg["time"]["model_weeks"])
    q = slice(s.stop - last, s.stop)

    def true_quarter(mult):
        return w.media_revenue(w.spend * np.asarray(mult)[:, None, None])[:, :, q].sum((1, 2))
    base = true_quarter(np.ones(len(channels)))
    out["truth"] = {"roi_window": (w.media_revenue(w.spend)[:, :, s].sum((1, 2)) / w.spend[:, :, s].sum((1, 2))).tolist(),
                    "quarter_now": float(base.sum())}
    grid = np.round(np.arange(0, 2.01, 0.1), 2)
    out["truth"]["curves"] = np.stack([true_quarter(np.full(len(channels), g)) for g in grid]).T.tolist()
    for m in out["models"].values():
        m["true_quarter_change"] = float((true_quarter(m["multipliers"]) - base).sum())
    out["minutes"] = round((time.time() - t0) / 60, 1)

    (res / f"seed_{seed}.json").write_text(json.dumps(out, indent=1))
    print(seed, "done in", out["minutes"], "min")


if __name__ == "__main__":
    main()
