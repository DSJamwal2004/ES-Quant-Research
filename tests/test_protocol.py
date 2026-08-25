"""
tests.test_protocol
===================
Unit tests verifying the Master Research Protocol configuration, temporal partition
integrity, feature tier registries, and anti-leakage boundaries.

Verifies:
  - research_protocol.yaml loads cleanly and contains all required sections.
  - Temporal splits (Train, Development, Validation, Holdout) are strictly non-overlapping
    and in ascending chronological sequence.
  - Final holdout is strictly chronological after all training/development data.
  - ml_features.yaml loads cleanly and Tier A core features exist in the feature matrix.
  - No future label fields are included in feature registries.
  - Protocol versioning is strictly enforced (version 1.0.0).
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest
import yaml

from src.data.config_loader import PROJECT_ROOT


@pytest.fixture
def protocol_config() -> dict:
    config_path = PROJECT_ROOT / "configs" / "research_protocol.yaml"
    assert config_path.exists(), f"Missing {config_path}"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@pytest.fixture
def ml_features_config() -> dict:
    config_path = PROJECT_ROOT / "configs" / "ml_features.yaml"
    assert config_path.exists(), f"Missing {config_path}"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class TestResearchProtocolIntegrity:
    """Test protocol parameters and temporal partition boundaries."""

    def test_protocol_version_and_status(self, protocol_config: dict) -> None:
        assert protocol_config["protocol_version"] == "1.0.0"
        assert protocol_config["status"] == "frozen"

    def test_required_top_level_sections(self, protocol_config: dict) -> None:
        required_keys = [
            "protocol_version",
            "status",
            "temporal_splits",
            "primary_strategy",
            "triple_barrier",
            "meta_labeling",
            "validation_protocol",
            "metrics",
            "experiments",
        ]
        for key in required_keys:
            assert key in protocol_config, f"Missing required protocol key '{key}'"

    def test_temporal_splits_non_overlapping_and_chronological(self, protocol_config: dict) -> None:
        splits = protocol_config["temporal_splits"]
        train = splits["train"]
        dev = splits["development"]
        val = splits["validation"]
        holdout = splits["final_holdout"]

        t_train_start = pd.Timestamp(train["start_date"])
        t_train_end = pd.Timestamp(train["end_date"])
        t_dev_start = pd.Timestamp(dev["start_date"])
        t_dev_end = pd.Timestamp(dev["end_date"])
        t_val_start = pd.Timestamp(val["start_date"])
        t_val_end = pd.Timestamp(val["end_date"])
        t_holdout_start = pd.Timestamp(holdout["start_date"])
        t_holdout_end = pd.Timestamp(holdout["end_date"])

        # Strict chronological ordering
        assert t_train_start < t_train_end
        assert t_train_end < t_dev_start, "Train overlaps with Development!"
        assert t_dev_start < t_dev_end
        assert t_dev_end < t_val_start, "Development overlaps with Validation!"
        assert t_val_start < t_val_end
        assert t_val_end < t_holdout_start, "Validation overlaps with Final Holdout!"
        assert t_holdout_start < t_holdout_end

    def test_primary_strategy_parameters(self, protocol_config: dict) -> None:
        strat = protocol_config["primary_strategy"]
        assert strat["name"] == "bollinger_mean_reversion"
        assert strat["lookback_period"] == 20
        assert strat["num_std"] == 2.0
        assert strat["execution_contract"]["execution_lag"] == 1


class TestMLFeatureTiers:
    """Test feature tier registries and column availability."""

    def test_ml_features_config_structure(self, ml_features_config: dict) -> None:
        assert "tier_a_core" in ml_features_config
        assert "tier_b_candidate" in ml_features_config
        assert "tier_c_experimental" in ml_features_config

    def test_tier_a_features_exist_in_full_dataset(self, ml_features_config: dict) -> None:
        features_path = PROJECT_ROOT / "data" / "processed" / "es_features_full.parquet"
        if features_path.exists():
            df_feat = pd.read_parquet(features_path)
            tier_a_names = [f["name"] for f in ml_features_config["tier_a_core"]]
            for feat_name in tier_a_names:
                assert feat_name in df_feat.columns, f"Tier A feature '{feat_name}' missing in dataset!"

    def test_no_future_labels_in_feature_tiers(self, ml_features_config: dict) -> None:
        tier_a_names = [f["name"] for f in ml_features_config["tier_a_core"]]
        tier_b_names = ml_features_config["tier_b_candidate"]
        all_features = set(tier_a_names) | set(tier_b_names)

        forbidden = ["meta_label", "tbm_label", "return_at_touch", "barrier_hit", "exit_price", "event_end"]
        for f in forbidden:
            assert f not in all_features, f"Forbidden label column '{f}' found in feature registry!"
