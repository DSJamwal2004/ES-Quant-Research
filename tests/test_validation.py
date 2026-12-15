"""
tests.test_validation
=====================
Stage 1.10 — Synthetic fixture validation tests.

Proves that the validation module correctly:
  - Passes clean rows
  - Detects OHLC consistency violations
  - Detects duplicate timestamps
  - Detects missing (null) required values
  - Detects negative volume
  - Warns on missing volume
  - Reports overall pass/fail correctly

Fixture
-------
tests/fixtures/synthetic_es_ohlcv.csv
  Contains valid rows, intentional ERROR rows, and intentional WARNING rows.
  This data is purely synthetic and is NEVER used for research.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.data.validation import (
    validate_ohlcv,
    ValidationReport,
    REQUIRED_COLUMNS,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SYNTHETIC_CSV = FIXTURES_DIR / "synthetic_es_ohlcv.csv"


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _load_synthetic() -> pd.DataFrame:
    """Load the synthetic fixture CSV with proper dtypes."""
    df = pd.read_csv(
        SYNTHETIC_CSV,
        parse_dates=["timestamp"],
    )
    return df


def _make_clean_df(n: int = 5) -> pd.DataFrame:
    """Create a minimal, fully valid OHLCV DataFrame for n rows."""
    dates = pd.date_range("2024-01-02", periods=n, freq="B")  # Business days
    data = {
        "timestamp": dates,
        "open":   [4800.00 + i * 10 for i in range(n)],
        "high":   [4815.00 + i * 10 for i in range(n)],
        "low":    [4790.00 + i * 10 for i in range(n)],
        "close":  [4810.00 + i * 10 for i in range(n)],
        "volume": [1_200_000 + i * 10_000 for i in range(n)],
    }
    return pd.DataFrame(data)


# ─────────────────────────────────────────────────────────────────────────────
# Tests — clean data
# ─────────────────────────────────────────────────────────────────────────────

class TestValidCleanData:
    """Validation must pass for well-formed data with no issues."""

    def test_clean_dataframe_passes(self) -> None:
        df = _make_clean_df(10)
        report = validate_ohlcv(df, source_label="test_clean")
        assert report.passed, (
            f"Expected clean DataFrame to pass. Errors: {report.errors}"
        )

    def test_clean_dataframe_has_no_errors(self) -> None:
        df = _make_clean_df(10)
        report = validate_ohlcv(df, source_label="test_clean")
        assert len(report.errors) == 0, (
            f"Unexpected errors on clean data: {report.errors}"
        )

    def test_report_has_correct_row_count(self) -> None:
        n = 7
        df = _make_clean_df(n)
        report = validate_ohlcv(df)
        assert report.row_count == n


# ─────────────────────────────────────────────────────────────────────────────
# Tests — required columns
# ─────────────────────────────────────────────────────────────────────────────

class TestRequiredColumns:
    """Validation must fail when required columns are missing."""

    def test_missing_close_column_fails(self) -> None:
        df = _make_clean_df(5).drop(columns=["close"])
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("required_columns" in i.check for i in report.errors)

    def test_missing_timestamp_fails(self) -> None:
        df = _make_clean_df(5).drop(columns=["timestamp"])
        report = validate_ohlcv(df)
        assert not report.passed

    @pytest.mark.parametrize("col", REQUIRED_COLUMNS)
    def test_each_required_column_missing_causes_failure(self, col: str) -> None:
        df = _make_clean_df(5).drop(columns=[col])
        report = validate_ohlcv(df)
        assert not report.passed, f"Dropping '{col}' should fail validation"


# ─────────────────────────────────────────────────────────────────────────────
# Tests — OHLC consistency
# ─────────────────────────────────────────────────────────────────────────────

class TestOHLCConsistency:
    """OHLC constraint violations must be detected as errors."""

    def test_high_less_than_open_detected(self) -> None:
        df = _make_clean_df(3)
        df.loc[1, "high"] = df.loc[1, "open"] - 5.0  # high < open → violation
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("ohlc_high_ge_open" in i.check for i in report.errors)

    def test_low_greater_than_close_detected(self) -> None:
        df = _make_clean_df(3)
        df.loc[1, "low"] = df.loc[1, "close"] + 5.0  # low > close → violation
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("ohlc_low_le_close" in i.check for i in report.errors)

    def test_high_less_than_low_detected(self) -> None:
        df = _make_clean_df(3)
        df.loc[1, "high"] = df.loc[1, "low"] - 1.0  # high < low → impossible
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("ohlc_high_ge_low" in i.check for i in report.errors)

    def test_high_less_than_close_detected(self) -> None:
        df = _make_clean_df(3)
        df.loc[1, "high"] = df.loc[1, "close"] - 2.0
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("ohlc_high_ge_close" in i.check for i in report.errors)

    def test_low_greater_than_open_detected(self) -> None:
        df = _make_clean_df(3)
        df.loc[1, "low"] = df.loc[1, "open"] + 10.0
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("ohlc_low_le_open" in i.check for i in report.errors)


# ─────────────────────────────────────────────────────────────────────────────
# Tests — duplicates
# ─────────────────────────────────────────────────────────────────────────────

class TestDuplicates:
    """Duplicate timestamps must be detected."""

    def test_duplicate_timestamp_fails(self) -> None:
        df = _make_clean_df(5)
        # Duplicate the second row
        df = pd.concat([df, df.iloc[[2]]], ignore_index=True)
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("duplicate_timestamps" in i.check for i in report.errors)

    def test_no_duplicates_passes(self) -> None:
        df = _make_clean_df(5)
        report = validate_ohlcv(df)
        assert not any("duplicate_timestamps" in i.check for i in report.errors)


# ─────────────────────────────────────────────────────────────────────────────
# Tests — missing / null values
# ─────────────────────────────────────────────────────────────────────────────

class TestMissingValues:
    """Null values in required price columns must be detected."""

    def test_null_open_fails(self) -> None:
        df = _make_clean_df(5)
        df.loc[2, "open"] = float("nan")
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("null_open" in i.check for i in report.errors)

    def test_null_close_fails(self) -> None:
        df = _make_clean_df(5)
        df.loc[3, "close"] = float("nan")
        report = validate_ohlcv(df)
        assert not report.passed

    def test_null_volume_is_warning_not_error(self) -> None:
        """Volume is expected but not strictly required — should warn, not fail."""
        df = _make_clean_df(5)
        df.loc[1, "volume"] = float("nan")
        report = validate_ohlcv(df)
        # Volume nulls are warnings, not errors — passed should still be True
        volume_issues = [i for i in report.warnings if "volume" in i.check]
        assert len(volume_issues) > 0, (
            "Missing volume should generate a WARNING"
        )
        assert report.passed, (
            "Missing volume alone should not fail validation (it is a WARNING)"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Tests — numeric integrity
# ─────────────────────────────────────────────────────────────────────────────

class TestNumericIntegrity:
    """Negative volume and non-positive prices must be detected."""

    def test_negative_volume_fails(self) -> None:
        df = _make_clean_df(5)
        df.loc[2, "volume"] = -1000
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("negative_volume" in i.check for i in report.errors)

    def test_zero_price_fails(self) -> None:
        df = _make_clean_df(5)
        df.loc[1, "close"] = 0.0
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("nonpositive_close" in i.check for i in report.errors)

    def test_negative_price_fails(self) -> None:
        df = _make_clean_df(5)
        df.loc[0, "open"] = -100.0
        report = validate_ohlcv(df)
        assert not report.passed

    def test_infinite_value_fails(self) -> None:
        df = _make_clean_df(5)
        df.loc[3, "high"] = float("inf")
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("infinite" in i.check for i in report.errors)


# ─────────────────────────────────────────────────────────────────────────────
# Tests — time integrity
# ─────────────────────────────────────────────────────────────────────────────

class TestTimeIntegrity:
    """Sort order violations must be detected."""

    def test_unsorted_timestamps_fail(self) -> None:
        df = _make_clean_df(5)
        # Swap rows 1 and 3 to break sort order
        df = df.iloc[[0, 2, 1, 3, 4]].reset_index(drop=True)
        report = validate_ohlcv(df)
        assert not report.passed
        assert any("timestamp_sort" in i.check for i in report.errors)


# ─────────────────────────────────────────────────────────────────────────────
# Tests — synthetic fixture integration
# ─────────────────────────────────────────────────────────────────────────────

class TestSyntheticFixture:
    """Run the validator against the synthetic fixture and verify it catches expected issues."""

    def test_fixture_file_exists(self) -> None:
        assert SYNTHETIC_CSV.exists(), (
            f"Synthetic fixture not found: {SYNTHETIC_CSV}"
        )

    def test_fixture_fails_validation(self) -> None:
        """The fixture intentionally contains errors — it must fail."""
        df = _load_synthetic()
        # Drop the 'notes' column which is not part of the schema
        df = df.drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        assert not report.passed, (
            "Synthetic fixture should FAIL validation (it contains intentional errors)"
        )

    def test_fixture_detects_duplicate_timestamp(self) -> None:
        df = _load_synthetic().drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        assert any("duplicate_timestamps" in i.check for i in report.errors), (
            "Fixture contains a duplicate timestamp that should be detected"
        )

    def test_fixture_detects_ohlc_violation(self) -> None:
        df = _load_synthetic().drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        ohlc_errors = [
            i for i in report.errors
            if i.check.startswith("ohlc_")
        ]
        assert len(ohlc_errors) > 0, (
            "Fixture contains a row where high < open — must be detected"
        )

    def test_fixture_detects_negative_volume(self) -> None:
        df = _load_synthetic().drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        assert any("negative_volume" in i.check for i in report.errors), (
            "Fixture contains negative volume — must be detected"
        )

    def test_fixture_detects_null_open(self) -> None:
        df = _load_synthetic().drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        assert any("null_open" in i.check for i in report.errors), (
            "Fixture contains a row with null open — must be detected"
        )

    def test_fixture_detects_missing_volume_warning(self) -> None:
        df = _load_synthetic().drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        volume_warnings = [i for i in report.warnings if "volume" in i.check]
        assert len(volume_warnings) > 0, (
            "Fixture contains a row with missing volume — should generate WARNING"
        )

    def test_report_to_dict_is_serialisable(self) -> None:
        df = _load_synthetic().drop(columns=["notes"], errors="ignore")
        report = validate_ohlcv(df, source_label="synthetic_fixture")
        d = report.to_dict()
        assert isinstance(d, dict)
        assert "passed" in d
        assert "issues" in d

    def test_report_print_summary_does_not_raise(self, capsys: pytest.CaptureFixture) -> None:
        df = _make_clean_df(5)
        report = validate_ohlcv(df)
        report.print_summary()  # Should not raise
        captured = capsys.readouterr()
        assert "Validation Report" in captured.out


# ─────────────────────────────────────────────────────────────────────────────
# Tests — provider interfaces
# ─────────────────────────────────────────────────────────────────────────────

# -----------------------------------------------------------------------------
# Tests -- provider interfaces
# -----------------------------------------------------------------------------

_RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def _has_files(subdir: str, pattern: str) -> bool:
    d = _RAW_DIR / subdir
    return d.is_dir() and any(d.glob(pattern))


# Licensed vendor samples live in gitignored data/raw/ and are never committed,
# so these integration tests skip (rather than fail) in CI and fresh clones.
needs_firstrate = pytest.mark.skipif(
    not _has_files("firstrate", "*.csv"),
    reason="FirstRate sample not present in data/raw/firstrate (licensed, gitignored)",
)
needs_quantconnect = pytest.mark.skipif(
    not _has_files("quantconnect_validation", "*"),
    reason="QuantConnect sample not present in data/raw/quantconnect_validation (licensed, gitignored)",
)


class TestProviderInterfaces:
    """Provider implementations and interface contracts."""

    def test_firstrate_download_requires_credentials(self) -> None:
        from src.data.providers.firstrate import FirstRateProvider
        provider = FirstRateProvider()
        with pytest.raises((EnvironmentError, NotImplementedError)):
            provider.download()

    @needs_firstrate
    def test_firstrate_load_loads_real_sample_to_canonical_schema(self) -> None:
        from src.data.providers.firstrate import FirstRateProvider
        provider = FirstRateProvider()
        df = provider.load()
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 11
        for col in ["timestamp", "open", "high", "low", "close", "volume", "open_interest"]:
            assert col in df.columns, f"Missing canonical column: {col}"
        # Verify timezone is America/New_York
        assert str(df["timestamp"].dt.tz) == "America/New_York"
        # Verify validation passes
        report = provider.validate(df)
        assert report.passed, f"Validation failed: {report.errors}"

    def test_firstrate_metadata_returns_dict(self) -> None:
        from src.data.providers.firstrate import FirstRateProvider
        provider = FirstRateProvider()
        meta = provider.metadata()
        assert isinstance(meta, dict)
        assert meta["provider"] == "FirstRate"
        assert meta["instrument"] == "ES"
        assert meta["status"] in ("verified_sample", "pending_verification")

    def test_databento_download_requires_credentials(self) -> None:
        from src.data.providers.databento import DatabentoProvider
        provider = DatabentoProvider()
        with pytest.raises(EnvironmentError):
            provider.download()

    def test_databento_metadata_returns_dict(self) -> None:
        from src.data.providers.databento import DatabentoProvider
        provider = DatabentoProvider()
        meta = provider.metadata()
        assert isinstance(meta, dict)
        assert meta["provider"] == "Databento"
        assert meta["instrument"] == "ES"

    @needs_quantconnect
    def test_quantconnect_load_loads_validation_sample_to_canonical_schema(self) -> None:
        from src.data.providers.quantconnect import QuantConnectProvider
        provider = QuantConnectProvider()
        df = provider.load()
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 42
        for col in ["timestamp", "open", "high", "low", "close", "volume"]:
            assert col in df.columns, f"Missing canonical column: {col}"
        # Verify timezone is America/New_York
        assert str(df["timestamp"].dt.tz) == "America/New_York"
        # Verify validation passes
        report = provider.validate(df)
        assert report.passed, f"QuantConnect validation failed: {report.errors}"

    @needs_quantconnect
    def test_quantconnect_metadata_returns_dict(self) -> None:
        from src.data.providers.quantconnect import QuantConnectProvider
        provider = QuantConnectProvider()
        meta = provider.metadata()
        assert isinstance(meta, dict)
        assert meta["provider"] == "QuantConnect"
        assert meta["instrument"] == "ES"
        assert meta["status"] == "verified_validation_prototype"

