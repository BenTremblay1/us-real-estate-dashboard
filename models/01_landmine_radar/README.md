# Pillar 1 — Landmine Radar (Downside Avoidance)

Models in this directory run continuously to catch asymmetric downside **2–6 quarters before GAAP NOI or third-party appraisals reflect the hit**.

| Model | Target Paradigm | Data Phase | Output Contract |
| :--- | :--- | :--- | :--- |
| `1.1_debt_maturity_cliff` | Monte Carlo CFaR + Refi Hazard (`pere_analytics.quant.debt_stress`) | Phase 1 -> 3 | `GoldPredictionSignal` |
| `1.2_senior_living_operator_distress` | Leading-Indicator Panel Anomaly + Distress Hazard (CMS PBJ + EBITDAR) | **Phase 1 Ready** -> 3 | `GoldPredictionSignal` |
| `1.3_tenant_rollover_credit` | Competing-Risks Survival (Renew / Downsize / Vacate) | Phase 2 -> 3 | `GoldPredictionSignal` |
| `1.4_opex_insurance_tax_drift` | Quantile Regression / Conformal Anomaly Detection | Phase 1 -> 3 | `GoldPredictionSignal` |
| `1.5_shadow_nav_appraisal_lag` | Geltner Desmoothing + REIT/CompStak State-Space Nowcast | **Phase 1 Ready** -> 3 | `GoldPredictionSignal` |
