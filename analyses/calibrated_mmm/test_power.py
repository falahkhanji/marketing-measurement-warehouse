"""How precise is the geo holdout: at this simulation's volume, at the warehouse's, and if it runs longer?

Runs the same test in 400 fresh simulated histories per row. Writes results/test_power.json.
"""
import json
from pathlib import Path

import numpy as np

from geo_test import run_geo_test
from simulate import load_config, simulate

T95 = 2.262  # two-sided 95% t value, 9 degrees of freedom
N = 400


def main():
    cfg = load_config()
    out = []
    lengths = {1: (8,), cfg["volume_scale"]: (8, 16, 26, 52)}
    for scale in lengths:
        worlds = [simulate(cfg, 50_000 + i, volume_scale=scale) for i in range(N)]
        for weeks in lengths[scale]:
            for c, p in cfg["channels"].items():
                r = [run_geo_test(w, c, weeks) for w in worlds]
                roi, se = np.array([x["roi"] for x in r]), np.array([x["se"] for x in r])
                out.append({"volume_scale": scale, "test_weeks": weeks, "channel": c, "true_roi": p["roi"],
                            "mean_estimate": roi.mean(), "sd_estimate": roi.std(ddof=1), "median_se": float(np.median(se)),
                            "coverage_95": float((np.abs(roi - p["roi"]) < T95 * se).mean()),
                            "share_significant": float((roi - T95 * se > 0).mean())})
    (Path(__file__).parent / "results" / "test_power.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
