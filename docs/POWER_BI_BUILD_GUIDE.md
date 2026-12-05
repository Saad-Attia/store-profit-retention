# Power BI Build Guide: Store Profit & Retention Dashboard

Three pages, black theme, built on the clean star schema in `data/clean/`. Each page has a mockup rendered from the real numbers in `docs/mockups/`, so you can compare your build with the target as you go. Section 10 lists the exact values every measure must show.

![Overview mockup](mockups/page1_overview.png)

| Page | Business question | Decision it supports |
|---|---|---|
| Overview | Are we more profitable, or just selling more? | Is growth worth what we spend on it? |
| Channels | What does a customer cost in each channel, and does it pay back? | Where to move the ad budget |
| Retention | Who comes back, how fast do they drop off, and do discount codes change that? | Which offers and channels build repeat customers |

**Canvas:** 1280 x 720. Set positions in *Format > General > Properties > Size and position*.
**Build order:** Steps 1-4 (data, model, measures), Step 5 (design system), then the three pages, then navigation.

---

## Step 1. Load the data

1. **Get Data > Text/CSV**, load these 5 files from `data/clean/`:
   `dim_date`, `dim_channel`, `dim_customers`, `fact_orders`, `fact_ad_spend`.
   The other files (`dim_products`, `fact_order_lines`, `fact_returns`, `data_quality_log`) are used by Python and SQL. You don't need them in this report.
2. In **Power Query (Transform data)**, set the types:

   | Table | Column | Type |
   |---|---|---|
   | all | `date`, `month_start`, `order_date`, `first_order_date`, `cohort_month` | Date |
   | `fact_orders` | `gross_sales`, `discount`, `net_sales`, `refunds`, `net_revenue`, `shipping_charged`, `cogs`, `shipping_cost`, `payment_fees`, `contribution_margin` | Fixed decimal number |
   | `fact_ad_spend` | `spend` | Fixed decimal number |
   | `dim_customers` | `lifetime_cm` | Fixed decimal number |
   | all | `year`, `month_no`, `order_seq`, `is_first_order`, `months_since_first`, `units`, `cohort_year`, `months_observed`, `total_orders`, `is_paid`, `channel_order`, `clicks`, `imputed`, `shipping_cost_imputed`, `is_repeat_customer` | Whole number |
   | everything else | | Text |

   > ⚠️ `cohort_year` and `year` must be **Whole number**, not Date. `cohort_label` (e.g. `2024-01`) stays **Text**: it's the row label of the cohort matrix.
3. Still in Power Query, select `fact_orders` > **Add Column > Custom Column**: name `month_label`, formula `"M" & Text.From([months_since_first])`, type Text. It gives the cohort matrix readable headers (`M0`, `M1` … `M12`).
4. **Close & Apply**.
5. Select `dim_date` > **Table tools > Mark as date table** > `date`. (Needed for `SAMEPERIODLASTYEAR`.)
6. Sort columns (*Column tools > Sort by column*):
   - `dim_date[month_name]` by `month_no`
   - `dim_date[month_label]` by `month_start`
   - `dim_channel[channel]` by `channel_order`
   - `fact_orders[month_label]` by `months_since_first`
7. Set `dim_date[year]` and `dim_customers[cohort_year]` to **Summarization: Don't summarize**.
8. *File > Options and settings > Options > Current file > Data load*: turn off **Auto date/time**. Otherwise Power BI adds a Year/Quarter/Month/Day hierarchy to every date column.

## Step 2. Relationships (Model view)

All relationships are **one-to-many, single direction**, from the "one" side to the "many" side.

| From (one side) | To (many side) | Active |
|---|---|---|
| `dim_date[date]` | `fact_orders[order_date]` | Yes |
| `dim_date[date]` | `fact_ad_spend[date]` | Yes |
| `dim_channel[channel]` | `dim_customers[acquisition_channel]` | Yes |
| `dim_channel[channel]` | `fact_ad_spend[channel]` | Yes |
| `dim_customers[customer_id]` | `fact_orders[customer_id]` | Yes |

Delete any relationship Power BI created on its own (for example `fact_orders[acquisition_channel]` to `dim_channel`). There must be **only one path** from `dim_channel` to `fact_orders`: through `dim_customers`.

> **Why the channel goes through the customer.** Every order is credited to the channel that *won the customer*, not to the channel of that order. A customer won by TikTok who later reorders from an email is still a TikTok customer. That is the only way to compare what a channel costs (CAC) with what its customers earn later (LTV). The Python and SQL use the same rule.

Hide the key and helper columns in report view (right-click > *Hide in report view*): `fact_orders[customer_id]`, `fact_orders[order_id]`, `fact_orders[acquisition_channel]`, `fact_orders[order_channel]`, `fact_ad_spend[channel]`, `fact_ad_spend[date]`, `dim_customers[acquisition_channel]`, `dim_channel[channel_color]`. Leave `fact_orders[months_since_first]` visible: the cohort visuals use it.

## Step 3. Helper tables

> ⚠️ Create each table with **Modeling > New table**, not New measure. Pasting a table formula into a measure gives *"The expression refers to multiple columns…"*.

```dax
_Measures = { BLANK () }
```
Create every measure in this table, then hide its single column. It becomes the measure folder at the top of the Data pane.

```dax
Month Offset = SELECTCOLUMNS ( GENERATESERIES ( 0, 12, 1 ), "Month", [Value] )
```
The x-axis of the LTV curves: months since the first order, 0 = the first-order month. Leave it **unrelated** to the other tables (a disconnected table).

```dax
Attention Items =
DATATABLE (
    "Item", STRING, "Order", INTEGER,
    {
        { "TikTok Ads profit after marketing", 1 },
        { "Profit after marketing, % of revenue", 2 },
        { "Meta Ads CAC vs last year", 3 },
        { "Blended paid CAC vs last year", 4 },
        { "New customers on WELCOME30", 5 }
    }
)
```
Sort `Attention Items[Item]` by `Order`. Leave it unrelated.

## Step 4. Measures

Create them in `_Measures`, in this order (later measures use earlier ones). Name every variable with a leading underscore (`_item`, `_v`): words like `ITEM` are reserved in DAX and break a measure when used as a variable name. Use **Display folder** (*Model view > Properties*) to group them as below. Formats are given after each folder.

### Folder: 1 Base

```dax
Net Revenue = SUM ( fact_orders[net_revenue] )
Contribution Margin = SUM ( fact_orders[contribution_margin] )
Ad Spend = SUM ( fact_ad_spend[spend] )
Profit After Marketing = [Contribution Margin] - [Ad Spend]
CM % = DIVIDE ( [Contribution Margin], [Net Revenue] )
PAM % = DIVIDE ( [Profit After Marketing], [Net Revenue] )
Ad Spend % of Revenue = DIVIDE ( [Ad Spend], [Net Revenue] )
Orders = COUNTROWS ( fact_orders )
AOV = DIVIDE ( SUM ( fact_orders[net_sales] ), [Orders] )
```
Formats: money measures `$#,0`; `%` measures `0.0%`; `AOV` `$#,0.00`.

> **Contribution margin** = net revenue + shipping charged - cost of goods - shipping cost - payment fees. It is already calculated per order in the data, so a simple `SUM` is correct. **Profit after marketing** subtracts ad spend: it is the number that tells you if growth is profitable.

### Folder: 2 Customers and CAC

```dax
New Customers =
CALCULATE ( DISTINCTCOUNT ( fact_orders[customer_id] ), fact_orders[is_first_order] = 1 )

New Paid Customers = CALCULATE ( [New Customers], dim_channel[is_paid] = 1 )

Returning Customers =
CALCULATE ( DISTINCTCOUNT ( fact_orders[customer_id] ), fact_orders[is_first_order] = 0 )

-- spend in the period / customers won by paid channels in the period
-- (per channel this is that channel's CAC; on a total it is the blended paid CAC)
CAC = DIVIDE ( [Ad Spend], [New Paid Customers] )
```
Formats: counts `#,0`; `CAC` `$#,0.00`.

### Folder: 3 Time comparison

```dax
Net Revenue PY = CALCULATE ( [Net Revenue], SAMEPERIODLASTYEAR ( dim_date[date] ) )
Net Revenue YoY % = DIVIDE ( [Net Revenue] - [Net Revenue PY], [Net Revenue PY] )
Ad Spend PY = CALCULATE ( [Ad Spend], SAMEPERIODLASTYEAR ( dim_date[date] ) )
Ad Spend YoY % = DIVIDE ( [Ad Spend] - [Ad Spend PY], [Ad Spend PY] )
PAM PY = CALCULATE ( [Profit After Marketing], SAMEPERIODLASTYEAR ( dim_date[date] ) )
PAM YoY % = DIVIDE ( [Profit After Marketing] - [PAM PY], [PAM PY] )
PAM % PY = CALCULATE ( [PAM %], SAMEPERIODLASTYEAR ( dim_date[date] ) )
PAM % Change pts = ( [PAM %] - [PAM % PY] ) * 100
CAC PY = CALCULATE ( [CAC], SAMEPERIODLASTYEAR ( dim_date[date] ) )
CAC YoY % = DIVIDE ( [CAC] - [CAC PY], [CAC PY] )
```
Formats: `YoY %` measures `+0.0%;-0.0%;0.0%`; `PAM % Change pts` `+0.0;-0.0`.

> `DIVIDE ( x - PY, PY )` returns blank when there is no prior year (2023), instead of -100%.

### Folder: 4 Cohorts and LTV

LTV here = **contribution margin per customer**, not revenue. A customer who spends a lot but only buys with 30% off and returns half of it is worth less than their revenue says.

```dax
-- cumulative margin per customer from month 0 to month n (n = Month Offset on the axis)
-- customers = those whose FIRST order is in the current filter (year, channel...)
-- only customers observed for at least n+1 months count, so young cohorts don't drag the curve down
Cumulative LTV =
VAR n = SELECTEDVALUE ( 'Month Offset'[Month] )
VAR NewCust =
    CALCULATETABLE ( VALUES ( fact_orders[customer_id] ), fact_orders[is_first_order] = 1 )
VAR Eligible =
    CALCULATETABLE (
        VALUES ( dim_customers[customer_id] ),
        TREATAS ( NewCust, dim_customers[customer_id] ),
        dim_customers[months_observed] >= n + 1
    )
VAR CM =
    CALCULATE (
        SUM ( fact_orders[contribution_margin] ),
        REMOVEFILTERS ( dim_date ),                 -- later orders fall in later years: keep them
        TREATAS ( Eligible, dim_customers[customer_id] ),
        fact_orders[months_since_first] <= n
    )
RETURN
    IF ( NOT ISBLANK ( n ), DIVIDE ( CM, COUNTROWS ( Eligible ) ) )

-- LTV in the customer's first 3 / 6 / 12 months = month offsets 0-2 / 0-5 / 0-11
LTV 3m = CALCULATE ( [Cumulative LTV], 'Month Offset'[Month] = 2 )
LTV 6m = CALCULATE ( [Cumulative LTV], 'Month Offset'[Month] = 5 )

-- share of the selected new customers that already have 12 months of history
Eligible Share 12m =
VAR NewCust =
    CALCULATETABLE ( VALUES ( fact_orders[customer_id] ), fact_orders[is_first_order] = 1 )
VAR Elig =
    CALCULATE ( COUNTROWS ( dim_customers ), TREATAS ( NewCust, dim_customers[customer_id] ), dim_customers[months_observed] >= 12 )
RETURN DIVIDE ( Elig, COUNTROWS ( NewCust ) )

-- only shown when at least half the customers have 12 months of history (otherwise "too early")
LTV 12m =
IF ( [Eligible Share 12m] >= 0.5, CALCULATE ( [Cumulative LTV], 'Month Offset'[Month] = 11 ) )

LTV 12m Label = IF ( ISBLANK ( [LTV 12m] ), "too early", FORMAT ( [LTV 12m], "$#,0.00" ) )

LTV12 to CAC =
IF ( ISINSCOPE ( dim_channel[channel] ), DIVIDE ( [LTV 12m], [CAC] ) )

-- months until cumulative LTV covers CAC; the first-order month counts as month 1
Payback Months =
VAR cac = [CAC]
VAR Curve =
    ADDCOLUMNS (
        FILTER ( ALL ( 'Month Offset'[Month] ), 'Month Offset'[Month] <= 11 ),
        "@ltv", [Cumulative LTV]
    )
VAR FirstMonth = MINX ( FILTER ( Curve, [@ltv] >= cac ), 'Month Offset'[Month] )
RETURN
    IF ( ISINSCOPE ( dim_channel[channel] ) && NOT ISBLANK ( cac ) && NOT ISBLANK ( FirstMonth ), FirstMonth + 1 )

Payback Label =
SWITCH (
    TRUE (),
    NOT ISINSCOPE ( dim_channel[channel] ), "",
    ISBLANK ( [CAC] ), "–",
    ISBLANK ( [Payback Months] ), "Not in 12m",
    FORMAT ( [Payback Months], "0" ) & " mo"
)

Payback Color =
SWITCH (
    TRUE (),
    ISBLANK ( [CAC] ), "#737373",
    ISBLANK ( [Payback Months] ), "#EF4444",
    [Payback Months] <= 6, "#22C55E",
    "#F97316"
)
```
Formats: `LTV` measures `$#,0.00`; `LTV12 to CAC` `0.00"x"`; `Eligible Share 12m` `0%`.

> **How `Cumulative LTV` works, step by step.**
> 1. `NewCust` = customers whose first order is inside the current filters. On the Channels page with Year = 2025 and the Meta Ads row, that's the 8,051 customers Meta won in 2025.
> 2. `Eligible` keeps only those observed for at least n+1 months. For month 11, a customer who joined in November 2025 hasn't had 12 months yet, so they are left out instead of counting as zero.
> 3. `CM` adds up their margin from month 0 to month n. `REMOVEFILTERS ( dim_date )` matters: a 2024 customer's month-11 order may be in 2025, and the Year slicer must not cut it off.
>
> **How `Payback Months` works.** `ADDCOLUMNS` builds the LTV curve for months 0-11 as a small table. `CALCULATE` isn't needed around `[Cumulative LTV]` because calling a measure inside `ADDCOLUMNS` already filters to that row's month (context transition). `MINX` then takes the first month where the curve reaches CAC.

### Folder: 5 Retention

```dax
-- share of a cohort that orders in month n (n = months_since_first on the axis/columns)
-- denominator = cohort customers observed long enough to have a month n
Retention % =
VAR _n = SELECTEDVALUE ( fact_orders[months_since_first] )
VAR _active = DISTINCTCOUNT ( fact_orders[customer_id] )
VAR _eligible =
    CALCULATE (
        DISTINCTCOUNT ( fact_orders[customer_id] ),
        REMOVEFILTERS ( fact_orders[month_label] ),   -- the M1/M2 column filter must go, or month 0 is never found
        fact_orders[months_since_first] = 0,
        dim_customers[months_observed] >= _n + 1
    )
RETURN
    IF ( NOT ISBLANK ( _n ), DIVIDE ( _active, _eligible ) )

Month-1 Retention = CALCULATE ( [Retention %], fact_orders[months_since_first] = 1 )

Eligible Customers 12m =
CALCULATE ( COUNTROWS ( dim_customers ), dim_customers[months_observed] >= 12 )

-- customers observed 12+ months who placed a 2nd order within their first 12 months (months 0-11)
Repeat Rate 12m =
VAR Elig =
    CALCULATETABLE ( VALUES ( dim_customers[customer_id] ), dim_customers[months_observed] >= 12 )
VAR Repeaters =
    CALCULATE (
        DISTINCTCOUNT ( fact_orders[customer_id] ),
        fact_orders[order_seq] >= 2,
        fact_orders[months_since_first] <= 11,
        KEEPFILTERS ( Elig )
    )
RETURN DIVIDE ( Repeaters, COUNTROWS ( Elig ) )

Customers in Selection = COUNTROWS ( dim_customers )

Retention Cell Color =
VAR v = [Retention %]
RETURN
SWITCH (
    TRUE (),
    ISBLANK ( v ), "#0A0A0A",
    v >= 0.999, "#1F2937",       -- month 0 is always 100%: neutral grey
    v >= 0.09, "#16A34A",
    v >= 0.07, "#15803D",
    v >= 0.05, "#166534",
    v >= 0.03, "#14532D",
    "#0F2E1A"
)
```
Formats: `Retention %`, `Month-1 Retention`, `Repeat Rate 12m` `0.0%`; counts `#,0`.

> **Why the denominator is "eligible" customers.** On the retention curve, month 12 can only be measured for customers who joined at least 13 months before the data ends. Dividing by *all* customers would show a fake drop at the end of the curve.

### Folder: 6 Visual helpers

```dax
Attention Value =
SWITCH (
    SELECTEDVALUE ( 'Attention Items'[Item] ),
    "TikTok Ads profit after marketing", CALCULATE ( [Profit After Marketing], dim_channel[channel] = "TikTok Ads" ),
    "Profit after marketing, % of revenue", [PAM %],
    "Meta Ads CAC vs last year", CALCULATE ( [CAC YoY %], dim_channel[channel] = "Meta Ads" ),
    "Blended paid CAC vs last year", [CAC YoY %],
    "New customers on WELCOME30",
        DIVIDE ( CALCULATE ( [New Customers], dim_customers[first_discount_code] = "WELCOME30" ), [New Customers] )
)

Attention Display =
VAR _item = SELECTEDVALUE ( 'Attention Items'[Item] )
VAR _v = [Attention Value]
RETURN
SWITCH (
    _item,
    "TikTok Ads profit after marketing", IF ( _v < 0, "-", "" ) & "$" & FORMAT ( ABS ( _v ) / 1000, "#,0" ) & "K",
    "Profit after marketing, % of revenue", FORMAT ( _v, "0.0%" ) & " (" & FORMAT ( [PAM % Change pts], "+0.0;-0.0" ) & " pts)",
    "New customers on WELCOME30", FORMAT ( _v, "0.0%" ),
    FORMAT ( _v, "+0.0%;-0.0%" )
)

Attention Status =
VAR _item = SELECTEDVALUE ( 'Attention Items'[Item] )
VAR _v = [Attention Value]
RETURN
SWITCH (
    TRUE (),
    _item = "TikTok Ads profit after marketing", IF ( _v < 0, "Critical", "OK" ),
    _item = "Profit after marketing, % of revenue", IF ( [PAM % Change pts] <= -3, "Critical", IF ( [PAM % Change pts] < 0, "Review", "OK" ) ),
    _item = "New customers on WELCOME30", IF ( _v > 0.20, "Review", "OK" ),
    IF ( _v > 0.10, "Review", "OK" )      -- the two CAC rows: more than 10% dearer than last year
)

-- status pill drawn as a small image (set Data category = Image URL, see Step 6.5)
SVG Attention Pill =
VAR _s = [Attention Status]
VAR fg = SWITCH ( _s, "Critical", "%23F87171", "Review", "%23FB923C", "%234ADE80" )
VAR bg = SWITCH ( _s, "Critical", "%233F1414", "Review", "%233B2410", "%23052E16" )
VAR bd = SWITCH ( _s, "Critical", "%237F1D1D", "Review", "%237C2D12", "%23166534" )
RETURN
"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='72' height='22'>" &
"<rect x='0.5' y='0.5' width='71' height='21' rx='10.5' fill='" & bg & "' stroke='" & bd & "'/>" &
"<text x='36' y='15' text-anchor='middle' font-family='Segoe UI' font-size='11' font-weight='600' fill='" & fg & "'>" & _s & "</text></svg>"

-- reference labels for the KPI cards
Revenue YoY Label = FORMAT ( [Net Revenue YoY %], "+0.0%;-0.0%" ) & " vs PY"
CM Label = FORMAT ( [CM %], "0.0%" ) & " of revenue"
Ad Spend YoY Label = FORMAT ( [Ad Spend YoY %], "+0.0%;-0.0%" ) & " vs PY"
PAM Label = FORMAT ( [PAM YoY %], "+0.0%;-0.0%" ) & " vs PY · " & FORMAT ( [PAM %], "0.0%" ) & " of revenue"
CAC YoY Label = FORMAT ( [CAC YoY %], "+0.0%;-0.0%" ) & " vs PY"
Good Color = "#22C55E"
Bad Color = "#EF4444"
Warn Color = "#F97316"
Muted Color = "#A3A3A3"
PAM Value Color = IF ( [Profit After Marketing] < 0, "#EF4444", "#22C55E" )
CAC Change Color = IF ( [CAC YoY %] > 0.10, "#EF4444", "#A3A3A3" )
```

After creating `SVG Attention Pill`: select it > **Measure tools > Data category > Image URL**.

## Step 5. Design system

1. **View > Themes > Browse for themes** > `powerbi/store_black_theme.json`. It sets the black canvas, dark cards and the channel colours.
2. **Canvas:** *Format page > Canvas settings*: 1280 x 720 (Custom). *Canvas background*: `#000000`, transparency 0%. *Wallpaper*: `#000000`.
3. **Card style** (every visual): *Format > General > Effects*: Background `#0A0A0A`; Visual border on, `#262626`, rounded corners **12 px**; Shadow off. Padding 14 px.
4. **Channel colours:** in every chart that uses `dim_channel[channel]`, set *Format > Columns/Lines > Colors*: Meta Ads `#3B82F6`, Google Ads `#22C55E`, TikTok Ads `#F97316`, Email/Organic `#A78BFA`. (They are also in `dim_channel[channel_color]`.)
5. **Text:** titles Segoe UI Semibold 11 pt `#FAFAFA`; axis labels Segoe UI 9 pt `#737373`; gridlines `#1F1F1F`.
6. **Status colours:** good `#22C55E`, warning `#F97316`, bad `#EF4444`, muted `#A3A3A3`.

### The header (copy it to every page)

| Element | Visual | x | y | w | h | Settings |
|---|---|---|---|---|---|---|
| Header card | Shape > Rectangle (rounded 12) | 16 | 12 | 1248 | 60 | Fill `#0A0A0A`, border `#262626` |
| Title | Text box | 28 | 18 | 520 | 28 | `BRAMBLE & CO. │ STORE PROFIT & RETENTION`, Segoe UI Bold 13 pt |
| Subtitle | Text box | 28 | 42 | 520 | 22 | `Simulated data · Jan 2023 - Dec 2025`, 9 pt `#737373` |
| Navigation | Page navigator (Insert > Buttons > Navigator) | 960 | 22 | 296 | 40 | see Step 9 |

Build the header on page 1, then select all four, copy, and paste them on the other pages (they keep their positions).

---

## Step 6. Page 1: Overview

![Overview](mockups/page1_overview.png)

### 6.1 Year slicer
*Slicer* at **x 16, y 82, w 120, h 34**. Field `dim_date[year]`. *Slicer settings > Style*: Dropdown; *Single select* on. Select **2025**. Header off; background `#0A0A0A`, border `#262626`, rounded 8.

### 6.2 KPI cards (5)
Use the **Card (new)** visual, one per KPI, **y 126, w 240, h 100**:

| x | Title | Value | Reference label (fx colour) |
|---|---|---|---|
| 16 | Net revenue | `[Net Revenue]` | `[Revenue YoY Label]` (`[Good Color]`) |
| 268 | Contribution margin | `[Contribution Margin]` | `[CM Label]` (`[Muted Color]`) |
| 520 | Ad spend | `[Ad Spend]` | `[Ad Spend YoY Label]` (`[Bad Color]`) |
| 772 | Profit after marketing | `[Profit After Marketing]` | `[PAM Label]` (`[Warn Color]`) |
| 1024 | Blended paid CAC | `[CAC]` | `[CAC YoY Label]` (`[CAC Change Color]`) |

Card settings: *Callout value* Segoe UI Bold 28 pt `#FAFAFA`, display units Auto (`$2.44M`), CAC with 2 decimals. *Category label* off; *Title* on, 10 pt `#A3A3A3`, left aligned. *Reference labels > Add* the label measure, *Layout*: below value, *Detail font colour* `fx` > Field value > the colour measure.

### 6.3 Revenue vs profit after marketing, by month
*Line and clustered column chart*, **x 16, y 238, w 776, h 244**.
- X-axis: `dim_date[month_name]`
- Column y-axis: `[Net Revenue]` (colour `#3B82F6`)
- Line y-axis: `[Profit After Marketing]` (colour `#22C55E`, markers on)
- *Secondary y-axis*: **off**, so both share one $ scale (that is the point: the gap between them).
- Title: `Revenue vs profit after marketing, by month`. Legend top left.

### 6.4 Profit after marketing by channel
*Clustered bar chart*, **x 804, y 238, w 460, h 244**.
- Y-axis: `dim_channel[channel]` (sort by `channel_order`: *More options > Sort axis*)
- X-axis: `[Profit After Marketing]`
- *Bars > Colors > fx*: Field value `[PAM Value Color]` (TikTok shows red).
- Data labels on, display units Thousands.
- Subtitle: `Margin from each channel's customers (all years) minus the channel's ad spend`.

### 6.5 New vs returning customers, by month
*Stacked column chart*, **x 16, y 494, w 612, h 210**.
- X-axis `dim_date[month_name]`, y-axis `[New Customers]` (`#3B82F6`) and `[Returning Customers]` (`#A78BFA`).

### 6.6 Management attention
*Table*, **x 640, y 494, w 624, h 210**.
- Columns: `Attention Items[Item]`, `[Attention Display]`, `[SVG Attention Pill]`.
- *Format > Image size*: height 22, width 72.
- Column headers off, grid off except a `#1A1A1A` horizontal line; row padding 6; values 10 pt; `[Attention Display]` colour `#A3A3A3`, right aligned.
- Title: `Management attention`.

> Expected rows for 2025: TikTok -$207K **Critical** · 16.8% (-7.8 pts) **Critical** · +21.6% **Review** · +18.5% **Review** · 31.7% **Review**.

---

## Step 7. Page 2: Channels

![Channels](mockups/page2_channels.png)

### 7.1 Year slicer
Copy the slicer from page 1 (**x 16, y 82, w 120, h 34**). When asked, choose **Sync** so both pages use the same year.

> On this page the Year slicer means "customers **won** in that year": CAC uses that year's spend and new customers, and LTV follows those customers forward, even into the next year.

### 7.2 Channel scorecard
*Table*, **x 16, y 126, w 1248, h 222**. Columns in this order:

| Column | Field | Format / conditional formatting |
|---|---|---|
| Channel | `dim_channel[channel]` | bold |
| Ad spend | `[Ad Spend]` | `$#,0` |
| New customers | `[New Customers]` | `#,0` |
| CAC | `[CAC]` | `$#,0.00` |
| CAC vs PY | `[CAC YoY %]` | font colour fx `[CAC Change Color]` |
| LTV 3m | `[LTV 3m]` | `$#,0.00` |
| LTV 6m | `[LTV 6m]` | `$#,0.00` |
| LTV 12m | `[LTV 12m Label]` | right aligned |
| LTV12 : CAC | `[LTV12 to CAC]` | `0.00"x"` |
| Payback | `[Payback Label]` | font colour fx `[Payback Color]`, bold |
| Profit after mkt | `[Profit After Marketing]` | font colour fx `[PAM Value Color]`, bold |

- Totals on (the total row shows the blended paid CAC and total profit after marketing; payback and LTV:CAC are blank on the total by design).
- *Values*: 10 pt; *Column headers*: 9 pt `#737373`, no background; *Grid*: horizontal `#1A1A1A`, vertical off; row padding 6.
- Rename the columns in the *Columns* well (double-click) to the names in the first column above.
- Footnote text box under it: `LTV = contribution margin per customer in their first 3 / 6 / 12 months. Payback = months until LTV covers CAC (first-order month = 1).`

> Expected for 2025: Meta $39.72 / 11 mo · Google $40.64 / 3 mo · TikTok $35.82 / Not in 12m · LTV 12m "too early" (2025 customers don't have 12 months yet). Switch the slicer to **2024** to see LTV 12m: Meta $41.19 (1.26x), Google $65.04 (1.71x), TikTok $16.20 (0.73x).

### 7.3 CAC by month
*Line chart*, **x 16, y 360, w 612, h 344**.
- X-axis `dim_date[month_start]` (type **Continuous**, format `MMM yy`), y-axis `[CAC]`, legend `dim_channel[channel]`.
- Filter on this visual: `dim_channel[is_paid]` = 1.
- **Make it ignore the Year slicer:** select the slicer > *Format > Edit interactions* > click the **None** icon on this chart. It then shows all 36 months, which is the trend you want to see.
- Title: `CAC by month, all years`.

### 7.4 Does a customer pay back its CAC?
*Line chart* with small multiples, **x 640, y 360, w 624, h 344**.
- X-axis: `'Month Offset'[Month]` (type **Categorical**)
- Y-axis: `[Cumulative LTV]` and `[CAC]`
- **Small multiples:** `dim_channel[channel]`; *Small multiples > Layout*: 1 row x 3 columns.
- Filter on this visual: `dim_channel[is_paid]` = 1.
- Line colours: `Cumulative LTV` `#FAFAFA` (or the channel colour), `CAC` `#EF4444` with *Line style* dashed.
- Y-axis start 0, end 80.
- Title: `Does a customer pay back its CAC?`

> Where the white line crosses the red dashed line is the payback month. TikTok's line never reaches it.

> **Why no CAC-vs-LTV scatter:** with three paid channels a scatter has three dots; the scorecard and these curves show the same comparison more clearly.

---

## Step 8. Page 3: Retention

![Retention](mockups/page3_retention.png)

This page is filtered by **customer cohort**, not by order date. Don't put a `dim_date` slicer here: it would hide the later orders of a cohort and break the retention maths.

### 8.1 Slicers (dropdown, header off, rounded 8)

| Slicer | Field | x | y | w | h | Default |
|---|---|---|---|---|---|---|
| Cohort year | `dim_customers[cohort_year]` | 16 | 82 | 150 | 34 | 2024 (single select) |
| Channel | `dim_channel[channel]` | 178 | 82 | 150 | 34 | All (multi select) |
| First discount code | `dim_customers[first_discount_code]` | 340 | 82 | 200 | 34 | All |

> Default to **2024**: every 2024 customer has at least 12 months of history, so the whole matrix is filled.

### 8.2 KPI cards (Card (new), x 16, w 300, h 112)

| y | Title | Value | Reference label (text) |
|---|---|---|---|
| 126 | Month-1 retention | `[Month-1 Retention]` | `share of customers who order again the month after joining` |
| 250 | 12-month repeat rate | `[Repeat Rate 12m]` | `placed a 2nd order within their first 12 months` |
| 374 | Customers in selection | `[Customers in Selection]` | `first order in the selected cohort year` |

### 8.3 Cohort retention matrix
*Matrix*, **x 328, y 126, w 936, h 360**.
- Rows: `dim_customers[cohort_label]`
- Columns: `fact_orders[month_label]` (sorted by `months_since_first`, so M10 comes after M9, not after M1)
- Values: `[Retention %]`
- Filter on this visual: `fact_orders[months_since_first]` **is less than or equal to** 12.
- *Row subtotals* off, *Column subtotals* off.
- *Cell elements > Background color > fx*: Field value `[Retention Cell Color]`. Font colour `#FAFAFA`, 9 pt, centred.
- *Column headers*: 9 pt `#737373`, centred.
- Grid: white space between cells: *Grid > Horizontal/Vertical gridlines* colour `#000000`, width 2.
- Use **only** `[Retention %]` as the value. (A second value such as `[Customers in Selection]` repeats under every month column.)
- ⚠️ If the Rows well shows `cohort_label` with *Year / Quarter / Month / Day* under it, Power BI has turned the column into a date. Fix it in Power Query (Step 1.2: `cohort_label` = **Text**), or at least click the arrow next to the field in the Rows well and choose `cohort_label` instead of *Date Hierarchy*.
- Title: `Cohort retention: share of each month's new customers who order in month n`.

### 8.4 Retention curve by channel
*Line chart*, **x 16, y 498, w 612, h 206**.
- X-axis `fact_orders[month_label]`, y-axis `[Retention %]`, legend `dim_channel[channel]`.
- Filter on this visual: `months_since_first` between 1 and 12 (*Advanced filtering*: greater than or equal to 1 **and** less than or equal to 12).
- Y-axis 0% to 16%.

### 8.5 12-month repeat rate by first-order discount code
*Clustered column chart*, **x 640, y 498, w 624, h 206**.
- X-axis `dim_customers[first_discount_code]`, y-axis `[Repeat Rate 12m]`, legend `dim_channel[channel]`.
- Filters on this visual: `first_discount_code` is `(none)`, `FREESHIP`, `WELCOME15`, `WELCOME30`; and `[Eligible Customers 12m]` **is greater than or equal to** 100 (hides groups too small to trust).
- Sort the x-axis alphabetically.
- Title: `12-month repeat rate by first-order discount code, within each channel`.

> **Read it within a channel.** WELCOME30 looks terrible overall partly because most WELCOME30 customers come from TikTok, which retains poorly whatever the code. Comparing bars of the **same colour** removes that mix effect: within Meta Ads (2024 customers), WELCOME30 customers reordered 29.3% vs 40.8% for WELCOME15.

---

## Step 9. Navigation

1. **Insert > Buttons > Navigator > Page navigator**. Place it at **x 960, y 22, w 296, h 40** (inside the header).
2. *Format > Shape*: Pill, rounded 20. *Style > Default*: fill `#0A0A0A`, border `#262626`, text `#A3A3A3` 10 pt. *Style > Selected*: fill `#FAFAFA`, text `#000000` bold. *Style > On hover*: fill `#1F1F1F`.
3. *Grid layout*: padding 8 px.
4. Copy it to all three pages. Rename the pages exactly `Overview`, `Channels`, `Retention` (the navigator uses the page names).
5. In Power BI Desktop, hold **Ctrl** and click to follow a button.

## Step 10. Check values (the numbers must match exactly)

Every value below comes from `outputs/tables/` (Python) and is reproduced by `sql/05_channels.sql`. If a number is off, the cause is almost always a relationship or a data type (see Step 11).

**Overview, Year = 2025**

| Measure | Expected |
|---|---|
| Net Revenue | $2,443,470 |
| Contribution Margin | $1,181,999.80 (48.4% of revenue) |
| Ad Spend | $771,299.75 (+90.0% vs PY) |
| Profit After Marketing | $410,700.05 (+1.8% vs PY, 16.8% of revenue) |
| Net Revenue YoY % | +48.8% |
| CAC (blended paid) | $38.01 (2024: $32.07, +18.5%) |
| New Customers | 24,047 (paid: 20,290) |
| Profit after marketing by channel | Meta $139,103 · Google $167,766 · TikTok -$206,612 · Email/Organic $310,442 |

**Channels**

| Year | Channel | CAC | LTV 3m | LTV 6m | LTV 12m | LTV12 : CAC | Payback |
|---|---|---|---|---|---|---|---|
| 2024 | Meta Ads | $32.67 | $29.82 | $34.44 | $41.19 | 1.26x | 5 mo |
| 2024 | Google Ads | $38.11 | $44.06 | $52.28 | $65.04 | 1.71x | 2 mo |
| 2024 | TikTok Ads | $22.14 | $12.61 | $14.15 | $16.20 | 0.73x | Not in 12m |
| 2024 | Email/Organic | – | $37.63 | $45.27 | $56.56 | – | – |
| 2025 | Meta Ads | $39.72 | $30.57 | $34.82 | too early | – | 11 mo |
| 2025 | Google Ads | $40.64 | $43.18 | $51.97 | too early | – | 3 mo |
| 2025 | TikTok Ads | $35.82 | $11.98 | $13.25 | too early | – | Not in 12m |

**Retention, Cohort year = 2024, all channels and codes**

| Measure | Expected |
|---|---|
| Month-1 Retention | 8.7% |
| Repeat Rate 12m | 43.8% |
| Customers in Selection | 16,072 |
| Month 1 by channel | Meta 7.4% · Google 11.7% · TikTok 2.7% · Email/Organic 12.6% |
| Meta Ads, Repeat Rate 12m by code | (none) 43.5% · WELCOME15 40.8% · WELCOME30 29.3% |

## Step 11. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Channel totals are the same on every row | `dim_channel` isn't connected to `dim_customers`, or the arrow points the wrong way | Step 2: `dim_channel[channel]` (one) → `dim_customers[acquisition_channel]` (many) |
| "Ambiguous path" error when creating a relationship | Power BI added `fact_orders[acquisition_channel]` → `dim_channel` | Delete it. The channel reaches `fact_orders` only through `dim_customers` |
| `CAC PY` and `YoY %` are blank | `dim_date` not marked as a date table | Step 1.5 |
| LTV values are too low in 2025 | `REMOVEFILTERS ( dim_date )` missing in `Cumulative LTV` | Copy the measure again exactly |
| Retention curve drops sharply at the end | `Retention %` divides by all customers | Use the `Eligible` version above |
| Matrix shows only the M0 column | `Retention %` without `REMOVEFILTERS ( fact_orders[month_label] )` | Use the measure exactly as in Folder 5 |
| Matrix shows numbers above 100% or odd values | `months_since_first` is Text | Change its type to Whole number |
| Matrix columns run M0, M1, M10, M11, M12, M2… | `month_label` not sorted | *Column tools > Sort by column* > `months_since_first` |
| Cohort matrix has empty rows | A `dim_date` slicer is filtering the page | Remove it; use `dim_customers[cohort_year]` |
| Matrix rows show `2024` with Year/Quarter/Month/Day | Power Query auto-detected `cohort_label` (`2024-01`) as a date | Power Query: set `cohort_label` to **Text** (delete the *Changed Type* step for it), Close & Apply, then add the field to Rows again |
| A count shows as `1607200%` | The measure's format is Percentage | Select the measure > *Measure tools > Format*: Whole number |
| `SVG Attention Pill` shows text, not a pill | Data category not set | *Measure tools > Data category > Image URL* |
| `cohort_year` slicer shows a date hierarchy | `cohort_year` typed as Date | Change to Whole number |

## Step 12. Finish

1. Rename the pages `Overview`, `Channels`, `Retention`. Hide nothing else.
2. *File > Options > Current file > Data load*: turn off *Auto date/time* (smaller file, no hidden date tables).
3. Save as `powerbi/Store_Profit_Retention.pbix`.
4. Take one screenshot per page at 1280 x 720 (or export to PDF: *File > Export > Export to PDF*), save them as `docs/dashboard/1_overview.png`, `2_channels.png`, `3_retention.png`, and update the README image links.
