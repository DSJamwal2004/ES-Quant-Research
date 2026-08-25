"""
src.data.providers.databento
============================
Databento provider stub for ES futures validation data.

Status: PENDING VERIFICATION
-----------------------------
This stub is intentionally incomplete. It will be implemented
when:
  1. A Databento account and API key have been obtained.
  2. The dbn (Databento Binary Format) SDK has been installed.
  3. A sample ES dataset has been inspected locally.

Until those steps are complete, calling download() or load()
will raise NotImplementedError with guidance.

Credential requirement
----------------------
Set DATABENTO_API_KEY in your .env file (see .env.example).
This module reads it via os.environ — never hardcode credentials.

References
----------
- https://databento.com
- https://databento.com/docs/api-reference-live  — API docs
- reports/data_contract.md  — canonical field definitions
- reports/data_policy.md    — raw data handling rules

Notes on role
-------------
Databento is intended as the VALIDATION provider, not the primary source.
Its high-quality data will be used to cross-check the FirstRate dataset
for pricing discrepancies, roll dates, and volume accuracy.
It is NOT required for Stage 0–1.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.providers.base import BaseDataProvider


class DatabentoProvider(BaseDataProvider):
    """
    Stub for the Databento validation provider.

    Intended dataset
    ----------------
    ES (E-mini S&P 500 Futures) OHLCV-1D or MBO data for cross-validation.

    Parameters
    ----------
    raw_dir : Path
        Directory where raw files will be stored.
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

    def download(self, **kwargs: Any) -> None:
        """
        Download ES data from Databento for cross-validation.

        NOT YET IMPLEMENTED — stub only.

        When implemented this will:
          1. Authenticate using DATABENTO_API_KEY via the dbn SDK.
          2. Request OHLCV-1D data for the ES dataset.
          3. Save raw .dbn files to self.raw_dir without modification.
          4. Record download metadata to a sidecar .yaml file.

        Note: Requires the 'databento' package:
            pip install databento
        This is intentionally NOT installed in Stage 0–1.

        Raises
        ------
        NotImplementedError : Always, until implementation is complete.
        """
        raise NotImplementedError(
            "DatabentoProvider.download() is pending implementation.\n"
            "Required steps before implementing:\n"
            "  1. Obtain a Databento account at https://databento.com\n"
            "  2. Set DATABENTO_API_KEY in your .env file\n"
            "  3. pip install databento  (deferred to a future milestone)\n"
            "  4. Confirm dataset name (e.g. GLBX.MDP3) and schema (ohlcv-1d)\n"
            "See reports/data_contract.md for the expected output schema."
        )

    def load(self, file_path: Path | None = None, **kwargs: Any) -> pd.DataFrame:
        """
        Load a previously downloaded Databento .dbn or .csv file.

        NOT YET IMPLEMENTED — stub only.

        Raises
        ------
        NotImplementedError : Always, until implementation is complete.
        """
        raise NotImplementedError(
            "DatabentoProvider.load() is pending implementation.\n"
            "Download data first using download(), then implement the loader "
            "after inspecting the actual .dbn file format.\n"
            "See reports/data_contract.md for the canonical schema."
        )

    def metadata(self) -> dict[str, Any]:
        """Return metadata template for Databento ES dataset."""
        return {
            "provider": "Databento",
            "dataset": "GLBX.MDP3 ES OHLCV-1D",
            "instrument": "ES",
            "symbol": "ES.c.0 (continuous)",
            "date_range": None,
            "frequency": "daily",
            "timezone": "UTC",           # Databento timestamps in UTC
            "adjustment": "to be confirmed",
            "download_date": None,
            "license": "commercial",
            "checksum": None,
            "file_path": None,
            "notes": (
                "Status: PENDING — not yet downloaded or verified. "
                "Intended for cross-validation of FirstRate primary dataset. "
                "See configs/data_sources.yaml for provider details."
            ),
            "status": "pending_verification",
        }
