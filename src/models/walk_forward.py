"""
src.models.walk_forward
=======================
Walk-forward (expanding-window) meta-labeling filter with purge-by-construction.

For every primary-strategy candidate decided at Close[t], the model used to score it was
fitted at the most recent refit point r <= t using ONLY candidate events whose triple-barrier
outcome had already resolved by bar r - 1 (event_end index < r). No label whose horizon is
still open at refit time can enter training, so there is no label leakage across the
train/score boundary, and no partition is ever re-used for both fitting and reporting.

Out-of-sample diagnostics (AUC, Brier, log-loss, calibration, base-rate baseline) are
computed afterwards from the predictions and the realised labels. They describe how well the
model *ranked* trades; profitability is measured separately by the portfolio backtest.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import Pipeline

from src.backtesting.portfolio import StrategyConfig, donchian_signals
from src.features.tier_a import TIER_A_FEATURE_NAMES, compute_tier_a_features
from src.labeling.triple_barrier import generate_meta_labels


@dataclass(frozen=True)
class MetaFilterConfig:
    enabled: bool = False
    threshold: float = 0.50
    retrain_every: int = 252           # sessions between refits
    min_train_events: int = 40
    warmup_policy: str = "take"        # "take" or "skip" candidates before a model exists
    include_side_feature: bool = False
    n_estimators: int = 100
    max_depth: int = 3
    min_samples_leaf: int = 5
    random_state: int = 42

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _pipeline(cfg: MetaFilterConfig) -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("clf", RandomForestClassifier(n_estimators=cfg.n_estimators, max_depth=cfg.max_depth,
                                       min_samples_leaf=cfg.min_samples_leaf,
                                       random_state=cfg.random_state, n_jobs=1)),
    ])


class WalkForwardMetaFilter:
    """Precomputes leakage-free probabilities for every candidate signal in ``df``."""

    def __init__(self, df: pd.DataFrame, strategy: StrategyConfig, cfg: MetaFilterConfig) -> None:
        self.cfg = cfg
        data = df.sort_values("timestamp").reset_index(drop=True)
        n = len(data)
        sig = donchian_signals(data["high"].to_numpy(float), data["low"].to_numpy(float),
                               data["close"].to_numpy(float), strategy.lookback)
        lab_in = data[["timestamp", "open", "high", "low", "close"]].copy()
        lab_in["sig"] = sig
        events = generate_meta_labels(
            lab_in, signal_col="sig", profit_multiplier=strategy.profit_multiplier,
            stop_multiplier=strategy.stop_multiplier, vertical_horizon=strategy.horizon,
            volatility_window=strategy.vol_window, min_volatility=strategy.min_daily_vol)
        pos = pd.Series(np.arange(n), index=pd.to_datetime(data["timestamp"]))
        events = events.copy()
        events["t_idx"] = pos.loc[pd.to_datetime(events["signal_timestamp"])].to_numpy() if len(events) else []
        events["end_idx"] = pos.loc[pd.to_datetime(events["event_end"])].to_numpy() if len(events) else []

        feats = compute_tier_a_features(data)
        X = feats[TIER_A_FEATURE_NAMES].to_numpy(dtype=float)
        if cfg.include_side_feature:
            X = np.column_stack([X, sig.astype(float)])
        self.feature_names = list(TIER_A_FEATURE_NAMES) + (["side"] if cfg.include_side_feature else [])

        self.events = events.reset_index(drop=True)
        self.prob: dict[int, float] = {}
        self.refits: list[dict[str, Any]] = []
        if not cfg.enabled or len(events) == 0:
            return

        t_idx = self.events["t_idx"].to_numpy(int)
        end_idx = self.events["end_idx"].to_numpy(int)
        y = self.events["meta_label"].to_numpy(int)
        start = strategy.lookback + 1
        refit_points = list(range(start, n, cfg.retrain_every)) + [n]
        for r, r_next in zip(refit_points[:-1], refit_points[1:]):
            seg = np.flatnonzero((t_idx >= r) & (t_idx < r_next))
            if seg.size == 0:
                continue
            train = end_idx < r                  # outcome fully resolved before refit bar
            n_tr = int(train.sum())
            info = {"refit_index": r, "refit_date": str(pd.Timestamp(data["timestamp"].iloc[r]).date()),
                    "n_train": n_tr, "positives": int(y[train].sum()),
                    "max_train_event_end_index": int(end_idx[train].max()) if n_tr else None,
                    "n_scored": int(seg.size)}
            if n_tr >= cfg.min_train_events and 0 < y[train].sum() < n_tr:
                model = _pipeline(cfg)
                model.fit(X[t_idx[train]], y[train])
                probs = model.predict_proba(X[t_idx[seg]])[:, 1]
                for t, pr in zip(t_idx[seg], probs):
                    self.prob[int(t)] = float(pr)
                info["fitted"] = True
            else:
                info["fitted"] = False
                info["reason"] = "insufficient resolved events or single class"
            self.refits.append(info)

    # -- approval hook for the backtester --------------------------------------
    def approve(self, t: int, side: int) -> tuple[bool, float | None, str]:
        if not self.cfg.enabled:
            return True, None, "filter disabled"
        p = self.prob.get(t)
        if p is None:
            return (self.cfg.warmup_policy == "take"), None, "no model yet (warm-up)"
        return p >= self.cfg.threshold, p, "scored"

    # -- out-of-sample diagnostics ----------------------------------------------
    def diagnostics(self, start_idx: int = 0, end_idx: int | None = None) -> dict[str, Any]:
        if not self.cfg.enabled:
            return {"enabled": False}
        ev = self.events
        mask = ev["t_idx"].isin(list(self.prob.keys())) & (ev["t_idx"] >= start_idx)
        if end_idx is not None:
            mask &= ev["t_idx"] <= end_idx
        scored = ev[mask]
        out: dict[str, Any] = {"enabled": True, "n_scored": int(len(scored)),
                               "n_candidates": int(len(ev)), "refits": self.refits,
                               "features": self.feature_names, "threshold": self.cfg.threshold,
                               "undefined": {}}
        if len(scored) == 0:
            out["undefined"]["all"] = "no out-of-sample predictions in the evaluation window"
            return out
        y = scored["meta_label"].to_numpy(int)
        p = np.array([self.prob[int(t)] for t in scored["t_idx"]])
        base = float(y.mean())
        out["base_rate"] = base
        out["brier"] = float(brier_score_loss(y, p))
        out["brier_base_rate"] = float(brier_score_loss(y, np.full_like(p, base)))
        out["brier_skill"] = (1 - out["brier"] / out["brier_base_rate"]) if out["brier_base_rate"] > 0 else None
        if 0 < y.sum() < len(y):
            out["auc"] = float(roc_auc_score(y, p))
            out["log_loss"] = float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6)))
        else:
            out["auc"] = None
            out["log_loss"] = None
            out["undefined"]["auc"] = "only one outcome class in the evaluation window"
        take = p >= self.cfg.threshold
        out["precision_at_threshold"] = float(y[take].mean()) if take.any() else None
        out["selected_fraction"] = float(take.mean())
        bins = np.linspace(0, 1, 6)
        cal = []
        for lo, hi in zip(bins[:-1], bins[1:]):
            m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
            if m.any():
                cal.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": int(m.sum()), "mean_pred": float(p[m].mean()),
                            "observed": float(y[m].mean())})
        out["calibration"] = cal
        if len(scored) < 50:
            out["warning"] = f"Only {len(scored)} scored candidates: AUC/Brier estimates are very noisy."
        return out
