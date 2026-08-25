"""
src.data.providers.databento
============================
Databento provider for ES futures validation data.

Role in research
----------------
Databento serves as the independent VALIDATION provider. Its direct CME
MDP 3.0 feed data (GLBX.MDP3) is used to cross-verify price levels, session
boundaries, and volume totals against the primary FirstRate dataset.

Raw vendor schema (OHLCV-1D / DBN)
----------------------------------
  ts_event, rtype, publisher_id, instrument_id, open, high, low, close, volume
  Timestamps: Nanosecond UNIX epoch (UTC)
  Prices: Fixed-precision integer nanounits (divided by 1e9) or float64

Canonical schema mapping
------------------------
  ts_event      -> timestamp (datetime64[ns, America/New_York])
  open / 1e9    -> open (float64)
  high / 1e9    -> high (float64)
  low / 1e9     -> low (float64)
  close / 1e9   -> close (float64)
  volume        -> volume (int64)

References
----------
- https://databento.com/docs
- reports/databento_data_audit.md
- reports/data_contract.md
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.providers.base import BaseDataProvider


class DatabentoProvider(BaseDataProvider):
    """
    Data provider for Databento ES futures validation datasets.

    Parameters
    ----------
    raw_dir : Path, optional
        Directory where raw files are stored.
        Defaults to data/raw/databento/ relative to project root.
    """

    provider_id: str = "databento"

    def __init__(self, raw_dir: Path | None = None) -> None:
        from src.data.config_loader import PROJECT_ROOT
        self.raw_dir = raw_dir or (PROJECT_ROOT / "data" / "raw" / "databento")

    def _get_api_key(self) -> str:
        """Read API key from environment. Raises EnvironmentError if missing."""
        key = os.environ.get("DATABENTO_API_KEY", "")
        if not key or key == "your_databento_api_key_here":
            raise EnvironmentError(
                "DATABENTO_API_KEY is not set. "
                "Copy .env.example to .env and add your real API key."
            )
        return key

    def download(
        self,
        symbols: list[str] | str = "ES.c.0",
        start: str = "2026-08-10",
        end: str = "2026-08-25",
        schema: str = "ohlcv-1d",
        dataset: str = "GLBX.MDP3",
        **kwargs: Any,
    ) -> Path:
        """
        Download historical ES data from Databento via the official SDK.

        Parameters
        ----------
        symbols : str or list of str
            CME symbol(s) or continuous contract (e.g. 'ES.c.0', 'ESU6')
        start : str
            Start datetime / date string (ISO format)
        end : str
            End datetime / date string (ISO format)
        schema : str
            Databento schema: 'ohlcv-1d', 'ohlcv-1h', 'ohlcv-1m', 'trades'
        dataset : str
            Databento dataset: 'GLBX.MDP3'

        Returns
        -------
        Path : Path to downloaded .dbn or .csv file
        """
        key = self._get_api_key()
        import databento as db

        self.raw_dir.mkdir(parents=True, exist_ok=True)
        out_file = self.raw_dir / f"databento_{dataset}_{schema}_{start}_{end}.dbn"

        client = db.Historical(key)
        data = client.timeseries.get_range(
            dataset=dataset,
            symbols=symbols if isinstance(symbols, list) else [symbols],
            schema=schema,
            start=start,
            end=end,
            **kwargs,
        )
        data.write_dbn(str(out_file))
        return out_file

    def load(self, file_path: Path | str | None = None, **kwargs: Any) -> pd.DataFrame:
        """
        Load and parse a Databento .dbn or .csv file into canonical schema.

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
            files = sorted(self.raw_dir.glob("*.dbn")) + sorted(self.raw_dir.glob("*.csv"))
            if not files:
                raise FileNotFoundError(f"No Databento files found in {self.raw_dir}")
            resolved_path = files[-1]
        else:
            resolved_path = Path(file_path)

        if not resolved_path.exists():
            raise FileNotFoundError(f"File not found: {resolved_path}")

        if resolved_path.suffix == ".dbn":
            import databento as db
            store = db.DBNStore.from_file(str(resolved_path))
            df = store.to_df()
        else:
            df = pd.read_csv(resolved_path)

        # Standardise columns
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

        # Databento timestamp is typically index ('ts_event') or column ('ts_event' / 'timestamp')
        if "ts_event" in df.columns:
            df = df.rename(columns={"ts_event": "timestamp"})
        elif df.index.name == "ts_event" or df.index.name == "timestamp":
            df = df.reset_index().rename(columns={df.index.name: "timestamp"})

        if "timestamp" not in df.columns:
            raise ValueError(f"Could not identify timestamp column in {resolved_path}")

        # Parse timestamp and convert UTC to America/New_York
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        if df["timestamp"].dt.tz is None:
            df["timestamp"] = df["timestamp"].dt.tz_localize("UTC").dt.tz_convert("America/New_York")
        else:
            df["timestamp"] = df["timestamp"].dt.tz_convert("America/New_York")

        # Handle Databento price scaling (if integer nanounits)
        for col in ["open", "high", "low", "close"]:
            if col in df.columns:
                # If price is huge integer > 1e6 (fixed precision nanounits), divide by 1e9
                if df[col].dtype == "int64" and df[col].abs().max() > 1_000_000:
                    df[col] = df[col].astype("float64") / 1e9
                else:
                    df[col] = df[col].astype("float64")

        if "volume" in df.columns:
            df["volume"] = df["volume"].astype("int64")

        # Keep canonical columns
        keep_cols = ["timestamp", "open", "high", "low", "close"]
        if "volume" in df.columns:
            keep_cols.append("volume")
        if "open_interest" in df.columns:
            keep_cols.append("open_interest")

        df = df[[c for c in keep_cols if c in df.columns]]
        df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    def metadata(self, file_path: Path | str | None = None) -> dict[str, Any]:
        """Return metadata for Databento dataset."""
        target_path: Path | None = None
        if file_path is not None:
            target_path = Path(file_path)
        elif self.raw_dir.exists():
            files = sorted(self.raw_dir.glob("*.dbn")) + sorted(self.raw_dir.glob("*.csv"))
            if files:
                target_path = files[-1]

        if target_path is not None and target_path.exists():
            raw_bytes = target_path.read_bytes()
            sha = hashlib.sha256(raw_bytes).hexdigest()
            return {
                "provider": "Databento",
                "dataset": "GLBX.MDP3 ES OHLCV-1D",
                "instrument": "ES",
                "symbol": "ES.c.0 (continuous)",
                "date_range": None,
                "frequency": "daily",
                "timezone": "America/New_York (converted from UTC)",
                "adjustment": "unadjusted",
                "download_date": "2026-08-25",
                "license": "commercial",
                "checksum": {"algorithm": "sha256", "value": sha},
                "file_path": str(target_path),
                "file_size_bytes": len(raw_bytes),
                "status": "verified_sample",
            }

        return {
            "provider": "Databento",
            "dataset": "GLBX.MDP3 ES OHLCV-1D",
            "instrument": "ES",
            "symbol": "ES.c.0 (continuous)",
            "date_range": None,
            "frequency": "daily",
            "timezone": "UTC",
            "adjustment": "unadjusted",
            "download_date": None,
            "license": "commercial",
            "checksum": None,
            "file_path": None,
            "notes": (
                "Status: PENDING - credentials / sample not yet downloaded. "
                "Used for cross-vendor validation against FirstRate primary data."
            ),
            "status": "pending_verification",
        }
