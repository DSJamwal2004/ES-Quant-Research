"""
src.validation.purged_cv
========================
Purged and Embargoed Time-Series Cross-Validation for Financial Machine Learning
(Marcos López de Prado, *Advances in Financial Machine Learning*, Chapter 7).

Key Mechanisms:
  1. **Purging**: Removes training samples whose event evaluation window [t_0, t_1]
     overlaps with the test evaluation window [t_test_start, t_test_end].
  2. **Embargo**: Removes training samples that immediately follow a test window
     by an embargo fraction (e.g. 1%), mitigating serial correlation / autoregressive leakage.
  3. **Fold-Safe Preprocessing**: Guarantees transformers and scalers are fitted
     strictly on purged training folds.
"""

from __future__ import annotations

from typing import Generator, Sequence
import numpy as np
import pandas as pd


def get_train_times(
    events: pd.DataFrame,
    test_start: pd.Timestamp,
    test_end: pd.Timestamp,
    embargo_dt: pd.Timedelta | None = None,
    start_col: str = "event_start",
    end_col: str = "event_end",
) -> pd.Index:
    """Return indices of training events that do not overlap with the test window and respect embargo.

    Parameters
    ----------
    events : pd.DataFrame
        DataFrame with event start and end timestamps.
    test_start : pd.Timestamp
        Start timestamp of the test fold.
    test_end : pd.Timestamp
        End timestamp of the test fold.
    embargo_dt : pd.Timedelta, optional
        Time duration to embargo after test_end.
    start_col : str
        Column name for event start timestamp.
    end_col : str
        Column name for event end timestamp.

    Returns
    -------
    pd.Index
        Filtered training indices.
    """
    # 1. Events that ended before test started (strictly prior)
    train1 = events[events[end_col] < test_start].index

    # 2. Events that started after test ended + embargo
    effective_test_end = test_end
    if embargo_dt is not None:
        effective_test_end = test_end + embargo_dt

    train2 = events[events[start_col] > effective_test_end].index

    return train1.union(train2)


class PurgedWalkForwardCV:
    """Purged and Embargoed Walk-Forward Time-Series Splitter.

    Generates expanding or rolling chronological walk-forward folds with purging
    and embargo to prevent information leakage from overlapping Triple-Barrier labels.
    """

    def __init__(
        self,
        n_splits: int = 5,
        embargo_pct: float = 0.01,
        expanding: bool = True,
        start_col: str = "event_start",
        end_col: str = "event_end",
    ) -> None:
        if n_splits < 2:
            raise ValueError(f"n_splits must be >= 2, got {n_splits}")
        self.n_splits = n_splits
        self.embargo_pct = embargo_pct
        self.expanding = expanding
        self.start_col = start_col
        self.end_col = end_col

    def split(
        self,
        events: pd.DataFrame,
    ) -> Generator[tuple[np.ndarray, np.ndarray], None, None]:
        """Generate (train_indices, test_indices) tuples.

        Parameters
        ----------
        events : pd.DataFrame
            DataFrame containing event_start and event_end columns. Must be sorted by event_start.

        Yields
        ------
        tuple[np.ndarray, np.ndarray]
            Array of integer positions for train and test splits.
        """
        n_events = len(events)
        if n_events < self.n_splits * 2:
            raise ValueError(f"Not enough events ({n_events}) for {self.n_splits} splits.")

        # Compute embargo time span
        total_time_span = events[self.end_col].max() - events[self.start_col].min()
        embargo_dt = total_time_span * self.embargo_pct if self.embargo_pct > 0 else pd.Timedelta(0)

        # Chunk test folds chronologically
        indices = np.arange(n_events)
        test_chunks = np.array_split(indices, self.n_splits)

        for i in range(1, self.n_splits):
            test_idx = test_chunks[i]
            test_start = events.iloc[test_idx[0]][self.start_col]
            test_end = events.iloc[test_idx[-1]][self.end_col]

            if self.expanding:
                candidate_train_idx = np.concatenate(test_chunks[:i])
            else:
                candidate_train_idx = test_chunks[i - 1]

            cand_events = events.iloc[candidate_train_idx]
            clean_train_idx = get_train_times(
                cand_events,
                test_start=test_start,
                test_end=test_end,
                embargo_dt=embargo_dt,
                start_col=self.start_col,
                end_col=self.end_col,
            )

            # Map back to positional integer array
            train_pos = np.array([events.index.get_loc(idx) for idx in clean_train_idx], dtype=int)
            yield train_pos, test_idx

    def get_n_splits(self) -> int:
        return self.n_splits - 1
