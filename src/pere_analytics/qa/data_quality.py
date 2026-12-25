"""Institutional Data Quality (DQ) Gate for Vendor & Internal Data Swap-In.

Runs automated, auditable quality assertions before ANY incoming Yardi, ARGUS,
Debt Schedule, NCREIF, CoStar, or CompStak extract is allowed into `data/02_staged/`:
  1. Required column presence check
  2. Strict Pydantic contract validation (row-level error quarantine)
  3. Point-in-time look-ahead leakage check (`available_date >= period_end_date`)
  4. Duplicate primary/composite key detection
  5. Critical null-rate threshold check
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import pandas as pd
from pydantic import BaseModel, ValidationError


@dataclass
class DataQualityReport:
    """Structured audit scorecard emitted by the swap-in DQ gate."""

    table_name: str
    total_rows: int
    valid_rows: int
    quarantined_rows: int
    duplicate_key_rows: int
    lookahead_violations: int
    missing_columns: list[str] = field(default_factory=list)
    high_null_columns: dict[str, float] = field(default_factory=dict)
    sample_errors: list[str] = field(default_factory=list)

    @property
    def pass_rate(self) -> float:
        return (self.valid_rows / self.total_rows) if self.total_rows > 0 else 0.0

    @property
    def passed(self) -> bool:
        return (
            len(self.missing_columns) == 0
            and self.lookahead_violations == 0
            and self.duplicate_key_rows == 0
            and self.pass_rate >= 0.98
        )


def validate_staged_dataframe(
    df: pd.DataFrame,
    model_cls: type[BaseModel],
    table_name: str,
    primary_key_cols: Sequence[str] = (),
    max_null_pct: float = 0.15,
    max_sample_errors: int = 5,
) -> tuple[pd.DataFrame, pd.DataFrame, DataQualityReport]:
    """Validate an incoming DataFrame against a Pydantic contract and quarantine bad rows.

    Returns:
        ``(valid_df, quarantined_df, report)``
    """
    required_fields = [
        name for name, fld in model_cls.model_fields.items() if fld.is_required()
    ]
    missing_cols = [c for c in required_fields if c not in df.columns]
    if missing_cols:
        report = DataQualityReport(
            table_name=table_name,
            total_rows=len(df),
            valid_rows=0,
            quarantined_rows=len(df),
            duplicate_key_rows=0,
            lookahead_violations=0,
            missing_columns=missing_cols,
            sample_errors=[f"Missing required schema columns: {missing_cols}"],
        )
        return df.iloc[0:0].copy(), df.copy(), report

    # Check null rates on required columns
    high_nulls: dict[str, float] = {}
    for col in required_fields:
        null_pct = float(df[col].isna().mean()) if len(df) else 0.0
        if null_pct > max_null_pct:
            high_nulls[col] = round(null_pct, 4)

    # Check duplicate primary/composite keys
    dup_count = 0
    if primary_key_cols and all(c in df.columns for c in primary_key_cols):
        dup_count = int(df.duplicated(subset=list(primary_key_cols)).sum())

    # Check point-in-time look-ahead leakage explicitly
    lookahead_cnt = 0
    if "period_end_date" in df.columns and "available_date" in df.columns:
        p_dt = pd.to_datetime(df["period_end_date"], errors="coerce")
        a_dt = pd.to_datetime(df["available_date"], errors="coerce")
        lookahead_cnt = int((a_dt < p_dt).sum())

    # Validate row-by-row against Pydantic contract and quarantine invalid rows cleanly
    valid_records: list[dict[str, object]] = []
    bad_indices: list[int] = []
    sample_errors: list[str] = []

    for idx, rec in enumerate(df.to_dict(orient="records")):
        # Replace pandas NaN with None so Pydantic Optional fields validate cleanly
        clean_rec = {k: (None if pd.isna(v) else v) for k, v in rec.items()}
        try:
            validated = model_cls.model_validate(clean_rec)
            valid_records.append(validated.model_dump())
        except ValidationError as exc:
            bad_indices.append(idx)
            if len(sample_errors) < max_sample_errors:
                first_err = exc.errors()[0]
                sample_errors.append(
                    f"Row {idx} [{'.'.join(str(x) for x in first_err['loc'])}]: {first_err['msg']}"
                )

    valid_df = pd.DataFrame(valid_records) if valid_records else df.iloc[0:0].copy()
    quarantined_df = df.iloc[bad_indices].copy() if bad_indices else df.iloc[0:0].copy()

    report = DataQualityReport(
        table_name=table_name,
        total_rows=len(df),
        valid_rows=len(valid_df),
        quarantined_rows=len(quarantined_df),
        duplicate_key_rows=dup_count,
        lookahead_violations=lookahead_cnt,
        missing_columns=[],
        high_null_columns=high_nulls,
        sample_errors=sample_errors,
    )
    return valid_df, quarantined_df, report
