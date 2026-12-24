"""Canonical Pydantic data contracts bridging Public, Vendor, Internal, and Gold layers."""

from .contracts import (
    ArgusValuationSnapshot,
    DebtTranche,
    FinancialPeriod,
    FundStrategy,
    GoldPredictionSignal,
    MacroSeriesPoint,
    ModelPillar,
    PropertyMaster,
    PropertySector,
    RiskTier,
    SelfStorageFacilityMetrics,
    SeniorLivingFacilityMetrics,
)

__all__ = [
    "ArgusValuationSnapshot",
    "DebtTranche",
    "FinancialPeriod",
    "FundStrategy",
    "GoldPredictionSignal",
    "MacroSeriesPoint",
    "ModelPillar",
    "PropertyMaster",
    "PropertySector",
    "RiskTier",
    "SelfStorageFacilityMetrics",
    "SeniorLivingFacilityMetrics",
]
