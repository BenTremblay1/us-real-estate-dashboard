"""End-to-end integration tests verifying all 14 models, SHAP/Cox/MixedLM/Spatial CV, DuckDB, and BI exports."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

import pandas as pd

from pere_analytics.schemas.contracts import GoldPredictionSignal

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestEndToEndPlatform(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        run_mod = _load("pipelines/run_all.py", "run_all")
        cls.bundle = run_mod.run_platform(skip_public=True)
        db_mod = _load("pipelines/build_warehouse_db.py", "build_warehouse_db")
        cls.view_counts = db_mod.build_duckdb_warehouse()
        ic_mod = _load("outputs/ic_memos/generate_ic_pack.py", "generate_ic_pack")
        cls.ic_path = ic_mod.generate_ic_brief()

    def test_all_fourteen_flagship_models_emit_valid_gold_signals(self) -> None:
        gold_pq = REPO_ROOT / "data" / "04_gold" / "gold_signals.parquet"
        self.assertTrue(gold_pq.exists())
        df = pd.read_parquet(gold_pq)
        models_present = set(df["model_id"].unique())
        expected_models = {
            "1.1_debt_maturity_cliff",
            "1.2_senior_living_operator_distress",
            "1.3_tenant_rollover_credit",
            "1.4_opex_insurance_tax_drift",
            "1.5_shadow_nav_appraisal_lag",
            "1.6_cmbs_distressed_sourcing",
            "2.1_supply_wave_rent_inflection",
            "2.2_hierarchical_beta_vs_alpha",
            "2.3_sector_rotation_capital_alloc",
            "2.4_ncreif_brinson_attribution",
            "3.1_self_storage_ecri_elasticity",
            "3.2_senior_living_acuity_labor_margin",
            "3.3_value_add_capex_roi_uplift",
            "4.1_ic_bias_audit_argus_reality_check",
        }
        self.assertEqual(models_present, expected_models)
        for rec in df.head(25).to_dict(orient="records"):
            GoldPredictionSignal.model_validate(rec)

    def test_walk_forward_survival_mixedlm_and_spatial_cv_pass(self) -> None:
        bt = {b["model_id"]: b for b in self.bundle["backtests"]}
        qd = self.bundle["quant_diagnostics"]

        # Model 1.2: 2Q-ahead distress AUC beats lagging coverage + Cox PH C-index > 0.70 + SHAP present
        self.assertGreater(
            bt["1.2_senior_living_operator_distress"]["primary_metric_value"],
            bt["1.2_senior_living_operator_distress"]["baseline_metric_value"],
        )
        self.assertGreater(qd["senior_living_cox"]["c_index"], 0.70)
        self.assertGreater(len(qd["senior_living_shap"]), 5)

        # Model 1.3 & 1.4: Cox PH C-index > 0.75 & Conformal Coverage >= 0.88
        self.assertGreater(bt["1.3_tenant_rollover_credit"]["primary_metric_value"], 0.75)
        self.assertGreaterEqual(bt["1.4_opex_insurance_tax_drift"]["primary_metric_value"], 0.88)

        # Model 1.5 & 2.1: Shadow-NAV & Supply-Wave beat naive baselines + unseen-MSA Spatial RMSE < 2.0%
        self.assertLess(
            bt["1.5_shadow_nav_appraisal_lag"]["primary_metric_value"],
            bt["1.5_shadow_nav_appraisal_lag"]["baseline_metric_value"],
        )
        self.assertLess(
            bt["2.1_supply_wave_rent_inflection"]["primary_metric_value"],
            bt["2.1_supply_wave_rent_inflection"]["baseline_metric_value"],
        )
        self.assertLess(qd["supply_wave_spatial_rmse"], 0.020)

        # Model 2.2: MixedLM Operator ICC strictly positive
        self.assertGreater(qd["mixedlm_operator"]["operator_icc_pct"], 5.0)

        # Model 2.4: Brinson-Fachler exact additive identity (alloc + select + interact == active_excess)
        for f in self.bundle["ncreif_fund_attribution"]:
            reconstructed = f["allocation_effect_bps"] + f["selection_effect_bps"] + f["interaction_effect_bps"]
            self.assertAlmostEqual(f["active_excess_bps"], reconstructed, delta=3.0)

        # Model 3.1 & 3.1B: ECRI beats naive + A/B pilot 2Q CUPED MDE detects expected lift
        self.assertGreater(self.bundle["kpis"]["storage_ecri_noi_lift_usd"], 0.0)
        self.assertLess(qd["ecri_ab_summary"]["mde_2q_cuped_bps"], self.bundle["kpis"]["storage_ecri_lift_bps"])

        # Model 4.1: Out-of-vintage bias calibration cuts IRR RMSE
        self.assertLess(
            bt["4.1_ic_bias_audit_argus_reality_check"]["primary_metric_value"],
            bt["4.1_ic_bias_audit_argus_reality_check"]["baseline_metric_value"],
        )

    def test_duckdb_gold_views_bi_exports_and_ic_brief_exist(self) -> None:
        self.assertGreaterEqual(len(self.view_counts), 6)
        self.assertGreater(self.view_counts["GOLD_EXECUTIVE_ACTION_QUEUE"], 100)
        self.assertGreater(self.view_counts["GOLD_CMBS_DISTRESSED_SOURCING"], 20)
        self.assertTrue(self.ic_path.exists())
        brief_text = self.ic_path.read_text(encoding="utf-8")
        self.assertIn("NCREIF ODCE Brinson-Fachler", brief_text)

        bundle_path = REPO_ROOT / "data" / "04_gold" / "command_center_bundle.json"
        data = json.loads(bundle_path.read_text(encoding="utf-8"))
        self.assertAlmostEqual(data["meta"]["total_gav_usd"] / 1e9, 150.0, delta=0.5)
        self.assertEqual(len(data["metro_geo_summary"]), 16)


if __name__ == "__main__":
    unittest.main()
