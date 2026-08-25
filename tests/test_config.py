"""
tests.test_config
=================
Stage 0.4 — Basic environment and configuration tests.

Verifies:
  - Project config YAML loads correctly
  - All required data directories exist
  - Config has the required top-level keys
  - get_data_dirs() returns Path objects
  - Environment variables can be read safely (without requiring real values)
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from src.data.config_loader import (
    PROJECT_ROOT,
    load_project_config,
    load_data_sources_config,
    get_data_dirs,
)


class TestProjectConfig:
    """Tests for project.yaml loading and structure."""

    def test_load_project_config_returns_dict(self) -> None:
        config = load_project_config()
        assert isinstance(config, dict), "Config should be a dict"

    def test_project_config_has_required_top_level_keys(self) -> None:
        config = load_project_config()
        required_keys = ["project", "data", "logging"]
        for key in required_keys:
            assert key in config, f"Config missing top-level key: '{key}'"

    def test_project_section_has_asset(self) -> None:
        config = load_project_config()
        project = config["project"]
        assert "asset" in project, "project.asset is required"
        assert project["asset"] == "ES", (
            f"Primary asset must be ES, got: {project['asset']}"
        )

    def test_project_section_has_timezone(self) -> None:
        config = load_project_config()
        project = config["project"]
        assert "timezone" in project, "project.timezone is required"

    def test_data_section_has_directory_keys(self) -> None:
        config = load_project_config()
        data_section = config["data"]
        expected = ["raw_dir", "interim_dir", "processed_dir", "external_dir"]
        for key in expected:
            assert key in data_section, f"data config missing key: '{key}'"

    def test_project_root_is_a_directory(self) -> None:
        assert PROJECT_ROOT.is_dir(), (
            f"PROJECT_ROOT is not a directory: {PROJECT_ROOT}"
        )

    def test_project_root_contains_pyproject_toml(self) -> None:
        assert (PROJECT_ROOT / "pyproject.toml").exists(), (
            "pyproject.toml not found at project root"
        )


class TestDataSources:
    """Tests for data_sources.yaml loading."""

    def test_load_data_sources_config_returns_dict(self) -> None:
        config = load_data_sources_config()
        assert isinstance(config, dict)

    def test_data_sources_has_market_key(self) -> None:
        config = load_data_sources_config()
        assert "market" in config, "data_sources.yaml missing 'market' key"

    def test_market_primary_provider_is_firstrate(self) -> None:
        config = load_data_sources_config()
        assert config["market"]["primary_provider"] == "FirstRate"

    def test_market_instrument_is_es(self) -> None:
        config = load_data_sources_config()
        assert config["market"]["instrument"] == "ES"

    def test_market_status_is_pending(self) -> None:
        config = load_data_sources_config()
        # Status must be 'pending_verification' — not 'verified'
        # We should not claim provider access before it has been tested.
        status = config["market"].get("status", "")
        assert status == "pending_verification", (
            f"Expected 'pending_verification', got '{status}'. "
            "Do not claim provider access before it has been tested."
        )


class TestDataDirectories:
    """Tests that data directories exist and are writable."""

    def test_get_data_dirs_returns_dict(self) -> None:
        dirs = get_data_dirs()
        assert isinstance(dirs, dict)

    def test_data_dirs_have_expected_keys(self) -> None:
        dirs = get_data_dirs()
        for key in ["raw", "interim", "processed", "external"]:
            assert key in dirs, f"Missing data dir key: '{key}'"

    def test_data_dirs_are_path_objects(self) -> None:
        dirs = get_data_dirs()
        for key, path in dirs.items():
            assert isinstance(path, Path), (
                f"data_dirs['{key}'] should be a Path, got {type(path)}"
            )

    def test_interim_processed_external_dirs_exist(self) -> None:
        dirs = get_data_dirs()
        # These dirs should exist (data/raw/ is gitignored but its children aren't)
        for key in ["interim", "processed", "external"]:
            assert dirs[key].exists(), (
                f"Expected directory to exist: {dirs[key]}"
            )

    def test_configs_dir_exists(self) -> None:
        configs_dir = PROJECT_ROOT / "configs"
        assert configs_dir.is_dir(), f"configs/ directory not found at {configs_dir}"

    def test_src_dir_exists(self) -> None:
        src_dir = PROJECT_ROOT / "src"
        assert src_dir.is_dir(), f"src/ directory not found at {src_dir}"

    def test_reports_dir_exists(self) -> None:
        reports_dir = PROJECT_ROOT / "reports"
        assert reports_dir.is_dir(), f"reports/ directory not found at {reports_dir}"


class TestEnvironmentVariables:
    """Tests that environment variables are handled safely."""

    def test_env_var_read_safely_no_secrets(self) -> None:
        """Verify we can read a non-secret env var without error."""
        log_level = os.environ.get("LOG_LEVEL", "INFO")
        assert log_level in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL", "NOTSET"), (
            f"Unexpected LOG_LEVEL value: {log_level}"
        )

    def test_api_keys_not_in_source_code(self) -> None:
        """
        Verify that actual credential values are not hardcoded in config files.

        We look for patterns that would only appear in real credential strings,
        not in normal prose (e.g. 'risk-adjusted' contains 'sk-' but is not a key).
        Real OpenAI/Anthropic/similar keys have much longer token-like strings.
        """
        config = load_project_config()
        config_str = str(config)
        # Use patterns specific enough to avoid false positives on prose text.
        # Real keys typically have long random strings after the prefix.
        import re
        suspicious_patterns = [
            r"sk-[A-Za-z0-9]{20,}",    # OpenAI-style keys
            r"Bearer\s+[A-Za-z0-9+/]{20,}",  # Bearer tokens
            r"api_key\s*=\s*['\"][^'\"]{10,}['\"]",  # Inline assignments
        ]
        for pattern in suspicious_patterns:
            match = re.search(pattern, config_str)
            assert match is None, (
                f"Suspicious credential pattern '{pattern}' matched in project config: "
                f"'{match.group()}'. Credentials must never be stored in config files."
            )

    def test_data_sources_config_has_no_api_keys(self) -> None:
        config = load_data_sources_config()
        config_str = str(config)
        # Real API keys wouldn't contain placeholder text
        assert "your_" not in config_str, (
            "Placeholder API key text found in data_sources.yaml — "
            "this file should contain no credentials at all."
        )
