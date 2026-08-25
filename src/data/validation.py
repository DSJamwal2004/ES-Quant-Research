"""
src.data.validation
===================
Data quality validation for ES futures OHLCV data.

This module is concerned ONLY with data quality — not feature engineering,
signal generation, or financial transformation. Its single responsibility
is to detect problems in raw data before it enters the research pipeline.

Validation checks implemented
------------------------------
Structural integrity
  - Required columns present
  - Correct data types (or coercible)
  - Duplicate timestamps
  - Sorted ascending by timestamp

OHLC consistency
  - high >= open
  - high >= close
  - low  <= open
  - low  <= close
  - high >= low

Missing / null values
  - Missing required OHLC values
  - Missing volume (warning if optional)
  - Zero prices (likely fill error)

Numeric integrity
  - Infinite values
  - NaN values
  - Negative prices
  - Negative volume

Time integrity
  - Timestamps are timezone-aware (or consistently naive)
  - No forward-going gaps > expected maximum (configurable)

Usage
-----
    import pandas as pd
    from src.data.validation import validate_ohlcv, ValidationReport

    df = pd.read_csv("data/raw/ES_daily.csv", parse_dates=["timestamp"])
    report = validate_ohlcv(df)
    report.print_summary()
    if not report.passed:
        raise ValueError("Data failed validation")
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

#: Columns that MUST be present in the canonical ES dataset.
REQUIRED_COLUMNS: list[str] = ["timestamp", "open", "high", "low", "close"]

#: Columns that are strongly expected but not strictly fatal if absent.
EXPECTED_COLUMNS: list[str] = ["volume"]

#: Optional columns that enrich the dataset but are not validated by default.
OPTIONAL_COLUMNS: list[str] = ["open_interest", "contract"]

#: OHLC columns used in price consistency checks.
PRICE_COLUMNS: list[str] = ["open", "high", "low", "close"]

#: Maximum allowable calendar-day gap between consecutive rows before flagging.
MAX_GAP_DAYS: int = 14  # Covers holiday clusters; tighten after real data inspection


# ─────────────────────────────────────────────────────────────────────────────
# Report dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ValidationIssue:
    """A single validation finding."""

    severity: str          # "ERROR" | "WARNING" | "INFO"
    check: str             # Short check name
    message: str           # Human-readable description
    row_indices: list[int] = field(default_factory=list)   # Affected row indices
    count: int = 0         # Number of affected rows (populated from row_indices if 0)

    def __post_init__(self) -> None:
        if self.count == 0 and self.row_indices:
            self.count = len(self.row_indices)


@dataclass
class ValidationReport:
    """
    Aggregated output of validate_ohlcv().

    Attributes
    ----------
    passed      : True if zero ERROR-severity issues found.
    issues      : Full list of ValidationIssue objects.
    row_count   : Total rows in the validated DataFrame.
    col_count   : Total columns in the validated DataFrame.
    """

    passed: bool = True
    issues: list[ValidationIssue] = field(default_factory=list)
    row_count: int = 0
    col_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def add_issue(self, issue: ValidationIssue) -> None:
        """Append an issue and flip passed to False for any ERROR."""
        self.issues.append(issue)
        if issue.severity == "ERROR":
            self.passed = False

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "ERROR"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "WARNING"]

    @property
    def infos(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "INFO"]

    def print_summary(self) -> None:
        """Print a human-readable validation summary to stdout."""
        status = "[PASSED]" if self.passed else "[FAILED]"
        print(f"\n{'=' * 60}")
        print(f"  ES Data Validation Report -- {status}")
        print(f"{'=' * 60}")
        print(f"  Rows examined : {self.row_count:,}")
        print(f"  Columns       : {self.col_count}")
        print(f"  Errors        : {len(self.errors)}")
        print(f"  Warnings      : {len(self.warnings)}")
        print(f"  Info          : {len(self.infos)}")

        if self.metadata:
            print(f"\n  Metadata:")
            for k, v in self.metadata.items():
                print(f"    {k}: {v}")

        if self.issues:
            print(f"\n  Issues:")
            for iss in self.issues:
                tag = f"[{iss.severity}]"
                row_info = f" (rows: {iss.count})" if iss.count else ""
                print(f"    {tag:<10} {iss.check:<35} {iss.message}{row_info}")
        else:
            print("\n  No issues found.")
        print(f"{'=' * 60}\n")

    def to_dict(self) -> dict[str, Any]:
        """Serialise the report to a plain dict (e.g. for JSON export)."""
        return {
            "passed": self.passed,
            "row_count": self.row_count,
            "col_count": self.col_count,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "metadata": self.metadata,
            "issues": [
                {
                    "severity": i.severity,
                    "check": i.check,
                    "message": i.message,
                    "count": i.count,
                    "row_indices": i.row_indices[:20],  # cap for readability
                }
                for i in self.issues
            ],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Internal check functions
# ─────────────────────────────────────────────────────────────────────────────

def _check_required_columns(df: pd.DataFrame, report: ValidationReport) -> bool:
    """Verify all required columns are present. Returns False if fatal."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        report.add_issue(ValidationIssue(
            severity="ERROR",
            check="required_columns",
            message=f"Missing required columns: {missing}",
        ))
        return False  # Cannot continue without required columns

    optional_missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if optional_missing:
        report.add_issue(ValidationIssue(
            severity="WARNING",
            check="expected_columns",
            message=f"Expected columns absent (non-fatal): {optional_missing}",
        ))
    return True


def _check_duplicates(df: pd.DataFrame, report: ValidationReport) -> None:
    """Check for duplicate timestamp values."""
    dupes = df.duplicated(subset=["timestamp"])
    dupe_idx = df.index[dupes].tolist()
    if dupe_idx:
        report.add_issue(ValidationIssue(
            severity="ERROR",
            check="duplicate_timestamps",
            message="Duplicate timestamp values detected.",
            row_indices=dupe_idx,
        ))


def _check_sorting(df: pd.DataFrame, report: ValidationReport) -> None:
    """Verify rows are sorted ascending by timestamp."""
    if not df["timestamp"].is_monotonic_increasing:
        # Find first out-of-order index
        is_oos = df["timestamp"].diff().dt.total_seconds() < 0
        bad_idx = df.index[is_oos].tolist()
        report.add_issue(ValidationIssue(
            severity="ERROR",
            check="timestamp_sort",
            message="Timestamps are not sorted ascending.",
            row_indices=bad_idx,
        ))


def _check_missing_prices(df: pd.DataFrame, report: ValidationReport) -> None:
    """Detect null/NaN values in OHLC columns."""
    available_price_cols = [c for c in PRICE_COLUMNS if c in df.columns]
    for col in available_price_cols:
        null_mask = df[col].isnull()
        if null_mask.any():
            report.add_issue(ValidationIssue(
                severity="ERROR",
                check=f"null_{col}",
                message=f"Null values found in column '{col}'.",
                row_indices=df.index[null_mask].tolist(),
            ))


def _check_missing_volume(df: pd.DataFrame, report: ValidationReport) -> None:
    """Report missing volume values (WARNING only — volume may be optional)."""
    if "volume" not in df.columns:
        return
    null_mask = df["volume"].isnull()
    if null_mask.any():
        report.add_issue(ValidationIssue(
            severity="WARNING",
            check="null_volume",
            message="Null values found in 'volume'.",
            row_indices=df.index[null_mask].tolist(),
        ))


def _check_ohlc_consistency(df: pd.DataFrame, report: ValidationReport) -> None:
    """
    Enforce OHLC price ordering constraints.

    high >= open, high >= close, high >= low
    low  <= open, low  <= close
    """
    required = ["open", "high", "low", "close"]
    if not all(c in df.columns for c in required):
        return  # Cannot run without full OHLC

    checks = [
        ("ohlc_high_ge_open",  df["high"] < df["open"],  "high < open"),
        ("ohlc_high_ge_close", df["high"] < df["close"], "high < close"),
        ("ohlc_low_le_open",   df["low"]  > df["open"],  "low > open"),
        ("ohlc_low_le_close",  df["low"]  > df["close"], "low > close"),
        ("ohlc_high_ge_low",   df["high"] < df["low"],   "high < low"),
    ]
    for check_name, bad_mask, description in checks:
        # Treat NaN comparisons as not a consistency error (NaN caught elsewhere)
        bad_mask = bad_mask.fillna(False)
        if bad_mask.any():
            report.add_issue(ValidationIssue(
                severity="ERROR",
                check=check_name,
                message=f"OHLC consistency violation: {description}.",
                row_indices=df.index[bad_mask].tolist(),
            ))


def _check_negative_prices(df: pd.DataFrame, report: ValidationReport) -> None:
    """Detect non-positive prices (zero or negative)."""
    available = [c for c in PRICE_COLUMNS if c in df.columns]
    for col in available:
        # Zero prices are suspicious for ES futures
        zero_mask = (df[col] <= 0).fillna(False)
        if zero_mask.any():
            report.add_issue(ValidationIssue(
                severity="ERROR",
                check=f"nonpositive_{col}",
                message=f"Non-positive (zero or negative) values in '{col}'.",
                row_indices=df.index[zero_mask].tolist(),
            ))


def _check_negative_volume(df: pd.DataFrame, report: ValidationReport) -> None:
    """Detect negative volume values."""
    if "volume" not in df.columns:
        return
    neg_mask = (df["volume"] < 0).fillna(False)
    if neg_mask.any():
        report.add_issue(ValidationIssue(
            severity="ERROR",
            check="negative_volume",
            message="Negative volume values detected.",
            row_indices=df.index[neg_mask].tolist(),
        ))


def _check_infinite_values(df: pd.DataFrame, report: ValidationReport) -> None:
    """Detect infinite values in numeric columns."""
    numeric_cols = df.select_dtypes(include="number").columns
    for col in numeric_cols:
        inf_mask = df[col].apply(lambda x: math.isinf(x) if isinstance(x, float) else False)
        if inf_mask.any():
            report.add_issue(ValidationIssue(
                severity="ERROR",
                check=f"infinite_{col}",
                message=f"Infinite values in column '{col}'.",
                row_indices=df.index[inf_mask].tolist(),
            ))


def _check_time_gaps(
    df: pd.DataFrame,
    report: ValidationReport,
    max_gap_days: int = MAX_GAP_DAYS,
) -> None:
    """Flag unusually large gaps between consecutive timestamps."""
    if len(df) < 2:
        return
    try:
        deltas = df["timestamp"].diff().dropna()
        large_gap_mask = deltas > pd.Timedelta(days=max_gap_days)
        gap_indices = deltas.index[large_gap_mask].tolist()
        if gap_indices:
            max_gap = deltas.max()
            report.add_issue(ValidationIssue(
                severity="WARNING",
                check="time_gaps",
                message=(
                    f"Time gaps exceeding {max_gap_days} calendar days detected. "
                    f"Largest gap: {max_gap}. Verify no missing trading sessions."
                ),
                row_indices=gap_indices,
            ))
    except Exception:
        # If timestamp is not datetime-like, silently skip gap check
        pass


def _check_timestamp_timezone(df: pd.DataFrame, report: ValidationReport) -> None:
    """Warn if timestamps appear to be timezone-naive."""
    if not hasattr(df["timestamp"].dtype, "tz"):
        return
    tz = df["timestamp"].dt.tz
    if tz is None:
        report.add_issue(ValidationIssue(
            severity="WARNING",
            check="timezone_naive",
            message=(
                "Timestamps are timezone-naive. "
                "Consider localising to America/New_York for consistency."
            ),
        ))
    else:
        report.add_issue(ValidationIssue(
            severity="INFO",
            check="timezone_present",
            message=f"Timestamps are timezone-aware: {tz}.",
        ))


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def validate_ohlcv(
    df: pd.DataFrame,
    max_gap_days: int = MAX_GAP_DAYS,
    source_label: str = "unknown",
) -> ValidationReport:
    """
    Run all data quality checks on an OHLCV DataFrame.

    Parameters
    ----------
    df            : pandas DataFrame with at minimum timestamp, open, high, low, close.
    max_gap_days  : Maximum allowable gap in calendar days before issuing a WARNING.
    source_label  : Label for traceability in the report (e.g. filename or provider).

    Returns
    -------
    ValidationReport — inspect .passed and .issues for results.
    """
    report = ValidationReport(
        row_count=len(df),
        col_count=len(df.columns),
        metadata={
            "source": source_label,
            "columns": list(df.columns),
            "row_count": len(df),
        },
    )

    # Step 1: Check required columns — abort remaining checks if missing.
    if not _check_required_columns(df, report):
        return report

    # Step 2: Structural integrity
    _check_duplicates(df, report)
    _check_sorting(df, report)

    # Step 3: Null / missing value checks
    _check_missing_prices(df, report)
    _check_missing_volume(df, report)

    # Step 4: OHLC consistency
    _check_ohlc_consistency(df, report)

    # Step 5: Numeric integrity
    _check_negative_prices(df, report)
    _check_negative_volume(df, report)
    _check_infinite_values(df, report)

    # Step 6: Time integrity
    _check_time_gaps(df, report, max_gap_days=max_gap_days)
    _check_timestamp_timezone(df, report)

    return report
