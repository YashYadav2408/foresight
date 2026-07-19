import pandas as pd
import numpy as np
import lightgbm as lgb

weekly = pd.read_csv('../data/weekly_sales_with_baseline.csv', parse_dates=['week_start'])
weekly['sku_id'] = weekly['sku_id'].astype(str)
sku_master = pd.read_csv('../data/sku_master.csv')
sku_master['sku_id'] = sku_master['sku_id'].astype(str)

weekly = weekly.sort_values(['sku_id', 'week_start']).reset_index(drop=True)

# --- Feature engineering ---
grp = weekly.groupby('sku_id')['units_sold']

# Lag features (last 1, 2, 4, 52 weeks)
for lag in [1, 2, 4, 52]:
    weekly[f'lag_{lag}'] = grp.shift(lag)

# Rolling mean/std (trend signals the naive baseline completely lacks)
weekly['roll_mean_4'] = grp.transform(lambda x: x.shift(1).rolling(4).mean())
weekly['roll_mean_8'] = grp.transform(lambda x: x.shift(1).rolling(8).mean())
weekly['roll_std_4'] = grp.transform(lambda x: x.shift(1).rolling(4).std())

# Calendar features
weekly['month'] = weekly['week_start'].dt.month
weekly['week_of_year'] = weekly['week_start'].dt.isocalendar().week.astype(int)
weekly['year'] = weekly['week_start'].dt.year

# Merge in category (categorical signal)
weekly = weekly.merge(sku_master[['sku_id', 'category']], on='sku_id', how='left')
weekly['category'] = weekly['category'].astype('category')

# Drop rows without enough history for lag_52 (can't feature-engineer the first year)
model_data = weekly.dropna(subset=['lag_52']).copy()
print("Model data shape (after requiring 1 year history):", model_data.shape)

feature_cols = ['lag_1', 'lag_2', 'lag_4', 'lag_52', 'roll_mean_4', 'roll_mean_8',
                 'roll_std_4', 'month', 'week_of_year', 'category']

print("\nFeatures:", feature_cols)
print(model_data[feature_cols + ['units_sold']].head())

model_data.to_csv('../data/model_data.csv', index=False)
print("\nSaved model_data.csv")