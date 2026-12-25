"""Leakage-proof temporal walk-forward & spatial-block cross-validation.

Random K-fold cross-validation severely overstates accuracy on commercial real estate
panel datasets due to:
  1. Temporal serial correlation & overlapping multi-quarter forward targets.
  2. Spatial spillover across neighboring submarkets within the same MSA.

Always validate time-series/panel models with ``walk_forward_splits`` (expanding window
with explicit embargo gap >= forecast horizon - 1) and cross-validate geographic models
with ``spatial_block_splits`` (Leave-Metro-Group-Out) to verify unseen-market skill.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")
G = TypeVar("G", bound=Hashable)


@dataclass(frozen=True)
class WalkForwardSplit:
    """Single expanding-window train/validation split over ordered time periods."""

    fold: int
    train_periods: tuple[object, ...]
    embargo_periods: tuple[object, ...]
    test_periods: tuple[object, ...]


@dataclass(frozen=True)
class SpatialBlockSplit:
    """Single spatial-block fold holding out entire metros/CBSAs to test geo generalization."""

    fold: int
    train_groups: tuple[object, ...]
    test_groups: tuple[object, ...]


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


def spatial_block_splits(
    unique_groups: Sequence[G],
    n_folds: int = 4,
) -> list[SpatialBlockSplit]:
    """Generate deterministic K-fold spatial block splits over unique metros/CBSAs.

    Guarantees zero geographic leakage: all properties or submarkets within a held-out
    MSA/CBSA appear exclusively in the validation set for that fold.
    """
    groups = list(dict.fromkeys(unique_groups))
    if len(groups) < 2:
        raise ValueError("Need at least 2 unique spatial groups for spatial block CV.")
    k = min(max(2, n_folds), len(groups))

    buckets: list[list[G]] = [[] for _ in range(k)]
    for idx, grp in enumerate(groups):
        buckets[idx % k].append(grp)

    splits: list[SpatialBlockSplit] = []
    for fold_idx in range(k):
        test_g = tuple(buckets[fold_idx])
        test_set = set(test_g)
        train_g = tuple(g for g in groups if g not in test_set)
        splits.append(
            SpatialBlockSplit(
                fold=fold_idx + 1,
                train_groups=train_g,
                test_groups=test_g,
            )
        )
    return splits
