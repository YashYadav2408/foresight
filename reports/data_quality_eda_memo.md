# FORESIGHT — Data Quality & EDA Memo

## 1. Data Source & Scope
Source data: UCI Online Retail II dataset (~1.07M transactions, Dec 2009–Dec 2011,
UK-based online gift-ware retailer). For this exercise, transactions were aggregated
and transformed into the 4-table schema required by the project (sales_daily,
sku_master, calendar, inventory_snapshots), focused on the top 180 SKUs by revenue.

## 2. Data Quality Issues Found & How They Were Handled
- **Cancellations (19,494 invoices)**: Invoices starting with 'C' indicate order
  cancellations, not real sales. Excluded entirely.
- **Negative/zero quantities (22,950 rows)** and **negative/zero prices (6,207 rows)**:
  Data-entry errors or return adjustments. Excluded.
- **Non-product stock codes** (postage, bank charges, manual adjustments): Excluded
  via a known-code filter (POST, BANK CHARGES, etc.)
- **Missing descriptions (4,382 rows)**: Dropped, since product category cannot be
  derived without a description.
- **Outlier SKU (23843)**: This SKU showed 738 of 739 days with zero sales, then a
  single-day spike of 80,995 units (£168K revenue) on the very last day in the
  dataset. This is almost certainly a single bulk/wholesale order rather than organic
  demand, and would badly distort both EDA and forecasting if included. **Excluded
  from all downstream modelling.**

## 3. Fields Synthesized (Not Present in Raw Data)
The raw dataset only contains transaction-level fields (Invoice, StockCode,
Description, Quantity, InvoiceDate, Price, Customer ID, Country). The following
fields were required by the project schema but not present in the source data, and
were synthesized using documented, defensible assumptions:

| Field | Method |
|---|---|
| sales_daily.promo_flag | Flagged when a day's price is >15% below that SKU's median price |
| sku_master.unit_cost | Assumed = 60% of median list price (standard retail margin assumption) |
| sku_master.category/subcategory | Rule-based keyword matching on product description |
| calendar.promo_event | Mapped to known UK retail calendar periods (Black Friday, Christmas run-up, January sales, summer sales) |
| inventory_snapshots (all fields) | Fully simulated using an (s, Q) reorder-point inventory policy, driven by each SKU's real historical demand, with lead times randomly assigned per SKU (5-14 days) |

These are clearly documented so results are interpreted correctly — sales figures
are real historical data; inventory/cost/category figures are simulated for the
purposes of this exercise.

## 4. Key Business Insights

**Insight 1 — Strong, predictable seasonality tied to the Christmas period.**
Average daily units sold rises steadily from September (29.0/day) through a peak in
November (42.4/day), with week 49 (early December) spiking to 76 units/day — over
3x a typical week. This is a highly exploitable pattern for inventory planning:
demand is not noise, it's a repeatable annual cycle. (See Chart 1)

**Insight 2 — Demand is broadly spread across the catalogue, not concentrated in a
handful of hero products.** 117 of 179 SKUs (65%) are needed to reach 80% of
revenue — a much flatter distribution than the classic 80/20 retail rule. This means
forecasting accuracy matters broadly across the catalogue, not just for a few
top-sellers; under-investing in mid-tier SKU forecasts carries real risk. (See Chart 3)

**Insight 3 — A meaningful subset of SKUs are effectively dead stock.** The bottom
10 SKUs each sold under 3,200 units total across 2 years (vs. ~110,000 for the top
mover) — some moving fewer than 2 units/day on average. These are strong candidates
for markdown or discontinuation, freeing up locked capital. (See Chart 2)

## 5. Charts
- `chart1_monthly_seasonality.png` — Average daily units sold by month
- `chart2_top_vs_bottom_skus.png` — Top 10 vs bottom 10 SKUs by volume
- `chart3_revenue_concentration.png` — Revenue concentration (Pareto) curve

## 6. Implications for Modelling
- Seasonal-naive baseline should perform reasonably given the clear monthly cycle —
  this is exactly why it's the right baseline to beat.
- SKU 23843 is excluded from `sales_daily_clean.csv` going forward.
- Given the flat revenue distribution, the forecasting model should be evaluated
  per-SKU or per-category, not just in aggregate, to avoid top-seller performance
  masking poor mid-tier forecasts.