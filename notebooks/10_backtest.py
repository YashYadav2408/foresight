import pandas as pd
import numpy as np
import lightgbm as lgb

model_data = pd.read_csv('../data/model_data.csv', parse_dates=['week_start'])
model_data['category'] = model_data['category'].astype('category')

feature_cols = ['lag_1', 'lag_2', 'lag_4', 'lag_52', 'roll_mean_4', 'roll_mean_8',
                 'roll_std_4', 'month', 'week_of_year', 'category']

def wape(actual, predicted):
    actual = np.array(actual)
    predicted = np.clip(np.array(predicted), 0, None)  # forecasts can't be negative
    return np.sum(np.abs(actual - predicted)) / np.sum(np.abs(actual))

# --- Rolling-origin backtest: 4 folds, each predicting 3 weeks ahead ---
all_weeks = sorted(model_data['week_start'].unique())
n_test_weeks_per_fold = 3
n_folds = 4

fold_results = []

for fold in range(n_folds):
    # Each fold's test window moves further back as fold increases (fold 0 = most recent)
    test_end_idx = len(all_weeks) - (fold * n_test_weeks_per_fold)
    test_start_idx = test_end_idx - n_test_weeks_per_fold
    train_end_idx = test_start_idx

    if train_end_idx < 20:  # need reasonable training history
        break

    train_weeks = all_weeks[:train_end_idx]
    test_weeks = all_weeks[test_start_idx:test_end_idx]

    train = model_data[model_data['week_start'].isin(train_weeks)]
    test = model_data[model_data['week_start'].isin(test_weeks)]

    if len(test) == 0:
        continue

    model = lgb.LGBMRegressor(
        n_estimators=200,
        learning_rate=0.05,
        max_depth=5,
        num_leaves=31,
        min_child_samples=10,
        random_state=42,
        verbosity=-1
    )
    model.fit(train[feature_cols], train['units_sold'], categorical_feature=['category'])

    preds = model.predict(test[feature_cols])
    fold_wape = wape(test['units_sold'], preds)

    fold_results.append({
        'fold': fold,
        'train_weeks': len(train_weeks),
        'test_start': str(test_weeks[0]),
        'test_end': str(test_weeks[-1]),
        'n_test_rows': len(test),
        'wape': round(fold_wape, 4)
    })
    print(f"Fold {fold}: train={len(train_weeks)} weeks, test={test_weeks[0]} to {test_weeks[-1]}, WAPE={fold_wape:.4f}")

results_df = pd.DataFrame(fold_results)
print("\n=== Backtest Summary ===")
print(results_df)
print(f"\nMean backtest WAPE across folds: {results_df['wape'].mean():.4f}")
print(f"Baseline WAPE was: 0.866")

# --- Train final model on ALL data (for the actual dashboard/service to use going forward) ---
final_model = lgb.LGBMRegressor(
    n_estimators=200, learning_rate=0.05, max_depth=5,
    num_leaves=31, min_child_samples=10, random_state=42, verbosity=-1
)
final_model.fit(model_data[feature_cols], model_data['units_sold'], categorical_feature=['category'])

import joblib
joblib.dump(final_model, '../data/final_model.pkl')
print("\nFinal model trained on all data and saved to data/final_model.pkl")

results_df.to_csv('../reports/backtest_results.csv', index=False)