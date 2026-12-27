"""A geo holdout on one channel, analysed the way an analyst would: from zone totals only.

Zones are ranked by revenue and paired. A coin flip in each pair decides which zone goes dark.
The estimate compares revenue growth inside each pair:

    d = log(after / before) in the dark zone - log(after / before) in the live zone

The average d is the share of revenue lost. Revenue lost over spend withheld is the ROI, and the
spread of d over the pairs gives its standard error.

Why this estimator: the first draft used geo-based regression (Vaver and Koehler, 2011). On 400 fresh
simulated histories it read low, 2.25 on average for a true 2.6, because noisy pre-test revenue on
the right-hand side biases it. This one averaged 2.39 with the same spread. The switch was made
before any marketing mix model result had been seen.
"""
import numpy as np

PRE_WEEKS = 13


def run_geo_test(w, channel: str, test_weeks: int | None = None, assign_key: int = 7) -> dict:
    t = w.cfg["time"]
    length = test_weeks or t["test_weeks"]
    i = w.channels.index(channel)
    start = w.burn + t["model_weeks"]
    off = slice(start, start + length)
    measured = slice(start, start + length + t["cooldown_weeks"])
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

    after = revenue[:, measured].sum(1)
    growth_log = np.log(after / pre_rev)
    d = np.array([growth_log[p[dark[p]]][0] - growth_log[p[~dark[p]]][0] for p in order.reshape(-1, 2)])
    n = len(d)
    lost_share, lost_se = d.mean(), d.std(ddof=1) / np.sqrt(n)
    without_test = after[dark].sum() / np.exp(lost_share)   # dark zones' revenue had the ads stayed on
    withheld = -change.sum()
    roi = (without_test - after[dark].sum()) / withheld
    se = without_test * lost_se / withheld                  # delta method
    weeks = w.weeks
    return {
        "channel": channel, "roi": float(roi), "se": float(se), "dof": n - 1,
        "zones_dark": int(dark.sum()), "zones_live": int((~dark).sum()),
        "spend_withheld": float(withheld),
        # the channel's normal national spend over the test weeks
        "typical_spend": float(pre_sp.sum() * growth),
        "start": weeks[off][0].strftime("%Y-%m-%d"),
        "end": (weeks[off][-1] + np.timedelta64(6, "D")).strftime("%Y-%m-%d"),
        "measured_until": (weeks[measured][-1] + np.timedelta64(6, "D")).strftime("%Y-%m-%d"),
        "revenue_change_dark": float(np.exp(lost_share) - 1),
    }
