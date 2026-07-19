import pandas as pd
import numpy as np
import joblib

model = joblib.load('../data/final_model.pkl')
model_data = pd.read_csv('../data/model_data.csv', parse_dates=['week_start'])
model_data['category'] = model_data['category'].astype('category')
inventory = pd.read_csv('../data/inventory_snapshots.csv', parse_dates=['date'])
inventory['sku_id'] = inventory['sku_id'].astype(str)
sku_master = pd.read_csv('../data/sku_master.csv')
sku_master['sku_id'] = sku_master['sku_id'].astype(str)

feature_cols = ['lag_1', 'lag_2', 'lag_4', 'lag_52', 'roll_mean_4', 'roll_mean_8',
                 'roll_std_4', 'month', 'week_of_year', 'category']

# --- Get the most recent week per SKU (this is our "current" forecasting point) ---
latest = model_data.sort_values('week_start').groupby('sku_id').tail(1).copy()
latest['forecast_next_week'] = np.clip(model.predict(latest[feature_cols]), 0, None)

# --- Get latest inventory snapshot per SKU ---
latest_inventory = inventory.sort_values('date').groupby('sku_id').tail(1)[
    ['sku_id', 'on_hand_units', 'on_order_units', 'lead_time_days', 'reorder_point']
]

risk = latest.merge(latest_inventory, on='sku_id', how='left')
risk = risk.merge(sku_master[['sku_id', 'list_price', 'unit_cost', 'category']], on='sku_id', how='left', suffixes=('', '_master'))

# --- Risk logic ---
# Stockout risk: forecasted demand for lead-time period exceeds available stock
risk['forecast_during_leadtime'] = risk['forecast_next_week'] * (risk['lead_time_days'] / 7)
risk['available_stock'] = risk['on_hand_units'] + risk['on_order_units']

risk['stockout_risk'] = risk['forecast_during_leadtime'] > risk['available_stock']

# Overstock risk: on-hand stock covers more than 8 weeks of forecasted demand
risk['weeks_of_cover'] = np.where(risk['forecast_next_week'] > 0,
                                    risk['on_hand_units'] / risk['forecast_next_week'],
                                    np.inf)
risk['overstock_risk'] = risk['weeks_of_cover'] > 8

def classify(row):
    if row['stockout_risk']:
        return 'Stockout Risk'
    elif row['overstock_risk']:
        return 'Overstock Risk'
    else:
        return 'Healthy'

risk['risk_status'] = risk.apply(classify, axis=1)

# --- Rupee (here: GBP, since this is UK data) value at stake ---
risk['value_at_risk'] = np.where(
    risk['risk_status'] == 'Stockout Risk',
    (risk['forecast_during_leadtime'] - risk['available_stock']).clip(lower=0) * risk['list_price'],
    np.where(
        risk['risk_status'] == 'Overstock Risk',
        risk['on_hand_units'] * risk['unit_cost'],
        0
    )
)

print("Risk status distribution:\n", risk['risk_status'].value_counts())
print("\nTotal value at risk (GBP):", risk.groupby('risk_status')['value_at_risk'].sum())

output_cols = ['sku_id', 'category', 'forecast_next_week', 'on_hand_units', 'on_order_units',
               'lead_time_days', 'weeks_of_cover', 'risk_status', 'value_at_risk']
risk_output = risk[output_cols].sort_values('value_at_risk', ascending=False)

print("\nTop 10 highest value-at-risk SKUs:")
print(risk_output.head(10).to_string())

risk_output.to_csv('../data/risk_scoring.csv', index=False)
print("\nSaved risk_scoring.csv")