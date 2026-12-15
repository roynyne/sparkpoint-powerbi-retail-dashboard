import pandas as pd
import numpy as np

dim_date = pd.read_csv("DimDate.csv", parse_dates=["Date", "WeekStartDate"])
dim_branch = pd.read_csv("DimBranch.csv", parse_dates=["OpeningDate"])
fact_sales = pd.read_csv("FactSales.csv")
fact_budget = pd.read_csv("FactBudget.csv")

print("=" * 70)
print("1. REFERENTIAL INTEGRITY")
print("=" * 70)
bad_branch_sales = set(fact_sales.BranchNo) - set(dim_branch.BranchNo)
bad_branch_budget = set(fact_budget.BranchNo) - set(dim_branch.BranchNo)
bad_date_sales = set(fact_sales.DateKey) - set(dim_date.DateKey)
bad_date_budget = set(fact_budget.DateKey) - set(dim_date.DateKey)
print("Unmatched branches in FactSales:", bad_branch_sales or "none")
print("Unmatched branches in FactBudget:", bad_branch_budget or "none")
print("Unmatched dates in FactSales:", bad_date_sales or "none")
print("Unmatched dates in FactBudget:", bad_date_budget or "none")

print("\n" + "=" * 70)
print("2. GRAIN CHECK (no duplicate Date x Branch)")
print("=" * 70)
dup_sales = fact_sales.duplicated(subset=["DateKey", "BranchNo"]).sum()
dup_budget = fact_budget.duplicated(subset=["DateKey", "BranchNo"]).sum()
print("Duplicate Date x Branch rows in FactSales:", dup_sales)
print("Duplicate Date x Branch rows in FactBudget:", dup_budget)

print("\n" + "=" * 70)
print("3. NULLS / NEGATIVES")
print("=" * 70)
null_counts = fact_sales.isna().sum()
print("Nulls in FactSales:\n", null_counts[null_counts > 0] if null_counts.any() else "none")
neg_cols = ["CustomerCount", "Transactions", "UnitsSold", "SalesAmount", "SignupsCount", "LineCount"]
print("Negative values in FactSales:", (fact_sales[neg_cols] < 0).sum().sum())
print("Negative values in FactBudget:", (fact_budget.DailyBudget < 0).sum())

print("\n" + "=" * 70)
print("4. BUSINESS RULE CHECKS (excluding intentionally flagged anomalies)")
print("=" * 70)
clean = fact_sales[fact_sales.DataQualityFlag != "COUNTER_DISCREPANCY"]
viol = (clean.Transactions > clean.CustomerCount).sum()
print("Rows where Transactions > CustomerCount (should be 0 outside COUNTER_DISCREPANCY):", viol)
viol2 = (fact_sales.UnitsSold < fact_sales.Transactions).sum()
print("Rows where UnitsSold < Transactions (should be 0):", viol2)
flagged = (fact_sales.DataQualityFlag == "COUNTER_DISCREPANCY").sum()
actual_viol_incl_flagged = (fact_sales.Transactions > fact_sales.CustomerCount).sum()
print(f"COUNTER_DISCREPANCY flagged rows: {flagged} | rows where Txn>Footfall overall: {actual_viol_incl_flagged} (should match)")

print("\n" + "=" * 70)
print("5. RENOVATION CLOSURE + NEW STORE RAMP-UP SANITY")
print("=" * 70)
reno = fact_sales[fact_sales.BranchNo == 109]
reno_dates = pd.to_datetime(reno.DateKey, format="%Y%m%d")
gap = reno_dates.sort_values().diff().max()
print("Branch 109 (Cairns) max gap between consecutive fact dates:", gap, "(expect 22 days incl closure window)")

new_store = fact_sales[fact_sales.BranchNo == 112]
new_store_dates = pd.to_datetime(new_store.DateKey, format="%Y%m%d")
print("Branch 112 (Fremantle) first fact date:", new_store_dates.min().date(), "(expect 2024-07-01)")

print("\n" + "=" * 70)
print("6. TOTALS AND MTD/BUDGET RECONCILIATION (manual re-derivation of DAX logic)")
print("=" * 70)
fs = fact_sales.merge(dim_date[["DateKey", "Date", "Year", "Month"]], on="DateKey")
fb = fact_budget.merge(dim_date[["DateKey", "Date", "Year", "Month"]], on="DateKey")

total_sales = fs.SalesAmount.sum()
total_budget = fb.DailyBudget.sum()
print(f"Total Sales (full 2-year period): ${total_sales:,.2f}")
print(f"Total Budget (full 2-year period): ${total_budget:,.2f}")
print(f"Overall variance %: {(total_sales-total_budget)/total_budget*100:.2f}%  (sanity: expect a modest single-digit to low-teens % since actuals grow faster than target)")

# Simulate "as of" a mid-month date, mirroring what CALCULATE(..., DATESMTD(...)) does
as_of = pd.Timestamp("2025-11-15")
mtd_mask_sales = (fs.Date <= as_of) & (fs.Date >= as_of.replace(day=1))
mtd_mask_budget = (fb.Date <= as_of) & (fb.Date >= as_of.replace(day=1))
sales_mtd = fs.loc[mtd_mask_sales, "SalesAmount"].sum()
budget_mtd = fb.loc[mtd_mask_budget, "DailyBudget"].sum()
print(f"\nAs-of {as_of.date()}  Sales MTD: ${sales_mtd:,.2f}   Budget MTD: ${budget_mtd:,.2f}   "
      f"MTD Variance %: {(sales_mtd-budget_mtd)/budget_mtd*100:.2f}%  (sanity: should be a plausible +/-20% range, not 1000%)")

full_month_mask_sales = (fs.Date.dt.month == 11) & (fs.Date.dt.year == 2025)
full_month_sales = fs.loc[full_month_mask_sales, "SalesAmount"].sum()
print(f"Full Nov-2025 Sales (for comparison, should be >= Sales MTD above): ${full_month_sales:,.2f}")
assert full_month_sales >= sales_mtd, "MTD should never exceed the full month total"
print("PASS: Sales MTD <= Full month total, as expected")

print("\n" + "=" * 70)
print("7. SEASONALITY / EVENT SPIKE SPOT CHECKS")
print("=" * 70)
daily_total = fs.groupby("Date").SalesAmount.sum()
bf_2025 = daily_total.loc["2025-11-28"] if pd.Timestamp("2025-11-28") in daily_total.index else None
avg_nov_2025 = daily_total.loc[(daily_total.index.month == 11) & (daily_total.index.year == 2025)].mean()
boxing_day_2025 = daily_total.get(pd.Timestamp("2025-12-26"))
avg_dec_2025 = daily_total.loc[(daily_total.index.month == 12) & (daily_total.index.year == 2025)].mean()
print(f"Black Friday 2025 (28 Nov) daily total: ${bf_2025:,.0f} vs Nov-2025 daily avg ${avg_nov_2025:,.0f}")
print(f"Boxing Day 2025 daily total: ${boxing_day_2025:,.0f} vs Dec-2025 daily avg ${avg_dec_2025:,.0f}")
dec_avg_2025 = daily_total.loc[(daily_total.index.month == 12)].mean()
jul_avg_2025 = daily_total.loc[(daily_total.index.month == 7)].mean()
print(f"December avg daily sales (all years): ${dec_avg_2025:,.0f}  vs July avg daily sales: ${jul_avg_2025:,.0f}  (Dec should be clearly higher)")

print("\n" + "=" * 70)
print("8. YEAR-OVER-YEAR GROWTH CHECK")
print("=" * 70)
yoy = fs.groupby("Year").SalesAmount.sum()
print(yoy)
print(f"YoY growth 2024->2025: {(yoy[2025]-yoy[2024])/yoy[2024]*100:.2f}%")

print("\nAll validation checks completed.")
