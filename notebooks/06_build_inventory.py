import pandas as pd
import numpy as np

sales_daily = pd.read_csv(r'D:\Zidio Project\foresight\data\sales_daily.csv', parse_dates=['date'])

np.random.seed(42)  # reproducibility

skus = sales_daily['sku_id'].unique()

# --- Per-SKU parameters (synthesized, but grounded in that SKU's own demand pattern) ---
sku_stats = sales_daily.groupby('sku_id')['units_sold'].agg(['mean', 'std']).reset_index()
sku_stats['std'] = sku_stats['std'].fillna(0)

# lead_time_days: assume 5-14 days, randomly but consistently assigned per SKU
sku_stats['lead_time_days'] = np.random.randint(5, 15, size=len(sku_stats))

# reorder_point: avg daily demand * lead time * safety factor (1.5)
sku_stats['reorder_point'] = (sku_stats['mean'] * sku_stats['lead_time_days'] * 1.5).round().clip(lower=5)

# reorder_quantity: how much stock gets added when we reorder (covers ~30 days of avg demand)
sku_stats['reorder_qty'] = (sku_stats['mean'] * 30).round().clip(lower=20)

# opening stock: start with ~20 days of average demand on hand
sku_stats['opening_stock'] = (sku_stats['mean'] * 20).round().clip(lower=20)

sku_params = sku_stats.set_index('sku_id')[['lead_time_days', 'reorder_point', 'reorder_qty', 'opening_stock']].to_dict('index')

# --- Simulate day by day, per SKU ---
records = []
dates = sorted(sales_daily['date'].unique())

for sku in skus:
    params = sku_params[sku]
    on_hand = params['opening_stock']
    on_order = 0
    pending_orders = []  # list of (arrival_date_index, qty)

    sku_sales = sales_daily[sales_daily['sku_id'] == sku].set_index('date')['units_sold']

    for i, d in enumerate(dates):
        # receive any orders arriving today
        arrived = [q for (arrival_idx, q) in pending_orders if arrival_idx == i]
        if arrived:
            on_hand += sum(arrived)
            pending_orders = [(a, q) for (a, q) in pending_orders if a != i]

        on_order = sum(q for (a, q) in pending_orders)

        # today's demand
        demand = sku_sales.get(pd.Timestamp(d), 0)
        on_hand = max(on_hand - demand, 0)  # can't go below 0 (real stockouts happen)

        # check reorder trigger
        if on_hand + on_order <= params['reorder_point']:
            arrival_idx = i + params['lead_time_days']
            pending_orders.append((arrival_idx, params['reorder_qty']))
            on_order += params['reorder_qty']

        records.append({
            'date': d,
            'sku_id': sku,
            'on_hand_units': on_hand,
            'on_order_units': on_order,
            'lead_time_days': params['lead_time_days'],
            'reorder_point': params['reorder_point']
        })

inventory_snapshots = pd.DataFrame(records)

print("inventory_snapshots shape:", inventory_snapshots.shape)
print(inventory_snapshots.head(15))
print("\nStockout days (on_hand=0):", (inventory_snapshots['on_hand_units'] == 0).sum())
print("Avg on_hand:", inventory_snapshots['on_hand_units'].mean().round(1))

inventory_snapshots.to_csv(r'D:\Zidio Project\foresight\data\inventory_snapshots.csv', index=False)
print("\nSaved to data/inventory_snapshots.csv")