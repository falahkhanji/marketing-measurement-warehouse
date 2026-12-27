"""A geo holdout on one channel, analysed the way an analyst would: from zone totals only.

Zones are ranked by revenue and paired. A coin flip in each pair decides which zone goes dark.
The estimate is Google's geo-based regression (Vaver and Koehler, 2011):

    revenue_test = a + b * revenue_before + iROAS * spend_change,  weighted by 1 / revenue_before
"""
import numpy as np

PRE_WEEKS = 26


def run_geo_test(w, channel: str, assign_key: int = 7) -> dict:
    t = w.cfg["time"]
    i = w.channels.index(channel)
    start = w.burn + t["model_weeks"]
    off = slice(start, start + t["test_weeks"])
    measured = slice(start, start + t["test_weeks"] + t["cooldown_weeks"])
    before = slice(start - PRE_WEEKS, start)

    history = w.observe(w.spend, noise_key=1)          # same history the MMM saw
    pre_rev = history[:, before].sum(1)
    order = np.argsort(-pre_rev)
    rng = np.random.default_rng([w.noise_seed, assign_key])
    dark = np.zeros(len(order), dtype=bool)
    for a, b in order.reshape(-1, 2):
        dark[a if rng.random() < 0.5 else b] = True

    spend = w.spend.copy()
    spend[i][np.ix_(dark, np.arange(spend.shape[2])[off])] = 0
    revenue = w.observe(spend, noise_key=2)            # new noise for the test weeks

    # What dark zones would have spent: their own earlier spend, moved by the change in live zones
    pre_sp = w.spend[i][:, before].sum(1)
    test_sp = spend[i][:, off].sum(1)
    growth = test_sp[~dark].sum() / pre_sp[~dark].sum()
    change = np.where(dark, -pre_sp * growth, 0.0)

    y = revenue[:, measured].sum(1)
    x = np.column_stack([np.ones_like(y), pre_rev, change])
    sw = 1 / np.sqrt(pre_rev)
    xw, yw = x * sw[:, None], y * sw
    coef, *_ = np.linalg.lstsq(xw, yw, rcond=None)
    dof = len(y) - 3
    s2 = ((yw - xw @ coef) ** 2).sum() / dof
    se = np.sqrt(s2 * np.linalg.inv(xw.T @ xw)[2, 2])
    weeks = w.weeks
    return {
        "channel": channel, "roi": float(coef[2]), "se": float(se), "dof": dof,
        "zones_dark": int(dark.sum()), "zones_live": int((~dark).sum()),
        "spend_withheld": float(-change.sum()),
        # the channel's normal national spend over the test weeks
        "typical_spend": float(pre_sp.sum() * growth),
        "start": weeks[off][0].strftime("%Y-%m-%d"),
        "end": (weeks[off][-1] + np.timedelta64(6, "D")).strftime("%Y-%m-%d"),
        "measured_until": (weeks[measured][-1] + np.timedelta64(6, "D")).strftime("%Y-%m-%d"),
        "lift_national": float(coef[2] * pre_sp.sum() * growth),
    }
