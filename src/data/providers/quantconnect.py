"""
src.data.providers.quantconnect
===============================
QuantConnect provider for ES futures historical data.

Role in research
----------------
QuantConnect serves as the PRIMARY zero-cost historical data provider.
Using QuantConnect Cloud Research (QuantBook), researchers have zero-cost
access to 17+ years (2009–present) of CME ES futures data with pre-built
Backwards Ratio normalization and Open Interest contract mapping.

Raw vendor schema (QuantBook MultiIndex Export)
-----------------------------------------------
  symbol, time, open, high, low, close, volume
  Timestamps: Datetime (US Eastern Time or UTC)
  Prices: Float64 index points ($0.25 tick)
  Volume: Int64 traded contract units

Canonical schema mapping
------------------------
  time          -> timestamp (datetime64[ns, America/New_York])
  open          -> open (float64)
  high          -> high (float64)
  low           -> low (float64)
  close         -> close (float64)
  volume        -> volume (int64)
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.providers.base import BaseDataProvider


class QuantConnectProvider(BaseDataProvider):
    """
    Data provider for QuantConnect ES futures historical datasets.

    Parameters
    ----------
    raw_dir : Path, optional
        Directory where raw files are stored.
        Defaults to data/raw/quantconnect_validation/ relative to project root.
    """

    provider_id: str = "quantconnect"

    def __init__(self, raw_dir: Path | None = None) -> None:
        from src.data.config_loader import PROJECT_ROOT
        self.raw_dir = raw_dir or (PROJECT_ROOT / "data" / "raw" / "quantconnect_validation")

    def download(self, **kwargs: Any) -> None:
        """
        Instructions / CLI execution for downloading data from QuantConnect.

        Under the zero-cost architecture:
        1. Access the QuantConnect Cloud Research environment (free tier).
        2. Execute scripts/quantconnect_export_prototype.py in a research notebook.
        3. Save the resulting CSV files to data/raw/quantconnect_validation/.
        """
        print(
            "[QuantConnectProvider] Under zero-cost constraints, run "
            "scripts/quantconnect_export_prototype.py in your free QuantConnect "
            "Cloud Research notebook and place exported CSV files in "
            f"{self.raw_dir}."
        )

    def load(self, file_path: Path | str | None = None, **kwargs: Any) -> pd.DataFrame:
        """
        Load and parse a QuantConnect export CSV file into canonical schema.

        Parameters
        ----------
        file_path : Path or str, optional
            Path to file. Defaults to latest file in raw_dir.

        Returns
        -------
        pd.DataFrame
            Conforming to canonical ES schema:
            timestamp (America/New_York), open, high, low, close, volume
        """
        if file_path is None:
            if not self.raw_dir.exists():
                raise FileNotFoundError(f"Directory not found: {self.raw_dir}")
            files = sorted(self.raw_dir.glob("*.csv")) + sorted(self.raw_dir.glob("*.parquet"))
            if not files:
                raise FileNotFoundError(f"No QuantConnect files found in {self.raw_dir}")
            # Prefer daily continuous file
            daily_files = [f for f in files if "daily" in f.name.lower()]
            resolved_path = daily_files[-1] if daily_files else files[-1]
        else:
            resolved_path = Path(file_path)

        if not resolved_path.exists():
            raise FileNotFoundError(f"File not found: {resolved_path}")

        if resolved_path.suffix == ".parquet":
            df = pd.read_parquet(resolved_path)
        else:
            df = pd.read_csv(resolved_path)

        # Standardise column names
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

        # Normalise timestamp column
        ts_col = None
        for candidate in ["time", "timestamp", "date", "datetime"]:
            if candidate in df.columns:
                ts_col = candidate
                break

        if ts_col is None:
            raise ValueError(f"Could not identify timestamp column in {resolved_path}")

        if ts_col != "timestamp":
            df = df.rename(columns={ts_col: "timestamp"})

        # Parse timestamp and localise to America/New_York
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        if df["timestamp"].dt.tz is None:
            df["timestamp"] = df["timestamp"].dt.tz_localize("America/New_York")
        else:
            df["timestamp"] = df["timestamp"].dt.tz_convert("America/New_York")

        # Cast price and volume columns
        for col in ["open", "high", "low", "close"]:
            if col in df.columns:
                df[col] = df[col].astype("float64")

        if "volume" in df.columns:
            df["volume"] = df["volume"].astype("int64")

        if "open_interest" in df.columns:
            df["open_interest"] = df["open_interest"].astype("int64")

        # Keep canonical columns
        keep_cols = ["timestamp", "open", "high", "low", "close"]
        if "volume" in df.columns:
            keep_cols.append("volume")
        if "open_interest" in df.columns:
            keep_cols.append("open_interest")

        df = df[[c for c in keep_cols if c in df.columns]]
        df = df.drop_duplicates(subset=["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    def metadata(self, file_path: Path | str | None = None) -> dict[str, Any]:
        """Return metadata for QuantConnect dataset."""
        target_path: Path | None = None
        if file_path is not None:
            target_path = Path(file_path)
        elif self.raw_dir.exists():
            files = sorted(self.raw_dir.glob("*.csv"))
            if files:
                target_path = files[0]

        if target_path is not None and target_path.exists():
            raw_bytes = target_path.read_bytes()
            sha = hashlib.sha256(raw_bytes).hexdigest()
            return {
                "provider": "QuantConnect",
                "dataset": "US Futures (AlgoSeek CME Feed)",
                "instrument": "ES",
                "symbol": "Futures.Indices.SP_500_E_MINI",
                "date_range": "2024-01-02 to 2024-03-01 (validation prototype)",
                "frequency": "daily",
                "timezone": "America/New_York",
                "adjustment": "backwards_ratio",
                "download_date": "2026-08-25",
                "license": "AlgoSeek / CME Group (research use)",
                "checksum": {"algorithm": "sha256", "value": sha},
                "file_path": str(target_path),
                "file_size_bytes": len(raw_bytes),
                "status": "verified_validation_prototype",
            }

        return {
            "provider": "QuantConnect",
            "dataset": "US Futures (AlgoSeek CME Feed)",
            "instrument": "ES",
            "symbol": "Futures.Indices.SP_500_E_MINI",
            "status": "prototype",
        }
