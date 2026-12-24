# Decision Outputs Layer

All visual channels read exclusively from `data/04_gold/` (or Snowflake `GOLD_*` views) — never duplicate statistical math in BI formulas or frontend JavaScript.

- `bi_exports/` — Star-schema flat tables/views feeding **Power BI** and **Tableau** (gitignored).
- `web_apps/` — Interactive HTML executive briefs, IC stress simulators, and geospatial supply-wave explorers.
- `ic_memos/` — Version-locked Investment Committee exhibits (gitignored).

See [`docs/04_visual_delivery_strategy.md`](../docs/04_visual_delivery_strategy.md).
