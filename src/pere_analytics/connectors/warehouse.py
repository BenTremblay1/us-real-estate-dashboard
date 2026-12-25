"""Local-to-Snowflake medallion storage contract.

Provides immediate local JSONL persistence for Phase 1 public ingestion and Gold
serving outputs, while defining the exact Snowflake configuration interface used
when blending enterprise vendor and internal warehouse tables.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class WarehouseConfig:
    """Enterprise Snowflake configuration loaded strictly from environment variables."""

    account: str
    user: str
    warehouse: str
    database: str
    role: str = "PERE_ANALYTICS_ROLE"

    @classmethod
    def from_env(cls) -> WarehouseConfig:
        required = [
            "SNOWFLAKE_ACCOUNT",
            "SNOWFLAKE_USER",
            "SNOWFLAKE_WAREHOUSE",
            "SNOWFLAKE_DATABASE",
        ]
        missing = [var for var in required if not os.getenv(var)]
        if missing:
            raise OSError(
                f"Missing Snowflake environment variables: {', '.join(missing)}"
            )
        return cls(
            account=os.environ["SNOWFLAKE_ACCOUNT"],
            user=os.environ["SNOWFLAKE_USER"],
            warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
            database=os.environ["SNOWFLAKE_DATABASE"],
            role=os.getenv("SNOWFLAKE_ROLE", "PERE_ANALYTICS_ROLE"),
        )


class LocalLakehouseStore:
    """Read/write typed Pydantic records to local medallion JSONL files."""

    def __init__(self, data_root: Path | str = "data") -> None:
        self.data_root = Path(data_root)

    def write_records(
        self,
        layer: str,
        relative_path: str,
        records: Iterable[BaseModel],
    ) -> Path:
        target = self.data_root / layer / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as fh:
            for record in records:
                fh.write(record.model_dump_json() + "\n")
        return target

    def read_records(
        self,
        layer: str,
        relative_path: str,
        model_cls: type[T],
    ) -> list[T]:
        target = self.data_root / layer / relative_path
        rows: list[T] = []
        with target.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if stripped:
                    rows.append(model_cls.model_validate(json.loads(stripped)))
        return rows


def export_gold_for_web_json(
    records: Sequence[BaseModel],
    output_path: Path | str,
) -> Path:
    """Export validated GoldPredictionSignal records as JSON for HTML decision apps."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = [json.loads(r.model_dump_json()) for r in records]
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target
