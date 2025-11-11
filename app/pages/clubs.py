import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import altair as alt
from datetime import datetime, date
from app.middleware import require_authentication
from app.core.tenant_context import TenantContext
from app.components.ui import render_dashboard_page, format_dataframe_for_display
from app.db.database import get_cached_engine
from app.utils.dataframe import ensure_pandas_df

st.set_page_config(page_title="Clubs • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get organization context
organization_id = TenantContext.require_organization()

# Shared layout
render_dashboard_page(
    "Wine Clubs",
    "Members and monthly report from your organization's data.",
)

engine = get_cached_engine()

col1, col2 = st.columns(2)
with col1:
    st.subheader("Clubs")
    st.caption("Wine club configurations")
    try:
        with engine.begin() as conn:
            # Filter by organization_id
            try:
                clubs_df = pd.read_sql_query(
                    text("SELECT id, clubName, buildShipmentMode FROM wine_clubs WHERE organization_id = :org_id ORDER BY clubName"),
                    conn,
                    params={"org_id": organization_id},
                )
            except OperationalError:
                # Fallback if organization_id column doesn't exist
                clubs_df = pd.read_sql_query(
                    text("SELECT id, clubName, buildShipmentMode FROM wine_clubs ORDER BY clubName"),
                    conn,
                )
    except OperationalError:
        st.info("No wine clubs yet. Run Refresh on Overview.")
        clubs_df = pd.DataFrame(columns=["id", "clubName", "buildShipmentMode"])
    
    if not clubs_df.empty:
        clubs_df_formatted = format_dataframe_for_display(clubs_df)
        st.dataframe(clubs_df_formatted, use_container_width=True, hide_index=True)
    else:
        st.info("No wine clubs yet. Run Refresh on Overview.")

with col2:
    col_subheader, col_help = st.columns([10, 1])
    with col_subheader:
        st.subheader("At Risk Club Members")
        st.caption("Members who may be at risk of canceling based on purchase activity")
    with col_help:
        help_text = """A member is identified as "at risk" if they meet **any** of these criteria:

- **No purchases**: Member has never made a purchase since joining
- **No purchase in 90+ days**: Member hasn't purchased anything in the last 90 days
- **Low purchase frequency**: Member has made fewer than 3 total orders

These members may be losing interest in the wine club and could be at risk of canceling."""
        # Use metric with help to show native Streamlit help icon
        st.metric("", "", help=help_text)
    try:
        with engine.begin() as conn:
            # At-risk members: haven't purchased in last 90 days, or low purchase frequency
            at_risk_df = pd.read_sql_query(
                """
                SELECT 
                    wc.clubName,
                    wcm.customerNumber,
                    wcm.firstName,
                    wcm.lastName,
                    wcm.email,
                    wcm.signUpDate,
                    CASE 
                        WHEN MAX(fo.order_date) IS NULL THEN 'No purchases'
                        WHEN MAX(fo.order_date) < date('now', '-90 days') THEN 'No purchase in 90+ days'
                        WHEN COUNT(DISTINCT fo.orderNumber) < 3 THEN 'Low purchase frequency'
                        ELSE 'Low engagement'
                    END as risk_reason,
                    MAX(fo.order_date) as last_purchase_date,
                    COUNT(DISTINCT fo.orderNumber) as total_orders,
                    COALESCE(SUM(fo.total), 0) as total_spent
                FROM wine_club_members wcm
                LEFT JOIN wine_clubs wc ON wcm.clubId = wc.id
                LEFT JOIN fact_orders fo ON wcm.customerNumber = fo.customerNumber
                WHERE wcm.cancelDate IS NULL
                GROUP BY wcm.customerNumber, wcm.firstName, wcm.lastName, wcm.email, wcm.signUpDate, wc.clubName
                HAVING 
                    MAX(fo.order_date) IS NULL 
                    OR MAX(fo.order_date) < date('now', '-90 days')
                    OR COUNT(DISTINCT fo.orderNumber) < 3
                ORDER BY 
                    CASE WHEN MAX(fo.order_date) IS NULL THEN 0 ELSE 1 END,
                    MAX(fo.order_date) ASC NULLS FIRST,
                    COUNT(DISTINCT fo.orderNumber) ASC
                LIMIT 50
                """,
                conn,
            )
            if not at_risk_df.empty:
                at_risk_df = at_risk_df.rename(columns={
                    'clubName': 'Club',
                    'customerNumber': 'Customer #',
                    'firstName': 'First Name',
                    'lastName': 'Last Name',
                    'email': 'Email',
                    'signUpDate': 'Signup Date',
                    'risk_reason': 'Risk Reason',
                    'last_purchase_date': 'Last Purchase',
                    'total_orders': 'Orders',
                    'total_spent': 'Total Spent'
                })
                # Format column names (already manually formatted, but ensure consistency)
                at_risk_df_formatted = format_dataframe_for_display(at_risk_df)
                st.dataframe(
                    at_risk_df_formatted,
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Total Spent": st.column_config.NumberColumn("Total Spent", format="$%.2f"),
                    }
                )
            else:
                st.success("✅ No at-risk members identified. All members are active!")
    except OperationalError as e:
        st.info("No member data available. Sync wine clubs data first.")
    except Exception as e:
        st.info(f"Error loading at-risk members: {e}")

# Wine Club Candidates section
st.subheader("🍷 Wine Club Candidates")
st.caption("Non-members with purchase history suggesting they'd be perfect wine club candidates")
try:
    with engine.begin() as conn:
        candidates_df = pd.read_sql_query(
            """
            SELECT 
                c.customerNumber,
                c.firstName,
                c.lastName,
                c.email,
                c.phone,
                COUNT(DISTINCT fo.orderNumber) as order_count,
                COUNT(DISTINCT CASE WHEN foi.product_type LIKE '%wine%' OR foi.product_type LIKE '%Wine%' 
                                    OR foi.product_category LIKE '%wine%' OR foi.product_category LIKE '%Wine%' 
                                    THEN foi.orderNumber END) as wine_orders,
                COALESCE(SUM(fo.total), 0) as total_spent,
                COALESCE(AVG(fo.total), 0) as avg_order_value,
                MIN(fo.order_date) as first_order_date,
                MAX(fo.order_date) as last_order_date,
                CAST((julianday('now') - julianday(MAX(fo.order_date))) AS INTEGER) as days_since_last_order
            FROM customers c
            INNER JOIN fact_orders fo ON c.customerNumber = fo.customerNumber
            LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
            WHERE c.customerNumber NOT IN (SELECT DISTINCT customerNumber FROM wine_club_members WHERE cancelDate IS NULL)
            GROUP BY c.customerNumber, c.firstName, c.lastName, c.email, c.phone
            HAVING 
                COUNT(DISTINCT fo.orderNumber) >= 3  -- At least 3 orders
                AND COUNT(DISTINCT CASE WHEN foi.product_type LIKE '%wine%' OR foi.product_type LIKE '%Wine%' 
                                       OR foi.product_category LIKE '%wine%' OR foi.product_category LIKE '%Wine%' 
                                       THEN foi.orderNumber END) >= 2  -- At least 2 wine orders
                AND COALESCE(AVG(fo.total), 0) >= 50  -- Average order value $50+
                AND MAX(fo.order_date) >= date('now', '-180 days')  -- Active in last 6 months
            ORDER BY 
                wine_orders DESC,
                total_spent DESC,
                order_count DESC
            LIMIT 50
            """,
            conn,
        )
        if not candidates_df.empty:
            candidates_df = candidates_df.rename(columns={
                'customerNumber': 'Customer #',
                'firstName': 'First Name',
                'lastName': 'Last Name',
                'email': 'Email',
                'phone': 'Phone',
                'order_count': 'Total Orders',
                'wine_orders': 'Wine Orders',
                'total_spent': 'Total Spent',
                'avg_order_value': 'Avg Order Value',
                'first_order_date': 'First Order',
                'last_order_date': 'Last Order',
                'days_since_last_order': 'Days Since Last Order'
            })
            # Format column names (already manually formatted, but ensure consistency)
            candidates_df_formatted = format_dataframe_for_display(candidates_df)
            st.dataframe(
                candidates_df_formatted,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Total Spent": st.column_config.NumberColumn("Total Spent", format="$%.2f"),
                    "Avg Order Value": st.column_config.NumberColumn("Avg Order Value", format="$%.2f"),
                }
            )
        else:
            st.info("No wine club candidates found matching the criteria.")
except OperationalError as e:
    st.info("No customer or order data available. Sync data first.")
except Exception as e:
    st.info(f"Error loading wine club candidates: {e}")

# Total Club Members Over Time
st.subheader("Total Club Members Over Time")

# Get list of clubs for filter
try:
    with engine.begin() as conn:
        clubs_list = conn.execute(
            text("SELECT id, clubName FROM wine_clubs ORDER BY clubName")
        ).mappings().all()
        club_options = {row['clubName']: row['id'] for row in clubs_list}
        club_names = list(club_options.keys())
except:
    club_options = {}
    club_names = []

# Filter dropdown (similar to Search & Filter Customers)
with st.expander("🔍 Search & Filter", expanded=False):
    # Club filter
    if club_names:
        # Initialize session state
        if 'club_filter_selection' not in st.session_state:
            st.session_state.club_filter_selection = club_names.copy()
        
        # Get current selection
        current_selection = st.session_state.club_filter_selection
        
        # Multiselect
        selected_clubs = st.multiselect(
            "Filter by Club",
            options=club_names,
            default=current_selection,
            key="club_filter"
        )
        
        # Select All checkbox - check if all are selected
        all_selected = len(selected_clubs) == len(club_names)
        select_all = st.checkbox("Select All", value=all_selected, key="select_all_clubs")
        
        # If "Select All" checkbox was just checked, select all clubs
        if select_all and not all_selected:
            st.session_state.club_filter_selection = club_names.copy()
            st.rerun()
        # If "Select All" checkbox was just unchecked, clear selection
        elif not select_all and all_selected:
            st.session_state.club_filter_selection = []
            st.rerun()
        
        # Update session state with actual selection
        st.session_state.club_filter_selection = selected_clubs
        
        # If nothing selected but select_all is checked, select all
        if not selected_clubs and select_all:
            selected_clubs = club_names.copy()
            st.session_state.club_filter_selection = club_names.copy()
        
        selected_club_ids = [club_options[name] for name in selected_clubs] if selected_clubs else []
    else:
        selected_clubs = []
        selected_club_ids = []
    
    # Date range filters
    col_date1, col_date2 = st.columns(2)
    with col_date1:
        start_date_filter = st.date_input(
            "Start Date",
            value=None,  # Default to None (all time)
            key="member_start_date"
        )
    
    with col_date2:
        end_date_filter = st.date_input(
            "End Date",
            value=None,  # Default to None (all time)
            key="member_end_date"
        )

try:
    with engine.begin() as conn:
        if not selected_club_ids:
            # No clubs selected or no clubs available
            st.info("Please select at least one club to view the chart.")
        else:
            # Build WHERE clause for club filter
            club_filter = "AND wcm.clubId IN (" + ",".join([str(cid) for cid in selected_club_ids]) + ")"
            
            # Build date filter conditions
            date_filter_signup = ""
            date_filter_cancel = ""
            if start_date_filter:
                date_filter_signup += f"AND DATE(wcm.signUpDate) >= '{start_date_filter.isoformat()}'"
                date_filter_cancel += f"AND DATE(wcm.cancelDate) >= '{start_date_filter.isoformat()}'"
            if end_date_filter:
                date_filter_signup += f"AND DATE(wcm.signUpDate) <= '{end_date_filter.isoformat()}'"
                date_filter_cancel += f"AND DATE(wcm.cancelDate) <= '{end_date_filter.isoformat()}'"
            
            # Get all unique months from signups and cancels for selected clubs
            all_months_query = f"""
                SELECT DISTINCT strftime('%Y-%m', wcm.signUpDate) as month
                FROM wine_club_members wcm
                WHERE wcm.signUpDate IS NOT NULL
                {club_filter}
                {date_filter_signup}
                
                UNION
                
                SELECT DISTINCT strftime('%Y-%m', wcm.cancelDate) as month
                FROM wine_club_members wcm
                WHERE wcm.cancelDate IS NOT NULL
                {club_filter}
                {date_filter_cancel}
                
                ORDER BY month
            """
            
            all_months = conn.execute(text(all_months_query)).scalars().all()
            
            if all_months:
                monthly_data = []
                for month in all_months:
                    # Build date filter for cumulative counts (up to and including this month)
                    date_filter_cumulative_signup = ""
                    date_filter_cumulative_cancel = ""
                    if start_date_filter:
                        # Only count signups/cancels from start date onwards
                        date_filter_cumulative_signup += f"AND DATE(wcm.signUpDate) >= '{start_date_filter.isoformat()}'"
                        date_filter_cumulative_cancel += f"AND DATE(wcm.cancelDate) >= '{start_date_filter.isoformat()}'"
                    # For cumulative, we only filter by end_date if the month is before or equal to it
                    if end_date_filter:
                        month_date = datetime.strptime(month, '%Y-%m').date()
                        if month_date <= end_date_filter:
                            date_filter_cumulative_signup += f"AND DATE(wcm.signUpDate) <= '{end_date_filter.isoformat()}'"
                            date_filter_cumulative_cancel += f"AND DATE(wcm.cancelDate) <= '{end_date_filter.isoformat()}'"
                    
                    # Count signups up to and including this month for selected clubs
                    signups_query = f"""
                        SELECT COUNT(*) as cnt
                        FROM wine_club_members wcm
                        WHERE strftime('%Y-%m', wcm.signUpDate) <= :month
                        {club_filter}
                        {date_filter_cumulative_signup}
                    """
                    signups = conn.execute(text(signups_query), {"month": month}).scalar_one()
                    
                    # Count cancels up to and including this month for selected clubs
                    cancels_query = f"""
                        SELECT COUNT(*) as cnt
                        FROM wine_club_members wcm
                        WHERE wcm.cancelDate IS NOT NULL
                        AND strftime('%Y-%m', wcm.cancelDate) <= :month
                        {club_filter}
                        {date_filter_cumulative_cancel}
                    """
                    cancels = conn.execute(text(cancels_query), {"month": month}).scalar_one()
                    
                    # Calculate active members (signups - cancels)
                    total_members = int(signups or 0) - int(cancels or 0)
                    
                    # Get signups and cancels for this specific month
                    signups_this_month_query = f"""
                        SELECT COUNT(*) as cnt
                        FROM wine_club_members wcm
                        WHERE strftime('%Y-%m', wcm.signUpDate) = :month
                        {club_filter}
                        {date_filter_signup}
                    """
                    signups_this_month = conn.execute(text(signups_this_month_query), {"month": month}).scalar_one()
                    
                    cancels_this_month_query = f"""
                        SELECT COUNT(*) as cnt
                        FROM wine_club_members wcm
                        WHERE wcm.cancelDate IS NOT NULL
                        AND strftime('%Y-%m', wcm.cancelDate) = :month
                        {club_filter}
                        {date_filter_cancel}
                    """
                    cancels_this_month = conn.execute(text(cancels_this_month_query), {"month": month}).scalar_one()
                    
                    monthly_data.append({
                        'month': month,
                        'total_members': total_members,
                        'signups': int(signups_this_month or 0),
                        'cancels': int(cancels_this_month or 0)
                    })
                
                df_monthly = pd.DataFrame(monthly_data)
                
                # Format month for display
                df_monthly['month_display'] = pd.to_datetime(df_monthly['month']).dt.strftime('%b %Y')
                
                # Create bar chart
                chart = alt.Chart(ensure_pandas_df(df_monthly)).mark_bar().encode(
                    x=alt.X('month_display:O', title='Month', sort=df_monthly['month_display'].tolist()),
                    y=alt.Y('total_members:Q', title='Total Members'),
                    color=alt.Color('total_members:Q', scale=alt.Scale(scheme='blues'), legend=None),
                    tooltip=['month_display:N', 'total_members:Q', 'signups:Q', 'cancels:Q']
                ).properties(width=700, height=400)
                
                st.altair_chart(chart, use_container_width=True)
                
                # Show summary stats
                # Get current total members (always current, not filtered by date range)
                current_total_query = f"""
                    SELECT 
                        (SELECT COUNT(*) FROM wine_club_members wcm WHERE wcm.signUpDate IS NOT NULL {club_filter}) -
                        (SELECT COUNT(*) FROM wine_club_members wcm WHERE wcm.cancelDate IS NOT NULL {club_filter}) as current_total
                """
                current_total_result = conn.execute(text(current_total_query)).scalar_one()
                current_total = int(current_total_result or 0)
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Current Total Members", f"{current_total:,}")
                with col2:
                    total_signups = int(df_monthly['signups'].sum()) if len(df_monthly) > 0 else 0
                    st.metric("Total Signups", f"{total_signups:,}")
                with col3:
                    total_cancels = int(df_monthly['cancels'].sum()) if len(df_monthly) > 0 else 0
                    st.metric("Total Cancels", f"{total_cancels:,}")
            else:
                st.info("No member data available for selected clubs. Sync wine clubs data first.")
except OperationalError as e:
    st.info("No member data available. Sync wine clubs data first.")
except Exception as e:
    st.info(f"Error loading member chart: {e}")

st.subheader("Monthly Member Report")
try:
    with engine.begin() as conn:
        monthly_df = pd.read_sql_query(
            """
            SELECT clubName, year, month, begining, ending, new, canceled, processedOrders, shipped, pickup
            FROM club_member_monthly
            ORDER BY year DESC,
                     CASE month
                       WHEN 'January' THEN 1 WHEN 'February' THEN 2 WHEN 'March' THEN 3 WHEN 'April' THEN 4
                       WHEN 'May' THEN 5 WHEN 'June' THEN 6 WHEN 'July' THEN 7 WHEN 'August' THEN 8
                       WHEN 'September' THEN 9 WHEN 'October' THEN 10 WHEN 'November' THEN 11 WHEN 'December' THEN 12
                     END
            """,
            conn,
        )
except OperationalError:
    st.info("No monthly report yet. Run Refresh on Overview.")
    monthly_df = pd.DataFrame(columns=["clubName", "year", "month", "begining", "ending", "new", "canceled", "processedOrders", "shipped", "pickup"])
monthly_df_formatted = format_dataframe_for_display(monthly_df)
st.dataframe(monthly_df_formatted, use_container_width=True)

# Add settings button at bottom of sidebar
# Settings moved to hamburger menu

