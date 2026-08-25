"""
tests.test_purged_cv
====================
Unit tests for Marcos López de Prado's Purged and Embargoed Cross-Validation.

Verifies:
  - Purging: Training observations with event intervals overlapping test folds are removed.
  - Embargo: Training observations within the post-test embargo buffer are removed.
  - Split generation: Produces chronological non-overlapping walk-forward test folds.
  - Preprocessing isolation: Scalers/transformers fit only on training indices without leakage.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import StandardScaler

from src.validation.purged_cv import PurgedWalkForwardCV, get_train_times


class TestPurgedCrossValidation:
    """Test purging and embargo mechanisms."""

    def test_purging_overlapping_events(self) -> None:
        """Events spanning into the test window must be purged from training."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        # Event 0: [Day 0, Day 4] -> overlaps with test [Day 3, Day 5] -> PURGED
        # Event 1: [Day 1, Day 2] -> strictly before Day 3 -> KEPT
        # Event 2: [Day 6, Day 8] -> strictly after Day 5 -> KEPT
        events = pd.DataFrame({
            "event_start": [dates[0], dates[1], dates[6]],
            "event_end": [dates[4], dates[2], dates[8]],
        })

        test_start = dates[3]
        test_end = dates[5]

        train_indices = get_train_times(
            events,
            test_start=test_start,
            test_end=test_end,
            embargo_dt=None,
        )

        assert 0 not in train_indices, "Event 0 overlaps test window and must be purged!"
        assert 1 in train_indices, "Event 1 ends before test window and must be kept!"
        assert 2 in train_indices, "Event 2 starts after test window and must be kept!"

    def test_embargo_filtering(self) -> None:
        """Events within the post-test embargo period must be removed from training."""
        dates = pd.date_range("2024-01-01", periods=10, freq="B", tz="America/New_York")
        events = pd.DataFrame({
            "event_start": [dates[1], dates[6], dates[8]],
            "event_end": [dates[2], dates[7], dates[9]],
        })

        test_start = dates[3]
        test_end = dates[5]
        embargo = pd.Timedelta(days=2)  # Embargoes up to Day 7

        train_indices = get_train_times(
            events,
            test_start=test_start,
            test_end=test_end,
            embargo_dt=embargo,
        )

        assert 0 in train_indices
        assert 1 not in train_indices, "Event 1 starts on Day 6 (<= Day 7 embargo) and must be embargoed!"
        assert 2 in train_indices, "Event 2 starts on Day 8 (> Day 7 embargo) and must be kept!"

    def test_purged_walk_forward_cv_splits(self) -> None:
        """PurgedWalkForwardCV generates valid walk-forward splits."""
        dates = pd.date_range("2020-01-01", periods=100, freq="B", tz="America/New_York")
        events = pd.DataFrame({
            "event_start": dates,
            "event_end": [d + pd.Timedelta(days=5) for d in dates],
        })

        cv = PurgedWalkForwardCV(n_splits=5, embargo_pct=0.01)
        splits = list(cv.split(events))
        assert len(splits) == 4  # 5 chunks -> 4 walk-forward folds

        for fold_idx, (train_idx, test_idx) in enumerate(splits):
            assert len(train_idx) > 0
            assert len(test_idx) > 0
            # Test indices must be strictly ahead of the earliest train indices
            assert test_idx[0] > train_idx[0]

    def test_fold_safe_preprocessing(self) -> None:
        """StandardScaler must be fitted only on training fold without full-dataset leakage."""
        rng = np.random.RandomState(42)
        X = rng.normal(loc=10.0, scale=5.0, size=(100, 3))
        dates = pd.date_range("2020-01-01", periods=100, freq="B", tz="America/New_York")
        events = pd.DataFrame({
            "event_start": dates,
            "event_end": [d + pd.Timedelta(days=2) for d in dates],
        })

        cv = PurgedWalkForwardCV(n_splits=3)
        for train_idx, test_idx in cv.split(events):
            scaler = StandardScaler()
            X_train_scaled = scaler.fit_transform(X[train_idx])
            X_test_scaled = scaler.transform(X[test_idx])

            # Check that scaler mean matches train fold, not full dataset
            assert np.allclose(scaler.mean_, np.mean(X[train_idx], axis=0))
            assert not np.allclose(scaler.mean_, np.mean(X, axis=0))
