import sys
from pathlib import Path
from datetime import datetime, timedelta
import streamlit as st
import pandas as pd
import altair as alt
import calendar

# Ensure project root for imports
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.middleware import require_authentication
from app.db.repo import (
    get_tr_sales_mtd, get_tasters_count, get_wc_signups_tr, get_wine_aov_tr,
    get_wine_order_conversion_rate, get_sales_by_day_tr, get_sales_by_associate_tr,
    get_sales_by_customer_type_tr, get_sales_by_order_type_tr, get_sales_by_product_tr,
    get_sales_by_department_tr, get_wc_sales_ytd, get_wc_active_members_ytd,
    get_wc_signups_ytd, get_wc_added_cancelled_on_hold_ytd, get_wc_avg_metrics,
    get_wc_sales_by_month, get_wc_active_members_trend, get_wc_conversion_rate_trend,
    get_top_clubs_by_sales, get_dtc_sales_mtd, get_dtc_sales_by_channel,
    get_dtc_sales_by_day, get_sales_by_date_range, get_sales_by_customer_type,
    get_sales_by_product
)
from app.db.new_reports import get_sales_by_hour
from app.components.ui import render_dashboard_page, render_sidebar_settings
from app.auth.session_manager import get_current_user, logout_user
from app.utils.dataframe import ensure_pandas_df

st.set_page_config(page_title="Reports • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get current user for display
user = get_current_user()

# Cache heavy repo queries to avoid redundant database loads during reruns
REPO_FUNC_LIST = [
    get_tr_sales_mtd,
    get_tasters_count,
    get_wc_signups_tr,
    get_wine_aov_tr,
    get_wine_order_conversion_rate,
    get_sales_by_day_tr,
    get_sales_by_associate_tr,
    get_sales_by_customer_type_tr,
    get_sales_by_order_type_tr,
    get_sales_by_product_tr,
    get_sales_by_department_tr,
    get_wc_sales_ytd,
    get_wc_active_members_ytd,
    get_wc_signups_ytd,
    get_wc_added_cancelled_on_hold_ytd,
    get_wc_avg_metrics,
    get_wc_sales_by_month,
    get_wc_active_members_trend,
    get_wc_conversion_rate_trend,
    get_top_clubs_by_sales,
    get_dtc_sales_mtd,
    get_dtc_sales_by_channel,
    get_dtc_sales_by_day,
    get_sales_by_date_range,
    get_sales_by_customer_type,
    get_sales_by_product,
    get_sales_by_hour,
]

REPO_FUNCTIONS = {func.__name__: func for func in REPO_FUNC_LIST}


@st.cache_data(show_spinner=False, ttl=60)
def _repo_cached(func_name: str, args: tuple, kwargs_items: tuple):
    kwargs = dict(kwargs_items)
    return REPO_FUNCTIONS[func_name](*args, **kwargs)


def _cacheify(func):
    def wrapper(*args, **kwargs):
        kwargs_items = tuple(sorted(kwargs.items()))
        return _repo_cached(func.__name__, args, kwargs_items)
    return wrapper


for _func in REPO_FUNC_LIST:
    globals()[_func.__name__] = _cacheify(_func)

def alt_chart(data):
    return alt.Chart(ensure_pandas_df(data))

# Shared page layout
render_dashboard_page(
    "Reports",
    "View performance across different segments and time periods.",
)

# Time period selector - Main tabs
period_tab1, period_tab2, period_tab3 = st.tabs(["Yearly", "Monthly", "Daily"])

# ============================================================================
# YEARLY REPORTS
# ============================================================================
with period_tab1:
    st.header("Yearly Reports")
    
    # Year selector - moved to main content area
    today = datetime.now()
    year = st.selectbox(
        "Year",
        options=list(range(today.year - 5, today.year + 1)),
        index=min(5, today.year - (today.year - 5)),
        key="yearly_year"
    )
    
    # Calculate date ranges for full year
    start_date = f"{year}-01-01"
    end_date = f"{year}-12-31"
    prev_year_start_date = f"{year-1}-01-01"
    prev_year_end_date = f"{year-1}-12-31"
    
    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["Tasting Room", "Wine Club", "All DTC Sales"])
    
    with tab1:
        st.subheader("Tasting Room Yearly Dashboard")
        
        # Top KPI Row Widgets
        st.write("**Key Metrics**")
        col1, col2, col3, col4, col5 = st.columns(5)
        
        # TR Sales YTD
        tr_sales = get_tr_sales_mtd(start_date, end_date, prev_year_start_date, prev_year_end_date)
        with col1:
            delta_str = f"${tr_sales['delta']:,.0f} ({tr_sales['delta_pct']:.0f}%)" if tr_sales['delta'] >= 0 else f"-${abs(tr_sales['delta']):,.0f} ({abs(tr_sales['delta_pct']):.0f}%)"
            st.metric("TR Sales YTD", f"${tr_sales['current']:,.0f}", delta_str,
                     help="Total Tasting Room sales for the selected year (January 1 - December 31). YTD = Year-to-Date. Delta shows change from prior year.")
        
        # Tasters YTD
        tasters = get_tasters_count(start_date, end_date, prev_year_start_date, prev_year_end_date)
        with col2:
            delta_str = f"{tasters['delta']:+,.0f} ({tasters['delta_pct']:.0f}%)" if tasters['delta'] >= 0 else f"{tasters['delta']:,.0f} ({abs(tasters['delta_pct']):.0f}%)"
            st.metric("Tasters YTD", f"{tasters['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases during the selected year. Delta shows change from prior year.")
        
        # WC Signups YTD
        wc_signups = get_wc_signups_tr(start_date, end_date)
        with col3:
            st.metric("WC Signups YTD", f"{wc_signups:,}",
                     help="Total number of new Wine Club members who signed up during the selected year from the Tasting Room channel.")
        
        # Wine AOV YTD
        wine_aov = get_wine_aov_tr(start_date, end_date)
        with col4:
            st.metric("Wine AOV YTD", f"${wine_aov:.0f}",
                     help="Average Order Value: Total Tasting Room sales divided by number of tasters for the selected year.")
        
        # Wine Order Conversion Rate YTD
        conversion_rate = get_wine_order_conversion_rate(start_date, end_date)
        with col5:
            st.metric("Wine Order Conversion Rate YTD", f"{conversion_rate:.2f}%",
                     help="Percentage of tasters who made a purchase (transactions with sales / total tasters) during the selected year.")
        
        st.markdown("---")
        
        # Sales by Month Chart
        st.write("**Sales by Month**")
        st.caption("📊 Monthly sales breakdown for Tasting Room during the selected year showing revenue trends by month.")
        sales_by_day = get_sales_by_day_tr(start_date, end_date)
        if sales_by_day:
            df_day = pd.DataFrame(sales_by_day)
            df_day['sale_date'] = pd.to_datetime(df_day['sale_date'])
            df_day['month'] = df_day['sale_date'].dt.strftime('%Y-%m')
            monthly_sales = df_day.groupby('month')['daily_sales'].sum().reset_index()
            monthly_sales['month_name'] = pd.to_datetime(monthly_sales['month']).dt.strftime('%b')
            
            chart = alt_chart(monthly_sales).mark_bar().encode(
                x=alt.X('month_name:O', title='Month'),
                y=alt.Y('daily_sales:Q', title='Sales ($)'),
                tooltip=['month_name:O', alt.Tooltip('daily_sales:Q', format='$,.0f')]
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No sales data available for this year.")
        
        st.markdown("---")
        
        # Sales by Associate Table
        st.write("**Sales by Associate**")
        st.caption("📊 Sales performance by associate/staff member for the selected year including total sales, tips, bottles sold, average order value, and Wine Club signups.")
        associates = get_sales_by_associate_tr(start_date, end_date)
        if associates:
            df_assoc = pd.DataFrame(associates)
            df_assoc = df_assoc.rename(columns={
                'associate': 'Name',
                'total_sales': 'Sales ($)',
                'total_tips': 'Tips ($)',
                'bottles_sold': 'Bottles',
                'avg_order_value': 'AOV',
                'wc_signups': 'WC Signups'
            })
            st.dataframe(
                df_assoc[['Name', 'Sales ($)', 'Tips ($)', 'Bottles', 'AOV', 'WC Signups']],
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    'Tips ($)': st.column_config.NumberColumn(format='$%.2f'),
                    'AOV': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No associate data available for this year.")
        
        st.markdown("---")
        
        # Sales by Customer Type
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Customer Type**")
            st.caption("📊 Sales breakdown by customer classification for the selected year showing revenue distribution and percentages.")
            customer_type_data = get_sales_by_customer_type_tr(start_date, end_date)
            if customer_type_data.get('combined'):
                df_ct = pd.DataFrame(customer_type_data['combined'])
                total_sales = df_ct['current_sales'].sum()
                df_ct['percentage'] = (df_ct['current_sales'] / total_sales * 100).round(1)
                
                # Display table
                st.dataframe(
                    df_ct[['customer_type', 'current_sales', 'percentage']].rename(columns={
                        'customer_type': 'Customer Type',
                        'current_sales': 'Sales ($)',
                        'percentage': '%'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                        '%': st.column_config.NumberColumn(format='%.1f%%')
                    }
                )
                
                # Bar chart
                chart = alt_chart(df_ct).mark_bar().encode(
                    x=alt.X('current_sales:Q', title='Sales ($)'),
                    y=alt.Y('customer_type:N', sort='-x', title='Customer Type'),
                    tooltip=['customer_type:N', alt.Tooltip('current_sales:Q', format='$,.0f'), 'percentage:Q']
                ).properties(height=250)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No customer type data available.")
        
        with col2:
            st.write("**Sales by Customer Type Performance**")
            st.caption("📊 Comparison of customer type sales for the selected year vs. the prior year, showing growth/decline by customer segment.")
            customer_type_perf = get_sales_by_customer_type_tr(start_date, end_date, prev_year_start_date, prev_year_end_date)
            if customer_type_perf.get('combined'):
                df_perf = pd.DataFrame(customer_type_perf['combined'])
                df_perf = df_perf.rename(columns={
                    'customer_type': 'Customer',
                    'current_sales': 'YTD',
                    'previous_sales': 'Prev Year',
                    'delta': 'Change',
                    'delta_pct': '% Change'
                })
                
                # Format for display
                df_perf['YTD'] = df_perf['YTD'].apply(lambda x: f"${x:,.0f}")
                df_perf['Prev Year'] = df_perf['Prev Year'].apply(lambda x: f"${x:,.0f}")
                df_perf['Change'] = df_perf['Change'].apply(lambda x: f"${x:+,.0f}" if x >= 0 else f"-${abs(x):,.0f}")
                df_perf['% Change'] = df_perf['% Change'].apply(lambda x: f"{x:+.1f}%")
                
                st.dataframe(df_perf, use_container_width=True, hide_index=True)
            else:
                st.info("No performance data available.")
        
        st.markdown("---")
        
        # Sales by Order Type and Product
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Order Type**")
            st.caption("📊 Sales breakdown by product category for the selected year: Bottle, Food, Tastings, and Other.")
            order_types = get_sales_by_order_type_tr(start_date, end_date)
            if order_types:
                df_ot = pd.DataFrame(order_types)
                
                # Pie chart
                chart = alt_chart(df_ot).mark_arc(innerRadius=50).encode(
                    theta=alt.Theta('total_sales:Q', stack=True),
                    color=alt.Color('order_type:N', scale=alt.Scale(scheme='category20')),
                    tooltip=['order_type:N', alt.Tooltip('total_sales:Q', format='$,.0f')]
                ).properties(width=350, height=300)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No order type data available.")
        
        with col2:
            st.write("**Top Products**")
            st.caption("📊 Top 10 products by sales revenue for the selected year.")
            products = get_sales_by_product_tr(start_date, end_date, limit=10)
            if products:
                df_prod = pd.DataFrame(products)
                st.dataframe(
                    df_prod.rename(columns={
                        'product': 'Product',
                        'sales': 'Sales ($)',
                        'qty': 'Qty'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    }
                )
            else:
                st.info("No product data available.")
        
        st.markdown("---")
        
        # Sales by Department
        st.write("**Sales by Department**")
        st.caption("📊 Sales breakdown by product department/category for the selected year showing revenue and quantity sold.")
        departments = get_sales_by_department_tr(start_date, end_date)
        if departments:
            df_dept = pd.DataFrame(departments)
            st.dataframe(
                df_dept.rename(columns={
                    'department': 'Department',
                    'total_sales': 'Sales ($)',
                    'quantity': 'Quantity'
                }),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No department data available.")
    
    with tab2:
        st.subheader("Wine Club Yearly Dashboard")


# ============================================================================
# MONTHLY REPORTS
# ============================================================================
with period_tab2:
    st.header("Monthly Reports")
    
    # Month and Year selector
    today = datetime.now()
    col1, col2 = st.columns([1, 3])
    with col1:
        month = st.selectbox(
            "Month",
            options=list(range(1, 13)),
            index=today.month - 1,
            format_func=lambda x: calendar.month_name[x],
            key="monthly_month"
        )
    with col2:
        year = st.selectbox(
            "Year",
            options=list(range(today.year - 5, today.year + 1)),
            index=min(5, today.year - (today.year - 5)),
            key="monthly_year"
        )
    
    # Calculate date ranges
    first_day = datetime(year, month, 1)
    last_day = datetime(year, month, calendar.monthrange(year, month)[1])
    start_date = first_day.strftime('%Y-%m-%d')
    end_date = last_day.strftime('%Y-%m-%d')
    
    # Previous month for comparison
    if month == 1:
        prev_month = 12
        prev_year = year - 1
    else:
        prev_month = month - 1
        prev_year = year
    
    prev_first_day = datetime(prev_year, prev_month, 1)
    prev_last_day = datetime(prev_year, prev_month, calendar.monthrange(prev_year, prev_month)[1])
    prev_start_date = prev_first_day.strftime('%Y-%m-%d')
    prev_end_date = prev_last_day.strftime('%Y-%m-%d')
    
    # Previous year same month
    prev_year_start_date = datetime(year - 1, month, 1).strftime('%Y-%m-%d')
    prev_year_end_date = datetime(year - 1, month, calendar.monthrange(year - 1, month)[1]).strftime('%Y-%m-%d')
    
    # YTD dates
    ytd_start_date = f"{year}-01-01"
    prev_ytd_start_date = f"{year-1}-01-01"
    prev_ytd_end_date = f"{year-1}-12-31"
    
    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["Tasting Room", "Wine Club", "All DTC Sales"])
    
    with tab1:
        st.subheader("Tasting Room Monthly Dashboard")
        
        # Top KPI Row Widgets
        st.write("**Key Metrics**")
        col1, col2, col3, col4, col5, col6, col7 = st.columns(7)
        
        # TR Sales MTD
        tr_sales = get_tr_sales_mtd(start_date, end_date, prev_start_date, prev_end_date)
        with col1:
            delta_str = f"${tr_sales['delta']:,.0f} ({tr_sales['delta_pct']:.0f}%)" if tr_sales['delta'] >= 0 else f"-${abs(tr_sales['delta']):,.0f} ({abs(tr_sales['delta_pct']):.0f}%)"
            st.metric("TR Sales MTD", f"${tr_sales['current']:,.0f}", delta_str,
                     help="Total sales revenue from Tasting Room for the selected month. MTD = Month-to-Date. Delta shows change from previous month.")
        
        # Tasters MTD
        tasters = get_tasters_count(start_date, end_date, prev_year_start_date, prev_year_end_date)
        with col2:
            delta_str = f"{tasters['delta']:+,.0f} ({tasters['delta_pct']:.0f}%)" if tasters['delta'] >= 0 else f"{tasters['delta']:,.0f} ({abs(tasters['delta_pct']):.0f}%)"
            st.metric("Tasters MTD", f"{tasters['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases during the selected month. Delta shows change from same month last year.")
        
        # WC Signups MTD
        wc_signups = get_wc_signups_tr(start_date, end_date)
        with col3:
            st.metric("WC Signups MTD", f"{wc_signups:,}",
                     help="Number of new Wine Club members who signed up during the selected month from the Tasting Room channel.")
        
        # Wine AOV MTD
        wine_aov = get_wine_aov_tr(start_date, end_date)
        with col4:
            st.metric("Wine AOV MTD", f"${wine_aov:.0f}",
                     help="Average Order Value: Total Tasting Room sales divided by number of tasters for the selected month.")
        
        # Wine Order Conversion Rate
        conversion_rate = get_wine_order_conversion_rate(start_date, end_date)
        with col5:
            st.metric("Wine Order Conversion Rate", f"{conversion_rate:.2f}%",
                     help="Percentage of tasters who made a purchase (transactions with sales / total tasters) during the selected month.")
        
        # Sales YTD
        tr_sales_ytd = get_tr_sales_mtd(ytd_start_date, end_date, prev_ytd_start_date, prev_ytd_end_date)
        with col6:
            delta_str = f"${tr_sales_ytd['delta']:,.0f} ({tr_sales_ytd['delta_pct']:.0f}%)" if tr_sales_ytd['delta'] >= 0 else f"-${abs(tr_sales_ytd['delta']):,.0f} ({abs(tr_sales_ytd['delta_pct']):.0f}%)"
            st.metric("Sales YTD", f"${tr_sales_ytd['current']:,.0f}", delta_str,
                     help="Total Tasting Room sales from January 1st through the end of the selected month. YTD = Year-to-Date. Delta shows change from same period last year.")
        
        # Tasters YTD
        tasters_ytd = get_tasters_count(ytd_start_date, end_date, prev_ytd_start_date, prev_ytd_end_date)
        with col7:
            delta_str = f"{tasters_ytd['delta']:+,.0f} ({tasters_ytd['delta_pct']:.0f}%)" if tasters_ytd['delta'] >= 0 else f"{tasters_ytd['delta']:,.0f} ({abs(tasters_ytd['delta_pct']):.0f}%)"
            st.metric("Tasters YTD", f"{tasters_ytd['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases from January 1st through the end of the selected month. Delta shows change from same period last year.")
        
        st.markdown("---")
        
        # Sales by Day Chart
        st.write("**Sales by Day**")
        st.caption("📊 Daily sales breakdown for the selected month showing revenue by day. Helps identify peak sales days and patterns.")
        sales_by_day = get_sales_by_day_tr(start_date, end_date)
        if sales_by_day:
            df_day = pd.DataFrame(sales_by_day)
            df_day['sale_date'] = pd.to_datetime(df_day['sale_date'])
            df_day['day'] = df_day['sale_date'].dt.day
            
            chart = alt_chart(df_day).mark_bar().encode(
                x=alt.X('day:O', title='Day of Month'),
                y=alt.Y('daily_sales:Q', title='Sales ($)'),
                tooltip=['day:O', alt.Tooltip('daily_sales:Q', format='$,.0f')]
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No sales data available for this month.")
        
        st.markdown("---")
        
        # Sales by Associate Table
        st.write("**Sales by Associate**")
        st.caption("📊 Sales performance by associate/staff member for the selected month including total sales, tips, bottles sold, average order value, and Wine Club signups.")
        associates = get_sales_by_associate_tr(start_date, end_date)
        if associates:
            df_assoc = pd.DataFrame(associates)
            df_assoc = df_assoc.rename(columns={
                'associate': 'Name',
                'total_sales': 'Sales ($)',
                'total_tips': 'Tips ($)',
                'bottles_sold': 'Bottles',
                'avg_order_value': 'AOV',
                'wc_signups': 'WC Signups'
            })
            st.dataframe(
                df_assoc[['Name', 'Sales ($)', 'Tips ($)', 'Bottles', 'AOV', 'WC Signups']],
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    'Tips ($)': st.column_config.NumberColumn(format='$%.2f'),
                    'AOV': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No associate data available for this month.")
        
        st.markdown("---")
        
        # Sales by Customer Type
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Customer Type**")
            st.caption("📊 Sales breakdown by customer classification for the selected month showing revenue distribution and percentages.")
            customer_type_data = get_sales_by_customer_type_tr(start_date, end_date)
            if customer_type_data.get('combined'):
                df_ct = pd.DataFrame(customer_type_data['combined'])
                total_sales = df_ct['current_sales'].sum()
                df_ct['percentage'] = (df_ct['current_sales'] / total_sales * 100).round(1)
                
                # Display table
                st.dataframe(
                    df_ct[['customer_type', 'current_sales', 'percentage']].rename(columns={
                        'customer_type': 'Customer Type',
                        'current_sales': 'Sales ($)',
                        'percentage': '%'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                        '%': st.column_config.NumberColumn(format='%.1f%%')
                    }
                )
                
                # Bar chart
                chart = alt_chart(df_ct).mark_bar().encode(
                    x=alt.X('current_sales:Q', title='Sales ($)'),
                    y=alt.Y('customer_type:N', sort='-x', title='Customer Type'),
                    tooltip=['customer_type:N', alt.Tooltip('current_sales:Q', format='$,.0f'), 'percentage:Q']
                ).properties(height=250)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No customer type data available.")
        
        with col2:
            st.write("**Sales by Customer Type Performance**")
            st.caption("📊 Comparison of customer type sales for the selected month vs. the same month last year, showing growth/decline by customer segment.")
            customer_type_perf = get_sales_by_customer_type_tr(start_date, end_date, prev_year_start_date, prev_year_end_date)
            if customer_type_perf.get('combined'):
                df_perf = pd.DataFrame(customer_type_perf['combined'])
                df_perf = df_perf.rename(columns={
                    'customer_type': 'Customer',
                    'current_sales': 'MTD',
                    'previous_sales': 'Prev Year',
                    'delta': 'Change',
                    'delta_pct': '% Change'
                })
                
                # Format for display
                df_perf['MTD'] = df_perf['MTD'].apply(lambda x: f"${x:,.0f}")
                df_perf['Prev Year'] = df_perf['Prev Year'].apply(lambda x: f"${x:,.0f}")
                df_perf['Change'] = df_perf['Change'].apply(lambda x: f"${x:+,.0f}" if x >= 0 else f"-${abs(x):,.0f}")
                df_perf['% Change'] = df_perf['% Change'].apply(lambda x: f"{x:+.1f}%")
                
                st.dataframe(df_perf, use_container_width=True, hide_index=True)
            else:
                st.info("No performance data available.")
        
        st.markdown("---")
        
        # Sales by Order Type and Product
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Order Type**")
            st.caption("📊 Sales breakdown by product category for the selected month: Bottle, Food, Tastings, and Other.")
            order_types = get_sales_by_order_type_tr(start_date, end_date)
            if order_types:
                df_ot = pd.DataFrame(order_types)
                
                # Pie chart
                chart = alt_chart(df_ot).mark_arc(innerRadius=50).encode(
                    theta=alt.Theta('total_sales:Q', stack=True),
                    color=alt.Color('order_type:N', scale=alt.Scale(scheme='category20')),
                    tooltip=['order_type:N', alt.Tooltip('total_sales:Q', format='$,.0f')]
                ).properties(width=350, height=300)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No order type data available.")
        
        with col2:
            st.write("**Top Products**")
            st.caption("📊 Top 10 products by sales revenue for the selected month.")
            products = get_sales_by_product_tr(start_date, end_date, limit=10)
            if products:
                df_prod = pd.DataFrame(products)
                st.dataframe(
                    df_prod.rename(columns={
                        'product': 'Product',
                        'sales': 'Sales ($)',
                        'qty': 'Qty'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    }
                )
            else:
                st.info("No product data available.")
        
        st.markdown("---")
        
        # Sales by Department
        st.write("**Sales by Department**")
        st.caption("📊 Sales breakdown by product department/category for the selected month showing revenue and quantity sold.")
        departments = get_sales_by_department_tr(start_date, end_date)
        if departments:
            df_dept = pd.DataFrame(departments)
            st.dataframe(
                df_dept.rename(columns={
                    'department': 'Department',
                    'total_sales': 'Sales ($)',
                    'quantity': 'Quantity'
                }),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No department data available.")
    
    with tab2:
        st.subheader("Wine Club Monthly Dashboard")
        
        # KPI Row Widgets
        st.write("**Key Metrics**")
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        
        # WC Sales YTD
        wc_sales_ytd = get_wc_sales_ytd(ytd_start_date, end_date, prev_ytd_start_date, prev_ytd_end_date)
        with col1:
            delta_str = f"${wc_sales_ytd['delta']:,.0f} ({wc_sales_ytd['delta_pct']:.0f}%)" if wc_sales_ytd['delta'] >= 0 else f"-${abs(wc_sales_ytd['delta']):,.0f} ({abs(wc_sales_ytd['delta_pct']):.0f}%)"
            st.metric("WC Sales YTD", f"${wc_sales_ytd['current']:,.0f}", delta_str,
                     help="Total Wine Club sales from January 1st through the end of the selected month. YTD = Year-to-Date. Delta shows change from same period last year.")
        
        # WC Active Members YTD
        wc_members = get_wc_active_members_ytd(end_date, prev_year_end_date)
        with col2:
            delta_str = f"{wc_members['delta']:+d} ({wc_members['delta_pct']:.0f}%)" if wc_members['delta'] >= 0 else f"{wc_members['delta']:d} ({abs(wc_members['delta_pct']):.0f}%)"
            st.metric("WC Active Members", f"{wc_members['current']:,}", delta_str,
                     help="Total count of active Wine Club members (members who have not cancelled) as of the end of the selected month. Delta shows change from same month last year.")
        
        # WC Signups YTD
        wc_signups_ytd = get_wc_signups_ytd(ytd_start_date, end_date, prev_ytd_start_date, prev_ytd_end_date)
        with col3:
            delta_str = f"{wc_signups_ytd['delta']:+d}" if wc_signups_ytd['delta'] >= 0 else f"{wc_signups_ytd['delta']:d}"
            st.metric("WC Signups YTD", f"{wc_signups_ytd['current']:,}", delta_str,
                     help="Total number of new Wine Club members who signed up from January 1st through the end of the selected month. Delta shows change from same period last year.")
        
        # Added YTD
        wc_status = get_wc_added_cancelled_on_hold_ytd(ytd_start_date, end_date)
        with col4:
            st.metric("Added YTD", f"{wc_status['added']:,}",
                     help="Total number of Wine Club members added from January 1st through the end of the selected month.")
        
        # Cancelled YTD
        with col5:
            st.metric("Cancelled YTD", f"{wc_status['cancelled']:,}",
                     help="Total number of Wine Club members who cancelled from January 1st through the end of the selected month.")
        
        # On Hold
        with col6:
            st.metric("On Hold", f"{wc_status['on_hold']:,}",
                     help="Number of Wine Club members currently on hold status.")
        
        st.markdown("---")
        
        # Average Metrics Block
        st.write("**Average Metrics**")
        avg_metrics = get_wc_avg_metrics(year)
        avg_col1, avg_col2, avg_col3, avg_col4 = st.columns(4)
        
        with avg_col1:
            st.metric("Wine AOV", f"${avg_metrics['wine_aov']:.0f}",
                     help="Average order value for Wine Club orders during the selected year.")
        with avg_col2:
            st.metric("AVG Tenure (Months)", f"{avg_metrics['avg_tenure_months']:.2f}",
                     help="Average number of months that active Wine Club members have been members (calculated from signup date).")
        with avg_col3:
            st.metric("AVG Lifetime Value", f"${avg_metrics['avg_lifetime_value']:,.0f}",
                     help="Average total revenue per Wine Club member across all their orders (lifetime value).")
        with avg_col4:
            st.metric("TR WC Conversion Rate", f"{avg_metrics['conversion_rate']:.2f}%",
                     help="Percentage of Tasting Room customers who converted to Wine Club members during the selected year (signups / tasters).")
        
        st.markdown("---")
        
        # WC Sales by Month Bar Graph
        st.write("**WC Sales by Month**")
        st.caption("📊 Monthly Wine Club sales breakdown for the selected year. Compares current year vs. prior year to show trends.")
        wc_sales_monthly = get_wc_sales_by_month(year, year - 1)
        if wc_sales_monthly.get('current'):
            df_wc_sales = pd.DataFrame(wc_sales_monthly['current'])
            df_wc_sales['month'] = pd.to_datetime(df_wc_sales['month'])
            df_wc_sales['month_name'] = df_wc_sales['month'].dt.strftime('%b')
            
            # Add previous year data if available
            if wc_sales_monthly.get('previous'):
                df_prev = pd.DataFrame(wc_sales_monthly['previous'])
                df_prev['month'] = pd.to_datetime(df_prev['month'])
                df_prev['month_name'] = df_prev['month'].dt.strftime('%b')
                
                # Combine for comparison
                df_combined = pd.merge(
                    df_wc_sales[['month_name', 'monthly_sales']].rename(columns={'monthly_sales': 'This Year'}),
                    df_prev[['month_name', 'monthly_sales']].rename(columns={'monthly_sales': 'Prior Year'}),
                    on='month_name',
                    how='outer'
                ).fillna(0)
                
                chart = alt_chart(df_combined.melt(id_vars='month_name', var_name='Year', value_name='Sales')).mark_bar().encode(
                    x=alt.X('month_name:O', title='Month'),
                    y=alt.Y('Sales:Q', title='Sales ($)'),
                    color='Year:N',
                    tooltip=['month_name:O', 'Year:N', alt.Tooltip('Sales:Q', format='$,.0f')]
                ).properties(width=700, height=300)
            else:
                chart = alt_chart(df_wc_sales).mark_bar().encode(
                    x=alt.X('month_name:O', title='Month'),
                    y=alt.Y('monthly_sales:Q', title='Sales ($)'),
                    tooltip=['month_name:O', alt.Tooltip('monthly_sales:Q', format='$,.0f')]
                ).properties(width=700, height=300)
            
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No Wine Club sales data available for this year.")
        
        st.markdown("---")
        
        # WC Active Members Line Graph
        st.write("**WC Active Members**")
        st.caption("📊 Monthly trend of active Wine Club members throughout the selected year showing membership growth over time.")
        wc_members_trend = get_wc_active_members_trend(year)
        if wc_members_trend:
            df_members = pd.DataFrame(wc_members_trend)
            df_members['month'] = pd.to_datetime(df_members['month'])
            df_members['month_name'] = df_members['month'].dt.strftime('%b')
            
            chart = alt_chart(df_members).mark_line(point=True).encode(
                x=alt.X('month_name:O', title='Month'),
                y=alt.Y('active_members:Q', title='Active Members'),
                tooltip=['month_name:O', 'active_members:Q']
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No active members trend data available.")
        
        st.markdown("---")
        
        # TR WC Conversion Rate Line Graph
        st.write("**TR WC Conversion Rate**")
        st.caption("📊 Monthly conversion rate trend showing the percentage of Tasting Room customers who signed up for Wine Club. Compares current year vs. prior year.")
        conversion_trend = get_wc_conversion_rate_trend(year, year - 1)
        if conversion_trend.get('current'):
            df_conv = pd.DataFrame(conversion_trend['current'])
            
            # Add previous year if available
            if conversion_trend.get('previous'):
                df_prev_conv = pd.DataFrame(conversion_trend['previous'])
                df_combined_conv = pd.merge(
                    df_conv[['month', 'conversion_rate']].rename(columns={'conversion_rate': 'This Year'}),
                    df_prev_conv[['month', 'conversion_rate']].rename(columns={'conversion_rate': 'Prior Year'}),
                    on='month',
                    how='outer'
                ).fillna(0)
                
                chart = alt_chart(df_combined_conv.melt(id_vars='month', var_name='Year', value_name='Rate')).mark_line(point=True).encode(
                    x=alt.X('month:O', title='Month'),
                    y=alt.Y('Rate:Q', title='Conversion Rate (%)'),
                    color='Year:N',
                    tooltip=['month:O', 'Year:N', alt.Tooltip('Rate:Q', format='.2f')]
                ).properties(width=700, height=300)
            else:
                chart = alt_chart(df_conv).mark_line(point=True).encode(
                    x=alt.X('month:O', title='Month'),
                    y=alt.Y('conversion_rate:Q', title='Conversion Rate (%)'),
                    tooltip=['month:O', alt.Tooltip('conversion_rate:Q', format='.2f')]
                ).properties(width=700, height=300)
            
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No conversion rate trend data available.")
        
        st.markdown("---")
        
        # Top 10 Clubs Table
        st.write("**Top 10 Clubs by Sales**")
        st.caption("📊 Top 10 Wine Clubs ranked by year-to-date sales with member metrics including active members, additions, cancellations, and average tenure.")
        top_clubs = get_top_clubs_by_sales(year, limit=10)
        if top_clubs:
            df_clubs = pd.DataFrame(top_clubs)
            st.dataframe(
                df_clubs.rename(columns={
                    'club': 'Club',
                    'ytd_sales': 'YTD Sales',
                    'active_members': 'Active Members',
                    'on_hold_members': 'On Hold Members',
                    'added_members': 'Added Members YTD',
                    'cancelled_members': 'Cancelled Members YTD',
                    'avg_tenure_months': 'AVG Tenure (months)'
                }),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'YTD Sales': st.column_config.NumberColumn(format='$%.2f'),
                    'AVG Tenure (months)': st.column_config.NumberColumn(format='%.2f')
                }
            )
        else:
            st.info("No club data available.")
    
    with tab3:
        st.subheader("All DTC Sales Monthly Dashboard")
        
        # Top KPI Row Widgets
        st.write("**Key Metrics**")
        col1, col2, col3, col4 = st.columns(4)
        
        # DTC Sales MTD
        dtc_sales = get_dtc_sales_mtd(start_date, end_date, prev_start_date, prev_end_date)
        with col1:
            delta_str = f"${dtc_sales['delta']:,.0f} ({dtc_sales['delta_pct']:.0f}%)" if dtc_sales['delta'] >= 0 else f"-${abs(dtc_sales['delta']):,.0f} ({abs(dtc_sales['delta_pct']):.0f}%)"
            st.metric("DTC Sales MTD", f"${dtc_sales['current']:,.0f}", delta_str,
                     help="Total sales revenue from all Direct-to-Consumer channels (Tasting Room, Wine Club, Online, etc.) for the selected month. MTD = Month-to-Date. Delta shows change from previous month.")
        
        # Tasters MTD
        with col2:
            delta_str = f"{tasters['delta']:+,.0f} ({tasters['delta_pct']:.0f}%)" if tasters['delta'] >= 0 else f"{tasters['delta']:,.0f} ({abs(tasters['delta_pct']):.0f}%)"
            st.metric("Tasters MTD", f"{tasters['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases during the selected month. Delta shows change from same month last year.")
        
        # DTC Sales YTD
        dtc_sales_ytd = get_dtc_sales_mtd(ytd_start_date, end_date, prev_ytd_start_date, prev_ytd_end_date)
        with col3:
            delta_str = f"${dtc_sales_ytd['delta']:,.0f} ({dtc_sales_ytd['delta_pct']:.0f}%)" if dtc_sales_ytd['delta'] >= 0 else f"-${abs(dtc_sales_ytd['delta']):,.0f} ({abs(dtc_sales_ytd['delta_pct']):.0f}%)"
            st.metric("DTC Sales YTD", f"${dtc_sales_ytd['current']:,.0f}", delta_str,
                     help="Total DTC sales from January 1st through the end of the selected month. YTD = Year-to-Date. Delta shows change from same period last year.")
        
        # Tasters YTD
        with col4:
            delta_str = f"{tasters_ytd['delta']:+,.0f} ({tasters_ytd['delta_pct']:.0f}%)" if tasters_ytd['delta'] >= 0 else f"{tasters_ytd['delta']:,.0f} ({abs(tasters_ytd['delta_pct']):.0f}%)"
            st.metric("Tasters YTD", f"{tasters_ytd['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases from January 1st through the end of the selected month. Delta shows change from same period last year.")
        
        st.markdown("---")
        
        # Sales by Channel
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Channel**")
            st.caption("📊 Sales breakdown by channel (Tasting Room, Wine Club, Online, etc.) for the selected month showing revenue distribution.")
            channel_data = get_dtc_sales_by_channel(start_date, end_date, prev_year_start_date, prev_year_end_date)
            if channel_data.get('combined'):
                df_channel = pd.DataFrame(channel_data['combined'])
                total_sales = df_channel['current_sales'].sum()
                df_channel['percentage'] = (df_channel['current_sales'] / total_sales * 100).round(1)
                
                # Donut chart
                chart = alt_chart(df_channel).mark_arc(innerRadius=50).encode(
                    theta=alt.Theta('current_sales:Q', stack=True),
                    color=alt.Color('channel:N', scale=alt.Scale(scheme='category20')),
                    tooltip=['channel:N', alt.Tooltip('current_sales:Q', format='$,.0f'), 'percentage:Q']
                ).properties(width=350, height=300)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No channel data available.")
        
        with col2:
            st.write("**Sales by Channel Performance**")
            st.caption("📊 Comparison of channel sales for the selected month vs. the same month last year, showing growth/decline by channel.")
            if channel_data.get('combined'):
                df_channel_perf = pd.DataFrame(channel_data['combined'])
                df_channel_perf = df_channel_perf.rename(columns={
                    'channel': 'Channel',
                    'current_sales': 'MTD',
                    'previous_sales': 'Prev Year',
                    'delta': 'Change',
                    'delta_pct': '% Change'
                })
                
                # Format for display
                df_channel_perf['MTD'] = df_channel_perf['MTD'].apply(lambda x: f"${x:,.0f}")
                df_channel_perf['Prev Year'] = df_channel_perf['Prev Year'].apply(lambda x: f"${x:,.0f}")
                df_channel_perf['Change'] = df_channel_perf['Change'].apply(lambda x: f"${x:+,.0f}" if x >= 0 else f"-${abs(x):,.0f}")
                df_channel_perf['% Change'] = df_channel_perf['% Change'].apply(lambda x: f"{x:+.1f}%")
                
                st.dataframe(df_channel_perf, use_container_width=True, hide_index=True)
            else:
                st.info("No channel performance data available.")
        
        st.markdown("---")
        
        # Sales by Day Chart
        st.write("**Sales by Day**")
        st.caption("📊 Daily sales breakdown for all DTC channels during the selected month showing revenue by day.")
        dtc_sales_day = get_dtc_sales_by_day(start_date, end_date)
        if dtc_sales_day:
            df_dtc_day = pd.DataFrame(dtc_sales_day)
            df_dtc_day['sale_date'] = pd.to_datetime(df_dtc_day['sale_date'])
            df_dtc_day['day'] = df_dtc_day['sale_date'].dt.day
            
            chart = alt_chart(df_dtc_day).mark_bar().encode(
                x=alt.X('day:O', title='Day of Month'),
                y=alt.Y('daily_sales:Q', title='Sales ($)'),
                tooltip=['day:O', alt.Tooltip('daily_sales:Q', format='$,.0f')]
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No daily sales data available for this month.")
        
        st.markdown("---")
        
        # Sales by Associate and Customer Type
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Associate**")
            st.caption("📊 Sales performance by associate/staff member across all DTC channels for the selected month.")
            dtc_associates = get_sales_by_associate_tr(start_date, end_date)
            if dtc_associates:
                df_dtc_assoc = pd.DataFrame(dtc_associates)
                st.dataframe(
                    df_dtc_assoc[['associate', 'total_sales', 'total_tips', 'bottles_sold', 'avg_order_value']].rename(columns={
                        'associate': 'Name',
                        'total_sales': 'Sales ($)',
                        'total_tips': 'Tips ($)',
                        'bottles_sold': 'Bottles',
                        'avg_order_value': 'AOV'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                        'Tips ($)': st.column_config.NumberColumn(format='$%.2f'),
                        'AOV': st.column_config.NumberColumn(format='$%.2f'),
                    }
                )
            else:
                st.info("No associate data available.")
        
        with col2:
            st.write("**Sales by Customer Type**")
            st.caption("📊 Sales breakdown by customer classification across all DTC channels for the selected month.")
            dtc_customer_type = get_sales_by_customer_type(start_date, end_date)
            if dtc_customer_type:
                df_dtc_ct = pd.DataFrame(dtc_customer_type)
                total = df_dtc_ct['sales'].sum()
                df_dtc_ct['percentage'] = (df_dtc_ct['sales'] / total * 100).round(1)
                
                # Bar chart
                chart = alt_chart(df_dtc_ct).mark_bar().encode(
                    x=alt.X('sales:Q', title='Sales ($)'),
                    y=alt.Y('customer_type:N', sort='-x', title='Customer Type'),
                    tooltip=['customer_type:N', alt.Tooltip('sales:Q', format='$,.0f'), 'percentage:Q']
                ).properties(height=250)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No customer type data available.")
        
        st.markdown("---")
        
        # Sales by Product and Department
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Top Products**")
            st.caption("📊 Top 10 products by sales revenue across all DTC channels for the selected month.")
            dtc_products = get_sales_by_product(start_date, end_date, limit=10)
            if dtc_products:
                df_dtc_prod = pd.DataFrame(dtc_products)
                st.dataframe(
                    df_dtc_prod.rename(columns={
                        'product': 'Product',
                        'sales': 'Sales ($)',
                        'quantity': 'Qty'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    }
                )
            else:
                st.info("No product data available.")
        
        with col2:
            st.write("**Sales by Department**")
            st.caption("📊 Sales breakdown by product department/category across all DTC channels for the selected month.")
            dtc_dept = get_sales_by_department_tr(start_date, end_date)
            if dtc_dept:
                df_dtc_dept = pd.DataFrame(dtc_dept)
                st.dataframe(
                    df_dtc_dept.rename(columns={
                        'department': 'Department',
                        'total_sales': 'Sales ($)',
                        'quantity': 'Quantity'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    }
                )
            else:
                st.info("No department data available.")


# ============================================================================
# DAILY REPORTS
# ============================================================================
with period_tab3:
    st.header("Daily Reports")
    
    # Date selector - moved to main content area
    today = datetime.now()
    selected_date = st.date_input(
        "Select Date",
        value=today,
        max_value=today,
        key="daily_date"
    )
    
    # Calculate date ranges for single day
    start_date = selected_date.strftime('%Y-%m-%d')
    end_date = selected_date.strftime('%Y-%m-%d')
    
    # Previous day for comparison
    prev_date = selected_date - timedelta(days=1)
    prev_start_date = prev_date.strftime('%Y-%m-%d')
    prev_end_date = prev_date.strftime('%Y-%m-%d')
    
    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["Tasting Room", "Wine Club", "All DTC Sales"])
    
    with tab1:
        st.subheader("Tasting Room Daily Dashboard")
        
        # Top KPI Row Widgets
        col1, col2, col3, col4, col5 = st.columns(5)
        
        # TR Sales Today
        tr_sales = get_tr_sales_mtd(start_date, end_date, prev_start_date, prev_end_date)
        with col1:
            delta_str = f"${tr_sales['delta']:,.0f} ({tr_sales['delta_pct']:.0f}%)" if tr_sales['delta'] >= 0 else f"-${abs(tr_sales['delta']):,.0f} ({abs(tr_sales['delta_pct']):.0f}%)"
            st.metric("TR Sales Today", f"${tr_sales['current']:,.0f}", delta_str,
                     help="Total sales revenue from Tasting Room for the selected date. Delta shows change from previous day.")
        
        # Tasters Today
        tasters = get_tasters_count(start_date, end_date, prev_start_date, prev_end_date)
        with col2:
            delta_str = f"{tasters['delta']:+,.0f}" if tasters['delta'] >= 0 else f"{tasters['delta']:,.0f}"
            st.metric("Tasters Today", f"{tasters['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases on the selected date.")
        
        # WC Signups Today
        wc_signups = get_wc_signups_tr(start_date, end_date)
        with col3:
            st.metric("WC Signups Today", f"{wc_signups:,}",
                     help="Number of new Wine Club members who signed up on the selected date from the Tasting Room channel.")
        
        # Wine AOV Today
        wine_aov = get_wine_aov_tr(start_date, end_date)
        with col4:
            st.metric("Wine AOV Today", f"${wine_aov:.0f}",
                     help="Average Order Value: Total Tasting Room sales divided by number of tasters for the selected date.")
        
        # Wine Order Conversion Rate Today
        conversion_rate = get_wine_order_conversion_rate(start_date, end_date)
        with col5:
            st.metric("Wine Order Conversion Rate", f"{conversion_rate:.2f}%",
                     help="Percentage of tasters who made a purchase (transactions with sales / total tasters).")
        
        st.markdown("---")
        
        # Sales by Hour Chart
        st.subheader("Sales by Hour")
        st.caption("📊 Breakdown of sales by hour of day for the selected date. Shows peak sales times.")
        sales_by_hour = get_sales_by_hour(start_date, end_date)
        if sales_by_hour:
            df_hour = pd.DataFrame(sales_by_hour)
            chart = alt_chart(df_hour).mark_bar().encode(
                x=alt.X('hour:O', title='Hour'),
                y=alt.Y('total_sales:Q', title='Sales ($)'),
                tooltip=['hour:O', alt.Tooltip('total_sales:Q', format='$,.0f'), 'order_count:Q']
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No hourly sales data available for this date.")
        
        st.markdown("---")
        
        # Sales by Associate Table
        st.write("**Sales by Associate**")
        st.caption("📊 Sales performance by associate/staff member for the selected year including total sales, tips, bottles sold, average order value, and Wine Club signups.")
        associates = get_sales_by_associate_tr(start_date, end_date)
        if associates:
            df_assoc = pd.DataFrame(associates)
            df_assoc = df_assoc.rename(columns={
                'associate': 'Name',
                'total_sales': 'Sales ($)',
                'total_tips': 'Tips ($)',
                'bottles_sold': 'Bottles',
                'avg_order_value': 'AOV',
                'wc_signups': 'WC Signups'
            })
            st.dataframe(
                df_assoc[['Name', 'Sales ($)', 'Tips ($)', 'Bottles', 'AOV', 'WC Signups']],
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    'Tips ($)': st.column_config.NumberColumn(format='$%.2f'),
                    'AOV': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No associate data available for this year.")
        
        st.markdown("---")
        
        # Sales by Customer Type
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Customer Type**")
            st.caption("📊 Sales breakdown by customer classification for the selected year showing revenue distribution and percentages.")
            customer_type_data = get_sales_by_customer_type_tr(start_date, end_date)
            if customer_type_data.get('combined'):
                df_ct = pd.DataFrame(customer_type_data['combined'])
                total_sales = df_ct['current_sales'].sum()
                df_ct['percentage'] = (df_ct['current_sales'] / total_sales * 100).round(1)
                
                # Display table
                st.dataframe(
                    df_ct[['customer_type', 'current_sales', 'percentage']].rename(columns={
                        'customer_type': 'Customer Type',
                        'current_sales': 'Sales ($)',
                        'percentage': '%'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                        '%': st.column_config.NumberColumn(format='%.1f%%')
                    }
                )
                
                # Bar chart
                chart = alt_chart(df_ct).mark_bar().encode(
                    x=alt.X('current_sales:Q', title='Sales ($)'),
                    y=alt.Y('customer_type:N', sort='-x', title='Customer Type'),
                    tooltip=['customer_type:N', alt.Tooltip('current_sales:Q', format='$,.0f'), 'percentage:Q']
                ).properties(height=250)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No customer type data available.")
        
        with col2:
            st.write("**Sales by Customer Type Performance**")
            st.caption("📊 Comparison of customer type sales for the selected year vs. the prior year, showing growth/decline by customer segment.")
            customer_type_perf = get_sales_by_customer_type_tr(start_date, end_date, prev_year_start_date, prev_year_end_date)
            if customer_type_perf.get('combined'):
                df_perf = pd.DataFrame(customer_type_perf['combined'])
                df_perf = df_perf.rename(columns={
                    'customer_type': 'Customer',
                    'current_sales': 'YTD',
                    'previous_sales': 'Prev Year',
                    'delta': 'Change',
                    'delta_pct': '% Change'
                })
                
                # Format for display
                df_perf['YTD'] = df_perf['YTD'].apply(lambda x: f"${x:,.0f}")
                df_perf['Prev Year'] = df_perf['Prev Year'].apply(lambda x: f"${x:,.0f}")
                df_perf['Change'] = df_perf['Change'].apply(lambda x: f"${x:+,.0f}" if x >= 0 else f"-${abs(x):,.0f}")
                df_perf['% Change'] = df_perf['% Change'].apply(lambda x: f"{x:+.1f}%")
                
                st.dataframe(df_perf, use_container_width=True, hide_index=True)
            else:
                st.info("No performance data available.")
        
        st.markdown("---")
        
        # Sales by Order Type and Product
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Sales by Order Type**")
            st.caption("📊 Sales breakdown by product category for the selected year: Bottle, Food, Tastings, and Other.")
            order_types = get_sales_by_order_type_tr(start_date, end_date)
            if order_types:
                df_ot = pd.DataFrame(order_types)
                
                # Pie chart
                chart = alt_chart(df_ot).mark_arc(innerRadius=50).encode(
                    theta=alt.Theta('total_sales:Q', stack=True),
                    color=alt.Color('order_type:N', scale=alt.Scale(scheme='category20')),
                    tooltip=['order_type:N', alt.Tooltip('total_sales:Q', format='$,.0f')]
                ).properties(width=350, height=300)
                st.altair_chart(chart, use_container_width=True)
            else:
                st.info("No order type data available.")
        
        with col2:
            st.write("**Top Products**")
            st.caption("📊 Top 10 products by sales revenue for the selected year.")
            products = get_sales_by_product_tr(start_date, end_date, limit=10)
            if products:
                df_prod = pd.DataFrame(products)
                st.dataframe(
                    df_prod.rename(columns={
                        'product': 'Product',
                        'sales': 'Sales ($)',
                        'qty': 'Qty'
                    }),
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    }
                )
            else:
                st.info("No product data available.")
        
        st.markdown("---")
        
        # Sales by Department
        st.write("**Sales by Department**")
        st.caption("📊 Sales breakdown by product department/category for the selected year showing revenue and quantity sold.")
        departments = get_sales_by_department_tr(start_date, end_date)
        if departments:
            df_dept = pd.DataFrame(departments)
            st.dataframe(
                df_dept.rename(columns={
                    'department': 'Department',
                    'total_sales': 'Sales ($)',
                    'quantity': 'Quantity'
                }),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No department data available.")
    
    with tab2:
        st.subheader("Wine Club Daily Dashboard")
        
        # KPI Row Widgets
        col1, col2, col3, col4, col5 = st.columns(5)
        
        # WC Sales Today
        wc_sales_day = get_wc_sales_ytd(start_date, end_date, prev_start_date, prev_end_date)
        with col1:
            delta_str = f"${wc_sales_day['delta']:,.0f}" if wc_sales_day['delta'] >= 0 else f"-${abs(wc_sales_day['delta']):,.0f}"
            st.metric("WC Sales Today", f"${wc_sales_day['current']:,.0f}", delta_str,
                     help="Total sales revenue from Wine Club orders for the selected date. Delta shows change from previous day.")
        
        # WC Active Members Today (snapshot)
        wc_members = get_wc_active_members_ytd(end_date)
        with col2:
            st.metric("WC Active Members", f"{wc_members['current']:,}",
                     help="Total count of active Wine Club members (members who have not cancelled) as of the selected date.")
        
        # WC Signups Today
        with col3:
            st.metric("WC Signups Today", f"{wc_signups:,}",
                     help="Number of new Wine Club members who signed up on the selected date.")
        
        # Added Today (placeholder - would need daily breakdown)
        with col4:
            st.metric("Added Today", "0",
                     help="Number of Wine Club members added on the selected date.")
        
        # Cancelled Today (placeholder - would need daily breakdown)
        with col5:
            st.metric("Cancelled Today", "0",
                     help="Number of Wine Club members who cancelled on the selected date.")
        
        st.markdown("---")
        
        # Sales by Hour (if available)
        st.subheader("Wine Club Sales by Hour")
        st.caption("📊 Breakdown of Wine Club sales by hour of day for the selected date.")
        sales_by_hour = get_sales_by_hour(start_date, end_date)
        if sales_by_hour:
            df_hour = pd.DataFrame(sales_by_hour)
            chart = alt_chart(df_hour).mark_bar().encode(
                x=alt.X('hour:O', title='Hour'),
                y=alt.Y('total_sales:Q', title='Sales ($)'),
                tooltip=['hour:O', alt.Tooltip('total_sales:Q', format='$,.0f'), 'order_count:Q']
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No hourly sales data available for this date.")
    
    with tab3:
        st.subheader("All DTC Sales Daily Dashboard")
        
        # Top KPI Row Widgets
        col1, col2, col3 = st.columns(3)
        
        # DTC Sales Today
        dtc_sales = get_dtc_sales_mtd(start_date, end_date, prev_start_date, prev_end_date)
        with col1:
            delta_str = f"${dtc_sales['delta']:,.0f}" if dtc_sales['delta'] >= 0 else f"-${abs(dtc_sales['delta']):,.0f}"
            st.metric("DTC Sales Today", f"${dtc_sales['current']:,.0f}", delta_str,
                     help="Total sales revenue from all Direct-to-Consumer channels (Tasting Room, Wine Club, Online, etc.) for the selected date. Delta shows change from previous day.")
        
        # Tasters Today
        with col2:
            delta_str = f"{tasters['delta']:+,.0f}" if tasters['delta'] >= 0 else f"{tasters['delta']:,.0f}"
            st.metric("Tasters Today", f"{tasters['current']:,}", delta_str,
                     help="Count of distinct customers who made Tasting Room purchases on the selected date.")
        
        # WC Signups Today
        with col3:
            st.metric("WC Signups Today", f"{wc_signups:,}",
                     help="Number of new Wine Club members who signed up on the selected date.")
        
        st.markdown("---")
        
        # Sales by Hour Chart
        st.subheader("All DTC Sales by Hour")
        st.caption("📊 Breakdown of all DTC sales by hour of day for the selected date. Shows peak sales times across all channels.")
        sales_by_hour = get_sales_by_hour(start_date, end_date)
        if sales_by_hour:
            df_hour = pd.DataFrame(sales_by_hour)
            chart = alt_chart(df_hour).mark_bar().encode(
                x=alt.X('hour:O', title='Hour'),
                y=alt.Y('total_sales:Q', title='Sales ($)'),
                tooltip=['hour:O', alt.Tooltip('total_sales:Q', format='$,.0f'), 'order_count:Q']
            ).properties(width=700, height=300)
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No hourly sales data available for this date.")
        
        st.markdown("---")
        
        # Sales by Customer Type
        st.subheader("Sales by Customer Type")
        st.caption("📊 Sales breakdown by customer classification across all DTC channels showing revenue distribution and percentages.")
        dtc_customer_type = get_sales_by_customer_type(start_date, end_date)
        if dtc_customer_type:
            df_dtc_ct = pd.DataFrame(dtc_customer_type)
            total = df_dtc_ct['sales'].sum()
            df_dtc_ct['percentage'] = (df_dtc_ct['sales'] / total * 100).round(1)
            
            # Bar chart
            chart = alt_chart(df_dtc_ct).mark_bar().encode(
                x=alt.X('sales:Q', title='Sales ($)'),
                y=alt.Y('customer_type:N', sort='-x', title='Customer Type'),
                tooltip=['customer_type:N', alt.Tooltip('sales:Q', format='$,.0f'), 'percentage:Q']
            ).properties(height=300)
            st.altair_chart(chart, use_container_width=True)
            
            # Table
            st.dataframe(
                df_dtc_ct[['customer_type', 'sales', 'percentage']].rename(columns={
                    'customer_type': 'Customer Type',
                    'sales': 'Sales ($)',
                    'percentage': '%'
                }),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                    '%': st.column_config.NumberColumn(format='%.1f%%')
                }
            )
        else:
            st.info("No customer type data available.")
        
        st.markdown("---")
        
        # Top Products
        st.subheader("Top Products")
        st.caption("📊 Top 10 products by sales revenue across all DTC channels for the selected date.")
        dtc_products = get_sales_by_product(start_date, end_date, limit=10)
        if dtc_products:
            df_dtc_prod = pd.DataFrame(dtc_products)
            st.dataframe(
                df_dtc_prod.rename(columns={
                    'product': 'Product',
                    'sales': 'Sales ($)',
                    'quantity': 'Qty'
                }),
                use_container_width=True,
                hide_index=True,
                column_config={
                    'Sales ($)': st.column_config.NumberColumn(format='$%.2f'),
                }
            )
        else:
            st.info("No product data available.")

# Add settings button at bottom of sidebar
render_sidebar_settings()
