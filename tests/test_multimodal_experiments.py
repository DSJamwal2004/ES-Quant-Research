"""
tests.test_multimodal_experiments
=================================
Unit tests for Stage 3C multimodal dataset loading, feature alignment,
and holdout quarantine for E3, E4, E5, and E6.

Verifies:
  - E3 has exactly 13 Tier A technical features.
  - E4 has exactly 23 features (13 Tier A + 10 Macro).
  - E5 has exactly 19 features (13 Tier A + 6 News).
  - E6 has exactly 29 features (13 Tier A + 10 Macro + 6 News).
  - Final holdout (2025-2026) is quarantined across all multimodal experiments.
"""

from __future__ import annotations

import pandas as pd
import pytest

from src.models.baselines import load_multimodal_dataset


class TestMultimodalDatasetIntegrity:
    """Test multimodal experiment loading and holdout quarantine."""

    @pytest.mark.parametrize("exp_id,expected_cols", [
        ("E3", 13),
        ("E4", 23),
        ("E5", 19),
        ("E6", 29),
    ])
    def test_multimodal_feature_counts(self, exp_id: str, expected_cols: int) -> None:
        df_events, X, y, feat_names = load_multimodal_dataset(
            experiment_type=exp_id,
            start_date="2009-05-01",
            end_date="2024-12-31",
        )
        assert len(feat_names) == expected_cols
        assert X.shape[1] == expected_cols
        assert len(df_events) == len(X) == len(y)

    def test_multimodal_holdout_quarantine(self) -> None:
        """Every multimodal experiment must strictly enforce max timestamp < 2025-01-01."""
        for exp_id in ["E3", "E4", "E5", "E6"]:
            df_events, X, y, feat_names = load_multimodal_dataset(
                experiment_type=exp_id,
                start_date="2009-05-01",
                end_date="2024-12-31",
            )
            max_ts = df_events["timestamp"].max()
            assert max_ts < pd.Timestamp("2025-01-01", tz="America/New_York"), (
                f"FATAL: Final holdout leaked into {exp_id}! Max timestamp: {max_ts}"
            )
