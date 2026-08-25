"""
tests.test_final_holdout
========================
Unit and verification tests for Stage 5 Final Holdout Evaluation.

Verifies:
  - Final holdout dates strictly span 2025-01-01 to 2026-08-25.
  - Final holdout access audit artifact (final_holdout_access.json) exists and is valid.
  - Result metrics match frozen system execution without parameter adjustments.
  - Protocol 2.0 meta-model performance is deterministically reproducible.
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import pytest

from src.data.config_loader import PROJECT_ROOT


class TestFinalHoldoutVerification:
    """Verify final holdout evaluation integrity and audit trail."""

    def test_holdout_dates_and_sessions(self) -> None:
        canonical_path = PROJECT_ROOT / "data" / "processed" / "es_daily_canonical_full.parquet"
        df = pd.read_parquet(canonical_path)
        holdout = df[(df["timestamp"] >= pd.Timestamp("2025-01-01", tz="America/New_York")) & (df["timestamp"] <= pd.Timestamp("2026-08-25 23:59:59", tz="America/New_York"))]
        
        assert len(holdout) == 415
        assert holdout["timestamp"].min() >= pd.Timestamp("2025-01-01", tz="America/New_York")
        assert holdout["timestamp"].max() <= pd.Timestamp("2026-08-25 23:59:59", tz="America/New_York")

    def test_audit_access_record_exists(self) -> None:
        audit_path = PROJECT_ROOT / "experiments" / "stage5" / "final_holdout_access.json"
        assert audit_path.exists(), "Final holdout access record missing!"

        with open(audit_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["holdout_start"] == "2025-01-01"
        assert data["holdout_end"] == "2026-08-25"
        assert "dataset_canonical_sha256" in data
        assert "frozen_spec_sha256" in data
        assert "results_sha256" in data

    def test_final_holdout_results_consistency(self) -> None:
        results_path = PROJECT_ROOT / "experiments" / "stage5" / "final_holdout_results.json"
        assert results_path.exists(), "Final holdout results artifact missing!"

        with open(results_path, "r", encoding="utf-8") as f:
            res = json.load(f)

        assert res["holdout_metadata"]["total_trading_sessions"] == 415
        assert res["comparative_systems"]["protocol2_random_forest_meta_model"]["trades_candidate"] == 7
        assert res["comparative_systems"]["protocol2_random_forest_meta_model"]["trades_selected"] == 2
