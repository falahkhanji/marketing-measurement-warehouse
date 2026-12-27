"""Simulate a zone-by-week marketing history with a known return for every channel. SYNTHETIC data.

    simulate(cfg, seed) -> World

World.data and World.test_data are all an analyst would see. World.truth is the answer key: only
score.py reads it.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent


def load_config() -> dict:
    return yaml.safe_load((HERE / "config.yaml").read_text())


def adstock(x: np.ndarray, alpha: float, max_lag: int) -> np.ndarray:
    """Normalised geometric carryover along the last axis."""
    w = alpha ** np.arange(max_lag + 1)
    w = w / w.sum()
    out = np.zeros_like(x)
    for lag, wl in enumerate(w):
        out[..., lag:] += wl * x[..., : x.shape[-1] - lag]
    return out


def hill(x: np.ndarray, ec50: float) -> np.ndarray:
    return x / (x + ec50)


def _ar(rng, shape, rho, sd):
    """Stationary AR(1) along the last axis with marginal standard deviation sd / sqrt(1 - rho^2)."""
    e = rng.normal(0, sd, shape)
    e[..., 0] /= np.sqrt(1 - rho**2)
    for t in range(1, shape[-1]):
        e[..., t] += rho * e[..., t - 1]
    return e


@dataclass
class World:
    cfg: dict
    weeks: pd.DatetimeIndex
    population: np.ndarray
    spend: np.ndarray        # channel x zone x week, spend if nothing is switched off
    beta: np.ndarray         # maximum weekly revenue per head, by channel
    ec50: np.ndarray         # spend per head at half of maximum, by channel
    baseline: np.ndarray     # expected revenue without paid media, zone x week
    index: np.ndarray        # demand index the analyst sees
    noise_seed: int
    burn: int

    @property
    def channels(self):
        return list(self.cfg["channels"])

    def media_revenue(self, spend: np.ndarray) -> np.ndarray:
        """Expected revenue caused by each channel: channel x zone x week."""
        pop = self.population[None, :, None]
        out = np.empty_like(spend)
        for i, c in enumerate(self.cfg["channels"].values()):
            a = adstock(spend[i] / pop[0], c["alpha"], self.cfg["time"]["max_lag"])
            out[i] = self.beta[i] * hill(a, self.ec50[i]) * pop[0]
        return out

    def observe(self, spend: np.ndarray, noise_key: int) -> np.ndarray:
        """Revenue with order-count noise, zone x week."""
        rng = np.random.default_rng([self.noise_seed, noise_key])
        mean = self.baseline + self.media_revenue(spend).sum(0)
        aov, cv = self.cfg["aov_aed"], self.cfg["order_value_cv"]
        orders = rng.poisson(mean / aov)
        return orders * aov + rng.normal(0, 1, orders.shape) * np.sqrt(orders) * aov * cv


def simulate(cfg: dict, seed: int, volume_scale: float | None = None) -> World:
    rng = np.random.default_rng(seed)
    t, scale = cfg["time"], volume_scale or cfg["volume_scale"]
    burn = t["max_lag"]  # warm-up weeks so carryover exists in the first modelled week
    n = burn + t["model_weeks"] + t["test_weeks"] + t["cooldown_weeks"]
    weeks = pd.date_range(pd.Timestamp(t["first_week"]) - pd.Timedelta(weeks=burn), periods=n, freq="7D")
    z = cfg["zones"]

    share = np.sort(rng.dirichlet(np.full(z, 6.0)))[::-1]
    population = np.round(share * 5_000_000)
    share = population / population.sum()

    d = cfg["demand"]
    season = d["annual_amplitude"] * np.sin(2 * np.pi * (weeks.dayofyear.to_numpy() - 260) / 365.25)
    log_demand = season + _ar(rng, (1, n), **d["national_ar"]) + _ar(rng, (z, n), **d["zone_ar"])
    log_demand -= log_demand.mean()
    index = log_demand + rng.normal(0, d["index_noise_sd"], (z, n))
    baseline = cfg["baseline_orders_per_week"] * scale * cfg["aov_aed"] * share[:, None] * np.exp(log_demand)

    sn = cfg["spend_noise"]
    spend = np.empty((len(cfg["channels"]), z, n))
    model = slice(burn, burn + t["model_weeks"])
    for i, c in enumerate(cfg["channels"].values()):
        log_s = c["follows_demand"] * log_demand + _ar(rng, (1, n), **sn["national_ar"]) \
            + rng.normal(0, sn["zone_sd"], (z, n))
        s = share[:, None] * np.exp(log_s)
        spend[i] = s * c["spend"] * scale / s[:, model].sum(0).mean()

    per_head = spend[:, :, model].sum((1, 2)) / population.sum() / t["model_weeks"]
    ec50 = np.array([c["ec50"] for c in cfg["channels"].values()]) * per_head
    w = World(cfg, weeks, population, spend, np.ones(len(ec50)), ec50, baseline, index, seed, burn)
    raw_roi = w.media_revenue(spend)[:, :, model].sum((1, 2)) / spend[:, :, model].sum((1, 2))
    w.beta = np.array([c["roi"] for c in cfg["channels"].values()]) / raw_roi
    return w


def modelling_frame(w: World) -> pd.DataFrame:
    """The table the MMM is fitted on: one row per zone and week."""
    s = slice(w.burn, w.burn + w.cfg["time"]["model_weeks"])
    rev = w.observe(w.spend, noise_key=1)[:, s]
    z, n = rev.shape
    df = pd.DataFrame({
        "geo": np.repeat([f"zone_{i + 1:02d}" for i in range(z)], n),
        "time": np.tile(w.weeks[s].strftime("%Y-%m-%d"), z),
        "population": np.repeat(w.population, n),
        "revenue": rev.ravel().round(2),
        "demand_index": np.exp(w.index[:, s]).ravel().round(4),
    })
    for i, c in enumerate(w.channels):
        df[c] = w.spend[i][:, s].ravel().round(2)
    return df
