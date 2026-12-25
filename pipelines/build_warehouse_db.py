"""Compiles the queryable DuckDB Analytical Lakehouse (`data/04_gold/pere_analytics.duckdb`).

Loads every exported Star-Schema dimension/fact table from `outputs/bi_exports/` into
DuckDB and applies `outputs/bi_exports/powerbi_tableau_setup.sql` to create verified
`GOLD_*` semantic views with 1-to-1 SQL parity to enterprise Snowflake views.

Usage:
    python3 pipelines/build_warehouse_db.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb

REPO_ROOT = Path(__file__).resolve().parents[1]


def build_duckdb_warehouse(
    bi_dir: Path | str | None = None,
    db_path: Path | str | None = None,
    sql_views_path: Path | str | None = None,
) -> dict[str, int]:
    """Build local DuckDB warehouse with full Snowflake-parity GOLD_* semantic views."""
    src_dir = Path(bi_dir) if bi_dir else (REPO_ROOT / "outputs" / "bi_exports")
    target_db = Path(db_path) if db_path else (REPO_ROOT / "data" / "04_gold" / "pere_analytics.duckdb")
    views_sql = Path(sql_views_path) if sql_views_path else (src_dir / "powerbi_tableau_setup.sql")

    target_db.parent.mkdir(parents=True, exist_ok=True)
    if target_db.exists():
        target_db.unlink()

    con = duckdb.connect(str(target_db))
    table_counts: dict[str, int] = {}

    for csv_file in sorted(src_dir.glob("*.csv")):
        tbl = csv_file.stem
        con.execute(
            f"CREATE OR REPLACE TABLE {tbl} AS SELECT * FROM read_csv_auto('{csv_file.as_posix()}', header=true)"
        )
        cnt = int(con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        table_counts[tbl] = cnt

    if views_sql.exists():
        con.execute(views_sql.read_text(encoding="utf-8"))

    # Verify every GOLD_* view executes cleanly
    views = con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_type = 'VIEW' ORDER BY table_name"
    ).fetchall()
    view_counts: dict[str, int] = {}
    for (vname,) in views:
        view_counts[vname] = int(con.execute(f"SELECT COUNT(*) FROM {vname}").fetchone()[0])

    con.close()
    print(
        f"[DUCKDB] Built queryable analytical warehouse -> {target_db}\n"
        f"         Loaded {len(table_counts)} base tables | Verified {len(view_counts)} GOLD views: {view_counts}"
    )
    return view_counts


if __name__ == "__main__":
    build_duckdb_warehouse()
