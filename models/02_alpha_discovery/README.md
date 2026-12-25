# Pillar 2 — Alpha Discovery (Mispricing, Timing & Relative Value)

Models here position acquisitions, dispositions, and sector weights **ahead of lagged appraisal benchmarks (NCREIF NPI/ODCE)**.

| Model | Target Paradigm | Data Phase | Output Contract |
| :--- | :--- | :--- | :--- |
| `2.1_supply_wave_rent_inflection` | Distributed-Lag Panel Forecast (Permits + CoStar Pipeline + CompStak + QCEW) | **Phase 1 Ready** -> 2 | `GoldPredictionSignal` |
| `2.2_hierarchical_beta_vs_alpha` | Hierarchical Bayesian / Mixed-Effects Panel Decomposition | Phase 2 -> 3 | `GoldPredictionSignal` |
| `2.3_sector_rotation_capital_alloc` | Desmoothed Cross-Sector Excess Return & Regime Allocator | **Phase 1 Ready** -> 2 | `GoldPredictionSignal` |
