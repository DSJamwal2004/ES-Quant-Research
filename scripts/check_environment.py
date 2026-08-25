"""
scripts/check_environment.py
============================
Stage 1.7 — Environment health check script.

Prints a diagnostic report including:
  - Python version and executable path
  - Operating system
  - Project root (detected via pyproject.toml)
  - Virtual environment status
  - Key installed packages with versions
  - Config file validity (project.yaml, data_sources.yaml)
  - Data directory existence and writability
  - .env file presence (without revealing contents)

Exit codes
----------
  0 — All checks passed
  1 — One or more CRITICAL checks failed

Usage
-----
  python scripts/check_environment.py
  .venv/Scripts/python scripts/check_environment.py   (Windows)
  .venv/bin/python scripts/check_environment.py       (Unix)
"""

from __future__ import annotations

import importlib.metadata
import os
import platform
import sys
from pathlib import Path


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _sep(char: str = "-", width: int = 62) -> str:
    return char * width


def _ok(msg: str) -> str:
    return f"  [OK]   {msg}"


def _warn(msg: str) -> str:
    return f"  [WARN] {msg}"


def _fail(msg: str) -> str:
    return f"  [FAIL] {msg}"


def _info(msg: str) -> str:
    return f"  [INFO] {msg}"


def _section(title: str) -> None:
    print(f"\n{_sep()}")
    print(f"  {title}")
    print(_sep())


def _package_version(package: str) -> str:
    """Return installed version or 'NOT INSTALLED'."""
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return "NOT INSTALLED"


# ─────────────────────────────────────────────────────────────────────────────
# Check functions
# ─────────────────────────────────────────────────────────────────────────────

def check_python(failures: list[str]) -> None:
    _section("Python")
    ver = sys.version_info
    ver_str = f"{ver.major}.{ver.minor}.{ver.micro}"
    if ver.major < 3 or (ver.major == 3 and ver.minor < 11):
        print(_fail(f"Python {ver_str} — requires >= 3.11"))
        failures.append(f"Python version too old: {ver_str}")
    else:
        print(_ok(f"Python {ver_str}"))
    print(_info(f"Executable: {sys.executable}"))
    print(_info(f"Platform  : {platform.system()} {platform.version()}"))
    print(_info(f"Machine   : {platform.machine()}"))


def check_venv(failures: list[str]) -> None:
    _section("Virtual Environment")
    in_venv = sys.prefix != sys.base_prefix
    venv_path = sys.prefix
    if in_venv:
        print(_ok(f"Running inside virtual environment"))
        print(_info(f"venv path : {venv_path}"))
    else:
        print(_warn(
            "Not running inside a virtual environment. "
            "Recommended: activate .venv before running scripts."
        ))
    # Check if .venv exists in project root
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent
    venv_dir = project_root / ".venv"
    if venv_dir.exists():
        print(_ok(f".venv/ directory exists at project root"))
    else:
        print(_warn(f".venv/ not found at {venv_dir}. Run: python -m venv .venv"))


def check_project_root(failures: list[str]) -> Path:
    _section("Project Root")
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent

    if (project_root / "pyproject.toml").exists():
        print(_ok(f"pyproject.toml found"))
        print(_info(f"Project root: {project_root}"))
    else:
        print(_fail(f"pyproject.toml NOT found at {project_root}"))
        failures.append("pyproject.toml missing at project root")

    return project_root


def check_configs(project_root: Path, failures: list[str]) -> None:
    _section("Configuration Files")
    config_files = [
        project_root / "configs" / "project.yaml",
        project_root / "configs" / "data_sources.yaml",
        project_root / ".env.example",
    ]
    for cfg_path in config_files:
        if cfg_path.exists():
            print(_ok(f"{cfg_path.name}"))
        else:
            print(_fail(f"{cfg_path.name} missing at {cfg_path}"))
            failures.append(f"Config file missing: {cfg_path.name}")

    # Try loading configs
    try:
        # Add project root to sys.path so src imports work
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        from src.data.config_loader import load_project_config, load_data_sources_config
        cfg = load_project_config()
        print(_ok(f"project.yaml loaded -- project: {cfg.get('project', {}).get('name', 'UNKNOWN')}"))
        ds = load_data_sources_config()
        market_status = ds.get("market", {}).get("status", "UNKNOWN")
        print(_ok(f"data_sources.yaml loaded -- market status: {market_status}"))
    except Exception as exc:
        print(_fail(f"Config loading failed: {exc}"))
        failures.append(f"Config loading error: {exc}")

    # Check .env file (without reading contents)
    env_file = project_root / ".env"
    if env_file.exists():
        print(_ok(".env file present (credentials available)"))
    else:
        print(_info(".env file not present. Copy .env.example -> .env to add credentials."))


def check_data_dirs(project_root: Path, failures: list[str]) -> None:
    _section("Data Directories")
    data_dirs = {
        "data/interim":   project_root / "data" / "interim",
        "data/processed": project_root / "data" / "processed",
        "data/external":  project_root / "data" / "external",
    }
    raw_dir = project_root / "data" / "raw"

    for label, path in data_dirs.items():
        if path.exists() and path.is_dir():
            # Check writability
            try:
                test_file = path / ".write_test"
                test_file.touch()
                test_file.unlink()
                print(_ok(f"{label}/ -- exists and writable"))
            except OSError:
                print(_warn(f"{label}/ -- exists but NOT writable"))
        else:
            print(_fail(f"{label}/ -- does NOT exist"))
            failures.append(f"Data directory missing: {label}")

    # raw/ is gitignored — just note its status
    if raw_dir.exists():
        raw_files = list(raw_dir.rglob("*"))
        data_files = [f for f in raw_files if f.is_file() and not f.name.startswith(".")]
        print(_info(
            f"data/raw/ -- exists ({len(data_files)} data files found). "
            f"{'ES data present.' if any('ES' in f.name or 'es' in f.name.lower() for f in data_files) else 'No ES data files found yet.'}"
        ))
    else:
        print(_info("data/raw/ -- does not exist yet (will be created on first download)"))


def check_packages(failures: list[str]) -> None:
    _section("Installed Packages (Stage 0-1.5 baseline)")
    packages = [
        "numpy",
        "pandas",
        "polars",
        "pyarrow",
        "duckdb",
        "scipy",
        "scikit-learn",
        "matplotlib",
        "plotly",
        "databento",
        "databento-dbn",
        "jupyter",
        "pytest",
        "python-dotenv",
        "PyYAML",
    ]
    missing = []
    for pkg in packages:
        ver = _package_version(pkg)
        if ver == "NOT INSTALLED":
            print(_fail(f"{pkg:<20} NOT INSTALLED"))
            missing.append(pkg)
        else:
            print(_ok(f"{pkg:<20} {ver}"))

    if missing:
        failures.append(f"Missing packages: {', '.join(missing)}")
        print(_warn(
            f"\n  Install missing packages:\n"
            f"  .venv\\Scripts\\python -m pip install {' '.join(missing)}"
        ))


def check_src_imports(project_root: Path, failures: list[str]) -> None:
    _section("Source Package Imports")
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    modules_to_test = [
        ("src", "top-level package"),
        ("src.data", "data subpackage"),
        ("src.data.config_loader", "config loader"),
        ("src.data.logger", "logger"),
        ("src.data.validation", "validation module"),
        ("src.data.providers.base", "base provider"),
        ("src.data.providers.firstrate", "firstrate provider"),
        ("src.data.providers.databento", "databento provider"),
        ("src.data.providers.quantconnect", "quantconnect provider"),
        ("src.features", "features package"),
        ("src.features.returns", "returns module"),
        ("src.features.volatility", "volatility module"),
        ("src.features.technical", "technical indicators module"),
        ("src.features.signals", "signals module"),
        ("src.labeling", "labeling package"),
        ("src.labeling.triple_barrier", "triple barrier module"),
    ]
    for module_name, description in modules_to_test:
        try:
            __import__(module_name)
            print(_ok(f"{module_name:<45} OK"))
        except Exception as exc:
            print(_fail(f"{module_name:<45} FAILED: {exc}"))
            failures.append(f"Import error: {module_name}: {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# Main
# =============================================================================

def main() -> int:
    failures: list[str] = []

    print(f"\n{'=' * 62}")
    print("  ES-Quant-Research -- Environment Health Check")
    print(f"{'=' * 62}")

    check_python(failures)
    project_root = check_project_root(failures)
    check_venv(failures)
    check_configs(project_root, failures)
    check_data_dirs(project_root, failures)
    check_packages(failures)
    check_src_imports(project_root, failures)

    # Final summary
    print(f"\n{'=' * 62}")
    if failures:
        print("  RESULT: [FAIL] ENVIRONMENT CHECK FAILED")
        print(f"  {len(failures)} issue(s) require attention:")
        for f in failures:
            print(f"    - {f}")
        print("=" * 62)
        return 1
    else:
        print("  RESULT: [OK] ENVIRONMENT CHECK PASSED")
        print("  All checks passed. Ready for Stage 1 data acquisition.")
        print("=" * 62)
        return 0


if __name__ == "__main__":
    sys.exit(main())
