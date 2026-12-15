"""
src.data.quality
================
Research-grade data-quality diagnostics for daily OHLCV futures series.

Complements ``src.data.validation`` (schema/consistency) with the statistical checks whose
absence let a synthetic, spliced series pass as "validated" (see DATA_QUALITY_AUDIT.md):

  * extreme returns (absolute ceiling and robust MAD z-score)
  * splice / level-discontinuity detection (extreme move reversed by an opposite move)
  * stale prices (runs of identical closes) and zero-range bars
  * calendar anomalies (long gaps, weekend bars, abnormal sessions per year)
  * volatility-signature diagnostics (per-year vol; suspiciously constant volatility)
  * OHLC consistency, non-positive prices, NaNs, duplicates

The report never modifies data. It returns findings with severities so a researcher can
decide; nothing is silently repaired.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass
class QualityIssue:
    severity: str           # "error" | "warning" | "info"
    code: str
    message: str
    count: int = 0
    examples: list[str] = field(default_factory=list)


@dataclass
class QualityReport:
    n_rows: int
    start: str | None
    end: str | None
    status: str                                   # "pass" | "warn" | "fail"
    issues: list[QualityIssue]
    yearly: list[dict[str, Any]]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d


def _day_strings(ts: pd.Series) -> list[str]:
    t = pd.to_datetime(ts)
    if t.dt.tz is not None:
        t = t.dt.tz_localize(None)
    return t.dt.strftime("%Y-%m-%d").tolist()


def assess_quality(df: pd.DataFrame, *, abs_return_limit: float = 0.10, robust_z_limit: float = 12.0,
                   stale_run: int = 5, splice_window: int = 90, max_gap_days: int = 5) -> QualityReport:
    """Run all diagnostics on a daily OHLCV frame with a ``timestamp`` column."""
    issues: list[QualityIssue] = []
    n = len(df)
    if n == 0:
        return QualityReport(0, None, None, "fail", [QualityIssue("error", "empty", "Dataset is empty.")], [], {})

    data = df.sort_values("timestamp").reset_index(drop=True)
    days = _day_strings(data["timestamp"])
    o, h, l, c = (data[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))

    # --- structural -------------------------------------------------------
    dups = int(data["timestamp"].duplicated().sum())
    if dups:
        issues.append(QualityIssue("error", "duplicate_timestamps", "Duplicate timestamps.", dups))
    nan_rows = int(data[["open", "high", "low", "close"]].isna().any(axis=1).sum())
    if nan_rows:
        issues.append(QualityIssue("error", "missing_prices", "Rows with missing OHLC values.", nan_rows))
    nonpos = int((data[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    if nonpos:
        issues.append(QualityIssue("error", "non_positive_prices", "Non-positive prices.", nonpos))
    bad = (h < np.maximum(o, c)) | (l > np.minimum(o, c)) | (h < l)
    if bad.any():
        idx = np.flatnonzero(bad)
        issues.append(QualityIssue("error", "ohlc_inconsistent", "High/Low inconsistent with Open/Close.",
                                   int(bad.sum()), [days[i] for i in idx[:5]]))

    # --- returns ------------------------------------------------------------
    with np.errstate(divide="ignore", invalid="ignore"):
        lr = np.diff(np.log(c))
    lr = np.where(np.isfinite(lr), lr, np.nan)
    med = np.nanmedian(lr) if lr.size else 0.0
    mad = np.nanmedian(np.abs(lr - med)) * 1.4826 if lr.size else 0.0
    rz = np.abs(lr - med) / mad if mad > 0 else np.zeros_like(lr)
    extreme = (np.abs(lr) > abs_return_limit) | (rz > robust_z_limit)
    ext_idx = np.flatnonzero(np.nan_to_num(extreme, nan=False)) + 1  # index into bars
    if ext_idx.size:
        issues.append(QualityIssue(
            "warning", "extreme_returns",
            f"Daily moves beyond {abs_return_limit:.0%} or {robust_z_limit:.0f} robust sigmas. Verify against an "
            "independent source (roll/splice/bad tick?).",
            int(ext_idx.size), [f"{days[i]} ({lr[i-1]:+.2%})" for i in ext_idx[:8]]))

    # --- splice detection: large move reversed by an opposite large move -----
    splices: list[str] = []
    big = [i for i in ext_idx if np.abs(lr[i - 1]) > abs_return_limit]
    for a_pos, a in enumerate(big):
        for b in big[a_pos + 1:]:
            if b - a > splice_window:
                break
            ra, rb = lr[a - 1], lr[b - 1]
            if np.sign(ra) != np.sign(rb) and abs(ra + rb) < 0.5 * max(abs(ra), abs(rb)):
                splices.append(f"{days[a]} {ra:+.1%} ... {days[b]} {rb:+.1%} ({b - a} sessions)")
    if splices:
        issues.append(QualityIssue(
            "error", "suspected_splice",
            "A large move is reversed by an opposite large move shortly after: the block between them is on a "
            "different price scale (typical of a pasted segment or broken back-adjustment).",
            len(splices), splices[:5]))
    else:
        jumps = [i for i in big]
        if jumps:
            issues.append(QualityIssue("warning", "level_jump", "Unreversed extreme moves (possible roll gap).",
                                       len(jumps), [days[i] for i in jumps[:5]]))

    # --- stale prices and zero-range bars ------------------------------------
    same = np.r_[False, np.diff(c) == 0]
    run, longest, stale_examples = 0, 0, []
    for i, s in enumerate(same):
        run = run + 1 if s else 0
        longest = max(longest, run)
        if run == stale_run - 1:
            stale_examples.append(days[i])
    if stale_examples:
        issues.append(QualityIssue("warning", "stale_prices", f"Runs of >= {stale_run} identical closes.",
                                   len(stale_examples), stale_examples[:5]))
    zr = int(((h - l) == 0).sum())
    if zr:
        issues.append(QualityIssue("info", "zero_range_bars", "Bars with High == Low.", zr))

    # --- calendar ------------------------------------------------------------
    t = pd.to_datetime(pd.Series(days))
    gaps = t.diff().dt.days.fillna(1).to_numpy()
    long_gaps = np.flatnonzero(gaps > max_gap_days)
    if long_gaps.size:
        issues.append(QualityIssue("warning", "calendar_gaps", f"Gaps longer than {max_gap_days} calendar days.",
                                   int(long_gaps.size), [f"{days[i-1]}→{days[i]}" for i in long_gaps[:5]]))
    wk = int((t.dt.dayofweek >= 5).sum())
    if wk:
        issues.append(QualityIssue("info", "weekend_bars",
                                   "Bars dated on weekends (check session-date convention).", wk))

    # --- yearly volatility signature ----------------------------------------
    frame = pd.DataFrame({"year": t.dt.year.to_numpy()[1:], "lr": lr})
    yearly = []
    for y, g in frame.groupby("year"):
        x = g["lr"].dropna()
        clean = x[np.abs(x) <= abs_return_limit]
        yearly.append({
            "year": int(y), "sessions": int(len(x) + (1 if y == frame["year"].iloc[0] else 0)),
            "return": float(np.expm1(x.sum())) if len(x) else None,
            "ann_vol": float(clean.std(ddof=1) * np.sqrt(252)) if len(clean) > 2 else None,
            "max_abs_move": float(x.abs().max()) if len(x) else None,
        })
    full_years = [y for y in yearly if y["sessions"] >= 200 and y["ann_vol"]]
    for y in yearly:
        if y["sessions"] >= 200 and not (240 <= y["sessions"] <= 256):
            issues.append(QualityIssue("info", "session_count",
                                       f"{y['year']} has {y['sessions']} sessions (expected ~250-253).", 1))
    vol_cv = None
    if len(full_years) >= 5:
        vols = np.array([y["ann_vol"] for y in full_years])
        # Robust dispersion (IQR / median) so one or two crisis years cannot mask the signature.
        q25, q50, q75 = np.percentile(vols, [25, 50, 75])
        vol_cv = float((q75 - q25) / q50)
        if vol_cv < 0.15:
            issues.append(QualityIssue(
                "warning", "constant_volatility_signature",
                f"Annualised volatility is nearly constant across {len(full_years)} years (IQR/median={vol_cv:.2f}). "
                "Real equity-index futures show strong volatility clustering (IQR/median typically > 0.3); "
                "this pattern is characteristic of simulated data.", len(full_years)))
        if q50 < 0.08:
            issues.append(QualityIssue(
                "info", "low_volatility_level",
                f"Median yearly volatility {q50:.1%} is unusually low for an equity-index future (ES ~12-20%).",
                len(full_years)))

    clean_all = lr[np.isfinite(lr) & (np.abs(lr) <= abs_return_limit)]
    summary = {
        "ann_vol_ex_extremes": float(np.std(clean_all, ddof=1) * np.sqrt(252)) if clean_all.size > 2 else None,
        "excess_kurtosis_ex_extremes": float(pd.Series(clean_all).kurt()) if clean_all.size > 3 else None,
        "yearly_vol_cv": vol_cv,
        "longest_identical_close_run": int(longest + 1 if longest else 0),
        "first_close": float(c[0]), "last_close": float(c[-1]),
    }
    sev = {i.severity for i in issues}
    status = "fail" if "error" in sev else ("warn" if "warning" in sev else "pass")
    return QualityReport(n, days[0], days[-1], status, issues, yearly, summary)
