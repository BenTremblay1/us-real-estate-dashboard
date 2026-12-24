# Medallion Data Layers (Gitignored)

All actual data files under `01_raw/`, `02_staged/`, `03_features/`, and `04_gold/` are **gitignored** to prevent licensed vendor data (NCREIF, CoStar, CompStak, Moody's) or proprietary firm financials from entering version control.

See [`docs/03_data_architecture.md`](../docs/03_data_architecture.md) for table contracts and Snowflake parity.
