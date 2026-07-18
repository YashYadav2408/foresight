import pandas as pd
import numpy as np
import json

sales = pd.read_csv('../data/sales_daily_clean.csv', parse_dates=['date'])
sales['sku_id'] = sales['sku_id'].astype(str)

# --- Aggregate to weekly level (forecasting is at weekly SKU-level per the brief) ---
sales['week_start'] = sales['date'] - pd.to_timedelta(sales['date'].dt.weekday, unit='D')



weekly = (
    sales.groupby(['sku_id', 'week_start'])
    .agg(units_sold=('units_sold', 'sum'))
    .reset_index()
    .sort_values(['sku_id', 'week_start'])
)

# --- Drop the final partial week (dataset ends mid-week, would distort evaluation) ---
last_full_week_end = weekly['week_start'].max()
print(f"Last week_start in data: {last_full_week_end}")

# Check if the last week actually has 7 days of underlying daily data
last_week_days = sales[sales['date'] >= last_full_week_end]['date'].nunique()
print(f"Days of data in last week: {last_week_days}")

if last_week_days < 7:
    print("Last week is partial - excluding it from evaluation")
    weekly = weekly[weekly['week_start'] < last_full_week_end]

print("Weekly shape:", weekly.shape)
print("Weeks available:", weekly['week_start'].nunique())
print(weekly.head())

# --- WAPE metric definition ---
def wape(actual, predicted):
    """Weighted Absolute Percentage Error - standard for demand forecasting.
    Robust to zero-demand periods (unlike MAPE, which breaks when actual=0)."""
    actual = np.array(actual)
    predicted = np.array(predicted)
    return np.sum(np.abs(actual - predicted)) / np.sum(np.abs(actual))

# --- Seasonal-naive baseline: predict this week = same week, 52 weeks ago ---
weekly['week_number'] = weekly.groupby('sku_id').cumcount()
weekly = weekly.sort_values(['sku_id', 'week_start']).reset_index(drop=True)

# Shift by 52 weeks within each SKU to get "same week last year"
weekly['naive_forecast'] = weekly.groupby('sku_id')['units_sold'].shift(52)

# Where we don't have a year-ago value (first 52 weeks), fall back to that SKU's overall mean
sku_mean = weekly.groupby('sku_id')['units_sold'].transform('mean')
weekly['naive_forecast'] = weekly['naive_forecast'].fillna(sku_mean)

# --- Evaluate baseline on the last 12 weeks (our test period, holding out most recent data) ---
last_date = weekly['week_start'].max()
test_start = last_date - pd.Timedelta(weeks=12)

test = weekly[weekly['week_start'] > test_start].dropna(subset=['naive_forecast'])

baseline_wape = wape(test['units_sold'], test['naive_forecast'])
print(f"\nBaseline (seasonal-naive) WAPE on last 12 weeks: {baseline_wape:.3f}")
print(f"That means baseline forecast error is {baseline_wape*100:.1f}% of total actual demand")

# --- Diagnose: total actual vs predicted per week in the test period ---
weekly_totals = test.groupby('week_start').agg(
    total_actual=('units_sold', 'sum'),
    total_predicted=('naive_forecast', 'sum')
)
weekly_totals['gap_pct'] = (weekly_totals['total_actual'] - weekly_totals['total_predicted']) / weekly_totals['total_actual'] * 100
print("\nWeekly totals: actual vs naive-predicted (test period)")
print(weekly_totals)

# --- Per-SKU WAPE, only for SKUs with actual demand in the test window ---
test_valid = test.groupby('sku_id').filter(lambda g: g['units_sold'].sum() > 0)

per_sku_wape = test_valid.groupby('sku_id').apply(
    lambda g: wape(g['units_sold'], g['naive_forecast']), include_groups=False
).sort_values()

print(f"\nSKUs with zero test-period demand (excluded from per-SKU WAPE): "
      f"{test['sku_id'].nunique() - test_valid['sku_id'].nunique()}")
print("\nBest-forecasted SKUs (lowest WAPE):")
print(per_sku_wape.head(5))
print("\nWorst-forecasted SKUs (highest WAPE):")
print(per_sku_wape.tail(5))
print("\nMedian per-SKU WAPE:", per_sku_wape.median().round(3))

# --- Investigate the worst offender ---
print("\n=== SKU 22502 full weekly history ===")
sku_check = weekly[weekly['sku_id'] == '22502'].sort_values('week_start')
print(sku_check[['week_start', 'units_sold', 'naive_forecast']].to_string())

# --- Year-over-year check: total demand by year for Nov-Dec specifically ---
sales['year'] = sales['date'].dt.year
sales['month'] = sales['date'].dt.month
novdec = sales[sales['month'].isin([11, 12])]
print("\n=== Nov-Dec total units sold, by year ===")
print(novdec.groupby('year')['units_sold'].sum())

baseline_results = {
    'baseline_wape': round(baseline_wape, 4),
    'test_weeks': 12,
    'test_period_start': str(test['week_start'].min()),
    'test_period_end': str(test['week_start'].max()),
    'notes': 'Seasonal-naive (same week last year). Final partial week excluded. '
             'High error driven by ~35% YoY demand decline in Nov-Dec (2010 vs 2011) '
             'and undetected SKU discontinuation (e.g. SKU 22502).'
}
with open('../reports/baseline_results.json', 'w') as f:
    json.dump(baseline_results, f, indent=2)
print("\nBaseline results saved to reports/baseline_results.json")