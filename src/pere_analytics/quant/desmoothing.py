"""Appraisal desmoothing utilities (Geltner 1993) for NCREIF and private valuations.

Institutional real estate appraisal indices (NCREIF NPI / ODCE and quarterly third-party
appraisals) exhibit strong first-order autocorrelation because appraisers anchor on past
valuations and lagged transaction comps:

    r_reported[t] = (1 - alpha) * r_true[t] + alpha * r_reported[t - 1]

Inverting this filter recovers the underlying unsmoothed clearing-market return series:

    r_true[t] = (r_reported[t] - alpha * r_reported[t - 1]) / (1 - alpha)

Use this before measuring volatility, Sharpe ratios, cross-sector correlations, or
comparing lagged private appraisals to real-time public REITs / CompStak signals.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Sequence


@dataclass(frozen=True)
class DesmoothResult:
    """Outputs of Geltner appraisal desmoothing."""

    alpha: float
    reported_returns: list[float]
    desmoothed_returns: list[float]
    reported_volatility: float
    desmoothed_volatility: float
    volatility_multiplier: float


def _sample_std(values: Sequence[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    mean = sum(values) / n
    variance = sum((v - mean) ** 2 for v in values) / (n - 1)
    return math.sqrt(variance)


def estimate_smoothing_alpha(
    reported_returns: Sequence[float],
    max_alpha: float = 0.90,
) -> float:
    """Estimate first-order appraisal smoothing parameter alpha via lag-1 autocorrelation."""
    if len(reported_returns) < 4:
        raise ValueError("Need at least 4 periods to estimate lag-1 autocorrelation.")

    x = reported_returns[:-1]
    y = reported_returns[1:]
    mean_x = sum(x) / len(x)
    mean_y = sum(y) / len(y)

    cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    var_x = sum((xi - mean_x) ** 2 for xi in x)
    var_y = sum((yi - mean_y) ** 2 for yi in y)

    if var_x <= 0.0 or var_y <= 0.0:
        return 0.0

    rho_1 = cov / math.sqrt(var_x * var_y)
    return max(0.0, min(max_alpha, rho_1))


def geltner_desmooth(
    reported_returns: Sequence[float],
    alpha: Optional[float] = None,
) -> DesmoothResult:
    """Apply Geltner first-order desmoothing to a periodic appraisal return series.

    Args:
        reported_returns: Ordered periodic returns (e.g., quarterly decimals like 0.021).
        alpha: Optional smoothing weight in [0, 0.95). If omitted, estimated from lag-1
            autocorrelation of ``reported_returns``.

    Returns:
        ``DesmoothResult`` containing unsmoothed returns (aligned from period 1 onward)
        and volatility expansion diagnostics.
    """
    if len(reported_returns) < 4:
        raise ValueError("Need at least 4 return periods for Geltner desmoothing.")

    smoothing = (
        estimate_smoothing_alpha(reported_returns) if alpha is None else float(alpha)
    )
    if not (0.0 <= smoothing < 0.95):
        raise ValueError(f"alpha must be in [0.0, 0.95); got {smoothing}.")

    denom = 1.0 - smoothing
    desmoothed = [
        (reported_returns[t] - smoothing * reported_returns[t - 1]) / denom
        for t in range(1, len(reported_returns))
    ]
    aligned_reported = list(reported_returns[1:])

    vol_rep = _sample_std(aligned_reported)
    vol_true = _sample_std(desmoothed)
    multiplier = (vol_true / vol_rep) if vol_rep > 0 else 1.0

    return DesmoothResult(
        alpha=smoothing,
        reported_returns=aligned_reported,
        desmoothed_returns=desmoothed,
        reported_volatility=vol_rep,
        desmoothed_volatility=vol_true,
        volatility_multiplier=multiplier,
    )
