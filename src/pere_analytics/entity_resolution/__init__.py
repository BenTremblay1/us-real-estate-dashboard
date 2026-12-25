"""Entity resolution & PropertyMaster crosswalk utilities."""

from .property_master import (
    MatchResult,
    haversine_meters,
    normalize_address,
    resolve_property_crosswalk,
)

__all__ = [
    "MatchResult",
    "haversine_meters",
    "normalize_address",
    "resolve_property_crosswalk",
]
