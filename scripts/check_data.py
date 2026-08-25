"""
scripts/check_data.py
=====================
Stage 1.8 — Data availability and quality check script.

This script inspects the local data/raw/ directory for ES futures data,
reports what it finds, and runs the validation module if data is present.

What this script does
---------------------
  1. Looks for raw ES data files under data/raw/
  2. Reports whether any files exist
  3. If files exist: inspects schema, rows, columns, date range
  4. Runs the canonical validation suite (src.data.validation)
  5. Produces a concise validation report

What this script does NOT do
-----------------------------
  - Does NOT download anything automatically
  - Does NOT make network requests
  - Does NOT require credentials
  - Does NOT modify any files

Exit codes
----------
  0 — Data found and passed validation (or no data, clear report)
  1 — Data found but failed validation
  2 — Script error (config loading failure, etc.)

Usage
-----
  python scripts/check_data.py
  .venv/Scripts/python scripts/check_data.py   (Windows)
"""

from __future__ import annotations

import sys
from pathlib import Path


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


def _setup_path(project_root: Path) -> None:
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))


def _find_project_root() -> Path:
    """Find project root by walking up from script directory."""
    current = Path(__file__).resolve().parent
    for _ in range(10):
        if (current / "pyproject.toml").exists():
            return current
        parent = current.parent
        if parent == current:
            break
        current = parent
    return Path.cwd()


def _discover_es_files(raw_dir: Path) -> list[Path]:
    """Find candidate ES data files under data/raw/."""
    if not raw_dir.exists():
        return []
    patterns = ["*.csv", "*.parquet", "*.feather", "*.dbn", "*.zip"]
    files: list[Path] = []
    for pattern in patterns:
        files.extend(raw_dir.rglob(pattern))
    return sorted(files)


def _is_es_candidate(path: Path) -> bool:
    """Heuristic: check if filename suggests ES futures data."""
    name_lower = path.name.lower()
    es_keywords = ["es", "emini", "e-mini", "sp500", "s&p", "spx"]
    return any(kw in name_lower for kw in es_keywords)


def _inspect_csv(file_path: Path) -> dict:
    """Load and inspect a CSV file. Returns summary dict."""
    try:
        import pandas as pd
        full_df = pd.read_csv(file_path)
        return {
            "status": "ok",
            "rows": len(full_df),
            "columns": list(full_df.columns),
            "head": full_df.head(3),
            "tail": full_df.tail(3),
            "df": full_df,
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def main() -> int:
    print(f"\n{'=' * 62}")
    print("  ES-Quant-Research -- Data Availability Check")
    print(f"{'=' * 62}")

    project_root = _find_project_root()
    _setup_path(project_root)

    # Load config
    _section("Configuration")
    try:
        from src.data.config_loader import load_project_config, get_data_dirs
        config = load_project_config()
        dirs = get_data_dirs(config)
        print(_ok(f"Config loaded -- project: {config['project']['name']}"))
        print(_info(f"Primary asset : {config['project']['asset']}"))
        print(_info(f"Raw data dir  : {dirs['raw']}"))
    except Exception as exc:
        print(_fail(f"Config loading failed: {exc}"))
        return 2

    # Discover data files
    _section("Raw Data Discovery")
    raw_dir = dirs["raw"]

    if not raw_dir.exists():
        print(_warn(
            "data/raw/ directory does not exist yet.\n"
            "  This is expected at Stage 0-1 before any data has been downloaded."
        ))
        print()
        print("  +---------------------------------------------------------+")
        print("  |  [WARN] No ES dataset has been ingested yet.            |")
        print("  |                                                         |")
        print("  |  To proceed:                                            |")
        print("  |    1. Obtain FirstRate ES data subscription             |")
        print("  |    2. Set FIRSTRATE_API_KEY in .env                     |")
        print("  |    3. Run the FirstRate download script (Stage 2)       |")
        print("  |    4. Re-run this script to validate ingested data      |")
        print("  +---------------------------------------------------------+")
        return 0

    all_files = _discover_es_files(raw_dir)
    if not all_files:
        print(_info("data/raw/ exists but contains no data files."))
        print()
        print("  +---------------------------------------------------------+")
        print("  |  [WARN] No ES dataset has been ingested yet.            |")
        print("  +---------------------------------------------------------+")
        return 0

    print(_info(f"Found {len(all_files)} file(s) in data/raw/:"))
    es_files: list[Path] = []
    non_es_files: list[Path] = []
    for f in all_files:
        is_es = _is_es_candidate(f)
        rel = f.relative_to(project_root)
        size_kb = f.stat().st_size / 1024
        if is_es:
            es_files.append(f)
            print(_ok(f"{rel} ({size_kb:.1f} KB) -- ES candidate"))
        else:
            non_es_files.append(f)
            print(_info(f"{rel} ({size_kb:.1f} KB) -- not identified as ES"))

    if not es_files:
        print(_warn("No files identified as ES futures data. Check filenames."))
        print()
        print("  +---------------------------------------------------------+")
        print("  |  [WARN] No ES dataset has been ingested yet.            |")
        print("  +---------------------------------------------------------+")
        return 0

    # Inspect and validate each ES candidate
    _section("Schema Inspection & Validation")
    import pandas as pd
    from src.data.validation import validate_ohlcv

    overall_passed = True
    csv_candidates = [f for f in es_files if f.suffix.lower() == ".csv"]

    for file_path in csv_candidates:
        print(f"\n  File: {file_path.name}")
        print(f"  {'-' * 56}")
        info = _inspect_csv(file_path)
        if info["status"] == "error":
            print(_fail(f"Could not read file: {info['error']}"))
            overall_passed = False
            continue

        df = info["df"]
        print(_info(f"Rows    : {info['rows']:,}"))
        print(_info(f"Columns : {info['columns']}"))

        # Check if file is an auxiliary event / metadata file (e.g. mapping events)
        if any(keyword in file_path.name.lower() for keyword in ["mapping", "metadata", "events", "definition"]):
            print(_info("Identified as auxiliary metadata/event file -- skipping OHLCV checks."))
            continue

        # Normalise timestamp column
        ts_col = None
        for candidate in ["timestamp", "date", "Date", "Timestamp", "datetime", "DateTime", "time", "Time", "ts_event"]:
            if candidate in df.columns:
                ts_col = candidate
                break

        if ts_col and ts_col != "timestamp":
            df = df.rename(columns={ts_col: "timestamp"})

        # Normalise open interest column if present (e.g. 'open interest' -> 'open_interest')
        for oi_cand in ["open interest", "open_int", "oi", "Open Interest"]:
            if oi_cand in df.columns:
                df = df.rename(columns={oi_cand: "open_interest"})

        if ts_col:
            try:
                df["timestamp"] = pd.to_datetime(df["timestamp"])
                print(_info(f"Date range: {df['timestamp'].min()} -> {df['timestamp'].max()}"))
            except Exception:
                pass

        # Run validation
        print(f"\n  Validation:")
        report = validate_ohlcv(df, source_label=file_path.name)
        status = "PASSED [OK]" if report.passed else "FAILED [FAIL]"
        print(f"  Status  : {status}")
        print(f"  Errors  : {len(report.errors)}")
        print(f"  Warnings: {len(report.warnings)}")

        if report.errors:
            print(f"\n  Errors:")
            for err in report.errors[:10]:
                print(f"    [{err.check}] {err.message} ({err.count} rows)")

        if report.warnings:
            print(f"\n  Warnings:")
            for wrn in report.warnings[:5]:
                print(f"    [{wrn.check}] {wrn.message}")

        if not report.passed:
            overall_passed = False

    # Final summary
    _section("Summary")
    print(_info(f"ES data files found : {len(es_files)}"))
    if overall_passed:
        print(_ok("All validated ES files passed data quality checks."))
        return 0
    else:
        print(_fail("One or more ES files failed validation. Review errors above."))
        return 1


if __name__ == "__main__":
    sys.exit(main())
