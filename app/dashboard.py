import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="FORESIGHT | NorthBay Living", layout="wide", page_icon="📦")

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    .stMetric {
        background-color: white;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        border: 1px solid #EDEDED;
    }
    h1 { color: #1A1A2E; font-weight: 700; }
    h3 { color: #2D2D44; margin-top: 1rem; }
</style>
""", unsafe_allow_html=True)

COLOR_MAP = {'Healthy': '#2E9E5B', 'Stockout Risk': '#E0483E', 'Overstock Risk': '#E8A33D'}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
@st.cache_data
def load_data():
    risk = pd.read_csv('data/risk_scoring.csv')
    sku_master = pd.read_csv('data/sku_master.csv')
    weekly = pd.read_csv('data/weekly_sales_with_baseline.csv', parse_dates=['week_start'])
    backtest = pd.read_csv('reports/backtest_results.csv')

    sku_master['sku_id'] = sku_master['sku_id'].astype(str)
    risk['sku_id'] = risk['sku_id'].astype(str)
    weekly['sku_id'] = weekly['sku_id'].astype(str)

    risk = risk.merge(sku_master[['sku_id', 'description']], on='sku_id', how='left')
    return risk, sku_master, weekly, backtest


risk, sku_master, weekly, backtest = load_data()

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown("# 📦 FORESIGHT")
st.markdown("##### Inventory Planning Dashboard — Demand Forecasting & Risk Scoring")
st.markdown("---")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total SKUs Tracked", f"{len(risk)}")
col2.metric("🔴 Stockout Risk", int((risk['risk_status'] == 'Stockout Risk').sum()))
col3.metric("🟠 Overstock Risk", int((risk['risk_status'] == 'Overstock Risk').sum()))
total_at_risk = risk['value_at_risk'].sum()
col4.metric("💷 Total Value at Risk", f"£{total_at_risk:,.0f}")

st.markdown("")

tab_overview, tab_detail, tab_method = st.tabs(["📊 Overview", "🔎 SKU Detail", "📖 Methodology"])

# ---------------------------------------------------------------------------
# TAB 1: Overview
# ---------------------------------------------------------------------------
with tab_overview:
    st.caption("📌 Data reflects a fixed historical snapshot as of the last pipeline run — see the Methodology tab for details on refresh cadence.")
    st.markdown("### 🔍 Filters")
    fcol1, fcol2 = st.columns(2)
    with fcol1:
        category_filter = st.multiselect("Category", options=sorted(risk['category'].unique()),
                                          default=sorted(risk['category'].unique()), key="cat_ov")
    with fcol2:
        status_filter = st.multiselect("Risk Status", options=risk['risk_status'].unique(),
                                        default=risk['risk_status'].unique(), key="stat_ov")

    filtered = risk[risk['category'].isin(category_filter) & risk['risk_status'].isin(status_filter)]

    st.markdown("---")
    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.markdown("### 🎯 Risk Decisioning Grid")
        st.caption("Each dot is a SKU. Bubble size = £ value at stake. Left side = low stock cover, danger zone.")
        fig = px.scatter(
            filtered, x='weeks_of_cover', y='forecast_next_week',
            color='risk_status', size='value_at_risk', hover_data=['sku_id', 'description'],
            color_discrete_map=COLOR_MAP,
            labels={'weeks_of_cover': 'Weeks of Stock Cover', 'forecast_next_week': 'Forecasted Weekly Demand'},
            size_max=40
        )
        fig.update_layout(
            plot_bgcolor='white', paper_bgcolor='white',
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(t=10, l=10, r=10, b=10), height=420
        )
        fig.update_xaxes(range=[0, 20], gridcolor='#EEEEEE')
        fig.update_yaxes(gridcolor='#EEEEEE')
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.markdown("### 💰 Value at Risk by Category")
        cat_summary = filtered.groupby(['category', 'risk_status'])['value_at_risk'].sum().reset_index()
        cat_summary = cat_summary[cat_summary['value_at_risk'] > 0]
        fig2 = px.bar(cat_summary, x='value_at_risk', y='category', color='risk_status',
                      orientation='h', color_discrete_map=COLOR_MAP,
                      labels={'value_at_risk': 'Value at Risk (£)', 'category': ''})
        fig2.update_layout(
            plot_bgcolor='white', paper_bgcolor='white',
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            margin=dict(t=10, l=10, r=10, b=10), height=420
        )
        fig2.update_xaxes(gridcolor='#EEEEEE')
        st.plotly_chart(fig2, use_container_width=True)

    st.markdown("---")
    st.markdown("### 📋 Reorder & Action List")
    st.caption("Sorted by highest financial impact — start here.")

    display_cols = ['sku_id', 'description', 'category', 'risk_status', 'forecast_next_week',
                     'on_hand_units', 'on_order_units', 'weeks_of_cover', 'value_at_risk']
    display_df = filtered[display_cols].sort_values('value_at_risk', ascending=False).rename(columns={
        'sku_id': 'SKU', 'description': 'Product', 'category': 'Category', 'risk_status': 'Status',
        'forecast_next_week': 'Forecast (units)', 'on_hand_units': 'On Hand', 'on_order_units': 'On Order',
        'weeks_of_cover': 'Weeks of Cover', 'value_at_risk': 'Value at Risk (£)'
    })

    st.dataframe(
        display_df.style.format({
            'Forecast (units)': '{:.0f}', 'On Hand': '{:.0f}', 'On Order': '{:.0f}',
            'Weeks of Cover': '{:.1f}', 'Value at Risk (£)': '£{:,.0f}'
        }).background_gradient(subset=['Value at Risk (£)'], cmap='Reds'),
        use_container_width=True, hide_index=True, height=400
    )

# ---------------------------------------------------------------------------
# TAB 2: SKU Detail
# ---------------------------------------------------------------------------
with tab_detail:
    st.markdown("### 🔎 Individual SKU History & Forecast")

    sku_options = risk.sort_values('value_at_risk', ascending=False)
    sku_labels = sku_options.apply(lambda r: f"{r['sku_id']} — {r['description']} ({r['risk_status']})", axis=1)
    label_to_id = dict(zip(sku_labels, sku_options['sku_id']))

    selected_label = st.selectbox("Choose a SKU (sorted by value at risk)", options=sku_labels)
    selected_sku = label_to_id[selected_label]

    sku_row = risk[risk['sku_id'] == selected_sku].iloc[0]
    sku_hist = weekly[weekly['sku_id'] == selected_sku].sort_values('week_start')

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Status", sku_row['risk_status'])
    m2.metric("Forecast Next Week", f"{sku_row['forecast_next_week']:.0f} units")
    m3.metric("On Hand", f"{sku_row['on_hand_units']:.0f} units")
    m4.metric("Value at Risk", f"£{sku_row['value_at_risk']:,.0f}")

    st.markdown("#### Historical Demand vs. Naive Forecast")
    st.caption("Actual weekly sales (solid) vs. what a simple 'same week last year' baseline would have predicted (dashed). "
               "The gap between them is exactly what the LightGBM model is trained to close.")

    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(
        x=sku_hist['week_start'], y=sku_hist['units_sold'],
        mode='lines', name='Actual Units Sold', line=dict(color='#1A1A2E', width=2)
    ))
    fig3.add_trace(go.Scatter(
        x=sku_hist['week_start'], y=sku_hist['naive_forecast'],
        mode='lines', name='Seasonal-Naive Baseline', line=dict(color='#B0B0C0', width=1.5, dash='dash')
    ))
    fig3.add_trace(go.Scatter(
        x=[sku_hist['week_start'].max() + pd.Timedelta(weeks=1)],
        y=[sku_row['forecast_next_week']],
        mode='markers', name='Next Week Forecast (LightGBM)',
        marker=dict(color='#E0483E', size=14, symbol='star')
    ))
    fig3.update_layout(
        plot_bgcolor='white', paper_bgcolor='white', height=420,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        margin=dict(t=10, l=10, r=10, b=10),
        xaxis_title="Week", yaxis_title="Units Sold"
    )
    fig3.update_xaxes(gridcolor='#EEEEEE')
    fig3.update_yaxes(gridcolor='#EEEEEE')
    st.plotly_chart(fig3, use_container_width=True)

    with st.expander("Why this SKU is flagged this way"):
        if sku_row['risk_status'] == 'Stockout Risk':
            st.write(
                f"Forecasted demand over the {sku_row['lead_time_days']:.0f}-day replenishment lead time "
                f"exceeds available stock (on-hand + on-order). At current pace, this SKU risks running out "
                f"before a new order can arrive — **£{sku_row['value_at_risk']:,.0f}** in potential lost sales."
            )
        elif sku_row['risk_status'] == 'Overstock Risk':
            st.write(
                f"On-hand stock covers **{sku_row['weeks_of_cover']:.1f} weeks** of forecasted demand — "
                f"above the 8-week healthy threshold. **£{sku_row['value_at_risk']:,.0f}** is currently tied "
                f"up in excess inventory for this SKU."
            )
        else:
            st.write("Stock levels are within a healthy range relative to forecasted demand. No action needed.")

# ---------------------------------------------------------------------------
# TAB 3: Methodology
# ---------------------------------------------------------------------------
with tab_method:
    st.markdown("### 📖 How This Works")

    st.markdown("""
This dashboard turns 2 years of transaction history into a weekly demand forecast and
inventory risk score for each of NorthBay Living's top 179 SKUs. Here's the pipeline, in plain terms:
    """)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("""
**1. Data & Cleaning**
Raw transactions were cleaned (cancellations, returns, and bad entries removed)
and aggregated into daily and weekly sales per SKU. One extreme outlier SKU
(a single-day bulk order unrepresentative of normal demand) was excluded from modelling.

**2. Baseline**
A *seasonal-naive* model — "predict this week = same week last year" — sets the
bar any real model must beat. Its weakness: it can't detect trends or discontinued products.
        """)
    with c2:
        st.markdown("""
**3. Forecast Model**
A LightGBM model uses lag features (1, 2, 4, 52 weeks back), rolling averages,
and calendar signals to predict next week's demand per SKU. Evaluated using
**rolling-origin backtesting** — trained only on data before each test window,
never given future information.

**4. Risk Scoring**
Each SKU's forecast is compared against simulated inventory (on-hand + on-order
stock, lead times) to flag **Stockout Risk** (demand may exceed available stock
before restock arrives) or **Overstock Risk** (more than 8 weeks of stock on hand).
        """)

    st.markdown("---")
    st.markdown("### 📈 Model Performance")

    b1, b2 = st.columns([1, 2])
    with b1:
        mean_wape = backtest['wape'].mean()
        st.metric("Model WAPE (backtested)", f"{mean_wape:.3f}")
        st.metric("Baseline WAPE", "0.866")
        improvement = (0.866 - mean_wape) / 0.866 * 100
        st.metric("Improvement over Baseline", f"{improvement:.1f}%")
    with b2:
        fig4 = px.bar(backtest, x='fold', y='wape', title="WAPE by Backtest Fold",
                      labels={'fold': 'Backtest Fold (0 = most recent)', 'wape': 'WAPE'})
        fig4.add_hline(y=0.866, line_dash="dash", line_color="red",
                       annotation_text="Baseline WAPE = 0.866", annotation_position="top left")
        fig4.update_layout(plot_bgcolor='white', paper_bgcolor='white', height=320,
                            margin=dict(t=40, l=10, r=10, b=10))
        fig4.update_traces(marker_color='#1A1A2E')
        st.plotly_chart(fig4, use_container_width=True)

    st.markdown("""
    **Note on data:** Sales figures are real historical transactions (UCI Online Retail II dataset).
    Inventory levels, unit costs, product categories, and promotional flags are not present in the
    source data and were synthesized using documented, defensible assumptions for the purposes of
    this exercise — see the full Data Quality & EDA memo in the project repository for details.
        """)

    st.markdown("---")
    st.markdown("### 🚧 Limitations & Next Steps")
    st.markdown("""
    This dashboard currently reflects a **fixed historical snapshot** — forecasts and risk scores
    are computed once and stored, not recalculated live as new sales happen. In a production setting,
    the natural next steps would be:

    - **Scheduled refresh**: run the data pipeline nightly/weekly so `sales_daily` and inventory
      snapshots stay current, and forecasts update automatically.
    - **Model retraining cadence**: retrain the LightGBM model periodically (e.g. monthly) as new
      data accumulates, rather than relying on a single static training run.
    - **Live inventory feed**: replace the simulated inventory data with a real feed from a
      warehouse management system, if one existed.

    These are infrastructure additions beyond the scope of this exercise, which focuses on
    proving out the forecasting and risk-scoring *methodology* end-to-end.
        """)

st.markdown("---")
st.caption("FORESIGHT | Data: Online Retail II (adapted) · Model: LightGBM, rolling-origin backtested · Built for NorthBay Living")