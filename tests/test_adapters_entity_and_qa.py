"""Unit tests for Entity Resolution, Institutional DQ Gate, Vendor/Internal Adapters, Spatial CV, and Excel Pack."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from pere_analytics.entity_resolution.property_master import (
    haversine_meters,
    normalize_address,
    resolve_property_crosswalk,
)
from pere_analytics.qa.data_quality import validate_staged_dataframe
from pere_analytics.quant.validation import spatial_block_splits
from pere_analytics.schemas.contracts import FinancialPeriod

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load(rel_path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestEntityResolutionAndSpatialCV(unittest.TestCase):
    def test_address_normalization_and_crosswalk_matching(self) -> None:
        self.assertEqual(
            normalize_address("1400 North Commerce Parkway, Suite 200"),
            normalize_address("1400 N. Commerce Pkwy"),
        )
        self.assertLess(haversine_meters(32.7767, -96.7970, 32.7772, -96.7971), 80.0)

        master = pd.DataFrame(
            [
                {
                    "property_master_id": "PROP-0001",
                    "street_address": "1400 N Commerce Pkwy",
                    "zip_code": "75201",
                    "latitude": 32.7767,
                    "longitude": -96.7970,
                    "costar_property_id": "CS-1001",
                },
                {
                    "property_master_id": "PROP-0002",
                    "street_address": "2200 Bayshore Blvd",
                    "zip_code": "33629",
                    "latitude": 27.9320,
                    "longitude": -82.4820,
                    "costar_property_id": "CS-2002",
                },
            ]
        )
        incoming = pd.DataFrame(
            [
                # Exact external ID match
                {"source_id": "S1", "costar_property_id": "cs-1001", "street_address": "Wrong Addr", "zip_code": "00000", "latitude": 0.0, "longitude": 0.0},
                # Fuzzy address + near geo match without external ID
                {"source_id": "S2", "costar_property_id": None, "street_address": "2200 Bayshore Boulevard Ste 10", "zip_code": "33629", "latitude": 27.9323, "longitude": -82.4818},
                # Totally unrelated property -> NEW_ENTITY
                {"source_id": "S3", "costar_property_id": None, "street_address": "999 Market St", "zip_code": "94103", "latitude": 37.7820, "longitude": -122.4090},
            ]
        )
        res = resolve_property_crosswalk(incoming, master)
        self.assertEqual(res.loc[0, "matched_property_master_id"], "PROP-0001")
        self.assertEqual(res.loc[0, "status"], "HIGH_AUTO_LINK")
        self.assertEqual(res.loc[1, "matched_property_master_id"], "PROP-0002")
        self.assertEqual(res.loc[1, "status"], "HIGH_AUTO_LINK")
        self.assertIsNone(res.loc[2, "matched_property_master_id"])
        self.assertEqual(res.loc[2, "status"], "NEW_ENTITY")

    def test_spatial_block_cv_has_zero_metro_overlap(self) -> None:
        cbsas = [f"1000{i}" for i in range(8)]
        splits = spatial_block_splits(cbsas, n_folds=4)
        self.assertEqual(len(splits), 4)
        seen_test = set()
        for sp in splits:
            self.assertTrue(set(sp.train_groups).isdisjoint(set(sp.test_groups)))
            seen_test.update(sp.test_groups)
        self.assertEqual(seen_test, set(cbsas))


class TestDataQualityAndAdapters(unittest.TestCase):
    def test_dq_gate_quarantines_lookahead_and_bad_rows(self) -> None:
        df = pd.DataFrame(
            [
                {
                    "property_master_id": "PROP-1",
                    "period_end_date": date(2026, 6, 30),
                    "available_date": date(2026, 7, 25),
                    "gross_potential_revenue": 1_000_000.0,
                    "concessions_and_vacancy": 50_000.0,
                    "effective_gross_income": 950_000.0,
                    "noi_actual": 620_000.0,
                },
                {
                    "property_master_id": "PROP-2",
                    "period_end_date": date(2026, 6, 30),
                    "available_date": date(2026, 6, 15),  # Illegal look-ahead!
                    "gross_potential_revenue": 1_000_000.0,
                    "concessions_and_vacancy": 50_000.0,
                    "effective_gross_income": 950_000.0,
                    "noi_actual": 600_000.0,
                },
            ]
        )
        valid, bad, report = validate_staged_dataframe(
            df, FinancialPeriod, "financials", primary_key_cols=("property_master_id", "period_end_date")
        )
        self.assertEqual(len(valid), 1)
        self.assertEqual(len(bad), 1)
        self.assertEqual(report.lookahead_violations, 1)
        self.assertFalse(report.passed)

    def test_ncreif_adapter_handles_real_column_variants_and_desmooths(self) -> None:
        ncreif_mod = _load("pipelines/vendor/ncreif_adapter.py", "ncreif_adapter")
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "npi.csv"
            pd.DataFrame(
                [
                    {"YYYYQ": "20241", "PropType": "Apartment", "TotalReturn": "1.20%", "CapRate": "5.10%"},
                    {"YYYYQ": "20242", "PropType": "Apartment", "TotalReturn": "1.45%", "CapRate": "5.15%"},
                    {"YYYYQ": "20243", "PropType": "Apartment", "TotalReturn": "1.70%", "CapRate": "5.20%"},
                    {"YYYYQ": "20244", "PropType": "Apartment", "TotalReturn": "1.60%", "CapRate": "5.22%"},
                    {"YYYYQ": "20251", "PropType": "Apartment", "TotalReturn": "1.85%", "CapRate": "5.18%"},
                ]
            ).to_csv(csv_path, index=False)
            summary = ncreif_mod.ingest_ncreif_file(csv_path, output_dir=td)
            self.assertEqual(summary["rows_ingested"], 5)
            self.assertEqual(summary["sectors"], ["multifamily"])
            self.assertEqual(len(summary["desmooth_diagnostics"]), 1)

    def test_internal_debt_and_yardi_adapters_normalize_corporate_aliases(self) -> None:
        adapters = _load("pipelines/internal/real_data_adapters.py", "real_data_adapters")
        with tempfile.TemporaryDirectory() as td:
            debt_csv = Path(td) / "chatham_debt.csv"
            pd.DataFrame(
                [
                    {
                        "Chatham_ID": "LN-1",
                        "Prop_ID": "PROP-1",
                        "Fund": "FUND-CORE",
                        "Lender": "LifeCo",
                        "UPB": 85_000_000,
                        "Rate_Type": "Floating",
                        "Spread_bps": 2.65,  # % input auto-converted to 265 bps
                        "Loan_Maturity": "2028-06-30",
                    }
                ]
            ).to_csv(debt_csv, index=False)
            d_valid, d_rep = adapters.ingest_debt_schedule(debt_csv, output_dir=td)
            self.assertTrue(d_rep.passed)
            self.assertEqual(float(d_valid.loc[0, "coupon_or_spread_bps"]), 265.0)
            self.assertTrue(bool(d_valid.loc[0, "is_floating"]))

    def test_excel_onboarding_request_pack_has_all_nine_tabs(self) -> None:
        xl_mod = _load("pipelines/utils/generate_data_request_pack.py", "generate_data_request_pack")
        with tempfile.TemporaryDirectory() as td:
            out_xlsx = xl_mod.build_data_request_pack(Path(td) / "pack.xlsx")
            wb = load_workbook(out_xlsx)
            self.assertEqual(len(wb.sheetnames), 9)
            self.assertEqual(wb.sheetnames[0], "00_Executive_Summary")
            self.assertIn("02_Debt_Schedule", wb.sheetnames)
            self.assertIn("06_SelfStorage_ECRI", wb.sheetnames)


if __name__ == "__main__":
    unittest.main()
