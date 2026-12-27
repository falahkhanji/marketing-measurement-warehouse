"""One simulated world, end to end: fit, choose the channel to test, test it, refit, move the budget.

    python run.py --seed 20261227

Writes results/seed_<seed>.json. The main seed also writes the national table and test result robyn_fit.R reads.
Nothing here reads the true returns except the hypothetical precise test and the block marked SCORING.
"""
import argparse
import gc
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


def free_memory():
    """Drop compiled functions and the last fit. Three fits in one process otherwise outgrow a laptop."""
    import jax
    gc.collect()
    jax.clear_caches()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--refit", choices=["uncalibrated", "calibrated", "precise", "precise_all", "true_demand"],
                    help="fit one model again with double the warm-up, after it missed the R-hat limit. "
                         "precise_all is an extra fit: a hypothetical precise test on every channel. "
                         "true_demand is a diagnosis: no test, but the noisy index replaced by the real demand")
    args = ap.parse_args()
    seed = args.seed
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

    def true_quarter(mult):
        q = slice(w.burn + cfg["time"]["model_weeks"] - last, w.burn + cfg["time"]["model_weeks"])
        return w.media_revenue(w.spend * np.asarray(mult)[:, None, None])[:, :, q].sum((1, 2))

    if args.refit:
        path = HERE / "results" / f"seed_{seed}.json"
        old = json.loads(path.read_text())
        for k in ("adapt", "burnin"):
            cfg["model"][k] *= 2
        test = {"uncalibrated": None, "calibrated": old["geo_test"],
                "precise": {**old["geo_test"], **old["precise_test"]}}.get(args.refit)
        if args.refit == "precise_all":
            # Hypothetical, like the precise test: true ROI plus noise, at a quarter of each real test's error
            rng, test = np.random.default_rng([seed, 100]), []
            window = slice(w.burn, w.burn + cfg["time"]["model_weeks"])
            for k, c in enumerate(channels):
                t = run_geo_test(w, c)
                se = t["se"] / cfg["precise_test"]["se_divisor"]
                roi = w.media_revenue(w.spend)[k][:, window].sum() / w.spend[k][:, window].sum()
                test.append({**t, "se": se, "roi": float(roi + se * rng.normal())})
            out["precise_all_tests"] = [{x: t[x] for x in ("channel", "roi", "se")} for t in test]
        if args.refit == "true_demand":
            per_head = w.baseline / w.population[:, None]
            window = slice(w.burn, w.burn + cfg["time"]["model_weeks"])
            df["demand_index"] = (per_head / per_head.mean())[:, window].ravel()
        record(args.refit, mf.fit(df, cfg, seed + 1, test))
        new = out["models"][args.refit]
        new["true_quarter_change"] = float((true_quarter(new["multipliers"]) - true_quarter(np.ones(len(channels)))).sum())
        if args.refit in old["models"]:
            new["refit_after_max_rhat"] = old["models"][args.refit]["diagnostics"]["max_rhat"]
        old = json.loads(path.read_text())  # another refit may have finished meanwhile
        if args.refit == "precise_all":
            old["precise_all_tests"] = out["precise_all_tests"]
        old["models"][args.refit] = new
        path.write_text(json.dumps(old, indent=1))
        print(seed, "refit", args.refit, new["diagnostics"])
        return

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
    free_memory()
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
    del cal
    free_memory()
    record("precise", mf.fit(df, cfg, seed, precise))

    # ---------------- SCORING: the only place the answer key is read ----------------
    s = slice(w.burn, w.burn + cfg["time"]["model_weeks"])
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
