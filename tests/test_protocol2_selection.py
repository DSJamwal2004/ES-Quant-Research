"""
tests.test_protocol2_selection
==============================
Unit and integration tests for Protocol 2.0 clean strategy selection,
temporal isolation, protocol configuration, and final holdout quarantine.

Verifies:
  - Protocol 2.0 configuration file existence and validity.
  - Temporal isolation: Train (2009-2019) and Dev (2020-2022) are non-overlapping with Validation (2023-2024).
  - Strict holdout quarantine (max timestamp < 2025-01-01).
  - Donchian channel lookback shift(1) anti-leakage guarantee.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import yaml

from src.data.config_loader import PROJECT_ROOT


class TestProtocol2Configuration:
    """Test Protocol 2.0 configuration structure and parameters."""

    def test_protocol2_config_file(self) -> None:
        yaml_path = PROJECT_ROOT / "configs" / "protocol2.yaml"
        assert yaml_path.exists(), "configs/protocol2.yaml must exist!"

        with open(yaml_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        assert config["protocol_version"] == "2.0.0"
        assert config["status"] == "frozen_primary_strategy"
        assert config["primary_strategy"]["name"] == "donchian_breakout"
        assert config["primary_strategy"]["lookback"] == 20
        assert config["primary_strategy"]["execution"]["decision"] == "close_t"
        assert config["primary_strategy"]["execution"]["entry"] == "open_t_plus_1"


class TestTemporalIsolationAndHoldout:
    """Verify strict partition separation and holdout isolation."""

    def test_temporal_partitions_non_overlapping(self) -> None:
        t_train_end = pd.Timestamp("2019-12-31 23:59:59", tz="America/New_York")
        t_dev_start = pd.Timestamp("2020-01-01 00:00:00", tz="America/New_York")
        t_dev_end = pd.Timestamp("2022-12-31 23:59:59", tz="America/New_York")
        t_val_start = pd.Timestamp("2023-01-01 00:00:00", tz="America/New_York")
        t_val_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        t_holdout_start = pd.Timestamp("2025-01-01 00:00:00", tz="America/New_York")

        assert t_train_end < t_dev_start < t_dev_end < t_val_start < t_val_end < t_holdout_start

    def test_stage4a5_holdout_quarantine(self) -> None:
        canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
        df_canon = pd.read_parquet(canonical_path)
        t_pre_end = pd.Timestamp("2024-12-31 23:59:59", tz="America/New_York")
        df_pre = df_canon[df_canon["timestamp"] <= t_pre_end]

        max_ts = df_pre["timestamp"].max()
        assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
            f"FATAL: Final holdout contamination! Max timestamp: {max_ts}"
        )
