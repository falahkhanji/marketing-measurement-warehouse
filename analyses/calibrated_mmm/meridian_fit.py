"""Fit Meridian on the modelling table, with or without the geo test as a prior."""
import os

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
import numpy as np
import pandas as pd
from meridian.analysis import analyzer
from meridian.data import data_frame_input_data_builder as dfb
from meridian.model import model, prior_distribution, spec
from meridian.model.calibration import prior_builder


def input_data(df: pd.DataFrame, channels: list[str]):
    b = dfb.DataFrameInputDataBuilder(kpi_type="revenue", default_kpi_column="revenue")
    b = b.with_kpi(df).with_population(df).with_controls(df, control_cols=["demand_index"])
    b = b.with_media(df, media_cols=channels, media_spend_cols=channels, media_channels=channels)
    return b.build()


def experiment_prior(data, tests: list[dict]):
    """Meridian's own calibration builder turns each test into an ROI prior for its channel.

    Every untested channel keeps the default prior, LogNormal(0.2, 0.9).
    """
    b = prior_builder.CalibrationBuilder(data)
    for t in tests:
        b = b.with_incrementality_experiment_result(
            t["channel"], point_estimates=t["roi"], standard_errors=t["se"],
            experiment_kpi_types="revenue", experiment_total_spends=t["typical_spend"],
            experiment_start_dates=t["start"], experiment_end_dates=t["end"])
    return b.build()


def fit(df: pd.DataFrame, cfg: dict, seed: int, test: dict | list[dict] | None = None):
    channels = list(cfg["channels"])
    data = input_data(df, channels)
    prior = prior_distribution.PriorDistribution()
    if test:
        prior = prior_distribution.PriorDistribution(roi_m=experiment_prior(data, test if isinstance(test, list) else [test]).roi_m)
    m = model.Meridian(input_data=data, model_spec=spec.ModelSpec(prior=prior, max_lag=cfg["time"]["max_lag"],
                                                                  knots=cfg["model"]["knots"]))
    k = cfg["model"]
    m.sample_prior(500, seed=seed)
    m.sample_posterior(k["chains"], k["adapt"], k["burnin"], k["keep"], seed=seed)
    return m


def roi_draws(m) -> np.ndarray:
    """Posterior ROI over the modelling window: draw x channel."""
    r = np.asarray(analyzer.Analyzer(model_context=m.model_context, inference_data=m.inference_data).roi())
    return r.reshape(-1, r.shape[-1])


def diagnostics(m) -> dict:
    a = analyzer.Analyzer(model_context=m.model_context, inference_data=m.inference_data)
    rhat = {k: float(np.nanmax(v)) for k, v in a.get_rhat().items() if np.size(v) and np.isfinite(v).any()}
    acc = a.predictive_accuracy().to_dataframe().reset_index()
    nat = acc[acc["geo_granularity"] == "national"].set_index("metric")["value"]
    return {"max_rhat": max(rhat.values()), "max_rhat_roi": rhat.get("roi_m"),
            "r_squared_national": float(nat["R_Squared"]), "wmape_national": float(nat["wMAPE"])}
