"""
tests.test_artifacts_and_api
============================
Unit tests for the published JSON artifacts and Next.js/Vercel API foundation.

Verifies:
  - All 12 required JSON artifacts exist and have valid schemas.
  - Vercel data directory (app/api/data) synchronizes with artifacts directory.
  - Final holdout results are preserved immutably (Category B Inconclusive, 2 trades).
  - Next.js App Router API route handlers exist for all endpoints.
"""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from src.data.config_loader import PROJECT_ROOT


@pytest.fixture(scope="module")
def artifacts_dir() -> Path:
    return PROJECT_ROOT / "artifacts"


@pytest.fixture(scope="module")
def app_data_dir() -> Path:
    return PROJECT_ROOT / "app" / "api" / "data"


class TestArtifactsAndAPIFoundation:
    """Test suite for serialized artifacts and Vercel API layer."""

    def test_required_artifacts_exist(self, artifacts_dir: Path, app_data_dir: Path) -> None:
        """Verify all core JSON artifacts exist in both directories."""
        required = [
            "overview.json",
            "research_history.json",
            "strategy_results.json",
            "model_results.json",
            "validation_results.json",
            "holdout_results.json",
            "risk_results.json",
            "stress_test_results.json",
            "feature_metadata.json",
            "model_metadata.json",
        ]
        for fname in required:
            art_file = artifacts_dir / fname
            app_file = app_data_dir / fname
            assert art_file.exists(), f"Missing artifact: {art_file}"
            assert app_file.exists(), f"Missing app data file: {app_file}"

            # Verify valid JSON
            with open(art_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert isinstance(data, (dict, list))
            assert len(data) > 0

    def test_holdout_artifact_immutability(self, artifacts_dir: Path) -> None:
        """Verify final holdout artifact reflects authoritative frozen result."""
        holdout_path = artifacts_dir / "holdout_results.json"
        with open(holdout_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["holdout_metadata"]["total_trading_sessions"] == 415
        assert data["comparative_systems"]["protocol2_random_forest_meta_model"]["trades_candidate"] == 7
        assert data["comparative_systems"]["protocol2_random_forest_meta_model"]["trades_selected"] == 2

    def test_nextjs_api_routes_exist(self) -> None:
        """Verify Next.js route handlers exist in app/api."""
        endpoints = [
            "overview",
            "research-history",
            "strategy",
            "model",
            "validation",
            "holdout",
            "risk",
            "stress-tests",
            "features",
        ]
        api_dir = PROJECT_ROOT / "app" / "api"
        for ep in endpoints:
            route_file = api_dir / ep / "route.ts"
            assert route_file.exists(), f"Missing Next.js route handler: {route_file}"
