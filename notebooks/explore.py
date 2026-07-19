import pandas as pd

sheet1 = pd.read_excel(r'D:\Zidio Project\foresight\data\online_retail_II.xlsx', sheet_name='Year 2009-2010')
sheet2 = pd.read_excel(r'D:\Zidio Project\foresight\data\online_retail_II.xlsx', sheet_name='Year 2010-2011')

df = pd.concat([sheet1, sheet2], ignore_index=True)

print("SHAPE:", df.shape)
print("\nINFO:")
df.info()
print("\nNULLS:\n", df.isnull().sum())
print("\nDATE RANGE:", df['InvoiceDate'].min(), "to", df['InvoiceDate'].max())
print("\nUNIQUE SKUs:", df['StockCode'].nunique())
print("\nCANCELLATIONS:", df[df['Invoice'].astype(str).str.startswith('C')].shape[0])
print("\nNEGATIVE QTY:", (df['Quantity'] < 0).sum())
print("\nNEGATIVE/ZERO PRICE:", (df['Price'] <= 0).sum())