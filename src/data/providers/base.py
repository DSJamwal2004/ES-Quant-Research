"""
src.data.providers.base
=======================
Abstract base contract for all ES-Quant-Research data providers.

Design
------
Every provider that delivers market, macro, or news data to this
research project must implement this interface. This ensures that:

  1. All providers have a uniform API.
  2. The validation pipeline can process data from any provider identically.
  3. Provider implementations can be swapped without changing downstream code.

Concrete implementations
------------------------
  - FirstRateProvider  (src/data/providers/firstrate.py)  — ES daily data
  - DatabentoProvider  (src/data/providers/databento.py)  — ES validation data

Provider contract
-----------------
  download(**kwargs) -> None
      Download raw data to the configured raw data directory.
      Must NOT return data inline — callers use load() separately.

  load(**kwargs) -> pd.DataFrame
      Load previously downloaded data from disk.
      Returns a DataFrame conforming to the canonical ES schema.

  metadata() -> dict
      Return a metadata dictionary describing the dataset.
      See reports/dataset_metadata_template.yaml for field definitions.

Notes
-----
- Providers must never make network calls unless explicitly invoked via download().
- Providers must read credentials from environment variables only.
- Providers must never commit credentials to source code.
- Provider implementations remain stubs until credentials are available.
"""

from __future__ import annotations

import abc
from typing import Any

import pandas as pd


class BaseDataProvider(abc.ABC):
    """
    Abstract base class for all ES-Quant-Research data providers.

    Subclasses must implement: download(), load(), metadata().
    """

    #: Short identifier for this provider (e.g. "firstrate", "databento")
    provider_id: str = "base"

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} provider_id={self.provider_id!r}>"

    # ------------------------------------------------------------------
    # Core interface — subclasses must implement all three methods
    # ------------------------------------------------------------------

    @abc.abstractmethod
    def download(self, **kwargs: Any) -> None:
        """
        Download raw data to the configured raw data directory.

        Implementation notes
        --------------------
        - Read credentials from environment variables only.
        - Write files to data/raw/ in their original vendor format.
        - Do NOT transform or clean data during download.
        - Log download date and file paths.
        - This method must be idempotent (safe to re-run).

        Raises
        ------
        NotImplementedError
            Until the concrete implementation is written.
        EnvironmentError
            If required credentials are missing from the environment.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__}.download() is not yet implemented. "
            "Refer to reports/data_contract.md for the expected interface."
        )

    @abc.abstractmethod
    def load(self, **kwargs: Any) -> pd.DataFrame:
        """
        Load previously downloaded raw data from disk.

        Returns
        -------
        pd.DataFrame
            DataFrame conforming to the canonical ES schema defined in
            reports/data_contract.md.
            Columns: timestamp, open, high, low, close, [volume], [open_interest]

        Raises
        ------
        FileNotFoundError
            If raw data has not been downloaded yet.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__}.load() is not yet implemented."
        )

    @abc.abstractmethod
    def metadata(self) -> dict[str, Any]:
        """
        Return a metadata dictionary for the dataset.

        See reports/dataset_metadata_template.yaml for the expected schema.

        Returns
        -------
        dict with keys: provider, dataset, instrument, symbol, date_range,
                        frequency, timezone, adjustment, download_date,
                        license, checksum, file_path, notes
        """
        raise NotImplementedError(
            f"{self.__class__.__name__}.metadata() is not yet implemented."
        )

    # ------------------------------------------------------------------
    # Optional convenience methods with default implementations
    # ------------------------------------------------------------------

    def validate(self, df: pd.DataFrame) -> "ValidationReport":  # type: ignore[name-defined]  # noqa: F821
        """
        Run the canonical validation suite on a loaded DataFrame.

        Default implementation delegates to src.data.validation.validate_ohlcv.
        Providers may override to add provider-specific checks.
        """
        from src.data.validation import validate_ohlcv
        return validate_ohlcv(df, source_label=self.provider_id)
