"""End-to-end integration tests verifying all 4 pillars, swap-in contracts, and walk-forward skill."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from pere_analytics.schemas.contracts import GoldPredictionSignal

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestEndToEndPlatform(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "run_all", REPO_ROOT / "pipelines" / "run_all.py"
        )
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        # Execute full pipeline skipping outbound HTTP for deterministic CI speed
        cls.bundle = mod.run_platform(skip_public=True)

    def test_all_twelve_flagship_models_emit_valid_gold_signals(self) -> None:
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
            "2.1_supply_wave_rent_inflection",
            "2.2_hierarchical_beta_vs_alpha",
            "2.3_sector_rotation_capital_alloc",
            "3.1_self_storage_ecri_elasticity",
            "3.2_senior_living_acuity_labor_margin",
            "3.3_value_add_capex_roi_uplift",
            "4.1_ic_bias_audit_argus_reality_check",
        }
        self.assertEqual(models_present, expected_models)

        # Spot-validate GoldPredictionSignal schema on sample records
        for rec in df.head(20).to_dict(orient="records"):
            GoldPredictionSignal.model_validate(rec)

    def test_walk_forward_models_beat_naive_baselines_out_of_time(self) -> None:
        bt = {b["model_id"]: b for b in self.bundle["backtests"]}
        # Model 1.2: Senior Living 2Q-ahead distress AUC beats lagging coverage baseline
        self.assertGreater(
            bt["1.2_senior_living_operator_distress"]["primary_metric_value"],
            bt["1.2_senior_living_operator_distress"]["baseline_metric_value"],
        )
        # Model 1.5: Shadow-NAV nowcast RMSE beats lagged NCREIF baseline
        self.assertLess(
            bt["1.5_shadow_nav_appraisal_lag"]["primary_metric_value"],
            bt["1.5_shadow_nav_appraisal_lag"]["baseline_metric_value"],
        )
        # Model 2.1: Supply-wave 4Q rent RMSE beats naive trailing extrapolation
        self.assertLess(
            bt["2.1_supply_wave_rent_inflection"]["primary_metric_value"],
            bt["2.1_supply_wave_rent_inflection"]["baseline_metric_value"],
        )
        # Model 3.1: Self-storage ECRI elasticity beats mean move-out baseline & delivers positive NOI lift
        self.assertLess(
            bt["3.1_self_storage_ecri_elasticity"]["primary_metric_value"],
            bt["3.1_self_storage_ecri_elasticity"]["baseline_metric_value"],
        )
        self.assertGreater(self.bundle["kpis"]["storage_ecri_noi_lift_usd"], 0.0)
        # Model 4.1: Out-of-vintage IC bias calibration cuts IRR RMSE vs uncalibrated underwriting
        self.assertLess(
            bt["4.1_ic_bias_audit_argus_reality_check"]["primary_metric_value"],
            bt["4.1_ic_bias_audit_argus_reality_check"]["baseline_metric_value"],
        )

    def test_bi_star_schema_exports_and_bundle_exist(self) -> None:
        bi_dir = REPO_ROOT / "outputs" / "bi_exports"
        for fname in [
            "dim_property.csv",
            "dim_operator_alpha.csv",
            "dim_submarket_supply_clock.csv",
            "fact_gold_signals.csv",
            "fact_debt_maturity_cliff.csv",
            "fact_ic_bias_team_audit.csv",
            "fact_backtest_metrics.csv",
        ]:
            self.assertTrue((bi_dir / fname).exists(), f"Missing BI export: {fname}")

        bundle_path = REPO_ROOT / "data" / "04_gold" / "command_center_bundle.json"
        data = json.loads(bundle_path.read_text(encoding="utf-8"))
        self.assertAlmostEqual(data["meta"]["total_gav_usd"] / 1e9, 150.0, delta=0.5)


if __name__ == "__main__":
    unittest.main()
