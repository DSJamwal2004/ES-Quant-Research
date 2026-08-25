"""
src.data.providers.firstrate
============================
FirstRate Data provider for ES futures data.

Supported datasets
------------------
  - ES Daily Continuous Futures (ES_1day_sample.csv, ES_daily.csv)
  - ES Intraday Continuous Futures (1min, 5min, 30min, 1hour)
  - Individual contract data

Raw vendor schema (Daily)
-------------------------
  timestamp,open,high,low,close,volume,open interest
  e.g. 2026-08-10,7776.75,7798.0,7763.0,7776.75,923190,2069808

Canonical schema mapping
------------------------
  timestamp     -> datetime64[ns, America/New_York]
  open          -> float64
  high          -> float64
  low           -> float64
  close         -> float64 (CME Daily Settlement Price)
  volume        -> int64   (CME Official Daily Cleared Volume)
  open_interest -> int64   (CME Total Open Interest, optional)

References
----------
- https://firstratedata.com/i/futures/ES
- reports/firstrate_data_audit.md
- reports/data_contract.md
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.providers.base import BaseDataProvider


class FirstRateProvider(BaseDataProvider):
    """
    Data provider for FirstRate Data ES futures datasets.

    Parameters
    ----------
    raw_dir : Path, optional
        Directory where raw files are stored.
        Defaults to data/raw/firstrate/ relative to project root.
    """

    provider_id: str = "firstrate"

    def __init__(self, raw_dir: Path | None = None) -> None:
        from src.data.config_loader import PROJECT_ROOT
        self.raw_dir = raw_dir or (PROJECT_ROOT / "data" / "raw" / "firstrate")

    def _get_api_key(self) -> str:
        """Read API key from environment. Raises EnvironmentError if missing."""
        key = os.environ.get("FIRSTRATE_API_KEY", "")
        if not key or key == "your_firstrate_api_key_here":
            raise EnvironmentError(
                "FIRSTRATE_API_KEY is not set. "
                "Copy .env.example to .env and add your real API key."
            )
        return key

    def download(self, **kwargs: Any) -> None:
        """
        Download ES futures data from FirstRate Data.

        Note: Full subscription datasets are delivered via custom portal/FTP
        or API token. This method requires a valid FIRSTRATE_API_KEY.
        """
        self._get_api_key()
        raise NotImplementedError(
            "Automated download via FirstRate API is pending credentials verification.\n"
            "Place downloaded files under data/raw/firstrate/ and use load()."
        )

    def _find_default_daily_file(self) -> Path:
        """Locate the default daily file in raw_dir."""
        candidates = [
            self.raw_dir / "ES_1day.csv",
            self.raw_dir / "ES_daily.csv",
            self.raw_dir / "ES_1day_sample.csv",
            self.raw_dir / "ES_daily_sample.csv",
        ]
        for c in candidates:
            if c.exists():
                return c

        # Fallback: any csv in raw_dir
        if self.raw_dir.exists():
            csvs = list(self.raw_dir.glob("*.csv"))
            if csvs:
                return csvs[0]

        raise FileNotFoundError(
            f"No FirstRate CSV files found in {self.raw_dir}. "
            "Please place the raw ES data file in data/raw/firstrate/."
        )

    def load(self, file_path: Path | str | None = None, **kwargs: Any) -> pd.DataFrame:
        """
        Load and parse a FirstRate ES CSV file into the canonical schema.

        Parameters
        ----------
        file_path : Path or str, optional
            Path to CSV file. Defaults to daily file in raw_dir.

        Returns
        -------
        pd.DataFrame
            Cleaned and typed DataFrame conforming to canonical ES schema:
            columns: timestamp (America/New_York), open, high, low, close, volume, [open_interest]
        """
        if file_path is None:
            resolved_path = self._find_default_daily_file()
        else:
            resolved_path = Path(file_path)

        if not resolved_path.exists():
            raise FileNotFoundError(f"File not found: {resolved_path}")

        # Read raw CSV
        df = pd.read_csv(resolved_path)

        # Standardise column names (lowercase, replace space with underscore)
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

        # Normalise timestamp column
        ts_col = None
        for cand in ["timestamp", "datetime", "date"]:
            if cand in df.columns:
                ts_col = cand
                break

        if ts_col is None:
            raise ValueError(f"No timestamp column found in {resolved_path}. Columns: {list(df.columns)}")

        if ts_col != "timestamp":
            df = df.rename(columns={ts_col: "timestamp"})

        # Parse timestamps
        df["timestamp"] = pd.to_datetime(df["timestamp"])

        # Localise naive timestamps to America/New_York
        if df["timestamp"].dt.tz is None:
            df["timestamp"] = df["timestamp"].dt.tz_localize("America/New_York")
        else:
            df["timestamp"] = df["timestamp"].dt.tz_convert("America/New_York")

        # Ensure correct types for numeric columns
        for col in ["open", "high", "low", "close"]:
            if col in df.columns:
                df[col] = df[col].astype("float64")

        if "volume" in df.columns:
            df["volume"] = df["volume"].astype("int64")

        if "open_interest" in df.columns:
            df["open_interest"] = df["open_interest"].astype("int64")

        # Sort ascending by timestamp
        df = df.sort_values("timestamp").reset_index(drop=True)

        return df

    def metadata(self, file_path: Path | str | None = None) -> dict[str, Any]:
        """
        Return metadata dictionary for the FirstRate dataset.
        """
        target_path: Path | None = None
        if file_path is not None:
            target_path = Path(file_path)
        else:
            try:
                target_path = self._find_default_daily_file()
            except FileNotFoundError:
                target_path = None

        if target_path is not None and target_path.exists():
            raw_bytes = target_path.read_bytes()
            sha = hashlib.sha256(raw_bytes).hexdigest()
            size = len(raw_bytes)
            try:
                df = pd.read_csv(target_path)
                ts_col = "timestamp" if "timestamp" in df.columns else df.columns[0]
                min_d = str(df[ts_col].min())
                max_d = str(df[ts_col].max())
                row_cnt = len(df)
            except Exception:
                min_d, max_d, row_cnt = None, None, None

            return {
                "provider": "FirstRate",
                "dataset": "ES Continuous Futures Daily Sample",
                "instrument": "ES",
                "symbol": "ES1! (continuous)",
                "date_range": {"start": min_d, "end": max_d, "rows": row_cnt},
                "frequency": "daily",
                "timezone": "America/New_York",
                "adjustment": "unadjusted",
                "download_date": "2026-08-25",
                "license": "commercial",
                "checksum": {"algorithm": "sha256", "value": sha},
                "file_path": str(target_path.relative_to(target_path.parents[3]) if len(target_path.parents) >= 4 else target_path),
                "file_size_bytes": size,
                "status": "verified_sample",
            }

        return {
            "provider": "FirstRate",
            "dataset": "ES Continuous Futures Daily",
            "instrument": "ES",
            "symbol": "ES1! (continuous)",
            "date_range": None,
            "frequency": "daily",
            "timezone": "America/New_York",
            "adjustment": "to be confirmed",
            "download_date": None,
            "license": "commercial",
            "checksum": None,
            "file_path": None,
            "notes": "Status: PENDING - file not found.",
            "status": "pending_verification",
        }
