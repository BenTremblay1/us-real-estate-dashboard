"""Automated Quarterly Investment Committee (IC) & CIO Decision Brief Generator.

Consumes `data/04_gold/command_center_bundle.json` and emits an audit-trailed,
version-locked executive board brief at `outputs/ic_memos/Quarterly_IC_Decision_Brief.md`
covering Top Landmines, CMBS Distressed Buy Targets, Alt Fund Operational Levers,
NCREIF Brinson Attribution, and IC Underwriting Bias Directives.

Usage:
    python3 outputs/ic_memos/generate_ic_pack.py
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _fmt_m(v: float) -> str:
    return f"${v / 1e6:,.1f}M"


def _fmt_b(v: float) -> str:
    return f"${v / 1e9:,.2f}B"


def generate_ic_brief(
    bundle_path: Path | str | None = None,
    output_path: Path | str | None = None,
) -> Path:
    """Render version-locked Quarterly IC Decision Brief Markdown from Gold outputs."""
    src = Path(bundle_path) if bundle_path else (REPO_ROOT / "data" / "04_gold" / "command_center_bundle.json")
    out = Path(output_path) if output_path else (REPO_ROOT / "outputs" / "ic_memos" / "Quarterly_IC_Decision_Brief.md")
    out.parent.mkdir(parents=True, exist_ok=True)

    b = json.loads(src.read_text(encoding="utf-8"))
    meta = b["meta"]
    kpis = b["kpis"]
    qd = b["quant_diagnostics"]

    lines: list[str] = [
        "# Quarterly CIO & Investment Committee Predictive Decision Brief",
        "",
        f"> **Model Run ID:** `{meta['run_id']}` | **Data Mode:** `{meta['data_source_mode']}`  ",
        f"> **Portfolio Coverage:** **{_fmt_b(meta['total_gav_usd'])} GAV** ({meta['total_properties']} Institutional Assets) | **{_fmt_b(meta['total_debt_usd'])} Debt** | **{meta['total_gold_signals']} Audited Gold Signals**",
        "",
        "---",
        "",
        "## 1. Executive Headline — Dollars at Stake This Quarter",
        "",
        "| Decision Pillar | Headline Model Output | Concrete IC / Asset Management Mandate |",
        "| :--- | :--- | :--- |",
        f"| **1.1 Debt Refinancing Cliff** | **{_fmt_b(kpis['expected_equity_cure_usd'])}** Expected Cure (P90 Tail: **{_fmt_b(kpis['p90_equity_cure_usd'])}**, {kpis['red_loans']} Red loans) | Initiate early lender workouts/extensions 12–18M ahead & hedge expiring SOFR caps |",
        f"| **1.2 Senior Living 2Q Distress** | **{_fmt_m(kpis['senior_living_var_usd'])}** Value-at-Risk ({kpis['senior_living_red_count']} Red facilities; Cox C-index `{qd['senior_living_cox']['c_index']}`) | Intervene immediately with agency-heavy operators 2Q before EBITDAR spirals |",
        f"| **1.6 External CMBS Rescue Sourcing** | **{kpis['cmbs_rescue_count']} Targets** totaling **{_fmt_b(kpis['cmbs_rescue_volume_usd'])}** debt (~{_fmt_m(kpis['cmbs_rescue_discount_usd'])} est. basis discount) | Outreach to special servicers for rescue pref equity / discounted note purchases |",
        f"| **2.4 NCREIF Brinson Attribution** | Firm Active Excess: **{kpis['ncreif_active_excess_bps']:+.0f} bps** vs. NCREIF ODCE | Scale credible high-alpha JV operators (MixedLM Operator ICC = **{kpis['mixedlm_operator_icc_pct']:.1f}%**) |",
        f"| **3.1 Self-Storage ECRI Engine** | **+{kpis['storage_ecri_lift_bps']:.0f} bps** rev (**+{_fmt_m(kpis['storage_ecri_noi_lift_usd'])}/yr NOI**, **+{_fmt_m(kpis['storage_ecri_val_lift_usd'])}** val) | Launch balanced 25%-holdout A/B pilot (2Q CUPED MDE = **{qd['ecri_ab_summary']['mde_2q_cuped_bps']:.0f} bps**) |",
        f"| **3.2 / 3.3 Margin & CapEx ROI** | **+{_fmt_m(kpis['senior_margin_ebitdar_lift_usd'])}/yr** recoverable Senior EBITDAR; **{_fmt_m(kpis['low_roi_capex_usd'])}** low-ROI CapEx flagged | Run EHR care-capture audit & freeze sub-7% causal DiD Value-Add renovation scopes |",
        "",
        "---",
        "",
        "## 2. Top 5 Priority Landmines Requiring Immediate Action",
        "",
        "| Priority Entity | Model | Dollar Impact | Primary Quant / SHAP Driver | Recommended Action |",
        "| :--- | :--- | :---: | :--- | :--- |",
    ]
    for r in b["top_landmines"][:5]:
        lines.append(
            f"| **{r['entity_name']}** | `{r['model_id']}` | {_fmt_m(r['estimated_dollar_impact'] or 0)} | {r['primary_driver']} | {r['recommended_action']} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Top 5 Off-Market External CMBS Rescue Acquisition Targets (Good Real Estate + Broken Capital Stack)",
            "",
            "| Target Asset | Metro / Sector | Maturity | Loan Balance | Refi Gap | Submarket Fwd 4Q Rent | Conviction |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    rescue = [r for r in b["cmbs_sourcing_targets"] if r["sourcing_quadrant"] == "High-Conviction Rescue / Buy"][:5]
    for r in rescue:
        lines.append(
            f"| **{r['property_name']}** | {r['metro_name']} · {r['sector']} | {r['maturity_year']} | {_fmt_m(r['loan_balance_usd'])} | {r['refi_gap_pct']*100:.0f}% ({_fmt_m(r['refi_gap_usd'])}) | {r['pred_fwd_4q_rent_yoy']*100:+.1f}% | **{r['conviction_score']:.0f}/100** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. NCREIF ODCE Brinson-Fachler Fund Attribution (Trailing 4Q)",
            "",
            "| Fund Vehicle | GAV | Portfolio 4Q | NCREIF 4Q | Active Excess | Sector Allocation | Asset Selection | Shadow-NAV Lead |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for f in b["ncreif_fund_attribution"]:
        lines.append(
            f"| **{f['fund_id']}** | {_fmt_b(f['gav_usd'])} | {f['portfolio_ret_4q_pct']:.2f}% | {f['ncreif_benchmark_4q_pct']:.2f}% | **{f['active_excess_bps']:+.0f} bps** | {f['allocation_effect_bps']:+.0f} bps | {f['selection_effect_bps']:+.0f} bps | {f['shadow_clearing_lead_bps']:+.0f} bps |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. IC Underwriting Calibration Directives (Deal-Team Bias Audit)",
            "",
            "| Deal Team | Deals Audited | Avg Exit Cap Miss | Internal Yr-2 Rent Optimism | OpEx Understatement | CapEx Overrun | Avg IRR Miss |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for t in b["ic_bias_teams"]:
        lines.append(
            f"| **{t['deal_team']}** | {t['n_deals']} | +{t['avg_exit_cap_miss_bps']:.0f} bps | {t['avg_rent_internal_bias_bps']:+.0f} bps | +{t['avg_opex_understatement_bps']:.0f} bps | +{t['avg_capex_overrun_pct']:.1f}% | **{t['avg_irr_miss_bps']:+.0f} bps** |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Model Governance & Walk-Forward Out-of-Time Audit Sign-Off",
            "",
            "| Model ID | Validation Method | Out-of-Time Skill & Economic Lift |",
            "| :--- | :--- | :--- |",
        ]
    )
    for bt in b["backtests"]:
        lines.append(f"| `{bt['model_id']}` | {bt['validation_method']} | {bt['economic_lift_summary']} |")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[IC MEMO] Generated audit-trailed Quarterly IC Decision Brief -> {out}")
    return out


if __name__ == "__main__":
    generate_ic_brief()
