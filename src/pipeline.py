
import pandas as pd
import numpy as np
import holidays
import os

# --- Config ---
DATA_DIR = os.path.join(os.path.dirname(__file__), '..', 'data')
RAW_FILE = os.path.join(DATA_DIR, 'online_retail_II.xlsx')
TOP_N_SKUS = 180


def load_and_clean_transactions():
    sheet1 = pd.read_excel(RAW_FILE, sheet_name='Year 2009-2010')
    sheet2 = pd.read_excel(RAW_FILE, sheet_name='Year 2010-2011')
    df = pd.concat([sheet1, sheet2], ignore_index=True)

    df = df[~df['Invoice'].astype(str).str.startswith('C')]
    df = df[df['Quantity'] > 0]
    df = df[df['Price'] > 0]
    df = df.dropna(subset=['Description'])

    non_product_codes = ['POST', 'DOT', 'M', 'BANK CHARGES', 'CRUK', 'C2', 'PADS', 'AMAZONFEE']
    df = df[~df['StockCode'].astype(str).str.upper().isin(non_product_codes)]

    df['line_revenue'] = df['Quantity'] * df['Price']

    sku_revenue = df.groupby('StockCode')['line_revenue'].sum().sort_values(ascending=False)
    top_skus = sku_revenue.head(TOP_N_SKUS).index.tolist()
    df_subset = df[df['StockCode'].isin(top_skus)].copy()

    print(f"[clean] Cleaned shape: {df.shape}, subset shape: {df_subset.shape}, "
          f"unique SKUs: {df_subset['StockCode'].nunique()}")

    df_subset.to_csv(os.path.join(DATA_DIR, 'cleaned_transactions.csv'), index=False)
    return df_subset


def build_sales_daily(df):
    df = df.copy()
    df['date'] = pd.to_datetime(df['InvoiceDate'].dt.date)

    sales_daily = (
        df.groupby(['date', 'StockCode'])
        .agg(units_sold=('Quantity', 'sum'),
             revenue=('line_revenue', 'sum'),
             unit_price=('Price', 'mean'))
        .reset_index()
        .rename(columns={'StockCode': 'sku_id'})
    )

    all_dates = pd.date_range(sales_daily['date'].min(), sales_daily['date'].max(), freq='D')
    all_skus = sales_daily['sku_id'].unique()
    full_index = pd.MultiIndex.from_product([all_dates, all_skus], names=['date', 'sku_id'])

    sales_daily_full = sales_daily.set_index(['date', 'sku_id']).reindex(full_index).reset_index()
    sales_daily_full['units_sold'] = sales_daily_full['units_sold'].fillna(0)
    sales_daily_full['revenue'] = sales_daily_full['revenue'].fillna(0)
    sales_daily_full['unit_price'] = sales_daily_full.groupby('sku_id')['unit_price'] \
        .transform(lambda x: x.ffill().bfill())

    sku_median_price = sales_daily_full.groupby('sku_id')['unit_price'].transform('median')
    sales_daily_full['promo_flag'] = (sales_daily_full['unit_price'] < 0.85 * sku_median_price).astype(int)

    print(f"[sales_daily] shape: {sales_daily_full.shape}, "
          f"promo days: {sales_daily_full['promo_flag'].sum()}")

    sales_daily_full.to_csv(os.path.join(DATA_DIR, 'sales_daily.csv'), index=False)
    return sales_daily_full


def categorize(desc):
    desc = str(desc).upper()
    if any(k in desc for k in ['MUG', 'CUP', 'PLATE', 'BOWL', 'TEAPOT', 'KITCHEN']):
        return 'Kitchen & Dining'
    elif any(k in desc for k in ['CANDLE', 'HOLDER', 'LANTERN', 'LIGHT']):
        return 'Home Décor - Lighting'
    elif any(k in desc for k in ['BAG', 'PURSE', 'WALLET']):
        return 'Bags & Accessories'
    elif any(k in desc for k in ['CARD', 'GIFT', 'WRAP', 'RIBBON', 'TAG']):
        return 'Gift & Stationery'
    elif any(k in desc for k in ['BOX', 'STORAGE', 'TIN', 'JAR']):
        return 'Storage'
    elif any(k in desc for k in ['HEART', 'FRAME', 'SIGN', 'DECOR']):
        return 'Home Décor - General'
    elif any(k in desc for k in ['CHRISTMAS', 'XMAS']):
        return 'Seasonal'
    elif any(k in desc for k in ['GARDEN', 'PLANT', 'POT']):
        return 'Garden'
    else:
        return 'General Gift-ware'


def build_sku_master(df):
    sku_master = (
        df.groupby('StockCode')
        .agg(description=('Description', lambda x: x.mode()[0] if not x.mode().empty else x.iloc[0]),
             launch_date=('InvoiceDate', 'min'),
             list_price=('Price', 'median'))
        .reset_index()
        .rename(columns={'StockCode': 'sku_id'})
    )

    sku_master['unit_cost'] = (sku_master['list_price'] * 0.60).round(2)
    sku_master['category'] = sku_master['description'].apply(categorize)
    sku_master['subcategory'] = sku_master['category']

    print(f"[sku_master] shape: {sku_master.shape}")
    sku_master.to_csv(os.path.join(DATA_DIR, 'sku_master.csv'), index=False)
    return sku_master


def get_season(month):
    if month in [12, 1, 2]:
        return 'Winter'
    elif month in [3, 4, 5]:
        return 'Spring'
    elif month in [6, 7, 8]:
        return 'Summer'
    return 'Autumn'


def get_promo_event(d):
    if d.month == 11 and 20 <= d.day <= 30:
        return 'Black Friday Period'
    elif d.month == 12 and 1 <= d.day <= 24:
        return 'Christmas Run-up'
    elif d.month == 1 and 1 <= d.day <= 15:
        return 'New Year Sale'
    elif d.month == 7:
        return 'Summer Sale'
    return None


def build_calendar(sales_daily):
    all_dates = pd.date_range(sales_daily['date'].min(), sales_daily['date'].max(), freq='D')
    calendar = pd.DataFrame({'date': all_dates})

    calendar['week'] = calendar['date'].dt.isocalendar().week
    calendar['month'] = calendar['date'].dt.month
    calendar['year'] = calendar['date'].dt.year
    calendar['season'] = calendar['month'].apply(get_season)

    years = calendar['year'].unique().tolist()
    uk_holidays = holidays.UnitedKingdom(years=years)
    calendar['is_holiday'] = calendar['date'].isin(pd.to_datetime(list(uk_holidays.keys()))).astype(int)
    calendar['promo_event'] = calendar['date'].apply(get_promo_event)

    print(f"[calendar] shape: {calendar.shape}, holidays: {calendar['is_holiday'].sum()}")
    calendar.to_csv(os.path.join(DATA_DIR, 'calendar.csv'), index=False)
    return calendar


def build_inventory_snapshots(sales_daily):
    np.random.seed(42)
    skus = sales_daily['sku_id'].unique()

    sku_stats = sales_daily.groupby('sku_id')['units_sold'].agg(['mean', 'std']).reset_index()
    sku_stats['std'] = sku_stats['std'].fillna(0)
    sku_stats['lead_time_days'] = np.random.randint(5, 15, size=len(sku_stats))
    sku_stats['reorder_point'] = (sku_stats['mean'] * sku_stats['lead_time_days'] * 1.5).round().clip(lower=5)
    sku_stats['reorder_qty'] = (sku_stats['mean'] * 30).round().clip(lower=20)
    sku_stats['opening_stock'] = (sku_stats['mean'] * 20).round().clip(lower=20)

    sku_params = sku_stats.set_index('sku_id')[
        ['lead_time_days', 'reorder_point', 'reorder_qty', 'opening_stock']
    ].to_dict('index')

    records = []
    dates = sorted(sales_daily['date'].unique())

    for sku in skus:
        params = sku_params[sku]
        on_hand = params['opening_stock']
        pending_orders = []
        sku_sales = sales_daily[sales_daily['sku_id'] == sku].set_index('date')['units_sold']

        for i, d in enumerate(dates):
            arrived = [q for (a, q) in pending_orders if a == i]
            if arrived:
                on_hand += sum(arrived)
                pending_orders = [(a, q) for (a, q) in pending_orders if a != i]

            on_order = sum(q for (a, q) in pending_orders)
            demand = sku_sales.get(pd.Timestamp(d), 0)
            on_hand = max(on_hand - demand, 0)

            if on_hand + on_order <= params['reorder_point']:
                pending_orders.append((i + params['lead_time_days'], params['reorder_qty']))
                on_order += params['reorder_qty']

            records.append({
                'date': d, 'sku_id': sku, 'on_hand_units': on_hand,
                'on_order_units': on_order, 'lead_time_days': params['lead_time_days'],
                'reorder_point': params['reorder_point']
            })

    inventory_snapshots = pd.DataFrame(records)
    print(f"[inventory] shape: {inventory_snapshots.shape}, "
          f"stockout days: {(inventory_snapshots['on_hand_units'] == 0).sum()}")

    inventory_snapshots.to_csv(os.path.join(DATA_DIR, 'inventory_snapshots.csv'), index=False)
    return inventory_snapshots


def main():
    print("=== FORESIGHT Pipeline: starting ===")
    transactions = load_and_clean_transactions()
    sales_daily = build_sales_daily(transactions)
    sku_master = build_sku_master(transactions)
    calendar = build_calendar(sales_daily)
    inventory_snapshots = build_inventory_snapshots(sales_daily)
    print("=== Pipeline complete. All 4 tables saved to data/ ===")


if __name__ == '__main__':
    main()
