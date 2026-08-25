"""
src.labeling — Financial time series labeling and side-conditioned meta-labeling package.
"""

from src.labeling.triple_barrier import (
    BarrierEvent,
    MetaLabelEvent,
    generate_meta_labels,
    generate_triple_barrier_labels,
)

__all__ = [
    "BarrierEvent",
    "MetaLabelEvent",
    "generate_meta_labels",
    "generate_triple_barrier_labels",
]
