import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import json
from datetime import datetime, timedelta, date
from app.middleware import require_authentication
from app.core.tenant_context import TenantContext
from app.components.ui import render_dashboard_page, format_dataframe_for_display, format_column_name
from app.db.database import get_cached_engine

st.set_page_config(page_title="Orders • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get organization context
organization_id = TenantContext.require_organization()

# Handle navigation via query parameters
if 'page' in st.query_params:
    target_page = st.query_params.page
    if target_page == "customers":
        customer_num = st.query_params.get("customer_number", "")
        if customer_num:
            st.session_state.customer_number_filter = customer_num
        # Navigate using st.switch_page
        try:
            st.switch_page("pages/customers")
        except:
            # Fallback: use JavaScript
            st.markdown(f"""
            <script>
            setTimeout(function() {{
                var url = window.top.location.href;
                var baseUrl = url.substring(0, url.lastIndexOf('/'));
                window.top.location.href = baseUrl + '/customers?customer_number={customer_num}';
            }}, 0);
            </script>
            """, unsafe_allow_html=True)
    elif target_page == "catalog":
        search = st.query_params.get("search", "")
        search_type = st.query_params.get("search_type", "")
        if search:
            st.session_state.catalog_search = search
            st.session_state.catalog_search_type = search_type
        # Navigate using st.switch_page
        try:
            st.switch_page("pages/catalog")
        except:
            # Fallback: use JavaScript
            st.markdown(f"""
            <script>
            setTimeout(function() {{
                var url = window.top.location.href;
                var baseUrl = url.substring(0, url.lastIndexOf('/'));
                window.top.location.href = baseUrl + '/catalog?search={search}&search_type={search_type}';
            }}, 0);
            </script>
            """, unsafe_allow_html=True)

render_dashboard_page(
    "Orders",
    "Inspect orders and line items from your organization's data. Use Settings to sync data.",
)

engine = get_cached_engine()

# ============================================================================
# SEARCH & FILTER SECTION
# ============================================================================
# Initialize filter variables
order_no = 0
first_name = ""
last_name = ""
email = ""
company = ""
city = ""
state = ""
selected_cust_classes = []
selected_sources = []
selected_ship_from = []
selected_sale_from = []
selected_delivery_methods = []
payment_ref = ""
selected_payments = []
po_number = ""
amount_min = 0.0
amount_max = 0.0
amount_filter_type = "is between"
order_date_filter = "All"
ship_date_filter = "All"
order_start_date = None
order_end_date = None
ship_start_date = None
ship_end_date = None

with st.expander("🔍 Search & Filter Orders", expanded=False):
    # Priority filter - when provided, all other filters are ignored
    order_no = st.number_input(
        "Order No.", 
        min_value=0, 
        value=0,
        step=1,
        help="When provided, all other filters will be ignored"
    )
    
    # Only show other filters if priority filter is not set
    if order_no == 0:
        # Customer Information - Ultra compact 4 columns
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            first_name = st.text_input("First Name", value="")
            last_name = st.text_input("Last Name", value="")
        with col2:
            email = st.text_input("Email", value="")
            company = st.text_input("Company", value="")
        with col3:
            # Get distinct cities
            try:
                with engine.begin() as conn:
                    cities = conn.execute(text("SELECT DISTINCT billCity FROM orders WHERE billCity IS NOT NULL UNION SELECT DISTINCT shipCity FROM orders WHERE shipCity IS NOT NULL")).fetchall()
                    city_options = sorted([c[0] for c in cities if c[0]])
                    city_selected = st.selectbox("City", options=["Choose an option"] + city_options, index=0)
                    city = "" if city_selected == "Choose an option" else city_selected
            except:
                city = ""
                st.selectbox("City", options=["Choose an option"], index=0)
        with col4:
            # Get distinct states
            try:
                with engine.begin() as conn:
                    states = conn.execute(text("SELECT DISTINCT billState FROM orders WHERE billState IS NOT NULL UNION SELECT DISTINCT shipState FROM orders WHERE shipState IS NOT NULL")).fetchall()
                    state_options = sorted([s[0] for s in states if s[0]])
                    state_selected = st.selectbox("State", options=["Choose an option"] + state_options, index=0)
                    state = "" if state_selected == "Choose an option" else state_selected
            except:
                state = ""
                st.selectbox("State", options=["Choose an option"], index=0)
        
        # Order Attributes - 4 columns
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            try:
                with engine.begin() as conn:
                    classes = conn.execute(text("SELECT DISTINCT customerClass FROM orders WHERE customerClass IS NOT NULL ORDER BY customerClass")).fetchall()
                    cust_class_options = [c[0] for c in classes]
                    if cust_class_options:
                        selected_cust_classes = st.multiselect("Cust Class", options=cust_class_options, default=[])
                    else:
                        selected_cust_classes = []
            except:
                selected_cust_classes = []
        
        with col2:
            try:
                with engine.begin() as conn:
                    sources = conn.execute(text("SELECT DISTINCT orderSource FROM orders WHERE orderSource IS NOT NULL ORDER BY orderSource")).fetchall()
                    source_options = [s[0] for s in sources]
                    if source_options:
                        selected_sources = st.multiselect("Source", options=source_options, default=[])
                    else:
                        selected_sources = []
            except:
                selected_sources = []
        
        with col3:
            try:
                with engine.begin() as conn:
                    ship_from = conn.execute(text("SELECT DISTINCT saleLocation FROM orders WHERE saleLocation IS NOT NULL ORDER BY saleLocation")).fetchall()
                    ship_from_options = [s[0] for s in ship_from]
                    if ship_from_options:
                        selected_ship_from = st.multiselect("Ship From", options=ship_from_options, default=[])
                    else:
                        selected_ship_from = []
            except:
                selected_ship_from = []
        
        with col4:
            try:
                with engine.begin() as conn:
                    sale_from = conn.execute(text("SELECT DISTINCT saleLocation FROM orders WHERE saleLocation IS NOT NULL ORDER BY saleLocation")).fetchall()
                    sale_from_options = [s[0] for s in sale_from]
                    if sale_from_options:
                        selected_sale_from = st.multiselect("Sale From", options=sale_from_options, default=[])
                    else:
                        selected_sale_from = []
            except:
                selected_sale_from = []
        
        # Transaction Amount Range - Moved up, compact inline
        col1, col2 = st.columns([1, 2])
        with col1:
            amount_filter_type = st.selectbox(
                "Filter by amount",
                options=["is between", "is equal to", "is greater than", "is less than"],
                index=0,
                key="amount_filter_type"
            )
        with col2:
            if amount_filter_type == "is between":
                col_a, col_b = st.columns(2)
                with col_a:
                    amount_min = st.number_input("between: $", min_value=0.0, value=0.0, step=0.01, key="amount_min")
                with col_b:
                    amount_max = st.number_input("and: $", min_value=0.0, value=0.0, step=0.01, key="amount_max")
            elif amount_filter_type == "is equal to":
                amount_min = st.number_input("equal to: $", min_value=0.0, value=0.0, step=0.01, key="amount_equal")
                amount_max = amount_min
            elif amount_filter_type == "is greater than":
                amount_min = st.number_input("greater than: $", min_value=0.0, value=0.0, step=0.01, key="amount_greater")
                amount_max = None
            elif amount_filter_type == "is less than":
                amount_max = st.number_input("less than: $", min_value=0.0, value=0.0, step=0.01, key="amount_less")
                amount_min = None
        
        # Payment & Additional - 4 columns
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            try:
                with engine.begin() as conn:
                    delivery_methods = conn.execute(text("SELECT DISTINCT deliveryMethod FROM orders WHERE deliveryMethod IS NOT NULL ORDER BY deliveryMethod")).fetchall()
                    delivery_options = [d[0] for d in delivery_methods]
                    if delivery_options:
                        selected_delivery_methods = st.multiselect("Delivery Method", options=delivery_options, default=[])
                    else:
                        selected_delivery_methods = []
            except:
                selected_delivery_methods = []
        
        with col2:
            try:
                with engine.begin() as conn:
                    payments = conn.execute(text("SELECT DISTINCT paymentMethod FROM orders WHERE paymentMethod IS NOT NULL UNION SELECT DISTINCT paymentType FROM orders WHERE paymentType IS NOT NULL")).fetchall()
                    payment_options = sorted([p[0] for p in payments if p[0]])
                    if payment_options:
                        selected_payments = st.multiselect("Payment", options=payment_options, default=[])
                    else:
                        selected_payments = []
            except:
                selected_payments = []
        
        with col3:
            payment_ref = st.text_input("Payment Ref", value="")
        with col4:
            po_number = st.text_input("PO #", value="")
        
        # Date Filters - Compact
        col1, col2 = st.columns(2)
        with col1:
            st.write("**Order Date**")
            order_date_filter = st.radio(
                "Order Date",
                options=["All", "Last 24 Hours", "Last 7 Days", "Last 30 Days", "Interval"],
                horizontal=True,
                index=0,
                key="order_date_filter"
            )
            
            if order_date_filter == "Last 24 Hours":
                order_start_date = datetime.now() - timedelta(hours=24)
                order_end_date = datetime.now()
            elif order_date_filter == "Last 7 Days":
                order_start_date = datetime.now() - timedelta(days=7)
                order_end_date = datetime.now()
            elif order_date_filter == "Last 30 Days":
                order_start_date = datetime.now() - timedelta(days=30)
                order_end_date = datetime.now()
            elif order_date_filter == "Interval":
                order_start_dt = st.date_input("Start", value=date.today() - timedelta(days=30), key="order_start")
                order_end_dt = st.date_input("End", value=date.today(), key="order_end")
                if order_start_dt:
                    order_start_date = datetime.combine(order_start_dt, datetime.min.time())
                else:
                    order_start_date = None
                if order_end_dt:
                    order_end_date = datetime.combine(order_end_dt, datetime.max.time())
                else:
                    order_end_date = None
            else:
                order_start_date = None
                order_end_date = None
        
        with col2:
            st.write("**Ship Date**")
            ship_date_filter = st.radio(
                "Ship Date",
                options=["All", "Last 24 Hours", "Last 7 Days", "Last 30 Days", "Interval"],
                horizontal=True,
                index=0,
                key="ship_date_filter"
            )
            
            if ship_date_filter == "Last 24 Hours":
                ship_start_date = datetime.now() - timedelta(hours=24)
                ship_end_date = datetime.now()
            elif ship_date_filter == "Last 7 Days":
                ship_start_date = datetime.now() - timedelta(days=7)
                ship_end_date = datetime.now()
            elif ship_date_filter == "Last 30 Days":
                ship_start_date = datetime.now() - timedelta(days=30)
                ship_end_date = datetime.now()
            elif ship_date_filter == "Interval":
                ship_start_dt = st.date_input("Start", value=date.today() - timedelta(days=30), key="ship_start")
                ship_end_dt = st.date_input("End", value=date.today(), key="ship_end")
                if ship_start_dt:
                    ship_start_date = datetime.combine(ship_start_dt, datetime.min.time())
                else:
                    ship_start_date = None
                if ship_end_dt:
                    ship_end_date = datetime.combine(ship_end_dt, datetime.max.time())
                else:
                    ship_end_date = None
            else:
                ship_start_date = None
                ship_end_date = None

# Build query based on filters
try:
    with engine.begin() as conn:
        # Start with base query - add organization_id filter
        query = "SELECT * FROM orders"
        params = {}
        conditions = []
        
        # Always filter by organization_id
        try:
            # Check if organization_id column exists
            from app.db.database import is_postgresql, get_database_url
            db_url = get_database_url()
            if is_postgresql(db_url):
                # Check if column exists in PostgreSQL
                col_check = conn.execute(text("""
                    SELECT column_name FROM information_schema.columns 
                    WHERE table_name = 'orders' AND column_name = 'organization_id'
                """)).fetchone()
            else:
                # Check if column exists in SQLite
                col_check = conn.execute(text("PRAGMA table_info(orders)")).fetchall()
                col_check = [col for col in col_check if col[1] == 'organization_id']
            
            if col_check:
                conditions.append("organization_id = :org_id")
                params["org_id"] = organization_id
        except Exception:
            # If check fails, assume column doesn't exist (backward compatibility)
            pass
        
        # Priority filter - if set, only use that
        if order_no > 0:
            conditions.append("orderNumber = :order_no")
            params["order_no"] = order_no
        else:
            # Apply all other filters
            if first_name:
                conditions.append("(billFirstName LIKE :first_name OR shipFirstName LIKE :first_name)")
                params["first_name"] = f"%{first_name}%"
            
            if last_name:
                conditions.append("(billLastName LIKE :last_name OR shipLastName LIKE :last_name)")
                params["last_name"] = f"%{last_name}%"
            
            if email:
                conditions.append("(billEmail LIKE :email OR shipEmail LIKE :email)")
                params["email"] = f"%{email}%"
            
            if company:
                conditions.append("(billCompany LIKE :company OR shipCompany LIKE :company)")
                params["company"] = f"%{company}%"
            
            if city:
                conditions.append("(billCity = :city OR shipCity = :city)")
                params["city"] = city
            
            if state:
                conditions.append("(billState = :state OR shipState = :state)")
                params["state"] = state
            
            if selected_cust_classes:
                # Use IN clause for multiple customer classes
                placeholders = []
                for idx, cust_class in enumerate(selected_cust_classes):
                    param_name = f"cust_class_{idx}"
                    placeholders.append(f":{param_name}")
                    params[param_name] = cust_class
                conditions.append(f"customerClass IN ({', '.join(placeholders)})")
            
            if selected_sources:
                # Use IN clause for multiple sources
                placeholders = []
                for idx, source in enumerate(selected_sources):
                    param_name = f"source_{idx}"
                    placeholders.append(f":{param_name}")
                    params[param_name] = source
                conditions.append(f"orderSource IN ({', '.join(placeholders)})")
            
            if selected_ship_from:
                # Use IN clause for multiple ship from locations
                placeholders = []
                for idx, ship_from in enumerate(selected_ship_from):
                    param_name = f"ship_from_{idx}"
                    placeholders.append(f":{param_name}")
                    params[param_name] = ship_from
                conditions.append(f"saleLocation IN ({', '.join(placeholders)})")
            
            if selected_sale_from:
                # Use IN clause for multiple sale from locations
                placeholders = []
                for idx, sale_from in enumerate(selected_sale_from):
                    param_name = f"sale_from_{idx}"
                    placeholders.append(f":{param_name}")
                    params[param_name] = sale_from
                conditions.append(f"saleLocation IN ({', '.join(placeholders)})")
            
            if selected_delivery_methods:
                # Use IN clause for multiple delivery methods
                placeholders = []
                for idx, method in enumerate(selected_delivery_methods):
                    param_name = f"delivery_method_{idx}"
                    placeholders.append(f":{param_name}")
                    params[param_name] = method
                conditions.append(f"deliveryMethod IN ({', '.join(placeholders)})")
            
            if payment_ref:
                # Payment ref might be in paymentsField JSON or authRef
                conditions.append("(paymentsField LIKE :payment_ref)")
                params["payment_ref"] = f"%{payment_ref}%"
            
            if selected_payments:
                # Use IN clause for multiple payment methods
                payment_conditions = []
                for idx, payment in enumerate(selected_payments):
                    param_name_method = f"payment_method_{idx}"
                    param_name_type = f"payment_type_{idx}"
                    payment_conditions.append(f"(paymentMethod = :{param_name_method} OR paymentType = :{param_name_type})")
                    params[param_name_method] = payment
                    params[param_name_type] = payment
                conditions.append(f"({' OR '.join(payment_conditions)})")
            
            if po_number:
                conditions.append("poNumber LIKE :po_number")
                params["po_number"] = f"%{po_number}%"
            
            # Handle amount filter based on selected type
            if amount_filter_type == "is between":
                if amount_min and amount_min > 0 or amount_max and amount_max > 0:
                    if amount_min and amount_min > 0 and amount_max and amount_max > 0:
                        conditions.append("totalCost >= :amount_min AND totalCost <= :amount_max")
                        params["amount_min"] = amount_min
                        params["amount_max"] = amount_max
                    elif amount_min and amount_min > 0:
                        conditions.append("totalCost >= :amount_min")
                        params["amount_min"] = amount_min
                    elif amount_max and amount_max > 0:
                        conditions.append("totalCost <= :amount_max")
                        params["amount_max"] = amount_max
            elif amount_filter_type == "is equal to":
                if amount_min and amount_min > 0:
                    conditions.append("totalCost = :amount_equal")
                    params["amount_equal"] = amount_min
            elif amount_filter_type == "is greater than":
                if amount_min and amount_min > 0:
                    conditions.append("totalCost > :amount_greater")
                    params["amount_greater"] = amount_min
            elif amount_filter_type == "is less than":
                if amount_max and amount_max > 0:
                    conditions.append("totalCost < :amount_less")
                    params["amount_less"] = amount_max
            
            if order_start_date:
                conditions.append("saleDate >= :order_start")
                params["order_start"] = order_start_date.strftime('%Y-%m-%d')
            
            if order_end_date:
                conditions.append("saleDate <= :order_end")
                params["order_end"] = order_end_date.strftime('%Y-%m-%d 23:59:59')
            
            if ship_start_date:
                conditions.append("shipDate >= :ship_start")
                params["ship_start"] = ship_start_date.strftime('%Y-%m-%d')
            
            if ship_end_date:
                conditions.append("shipDate <= :ship_end")
                params["ship_end"] = ship_end_date.strftime('%Y-%m-%d 23:59:59')
        
        # Add WHERE clause if we have conditions
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY saleDate DESC"
        
        # Execute query
        orders_df = pd.read_sql_query(text(query), conn, params=params)
        
        def _populate_payment_columns(row: pd.Series) -> pd.Series:
            if (pd.isna(row.get("paymentMethod")) or not row.get("paymentMethod")) and row.get("paymentsField"):
                raw = row["paymentsField"]
                try:
                    payments = json.loads(raw) if isinstance(raw, str) else raw
                except Exception:
                    payments = None
                if isinstance(payments, list) and payments:
                    payment = payments[0]
                elif isinstance(payments, dict):
                    payment = payments
                else:
                    payment = None
                if isinstance(payment, dict):
                    row["paymentMethod"] = payment.get("paymentMethod") or payment.get("method") or row.get("paymentMethod")
                    row["paymentType"] = payment.get("paymentType") or payment.get("type") or row.get("paymentType")
                    amount = payment.get("amount") or payment.get("paymentAmount")
                    if amount is not None:
                        row["paymentAmount"] = amount
                    account = payment.get("paymentAccount") or payment.get("cardNumber") or payment.get("last4")
                    if account:
                        row["paymentAccount"] = account
            return row

        orders_df = orders_df.apply(_populate_payment_columns, axis=1)

except OperationalError as e:
    st.info("No orders table yet. Go to Overview and click Refresh now.")
    orders_df = pd.DataFrame()
except Exception as e:
    st.error(f"Error querying orders: {str(e)}")
    orders_df = pd.DataFrame()

st.subheader("Orders")
# Add CSS and JavaScript to make dataframe selectable and copyable
st.markdown("""
<style>
/* Make dataframe cells selectable */
[data-testid="stDataFrame"] table,
[data-testid="stDataFrame"] td,
[data-testid="stDataFrame"] th,
[data-testid="stDataFrame"] tbody,
[data-testid="stDataFrame"] thead {
    user-select: text !important;
    -webkit-user-select: text !important;
    -moz-user-select: text !important;
    -ms-user-select: text !important;
    cursor: text !important;
}

/* Ensure all text in dataframe is selectable */
[data-testid="stDataFrame"] * {
    user-select: text !important;
    -webkit-user-select: text !important;
    -moz-user-select: text !important;
    -ms-user-select: text !important;
}

/* Make sure the dataframe container allows selection */
div[data-testid="stDataFrame"] {
    user-select: text !important;
    -webkit-user-select: text !important;
    -moz-user-select: text !important;
    -ms-user-select: text !important;
}
</style>
<script>
// Force enable text selection in dataframes
(function() {
    function enableDataFrameSelection() {
        const dataframes = document.querySelectorAll('[data-testid="stDataFrame"]');
        dataframes.forEach(df => {
            const tables = df.querySelectorAll('table');
            tables.forEach(table => {
                table.style.userSelect = 'text';
                table.style.webkitUserSelect = 'text';
                table.style.mozUserSelect = 'text';
                table.style.msUserSelect = 'text';
                const cells = table.querySelectorAll('td, th');
                cells.forEach(cell => {
                    cell.style.userSelect = 'text';
                    cell.style.webkitUserSelect = 'text';
                    cell.style.mozUserSelect = 'text';
                    cell.style.msUserSelect = 'text';
                    cell.style.cursor = 'text';
                });
            });
        });
    }
    // Run immediately and on mutations
    enableDataFrameSelection();
    setTimeout(enableDataFrameSelection, 100);
    setTimeout(enableDataFrameSelection, 500);
    const observer = new MutationObserver(enableDataFrameSelection);
    observer.observe(document.body, { childList: true, subtree: true });
})();
</script>
""", unsafe_allow_html=True)

if not orders_df.empty:
    # Reorder columns to show payment method info prominently
    priority_columns = ['orderNumber', 'saleDate', 'paymentMethod', 'paymentType', 'paymentAmount', 
                       'orderSource', 'saleLocation', 'customerClass', 'subTotal', 'totalTax', 'totalCost']
    
    # Get all columns and reorder
    all_columns = list(orders_df.columns)
    ordered_columns = []
    # Add priority columns first if they exist
    for col in priority_columns:
        if col in all_columns:
            ordered_columns.append(col)
            all_columns.remove(col)
    # Add remaining columns
    ordered_columns.extend(sorted(all_columns))
    
    # Reorder dataframe
    orders_df_display = orders_df[ordered_columns]
    
    # Format column names for display
    orders_df_formatted = format_dataframe_for_display(orders_df_display)
    
    # Format money columns
    money_cols = ['paymentAmount', 'subTotal', 'totalTax', 'totalCost', 'totalTips', 'totalDiscount', 'giftCardDeposit']
    column_config = {}
    for col in orders_df_formatted.columns:
        # Map formatted column name back to original for money formatting
        original_col = None
        for orig_col in ordered_columns:
            if format_column_name(orig_col) == col:
                original_col = orig_col
                break
        
        if original_col and original_col in money_cols:
            column_config[col] = st.column_config.NumberColumn(format="$%.2f")
    
    # Add click-to-select functionality
    selected_df = st.dataframe(
        orders_df_formatted, 
        use_container_width=True, 
        column_config=column_config if column_config else None,
        on_select="rerun",
        selection_mode="single-row"
    )
    
    # Update selected order if a row is clicked
    if selected_df.selection.rows:
        selected_row_idx = selected_df.selection.rows[0]
        if selected_row_idx < len(orders_df):
            clicked_order = orders_df.iloc[selected_row_idx]['orderNumber']
            if 'selected_order' not in st.session_state or st.session_state.selected_order != clicked_order:
                st.session_state.selected_order = clicked_order
                st.rerun()
    
    st.caption(f"Showing {len(orders_df)} order(s)")
    
    # Show payment method summary if payment data exists
    if 'paymentMethod' in orders_df.columns or 'paymentType' in orders_df.columns:
        payment_col = 'paymentMethod' if 'paymentMethod' in orders_df.columns else 'paymentType'
        if not orders_df[payment_col].isna().all():
            st.markdown("---")
            st.subheader("Payment Method Summary")
            payment_summary = orders_df[payment_col].value_counts().reset_index()
            payment_summary.columns = ['Payment Method', 'Count']
            payment_summary_formatted = format_dataframe_for_display(payment_summary)
            st.dataframe(payment_summary_formatted, use_container_width=True, hide_index=True)
else:
    st.info("No orders found. Go to Overview and sync a date.")

st.subheader("Invoice")
if not orders_df.empty:
    # Initialize selected order from session state or default to first order
    if 'selected_order' not in st.session_state:
        st.session_state.selected_order = int(orders_df.orderNumber.iloc[0])
    
    # Allow manual selection via number input
    selected = st.number_input(
        "Order #", 
        min_value=0, 
        value=st.session_state.selected_order,
        step=1,
        key="order_number_input"
    )
    # Update session state if manually changed
    if selected != st.session_state.selected_order:
        st.session_state.selected_order = selected
else:
    selected = st.number_input("Order #", min_value=0, value=0, step=1)
    st.session_state.selected_order = selected

if selected:
    try:
        with engine.begin() as conn:
            # Get all order details
            order_details = pd.read_sql_query(
                """
                SELECT * FROM orders WHERE orderNumber = :on
                """,
                conn,
                params={"on": selected},
            )
            
            # Get all line items
            items_df = pd.read_sql_query(
                """
                SELECT * FROM order_line_items WHERE orderNumber = :on ORDER BY id
                """,
                conn,
                params={"on": selected},
            )
        
        if not order_details.empty:
            order = order_details.iloc[0]
            
            # Create compact invoice layout - use expander for better space management
            with st.expander(f"📄 Invoice for Order #{selected}", expanded=True):
                # Comprehensive invoice styling - consistent, compact, modern - theme-aware
                st.markdown("""
                <style>
                /* Make table headers selectable */
                [data-testid="stExpander"] .selectable-header {
                    user-select: text !important;
                    -webkit-user-select: text !important;
                    -moz-user-select: text !important;
                    -ms-user-select: text !important;
                    cursor: text !important;
                }
                
                /* Base invoice container */
                [data-testid="stExpander"] [data-testid="stMarkdownContainer"] {
                    font-size: 0.85rem !important;
                }
                
                /* Section headers - match table header color/style */
                [data-testid="stExpander"] h3,
                [data-testid="stExpander"] .stMarkdown h3,
                [data-testid="stExpander"] [data-testid="stMarkdownContainer"] h3 {
                    font-size: 1rem !important;
                    font-weight: 700 !important;
                    margin-bottom: 0.5rem !important;
                    margin-top: 0.75rem !important;
                    padding-bottom: 0.25rem !important;
                    /* Remove custom colors to match table headers */
                    color: inherit !important;
                    border-bottom: none !important;
                    background-color: transparent !important;
                    padding: 0 !important;
                    border-radius: 0 !important;
                    opacity: 1 !important;
                    -webkit-font-smoothing: antialiased !important;
                    text-rendering: optimizeLegibility !important;
                }
                [data-testid="stExpander"] h3:first-child {
                    margin-top: 0 !important;
                }
                
                /* Captions - theme-aware */
                [data-testid="stExpander"] .stCaption {
                    font-size: 0.75rem !important;
                    margin-top: 0.1rem !important;
                    margin-bottom: 0.1rem !important;
                    line-height: 1.4 !important;
                }
                .stApp[data-theme="dark"] [data-testid="stExpander"] .stCaption {
                    color: rgba(250, 250, 250, 0.8) !important;
                }
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .stCaption {
                    color: rgba(19, 23, 32, 0.8) !important;
                }
                
                /* Buttons - theme-aware blue styling */
                [data-testid="stExpander"] button {
                    font-size: 0.8rem !important;
                    padding: 0.35rem 0.65rem !important;
                    height: auto !important;
                    min-height: 1.75rem !important;
                    border-radius: 0.375rem !important;
                    font-weight: 500 !important;
                    transition: all 0.2s ease !important;
                    margin: 0.1rem 0 !important;
                    cursor: pointer !important;
                }
                /* Dark mode buttons */
                .stApp[data-theme="dark"] [data-testid="stExpander"] button {
                    border: 1px solid rgba(59, 130, 246, 0.5) !important;
                    background: linear-gradient(135deg, rgba(59, 130, 246, 0.15), rgba(59, 130, 246, 0.1)) !important;
                    color: rgba(147, 197, 253, 0.95) !important;
                    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2) !important;
                }
                .stApp[data-theme="dark"] [data-testid="stExpander"] button:hover {
                    background: linear-gradient(135deg, rgba(59, 130, 246, 0.25), rgba(59, 130, 246, 0.2)) !important;
                    border-color: rgba(59, 130, 246, 0.7) !important;
                    color: rgba(191, 219, 254, 1) !important;
                    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3) !important;
                }
                /* Light mode buttons */
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] button {
                    border: 1px solid rgba(59, 130, 246, 0.6) !important;
                    background: linear-gradient(135deg, rgba(59, 130, 246, 0.1), rgba(59, 130, 246, 0.05)) !important;
                    color: rgba(37, 99, 235, 0.95) !important;
                    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1) !important;
                }
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] button:hover {
                    background: linear-gradient(135deg, rgba(59, 130, 246, 0.2), rgba(59, 130, 246, 0.15)) !important;
                    border-color: rgba(59, 130, 246, 0.8) !important;
                    color: rgba(29, 78, 216, 1) !important;
                    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.15) !important;
                }
                [data-testid="stExpander"] button:hover {
                    transform: translateY(-1px) !important;
                }
                [data-testid="stExpander"] button:active {
                    transform: translateY(0) !important;
                }
                
                /* Search icon button - smaller */
                [data-testid="stExpander"] button[title*="search"] {
                    padding: 0.25rem 0.4rem !important;
                    min-height: 1.5rem !important;
                    font-size: 0.85rem !important;
                    width: 100% !important;
                }
                
                /* Summary section - theme-aware with multiple selectors */
                [data-testid="stExpander"] .summary-row {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(100px, 1fr));
                    gap: 0.5rem;
                    padding: 0.75rem;
                    border-radius: 0.5rem;
                    margin-top: 0.75rem;
                }
                /* Dark mode - check for Streamlit's dark background */
                [data-testid="stApp"][style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-row,
                [data-testid="stApp"][style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-row,
                [data-theme="dark"] [data-testid="stExpander"] .summary-row,
                .stApp[data-theme="dark"] [data-testid="stExpander"] .summary-row,
                html[data-theme="dark"] [data-testid="stExpander"] .summary-row,
                body[data-theme="dark"] [data-testid="stExpander"] .summary-row,
                /* Also check if parent has dark background */
                [style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-row,
                [style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-row {
                    background: linear-gradient(135deg, rgba(38, 39, 48, 0.8), rgba(30, 31, 40, 0.8)) !important;
                    border: 1px solid rgba(250, 250, 250, 0.15) !important;
                }
                /* Light mode - default if not dark */
                [data-testid="stExpander"] .summary-row {
                    background: linear-gradient(135deg, rgba(248, 250, 252, 0.8), rgba(241, 245, 249, 0.8)) !important;
                    border: 1px solid rgba(203, 213, 225, 0.5) !important;
                }
                [data-theme="light"] [data-testid="stExpander"] .summary-row,
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .summary-row,
                html:not([data-theme="dark"]) [data-testid="stExpander"] .summary-row {
                    background: linear-gradient(135deg, rgba(248, 250, 252, 0.8), rgba(241, 245, 249, 0.8)) !important;
                    border: 1px solid rgba(203, 213, 225, 0.5) !important;
                }
                
                [data-testid="stExpander"] .summary-item {
                    display: flex;
                    flex-direction: column;
                    gap: 0.25rem;
                    padding: 0.5rem;
                    border-radius: 0.375rem;
                    text-align: center;
                }
                /* Dark mode summary items */
                [data-testid="stApp"][style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-item,
                [data-testid="stApp"][style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-item,
                [data-theme="dark"] [data-testid="stExpander"] .summary-item,
                .stApp[data-theme="dark"] [data-testid="stExpander"] .summary-item,
                html[data-theme="dark"] [data-testid="stExpander"] .summary-item,
                [style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-item,
                [style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-item {
                    background-color: rgba(255, 255, 255, 0.04) !important;
                    border: 1px solid rgba(250, 250, 250, 0.1) !important;
                }
                /* Light mode summary items - default */
                [data-testid="stExpander"] .summary-item {
                    background-color: rgba(255, 255, 255, 0.8) !important;
                    border: 1px solid rgba(226, 232, 240, 0.8) !important;
                }
                [data-theme="light"] [data-testid="stExpander"] .summary-item,
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .summary-item,
                html:not([data-theme="dark"]) [data-testid="stExpander"] .summary-item {
                    background-color: rgba(255, 255, 255, 0.8) !important;
                    border: 1px solid rgba(226, 232, 240, 0.8) !important;
                }
                
                [data-testid="stExpander"] .summary-label {
                    font-size: 0.65rem;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                    font-weight: 500;
                }
                /* Dark mode labels */
                [data-testid="stApp"][style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-label,
                [data-testid="stApp"][style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-label,
                [data-theme="dark"] [data-testid="stExpander"] .summary-label,
                .stApp[data-theme="dark"] [data-testid="stExpander"] .summary-label,
                html[data-theme="dark"] [data-testid="stExpander"] .summary-label,
                [style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-label,
                [style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-label {
                    color: rgba(250, 250, 250, 0.65) !important;
                }
                /* Light mode labels - default */
                [data-testid="stExpander"] .summary-label {
                    color: rgba(71, 85, 105, 0.8) !important;
                }
                [data-theme="light"] [data-testid="stExpander"] .summary-label,
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .summary-label,
                html:not([data-theme="dark"]) [data-testid="stExpander"] .summary-label {
                    color: rgba(71, 85, 105, 0.8) !important;
                }
                
                [data-testid="stExpander"] .summary-value {
                    font-size: 0.9rem;
                    font-weight: 700;
                }
                /* Dark mode values */
                [data-testid="stApp"][style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-value,
                [data-testid="stApp"][style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-value,
                [data-theme="dark"] [data-testid="stExpander"] .summary-value,
                .stApp[data-theme="dark"] [data-testid="stExpander"] .summary-value,
                html[data-theme="dark"] [data-testid="stExpander"] .summary-value,
                [style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-value,
                [style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-value {
                    color: rgba(250, 250, 250, 1) !important;
                }
                /* Light mode values - default */
                [data-testid="stExpander"] .summary-value {
                    color: rgba(15, 23, 42, 1) !important;
                }
                [data-theme="light"] [data-testid="stExpander"] .summary-value,
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .summary-value,
                html:not([data-theme="dark"]) [data-testid="stExpander"] .summary-value {
                    color: rgba(15, 23, 42, 1) !important;
                }
                
                [data-testid="stExpander"] .summary-item:last-child {
                    box-shadow: 0 0 8px rgba(15, 157, 88, 0.15);
                }
                /* Dark mode total item */
                [data-testid="stApp"][style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-item:last-child,
                [data-testid="stApp"][style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-item:last-child,
                [data-theme="dark"] [data-testid="stExpander"] .summary-item:last-child,
                .stApp[data-theme="dark"] [data-testid="stExpander"] .summary-item:last-child,
                html[data-theme="dark"] [data-testid="stExpander"] .summary-item:last-child,
                [style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-item:last-child,
                [style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-item:last-child {
                    background: linear-gradient(135deg, rgba(15, 157, 88, 0.2), rgba(15, 157, 88, 0.15)) !important;
                    border-color: rgba(15, 157, 88, 0.35) !important;
                }
                /* Light mode total item - default */
                [data-testid="stExpander"] .summary-item:last-child {
                    box-shadow: 0 0 8px rgba(15, 157, 88, 0.15);
                    background: linear-gradient(135deg, rgba(34, 197, 94, 0.15), rgba(34, 197, 94, 0.1)) !important;
                    border-color: rgba(34, 197, 94, 0.4) !important;
                }
                [data-theme="light"] [data-testid="stExpander"] .summary-item:last-child,
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .summary-item:last-child,
                html:not([data-theme="dark"]) [data-testid="stExpander"] .summary-item:last-child {
                    background: linear-gradient(135deg, rgba(34, 197, 94, 0.15), rgba(34, 197, 94, 0.1)) !important;
                    border-color: rgba(34, 197, 94, 0.4) !important;
                }
                
                [data-testid="stExpander"] .summary-item:last-child .summary-value {
                    font-size: 1rem;
                }
                /* Dark mode total value */
                [data-testid="stApp"][style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                [data-testid="stApp"][style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                [data-theme="dark"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                .stApp[data-theme="dark"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                html[data-theme="dark"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                [style*="background-color: rgb(14, 17, 23)"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                [style*="background-color:#0E1117"] [data-testid="stExpander"] .summary-item:last-child .summary-value {
                    color: #4ade80 !important;
                }
                /* Light mode total value - default */
                [data-testid="stExpander"] .summary-item:last-child .summary-value {
                    color: #16a34a !important;
                }
                [data-theme="light"] [data-testid="stExpander"] .summary-item:last-child .summary-value,
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .summary-item:last-child .summary-value,
                html:not([data-theme="dark"]) [data-testid="stExpander"] .summary-item:last-child .summary-value {
                    color: #16a34a !important;
                }
                
                /* Address sections - theme-aware */
                [data-testid="stExpander"] .address-block {
                    border-radius: 0.375rem;
                    padding: 0.5rem;
                    margin-top: 0.25rem;
                }
                .stApp[data-theme="dark"] [data-testid="stExpander"] .address-block {
                    background-color: rgba(38, 39, 48, 0.3);
                    border: 1px solid rgba(250, 250, 250, 0.08);
                }
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .address-block {
                    background-color: rgba(248, 250, 252, 0.6);
                    border: 1px solid rgba(226, 232, 240, 0.6);
                }
                .stApp[data-theme="dark"] [data-testid="stExpander"] .address-block div {
                    color: rgba(250, 250, 250, 0.9);
                }
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] .address-block div {
                    color: rgba(15, 23, 42, 0.9);
                }
                
                /* Compact spacing */
                [data-testid="stExpander"] .stMarkdown {
                    font-size: 0.8rem !important;
                    margin-bottom: 0.15rem !important;
                }
                
                /* Divider styling - theme-aware */
                [data-testid="stExpander"] hr {
                    margin: 0.5rem 0 !important;
                }
                .stApp[data-theme="dark"] [data-testid="stExpander"] hr {
                    border-color: rgba(250, 250, 250, 0.1) !important;
                }
                .stApp:not([data-theme="dark"]) [data-testid="stExpander"] hr {
                    border-color: rgba(226, 232, 240, 0.8) !important;
                }
                </style>
                <script>
                // Force headers to be visible in dark mode
                (function() {
                    function styleHeaders() {
                        const isDark = document.querySelector('[data-testid="stApp"]')?.style?.backgroundColor?.includes('rgb(14, 17, 23)') || 
                                     document.querySelector('[data-testid="stApp"]')?.style?.backgroundColor?.includes('#0E1117') ||
                                     document.querySelector('[data-theme="dark"]') ||
                                     window.getComputedStyle(document.body).backgroundColor.includes('rgb(14, 17, 23)');
                        
                        if (isDark) {
                            const headers = document.querySelectorAll('[data-testid="stExpander"] h3');
                            headers.forEach(h3 => {
                                // Remove custom styling to match table headers
                                h3.style.color = '';
                                h3.style.borderBottom = '';
                                h3.style.backgroundColor = '';
                                h3.style.padding = '';
                                h3.style.borderRadius = '';
                                h3.style.opacity = '1';
                                h3.style.fontWeight = '700';
                                h3.style.fontSize = '1rem';
                                h3.style.webkitFontSmoothing = 'antialiased';
                                h3.style.textRendering = 'optimizeLegibility';
                            });
                        }
                    }
                    // Run immediately and on mutations
                    styleHeaders();
                    setTimeout(styleHeaders, 100);
                    setTimeout(styleHeaders, 500);
                    const observer = new MutationObserver(styleHeaders);
                    observer.observe(document.body, { childList: true, subtree: true });
                })();
                </script>
                """, unsafe_allow_html=True)
                # Create invoice layout - compact and consistent
                col1, col2, col3 = st.columns([2, 2, 2])
                
                # ============================================================
                # GENERAL SECTION
                # ============================================================
                with col1:
                    st.markdown("### General")
                    sale_date = order.get('saleDate', '')
                    if sale_date:
                        try:
                            if isinstance(sale_date, str):
                                dt = datetime.fromisoformat(sale_date.replace('Z', '+00:00'))
                                formatted_date = dt.strftime('%b %d, %Y')
                            else:
                                formatted_date = sale_date.strftime('%b %d, %Y') if hasattr(sale_date, 'strftime') else str(sale_date)
                        except:
                            formatted_date = str(sale_date)
                    else:
                        formatted_date = '-'
                    
                    release_date = order.get('releaseDate', '')
                    if release_date:
                        try:
                            if isinstance(release_date, str):
                                dt = datetime.fromisoformat(release_date.replace('Z', '+00:00'))
                                formatted_release = dt.strftime('%b %d, %Y')
                            else:
                                formatted_release = release_date.strftime('%b %d, %Y') if hasattr(release_date, 'strftime') else str(release_date)
                        except:
                            formatted_release = str(release_date)
                    else:
                        formatted_release = formatted_date
                    
                    customer_class = order.get('customerClass', '-')
                    order_source = order.get('orderSource', '-')
                    associate = order.get('saleRep') or order.get('employee') or order.get('associate') or order.get('cashier') or '-'
                    customer_num = order.get('customerNumber', '-')
                    cart_id = order.get('cartId') or order.get('cartID') or order.get('cartNumber') or '-'
                    app_version = order.get('appVersion', '-')
                    device_name = order.get('deviceName', '-')
                    
                    # Ultra compact display
                    st.caption(f"**Order #** {int(order.get('orderNumber', 0))} | **Date** {formatted_date}")
                    st.caption(f"**Class** {customer_class} | **Source** {order_source}")
                    if customer_num and customer_num != '-':
                        cust_col1, cust_col2 = st.columns([4, 1])
                        with cust_col1:
                            st.caption(f"**Customer #** #{customer_num}")
                        with cust_col2:
                            if st.button("🔍", key=f"customer_search_{customer_num}", use_container_width=True, help="Click to search by customer number", type="secondary"):
                                # Use query parameters for navigation
                                st.query_params.page = "customers"
                                st.query_params.customer_number = str(customer_num)
                                st.rerun()
                    else:
                        st.caption(f"**Customer #** {customer_num}")
                    st.caption(f"**Associate** {associate}")
                    if app_version and app_version != '-' and str(app_version).lower() != 'none':
                        st.caption(f"**App** {app_version}")
                    if device_name and device_name != '-' and str(device_name).lower() != 'none':
                        st.caption(f"**Device** {device_name}")
                    if cart_id != '-':
                        st.caption(f"**Cart ID** {cart_id}")
                
                # ============================================================
                # PAYMENT(S) SECTION
                # ============================================================
                with col2:
                    st.markdown("### Payment(s)")
                    total_cost = float(order.get('totalCost', 0) or 0)
                    st.caption(f"**Total: ${total_cost:,.2f}**")
                    
                    # Try to parse paymentsField JSON for detailed payment info
                    payments_field = order.get('paymentsField', '')
                    raw_payments = []
                    if payments_field:
                        try:
                            parsed = json.loads(payments_field) if isinstance(payments_field, str) else payments_field
                            if isinstance(parsed, list):
                                raw_payments = [p for p in parsed if isinstance(p, (dict, list, str))]
                            elif isinstance(parsed, dict):
                                raw_payments = [parsed]
                        except Exception:
                            raw_payments = []
                    
                    payment_entries = []
                    for entry in raw_payments:
                        if isinstance(entry, dict):
                            payment_entries.append(entry)
                        elif isinstance(entry, str):
                            try:
                                parsed = json.loads(entry)
                                if isinstance(parsed, dict):
                                    payment_entries.append(parsed)
                            except Exception:
                                continue
                    
                    if not payment_entries:
                        fallback_amount = float(order.get('paymentAmount', total_cost) or total_cost)
                        fallback_method = order.get('paymentMethod') or order.get('paymentType')
                        fallback_account = order.get('paymentAccount')
                        if fallback_method or fallback_amount:
                            payment_entries.append(
                                {
                                    "paymentMethod": fallback_method or "Payment",
                                    "paymentType": order.get('paymentType'),
                                    "amount": fallback_amount,
                                    "paymentAccount": fallback_account,
                                }
                            )
                    
                    if payment_entries:
                        for idx, payment in enumerate(payment_entries, start=1):
                            method = payment.get('paymentMethod') or payment.get('method') or payment.get('paymentType') or "Payment"
                            p_type = payment.get('paymentType') or payment.get('type') or method
                            amount = float(payment.get('amount') or payment.get('paymentAmount') or 0)
                            account = payment.get('paymentAccount') or payment.get('cardNumber') or payment.get('last4')
                            card_brand = payment.get('cardType') or payment.get('cardBrand') or p_type
                            card_expiry = payment.get('cardExpiry') or payment.get('expirationDate')
                            auth_ref = payment.get('authRef') or payment.get('authorizationCode')
                            auth_code = payment.get('authCode') or payment.get('approvalCode')
                            capture_ref = payment.get('captureRef') or payment.get('transactionId')

                            st.caption(f"**{method}** – {p_type} · ${amount:,.2f}")

                            if sale_date:
                                try:
                                    if isinstance(sale_date, str):
                                        dt = datetime.fromisoformat(sale_date.replace('Z', '+00:00'))
                                        formatted_time = dt.strftime('%m/%d/%Y %I:%M %p')
                                    else:
                                        formatted_time = sale_date.strftime('%m/%d/%Y %I:%M %p') if hasattr(sale_date, 'strftime') else str(sale_date)
                                except Exception:
                                    formatted_time = str(sale_date)
                                st.caption(formatted_time)

                            if account:
                                account_str = str(account)
                                last4 = ''.join(filter(str.isdigit, account_str))[-4:] if any(ch.isdigit() for ch in account_str) else account_str[-4:]
                                st.caption(f"{card_brand} ••••{last4}")

                            if card_expiry:
                                st.caption(f"Exp {card_expiry}")
                            if auth_ref or auth_code:
                                st.caption(f"Auth: {auth_ref or auth_code}")
                            if capture_ref:
                                st.caption(f"Txn: {capture_ref}")

                            if idx < len(payment_entries):
                                st.markdown("---")
                    else:
                        st.caption("Payment details not available.")
                
                # ============================================================
                # SHIPPING SECTION
                # ============================================================
                with col3:
                    st.markdown("### Shipping")
                    ship_date = order.get('shipDate', '')
                    
                    # Format ship date
                    if ship_date:
                        try:
                            if isinstance(ship_date, str):
                                dt = datetime.fromisoformat(ship_date.replace('Z', '+00:00'))
                                formatted_ship_date = dt.strftime('%b %d, %Y')
                            else:
                                formatted_ship_date = ship_date.strftime('%b %d, %Y') if hasattr(ship_date, 'strftime') else str(ship_date)
                        except:
                            formatted_ship_date = str(ship_date)
                    else:
                        formatted_ship_date = formatted_date if sale_date else '-'
                    
                    st.caption(f"**Date** {formatted_ship_date}")
                
                # ============================================================
                # ADDRESSES SECTION - Compact
                # ============================================================
                st.markdown("<hr>", unsafe_allow_html=True)
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.markdown("### Billing")
                    bill_first = order.get('billFirstName', '')
                    bill_last = order.get('billLastName', '')
                    bill_addr1 = order.get('billAddress1', '')
                    bill_addr2 = order.get('billAddress2', '')
                    bill_city = order.get('billCity', '')
                    bill_state = order.get('billState', '')
                    bill_zip = order.get('billZipCode', '')
                    bill_country = order.get('billCountry', '')
                    bill_phone = order.get('billPhone', '')
                    bill_email = order.get('billEmail', '')
                    
                    addr_lines = []
                    if bill_first or bill_last:
                        addr_lines.append(f"{bill_first} {bill_last}".strip())
                    if bill_addr1:
                        addr_lines.append(bill_addr1)
                    if bill_addr2:
                        addr_lines.append(bill_addr2)
                    if bill_city or bill_state:
                        addr_parts = [p for p in [bill_city, bill_state, bill_zip, bill_country] if p]
                        addr_lines.append(", ".join(addr_parts))
                    if bill_phone:
                        addr_lines.append(bill_phone)
                    if bill_email:
                        addr_lines.append(bill_email)
                    
                    if addr_lines:
                        billing_html = f'<div class="address-block">' + ''.join([f'<div>{line}</div>' for line in addr_lines]) + '</div>'
                        st.markdown(billing_html, unsafe_allow_html=True)
                
                with col2:
                    st.markdown("### Shipping")
                    ship_first = order.get('shipFirstName', '')
                    ship_last = order.get('shipLastName', '')
                    ship_addr1 = order.get('shipAddress1', '')
                    ship_addr2 = order.get('shipAddress2', '')
                    ship_city = order.get('shipCity', '')
                    ship_state = order.get('shipState', '')
                    ship_zip = order.get('shipZipCode', '')
                    ship_country = order.get('shipCountry', '')
                    ship_phone = order.get('shipPhone', '')
                    ship_email = order.get('shipEmail', '')
                    
                    addr_lines = []
                    if ship_first or ship_last:
                        addr_lines.append(f"{ship_first} {ship_last}".strip())
                    if ship_addr1:
                        addr_lines.append(ship_addr1)
                    if ship_addr2:
                        addr_lines.append(ship_addr2)
                    if ship_city or ship_state:
                        addr_parts = [p for p in [ship_city, ship_state, ship_zip, ship_country] if p]
                        addr_lines.append(", ".join(addr_parts))
                    if ship_phone:
                        addr_lines.append(ship_phone)
                    if ship_email:
                        addr_lines.append(ship_email)
                    
                    if addr_lines:
                        shipping_html = f'<div class="address-block">' + ''.join([f'<div>{line}</div>' for line in addr_lines]) + '</div>'
                        st.markdown(shipping_html, unsafe_allow_html=True)
                
                with col3:
                    delivery_method = order.get('deliveryMethod', '')
                    if 'pickup' in str(delivery_method).lower():
                        st.markdown("### Pickup Location")
                    else:
                        st.markdown("### Ship From")
                    
                    sale_location = order.get('saleLocation', '-')
                    ship_from_lines = [sale_location] if sale_location != '-' else []
                    ship_from_lines.append("Rick Belisle, 405 114th Ave, Suite 120, Bellevue, WA 98004")
                    ship_from_lines.append("206-020-2020")
                    
                    ship_from_html = f'<div class="address-block">' + ''.join([f'<div>{line}</div>' for line in ship_from_lines]) + '</div>'
                    st.markdown(ship_from_html, unsafe_allow_html=True)
                
                # ============================================================
                # TAX EXEMPT SECTION
                # ============================================================
                tax_exempt = order.get('taxExempt', 0)
                if tax_exempt:
                    st.markdown("<hr>", unsafe_allow_html=True)
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown("### Tax Exempt")
                        st.caption("**Exempt:** YES")
                        tax_exempt_number = order.get('taxExemptNumber') or order.get('taxId') or '-'
                        if tax_exempt_number != '-':
                            st.caption(f"**Tax Exempt #:** {tax_exempt_number}")
                    
                    with col2:
                        st.markdown("### Driver License")
                        bill_first_name = order.get('billFirstName', '').upper()
                        bill_last_name = order.get('billLastName', '').upper()
                        if bill_first_name or bill_last_name:
                            st.caption(f"**First:** {bill_first_name}")
                            st.caption(f"**Last:** {bill_last_name}")
                        
                        driver_license = order.get('driverLicense') or order.get('licenseNumber') or '-'
                        license_state = order.get('licenseState') or order.get('billState') or '-'
                        license_expire = order.get('licenseExpire') or order.get('licenseExpiration') or '-'
                        
                        if driver_license != '-':
                            st.caption(f"**License #:** {driver_license}")
                        if license_state != '-':
                            st.caption(f"**State:** {license_state}")
                        if license_expire != '-':
                            st.caption(f"**Expires:** {license_expire}")
                
                # ============================================================
                # ITEMS SECTION - Compact table with clickable products
                # ============================================================
                if not items_df.empty:
                    st.markdown("<hr>", unsafe_allow_html=True)
                    st.markdown("### Items")
                    
                    # Table header - consistent with item rows - selectable and copyable
                    header_cols = st.columns([0.4, 1.2, 2, 1, 1, 0.6, 0.9, 0.9])
                    with header_cols[0]:
                        st.markdown('<span class="selectable-header">**#**</span>', unsafe_allow_html=True)
                    with header_cols[1]:
                        st.markdown('<span class="selectable-header">**OPSKU**</span>', unsafe_allow_html=True)
                    with header_cols[2]:
                        st.markdown('<span class="selectable-header">**Title**</span>', unsafe_allow_html=True)
                    with header_cols[3]:
                        st.markdown('<span class="selectable-header">**Prod type**</span>', unsafe_allow_html=True)
                    with header_cols[4]:
                        st.markdown('<span class="selectable-header">**Prod category**</span>', unsafe_allow_html=True)
                    with header_cols[5]:
                        st.markdown('<span class="selectable-header">**Qty**</span>', unsafe_allow_html=True)
                    with header_cols[6]:
                        st.markdown('<span class="selectable-header">**Price**</span>', unsafe_allow_html=True)
                    with header_cols[7]:
                        st.markdown('<span class="selectable-header">**Ext**</span>', unsafe_allow_html=True)
                    st.markdown("<hr style='margin: 0.25rem 0;'>", unsafe_allow_html=True)
                    
                    # Display each item with clickable product title
                    for idx, item in items_df.iterrows():
                        item_num = idx + 1
                        description = item.get('productTitle', 'N/A')
                        sku = item.get('oPSKU', '')
                        product_type = item.get('productType', '')
                        product_category = item.get('productCategory', '')
                        alcohol_level = item.get('alcoholLevel', '')
                        volume = item.get('specVolume', '')
                        
                        qty = int(item.get('qty', 0) or 0)
                        unit_price = float(item.get('unitPrice', 0) or 0)
                        extended_cost = float(item.get('revenue', item.get('unitPrice', 0) * qty) or 0)
                        total_discount = float(item.get('totalDiscount', 0) or 0)
                        
                        # Create compact row with Streamlit columns
                        row_cols = st.columns([0.4, 1.2, 2, 1, 1, 0.6, 0.9, 0.9])
                        
                        with row_cols[0]:
                            st.caption(f"**{item_num}**")
                        
                        with row_cols[1]:
                            # OPSKU with search icon
                            if sku:
                                sku_col1, sku_col2 = st.columns([3, 1])
                                with sku_col1:
                                    st.caption(f"`{sku}`")
                                with sku_col2:
                                    sku_button_key = f"sku_link_{selected}_{idx}"
                                    if st.button("🔍", key=sku_button_key, use_container_width=True, help="Click to search by OPSKU", type="secondary"):
                                        st.query_params.page = "catalog"
                                        st.query_params.search = sku
                                        st.query_params.search_type = "opsku"
                                        st.rerun()
                            else:
                                st.caption("-")
                        
                        with row_cols[2]:
                            # Title with search icon
                            if description and description != 'N/A':
                                title_col1, title_col2 = st.columns([4, 1])
                                with title_col1:
                                    st.caption(f"**{description}**")
                                with title_col2:
                                    title_search_key = f"title_search_{selected}_{idx}"
                                    if st.button("🔍", key=title_search_key, use_container_width=True, help="Click to search by title", type="secondary"):
                                        st.query_params.page = "catalog"
                                        st.query_params.search = description
                                        st.query_params.search_type = "title"
                                        st.rerun()
                            else:
                                st.caption(description)
                        
                        with row_cols[3]:
                            # Prod type with search icon
                            if product_type and product_type != '-':
                                prod_type_col1, prod_type_col2 = st.columns([4, 1])
                                with prod_type_col1:
                                    st.caption(product_type if product_type else "-")
                                with prod_type_col2:
                                    prod_type_search_key = f"prod_type_search_{selected}_{idx}"
                                    if st.button("🔍", key=prod_type_search_key, use_container_width=True, help="Click to search by product type", type="secondary"):
                                        st.query_params.page = "catalog"
                                        st.query_params.search = product_type
                                        st.query_params.search_type = "type"
                                        st.rerun()
                            else:
                                st.caption(product_type if product_type else "-")
                        
                        with row_cols[4]:
                            # Prod category
                            st.caption(product_category if product_category else "-")
                        
                        with row_cols[5]:
                            st.caption(f"**{qty}**")
                        
                        with row_cols[6]:
                            st.caption(f"${unit_price:,.2f}")
                        
                        with row_cols[7]:
                            st.caption(f"**${extended_cost:,.2f}**")
                        
                        # Additional details below (alcohol level, volume, discount) - show in a compact way
                        if alcohol_level or volume or total_discount != 0:
                            detail_cols = st.columns([0.4, 1.2, 2, 1, 1, 0.6, 0.9, 0.9])
                            with detail_cols[2]:
                                detail_parts = []
                                if alcohol_level:
                                    detail_parts.append(f"{alcohol_level}%")
                                if volume:
                                    detail_parts.append(volume)
                                if detail_parts:
                                    st.caption(" | ".join(detail_parts))
                            if total_discount != 0:
                                with detail_cols[2]:
                                    st.caption(f"*Discount: -${abs(total_discount):,.2f}*")
                    
                    # Clean Order Summary - using columns for better formatting
                    subtotal = float(order.get('subTotal', 0) or 0)
                    shipping = float(order.get('totalShipAndHandlingCost', 0) or 0)
                    tax = float(order.get('totalTax', 0) or 0)
                    tips = float(order.get('totalTips', 0) or 0)
                    discount = float(order.get('totalDiscount', 0) or 0)
                    total = float(order.get('totalCost', 0) or 0)
                    
                    # Use HTML with JavaScript to detect theme and apply proper colors
                    summary_html = f"""
                    <script>
                    (function() {{
                        const isDark = document.querySelector('[data-testid="stApp"]')?.style?.backgroundColor?.includes('rgb(14, 17, 23)') || 
                                     document.querySelector('[data-testid="stApp"]')?.style?.backgroundColor?.includes('#0E1117') ||
                                     document.querySelector('[data-theme="dark"]') ||
                                     window.getComputedStyle(document.body).backgroundColor.includes('rgb(14, 17, 23)');
                        
                        const summaryRow = document.currentScript.nextElementSibling;
                        if (summaryRow && summaryRow.classList.contains('summary-row')) {{
                            if (isDark) {{
                                summaryRow.style.background = 'linear-gradient(135deg, rgba(38, 39, 48, 0.8), rgba(30, 31, 40, 0.8))';
                                summaryRow.style.border = '1px solid rgba(250, 250, 250, 0.15)';
                                const items = summaryRow.querySelectorAll('.summary-item');
                                items.forEach(item => {{
                                    item.style.background = 'rgba(255, 255, 255, 0.04)';
                                    item.style.border = '1px solid rgba(250, 250, 250, 0.1)';
                                    const label = item.querySelector('.summary-label');
                                    const value = item.querySelector('.summary-value');
                                    if (label) label.style.color = 'rgba(250, 250, 250, 0.65)';
                                    if (value && !item.classList.contains('summary-item-total')) value.style.color = 'rgba(250, 250, 250, 1)';
                                }});
                                const totalItem = summaryRow.querySelector('.summary-item:last-child');
                                if (totalItem) {{
                                    totalItem.style.background = 'linear-gradient(135deg, rgba(15, 157, 88, 0.2), rgba(15, 157, 88, 0.15))';
                                    totalItem.style.borderColor = 'rgba(15, 157, 88, 0.35)';
                                    const totalValue = totalItem.querySelector('.summary-value');
                                    if (totalValue) totalValue.style.color = '#4ade80';
                                }}
                            }}
                        }}
                    }})();
                    </script>
                    <div class="summary-row">
                        <div class="summary-item">
                            <span class="summary-label">Subtotal</span>
                            <span class="summary-value">${subtotal:,.2f}</span>
                        </div>
                        <div class="summary-item">
                            <span class="summary-label">S & H</span>
                            <span class="summary-value">${shipping:,.2f}</span>
                        </div>
                        <div class="summary-item">
                            <span class="summary-label">Tax</span>
                            <span class="summary-value">${tax:,.2f}</span>
                        </div>
                        <div class="summary-item">
                            <span class="summary-label">Tips</span>
                            <span class="summary-value">${tips:,.2f}</span>
                        </div>
                        <div class="summary-item">
                            <span class="summary-label">Discount</span>
                            <span class="summary-value">${discount:,.2f}</span>
                        </div>
                        <div class="summary-item summary-item-total">
                            <span class="summary-label">Total</span>
                            <span class="summary-value">${total:,.2f}</span>
                        </div>
                    </div>
                    """
                    st.markdown(summary_html, unsafe_allow_html=True)
                else:
                    st.info(f"No line items found for order #{selected}.")
        else:
            st.info(f"Order #{selected} not found.")
    except OperationalError:
        st.info("No order data yet. Run a sync for an orders date on Overview.")

# Add settings button at bottom of sidebar
# Settings moved to hamburger menu
