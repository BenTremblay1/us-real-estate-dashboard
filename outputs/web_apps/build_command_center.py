"""Builds the live data-driven Interactive HTML PERE Predictive Intelligence Command Center (v2).

Reads the validated Gold output bundle (`data/04_gold/command_center_bundle.json`) emitted
by `pipelines/run_all.py` (all 14 flagship models, SHAP attributions, Cox PH survival,
MixedLM operator ICC, Dual Temporal+Spatial CV, External CMBS Distressed Sourcing,
NCREIF Brinson-Fachler Attribution, ECRI A/B Pilot Design, and 16-MSA geospatial summary)
and hydrates `outputs/web_apps/pere_command_center.html` (zero ML math duplicated in JS!).

Usage:
    python3 outputs/web_apps/build_command_center.py
"""

from __future__ import annotations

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
  <title>PERE Predictive Intelligence Command Center v2 ($150B AUM)</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
__OPTIONAL_THEME_CSS__
</head>
<body class="bg-[var(--background)] text-[var(--foreground)] antialiased min-h-screen">
  <div class="max-w-7xl mx-auto px-4 sm:px-6 py-5 space-y-5">

    <!-- Executive Header & Global Mandate Filter -->
    <header class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-5 space-y-4">
      <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div class="space-y-1">
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--primary)] font-semibold" id="hdrGav">$150.0B AUM</span>
            <span class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--warning)] font-mono" id="hdrMode">SWAPPABLE SANDBOX</span>
            <span class="text-[var(--muted-foreground)] font-mono" id="hdrRunId"></span>
          </div>
          <h1 class="text-xl sm:text-2xl font-semibold tracking-tight">
            PERE Predictive Intelligence Command Center <span class="text-xs font-mono text-[var(--primary)] align-middle">v2.0</span>
          </h1>
          <p class="text-xs sm:text-sm text-[var(--muted-foreground)]">
            14 institutional engines hydrated from <code class="text-[var(--code-foreground)]">data/04_gold/gold_signals.parquet</code> — LightGBM + SHAP, Cox PH Survival, MixedLM Variance Decomposition, External CMBS Sourcing &amp; NCREIF Brinson Attribution.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2 text-xs shrink-0">
          <label class="flex items-center gap-1.5 bg-[var(--background)] border border-[var(--border)] rounded-lg px-2.5 py-1.5">
            <span class="text-[var(--muted-foreground)]">Mandate:</span>
            <select id="globalMandateFilter" class="bg-transparent font-medium text-[var(--foreground)] focus:outline-none">
              <option value="all">All $150B Funds</option>
              <option value="diversified">Diversified CRE Funds</option>
              <option value="storage">Alt: Self-Storage</option>
              <option value="healthcare">Alt: Healthcare / Senior Living</option>
            </select>
          </label>
          <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg px-2.5 py-1.5 text-center">
            <span class="text-[var(--muted-foreground)]">Red</span>
            <span class="ml-1 font-bold font-mono text-[var(--error)]" id="cntRed">—</span>
          </div>
          <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg px-2.5 py-1.5 text-center">
            <span class="text-[var(--muted-foreground)]">Alpha</span>
            <span class="ml-1 font-bold font-mono text-[var(--success)]" id="cntOpp">—</span>
          </div>
        </div>
      </div>

      <!-- 5 Headline Institutional KPIs -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 pt-1">
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-0.5">
          <div class="text-xs text-[var(--muted-foreground)]">1.1 Refi Equity Cure</div>
          <div class="text-base font-bold font-mono tabular-nums text-[var(--error)]" id="kpiCure">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiCureSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-0.5">
          <div class="text-xs text-[var(--muted-foreground)]">1.2 Senior Distress VaR</div>
          <div class="text-base font-bold font-mono tabular-nums text-[var(--warning)]" id="kpiSlVar">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiSlSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-0.5">
          <div class="text-xs text-[var(--muted-foreground)]">1.6 CMBS Rescue Buy List</div>
          <div class="text-base font-bold font-mono tabular-nums text-[var(--primary)]" id="kpiCmbs">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiCmbsSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-0.5">
          <div class="text-xs text-[var(--muted-foreground)]">3.1 Storage ECRI Value Lift</div>
          <div class="text-base font-bold font-mono tabular-nums text-[var(--success)]" id="kpiEcri">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiEcriSub">—</div>
        </div>
        <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-0.5">
          <div class="text-xs text-[var(--muted-foreground)]">2.4 NCREIF Active Excess</div>
          <div class="text-base font-bold font-mono tabular-nums text-[var(--foreground)]" id="kpiNcreif">—</div>
          <div class="text-xs text-[var(--muted-foreground)]" id="kpiNcreifSub">—</div>
        </div>
      </div>

      <!-- Navigation Tabs -->
      <nav class="flex gap-2 overflow-x-auto whitespace-nowrap pt-2 border-t border-[var(--border)]">
        <button data-tab="exec" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--primary)] text-[var(--primary-foreground)]">Executive Queue &amp; US Map</button>
        <button data-tab="p1" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 1: Landmines &amp; SHAP</button>
        <button data-tab="p2" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 2: Alpha, CMBS &amp; NCREIF</button>
        <button data-tab="p3" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 3: Ops &amp; ECRI A/B Pilot</button>
        <button data-tab="p4" class="tab-btn px-3.5 py-2 rounded-lg text-xs font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Pillar 4: IC Bias &amp; ARGUS Check</button>
      </nav>
    </header>

    <!-- TAB 1: EXECUTIVE ACTION QUEUE & US GEOSPATIAL MAP -->
    <section id="tab-exec" class="tab-panel space-y-4">
      <!-- Interactive US Portfolio & Signal Geospatial Map -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-[var(--border)] pb-2">
          <div>
            <h2 class="text-sm font-semibold">U.S. Portfolio Intelligence &amp; Alpha/Risk Atlas (16 Institutional MSAs)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Click any MSA bubble to inspect AUM, Refi Cure Risk, Forward 4Q Rent Forecast, Senior Living VaR &amp; CMBS Rescue Sourcing</p>
          </div>
          <div class="flex flex-wrap gap-1.5 text-xs">
            <button data-map-layer="debt" class="map-layer-btn px-2.5 py-1 rounded-md font-medium bg-[var(--primary)] text-[var(--primary-foreground)]">Debt Refi Risk</button>
            <button data-map-layer="rent" class="map-layer-btn px-2.5 py-1 rounded-md font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Fwd 4Q Rent Alpha</button>
            <button data-map-layer="cmbs" class="map-layer-btn px-2.5 py-1 rounded-md font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">CMBS Rescue Targets</button>
            <button data-map-layer="senior" class="map-layer-btn px-2.5 py-1 rounded-md font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]">Senior Living VaR</button>
          </div>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
          <div id="usGeoMap" class="lg:col-span-8 w-full overflow-x-auto"></div>
          <div id="msaDetailCard" class="lg:col-span-4 bg-[var(--background)] border border-[var(--border)] rounded-lg p-4 space-y-2.5 text-xs"></div>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold text-[var(--error)]">Top Priority Landmines (Action Required)</h2>
            <span class="text-xs text-[var(--muted-foreground)]">Mandate-Filtered</span>
          </div>
          <div id="topLandminesList" class="space-y-2.5"></div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold text-[var(--success)]">Top Alpha, Rescue &amp; Operational Uplift</h2>
            <span class="text-xs text-[var(--muted-foreground)]">Mandate-Filtered</span>
          </div>
          <div id="topAlphaList" class="space-y-2.5"></div>
        </div>
      </div>

      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1 border-b border-[var(--border)] pb-2">
          <h2 class="text-sm font-semibold">Model Governance &amp; Out-of-Time Walk-Forward / Spatial Audit (All 14 Flagships)</h2>
          <span class="text-xs text-[var(--muted-foreground)]">Zero Look-Ahead · Embargo Gaps · SHAP / Cox PH / MixedLM Verified</span>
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

    <!-- TAB 2: PILLAR 1 LANDMINE RADAR & SHAP -->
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

      <!-- SHAP Explainability + Senior Living Cox PH -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-5 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <div>
              <h2 class="text-sm font-semibold">1.2 Senior Living SHAP Feature Attribution</h2>
              <p class="text-xs text-[var(--muted-foreground)]">LightGBM TreeExplainer mean |SHAP| + Cox PH C-index</p>
            </div>
            <span id="coxBadge" class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--primary)] text-xs font-mono">Cox C-idx</span>
          </div>
          <div id="slShapChart" class="space-y-2"></div>
        </div>
        <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">1.2 Senior Living 2Q-Ahead Operator Distress Radar (with Per-Facility SHAP)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Flags EBITDAR coverage &lt; 1.15x two quarters before GAAP financials deteriorate</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Facility / Operator</th>
                  <th class="py-1.5 px-2 text-right">2Q Prob</th>
                  <th class="py-1.5 px-2 text-right">Agency</th>
                  <th class="py-1.5 px-2 text-right">CMS ★</th>
                  <th class="py-1.5 px-2">Top SHAP Driver</th>
                  <th class="py-1.5 pl-2 text-center">Tier</th>
                </tr>
              </thead>
              <tbody id="seniorDistressTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-6 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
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
                  <th class="py-1.5 pl-2 text-center">Tier</th>
                </tr>
              </thead>
              <tbody id="debtTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
        <div class="lg:col-span-6 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-2">
          <h2 class="text-sm font-semibold border-b border-[var(--border)] pb-2">1.3 Cox PH Rollover Drag &amp; 1.4 Conformalized OpEx Blowouts</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead><tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]"><th class="py-1.5 pr-2">Rollover / OpEx Alert Asset</th><th class="py-1.5 px-2">Type</th><th class="py-1.5 px-2 text-right">Metric</th><th class="py-1.5 pl-2 text-right">Exposure / Cut</th></tr></thead>
              <tbody id="rollOpexTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 3: PILLAR 2 ALPHA DISCOVERY, EXTERNAL CMBS RESCUE & NCREIF BRINSON -->
    <section id="tab-p2" class="tab-panel hidden space-y-4">
      <!-- External CMBS Distressed Sourcing Quadrant -->
      <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] pb-2">
          <div>
            <span class="text-xs font-medium uppercase tracking-wider text-[var(--success)]">Model 1.6 · Off-Market Deal Sourcing</span>
            <h2 class="text-sm font-semibold">External CMBS Distressed Sourcing Quadrant (Good Real Estate × Broken Capital Stack)</h2>
          </div>
          <select id="cmbsQuadFilter" class="bg-[var(--background)] border border-[var(--border)] rounded-md px-2.5 py-1 text-xs">
            <option value="all">All External CMBS Loans</option>
            <option value="High-Conviction Rescue / Buy">High-Conviction Rescue / Buy</option>
            <option value="Value Trap (Avoid)">Value Trap (Avoid)</option>
          </select>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          <div id="cmbsScatterChart" class="lg:col-span-5 w-full overflow-x-auto"></div>
          <div class="lg:col-span-7 overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">External Target / Metro</th>
                  <th class="py-1.5 px-2 text-right">Debt</th>
                  <th class="py-1.5 px-2 text-right">Refi Gap</th>
                  <th class="py-1.5 px-2 text-right">Fwd Rent</th>
                  <th class="py-1.5 px-2 text-right">Score</th>
                  <th class="py-1.5 pl-2">Quadrant</th>
                </tr>
              </thead>
              <tbody id="cmbsTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Hierarchical MixedLM Operator Alpha + NCREIF Brinson Attribution -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <div>
              <h2 class="text-sm font-semibold">2.2 Hierarchical MixedLM + Empirical-Bayes Operator Alpha (90% CI)</h2>
              <p class="text-xs text-[var(--muted-foreground)]">Annualized NOI alpha (bps/yr) net of Submarket Beta — separates manager skill from market luck</p>
            </div>
            <span id="iccBadge" class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--primary)] text-xs font-mono">ICC</span>
          </div>
          <div id="operatorAlphaChart" class="w-full overflow-x-auto"></div>
        </div>
        <div class="lg:col-span-5 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">2.4 NCREIF ODCE Brinson-Fachler Fund Attribution</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Trailing 4Q Active Excess = Sector Alloc + Asset Selection + Shadow Lead</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Fund</th>
                  <th class="py-1.5 px-1.5 text-right">Excess</th>
                  <th class="py-1.5 px-1.5 text-right">Alloc</th>
                  <th class="py-1.5 px-1.5 text-right">Select</th>
                  <th class="py-1.5 pl-1.5 text-right">Shadow</th>
                </tr>
              </thead>
              <tbody id="brinsonTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Model 2.1 Supply Wave SHAP + Table & Model 2.3 Sector Rotation -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-5 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">2.1 Submarket Rent Inflection SHAP Drivers</h2>
            <p class="text-xs text-[var(--muted-foreground)]" id="spatialRmseSub">LightGBM mean |SHAP| impact (bps on 4Q forward effective rent)</p>
          </div>
          <div id="supplyShapChart" class="space-y-2"></div>
        </div>
        <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">2.3 Desmoothed Cross-Sector Rotation Allocator</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Geltner unsmoothed Sharpe vs. naive appraisal Sharpe &amp; tactical weight tilt</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Sector</th>
                  <th class="py-1.5 px-2 text-right">Exp 3Y Ret</th>
                  <th class="py-1.5 px-2 text-right">True Sharpe</th>
                  <th class="py-1.5 px-2 text-right">Naive Sharpe</th>
                  <th class="py-1.5 pl-2 text-right">Recommended Tilt</th>
                </tr>
              </thead>
              <tbody id="sectorRotTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 4: PILLAR 3 OPERATIONAL LEVERS & ECRI A/B PILOT -->
    <section id="tab-p3" class="tab-panel hidden space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">3.1 Self-Storage Causal ECRI Elasticity by Cohort (vs. Blanket 8%)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Push steeper ECRIs on sticky long-tenure climate units; protect elastic short-tenure supply-heavy units</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Unit Band / Climate</th>
                  <th class="py-1.5 px-2 text-right">Tenure</th>
                  <th class="py-1.5 px-2 text-right">Opt ECRI</th>
                  <th class="py-1.5 px-2 text-right">Move-Out</th>
                  <th class="py-1.5 pl-2 text-right">NOI Lift</th>
                </tr>
              </thead>
              <tbody id="ecriCohortTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>

        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
            <div>
              <h2 class="text-sm font-semibold">3.1B Stratified ECRI A/B Holdout Pilot Charter (CUPED Power)</h2>
              <p class="text-xs text-[var(--muted-foreground)]">Proves incremental NOI at 95% confidence before full-fund rollout</p>
            </div>
            <span id="abSummaryBadge" class="px-2 py-0.5 rounded bg-[var(--secondary)] text-[var(--success)] text-xs font-mono">BALANCED</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Pilot Horizon</th>
                  <th class="py-1.5 px-2 text-right">Treat / Ctrl</th>
                  <th class="py-1.5 px-2 text-right">Raw MDE</th>
                  <th class="py-1.5 px-2 text-right">CUPED MDE</th>
                  <th class="py-1.5 pl-2 text-center">Detects +457bps?</th>
                </tr>
              </thead>
              <tbody id="abPowerTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
          <div class="text-xs text-[var(--muted-foreground)] pt-1" id="abBalanceNote"></div>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <h2 class="text-sm font-semibold border-b border-[var(--border)] pb-2">3.2 Senior Living Care-Fee Capture &amp; Agency Labor Margin Recovery</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead><tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]"><th class="py-1.5 pr-2">Facility / Operator</th><th class="py-1.5 px-2 text-right">Capture</th><th class="py-1.5 px-2 text-right">Agency</th><th class="py-1.5 pl-2 text-right">EBITDAR Lift</th></tr></thead>
              <tbody id="slMarginTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
        <div class="bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <h2 class="text-sm font-semibold border-b border-[var(--border)] pb-2">3.3 Causal Value-Add CapEx ROI (Diff-in-Diff vs. Market Beta Illusion)</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead><tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]"><th class="py-1.5 pr-2">Value-Add Asset</th><th class="py-1.5 px-2 text-right">Naive YoC</th><th class="py-1.5 px-2 text-right">Causal DiD</th><th class="py-1.5 pl-2 text-center">Decision</th></tr></thead>
              <tbody id="capexDidTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 5: PILLAR 4 IC BIAS AUDIT & ARGUS CHECK -->
    <section id="tab-p4" class="tab-panel hidden space-y-4">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-7 bg-[var(--card)] border border-[var(--border)] rounded-xl p-4 space-y-3">
          <div class="border-b border-[var(--border)] pb-2">
            <h2 class="text-sm font-semibold">4.1 Institutional IC Underwriting Bias Audit by Deal Team (2019–2024)</h2>
            <p class="text-xs text-[var(--muted-foreground)]">Separates macro shocks from systematic internal optimism on exit caps, Year-2 rent, OpEx, and CapEx</p>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-xs">
              <thead>
                <tr class="border-b border-[var(--border)] text-[var(--muted-foreground)]">
                  <th class="py-1.5 pr-2">Deal Team</th>
                  <th class="py-1.5 px-2 text-right">Deals</th>
                  <th class="py-1.5 px-2 text-right">Exit Cap</th>
                  <th class="py-1.5 px-2 text-right">Int. Rent</th>
                  <th class="py-1.5 px-2 text-right">OpEx Miss</th>
                  <th class="py-1.5 pl-2 text-right">IRR Miss</th>
                </tr>
              </thead>
              <tbody id="icTeamTable" class="divide-y divide-[var(--border)]"></tbody>
            </table>
          </div>
        </div>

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
              <span class="text-[var(--muted-foreground)]">Underwritten IRR (%)</span>
              <input id="icSimIrr" type="number" step="0.5" value="14.5" class="w-full bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1.5 font-mono" />
            </label>
            <label class="space-y-1">
              <span class="text-[var(--muted-foreground)]">ARGUS Exit Cap (%)</span>
              <input id="icSimExit" type="number" step="0.1" value="5.40" class="w-full bg-[var(--background)] border border-[var(--border)] rounded-md px-2 py-1.5 font-mono" />
            </label>
            <label class="space-y-1">
              <span class="text-[var(--muted-foreground)]">ARGUS Yr-2 Rent (%)</span>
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

    const fmtM = v => "$" + ((v || 0) / 1e6).toFixed(1) + "M";
    const fmtB = v => "$" + ((v || 0) / 1e9).toFixed(2) + "B";
    const fmtPct = (v, d = 1) => ((v || 0) * 100).toFixed(d) + "%";
    const fmtSignBps = v => ((v || 0) >= 0 ? "+" : "") + Math.round(v || 0) + " bps";
    const badge = tier => {
      const m = {
        red: ["RED", "text-[var(--error)]"],
        amber: ["AMBER", "text-[var(--warning)]"],
        opportunity: ["ALPHA", "text-[var(--success)]"],
        green: ["GREEN", "text-[var(--success)]"]
      }[tier] || [String(tier).toUpperCase(), "text-[var(--muted-foreground)]"];
      return `<span class="px-2 py-0.5 rounded bg-[var(--secondary)] ${m[1]} font-semibold">${m[0]}</span>`;
    };

    // Hydrate Header & KPIs
    document.getElementById("hdrGav").textContent = `$${(DATA.meta.total_gav_usd / 1e9).toFixed(1)}B AUM · ${DATA.meta.total_properties} Assets`;
    document.getElementById("hdrMode").textContent = DATA.meta.data_source_mode;
    document.getElementById("hdrRunId").textContent = `${DATA.meta.run_id} · ${DATA.meta.total_gold_signals} Gold Signals`;
    document.getElementById("cntRed").textContent = DATA.meta.red_signal_count;
    document.getElementById("cntOpp").textContent = DATA.meta.opportunity_signal_count;

    document.getElementById("kpiCure").textContent = fmtB(DATA.kpis.expected_equity_cure_usd);
    document.getElementById("kpiCureSub").textContent = `P90: ${fmtB(DATA.kpis.p90_equity_cure_usd)} · ${DATA.kpis.red_loans} Red Loans`;
    document.getElementById("kpiSlVar").textContent = fmtM(DATA.kpis.senior_living_var_usd);
    document.getElementById("kpiSlSub").textContent = `${DATA.kpis.senior_living_red_count} Red Facilities (SHAP + Cox)`;
    document.getElementById("kpiCmbs").textContent = fmtB(DATA.kpis.cmbs_rescue_volume_usd);
    document.getElementById("kpiCmbsSub").textContent = `${DATA.kpis.cmbs_rescue_count} Rescue Targets (~${fmtM(DATA.kpis.cmbs_rescue_discount_usd)} disc.)`;
    document.getElementById("kpiEcri").textContent = "+" + fmtM(DATA.kpis.storage_ecri_val_lift_usd);
    document.getElementById("kpiEcriSub").textContent = `+${DATA.kpis.storage_ecri_lift_bps.toFixed(0)} bps (+${fmtM(DATA.kpis.storage_ecri_noi_lift_usd)}/yr NOI)`;
    document.getElementById("kpiNcreif").textContent = fmtSignBps(DATA.kpis.ncreif_active_excess_bps);
    document.getElementById("kpiNcreifSub").textContent = `MixedLM Op ICC: ${DATA.kpis.mixedlm_operator_icc_pct.toFixed(1)}%`;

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

    // Mandate Filter Logic
    const mandateSel = document.getElementById("globalMandateFilter");
    function matchesMandate(rec) {
      const m = mandateSel.value;
      if (m === "all") return true;
      const fid = String(rec.fund_id || "");
      const sec = String(rec.sector || "");
      if (m === "storage") return fid.includes("STORAGE") || sec === "self_storage";
      if (m === "healthcare") return fid.includes("HEALTHCARE") || sec.includes("senior") || sec.includes("nursing") || sec.includes("medical");
      return !fid.includes("STORAGE") && !fid.includes("HEALTHCARE") && sec !== "self_storage" && !sec.includes("senior") && !sec.includes("nursing");
    }

    function renderExecQueues() {
      const lm = DATA.top_landmines.filter(matchesMandate).slice(0, 6);
      const al = DATA.top_alpha.filter(matchesMandate).slice(0, 6);
      const paint = (rows, id, col) => {
        document.getElementById(id).innerHTML = rows.length ? rows.map(r => `
          <div class="bg-[var(--background)] border border-[var(--border)] rounded-lg p-3 space-y-1 text-xs">
            <div class="flex items-center justify-between gap-2">
              <span class="font-semibold text-[var(--foreground)]">${r.entity_name || r.entity_id}</span>
              <span class="font-mono font-semibold ${col}">${r.estimated_dollar_impact ? fmtM(r.estimated_dollar_impact) : "—"}</span>
            </div>
            <div class="text-[var(--muted-foreground)]"><span class="font-mono text-[var(--code-foreground)]">${r.model_id}</span> · ${r.primary_driver}</div>
            <div class="text-[var(--foreground)] pt-0.5"><span class="text-[var(--muted-foreground)]">Action:</span> ${r.recommended_action}</div>
          </div>
        `).join("") : `<div class="text-xs text-[var(--muted-foreground)] p-3">No top-tier signals in this mandate slice.</div>`;
      };
      paint(lm, "topLandminesList", "text-[var(--error)]");
      paint(al, "topAlphaList", "text-[var(--success)]");
    }
    mandateSel.addEventListener("change", renderExecQueues);
    renderExecQueues();

    document.getElementById("backtestTable").innerHTML = DATA.backtests.map(b => `
      <tr>
        <td class="py-2 pr-3 font-mono font-medium text-[var(--code-foreground)]">${b.model_id}</td>
        <td class="py-2 px-2 text-[var(--muted-foreground)]">${b.validation_method}</td>
        <td class="py-2 pl-2 text-[var(--foreground)]">${b.economic_lift_summary}</td>
      </tr>
    `).join("");

    // Interactive US Geospatial Bubble Map (Pure SVG across 16 MSAs)
    let activeMapLayer = "debt";
    let selectedMetro = DATA.metro_geo_summary[0]?.metro_name || "Miami";
    const mapBtns = document.querySelectorAll(".map-layer-btn");
    mapBtns.forEach(b => b.addEventListener("click", () => {
      activeMapLayer = b.dataset.mapLayer;
      mapBtns.forEach(x => x.className = x.dataset.mapLayer === activeMapLayer
        ? "map-layer-btn px-2.5 py-1 rounded-md font-medium bg-[var(--primary)] text-[var(--primary-foreground)]"
        : "map-layer-btn px-2.5 py-1 rounded-md font-medium bg-[var(--secondary)] text-[var(--secondary-foreground)]");
      renderUsMap();
    }));

    function renderUsMap() {
      const msas = DATA.metro_geo_summary;
      const w = 680, h = 300;
      const projX = lon => 48 + ((lon - (-125)) / ((-68) - (-125))) * (w - 96);
      const projY = lat => 28 + ((49 - lat) / (49 - 24)) * (h - 56);

      // Simplified stylized continental US outline polygon
      const usOutline = "M 55,40 L 145,44 L 300,45 L 430,52 L 545,62 L 620,45 L 638,76 L 605,120 L 560,185 L 548,268 L 520,256 L 495,215 L 420,220 L 365,260 L 325,248 L 285,205 L 185,196 L 100,182 L 66,120 Z";

      const bubbles = msas.map(m => {
        const x = projX(m.lon), y = projY(m.lat);
        let val = 0, col = "var(--chart-1)", r = 10;
        if (activeMapLayer === "debt") {
          val = m.expected_equity_cure_usd / 1e6;
          r = 8 + Math.min(20, Math.sqrt(m.gav_usd / 1e9) * 3.8);
          col = val > 180 ? "var(--error)" : (val > 50 ? "var(--warning)" : "var(--success)");
        } else if (activeMapLayer === "rent") {
          val = m.pred_fwd_4q_rent_yoy * 100;
          r = 9 + Math.min(18, Math.max(0, val) * 1.9);
          col = val >= 6.0 ? "var(--success)" : (val >= 3.0 ? "var(--chart-1)" : "var(--error)");
        } else if (activeMapLayer === "cmbs") {
          val = m.cmbs_rescue_usd / 1e6;
          r = 8 + Math.min(20, Math.sqrt(Math.max(1, val)) * 0.85);
          col = val > 250 ? "var(--success)" : (val > 0 ? "var(--chart-1)" : "var(--muted-foreground)");
        } else {
          val = m.senior_var_usd / 1e6;
          r = 8 + Math.min(20, Math.sqrt(Math.max(1, val)) * 1.3);
          col = val > 80 ? "var(--error)" : (val > 20 ? "var(--warning)" : "var(--success)");
        }
        const isSel = m.metro_name === selectedMetro;
        return `
          <g class="msa-node cursor-pointer" data-metro="${m.metro_name}">
            <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}" fill="${col}" opacity="${isSel ? "0.95" : "0.68"}" stroke="${isSel ? "var(--foreground)" : col}" stroke-width="${isSel ? "2.5" : "1"}" />
            <text x="${x.toFixed(1)}" y="${(y - r - 4).toFixed(1)}" text-anchor="middle" font-size="12" fill="var(--foreground)" font-weight="${isSel ? "700" : "500"}">${m.metro_name}</text>
          </g>
        `;
      }).join("");

      document.getElementById("usGeoMap").innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[520px] h-auto">
          <path d="${usOutline}" fill="var(--secondary)" stroke="var(--border)" stroke-width="1.5" opacity="0.55" />
          ${bubbles}
        </svg>
      `;

      document.querySelectorAll(".msa-node").forEach(el => el.addEventListener("click", () => {
        selectedMetro = el.dataset.metro;
        renderUsMap();
      }));

      const cur = msas.find(x => x.metro_name === selectedMetro) || msas[0];
      document.getElementById("msaDetailCard").innerHTML = `
        <div class="flex items-center justify-between border-b border-[var(--border)] pb-2">
          <div>
            <div class="text-sm font-semibold text-[var(--foreground)]">${cur.metro_name} MSA</div>
            <div class="text-[var(--muted-foreground)] font-mono">CBSA ${cur.cbsa_code} · ${cur.asset_count} Assets</div>
          </div>
          <div class="text-right font-mono font-bold text-[var(--primary)]">${fmtB(cur.gav_usd)}</div>
        </div>
        <div class="grid grid-cols-2 gap-2.5 pt-1">
          <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">Expected Refi Cure</div>
            <div class="font-mono font-semibold text-[var(--error)]">${fmtM(cur.expected_equity_cure_usd)}</div>
          </div>
          <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">Fwd 4Q Rent Forecast</div>
            <div class="font-mono font-semibold text-[var(--success)]">${fmtPct(cur.pred_fwd_4q_rent_yoy)}</div>
          </div>
          <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">CMBS Rescue Targets</div>
            <div class="font-mono font-semibold text-[var(--primary)]">${fmtM(cur.cmbs_rescue_usd)}</div>
          </div>
          <div class="p-2 rounded bg-[var(--card)] border border-[var(--border)]">
            <div class="text-[var(--muted-foreground)]">Senior Living VaR</div>
            <div class="font-mono font-semibold text-[var(--warning)]">${fmtM(cur.senior_var_usd)}</div>
          </div>
        </div>
      `;
    }
    renderUsMap();

    // Helper: Horizontal SHAP Bar Chart
    function renderShapBars(items, valueKey, unitLabel, containerId, barColor) {
      const top = items.slice(0, 6);
      const maxV = Math.max(...top.map(d => d[valueKey]), 0.001);
      document.getElementById(containerId).innerHTML = top.map(d => {
        const pct = Math.max(4, (d[valueKey] / maxV) * 100);
        return `
          <div class="space-y-1 text-xs">
            <div class="flex justify-between">
              <span class="text-[var(--foreground)]">${d.label}</span>
              <span class="font-mono text-[var(--muted-foreground)]">${d[valueKey].toFixed(unitLabel === "bps" ? 0 : 2)} ${unitLabel}</span>
            </div>
            <div class="w-full h-2 rounded bg-[var(--secondary)] overflow-hidden">
              <div class="h-full rounded" style="width:${pct.toFixed(1)}%;background:${barColor}"></div>
            </div>
          </div>
        `;
      }).join("");
    }
    renderShapBars(DATA.quant_diagnostics.senior_living_shap, "mean_abs_shap", "|SHAP|", "slShapChart", "var(--warning)");
    document.getElementById("coxBadge").textContent = `Cox C-idx ${DATA.quant_diagnostics.senior_living_cox.c_index}`;
    renderShapBars(DATA.quant_diagnostics.supply_wave_shap, "mean_abs_shap_bps", "bps", "supplyShapChart", "var(--primary)");
    document.getElementById("spatialRmseSub").textContent = `LightGBM mean |SHAP| impact · Unseen-MSA Spatial CV RMSE = ${(DATA.quant_diagnostics.supply_wave_spatial_rmse * 100).toFixed(2)}%`;

    // Pillar 1: Debt Wall & Shadow NAV SVGs
    function renderDebtWallChart() {
      const yrs = DATA.debt_wall_by_year;
      const w = 520, h = 210, padL = 48, padR = 16, padT = 18, padB = 34;
      const maxD = Math.max(...yrs.map(d => d.total_debt_usd / 1e9), 5);
      const bw = (w - padL - padR) / yrs.length;
      const yScale = v => padT + ((maxD - v) / maxD) * (h - padT - padB);
      const bars = yrs.map((d, i) => {
        const x = padL + i * bw + 14;
        const barW = Math.max(24, bw - 28);
        const totG = d.total_debt_usd / 1e9, cureG = d.expected_cure_usd / 1e9;
        const yTot = yScale(totG), yCure = yScale(cureG), baseH = h - padB;
        return `
          <rect x="${x}" y="${yTot.toFixed(1)}" width="${barW}" height="${(baseH - yTot).toFixed(1)}" rx="4" fill="var(--chart-1)" opacity="0.35" />
          <rect x="${x}" y="${yCure.toFixed(1)}" width="${barW}" height="${Math.max(2, baseH - yCure).toFixed(1)}" rx="4" fill="var(--error)" />
          <text x="${(x + barW/2).toFixed(1)}" y="${(yTot - 5).toFixed(1)}" text-anchor="middle" font-size="12" fill="var(--foreground)">$${totG.toFixed(1)}B</text>
          <text x="${(x + barW/2).toFixed(1)}" y="${h - 10}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">${d.maturity_year}</text>
        `;
      }).join("");
      document.getElementById("debtWallChart").innerHTML = `
        <div class="flex gap-4 text-xs mb-2">
          <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-2 rounded bg-[var(--chart-1)] opacity-40"></span>Maturing Debt ($B)</span>
          <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-2 rounded bg-[var(--error)]"></span>Expected Equity Cure ($B)</span>
        </div>
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[360px] h-auto"><line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}" stroke="var(--border)" />${bars}</svg>
      `;
    }
    renderDebtWallChart();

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
      const ticks = pts.map((p, i) => i % Math.max(1, Math.floor(pts.length / 4)) === 0
        ? `<text x="${xs(i).toFixed(1)}" y="${h - 10}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">${p.period_end_date.slice(0, 7)}</text>`
        : "").join("");
      document.getElementById("shadowNavChart").innerHTML = `
        <div class="flex flex-wrap justify-between gap-2 text-xs mb-2">
          <div class="flex gap-3">
            <span class="flex items-center gap-1.5"><span class="inline-block w-3 h-0.5 bg-[var(--chart-1)]"></span>Lagged NCREIF</span>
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

    const debtFundSel = document.getElementById("debtFundFilter");
    const uniqueFunds = ["all", ...new Set(DATA.debt_top_loans.map(d => d.fund_id))];
    debtFundSel.innerHTML = uniqueFunds.map(f => `<option value="${f}">${f === "all" ? "All Funds" : f}</option>`).join("");
    function renderDebtTable() {
      const ff = debtFundSel.value;
      const rows = DATA.debt_top_loans.filter(d => ff === "all" || d.fund_id === ff).slice(0, 8);
      document.getElementById("debtTable").innerHTML = rows.map(d => `
        <tr>
          <td class="py-2 pr-2"><div class="font-medium">${d.property_name}</div><div class="text-[var(--muted-foreground)]">${d.fund_id} · Mat ${d.maturity_year}</div></td>
          <td class="py-2 px-2 text-right font-mono">${fmtM(d.principal_balance_usd)}</td>
          <td class="py-2 px-2 text-right font-mono">${(d.p_cash_in_refi * 100).toFixed(0)}%</td>
          <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--error)]">${fmtM(d.expected_equity_cure_usd)}</td>
          <td class="py-2 pl-2 text-center">${badge(d.risk_tier)}</td>
        </tr>
      `).join("");
    }
    debtFundSel.addEventListener("change", renderDebtTable);
    renderDebtTable();

    document.getElementById("seniorDistressTable").innerHTML = DATA.senior_distress_facilities.slice(0, 8).map(s => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${s.property_name}</div><div class="text-[var(--muted-foreground)]">${s.operator_name}</div></td>
        <td class="py-2 px-2 text-right font-mono font-semibold">${(s.distress_prob_2q * 100).toFixed(0)}%</td>
        <td class="py-2 px-2 text-right font-mono">${(s.agency_labor_pct * 100).toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono">${s.cms_stars}★</td>
        <td class="py-2 px-2 text-[var(--muted-foreground)]">${(s.top_shap_driver || "").split("|")[0]}</td>
        <td class="py-2 pl-2 text-center">${badge(s.risk_tier)}</td>
      </tr>
    `).join("");

    const rollOpexCombined = [
      ...DATA.rollover_top_leases.slice(0, 4).map(r => ({
        name: r.property_name, sub: r.tenant_name + (r.is_subleased_or_dark ? " · DARK" : ""),
        kind: "1.3 Rollover", metric: `P(Vac) ${(r.p_vacate*100).toFixed(0)}%`, val: fmtM(r.expected_rollover_drag_usd)
      })),
      ...DATA.opex_top_outliers.slice(0, 4).map(o => ({
        name: o.property_name, sub: `${o.metro_name} · FEMA ${o.fema_hazard_score.toFixed(0)}`,
        kind: "1.4 OpEx CQR", metric: `Ins ${fmtPct(o.ins_yoy_pct)}`, val: `P90 ${fmtPct(o.peer_p90_threshold)}`
      }))
    ];
    document.getElementById("rollOpexTable").innerHTML = rollOpexCombined.map(x => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${x.name}</div><div class="text-[var(--muted-foreground)]">${x.sub}</div></td>
        <td class="py-2 px-2 font-mono text-[var(--code-foreground)]">${x.kind}</td>
        <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--error)]">${x.metric}</td>
        <td class="py-2 pl-2 text-right font-mono">${x.val}</td>
      </tr>
    `).join("");

    // Pillar 2: External CMBS Sourcing Quadrant Scatter + Table
    const cmbsSel = document.getElementById("cmbsQuadFilter");
    function renderCmbs() {
      const qf = cmbsSel.value;
      const allPts = DATA.cmbs_sourcing_targets;
      const w = 420, h = 230, padL = 46, padR = 16, padT = 16, padB = 34;
      const xs = v => padL + (Math.min(0.45, Math.max(0, v)) / 0.45) * (w - padL - padR);
      const ys = v => padT + ((0.12 - Math.min(0.12, Math.max(-0.04, v))) / 0.16) * (h - padT - padB);
      const cutX = xs(0.10), cutY = ys(0.03);
      const dots = allPts.map(d => {
        const col = d.sourcing_quadrant.startsWith("High") ? "var(--success)" : (d.sourcing_quadrant.startsWith("Value") ? "var(--error)" : "var(--muted-foreground)");
        return `<circle cx="${xs(d.refi_gap_pct).toFixed(1)}" cy="${ys(d.pred_fwd_4q_rent_yoy).toFixed(1)}" r="5" fill="${col}" opacity="0.85" />`;
      }).join("");
      document.getElementById("cmbsScatterChart").innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[320px] h-auto">
          <rect x="${cutX.toFixed(1)}" y="${padT}" width="${(w - padR - cutX).toFixed(1)}" height="${(cutY - padT).toFixed(1)}" fill="var(--success)" opacity="0.08" />
          <line x1="${cutX.toFixed(1)}" y1="${padT}" x2="${cutX.toFixed(1)}" y2="${h - padB}" stroke="var(--border)" stroke-dasharray="3,3" />
          <line x1="${padL}" y1="${cutY.toFixed(1)}" x2="${w - padR}" y2="${cutY.toFixed(1)}" stroke="var(--border)" stroke-dasharray="3,3" />
          <text x="${w - padR - 4}" y="${padT + 14}" text-anchor="end" font-size="12" fill="var(--success)" font-weight="600">RESCUE BUY ZONE</text>
          <text x="${w - padR - 4}" y="${h - padB - 6}" text-anchor="end" font-size="12" fill="var(--error)">VALUE TRAPS</text>
          ${dots}
          <text x="${w/2}" y="${h - 8}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">Refinancing Gap % of Loan Balance -></text>
        </svg>
      `;
      const rows = allPts.filter(r => qf === "all" || r.sourcing_quadrant === qf).slice(0, 8);
      document.getElementById("cmbsTable").innerHTML = rows.map(r => `
        <tr>
          <td class="py-1.5 pr-2"><div class="font-medium">${r.property_name}</div><div class="text-[var(--muted-foreground)]">${r.metro_name} · Mat ${r.maturity_year}</div></td>
          <td class="py-1.5 px-2 text-right font-mono">${fmtM(r.loan_balance_usd)}</td>
          <td class="py-1.5 px-2 text-right font-mono text-[var(--error)]">${fmtPct(r.refi_gap_pct, 0)}</td>
          <td class="py-1.5 px-2 text-right font-mono text-[var(--success)]">${fmtPct(r.pred_fwd_4q_rent_yoy)}</td>
          <td class="py-1.5 px-2 text-right font-mono font-bold">${r.conviction_score.toFixed(0)}</td>
          <td class="py-1.5 pl-2">${badge(r.risk_tier)}</td>
        </tr>
      `).join("");
    }
    cmbsSel.addEventListener("change", renderCmbs);
    renderCmbs();

    // Operator Alpha Caterpillar + MixedLM ICC
    document.getElementById("iccBadge").textContent = `MixedLM ICC ${DATA.quant_diagnostics.mixedlm_operator.operator_icc_pct}%`;
    function renderOperatorAlphaChart() {
      const ops = DATA.operator_alpha;
      const w = 620, rowH = 26, padL = 205, padR = 64, padT = 14, padB = 26;
      const h = padT + ops.length * rowH + padB;
      const maxAbs = Math.max(...ops.flatMap(o => [Math.abs(o.eb_alpha_p10_bps), Math.abs(o.eb_alpha_p90_bps)]), 250);
      const xScale = v => padL + ((v + maxAbs) / (2 * maxAbs)) * (w - padL - padR);
      const zeroX = xScale(0);
      const items = ops.map((o, i) => {
        const y = padT + i * rowH + rowH / 2;
        const x1 = xScale(o.eb_alpha_p10_bps), x2 = xScale(o.eb_alpha_p90_bps), xm = xScale(o.eb_alpha_ann_bps);
        const col = o.eb_alpha_p10_bps > 0 ? "var(--success)" : (o.eb_alpha_p90_bps < 0 ? "var(--error)" : "var(--muted-foreground)");
        return `
          <text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="12" fill="var(--foreground)">${o.operator_name}</text>
          <line x1="${x1.toFixed(1)}" y1="${y}" x2="${x2.toFixed(1)}" y2="${y}" stroke="${col}" stroke-width="2.5" opacity="0.7" />
          <circle cx="${xm.toFixed(1)}" cy="${y}" r="4.5" fill="${col}" />
          <text x="${(w - padR + 8).toFixed(1)}" y="${y + 4}" text-anchor="start" font-size="12" fill="${col}" font-family="monospace">${o.eb_alpha_ann_bps >= 0 ? "+" : ""}${Math.round(o.eb_alpha_ann_bps)}</text>
        `;
      }).join("");
      document.getElementById("operatorAlphaChart").innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" class="w-full min-w-[500px] h-auto">
          <line x1="${zeroX.toFixed(1)}" y1="${padT}" x2="${zeroX.toFixed(1)}" y2="${h - padB}" stroke="var(--muted-foreground)" stroke-dasharray="3,3" />
          ${items}
          <text x="${zeroX.toFixed(1)}" y="${h - 6}" text-anchor="middle" font-size="12" fill="var(--muted-foreground)">0 bps (Submarket Beta)</text>
        </svg>
      `;
    }
    renderOperatorAlphaChart();

    document.getElementById("brinsonTable").innerHTML = DATA.ncreif_fund_attribution.map(f => `
      <tr>
        <td class="py-2 pr-2 font-medium ${f.fund_id === "FIRM_TOTAL_150B" ? "text-[var(--primary)] font-bold" : ""}">${f.fund_id.replace("FUND-", "")}</td>
        <td class="py-2 px-1.5 text-right font-mono font-semibold ${f.active_excess_bps >= 0 ? "text-[var(--success)]" : "text-[var(--error)]"}">${fmtSignBps(f.active_excess_bps)}</td>
        <td class="py-2 px-1.5 text-right font-mono">${fmtSignBps(f.allocation_effect_bps)}</td>
        <td class="py-2 px-1.5 text-right font-mono">${fmtSignBps(f.selection_effect_bps)}</td>
        <td class="py-2 pl-1.5 text-right font-mono text-[var(--muted-foreground)]">${fmtSignBps(f.shadow_clearing_lead_bps)}</td>
      </tr>
    `).join("");

    document.getElementById("sectorRotTable").innerHTML = DATA.sector_rotation.map(s => `
      <tr>
        <td class="py-2 pr-2 font-medium capitalize">${s.sector.replaceAll("_", " ")}</td>
        <td class="py-2 px-2 text-right font-mono">${s.expected_3yr_return_pct.toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--primary)]">${s.desmoothed_sharpe.toFixed(2)}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${s.naive_smoothed_sharpe.toFixed(2)}</td>
        <td class="py-2 pl-2 text-right font-mono font-semibold ${s.recommended_tilt_bps >= 0 ? "text-[var(--success)]" : "text-[var(--error)]"}">${fmtSignBps(s.recommended_tilt_bps)}</td>
      </tr>
    `).join("");

    // Pillar 3: ECRI + A/B Pilot Power + Senior Margin + CapEx DiD
    document.getElementById("ecriCohortTable").innerHTML = DATA.storage_ecri_cohorts.map(c => `
      <tr>
        <td class="py-2 pr-2 font-medium">${c.unit_size_band.replace("_", " ").toUpperCase()} · ${c.is_climate_controlled ? "Climate" : "Non-Climate"}</td>
        <td class="py-2 px-2 text-right font-mono">${Math.round(c.avg_tenure_mo)}m</td>
        <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--primary)]">${fmtPct(c.avg_opt_ecri_pct)}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${fmtPct(c.opt_moveout_pct)}</td>
        <td class="py-2 pl-2 text-right font-mono font-semibold text-[var(--success)]">+${fmtM(c.total_noi_lift_usd)}</td>
      </tr>
    `).join("");

    const abSum = DATA.quant_diagnostics.ecri_ab_summary;
    document.getElementById("abSummaryBadge").textContent = `${abSum.n_treatment}T / ${abSum.n_control}C · Max SMD ${abSum.max_smd}`;
    document.getElementById("abPowerTable").innerHTML = DATA.ecri_ab_power.map(p => `
      <tr>
        <td class="py-2 pr-2 font-medium">${p.pilot_horizon_quarters} Quarter${p.pilot_horizon_quarters > 1 ? "s" : ""}</td>
        <td class="py-2 px-2 text-right font-mono">${p.n_treatment_portfolios} / ${p.n_control_portfolios}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${p.mde_raw_bps.toFixed(0)} bps</td>
        <td class="py-2 px-2 text-right font-mono font-semibold text-[var(--primary)]">${p.mde_cuped_bps.toFixed(0)} bps</td>
        <td class="py-2 pl-2 text-center">${p.detects_457bps_lift ? badge("opportunity") : badge("amber")}</td>
      </tr>
    `).join("");
    document.getElementById("abBalanceNote").textContent = `Stratified by 3-mile supply & GAV: all covariates verified balanced (max SMD = ${abSum.max_smd}). CUPED pre-period adjustment cuts MDE by ~33%, proving lift cleanly in 2 quarters.`;

    document.getElementById("slMarginTable").innerHTML = DATA.senior_margin_facilities.slice(0, 7).map(m => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${m.property_name}</div><div class="text-[var(--muted-foreground)]">${m.operator_name}</div></td>
        <td class="py-2 px-2 text-right font-mono">${fmtPct(m.care_fee_capture_pct, 0)}</td>
        <td class="py-2 px-2 text-right font-mono">${fmtPct(m.agency_labor_pct)}</td>
        <td class="py-2 pl-2 text-right font-mono font-semibold text-[var(--success)]">+${fmtM(m.total_ebitdar_lift_usd)}</td>
      </tr>
    `).join("");

    document.getElementById("capexDidTable").innerHTML = DATA.value_add_capex_did.slice(0, 8).map(c => `
      <tr>
        <td class="py-2 pr-2"><div class="font-medium">${c.property_name}</div><div class="text-[var(--muted-foreground)]">${c.metro_name} · ${fmtM(c.reno_capex_usd)}</div></td>
        <td class="py-2 px-2 text-right font-mono text-[var(--muted-foreground)]">${c.naive_yoc_pct.toFixed(1)}%</td>
        <td class="py-2 px-2 text-right font-mono font-semibold ${c.causal_did_yoc_pct >= 14 ? "text-[var(--success)]" : (c.causal_did_yoc_pct < 7 ? "text-[var(--error)]" : "text-[var(--warning)]")}">${c.causal_did_yoc_pct.toFixed(1)}%</td>
        <td class="py-2 pl-2 text-center">${badge(c.risk_tier)}</td>
      </tr>
    `).join("");

    // Pillar 4: IC Bias & Pre-IC Reality Check
    document.getElementById("icTeamTable").innerHTML = DATA.ic_bias_teams.map(t => `
      <tr>
        <td class="py-2 pr-2 font-medium">${t.deal_team}</td>
        <td class="py-2 px-2 text-right font-mono">${t.n_deals}</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--error)]">+${Math.round(t.avg_exit_cap_miss_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--warning)]">${Math.round(t.avg_rent_internal_bias_bps)} bps</td>
        <td class="py-2 px-2 text-right font-mono text-[var(--warning)]">+${Math.round(t.avg_opex_understatement_bps)} bps</td>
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
      const calP10 = calP50 - 1.28 * sd, calP90 = calP50 + 1.28 * sd;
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
          Historical team bias implies Exit Cap <strong class="text-[var(--foreground)]">${calExit.toFixed(2)}%</strong> (+${Math.round(tm.avg_exit_cap_miss_bps)} bps) and Yr-2 Rent <strong class="text-[var(--foreground)]">${calRent.toFixed(2)}%</strong>.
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
    print(f"[WEB APP v2] Built live-hydrated PERE Command Center v2 -> {out} ({len(html):,} bytes)")
    return out


if __name__ == "__main__":
    main()
