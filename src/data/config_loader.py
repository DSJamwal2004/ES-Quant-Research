"""
src.data.config_loader
======================
Loads project.yaml and data_sources.yaml from the configs/ directory.

Design principles
-----------------
- Config files live at <project_root>/configs/
- Project root is determined by walking up from this file's location
  until the presence of pyproject.toml is confirmed.
- Secrets are NEVER stored in config files; use .env instead.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


def _find_project_root() -> Path:
    """Walk up from this file until pyproject.toml is found."""
    current = Path(__file__).resolve().parent
    for _ in range(10):  # guard against infinite loop
        if (current / "pyproject.toml").exists():
            return current
        parent = current.parent
        if parent == current:
            break
        current = parent
    # Fallback: use env var or cwd
    env_root = os.environ.get("ES_PROJECT_ROOT")
    if env_root:
        return Path(env_root).resolve()
    return Path.cwd()


PROJECT_ROOT: Path = _find_project_root()
CONFIGS_DIR: Path = PROJECT_ROOT / "configs"


def load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML file and return its contents as a dict."""
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_project_config() -> dict[str, Any]:
    """Load configs/project.yaml."""
    config_path = CONFIGS_DIR / "project.yaml"
    if not config_path.exists():
        raise FileNotFoundError(
            f"Project config not found: {config_path}\n"
            "Expected at <project_root>/configs/project.yaml"
        )
    return load_yaml(config_path)


def load_data_sources_config() -> dict[str, Any]:
    """Load configs/data_sources.yaml."""
    config_path = CONFIGS_DIR / "data_sources.yaml"
    if not config_path.exists():
        raise FileNotFoundError(
            f"Data sources config not found: {config_path}\n"
            "Expected at <project_root>/configs/data_sources.yaml"
        )
    return load_yaml(config_path)


def get_data_dirs(project_config: dict[str, Any] | None = None) -> dict[str, Path]:
    """
    Return absolute paths to the canonical data directories.

    Parameters
    ----------
    project_config : dict, optional
        Pre-loaded project config. Loaded fresh if not supplied.

    Returns
    -------
    dict with keys: raw, interim, processed, external
    """
    if project_config is None:
        project_config = load_project_config()

    data_cfg = project_config.get("data", {})
    return {
        "raw": PROJECT_ROOT / data_cfg.get("raw_dir", "data/raw"),
        "interim": PROJECT_ROOT / data_cfg.get("interim_dir", "data/interim"),
        "processed": PROJECT_ROOT / data_cfg.get("processed_dir", "data/processed"),
        "external": PROJECT_ROOT / data_cfg.get("external_dir", "data/external"),
    }
