# Key DAX measures – SparkPoint Electronics

The model has 46 measures in a dedicated `_Measures` table. These are the ones that carry the analysis, with the reasoning behind each. The full set is in the `.pbix`.

---

## 1. Core KPIs

```dax
Total Sales        = SUM ( FactSales[SalesAmount] )
Total Transactions = SUM ( FactSales[Transactions] )
Total Units Sold   = SUM ( FactSales[UnitsSold] )

Avg Sale (ATV) = DIVIDE ( [Total Sales], [Total Transactions] )
QPT            = DIVIDE ( [Total Units Sold], [Total Transactions] )   -- items per transaction
```

`DIVIDE` is used everywhere instead of `/` so that an empty period returns blank instead of an error.

---

## 2. Conversion rate that ignores faulty door-counter days

```dax
Conversion Rate =
DIVIDE (
    CALCULATE ( SUM ( FactSales[Transactions] ),
        KEEPFILTERS ( FactSales[DataQualityFlag] <> "COUNTER_DISCREPANCY" ) ),
    CALCULATE ( SUM ( FactSales[CustomerCount] ),
        KEEPFILTERS ( FactSales[DataQualityFlag] <> "COUNTER_DISCREPANCY" ) )
)
```

On 42 branch-days the door counter logged fewer visitors than there were transactions, which would push conversion above 100%. Those days are removed from **both** the numerator and the denominator, so the rate stays honest. `KEEPFILTERS` makes sure any filter the user has already applied still holds.

---

## 3. Like-for-like (LFL) year-on-year growth

Plain YoY would count a new store's sales as "growth". These measures keep only stores that were open for the whole prior-year period.

```dax
Sales PY = CALCULATE ( [Total Sales], SAMEPERIODLASTYEAR ( DimDate[Date] ) )

Sales LFL =
VAR PYStart     = EDATE ( MIN ( DimDate[Date] ), -12 )
VAR LFLBranches =
    FILTER ( VALUES ( DimBranch[BranchNo] ),
             CALCULATE ( MAX ( DimBranch[OpeningDate] ) ) <= PYStart )
RETURN CALCULATE ( [Total Sales], LFLBranches )

-- Sales PY LFL: same pattern, applied to [Sales PY]

Sales YoY % (LFL) =
VAR PYStart      = EDATE ( MIN ( DimDate[Date] ), -12 )
VAR DataStartKey = CALCULATE ( MIN ( FactSales[DateKey] ), REMOVEFILTERS () )
VAR DataStart    = DATE ( INT ( DataStartKey / 10000 ),
                          MOD ( INT ( DataStartKey / 100 ), 100 ),
                          MOD ( DataStartKey, 100 ) )
RETURN
    IF ( PYStart < DataStart,
         BLANK (),                                   -- no full prior year to compare against
         DIVIDE ( [Sales LFL] - [Sales PY LFL], [Sales PY LFL] ) )
```

- `CALCULATE ( MAX ( … ) )` inside `FILTER` uses **context transition**, so each branch's own opening date is checked.
- The measure returns **blank** rather than a misleading number when the prior year falls before the data starts.
- Result for 2025: **14 comparable stores, +5.1%** (vs +6.2% total growth, which includes the Fremantle opening).

---

## 4. Budget variance

```dax
Budget            = SUM ( FactBudget[DailyBudget] )
Sales vs Budget   = [Total Sales] - [Budget]
Sales vs Budget % = DIVIDE ( [Sales vs Budget], [Budget] )
```

Budget is stored at the same date × branch grain as sales, so any date or branch filter applies to both facts consistently.

---

## 5. Budget-to-actual waterfall

A small helper table (`Budget Bridge Steps`: Budget, Flagship, Standard, Compact) drives the waterfall's categories.

```dax
Bridge Value =
VAR StepName = SELECTEDVALUE ( 'Budget Bridge Steps'[Step] )
RETURN
SWITCH ( TRUE (),
    ISBLANK ( StepName ),  [Total Sales],     -- the waterfall's total bar
    StepName = "Budget",   [Budget],
    CALCULATE ( [Sales vs Budget], KEEPFILTERS ( DimBranch[StoreTier] = StepName ) )
)
```

The bars start at budget, add each tier's variance, and the total equals Total Sales exactly. That made it a useful self-check during validation.

---

## 6. Benchmarking a branch against its own tier

Comparing a Compact store with a Flagship isn't useful, so each branch is indexed against the average for its tier (100 = tier average).

```dax
Sales per Store Day = DIVIDE ( [Total Sales], COUNTROWS ( FactSales ) )   -- one row per branch-day

Tier Sales per Store Day =
VAR t = SELECTEDVALUE ( DimBranch[StoreTier] )
RETURN
    IF ( NOT ISBLANK ( t ),
         CALCULATE ( [Sales per Store Day], REMOVEFILTERS ( DimBranch ), DimBranch[StoreTier] = t ) )

Sales Index vs Tier = DIVIDE ( [Sales per Store Day], [Tier Sales per Store Day] ) * 100
```

`REMOVEFILTERS ( DimBranch )` clears the selected branch, and the tier filter is then put back, which gives the whole tier's average. The same pattern produces traffic, conversion and ATV indices for the drill-through page.

**Why per trading day?** An earlier version compared total sales over the whole period. Fremantle, which opened in July 2024, scored 79 on that version purely because it had traded for fewer days, and it dragged the other Compact stores' scores up to 104–106. Measured per trading day, Fremantle scores 100, right on its tier average.

---

## 7. Fair comparisons across uneven periods

```dax
Avg Daily Sales = DIVIDE ( [Total Sales], DISTINCTCOUNT ( FactSales[DateKey] ) )
```

Weeks and months at the edge of a date filter are often partial. Average sales per trading day lets them be compared fairly.

---

## 8. Dynamic subtitles that state the insight

```dax
Sub Branch vs Budget =
VAR Br    = FILTER ( VALUES ( DimBranch[Branch] ), NOT ISBLANK ( [Total Sales] ) )
VAR Tot   = COUNTROWS ( Br )
VAR Above = COUNTROWS ( FILTER ( Br, [Sales vs Budget] > 0 ) )
RETURN
    Above & " of " & Tot & IF ( Tot = 1, " branch", " branches" )
        & " above budget  ·  overall "
        & FORMAT ( [Sales vs Budget %], "+0.0%;-0.0%;0.0%" )
```

Used as visual subtitles, these update with every slicer change. A manager gets the answer (*"15 of 15 branches above budget · overall +9.7%"*) without having to read the chart.
