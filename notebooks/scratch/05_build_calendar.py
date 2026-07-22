import pandas as pd
import holidays

# Match the date range of sales_daily
start_date = '2009-12-01'
end_date = '2011-12-09'

all_dates = pd.date_range(start_date, end_date, freq='D')
calendar = pd.DataFrame({'date': all_dates})

calendar['week'] = calendar['date'].dt.isocalendar().week
calendar['month'] = calendar['date'].dt.month
calendar['year'] = calendar['date'].dt.year

# --- Season (Northern Hemisphere, since this is a UK retailer) ---
def get_season(month):
    if month in [12, 1, 2]:
        return 'Winter'
    elif month in [3, 4, 5]:
        return 'Spring'
    elif month in [6, 7, 8]:
        return 'Summer'
    else:
        return 'Autumn'

calendar['season'] = calendar['month'].apply(get_season)

# --- UK public holidays ---
uk_holidays = holidays.UnitedKingdom(years=[2009, 2010, 2011])
calendar['is_holiday'] = calendar['date'].isin(pd.to_datetime(list(uk_holidays.keys()))).astype(int)

# --- Promo events: synthesized around known UK retail calendar moments ---
def get_promo_event(row):
    d = row['date']
    if d.month == 11 and 20 <= d.day <= 30:
        return 'Black Friday Period'
    elif d.month == 12 and 1 <= d.day <= 24:
        return 'Christmas Run-up'
    elif d.month == 1 and 1 <= d.day <= 15:
        return 'New Year Sale'
    elif d.month == 7:
        return 'Summer Sale'
    else:
        return None

calendar['promo_event'] = calendar.apply(get_promo_event, axis=1)

print("calendar shape:", calendar.shape)
print(calendar.head(10))
print("\nHoliday count:", calendar['is_holiday'].sum())
print("\nPromo event distribution:\n", calendar['promo_event'].value_counts(dropna=False))

calendar.to_csv(r'D:\Zidio Project\foresight\data\calendar.csv', index=False)
print("\nSaved to data/calendar.csv")