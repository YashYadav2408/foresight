import pandas as pd

df = pd.read_csv(r'D:\Zidio Project\foresight\data\cleaned_transactions.csv', parse_dates=['InvoiceDate'])

# Extract just the date (drop time) for daily aggregation
df['date'] = df['InvoiceDate'].dt.date

# --- Build sales_daily ---
sales_daily = (
    df.groupby(['date', 'StockCode'])
    .agg(
        units_sold=('Quantity', 'sum'),
        revenue=('line_revenue', 'sum'),
        unit_price=('Price', 'mean')   # average price that day, in case price varied
    )
    .reset_index()
    .rename(columns={'StockCode': 'sku_id'})
)

sales_daily['date'] = pd.to_datetime(sales_daily['date'])

print("sales_daily shape:", sales_daily.shape)
print(sales_daily.head(10))
print("\nDate range:", sales_daily['date'].min(), "to", sales_daily['date'].max())

# --- Fill in missing SKU-date combinations with 0 sales ---
# Right now, a SKU only has a row on days it sold something.
# For proper time-series forecasting, we need EVERY sku x every date, with 0 where nothing sold.
all_dates = pd.date_range(sales_daily['date'].min(), sales_daily['date'].max(), freq='D')
all_skus = sales_daily['sku_id'].unique()

full_index = pd.MultiIndex.from_product([all_dates, all_skus], names=['date', 'sku_id'])
sales_daily_full = sales_daily.set_index(['date', 'sku_id']).reindex(full_index).reset_index()

sales_daily_full['units_sold'] = sales_daily_full['units_sold'].fillna(0)
sales_daily_full['revenue'] = sales_daily_full['revenue'].fillna(0)
# For unit_price on zero-sale days, forward-fill then back-fill per SKU (price doesn't disappear, just no sale)
sales_daily_full['unit_price'] = sales_daily_full.groupby('sku_id')['unit_price'].transform(lambda x: x.ffill().bfill())

print("\nFull grid shape (every SKU x every date):", sales_daily_full.shape)
print(sales_daily_full.head())

# --- promo_flag: synthesized ---
# Flag a day as promo if that day's price is notably below the SKU's typical (median) price
sku_median_price = sales_daily_full.groupby('sku_id')['unit_price'].transform('median')
sales_daily_full['promo_flag'] = (sales_daily_full['unit_price'] < 0.85 * sku_median_price).astype(int)

print("\nPromo flag distribution:\n", sales_daily_full['promo_flag'].value_counts())

sales_daily_full.to_csv(r'D:\Zidio Project\foresight\data\sales_daily.csv', index=False)
print("\nSaved to data/sales_daily.csv")