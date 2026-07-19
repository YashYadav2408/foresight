import pandas as pd

# Load and combine
sheet1 = pd.read_excel(r'D:\Zidio Project\foresight\data\online_retail_II.xlsx', sheet_name='Year 2009-2010')
sheet2 = pd.read_excel(r'D:\Zidio Project\foresight\data\online_retail_II.xlsx', sheet_name='Year 2010-2011')
df = pd.concat([sheet1, sheet2], ignore_index=True)

# --- Cleaning rules ---
# 1. Remove cancellations (Invoice starting with 'C')
df = df[~df['Invoice'].astype(str).str.startswith('C')]

# 2. Remove negative or zero quantities (returns/adjustments)
df = df[df['Quantity'] > 0]

# 3. Remove negative or zero prices (bad entries)
df = df[df['Price'] > 0]

# 4. Drop rows with missing Description (can't categorize these)
df = df.dropna(subset=['Description'])

# 5. Drop unwanted "stock codes" that aren't real products (postage, fees, manuals, etc.)
non_product_codes = ['POST', 'DOT', 'M', 'BANK CHARGES', 'CRUK', 'C2', 'PADS', 'AMAZONFEE']
df = df[~df['StockCode'].astype(str).str.upper().isin(non_product_codes)]

print("Shape after cleaning:", df.shape)

# --- Pick top SKUs by total revenue ---
df['line_revenue'] = df['Quantity'] * df['Price']

sku_revenue = df.groupby('StockCode')['line_revenue'].sum().sort_values(ascending=False)
print("\nTop 10 SKUs by revenue:\n", sku_revenue.head(10))

TOP_N = 180
top_skus = sku_revenue.head(TOP_N).index.tolist()

df_subset = df[df['StockCode'].isin(top_skus)].copy()
print("\nSubset shape:", df_subset.shape)
print("Unique SKUs in subset:", df_subset['StockCode'].nunique())
print("Date range in subset:", df_subset['InvoiceDate'].min(), "to", df_subset['InvoiceDate'].max())

# Save this cleaned subset — we'll build on it next
df_subset.to_csv(r'D:\Zidio Project\foresight\data\cleaned_transactions.csv', index=False)
print("\nSaved to data/cleaned_transactions.csv")