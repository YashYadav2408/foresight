# FORESIGHT — Inventory Demand Forecasting & Risk Scoring

A data science project for **NorthBay Living**, a D2C home & lifestyle brand, addressing a
common retail problem: stocking out of best-sellers while overstocking slow movers.
This project builds a full pipeline — from raw transaction data to a deployed, interactive
planning dashboard — that forecasts weekly SKU-level demand and flags inventory risk with
quantified financial impact.

**🔗 Live Dashboard:** https://foresight-kczcy344iwakkequpiwz4j.streamlit.app/

## Problem
NorthBay Living currently plans inventory on gut feel across ~200 SKUs. This leads to lost
sales from stockouts and locked-up capital from overstocking. This project answers three
questions: How much will we sell next few weeks? What's about to run out? What's overstocked?

## Data
Source: [UCI Online Retail II dataset](https://archive.ics.uci.edu/dataset/502/online+retail+ii)
— ~1.07M real transactions from a UK-based online gift-ware retailer (Dec 2009–Dec 2011).

The raw dataset only contains transaction-level fields. Several fields required by this
project's schema (inventory levels, unit cost, product category, promotional flags) are not
present in the source data and were **synthesized using documented, defensible assumptions**.
Full details in [`reports/data_quality_eda_memo.md`](reports/data_quality_eda_memo.md).

## Approach
1. **Data pipeline** (`src/pipeline.py`) — cleans raw transactions, builds 4 analysis-ready
   tables: `sales_daily`, `sku_master`, `calendar`, `inventory_snapshots`
2. **EDA** — identified real seasonality (Nov-Dec Christmas peak), an outlier SKU, and revenue
   concentration patterns. See [`reports/data_quality_eda_memo.md`](reports/data_quality_eda_memo.md)
3. **Baseline model** — seasonal-naive ("same week last year"), WAPE = 0.866
4. **Forecast model** — LightGBM with lag/rolling/calendar features, evaluated via
   **rolling-origin backtesting** (no data leakage), mean WAPE = 0.741 (~14.4% improvement
   over baseline)
5. **Risk scoring** — flags Stockout Risk / Overstock Risk per SKU with £ value at stake,
   using simulated inventory driven by real historical demand
6. **Dashboard** — interactive Streamlit app: overview, per-SKU detail view, and methodology
   explainer

## Results
- 179 SKUs scored: 139 Healthy, 29 Stockout Risk, 11 Overstock Risk
- £30,385 in potential lost sales (stockout) + £11,265 in tied-up capital (overstock) identified
- Model beats baseline in 3 of 4 backtest folds

## Tech Stack
Python, pandas, numpy, LightGBM, scikit-learn, Streamlit, Plotly, holidays

## Project Structure
foresight/
├── data/               # raw + processed data (raw xlsx excluded, see below)
├── notebooks/          # exploration & analysis scripts (numbered, run in order)
├── src/pipeline.py     # single reproducible pipeline: raw data → 4 clean tables
├── app/dashboard.py    # Streamlit dashboard
├── reports/            # EDA memo, charts, backtest results
└── requirements.txt

## How to Run Locally
1. Clone this repo
2. Download `online_retail_II.xlsx` from the
   [UCI source](https://archive.ics.uci.edu/dataset/502/online+retail+ii) and place it in `data/`
   (excluded from this repo due to file size)
3. Install dependencies: `pip install -r requirements.txt`
4. Run the pipeline: `python src/pipeline.py`
5. Run supporting notebooks in order (`notebooks/07_eda.py` through `11_risk_scoring.py`) to
   generate EDA outputs, baseline, model, and risk scores
6. Launch the dashboard: `streamlit run app/dashboard.py`

## Key Assumptions & Limitations
- Sales figures are real; inventory, cost, category, and promo fields are synthesized
  (documented in the data-quality memo)
- One outlier SKU (23843, a single-day bulk order) excluded from modelling
- Dashboard reflects a static historical snapshot, not a live-updating system (see
  Methodology tab in the dashboard for productionization next steps)

## Author
Yash Yadav — built as part of a data science internship project.