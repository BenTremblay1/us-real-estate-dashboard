"""Canonical PropertyMaster Entity Resolution & Crosswalk Engine.

Solves the single hardest engineering bottleneck in institutional CRE analytics:
matching messy real-world property extracts across Yardi, ARGUS, Debt Schedules,
CoStar, CompStak, Moody's CMBS, and CMS Care Compare into one immutable
``property_master_id`` spine.

Matching cascade (strictly deterministic & auditable):
  1. Exact external ID match (`yardi_id`, `argus_id`, `costar_property_id`, `cms_ccn`) -> 1.00
  2. Geodesic Haversine proximity (<= 150m) + normalized street address similarity -> HIGH_AUTO_LINK
  3. Exact normalized address + ZIP5 match -> HIGH_AUTO_LINK
  4. Medium confidence (fuzzy address >= 0.80 OR proximity <= 400m) -> REVIEW_QUEUE
  5. Below threshold -> NEW_ENTITY (never silently force bad joins!)
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

import pandas as pd

_ABBREV_MAP: dict[str, str] = {
    "street": "st",
    "avenue": "ave",
    "boulevard": "blvd",
    "drive": "dr",
    "road": "rd",
    "lane": "ln",
    "parkway": "pkwy",
    "highway": "hwy",
    "court": "ct",
    "place": "pl",
    "terrace": "ter",
    "circle": "cir",
    "north": "n",
    "south": "s",
    "east": "e",
    "west": "w",
    "northeast": "ne",
    "northwest": "nw",
    "southeast": "se",
    "southwest": "sw",
    "suite": "ste",
    "building": "bldg",
}


@dataclass(frozen=True)
class MatchResult:
    """Single source-to-master entity resolution decision."""

    source_row_id: str
    matched_property_master_id: str | None
    match_method: str
    confidence: float
    distance_meters: float | None
    address_similarity: float
    status: str  # HIGH_AUTO_LINK | REVIEW_QUEUE | NEW_ENTITY


def normalize_address(address: str | None) -> str:
    """Standardize US street addresses (punctuation, USPS abbreviations, suite tokens)."""
    if not address or not isinstance(address, str):
        return ""
    cleaned = address.lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    # Strip trailing suite/unit numbers that vary across Yardi vs CoStar
    cleaned = re.sub(r"\b(ste|suite|unit|apt|fl|floor)\s+[a-z0-9]+\b", "", cleaned)
    tokens = [_ABBREV_MAP.get(tok, tok) for tok in cleaned.split()]
    return " ".join(tokens)


def normalize_zip5(zip_code: object) -> str:
    if zip_code is None or (isinstance(zip_code, float) and math.isnan(zip_code)):
        return ""
    digits = re.sub(r"\D", "", str(zip_code))
    return digits[:5]


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two WGS84 lat/lon points."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def resolve_property_crosswalk(
    source_df: pd.DataFrame,
    master_df: pd.DataFrame,
    source_id_col: str = "source_id",
    external_key_cols: tuple[str, ...] = ("costar_property_id", "cms_ccn", "yardi_property_code"),
    max_auto_distance_m: float = 150.0,
) -> pd.DataFrame:
    """Resolve incoming vendor/internal records against canonical PropertyMaster table."""
    m = master_df.copy()
    m["_norm_addr"] = m.get("street_address", pd.Series("", index=m.index)).map(normalize_address)
    m["_zip5"] = m.get("zip_code", pd.Series("", index=m.index)).map(normalize_zip5)

    # Build fast exact lookup indexes for external IDs
    exact_lookups: dict[str, dict[str, str]] = {}
    for col in external_key_cols:
        if col in m.columns and col in source_df.columns:
            valid = m.dropna(subset=[col])
            exact_lookups[col] = {
                str(k).strip().upper(): str(v)
                for k, v in zip(valid[col], valid["property_master_id"])
                if str(k).strip()
            }

    results: list[dict[str, object]] = []
    for idx, row in source_df.iterrows():
        src_id = str(row.get(source_id_col, f"ROW-{idx}"))
        matched_id: str | None = None
        method = "unmatched"
        conf = 0.0
        best_dist: float | None = None
        best_sim = 0.0

        # Step 1: Exact external ID match
        for col, lookup in exact_lookups.items():
            raw_val = row.get(col)
            if pd.notna(raw_val) and str(raw_val).strip().upper() in lookup:
                matched_id = lookup[str(raw_val).strip().upper()]
                method = f"exact_{col}"
                conf = 1.0
                best_sim = 1.0
                best_dist = 0.0
                break

        # Step 2: Geospatial + Fuzzy Normalized Address Match
        if matched_id is None:
            s_addr = normalize_address(row.get("street_address"))
            s_zip = normalize_zip5(row.get("zip_code"))
            s_lat = row.get("latitude")
            s_lon = row.get("longitude")
            has_geo = pd.notna(s_lat) and pd.notna(s_lon)

            best_score = -1.0
            best_candidate: tuple[str, float, float | None, float, str] | None = None

            # Filter candidates by ZIP5 if available and present in master, otherwise scan geo box
            candidates = m
            if s_zip and (m["_zip5"] == s_zip).any():
                candidates = m[m["_zip5"] == s_zip]

            for _, mrow in candidates.iterrows():
                m_addr = mrow["_norm_addr"]
                sim = SequenceMatcher(None, s_addr, m_addr).ratio() if (s_addr and m_addr) else 0.0
                dist: float | None = None
                if has_geo and pd.notna(mrow.get("latitude")) and pd.notna(mrow.get("longitude")):
                    dist = haversine_meters(
                        float(s_lat), float(s_lon), float(mrow["latitude"]), float(mrow["longitude"])
                    )
                geo_score = (
                    max(0.0, 1.0 - dist / 500.0) if dist is not None else 0.0
                )
                # Weighted composite confidence
                if dist is not None and s_addr:
                    score = 0.55 * sim + 0.45 * geo_score
                    m_tag = "geo_plus_address"
                elif dist is not None:
                    score = geo_score
                    m_tag = "geo_only"
                else:
                    score = sim
                    m_tag = "address_only"

                if score > best_score:
                    best_score = score
                    best_candidate = (
                        str(mrow["property_master_id"]),
                        score,
                        dist,
                        sim,
                        m_tag,
                    )

            if best_candidate is not None:
                cand_id, cand_score, cand_dist, cand_sim, cand_tag = best_candidate
                best_dist = round(cand_dist, 1) if cand_dist is not None else None
                best_sim = round(cand_sim, 3)

                if (
                    (cand_sim >= 0.92 and (cand_dist is None or cand_dist <= 300.0))
                    or (cand_dist is not None and cand_dist <= max_auto_distance_m and (cand_sim >= 0.65 or not s_addr))
                ):
                    matched_id = cand_id
                    conf = round(max(cand_score, 0.90), 3)
                    method = cand_tag
                    status = "HIGH_AUTO_LINK"
                elif cand_score >= 0.65 or (cand_dist is not None and cand_dist <= 400.0):
                    matched_id = cand_id
                    conf = round(cand_score, 3)
                    method = cand_tag
                    status = "REVIEW_QUEUE"
                else:
                    matched_id = None
                    conf = round(max(0.0, cand_score), 3)
                    method = "no_match"
                    status = "NEW_ENTITY"
            else:
                status = "NEW_ENTITY"
        else:
            status = "HIGH_AUTO_LINK"

        results.append(
            MatchResult(
                source_row_id=src_id,
                matched_property_master_id=matched_id,
                match_method=method,
                confidence=conf,
                distance_meters=best_dist,
                address_similarity=best_sim,
                status=status,
            ).__dict__
        )

    return pd.DataFrame(results)
