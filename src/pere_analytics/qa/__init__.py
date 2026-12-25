"""Automated Institutional Data Quality (DQ) Gate for swap-in vendor & internal data."""

from .data_quality import DataQualityReport, validate_staged_dataframe

__all__ = ["DataQualityReport", "validate_staged_dataframe"]
