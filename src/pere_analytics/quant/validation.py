"""Leakage-proof walk-forward temporal validation with embargo gaps.

Random K-fold cross-validation severely overstates accuracy on commercial real estate
panel datasets due to serial correlation, macro regime clustering, and multi-quarter
forward targets (e.g., predicting 4-quarter forward NOI growth). Always validate models
using expanding-window walk-forward splits with an explicit embargo gap equal to at least
the forecast horizon.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class WalkForwardSplit:
    """Single expanding-window train/validation split over ordered time periods."""

    fold: int
    train_periods: tuple[object, ...]
    embargo_periods: tuple[object, ...]
    test_periods: tuple[object, ...]


def walk_forward_splits(
    ordered_periods: Sequence[T],
    min_train_periods: int,
    test_window: int = 4,
    embargo_periods: int = 1,
    step_size: int | None = None,
) -> list[WalkForwardSplit]:
    """Generate leakage-proof expanding-window walk-forward splits.

    Args:
        ordered_periods: Strictly ascending unique period labels (e.g., ``["2015Q1", ...]``).
        min_train_periods: Minimum number of historical periods in fold 1 training set.
        test_window: Number of out-of-time periods evaluated per fold.
        embargo_periods: Gap periods dropped between train end and test start to prevent
            overlapping multi-quarter target leakage (set >= forecast horizon - 1).
        step_size: Periods to advance each fold (defaults to ``test_window``).

    Returns:
        List of ``WalkForwardSplit`` objects with zero overlap between train, embargo, and test.
    """
    n = len(ordered_periods)
    if min_train_periods < 1:
        raise ValueError("min_train_periods must be >= 1.")
    if test_window < 1:
        raise ValueError("test_window must be >= 1.")
    if embargo_periods < 0:
        raise ValueError("embargo_periods must be >= 0.")

    step = test_window if step_size is None else step_size
    if step < 1:
        raise ValueError("step_size must be >= 1.")

    splits: list[WalkForwardSplit] = []
    train_end = min_train_periods
    fold = 1

    while train_end + embargo_periods + test_window <= n:
        embargo_end = train_end + embargo_periods
        test_end = embargo_end + test_window
        splits.append(
            WalkForwardSplit(
                fold=fold,
                train_periods=tuple(ordered_periods[:train_end]),
                embargo_periods=tuple(ordered_periods[train_end:embargo_end]),
                test_periods=tuple(ordered_periods[embargo_end:test_end]),
            )
        )
        train_end += step
        fold += 1

    if not splits:
        raise ValueError(
            f"Not enough periods ({n}) for min_train={min_train_periods}, "
            f"embargo={embargo_periods}, test_window={test_window}."
        )

    return splits
