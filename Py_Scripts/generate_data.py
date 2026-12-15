"""
SparkPoint Electronics — synthetic retail portfolio dataset generator
======================================================================
Produces a clean star schema:
    DimDate.csv
    DimBranch.csv
    FactSales.csv     (grain: one row per Date x Branch)
    FactBudget.csv    (grain: one row per Date x Branch)

All entities (chain name, branch names, employees, figures) are fictional.
No real Jaycar data, branch performance, or personal/employee data is used
anywhere in this generation. Real Australian city/state names are used only
as generic geographic labels for realism, the same way any tutorial dataset
would use "Sydney" or "Melbourne" as a location string.

Design decisions are documented inline as comments and are restated in the
project documentation file for the human-readable record.
"""

import numpy as np
import pandas as pd
from datetime import date, timedelta

RNG = np.random.default_rng(seed=42)  # fixed seed -> reproducible dataset

# ----------------------------------------------------------------------
# 1. DATE RANGE
# ----------------------------------------------------------------------
# Fact data: 2 full calendar years, giving one complete YoY comparison
# (both a full Christmas/EOFY cycle twice) without being an unrealistically
# huge file for a portfolio project.
FACT_START = date(2024, 1, 1)
FACT_END = date(2025, 12, 31)

# DimDate itself is built wider than the fact data (a standard modelling
# practice) so relative-date logic and future slicers don't break.
DIM_START = date(2023, 1, 1)
DIM_END = date(2026, 12, 31)

# ----------------------------------------------------------------------
# 2. DIM BRANCH
# ----------------------------------------------------------------------
# 15 fictional branches of a fictional chain, "SparkPoint Electronics".
# Real AU city names are used only as location labels. Branch numbers are
# an arbitrary fictional numbering scheme (no relation to any real retailer).
branch_rows = [
    (101, "SparkPoint Sydney CBD", "Sydney", "NSW", "Flagship"),
    (102, "SparkPoint Parramatta", "Parramatta", "NSW", "Standard"),
    (103, "SparkPoint Chatswood", "Chatswood", "NSW", "Standard"),
    (104, "SparkPoint Newcastle", "Newcastle", "NSW", "Compact"),
    (105, "SparkPoint Melbourne CBD", "Melbourne", "VIC", "Flagship"),
    (106, "SparkPoint Geelong", "Geelong", "VIC", "Compact"),
    (107, "SparkPoint Brisbane CBD", "Brisbane", "QLD", "Flagship"),
    (108, "SparkPoint Gold Coast", "Gold Coast", "QLD", "Standard"),
    (109, "SparkPoint Cairns", "Cairns", "QLD", "Compact"),
    (110, "SparkPoint Adelaide Central", "Adelaide", "SA", "Standard"),
    (111, "SparkPoint Perth CBD", "Perth", "WA", "Flagship"),
    (112, "SparkPoint Fremantle", "Fremantle", "WA", "Compact"),
    (113, "SparkPoint Canberra", "Canberra", "ACT", "Standard"),
    (114, "SparkPoint Hobart", "Hobart", "TAS", "Compact"),
    (115, "SparkPoint Darwin", "Darwin", "NT", "Compact"),
]
dim_branch = pd.DataFrame(
    branch_rows, columns=["BranchNo", "BranchName", "City", "State", "StoreTier"]
)

region_map = {
    "NSW": "East", "VIC": "East", "QLD": "East",
    "SA": "Central", "NT": "Central", "WA": "West",
    "ACT": "East", "TAS": "East",
}
dim_branch["Region"] = dim_branch["State"].map(region_map)

# Storyline anomaly #1: one branch opens partway through the fact period
# (new-store ramp-up curve). Chosen: Fremantle (112), opens 2024-07-01.
NEW_STORE_BRANCH = 112
NEW_STORE_OPEN = date(2024, 7, 1)

dim_branch["OpeningDate"] = pd.Timestamp(FACT_START) - pd.Timedelta(days=730)
dim_branch.loc[dim_branch.BranchNo == NEW_STORE_BRANCH, "OpeningDate"] = pd.Timestamp(NEW_STORE_OPEN)

# Storyline anomaly #2: one branch has a temporary renovation closure.
# Chosen: Cairns (109), closed 2025-02-01 to 2025-02-21 inclusive (21 days).
RENO_BRANCH = 109
RENO_START = date(2025, 2, 1)
RENO_END = date(2025, 2, 21)

dim_branch.to_csv("DimBranch.csv", index=False)
print("DimBranch rows:", len(dim_branch))

# ----------------------------------------------------------------------
# 3. DIM DATE
# ----------------------------------------------------------------------
def easter_dates():
    # Hardcoded Good Friday / Easter Monday for the years we actually need.
    return {
        2023: (date(2023, 4, 7), date(2023, 4, 10)),
        2024: (date(2024, 3, 29), date(2024, 4, 1)),
        2025: (date(2025, 4, 18), date(2025, 4, 21)),
        2026: (date(2026, 4, 3), date(2026, 4, 6)),
    }

EASTER = easter_dates()

def holiday_lookup(d: date):
    if (d.month, d.day) == (1, 1):
        return "New Year's Day"
    if (d.month, d.day) == (1, 26):
        return "Australia Day"
    if (d.month, d.day) == (4, 25):
        return "ANZAC Day"
    if (d.month, d.day) == (12, 25):
        return "Christmas Day"
    if (d.month, d.day) == (12, 26):
        return "Boxing Day"
    gf, em = EASTER.get(d.year, (None, None))
    if d == gf:
        return "Good Friday"
    if d == em:
        return "Easter Monday"
    return None

dates = pd.date_range(DIM_START, DIM_END, freq="D")
dim_date = pd.DataFrame({"Date": dates})
dim_date["DateKey"] = dim_date["Date"].dt.strftime("%Y%m%d").astype(int)
dim_date["Day"] = dim_date["Date"].dt.day
dim_date["DayName"] = dim_date["Date"].dt.day_name()
dim_date["DayNameShort"] = dim_date["DayName"].str[:3]
dim_date["DayOfWeekNumber"] = dim_date["Date"].dt.weekday + 1  # Mon=1..Sun=7
dim_date["WeekOfYear"] = dim_date["Date"].dt.isocalendar().week.astype(int)
dim_date["WeekStartDate"] = dim_date["Date"] - pd.to_timedelta(dim_date["Date"].dt.weekday, unit="D")
dim_date["Month"] = dim_date["Date"].dt.month
dim_date["MonthName"] = dim_date["Date"].dt.month_name()
dim_date["MonthShort"] = dim_date["MonthName"].str[:3]
dim_date["Quarter"] = dim_date["Date"].dt.quarter
dim_date["Year"] = dim_date["Date"].dt.year
dim_date["QuarterName"] = "Q" + dim_date["Quarter"].astype(str) + " " + dim_date["Year"].astype(str)
dim_date["IsWeekend"] = dim_date["DayOfWeekNumber"].isin([6, 7])

# Australian financial year: FY named by the year it ENDS in (1 Jul - 30 Jun).
fy = dim_date["Year"] + (dim_date["Month"] >= 7).astype(int)
dim_date["FiscalYear"] = fy
fiscal_month = ((dim_date["Month"] - 7) % 12) + 1
dim_date["FiscalMonth"] = fiscal_month
dim_date["FiscalQuarter"] = ((fiscal_month - 1) // 3) + 1

dim_date["HolidayName"] = dim_date["Date"].dt.date.map(holiday_lookup)
dim_date["IsHoliday"] = dim_date["HolidayName"].notna()

dim_date.to_csv("DimDate.csv", index=False)
print("DimDate rows:", len(dim_date))

# ----------------------------------------------------------------------
# 4. FACT SALES  (grain: Date x Branch)
# ----------------------------------------------------------------------
tier_baseline = {
    "Flagship": dict(footfall=300, conv=0.42, atv=95, qpt=2.3),
    "Standard": dict(footfall=160, conv=0.38, atv=75, qpt=2.15),
    "Compact":  dict(footfall=80,  conv=0.35, atv=60, qpt=2.0),
}

month_factor = {1: 0.92, 2: 0.95, 3: 1.00, 4: 1.00, 5: 0.95, 6: 1.10,
                7: 0.85, 8: 0.85, 9: 0.95, 10: 1.00, 11: 1.15, 12: 1.45}

weekday_factor = {0: 1.00, 1: 1.00, 2: 1.00, 3: 1.00, 4: 1.10, 5: 1.35, 6: 1.15}
# Mon=0 ... Sun=6 (python weekday())

fact_dates = pd.date_range(FACT_START, FACT_END, freq="D")

def is_black_friday(d):
    # Last Friday of November
    if d.month != 11 or d.weekday() != 4:
        return False
    return d.day > 23

def is_boxing_day(d):
    return d.month == 12 and d.day == 26

def is_eofy_blowout(d):
    return d.month == 6 and d.day >= 26

rows = []
dq_counter_rows = []  # rows we'll retroactively flag as counter-discrepancy
pos_outage_targets = set()

# Pick 5 fixed POS-outage date/branch combos up front (deterministic via RNG)
outage_branch_choices = RNG.choice(dim_branch.BranchNo.values, size=5, replace=False)
outage_days_offset = RNG.integers(30, 700, size=5)
for b, off in zip(outage_branch_choices, outage_days_offset):
    pos_outage_targets.add((b, FACT_START + timedelta(days=int(off))))

for d in fact_dates:
    d_date = d.date()
    weeks_since_start = (d_date - FACT_START).days / 7.0
    growth = (1 + 0.0006) ** weeks_since_start  # ~3.2% p.a. compounding growth

    m_factor = month_factor[d_date.month]
    wd_factor = weekday_factor[d_date.weekday()]

    event_factor = 1.0
    event_flag = None
    if is_black_friday(d_date):
        event_factor, event_flag = 1.8, "PROMO_EVENT"
    elif is_boxing_day(d_date):
        event_factor, event_flag = 2.0, "PROMO_EVENT"
    elif is_eofy_blowout(d_date):
        event_factor, event_flag = 1.5, "PROMO_EVENT"

    for _, br in dim_branch.iterrows():
        bno = br.BranchNo
        tier = tier_baseline[br.StoreTier]

        # Renovation closure: branch simply has no fact rows in this window.
        if bno == RENO_BRANCH and RENO_START <= d_date <= RENO_END:
            continue
        # New store: no fact rows before its opening date.
        if bno == NEW_STORE_BRANCH and d_date < NEW_STORE_OPEN:
            continue

        # Ramp-up curve for the new store's first 60 days.
        ramp = 1.0
        if bno == NEW_STORE_BRANCH:
            days_open = (d_date - NEW_STORE_OPEN).days
            if days_open < 60:
                ramp = 0.5 + 0.5 * (days_open / 60.0)

        noise = RNG.normal(1.0, 0.07)
        footfall = max(5, round(
            tier["footfall"] * m_factor * wd_factor * event_factor * growth * ramp * noise
        ))

        conv_noise = RNG.normal(1.0, 0.05)
        conv_rate = min(0.85, max(0.15, tier["conv"] * conv_noise * (1.05 if event_flag else 1.0)))
        transactions = round(footfall * conv_rate)
        transactions = max(0, min(transactions, footfall))  # legit rows never exceed footfall

        atv_noise = RNG.normal(1.0, 0.08)
        atv_seasonal = 1.2 if d_date.month == 12 else (1.1 if event_flag else 1.0)
        atv = tier["atv"] * atv_noise * atv_seasonal * growth

        qpt_noise = RNG.normal(1.0, 0.06)
        qpt = max(1.0, tier["qpt"] * qpt_noise * (1.1 if d_date.weekday() >= 5 else 1.0))

        units_sold = max(transactions, round(transactions * qpt))
        sales_amount = round(transactions * atv, 2)
        signups = max(0, round(footfall * RNG.uniform(0.03, 0.07)))
        line_count = max(transactions, round(units_sold * RNG.uniform(0.85, 1.0)))

        dq_flag = event_flag if event_flag else "OK"

        # POS outage: sales system logged nothing, but people still walked in.
        if (bno, d_date) in pos_outage_targets:
            transactions, sales_amount, units_sold, line_count = 0, 0.0, 0, 0
            dq_flag = "POS_OUTAGE"

        rows.append([
            d_date.strftime("%Y%m%d"), bno, footfall, transactions,
            units_sold, sales_amount, signups, line_count, dq_flag
        ])

fact_sales = pd.DataFrame(rows, columns=[
    "DateKey", "BranchNo", "CustomerCount", "Transactions", "UnitsSold",
    "SalesAmount", "SignupsCount", "LineCount", "DataQualityFlag"
])

# Storyline anomaly #3: counter discrepancy. ~0.4% of otherwise-normal rows
# get Transactions pushed just above CustomerCount (door counter undercounts
# relative to POS), mirroring the real door-counter-vs-POS mismatch you
# found in the original data. Documented, not hidden. UnitsSold/LineCount
# are lifted alongside so they still never fall below Transactions.
eligible = fact_sales.index[(fact_sales.DataQualityFlag == "OK") & (fact_sales.Transactions > 5)]
n_anomaly = max(1, int(len(eligible) * 0.004))
anomaly_idx = RNG.choice(eligible, size=n_anomaly, replace=False)
bump = RNG.integers(1, 6, size=n_anomaly)
new_transactions = fact_sales.loc[anomaly_idx, "CustomerCount"].values + bump
fact_sales.loc[anomaly_idx, "UnitsSold"] = np.maximum(
    fact_sales.loc[anomaly_idx, "UnitsSold"].values, new_transactions
)
fact_sales.loc[anomaly_idx, "LineCount"] = np.maximum(
    fact_sales.loc[anomaly_idx, "LineCount"].values, new_transactions
)
fact_sales.loc[anomaly_idx, "SalesAmount"] = (
    fact_sales.loc[anomaly_idx, "SalesAmount"].values
    * (new_transactions / fact_sales.loc[anomaly_idx, "Transactions"].values)
).round(2)
fact_sales.loc[anomaly_idx, "Transactions"] = new_transactions
fact_sales.loc[anomaly_idx, "DataQualityFlag"] = "COUNTER_DISCREPANCY"

fact_sales.to_csv("FactSales.csv", index=False)
print("FactSales rows:", len(fact_sales))
print("DataQualityFlag counts:\n", fact_sales.DataQualityFlag.value_counts())

# ----------------------------------------------------------------------
# 5. FACT BUDGET  (grain: Date x Branch) — independent of noisy actuals
# ----------------------------------------------------------------------
# Budgets are deliberately generated from a *smoothed* target model (tier
# baseline x seasonal factor x modest own growth curve, no daily random
# noise) rather than derived from the noisy actuals. This is what makes
# MTD/WTD variance a meaningful, non-circular comparison: targets and
# actuals are independent series that happen to share a date/branch grain.
budget_rows = []
for d in fact_dates:
    d_date = d.date()
    weeks_since_start = (d_date - FACT_START).days / 7.0
    target_growth = (1 + 0.0004) ** weeks_since_start  # slightly gentler than actual growth
    m_factor = month_factor[d_date.month]
    wd_factor = weekday_factor[d_date.weekday()]

    for _, br in dim_branch.iterrows():
        bno = br.BranchNo
        if bno == RENO_BRANCH and RENO_START <= d_date <= RENO_END:
            continue  # no budget expected while closed either
        if bno == NEW_STORE_BRANCH and d_date < NEW_STORE_OPEN:
            continue

        tier = tier_baseline[br.StoreTier]
        base_daily_sales_target = tier["footfall"] * tier["conv"] * tier["atv"]
        daily_budget = round(base_daily_sales_target * m_factor * wd_factor * target_growth, 2)
        budget_rows.append([d_date.strftime("%Y%m%d"), bno, daily_budget])

fact_budget = pd.DataFrame(budget_rows, columns=["DateKey", "BranchNo", "DailyBudget"])
fact_budget.to_csv("FactBudget.csv", index=False)
print("FactBudget rows:", len(fact_budget))

print("\nDone. Files written to", __file__)
