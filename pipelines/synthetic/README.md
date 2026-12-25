# Synthetic \$150B PERE Sandbox Generator (Swappable Placeholder)

`generate_portfolio.py` synthesizes a mathematically coherent, institutional-scale **\$150B AUM** dataset across 6 Funds (Diversified Core/Core+/Value-Add/Opportunistic, Self-Storage, and Healthcare/Senior Living), 16 U.S. MSAs, 40 submarkets, 12 JV operators, and 28 quarterly periods (`2020Q1`–`2026Q4`).

## Swapping in Real Internal & Vendor Data

Every table generated into `data/02_staged/synthetic/` conforms strictly to the canonical contracts in `src/pere_analytics/schemas/contracts.py`. When your Snowflake / Yardi / ARGUS / NCREIF / CoStar / CompStak / Moody's tables come online:

1. Point your `pipelines/vendor/` and `pipelines/internal/` loaders to emit the exact same Parquet filenames and column contracts into `data/02_staged/` (or Snowflake `STAGED.*` views).
2. Re-run `python3 pipelines/run_all.py --data-source staged` — **zero changes required in any model under `models/` or any Power BI / Tableau / HTML visual**.
