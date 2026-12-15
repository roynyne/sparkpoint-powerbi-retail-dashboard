# SparkPoint Electronics – Retail Performance Dashboard (Power BI)

An end-to-end Power BI report for **SparkPoint Electronics**, a fictional 15-store national electronics retailer, covering two years of daily sales, traffic and budget data (Jan 2024 – Dec 2025).

> **The data is fully synthetic.** I designed and generated it in Python, so the project can be shared publicly without using any real company data. The scenario is informed by my experience working in electronics retail at Jaycar Electronics, but nothing in this repo comes from Jaycar.

**Tools:** Power BI Desktop · DAX · Power Query · Python (pandas, NumPy) for data generation and validation

---

## Screenshots

Shown for calendar year 2025. Every page has date and branch filters.

**01 · Overview**: KPIs vs budget and last year, the weekly trading trend, and budget variance by branch
![Overview](screenshots/01_overview.png)

**02 · Branch performance**: tier scorecard, revenue per store, and share of stores vs share of sales
![Branch performance](screenshots/02_branch_performance.png)

**03 · Sales drivers**: budget-to-actual waterfall by tier, weekday pattern, and traffic, conversion, ATV and signup trends
![Sales drivers](screenshots/03_sales_drivers.png)

**04 · Branch detail (drill-through)**: one branch benchmarked against its tier peers, shown for Cairns
![Branch detail](screenshots/04_branch_detail.png)

---

## Business questions

1. Are we on track against budget, and where is the gap coming from?
2. Are we growing on a like-for-like basis once new stores are excluded?
3. Is sales growth coming from more customers, better conversion, or bigger baskets?
4. Which stores and store tiers over- or under-perform their peers?
5. How strong are seasonal and weekly patterns, and does the budget reflect them?

## Key findings

| | |
|---|---|
| Total sales | **$72.4M** across 15 stores (Jan 2024 – Dec 2025) |
| vs budget | **+9.7%** ($66.0M budget) |
| Like-for-like growth, 2025 | **+5.1%** (14 comparable stores) |
| Customer visits / transactions | 2.07M / 822K |
| Conversion · Avg sale (ATV) · Items per sale | 39.4% · $88.10 · 2.26 |

1. **Flagships carry the network.** 4 Flagship stores (27% of locations) generate 60% of sales. Each sells about 7.5x a Compact store, with higher conversion (42.0% vs 35.0%) and a bigger average sale ($100.77 vs $63.81).
2. **Growth came from traffic and basket size, not conversion.** In 2025, traffic rose 4.2% and ATV rose 2.5%, while conversion was flat (39.5% → 39.3%).
3. **Conversion barely moves.** It stays between 39.1% and 40.0% in every month and on every day of the week. Saturday's average sales ($122K) are 35% above a Mon–Thu day, almost entirely from extra visitors.
4. **December is the year.** Average daily sales in December are about 2.2x July, and December's ATV jumps to $103–105 against ~$85–89 in other months (gift-buying baskets). June (end of financial year) is the second peak.
5. **The budget doesn't follow seasonality.** Sales beat budget in all 24 months, but by +0.3% to +7% in quiet months and +30–35% in December. **Recommendation:** phase the budget by month using the seasonal curve, so peak-season targets are meaningful and quiet-month targets are achievable.
6. **Promo days roughly double a store's sales**, driven by ~1.9x traffic and a 7–10% higher ATV (upper estimate, since promo dates overlap peak periods).
7. **Loyalty signups run opposite to store size:** 14.2 per 100 transactions in Compact stores vs 11.9 in Flagships. Busy flagships may be skipping the sign-up pitch, which is worth testing.

---

## Data model

Star schema: two fact tables at the same grain (one row per **date × branch**) share two dimensions. Sales and budget filter together through the shared dimensions without joining the facts directly.

```mermaid
erDiagram
    DimDate   ||--o{ FactSales  : "DateKey"
    DimDate   ||--o{ FactBudget : "DateKey"
    DimBranch ||--o{ FactSales  : "BranchNo"
    DimBranch ||--o{ FactBudget : "BranchNo"

    FactSales {
        int DateKey
        int BranchNo
        int CustomerCount
        int Transactions
        int UnitsSold
        decimal SalesAmount
        int SignupsCount
        string DataQualityFlag
    }
    FactBudget {
        int DateKey
        int BranchNo
        decimal DailyBudget
    }
    DimBranch {
        int BranchNo
        string BranchName
        string State
        string StoreTier
        date OpeningDate
    }
    DimDate {
        int DateKey
        date Date
        string MonthName
        int FiscalYear
        bool IsHoliday
    }
```

| Table | Grain | Rows |
|---|---|---|
| FactSales | date × branch | 10,762 |
| FactBudget | date × branch | 10,762 |
| DimBranch | branch (3 tiers: Flagship, Standard, Compact) | 15 |
| DimDate | day, with fiscal calendar and public holidays | 2 years+ |

All **46 DAX measures** live in a dedicated `_Measures` table, organised into display folders (Sales, Basket, YoY, Budget, Drivers, Branch, Branch Detail, Subtitles). See **[DAX_MEASURES.md](DAX_MEASURES.md)** for the key ones, explained.

## Report features

- **KPI cards** for sales, traffic, conversion, ATV, items per sale, budget variance and like-for-like YoY
- **Budget-to-actual waterfall** showing how each store tier moves the result from budget to actual sales
- **Branch drill-through page** that benchmarks a branch against its own tier (sales, traffic, conversion and ATV indices, 100 = tier average)
- **Dynamic subtitles** that state the insight for the current filter, e.g. *"Flagship stores generate 60% of sales from just 27% of locations"* and *"15 of 15 branches above budget · overall +9.7%"*
- Trend views on **average daily sales**, so partial weeks and months compare fairly

---

## Data quality: built in on purpose

Real retail data is messy, so the generator introduces realistic problems, and the model handles each one openly instead of smoothing it away.

| Issue | Rows | How it's handled |
|---|---|---|
| Door counter under-reads (transactions > visitors) | 42 branch-days | Flagged `COUNTER_DISCREPANCY` and excluded from the conversion rate, which would otherwise exceed 100% |
| POS outage (visitors counted, no sales recorded) | 5 branch-days | Kept and flagged so the dip on the trend line is explainable |
| Promo events (Black Friday, EOFY, Boxing Day) | 205 branch-days | Flagged as genuine demand spikes, not errors |
| New store opening mid-period (Fremantle, Jul 2024) | – | No rows before the opening date; excluded from like-for-like growth until it has a full comparison year |
| Temporary renovation closure (Cairns, 21 days) | – | No rows during the closure, rather than fake zeros |

## Validation

- **`Py_Scripts/validate_data.py`** checks the CSVs independently of Power BI: referential integrity, grain (no duplicate date × branch rows), nulls and negatives, business rules (transactions ≤ visitors except flagged rows), the closure and opening dates, totals, and a month-to-date budget calculation re-derived in pandas.
- The Power BI results were then reconciled against those pandas figures (e.g. total sales $72.42M, data-quality row count 252 = 205 + 42 + 5), and the waterfall total was checked to equal Total Sales.

---

## Repository structure

```
├── Data/                 # Synthetic CSVs: DimDate, DimBranch, FactSales, FactBudget
├── Py_Scripts/
│   ├── generate_data.py  # Builds the synthetic dataset (seasonality, tiers, anomalies)
│   └── validate_data.py  # Independent data and KPI checks in pandas
├── PowerBI/              # .pbix report file
├── Theme/                # Custom report theme (JSON)
├── screenshots/          # Report page images
├── SparkPoint_Report.pdf # All four report pages as a PDF
├── DAX_MEASURES.md       # Key measures, explained
└── README.md
```

## How to open it

1. Download or clone the repo.
2. Open the `.pbix` in Power BI Desktop (free). The data is already loaded, so you can explore it straight away.
3. To refresh from the CSVs, update the file paths in Power Query (Transform data → each query's Source step) to your local `Data/` folder.
4. To regenerate the data: `python Py_Scripts/generate_data.py`, then `python Py_Scripts/validate_data.py`.

## Limitations and next steps

- Stores within the same tier behave very similarly, because the data is synthetic; real data would show more branch-level variation.
- The promo uplift isn't separated from seasonality (promo dates fall in peak periods).
- Next: product-category level data, publishing to the Power BI Service with row-level security so each store manager sees only their store, and a SQL staging layer.

---

**Author:** Chandan S Hegde (Roy) · Master of Data Science & Innovation, University of Technology Sydney · www.linkedin.com/in/royhegde · chandanhegde09@outlook.com
