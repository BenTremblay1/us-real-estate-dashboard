"""Builds the live data-driven Interactive HTML PERE Predictive Intelligence Command Center.

Reads the validated Gold output bundle (`data/04_gold/command_center_bundle.json`) emitted
by `pipelines/run_all.py` and hydrates a zero-clutter, self-contained executive HTML web app
at `outputs/web_apps/pere_command_center.html` (zero statistical math duplicated in JS!).

Usage:
    python3 outputs/web_apps/build_command_center.py
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

STANDALONE_THEME_CSS = """  <style>
    :root {
      --background: #0b1120;
      --card: #111827;
      --border: #1f2937;
      --foreground: #f3f4f6;
      --muted-foreground: #9ca3af;
      --primary: #3b82f6;
      --primary-foreground: #ffffff;
      --secondary: #1e293b;
      --secondary-foreground: #e5e7eb;
      --code-foreground: #93c5fd;
      --success: #22c55e;
      --warning: #f59e0b;
      --error: #ef4444;
      --chart-1: #3b82f6;
      --chart-2: #f59e0b;
      --chart-3: #22c55e;
      --chart-4: #ef4444;
    }
    @media (prefers-color-scheme: light) {
      :root {
        --background: #f8fafc;
        --card: #ffffff;
        --border: #e2e8f0;
        --foreground: #0f172a;
        --muted-foreground: #475569;
        --primary: #1d4ed8;
        --primary-foreground: #ffffff;
        --secondary: #f1f5f9;
        --secondary-foreground: #0f172a;
        --code-foreground: #1e40af;
        --success: #15803d;
        --warning: #b45309;
        --error: #b91c1c;
        --chart-1: #1d4ed8;
        --chart-2: #d97706;
        --chart-3: #15803d;
        --chart-4: #b91c1c;
      }
    }
  </style>"""

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PERE Predictive Intelligence Command Center ($150B AUM)</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
__OPTIONAL_THEME_CSS__
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased min-h-screen">
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-5 space-y-5">

    <!-- Executive Header & Exception-First KPI Strip -->
    <header class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-5 space-y-4">
      <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div class="space-y-1">
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--primary)] font-semibold" id="hdrGav">$150.0B AUM</span>
            <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--warning)] font-mono" id="hdrMode">SWAPPABLE SANDBOX</span>
            <span class="text-[var(--muted-foreground)] font-mono" id="hdrRunId"></span>
          </div>
          <h1 class="text-xl sm:text-2xl font-semibold tracking-tight">
            PERE Predictive Intelligence Command Center
          </h1>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)]">
            Hydrated directly from Python Gold signals (<code class="text-[var(--code-foreground)]">data/04_gold/gold_signals.parquet</code>) across Diversified CRE, Self-Storage, and Healthcare / Senior Living funds.
          </p>
        </div>
        <div class="flex flex-wrap gap-2 text-xs shrink-0">
          <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg px-3 py-2 text-center min-w-[84px]">
            <div class="text-[var(--muted-foreground)]">Red Alerts</div>
            <div class="text-base font-bold font-mono text-[var(--error)]" id="cntRed">—</div>
          </div>
          <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg px-3 py-2 text-center min-w-[84px]">
            <div class="text-[var(--muted-foreground)]">Amber Watch</div>
            <div class="text-base font-bold font-mono text-[var(--warning)]" id="cntAmber">—</div>
          </div>
          <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg px-3 py-2 text-center min-w-[84px]">
            <div class="text-[var(--muted-foreground)]">Alpha Opps</div>
            <div class="text-base font-bold font-mono text-[var(--success)]" id="cntOpp">—</div>
          </div>
        </div>
      </div>

      <!-- 4 Boardroom Headline KPIs -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3.5 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">1.1 Expected Refi Equity Cure</div>
          <div class="text-lg font-bold font-mono tabular-nums text-[var(--error)]" id="kpiCure">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiCureSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3.5 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">1.2 Senior Living 2Q Distress VaR</div>
          <div class="text-lg font-bold font-mono tabular-nums text-[var(--warning)]" id="kpiSlVar">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiSlSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3.5 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">3.1 Self-Storage ECRI Value Lift</div>
          <div class="text-lg font-bold font-mono tabular-nums text-[var(--success)]" id="kpiEcri">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiEcriSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3.5 space-y-1">
          <div class="text-xs text-[var(--muted-foreground)]">3.2/3.3 Senior Margin + Bad CapEx</div>
          <div class="text-lg font-bold font-mono tabular-nums text-[var(--primary)]" id="kpiOps">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiOpsSub">—</div>
        </div>
      </div>

      <!-- Navigation Tabs -->
      <nav class="flex gap-2 overflow-x-auto whitespace-nowrap pt-2 border-t border-[var(--border)]">
        <button data-tab="exec" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--primary)] text-[var(--primary-foreground)]">Executive Action Queue</button>
        <button data-tab="p1" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 1: Landmine Radar</button>
        <button data-tab="p2" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 2: Alpha Discovery</button>
        <button data-tab="p3" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 3: Operational Levers</button>
        <button data-tab="p4" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 4: IC Bias &amp; ARGUS Check</button>
      </nav>
    </header>

    <!-- TAB: EXECUTIVE ACTION QUEUE -->
    <section id="tab-exec" class="tab-panel space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold text-[var(--error)]">Top Priority Landmines (Action Required)</h2>
            <span class="text-xs text-[var(--muted-foreground)]">Sorted by $ Impact</span>
          </div>
          <div id="topLandminesList" class="space-y-2.5"></div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold text-[var(--success)]">Top Alpha &amp; Operational Uplift Opportunities</h2>
            <span class="text-xs text-[var(--muted-foreground)]">Sorted by $ Impact</span>
          </div>
          <div id="topAlphaList" class="space-y-2.5"></div>
        </div>
      </div>

      <!-- 12-Model Walk-Forward Validation Audit -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1 border-b border-[var(--border)] pb-2">
          <h2 class="text-sm font-semibold">Model Governance &amp; Walk-Forward Out-of-Time Audit (All 12 Flagships)</h2>
          <span class="text-xs text-[var(--muted-foreground)]">Strict Point-in-Time · Embargo Gaps · Baseline Beats</span>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                <th class="py-2 pr-3 font-medium">Model</th>
                <th class="py-2 px-2 font-medium">Validation Methodology</th>
                <th class="py-2 pl-2 font-medium">Out-of-Time Skill &amp; Economic Lift</th>
              </tr>
            </thead>
            <tbody id="backtestTable" class="divide-y divide-[var(--border)]"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB: PILLAR 1 LANDMINE RADAR -->
    <section id="tab-p1" class="tab-panel hidden space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-6 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">1.1 Debt Maturity Wall &amp; Monte Carlo Equity Cure (2027–2030)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">1,000 correlated SOFR × NOI × Cap Rate paths across $64.5B debt</p>
          </div>
          <div id="debtWallChart" class="w-full overflow-x-auto"></div>
        </div>
        <div class="lg:col-span-6 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-2">
            <div>
              <h2 class="text-sm font-semibold">1.5 Shadow NAV vs. Lagged NCREIF Appraisal Index</h2>
              <p class="text-xs text-[var(--muted-foreground)]">Geltner desmoothing + REIT/CompStak leading nowcast</p>
            </div>
            <select id="shadowSectorSel" class="bg-[var(--background)] border border-[var(--border)] rounded-md px-2.5 py-1 text-xs"></select>
          </div>
          <div id="shadowNavChart" class="w-full overflow-x-auto"></div>
        </div>
      </div>

      <!-- Debt Watchlist + Senior Living Distress -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">1.1 Top Maturing Debt Cliffs (P50 &amp; P90 Cure)</h2>
            <select id="debtFundFilter" class="bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1 text-xs"></select>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Property / Maturity</th>
                  <th class="py-1.5 px-2 text-right">Debt</th>
                  <th class="py-1.5 px-2 text-right">P(Cure)</th>
                  <th class="py-1.5 px-2 text-right">Exp Cure</th>
                  <th class="py-1.5 px-2">Constraint</th>
                  <th class="py-1.5 pl-2 text-center">Tier</th>
                </tr>
              </thead>
              <tbody id="debtTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>

        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">1.2 Senior Living 2Q-Ahead Operator Distress Radar (CMS + Agency Labor)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Flags EBITDAR coverage &lt; 1.15x two quarters ahead of quarterly financials</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Facility / Operator</th>
                  <th class="py-1.5 px-2 text-right">2Q Prob</th>
                  <th class="py-1.5 px-2 text-right">Agency %</th>
                  <th class="py-1.5 px-2 text-right">CMS ★</th>
                  <th class="py-1.5 px-2 text-right">Cov</th>
                  <th class="py-1.5 pl-2 text-center">Tier</th>
                </tr>
              </thead>
              <tbody id="seniorDistressTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Models 1.3 & 1.4 compact strip -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-2">
          <h2 class="text-sm font-semibold border-b border-[var(--border)] pb-2">1.3 Top Tenant Rollover &amp; Dark-Space Exposure (vs. Flat ARGUS)</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead><tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]"><th class="py-1.5 pr-2">Property / Tenant</th><th class="py-1.5 px-2 text-right">P(Vac)</th><th class="py-1.5 px-2 text-right">MTM</th><th class="py-1.5 pl-2 text-right">Exp Drag</th></tr></thead>
              <tbody id="rolloverTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-2">
          <h2 class="text-sm font-semibold border-b border-[var(--border)] pb-2">1.4 Quantile OpEx &amp; Insurance Blowout Outliers (vs. Peer P90)</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead><tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]"><th class="py-1.5 pr-2">Property / Metro</th><th class="py-1.5 px-2 text-right">FEMA</th><th class="py-1.5 px-2 text-right">Ins YoY</th><th class="py-1.5 pl-2 text-right">Peer P90</th></tr></thead>
              <tbody id="opexTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB: PILLAR 2 ALPHA DISCOVERY -->
    <section id="tab-p2" class="tab-panel hidden space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">2.2 Hierarchical Empirical-Bayes Operator Alpha (90% Credible Intervals)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Annualized NOI alpha (bps/yr) strictly net of Submarket Beta — isolates true JV manager skill from market luck</p>
          </div>
          <div id="operatorAlphaChart" class="w-full overflow-x-auto"></div>
        </div>
        <div class="lg:col-span-5 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">2.3 Desmoothed Cross-Sector Rotation Allocator</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Geltner unsmoothed Sharpe vs. naive appraisal Sharpe &amp; tactical weight tilt</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Sector</th>
                  <th class="py-1.5 px-1.5 text-right">Exp 3Y</th>
                  <th class="py-1.5 px-1.5 text-right">True SR</th>
                  <th class="py-1.5 px-1.5 text-right">Naive SR</th>
                  <th class="py-1.5 pl-1.5 text-right">Tilt</th>
                </tr>
              </thead>
              <tbody id="sectorRotTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Model 2.1 Supply Wave Clock -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-2">
          <div>
            <h2 class="text-sm font-semibold">2.1 Submarket Supply-Wave &amp; 4Q Effective Rent Inflection Clock (40 Submarkets)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Walk-forward panel forecast spotting trough-before-reacceleration submarkets ahead of lagged NCREIF benchmarks</p>
          </div>
          <select id="supplyPhaseFilter" class="bg-[var(--background)] border border-[var(--border)] rounded-md px-2.5 py-1 text-xs">
            <option value="all">All Supply Clock Phases</option>
            <option value="Trough Inflection (Buy Ahead)">Trough Inflection (Buy Ahead)</option>
            <option value="Expansion / Outperform">Expansion / Outperform</option>
            <option value="Supply Overhang / Avoid">Supply Overhang / Avoid</option>
          </select>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                <th class="py-1.5 pr-2">Submarket / Sector</th>
                <th class="py-1.5 px-2 text-right">UC %</th>
                <th class="py-1.5 px-2 text-right">Permits YoY</th>
                <th class="py-1.5 px-2 text-right">Jobs YoY</th>
                <th class="py-1.5 px-2 text-right">Trailing Rent</th>
                <th class="py-1.5 px-2 text-right">Fwd 4Q Forecast</th>
                <th class="py-1.5 px-2 text-right">Inflection</th>
                <th class="py-1.5 pl-2">Supply Clock Phase</th>
              </tr>
            </thead>
            <tbody id="supplyTable" class="divide-y divide-[var(--border)]"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB: PILLAR 3 OPERATIONAL LEVERS -->
    <section id="tab-p3" class="tab-panel hidden space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">3.1 Self-Storage Causal ECRI Elasticity by Unit Cohort (vs. Blanket 8%)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Push steeper ECRIs on sticky long-tenure climate units; hold back on elastic short-tenure supply-heavy units</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Unit Band / Climate</th>
                  <th class="py-1.5 px-2 text-right">Avg Tenure</th>
                  <th class="py-1.5 px-2 text-right">Optimal ECRI</th>
                  <th class="py-1.5 px-2 text-right">Move-Out %</th>
                  <th class="py-1.5 pl-2 text-right">NOI Lift</th>
                </tr>
              </thead>
              <tbody id="ecriCohortTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>

        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">3.2 Senior Living Unbilled Care Capture &amp; Agency Labor Margin Lift</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Recoverable annual EBITDAR per facility without waiting for physical occupancy gains</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Facility / Operator</th>
                  <th class="py-1.5 px-2 text-right">Capture</th>
                  <th class="py-1.5 px-2 text-right">Agency</th>
                  <th class="py-1.5 px-2 text-right">EBITDAR Lift</th>
                  <th class="py-1.5 pl-2 text-right">Val Uplift</th>
                </tr>
              </thead>
              <tbody id="slMarginTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="border-b border-[var(--border)] pb-2">
          <h2 class="text-sm font-semibold">3.3 Causal Value-Add CapEx ROI Uplift (Difference-in-Differences vs. Market Tide)</h2>
          <p class="text-xs text-[var(--muted-foreground)]">Exposes renovation programs where naive Yield-on-Cost falsely took credit for rising submarket rents</p>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                <th class="py-1.5 pr-2">Value-Add Asset</th>
                <th class="py-1.5 px-2 text-right">CapEx Spend</th>
                <th class="py-1.5 px-2 text-right">Naive YoC</th>
                <th class="py-1.5 px-2 text-right">True Causal DiD YoC</th>
                <th class="py-1.5 px-2 text-right">Market Beta Illusion</th>
                <th class="py-1.5 pl-2 text-center">Decision</th>
              </tr>
            </thead>
            <tbody id="capexDidTable" class="divide-y divide-[var(--border)]"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- TAB: PILLAR 4 IC BIAS AUDIT & ARGUS CHECK -->
    <section id="tab-p4" class="tab-panel hidden space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">4.1 Institutional IC Underwriting Bias Audit by Deal Team (2019–2024 Vintages)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Separates unforeseeable macro shocks from systematic internal optimism on exit caps, Year-2 rent, OpEx, and CapEx</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Deal Team</th>
                  <th class="py-1.5 px-2 text-right">Deals</th>
                  <th class="py-1.5 px-2 text-right">Exit Cap Miss</th>
                  <th class="py-1.5 px-2 text-right">Int. Rent Bias</th>
                  <th class="py-1.5 px-2 text-right">OpEx Miss</th>
                  <th class="py-1.5 px-2 text-right">CapEx Overrun</th>
                  <th class="py-1.5 pl-2 text-right">IRR Miss</th>
                </tr>
              </thead>
              <tbody id="icTeamTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>

        <!-- Live Interactive Pre-IC ARGUS Reality-Check Simulator -->
        <div class="lg:col-span-5 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <span class="text-xs font-medium uppercase tracking-wider text-[var(--warning)]">Live IC Pre-Screen Tool</span>
            <h2 class="text-sm font-semibold">Pre-IC ARGUS Reality-Check &amp; Calibrated CFaR</h2>
          </div>
          <div class="grid grid-cols-2 gap-2.5 text-xs">
            <label class="space-y-1">
              <span class="text-[var(--muted-foreground)]">Deal Team</span>
              <select id="icSimTeam" class="w-full bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1.5"></select>
            </label>
            <label class="space-y-1">
              <span class="text-[var(--muted-foreground)]">Underwritten Target IRR (%)</span>
              <input id="icSimIrr" type="number" step="0.5" value="14.5" class="w-full bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1.5 font-mono" />
            </label>
            <label class="space-y-1">
              <span class="text-[var(--muted-foreground)]">ARGUS Exit Cap (%)</span>
              <input id="icSimExit" type="number" step="0.1" value="5.40" class="w-full bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1.5 font-mono" />
            </label>
            <label class="space-y-1">
              <span class="text-[var(--muted-foreground)]">ARGUS Yr-2 Rent Growth (%)</span>
              <input id="icSimRent" type="number" step="0.25" value="4.80" class="w-full bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1.5 font-mono" />
            </label>
          </div>
          <div id="icSimOutput" class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3.5 space-y-2 text-xs"></div>
        </div>
      </div>

      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <h2 class="text-sm font-semibold border-b border-[var(--border)] pb-2">Empirical Sector Realized IRR Calibration Bands (P10 / P50 / P90)</h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead>
              <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                <th class="py-1.5 pr-2">Sector</th>
                <th class="py-1.5 px-2 text-right">Deals</th>
                <th class="py-1.5 px-2 text-right">Exit Cap Miss</th>
                <th class="py-1.5 px-2 text-right">OpEx Miss</th>
                <th class="py-1.5 px-2 text-right">P10 IRR</th>
                <th class="py-1.5 px-2 text-right">P50 IRR</th>
                <th class="py-1.5 pl-2 text-right">P90 IRR</th>
              </tr>
            </thead>
            <tbody id="icSectorTable" class="divide-y divide-[var(--border)]"></tbody>
          </table>
        </div>
      </div>
    </section>

  </div>

  <script>
    const DATA = __DATA_BUNDLE_JSON__;

    const fmtM = v => "$" + (v / 1e6).toFixed(1) + "M";
    const fmtB = v => "$" + (v / 1e9).toFixed(2) + "B";
    const fmtPct = (v, d = 1) => (v * 100).toFixed(d) + "%";
    const fmtSignBps = v => (v >= 0 ? "+" : "") + Math.round(v) + " bps";
    const badge = tier => {
      const m = {
        red: ["RED", "text-[var(--error)]"],
        amber: ["AMBER", "text-[var(--warning)]"],
        opportunity: ["ALPHA", "text-[var(--success)]"],
        green: ["GREEN", "text-[var(--success)]"]
      }[tier] || [tier.toUpperCase(), "text-[var(--muted-foreground)]"];
      return `<span class="px-2 py-0.5 rounded bg-[var(--secondary)] ${m[1]} font-semibold">${m[0]}</span>`;
    };

    // Hydrate Header & KPIs
    document.getElementById("hdrGav").textContent = `$${(DATA.meta.total_gav_usd / 1e9).toFixed(1)}B AUM · ${DATA.meta.total_properties} Assets`;
    document.getElementById("hdrMode").textContent = DATA.meta.data_source_mode;
    document.getElementById("hdrRunId").textContent = `${DATA.meta.run_id} · ${DATA.meta.total_gold_signals} Gold Signals`;
    document.getElementById("cntRed").textContent = DATA.meta.red_signal_count;
    document.getElementById("cntAmber").textContent = DATA.meta.amber_signal_count;
    document.getElementById("cntOpp").textContent = DATA.meta.opportunity_signal_count;

    document.getElementById("kpiCure").textContent = fmtB(DATA.kpis.expected_equity_cure_usd);
    document.getElementById("kpiCureSub").textContent = `P90 Tail: ${fmtB(DATA.kpis.p90_equity_cure_usd)} · ${DATA.kpis.red_loans} Red Loans`;
    document.getElementById("kpiSlVar").textContent = fmtM(DATA.kpis.senior_living_var_usd);
    document.getElementById("kpiSlSub").textContent = `${DATA.kpis.senior_living_red_count} Red Facilities (2Q CMS/Agency Lead)`;
    document.getElementById("kpiEcri").textContent = "+" + fmtM(DATA.kpis.storage_ecri_val_lift_usd);
    document.getElementById("kpiEcriSub").textContent = `+${DATA.kpis.storage_ecri_lift_bps.toFixed(0)} bps rev (+${fmtM(DATA.kpis.storage_ecri_noi_lift_usd)}/yr NOI)`;
    document.getElementById("kpiOps").textContent = "+" + fmtM(DATA.kpis.senior_margin_ebitdar_lift_usd) + "/yr";
    document.getElementById("kpiOpsSub").textContent = `Plus ${fmtM(DATA.kpis.low_roi_capex_usd)} low-ROI CapEx flagged to halt`;

    // Tabs
    const tabBtns = document.querySelectorAll(".tab-btn");
    const panels = document.querySelectorAll(".tab-panel");
    tabBtns.forEach(btn => btn.addEventListener("click", () => {
      const t = btn.dataset.tab;
      tabBtns.forEach(b => b.className = b.dataset.tab === t
        ? "tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--primary)] text-[var(--primary-foreground)]"
        : "tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]");
      panels.forEach(p => p.classList.toggle("hidden", p.id !== "tab-" + t));
    }));

    // Executive Action Queue
    const renderActionCards = (rows, containerId, accentClass) => {
      document.getElementById(containerId).innerHTML = rows.slice(0, 7).map(r => `
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-1 text-xs">
          <div class="flex items-center justify-between gap-2">
            <span class="font-semibold text-[var(--foreground)]">${r.entity_name || r.entity_id}</span>
            <span class="font-mono font-semibold ${accentClass}">${r.estimated_dollar_impact ? fmtM(r.estimated_dollar_impact) : "—"}</span>
          </div>
          <div class="text-[var(--muted-foreground)]"><span class="font-mono text-[var(--code-foreground)]">${r.model_id}</span> · ${r.primary_driver}</div>
          <div class="text-[var(--foreground)] pt-0.5"><span class="text-[var(--muted-foreground)]">Action:</span> ${r.recommended_action}</div>
        </div>
      `).join("");
    };
    renderActionCards(DATA.top_landmines, "topLandminesList", "text-[var(--error)]");
    renderActionCards(DATA.top_alpha, "topAlphaList", "text-[var(--success)]");

    document.getElementById("backtestTable").innerHTML = DATA.backtests.map(b => `
      <tr>
        <td class="py-2 pr-3 font-mono font-medium text-[var(--code-foreground)]">${b.model_id}</td>
        <td class="py-2 px-2 text-[var(--muted-foreground)]">${b.validation_method}</td>
        <td class="py-2 pl-2 text-[var(--foreground)]">${b.economic_lift_summary}</td>
      </tr>
    `).join("");

    // Pillar 1: Debt Maturity Wall SVG Bar Chart
    function renderDebtWallChart() {
      const yrs = DATA.debt_wall_by_year;
      const w = 520, h = 210, padL = 48, padR = 16, padT = 18, padB = 34;
      const maxD = Math.max(...yrs.map(d => d.total_debt_usd / 1e9), 5);
      const bw = (w - padL - padR) / yrs.length;
      const yScale = v => padT + ((maxD - v) / maxD) * (h - padT - padB);

      const bars = yrs.map((d, i) => {
        const x = padL + i * bw + 14;
        const barW = Math.max(24, bw - 28);
        const totG = d.total_debt_usd / 1e9;
        const cureG = d.expected_cure_usd / 1e9;
        const yTot = yScale(totG);
        const yCure = yScale(cureG);
        const baseH = h - padB;
        return `
          <rect x="${x}" y="${yTot.toFixed(1)}" width="${barW}" height="${(baseH - yTot).toFixed(1)}" rx="4" fill="var(--chart-1)" opacity="0.35" />
          <rect x="${x}" y="${yCure.toFixed(1)}" width="${barW}" height="${Math.max(2, baseH - yCure).toFixed(1)}" rx="4" fill="var(--chart-4)" />
          <text x="${(x + barW/2).toFixed(1)}" y="${(yTot - 5).toFixed(1)}" text-anchor="middle" font-size="12" fill="var(--foreground)">$${totG.toFixed(1)}B</text>
          <text x="${(x + barW/2).toFixed(1)}" y="${h - 10}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">${d.maturity_year}</text>
        `;
      }).join("");

      document.getElementById("debtWallChart").innerHTML = `
        <div class="flex gap-4 text-xs mb-2">
          <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-2 rounded bg-[var(--chart-1)] opacity-40"></span>Maturing Debt ($B)</span>
          <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-2 rounded bg-[var(--chart-4)]"></span>Expected Equity Cure ($B)</span>
        </div>
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[360px] h-auto">
          <line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}" stroke="var(--border)" />
          ${bars}
        </svg>
      `;
    }
    renderDebtWallChart();

    // Pillar 1: Shadow NAV Chart
    const shadowSecs = DATA.shadow_nav_sectors.map(s => s.sector);
    const shadowSel = document.getElementById("shadowSectorSel");
    shadowSel.innerHTML = shadowSecs.map(s => `<option value="${s}">${s.replaceAll("_", " ").toUpperCase()}</option>`).join("");
    shadowSel.value = shadowSecs.includes("office") ? "office" : shadowSecs[0];

    function renderShadowNav() {
      const sec = shadowSel.value;
      const pts = DATA.shadow_nav_timeseries.filter(r => r.sector === sec);
      const diag = DATA.shadow_nav_sectors.find(s => s.sector === sec);
      const w = 520, h = 210, padL = 44, padR = 16, padT = 18, padB = 34;
      const vals = pts.flatMap(p => [p.cum_reported_idx, p.cum_shadow_idx]);
      const minV = Math.min(...vals) - 3, maxV = Math.max(...vals) + 3;
      const xs = i => padL + (i / Math.max(1, pts.length - 1)) * (w - padL - padR);
      const ys = v => padT + ((maxV - v) / Math.max(1, maxV - minV)) * (h - padT - padB);
      const pRep = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xs(i).toFixed(1)},${ys(p.cum_reported_idx).toFixed(1)}`).join(" ");
      const pShd = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xs(i).toFixed(1)},${ys(p.cum_shadow_idx).toFixed(1)}`).join(" ");
      const ticks = pts.map((p, i) => i % 5 === 0
        ? `<text x="${xs(i).toFixed(1)}" y="${h - 10}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">${p.period_end_date.slice(0, 7)}</text>`
        : "").join("");

      document.getElementById("shadowNavChart").innerHTML = `
        <div class="flex flex-wrap justify-between gap-2 text-xs mb-2">
          <div class="flex gap-3">
            <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-0.5 bg-[var(--chart-1)]"></span>Lagged NCREIF Index</span>
            <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-0.5 bg-[var(--chart-2)]"></span>Desmoothed Shadow NAV</span>
          </div>
          <span class="font-mono text-[var(--muted-foreground)]">&alpha;=${diag.estimated_alpha} · Vol ${diag.volatility_multiplier}x</span>
        </div>
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[360px] h-auto">
          <line x1="${padL}" y1="${ys(100).toFixed(1)}" x2="${w - padR}" y2="${ys(100).toFixed(1)}" stroke="var(--border)" stroke-dasharray="3,3" />
          <text x="${padL - 6}" y="${(ys(100) + 4).toFixed(1)}" text-anchor="end" font-size="12" fill="var(--muted-foreground)">100</text>
          <path d="${pRep}" fill="none" stroke="var(--chart-1)" stroke-width="2.5" />
          <path d="${pShd}" fill="none" stroke="var(--chart-2)" stroke-width="2.5" stroke-dasharray="5,3" />
          ${ticks}
        </svg>
      `;
    }
    shadowSel.addEventListener("change", renderShadowNav);
    renderShadowNav();

    // Debt Table with Fund filter
    const debtFundSel = document.getElementById("debtFundFilter");
    const uniqueFunds = ["all", ...new Set(DATA.debt_top_loans.map(d => d.fund_id))];
    debtFundSel.innerHTML = uniqueFunds.map(f => `<option value="${f}">${f === "all" ? "All Funds" : f}</option>`).join("");
    function renderDebtTable() {
      const ff = debtFundSel.value;
      const rows = DATA.debt_top_loans.filter(d => ff === "all" || d.fund_id === ff).slice(0, 10);
      document.getElementById("debtTable").innerHTML = rows.map(d => `
        <tr>
          <td class="py-2 pr-2"><div class="font-medium">${d.property_name}</div><div class="text-[var(--muted-foreground)]">${d.fund_id} · Mat ${d.maturity_year}</div></td>
          <td class="py-2 px-2 text-right font-mono">${fmtM(d.principal_balance_usd)}</td>
          <td class="py-2 px-2 text-right font-mono">${(d.p_cash_in_refi * 100).toFixed(0)}%</td>
          <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--error)]">${fmtM(d.expected_equity_cure_usd)}</td>
          <td class="py-2 px-2">${d.binding_constraint}</td>
          <td class="py-2 pl-2 text-center">${badge(d.risk_tier)}</td>
        </tr>
      `).join("");
    }
    debtFundSel.addEventListener("change", renderDebtTable);
    renderDebtTable();

    document.getElementById("seniorDistressTable").innerHTML = DATA.senior_distress_facilities.slice(0, 10).map(s => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${s.property_name}</div><div class="text-[var(--muted-foreground)]">${s.operator_name}</div></td>
        <td class="py-2 px-2 text-right font-mono font-semibold">${(s.distress_prob_2q * 100).toFixed(0)}%</td>
        <td class="py-2 px-2 text-right font-mono">${(s.agency_labor_pct * 100).toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono">${s.cms_stars}★</td>
        <td class="py-2 px-2 text-right font-mono">${s.current_coverage.toFixed(2)}x</td>
        <td class="py-2 pl-2 text-center">${badge(s.risk_tier)}</td>
      </tr>
    `).join("");

    document.getElementById("rolloverTable").innerHTML = DATA.rollover_top_leases.slice(0, 8).map(r => `
      <tr>
        <td class="py-1.5 pr-2"><div class="font-medium">${r.property_name}</div><div class="text-[var(--muted-foreground)]">${r.tenant_name}${r.is_subleased_or_dark ? " · DARK" : ""}</div></td>
        <td class="py-1.5 px-2 text-right font-mono">${(r.p_vacate * 100).toFixed(0)}%</td>
        <td class="py-1.5 px-2 text-right font-mono">${(r.mtm_rent_gap_pct * 100).toFixed(0)}%</td>
        <td class="py-1.5 pl-2 text-right font-mono font-semibold text-[var(--error)]">${fmtM(r.expected_rollover_drag_usd)}</td>
      </tr>
    `).join("");

    document.getElementById("opexTable").innerHTML = DATA.opex_top_outliers.slice(0, 8).map(o => `
      <tr>
        <td class="py-1.5 pr-2"><div class="font-medium">${o.property_name}</div><div class="text-[var(--muted-foreground)]">${o.metro_name}</div></td>
        <td class="py-1.5 px-2 text-right font-mono">${o.fema_hazard_score.toFixed(0)}</td>
        <td class="py-1.5 px-2 text-right font-mono font-semibold text-[var(--error)]">${fmtPct(o.ins_yoy_pct)}</td>
        <td class="py-1.5 pl-2 text-right font-mono text-[var(--muted-foreground)]">${fmtPct(o.peer_p90_threshold)}</td>
      </tr>
    `).join("");

    // Pillar 2: Hierarchical Operator Alpha Caterpillar SVG Chart
    function renderOperatorAlphaChart() {
      const ops = DATA.operator_alpha;
      const w = 620, rowH = 26, padL = 200, padR = 64, padT = 16, padB = 26;
      const h = padT + ops.length * rowH + padB;
      const maxAbs = Math.max(...ops.flatMap(o => [Math.abs(o.eb_alpha_p10_bps), Math.abs(o.eb_alpha_p90_bps)]), 250);
      const xScale = v => padL + ((v + maxAbs) / (2 * maxAbs)) * (w - padL - padR);
      const zeroX = xScale(0);

      const items = ops.map((o, i) => {
        const y = padT + i * rowH + rowH / 2;
        const x1 = xScale(o.eb_alpha_p10_bps);
        const x2 = xScale(o.eb_alpha_p90_bps);
        const xm = xScale(o.eb_alpha_ann_bps);
        const col = o.eb_alpha_p10_bps > 0 ? "var(--success)" : (o.eb_alpha_p90_bps < 0 ? "var(--error)" : "var(--muted-foreground)");
        return `
          <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="12" fill="var(--foreground)">${o.operator_name}</text>
          <line x1="${x1.toFixed(1)}" y1="${y}" x2="${x2.toFixed(1)}" y2="${y}" stroke="${col}" stroke-width="2.5" opacity="0.7" />
          <circle cx="${xm.toFixed(1)}" cy="${y}" r="4.5" fill="${col}" />
          <text x="${(w - padR + 8).toFixed(1)}" y="${y + 4}" text-anchor="start" font-size="12" fill="${col}" font-family="monospace">${o.eb_alpha_ann_bps >= 0 ? "+" : ""}${Math.round(o.eb_alpha_ann_bps)}</text>
        `;
      }).join("");

      document.getElementById("operatorAlphaChart").innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[520px] h-auto">
          <line x1="${zeroX.toFixed(1)}" y1="${padT}" x2="${zeroX.toFixed(1)}" y2="${h - padB}" stroke="var(--muted-foreground)" stroke-dasharray="3,3" />
          ${items}
          <text x="${zeroX.toFixed(1)}" y="${h - 6}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">0 bps (Submarket Beta)</text>
        </svg>
      `;
    }
    renderOperatorAlphaChart();

    document.getElementById("sectorRotTable").innerHTML = DATA.sector_rotation.map(s => `
      <tr>
        <td class="py-2 pr-2 font-medium capitalize">${s.sector.replaceAll("_", " ")}</td>
        <td class="py-2 px-1.5 text-right font-mono">${s.expected_3yr_return_pct.toFixed(1)}%</td>
        <td class="py-2 px-1.5 text-right font-mono font-semibold text-[var(--primary)]">${s.desmoothed_sharpe.toFixed(2)}</td>
        <td class="py-2 px-1.5 text-right font-mono text-[var(--muted-foreground)]">${s.naive_smoothed_sharpe.toFixed(2)}</td>
        <td class="py-2 pl-1.5 text-right font-mono font-semibold ${s.recommended_tilt_bps >= 0 ? "text-[var(--success)]" : "text-[var(--error)]"}">${fmtSignBps(s.recommended_tilt_bps)}</td>
      </tr>
    `).join("");

    const supFilter = document.getElementById("supplyPhaseFilter");
    function renderSupplyTable() {
      const pf = supFilter.value;
      const rows = DATA.submarket_supply_clock.filter(r => pf === "all" || r.supply_clock_phase === pf).slice(0, 18);
      document.getElementById("supplyTable").innerHTML = rows.map(r => `
        <tr>
          <td class="py-2 pr-2"><div class="font-medium">${r.submarket_name}</div><div class="text-[var(--muted-foreground)] capitalize">${r.sector.replaceAll("_", " ")}</div></td>
          <td class="py-2 px-2 text-right font-mono">${fmtPct(r.under_construction_pct)}</td>
          <td class="py-2 px-2 text-right font-mono">${fmtPct(r.permits_yoy_pct, 0)}</td>
          <td class="py-2 px-2 text-right font-mono">${fmtPct(r.qcew_job_growth_yoy)}</td>
          <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${fmtPct(r.trailing_eff_rent_yoy)}</td>
          <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--foreground)]">${fmtPct(r.pred_fwd_4q_rent_yoy)}</td>
          <td class="py-2 px-2 text-right font-mono ${r.inflection_delta_bps >= 0 ? "text-[var(--success)]" : "text-[var(--error)]"}">${fmtSignBps(r.inflection_delta_bps)}</td>
          <td class="py-2 pl-2">${badge(r.risk_tier)} <span class="ml-1 text-[var(--muted-foreground)]">${r.supply_clock_phase}</span></td>
        </tr>
      `).join("");
    }
    supFilter.addEventListener("change", renderSupplyTable);
    renderSupplyTable();

    // Pillar 3: Operational Levers
    document.getElementById("ecriCohortTable").innerHTML = DATA.storage_ecri_cohorts.map(c => `
      <tr>
        <td class="py-2 pr-2 font-medium">${c.unit_size_band.replace("_", " ").toUpperCase()} · ${c.is_climate_controlled ? "Climate" : "Non-Climate"}</td>
        <td class="py-2 px-2 text-right font-mono">${Math.round(c.avg_tenure_mo)} mo</td>
        <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--primary)]">${fmtPct(c.avg_opt_ecri_pct)}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${fmtPct(c.opt_moveout_pct)}</td>
        <td class="py-2 pl-2 text-right font-mono font-semibold text-[var(--success)]">+${fmtM(c.total_noi_lift_usd)}</td>
      </tr>
    `).join("");

    document.getElementById("slMarginTable").innerHTML = DATA.senior_margin_facilities.slice(0, 8).map(m => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${m.property_name}</div><div class="text-[var(--muted-foreground)]">${m.operator_name}</div></td>
        <td class="py-2 px-2 text-right font-mono">${fmtPct(m.care_fee_capture_pct, 0)}</td>
        <td class="py-2 px-2 text-right font-mono">${fmtPct(m.agency_labor_pct)}</td>
        <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--success)]">+${fmtM(m.total_ebitdar_lift_usd)}</td>
        <td class="py-2 pl-2 text-right font-mono">+${fmtM(m.capitalized_val_uplift_usd)}</td>
      </tr>
    `).join("");

    document.getElementById("capexDidTable").innerHTML = DATA.value_add_capex_did.map(c => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${c.property_name}</div><div class="text-[var(--muted-foreground)]">${c.metro_name} · ${c.sector}</div></td>
        <td class="py-2 px-2 text-right font-mono">${fmtM(c.reno_capex_usd)}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${c.naive_yoc_pct.toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono font-semibold ${c.causal_did_yoc_pct >= 14 ? "text-[var(--success)]" : (c.causal_did_yoc_pct < 7 ? "text-[var(--error)]" : "text-[var(--warning)]")}">${c.causal_did_yoc_pct.toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${c.market_beta_credit_pct >= 0 ? "+" : ""}${c.market_beta_credit_pct.toFixed(1)} pts</td>
        <td class="py-2 pl-2 text-center">${badge(c.risk_tier)}</td>
      </tr>
    `).join("");

    // Pillar 4: IC Bias Audit & Live Pre-IC ARGUS Reality Check
    document.getElementById("icTeamTable").innerHTML = DATA.ic_bias_teams.map(t => `
      <tr>
        <td class="py-2 pr-2 font-medium">${t.deal_team}</td>
        <td class="py-2 px-2 text-right font-mono">${t.n_deals}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--error)]">+${Math.round(t.avg_exit_cap_miss_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--warning)]">${Math.round(t.avg_rent_internal_bias_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--warning)]">+${Math.round(t.avg_opex_understatement_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono">+${t.avg_capex_overrun_pct.toFixed(1)}%</td>
        <td class="py-2 pl-2 text-right font-mono font-semibold text-[var(--error)]">${Math.round(t.avg_irr_miss_bps)} bps</td>
      </tr>
    `).join("");

    document.getElementById("icSectorTable").innerHTML = DATA.ic_bias_sectors.map(s => `
      <tr>
        <td class="py-2 pr-2 font-medium capitalize">${s.sector.replaceAll("_", " ")}</td>
        <td class="py-2 px-2 text-right font-mono">${s.n_deals}</td>
        <td class="py-2 px-2 text-right font-mono">+${Math.round(s.avg_exit_cap_miss_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono">+${Math.round(s.avg_opex_understatement_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--error)]">${s.p10_irr_pct.toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono font-semibold">${s.p50_irr_pct.toFixed(1)}%</td>
        <td class="py-2 pl-2 text-right font-mono text-[var(--success)]">${s.p90_irr_pct.toFixed(1)}%</td>
      </tr>
    `).join("");

    const icTeamSel = document.getElementById("icSimTeam");
    icTeamSel.innerHTML = DATA.ic_bias_teams.map(t => `<option value="${t.deal_team}">${t.deal_team}</option>`).join("");
    function updateIcRealityCheck() {
      const tm = DATA.ic_bias_teams.find(t => t.deal_team === icTeamSel.value) || DATA.ic_bias_teams[0];
      const uwIrr = parseFloat(document.getElementById("icSimIrr").value) || 14.0;
      const uwExit = parseFloat(document.getElementById("icSimExit").value) || 5.5;
      const uwRent = parseFloat(document.getElementById("icSimRent").value) || 4.0;
      const calP50 = uwIrr + tm.avg_irr_miss_bps / 100.0;
      const sd = (tm.irr_err_std_bps || 240) / 100.0;
      const calP10 = calP50 - 1.28 * sd;
      const calP90 = calP50 + 1.28 * sd;
      const calExit = uwExit + tm.avg_exit_cap_miss_bps / 100.0;
      const calRent = uwRent + tm.avg_rent_internal_bias_bps / 100.0;

      document.getElementById("icSimOutput").innerHTML = `
        <div class="flex justify-between items-center border-b border-[var(--border)] pb-2">
          <span class="font-semibold">Empirical Bias-Calibrated IRR Band</span>
          <span class="font-mono font-bold text-[var(--primary)]">P50: ${calP50.toFixed(1)}%</span>
        </div>
        <div class="grid grid-cols-3 gap-2 text-center font-mono pt-1">
          <div class="p-1.5 rounded bg-[var(--card)] border border-[var(--border)]"><div class="text-[var(--muted-foreground)]">P10 Downside</div><div class="text-[var(--error)] font-semibold">${calP10.toFixed(1)}%</div></div>
          <div class="p-1.5 rounded bg-[var(--card)] border border-[var(--border)]"><div class="text-[var(--muted-foreground)]">P50 Calibrated</div><div class="text-[var(--foreground)] font-semibold">${calP50.toFixed(1)}%</div></div>
          <div class="p-1.5 rounded bg-[var(--card)] border border-[var(--border)]"><div class="text-[var(--muted-foreground)]">P90 Upside</div><div class="text-[var(--success)] font-semibold">${calP90.toFixed(1)}%</div></div>
        </div>
        <div class="text-[var(--muted-foreground)] pt-1">
          Historical team adjustment implies realistic Exit Cap <strong class="text-[var(--foreground)]">${calExit.toFixed(2)}%</strong> (+${Math.round(tm.avg_exit_cap_miss_bps)} bps) and Yr-2 Rent Growth <strong class="text-[var(--foreground)]">${calRent.toFixed(2)}%</strong>.
        </div>
      `;
    }
    ["icSimTeam", "icSimIrr", "icSimExit", "icSimRent"].forEach(id => {
      document.getElementById(id).addEventListener("input", updateIcRealityCheck);
      document.getElementById(id).addEventListener("change", updateIcRealityCheck);
    });
    updateIcRealityCheck();
  </script>
</body>
</html>
"""


def render_command_center_html(
    bundle_path: Path | str | None = None,
    include_standalone_theme: bool = True,
) -> str:
    """Render hydrated HTML string directly from Gold command_center_bundle.json."""
    src = Path(bundle_path) if bundle_path else (REPO_ROOT / "data" / "04_gold" / "command_center_bundle.json")
    bundle_text = src.read_text(encoding="utf-8")
    # Safely escape closing script tags inside JSON
    safe_json = bundle_text.replace("</script>", "<\\/script>")
    theme_block = STANDALONE_THEME_CSS if include_standalone_theme else ""
    return (
        HTML_TEMPLATE.replace("__OPTIONAL_THEME_CSS__", theme_block)
        .replace("__DATA_BUNDLE_JSON__", safe_json)
    )


def main() -> Path:
    html = render_command_center_html(include_standalone_theme=True)
    out = REPO_ROOT / "outputs" / "web_apps" / "pere_command_center.html"
    out.write_text(html, encoding="utf-8")
    print(f"[WEB APP] Built live-hydrated PERE Command Center -> {out} ({len(html):,} bytes)")
    return out


if __name__ == "__main__":
    main()
