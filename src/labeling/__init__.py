"""
src.labeling — Financial time series labeling package (Triple-Barrier Method).
"""

from src.labeling.triple_barrier import (
    BarrierEvent,
    generate_triple_barrier_labels,
)

__all__ = [
    "BarrierEvent",
    "generate_triple_barrier_labels",
]
