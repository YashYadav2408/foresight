import pandas as pd
import matplotlib.pyplot as plt

sales_daily = pd.read_csv('../data/sales_daily.csv', parse_dates=['date'])
sku_master = pd.read_csv('../data/sku_master.csv')
calendar = pd.read_csv('../data/calendar.csv', parse_dates=['date'])
inventory = pd.read_csv('../data/inventory_snapshots.csv', parse_dates=['date'], dtype={'sku_id': str})

# --- Basic sanity checks across all 4 tables ---
print("=== SALES_DAILY ===")
print(sales_daily.describe())
print("\nZero-sale days per SKU (top 5 most 'dead'):")
zero_days = sales_daily[sales_daily['units_sold'] == 0].groupby('sku_id').size().sort_values(ascending=False)
print(zero_days.head())

print("\n=== TOP MOVERS (by total units sold) ===")
top_movers = sales_daily.groupby('sku_id')['units_sold'].sum().sort_values(ascending=False)
print(top_movers.head(10))

print("\n=== DEAD STOCK (lowest total units sold) ===")
print(top_movers.tail(10))

print("\n=== WEEKLY SEASONALITY (avg units sold by week of year) ===")
merged = sales_daily.merge(calendar[['date', 'week', 'month', 'season']], on='date')
weekly_pattern = merged.groupby('week')['units_sold'].mean()
print(weekly_pattern)

print("\n=== MONTHLY PATTERN ===")
monthly_pattern = merged.groupby('month')['units_sold'].mean()
print(monthly_pattern)


# Fix: ensure sku_id is treated consistently as string everywhere
sales_daily['sku_id'] = sales_daily['sku_id'].astype(str)

# --- Handle SKU 23843 outlier ---
print("\n=== SKU 23843 investigation ===")
outlier_check = sales_daily[sales_daily['sku_id'] == '23843'].sort_values('units_sold', ascending=False)
print(outlier_check.head(5))

# Exclude it going forward for modelling purposes
sales_daily_clean = sales_daily[sales_daily['sku_id'] != '23843'].copy()
print("\nShape before exclusion:", sales_daily.shape)
print("Shape after excluding SKU 23843:", sales_daily_clean.shape)

# --- Pareto check: what % of SKUs drive 80% of revenue? ---
sku_revenue = sales_daily_clean.groupby('sku_id')['revenue'].sum().sort_values(ascending=False)
sku_revenue_cumshare = sku_revenue.cumsum() / sku_revenue.sum()
skus_for_80pct = (sku_revenue_cumshare <= 0.80).sum()
print(f"\n{skus_for_80pct} SKUs (out of {len(sku_revenue)}) drive 80% of revenue "
      f"({skus_for_80pct/len(sku_revenue)*100:.1f}% of SKUs)")

sales_daily_clean.to_csv('../data/sales_daily_clean.csv', index=False)
print("\nSaved sales_daily_clean.csv (excludes outlier SKU)")

# Chart 1: Monthly seasonality
plt.figure(figsize=(10, 5))
monthly_pattern.plot(kind='bar', color='steelblue')
plt.title('Average Daily Units Sold by Month (2009-2011)')
plt.xlabel('Month')
plt.ylabel('Avg Units Sold/Day')
plt.tight_layout()
plt.savefig('../reports/chart1_monthly_seasonality.png')
plt.close()

# Chart 2: Top 10 vs Bottom 10 SKUs
fig, axes = plt.subplots(1, 2, figsize=(14, 5))
top_movers.head(10).plot(kind='barh', ax=axes[0], color='green')
axes[0].set_title('Top 10 SKUs by Units Sold')
axes[0].invert_yaxis()

top_movers.tail(10).plot(kind='barh', ax=axes[1], color='crimson')
axes[1].set_title('Bottom 10 SKUs by Units Sold')
axes[1].invert_yaxis()
plt.tight_layout()
plt.savefig('../reports/chart2_top_vs_bottom_skus.png')
plt.close()

# Chart 3: Revenue concentration (Pareto curve)
plt.figure(figsize=(9, 5))
plt.plot(range(1, len(sku_revenue_cumshare)+1), sku_revenue_cumshare.values * 100)
plt.axhline(80, color='red', linestyle='--', label='80% of revenue')
plt.axvline(skus_for_80pct, color='red', linestyle='--')
plt.title('Revenue Concentration Across SKUs')
plt.xlabel('Number of SKUs (ranked by revenue)')
plt.ylabel('Cumulative % of Revenue')
plt.legend()
plt.tight_layout()
plt.savefig('../reports/chart3_revenue_concentration.png')
plt.close()

print("Charts saved to reports/")