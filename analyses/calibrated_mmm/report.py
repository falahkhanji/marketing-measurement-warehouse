"""Turn results/*.json into results.md and the SVG figures used on the portfolio page.

    python report.py            # writes results.md and results/figures/*.svg
"""
import json
from pathlib import Path

import numpy as np

from simulate import load_config

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
CFG = load_config()
CH = list(CFG["channels"])
LABEL = {k: v["label"] for k, v in CFG["channels"].items()}
A, B, H = "uncalibrated", "calibrated", "precise"


def load():
    main = json.loads((RES / f"seed_{CFG['seed']}.json").read_text())
    reps = [json.loads((RES / f"seed_{s}.json").read_text()) for s in CFG["repeats"]["seeds"]
            if (RES / f"seed_{s}.json").exists()]
    rob = RES / "robyn.json"
    return main, reps, json.loads(rob.read_text()) if rob.exists() else None


def esc(s):
    return s.replace("&", "&amp;")


def fig_roi(run, phone=False) -> str:
    """ROI per channel: median and 90% interval before and after the test, against the true value.

    The phone version puts each label above its row, so the whole scale fits without scrolling.
    """
    x0, x1, row, top, width = (10, 350, 84, 10, 360) if phone else (190, 660, 62, 14, 680)
    hi = max(max(run["models"][m]["roi"]["p95"]) for m in (A, B))
    hi = max(hi, max(run["truth"]["roi_window"]))
    step = 1 if hi <= 7 else 2
    top_v = np.ceil(hi / step) * step
    X = lambda v: x0 + (x1 - x0) * v / top_v
    h = top + row * len(CH)
    s = [f'<svg class="mm" viewBox="0 0 {width} {h + 26}" role="img" aria-label="ROI by channel before and after calibration, with the true value.">']
    for g in np.arange(0, top_v + .01, step * (2 if phone else 1)):
        s.append(f'<line class="g" x1="{X(g):.1f}" x2="{X(g):.1f}" y1="{top - 6}" y2="{h}"/>'
                 f'<text class="t" x="{X(g):.1f}" y="{h + 20}" text-anchor="middle">{g:g}</text>')
    for i, c in enumerate(CH):
        y = top + row * i + (row / 2 + 14 if phone else row / 2)
        tested = c == run["geo_test"]["channel"]
        if phone:
            s.append(f'<text class="r" x="0" y="{y - 28:.1f}">{LABEL[c]}{" (tested)" if tested else ""}</text>')
        else:
            s.append(f'<text class="r" x="0" y="{y + (0 if tested else 5):.1f}">{LABEL[c]}</text>')
        if tested and not phone:
            s.append(f'<text class="t" x="0" y="{y + 17:.1f}">geo test run here</text>')
        for m, cls, dy in ((A, "un", -9), (B, "ca", 9)):
            r = run["models"][m]["roi"]
            lo, md, up = r["p05"][i], r["median"][i], r["p95"][i]
            s.append(f'<g><title>{LABEL[c]}, {m}: {md:.2f} (90% interval {lo:.2f} to {up:.2f})</title>'
                     f'<line class="iv {cls}" x1="{X(lo):.1f}" x2="{X(up):.1f}" y1="{y + dy}" y2="{y + dy}"/>'
                     f'<circle class="{cls}" cx="{X(md):.1f}" cy="{y + dy}" r="6"/></g>')
        tr = run["truth"]["roi_window"][i]
        s.append(f'<g><title>{LABEL[c]}, true ROI: {tr:.2f}</title><line class="tr" x1="{X(tr):.1f}" x2="{X(tr):.1f}" y1="{y - 20}" y2="{y + 20}"/></g>')
    return "".join(s) + "</svg>"


def fig_curves(run) -> str:
    """One small panel per channel: quarter revenue caused, as spend moves from zero to double."""
    out, m = [], run["models"][B]
    w, h, l, b, t = 300, 200, 44, 34, 10
    mx = max(max(max(x) for x in m["curves"]["p95"]), max(max(x) for x in run["truth"]["curves"]))
    unit = 1e6 if mx >= 2e6 else 1e3
    # one shared y scale, so the panels compare
    raw = mx / unit
    step = next(k for k in (0.1, .2, .25, .5, 1, 2, 5, 10, 20, 50, 100, 200, 250, 500, 1000) if raw / k <= 4.2)
    top_v = np.ceil(raw / step) * step
    for i, c in enumerate(CH):
        cv, mult = m["curves"], np.array(m["curves"]["multiplier"])
        X = lambda v: l + (w - l - 8) * v / 2
        Y = lambda v: h - b - (h - b - t) * (v / unit) / top_v
        P = lambda ys: " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(mult, ys))
        band = P(cv["p95"][i]) + " " + " ".join(reversed(P(cv["p05"][i]).split()))
        s = [f'<figure class="panel"><p>{LABEL[c]}</p><svg class="mm" viewBox="0 0 {w} {h}" role="img" aria-label="Response curve for {LABEL[c]}: modelled median with 90% band, and the true curve.">']
        for g in np.arange(0, top_v + 1e-9, step):
            s.append(f'<line class="g" x1="{l}" x2="{w - 8}" y1="{Y(g * unit):.1f}" y2="{Y(g * unit):.1f}"/>'
                     f'<text class="t" x="{l - 6}" y="{Y(g * unit) + 4:.1f}" text-anchor="end">{g:g}</text>')
        for v, lab in ((0, "0"), (1, "Now"), (2, "2x")):
            s.append(f'<text class="t" x="{X(v):.1f}" y="{h - 14}" text-anchor="{"middle" if v < 2 else "end"}">{lab}</text>')
        s.append(f'<polygon class="band" points="{band}"/><polyline class="tc" points="{P(run["truth"]["curves"][i])}"/>'
                 f'<polyline class="mc" points="{P(cv["median"][i])}"/>')
        new = m["multipliers"][i]
        for v, cls, lab in ((1.0, "now", "now"), (new, "new", "recommended")):
            yv = np.interp(v, mult, cv["median"][i])
            s.append(f'<g><title>{LABEL[c]}, {lab}: {v:.0%} of current spend, about AED {yv:,.0f}</title><circle class="{cls}" cx="{X(v):.1f}" cy="{Y(yv):.1f}" r="5"/></g>')
        out.append("".join(s) + "</svg></figure>")
    return "\n".join(out), ("AED million" if unit == 1e6 else "AED thousand")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def iv(r, i=None, f="{:.2f}"):
    g = (lambda k: r[k][i]) if i is not None else (lambda k: r[k])
    return f"{f.format(g('median'))} ({f.format(g('p05'))} to {f.format(g('p95'))})"


def main():
    run, reps, rob = load()
    t, tr, k = run["geo_test"], run["truth"], CH.index(run["geo_test"]["channel"])
    md = ["# Calibrated MMM: results", "",
          "Output of `run.py`, `robyn_fit.R`, `test_power.py` and `report.py`. The data is SYNTHETIC: every number is a",
          "property of the simulation, not a business finding. ROI is revenue per AED of spend.", ""]
    md += ["## Geo test", "", f"Channel picked by the fixed rule: **{LABEL[t['channel']]}**. Selection score (90% ROI interval x spend, AED million): "
           + ", ".join(f"{LABEL[c]} {s / 1e6:.1f}" for c, s in zip(CH, run["selection_score"])) + ".", "",
           f"Measured ROI {t['roi']:.2f}, standard error {t['se']:.2f}, {t['zones_dark']} zones dark, {t['zones_live']} live, "
           f"off {t['start']} to {t['end']}, measured to {t['measured_until']}. Revenue in dark zones moved {t['revenue_change_dark']:+.1%}. "
           f"Spend withheld AED {t['spend_withheld']:,.0f}. True ROI {tr['roi_window'][k]:.2f}.", "",
           "Prior that Meridian's CalibrationBuilder made from it: " + iv(run["calibrated_prior_roi"], k) + ".", ""]
    md += ["## ROI, median and 90% interval", ""]
    md.append(table(["Channel", "Spend, AED", "Meridian, no test", "Meridian, calibrated", "Meridian, hypothetical precise test"]
                    + (["Robyn, no test", "Robyn, calibrated"] if rob else []) + ["Truth"],
                    [[LABEL[c], f"{run['spend_window'][i]:,.0f}", iv(run["models"][A]["roi"], i), iv(run["models"][B]["roi"], i), iv(run["models"][H]["roi"], i)]
                     + ([f"{rob[m]['roi'][i]:.2f} [{rob[m]['candidates_p05'][i]:.2f} to {rob[m]['candidates_p95'][i]:.2f}]" for m in (A, B)] if rob else [])
                     + [f"{tr['roi_window'][i]:.2f}"] for i, c in enumerate(CH)]))
    if rob:
        md += ["", "Robyn: the chosen model, then in square brackets the 5th to 95th percentile over its Pareto candidates."
               " That range is not a credible interval."]
        md += ["", table(["Robyn", "Model", "Candidates", "R² train", "R² validation", "R² test", "Lift MAPE"],
                         [[m, rob[m]["solution"], rob[m]["candidates"], *(f"{rob[m][x]:.2f}" for x in ("rsq_train", "rsq_val", "rsq_test", "mape_lift"))] for m in (A, B)])]
    extra = [m for m in ("precise_all", "true_demand") if m in run["models"]]
    NAMES = {A: "no test", B: "calibrated", H: "hypothetical precise test on one channel",
             "precise_all": "hypothetical precise test on every channel", "true_demand": "no test, true demand instead of the noisy index"}
    if extra:
        md += ["", "Two more fits, added after the main results to find out what went wrong. Both use the answer key, so neither is available in practice.", "",
               table(["Channel", *(NAMES[m] for m in extra), "Truth"],
                     [[LABEL[c], *(iv(run["models"][m]["roi"], i) for m in extra), f"{tr['roi_window'][i]:.2f}"] for i, c in enumerate(CH)])]
    md += ["", "## Diagnostics", "", table(["Meridian", "Worst R-hat", "Worst R-hat, ROI", "R² national", "wMAPE national"],
           [[m, *(f"{run['models'][m]['diagnostics'][x]:.3f}" for x in ("max_rhat", "max_rhat_roi", "r_squared_national", "wmape_national"))] for m in (A, B, H, *extra)])]
    md += ["", f"## Budget for a {CFG['optimiser']['weeks']}-week quarter, total fixed, each channel within ±{CFG['optimiser']['max_change']:.0%}", ""]
    for m in (A, B, H, *extra):
        x = run["models"][m]
        md += [f"### Meridian, {NAMES[m]}", "", table(["Channel", "Current, AED", "Recommended, AED", "Change", "Expected revenue change, AED"],
               [[LABEL[c], f"{run['spend_quarter'][i]:,.0f}", f"{run['spend_quarter'][i] * x['multipliers'][i]:,.0f}", f"{x['multipliers'][i] - 1:+.0%}",
                 iv(x["quarter_change_by_channel"], i, "{:+,.0f}")] for i, c in enumerate(CH)]), "",
               f"Total expected change AED {iv(x['quarter_change'], f='{:+,.0f}')}; probability it is positive {x['prob_change_positive']:.0%}. "
               f"What the simulation would really have paid: AED {x['true_quarter_change']:+,.0f} on AED {tr['quarter_now']:,.0f} of true paid-media revenue.", ""]
    allr, rows, better = [run] + reps, [], {B: 0, H: 0}
    for r in allr:
        j, tt = CH.index(r["geo_test"]["channel"]), np.array(r["truth"]["roi_window"])
        ms = r["models"]
        gap = {m: abs(ms[m]["roi"]["median"][j] - tt[j]) for m in ms}
        for m in better:
            better[m] += gap[m] < gap[A]
        rows.append([r["seed"], LABEL[r["geo_test"]["channel"]], f"{tt[j]:.2f}",
                     f"{r['geo_test']['roi']:.2f} ± {r['geo_test']['se']:.2f}", f"{r['precise_test']['roi']:.2f} ± {r['precise_test']['se']:.2f}",
                     *(iv(ms[m]["roi"], j) for m in (A, B, H)), *(f"{ms[m]['true_quarter_change']:+,.0f}" for m in (A, B, H)),
                     f"{max(ms[m]['diagnostics']['max_rhat'] for m in (A, B, H)):.2f}"])
    md += [f"## The same steps on {len(allr)} simulated histories", "",
           table(["Seed", "Channel tested", "True ROI", "Test ROI ± SE", "Precise test ± SE", "No test", "Calibrated", "Precise",
                  "True gain, no test", "True gain, calibrated", "True gain, precise", "Worst R-hat"], rows), "",
           f"The tested channel's median moved closer to the truth in {better[B]} of {len(allr)} histories with the real test and {better[H]} with the precise one. "
           "Gains are what each recommended budget would really have earned over the quarter, in AED.", ""]
    md += ["## Would the test have worked? 400 fresh histories per row", "",
           table(["Volume", "Weeks off", "Channel", "True ROI", "Mean estimate", "Spread of estimates (SD)", "95% interval covers truth", "Test finds a positive effect"],
                 [[f"{p['volume_scale']}x", p["test_weeks"], LABEL[p["channel"]], p["true_roi"], f"{p['mean_estimate']:.2f}", f"{p['sd_estimate']:.2f}",
                   f"{p['coverage_95']:.0%}", f"{p['share_significant']:.0%}"] for p in json.loads((RES / "test_power.json").read_text())]), ""]
    (HERE / "results.md").write_text("\n".join(md))
    f = RES / "figures"
    f.mkdir(exist_ok=True)
    (f / "roi.svg").write_text(fig_roi(run))
    (f / "roi_phone.svg").write_text(fig_roi(run, phone=True))
    panels, unit = fig_curves(run)
    (f / "curves.html").write_text(panels)
    print("\n".join(md), "\ncurve unit:", unit)


if __name__ == "__main__":
    main()
