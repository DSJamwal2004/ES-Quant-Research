"""
src.data.providers.firstrate
============================
FirstRate Data provider stub for ES daily futures data.

Status: PENDING VERIFICATION
-----------------------------
This stub is intentionally incomplete. It will be implemented
when:
  1. A FirstRate subscription and API key have been obtained.
  2. The download format has been confirmed (CSV, ZIP, or API).
  3. A sample file has been inspected locally.

Until those steps are complete, calling download() or load()
will raise NotImplementedError with guidance.

Credential requirement
----------------------
Set FIRSTRATE_API_KEY in your .env file (see .env.example).
This module reads it via os.environ — never hardcode credentials.

References
----------
- https://firstratedata.com
- reports/data_contract.md  — canonical field definitions
- reports/data_policy.md    — raw data handling rules
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.providers.base import BaseDataProvider


class FirstRateProvider(BaseDataProvider):
    """
    Stub for the FirstRate Data provider.

    Intended dataset
    ----------------
    ES (E-mini S&P 500 Futures) daily continuous contract data.

    Parameters
    ----------
    raw_dir : Path
        Directory where raw files will be stored.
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
        Download ES futures daily data from FirstRate.

        NOT YET IMPLEMENTED — stub only.

        When implemented this will:
          1. Authenticate using FIRSTRATE_API_KEY.
          2. Request the ES continuous contract daily dataset.
          3. Save raw files to self.raw_dir without modification.
          4. Record download metadata to a sidecar .yaml file.

        Raises
        ------
        NotImplementedError : Always, until implementation is complete.
        """
        raise NotImplementedError(
            "FirstRateProvider.download() is pending implementation.\n"
            "Required steps before implementing:\n"
            "  1. Obtain a FirstRate subscription at https://firstratedata.com\n"
            "  2. Set FIRSTRATE_API_KEY in your .env file\n"
            "  3. Inspect the download format (CSV / ZIP / API endpoint)\n"
            "  4. Implement and test with a sample file\n"
            "See reports/data_contract.md for the expected output schema."
        )

    def load(self, file_path: Path | None = None, **kwargs: Any) -> pd.DataFrame:
        """
        Load a previously downloaded FirstRate ES CSV file.

        NOT YET IMPLEMENTED — stub only.

        When implemented this will:
          1. Read the raw vendor CSV from self.raw_dir.
          2. Parse and rename columns to canonical schema.
          3. Parse timestamps with America/New_York timezone.
          4. Return a validated DataFrame.

        Raises
        ------
        NotImplementedError : Always, until implementation is complete.
        """
        raise NotImplementedError(
            "FirstRateProvider.load() is pending implementation.\n"
            "Download data first using download(), then implement the loader "
            "after inspecting the actual file format.\n"
            "See reports/data_contract.md for the canonical schema."
        )

    def metadata(self) -> dict[str, Any]:
        """Return metadata template for FirstRate ES dataset."""
        return {
            "provider": "FirstRate",
            "dataset": "ES Continuous Futures Daily",
            "instrument": "ES",
            "symbol": "ES1! (continuous)",
            "date_range": None,          # Populated after download
            "frequency": "daily",
            "timezone": "America/New_York",
            "adjustment": "back-adjusted",  # To be confirmed with actual data
            "download_date": None,          # Populated after download
            "license": "commercial",
            "checksum": None,               # Populated after download
            "file_path": None,              # Populated after download
            "notes": (
                "Status: PENDING — not yet downloaded or verified. "
                "See configs/data_sources.yaml for provider details."
            ),
            "status": "pending_verification",
        }
