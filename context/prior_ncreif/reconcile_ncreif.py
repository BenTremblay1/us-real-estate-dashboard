"""Auto-Profiler & Reconciler for prior local `Antigravity NCREIF` context files.

Drop any notes, markdown memos, scripts, notebooks, or NCREIF CSV/Excel extracts from
`/Users/hannah/Desktop/Real Estate/Antigravity NCREIF` into `context/prior_ncreif/`
(or licensed raw CSVs into `data/01_raw/ncreif/`) and run:

    python3 context/prior_ncreif/reconcile_ncreif.py

The tool catalogs every file, auto-detects NCREIF time-series tables, runs Geltner
appraisal-lag desmoothing diagnostics via `pipelines/vendor/ncreif_adapter.py`, and
generates `context/prior_ncreif/RECONCILIATION_REPORT.md`.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_ncreif_adapter() -> Any:
    path = REPO_ROOT / "pipelines" / "vendor" / "ncreif_adapter.py"
    spec = importlib.util.spec_from_file_location("ncreif_adapter", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def reconcile_prior_ncreif(
    context_dir: Path | str | None = None,
    raw_ncreif_dir: Path | str | None = None,
) -> Path:
    """Scan context/prior_ncreif and data/01_raw/ncreif, ingest NCREIF tables, and emit report."""
    ctx = Path(context_dir) if context_dir else (REPO_ROOT / "context" / "prior_ncreif")
    raw_dir = Path(raw_ncreif_dir) if raw_ncreif_dir else (REPO_ROOT / "data" / "01_raw" / "ncreif")
    adapter = _load_ncreif_adapter()

    data_files: list[Path] = []
    doc_files: list[Path] = []

    for root in (ctx, raw_dir):
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.name in {"README.md", "reconcile_ncreif.py", "RECONCILIATION_REPORT.md"}:
                continue
            if p.suffix.lower() in {".csv", ".xlsx", ".xls"}:
                data_files.append(p)
            elif p.suffix.lower() in {".md", ".txt", ".py", ".ipynb", ".sql", ".json"}:
                doc_files.append(p)

    lines = [
        "# Prior `Antigravity NCREIF` Reconciliation Report",
        "",
        f"- **Context directory scanned:** `{ctx}`",
        f"- **Raw NCREIF directory scanned:** `{raw_dir}`",
        f"- **Structured data files found:** {len(data_files)}",
        f"- **Notes / scripts / docs found:** {len(doc_files)}",
        "",
    ]

    if not data_files and not doc_files:
        lines.extend(
            [
                "## Status: Ready for Your Local Files",
                "No prior files have been dropped into `context/prior_ncreif/` or `data/01_raw/ncreif/` yet.",
                "",
                "### Next Step",
                "1. Copy notes, methodology markdown, or scripts from `/Users/hannah/Desktop/Real Estate/Antigravity NCREIF` into `context/prior_ncreif/`.",
                "2. Copy licensed NCREIF CSV/Excel files into `data/01_raw/ncreif/` (gitignored for license compliance).",
                "3. Re-run `python3 context/prior_ncreif/reconcile_ncreif.py` to ingest, Geltner-desmooth, and map directly into `data/02_staged/vendor/ncreif_benchmarks.parquet`.",
            ]
        )
    else:
        if doc_files:
            lines.append("## Research Notes & Code Discovered")
            for df_p in doc_files:
                lines.append(f"- `{df_p.name}` ({df_p.stat().st_size:,} bytes)")
            lines.append("")

        if data_files:
            lines.append("## NCREIF Data Table Ingestion & Geltner Desmoothing Diagnostics")
            for p in data_files:
                try:
                    res = adapter.ingest_ncreif_file(p)
                    lines.append(
                        f"- **`{p.name}`**: Ingested **{res['rows_ingested']} rows** "
                        f"({res['date_range'][0]} to {res['date_range'][1]}) across sectors `{res['sectors']}`."
                    )
                    for d in res["desmooth_diagnostics"]:
                        lines.append(
                            f"  - `{d['sector']}` ({d['geography']}): estimated smoothing "
                            f"$\\alpha={d['estimated_alpha']}$, volatility multiplier **{d['volatility_multiplier']}x**"
                        )
                except Exception as exc:
                    lines.append(f"- **`{p.name}`**: Needs column mapping review (`{exc}`)")

    report_path = ctx / "RECONCILIATION_REPORT.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[RECONCILE] Wrote NCREIF reconciliation report -> {report_path}")
    return report_path


if __name__ == "__main__":
    reconcile_prior_ncreif()
