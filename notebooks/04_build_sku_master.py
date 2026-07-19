import pandas as pd

df = pd.read_csv(r'D:\Zidio Project\foresight\data\cleaned_transactions.csv', parse_dates=['InvoiceDate'])

# --- Basic per-SKU facts from raw transactions ---
sku_master = (
    df.groupby('StockCode')
    .agg(
        description=('Description', lambda x: x.mode()[0] if not x.mode().empty else x.iloc[0]),  # most common description
        launch_date=('InvoiceDate', 'min'),   # first time this SKU appears = launch
        list_price=('Price', 'median'),        # typical selling price
    )
    .reset_index()
    .rename(columns={'StockCode': 'sku_id'})
)

# --- Synthesize unit_cost ---
# Assume cost is 60% of list price (a reasonable retail margin assumption) - DOCUMENT THIS
sku_master['unit_cost'] = (sku_master['list_price'] * 0.60).round(2)

# --- Synthesize category/subcategory via keyword rules on description ---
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

sku_master['category'] = sku_master['description'].apply(categorize)
sku_master['subcategory'] = sku_master['category']  # keep simple for now; can refine later

print("sku_master shape:", sku_master.shape)
print(sku_master.head(10))
print("\nCategory distribution:\n", sku_master['category'].value_counts())

sku_master.to_csv(r'D:\Zidio Project\foresight\data\sku_master.csv', index=False)
print("\nSaved to data/sku_master.csv")