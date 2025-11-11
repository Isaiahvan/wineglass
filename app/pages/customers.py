import streamlit as st
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
import os
from app.middleware import require_authentication
from app.core.tenant_context import TenantContext
from app.components.ui import render_dashboard_page, format_dataframe_for_display
from app.db.repo import initialize_database
from app.db.database import get_cached_engine

st.set_page_config(page_title="Customers • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get organization context
organization_id = TenantContext.require_organization()

# Shared layout
render_dashboard_page(
    "Customers",
    "Browse and filter customers from your organization's data. Use Settings → Data Sync to populate data.",
)

# Initialize database to ensure tables exist
initialize_database()

engine = get_cached_engine()


@st.cache_data(show_spinner=False, ttl=60)
def load_customers_snapshot(org_id: str | None) -> pd.DataFrame:
    try:
        with engine.begin() as conn:
            existing_columns = [
                row[1]
                for row in conn.execute(text("PRAGMA table_info(customers)"))
            ]
            
            select_cols = [
                col
                for col in [
                    "customerNumber",
                    "firstName",
                    "lastName",
                    "email",
                    "phone",
                    "company",
                    "address",
                    "city",
                    "state",
                    "zipCode",
                    "country",
                    "customerClass",
                    "lastUpdatedDateTime",
                ]
                if col in existing_columns
            ]
            
            if not select_cols:
                return pd.DataFrame(
                    columns=[
                        "customerNumber",
                        "firstName",
                        "lastName",
                        "email",
                        "phone",
                        "company",
                        "address",
                        "city",
                        "state",
                        "zipCode",
                        "country",
                        "customerClass",
                        "lastUpdatedDateTime",
                    ]
                )
            
            order_by = (
                "lastUpdatedDateTime DESC"
                if "lastUpdatedDateTime" in existing_columns
                else "customerNumber DESC"
            )
            
            base_query = f"SELECT {', '.join(select_cols)} FROM customers"
            
            if "organization_id" in existing_columns and org_id:
                query = f"{base_query} WHERE organization_id = :org_id ORDER BY {order_by}"
                df = pd.read_sql_query(text(query), conn, params={"org_id": org_id})
            else:
                query = f"{base_query} ORDER BY {order_by}"
                df = pd.read_sql_query(text(query), conn)
            
            expected_cols = [
                "customerNumber",
                "firstName",
                "lastName",
                "email",
                "phone",
                "company",
                "address",
                "city",
                "state",
                "zipCode",
                "country",
                "customerClass",
                "lastUpdatedDateTime",
            ]
            for col in expected_cols:
                if col not in df.columns:
                    df[col] = None
            return df
    except OperationalError:
        return pd.DataFrame(
            columns=[
                "customerNumber",
                "firstName",
                "lastName",
                "email",
                "phone",
                "company",
                "address",
                "city",
                "state",
                "zipCode",
                "country",
                "customerClass",
                "lastUpdatedDateTime",
            ]
        )
    except Exception as exc:
        st.error(f"Error loading customers: {exc}")
        return pd.DataFrame(
            columns=[
                "customerNumber",
                "firstName",
                "lastName",
                "email",
                "phone",
                "company",
                "address",
                "city",
                "state",
                "zipCode",
                "country",
                "customerClass",
                "lastUpdatedDateTime",
            ]
        )


df = load_customers_snapshot(organization_id)

# ============================================================================
# SEARCH & FILTER SECTION
# ============================================================================
with st.expander("🔍 Search & Filter Customers", expanded=False):
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        # Check if we came from orders page with a customer number filter
        default_customer_number = ""
        if 'customer_number' in st.query_params:
            default_customer_number = str(st.query_params.customer_number)
        elif 'customer_number_filter' in st.session_state and st.session_state.customer_number_filter:
            default_customer_number = str(st.session_state.customer_number_filter)
        
        customer_number_input = st.text_input("Customer Number", value=default_customer_number, help="Search by customer number")
        # Convert to int for filtering, default to 0 if empty or invalid
        try:
            customer_number = int(customer_number_input) if customer_number_input else 0
        except ValueError:
            customer_number = 0
        first_name = st.text_input("First Name", value="", help="Search by first name")
    
    with col2:
        last_name = st.text_input("Last Name", value="", help="Search by last name")
        email = st.text_input("Email", value="", help="Search by email")
    
    with col3:
        company = st.text_input("Company", value="", help="Search by company name")
        city = st.text_input("City", value="", help="Search by city")
    
    with col4:
        # Get distinct customer classes (filtered by organization)
        try:
            with engine.begin() as conn:
                try:
                    classes = conn.execute(text("SELECT DISTINCT customerClass FROM customers WHERE organization_id = :org_id AND customerClass IS NOT NULL ORDER BY customerClass"), {"org_id": organization_id}).fetchall()
                except OperationalError:
                    # Fallback if organization_id column doesn't exist
                    classes = conn.execute(text("SELECT DISTINCT customerClass FROM customers WHERE customerClass IS NOT NULL ORDER BY customerClass")).fetchall()
                class_options = sorted([c[0] for c in classes if c[0]])
                class_selected = st.multiselect("Customer Class", options=class_options, default=[], help="Filter by customer class")
                selected_classes = class_selected if class_selected else []
        except:
            selected_classes = []
            st.multiselect("Customer Class", options=[], default=[], help="Filter by customer class")
        
        # Get distinct states (filtered by organization)
        try:
            with engine.begin() as conn:
                try:
                    states = conn.execute(text("SELECT DISTINCT state FROM customers WHERE organization_id = :org_id AND state IS NOT NULL ORDER BY state"), {"org_id": organization_id}).fetchall()
                except OperationalError:
                    states = conn.execute(text("SELECT DISTINCT state FROM customers WHERE state IS NOT NULL ORDER BY state")).fetchall()
                state_options = sorted([s[0] for s in states if s[0]])
                state_selected = st.selectbox("State", options=["All"] + state_options, index=0)
                state = "" if state_selected == "All" else state_selected
        except:
            state = ""
            st.selectbox("State", options=["All"], index=0)
        
        # Get distinct countries (filtered by organization)
        try:
            with engine.begin() as conn:
                try:
                    countries = conn.execute(text("SELECT DISTINCT country FROM customers WHERE organization_id = :org_id AND country IS NOT NULL ORDER BY country"), {"org_id": organization_id}).fetchall()
                except OperationalError:
                    countries = conn.execute(text("SELECT DISTINCT country FROM customers WHERE country IS NOT NULL ORDER BY country")).fetchall()
                country_options = sorted([c[0] for c in countries if c[0]])
                country_selected = st.selectbox("Country", options=["All"] + country_options, index=0)
                country = "" if country_selected == "All" else country_selected
        except:
            country = ""
            st.selectbox("Country", options=["All"], index=0)

# Apply filters
if not df.empty:
    filtered_df = df.copy()
    
    # Filter by customer number
    if customer_number > 0:
        filtered_df = filtered_df[filtered_df["customerNumber"] == customer_number]
    
    # Filter by first name
    if first_name:
        filtered_df = filtered_df[filtered_df["firstName"].astype(str).str.contains(first_name, case=False, na=False)]
    
    # Filter by last name
    if last_name:
        filtered_df = filtered_df[filtered_df["lastName"].astype(str).str.contains(last_name, case=False, na=False)]
    
    # Filter by email
    if email:
        filtered_df = filtered_df[filtered_df["email"].astype(str).str.contains(email, case=False, na=False)]
    
    # Filter by company
    if company:
        filtered_df = filtered_df[filtered_df["company"].astype(str).str.contains(company, case=False, na=False)]
    
    # Filter by city
    if city:
        filtered_df = filtered_df[filtered_df["city"].astype(str).str.contains(city, case=False, na=False)]
    
    # Filter by state
    if state:
        filtered_df = filtered_df[filtered_df["state"] == state]
    
    # Filter by country
    if country:
        filtered_df = filtered_df[filtered_df["country"] == country]
    
    # Filter by customer class
    if selected_classes:
        filtered_df = filtered_df[filtered_df["customerClass"].isin(selected_classes)]
    
    df_formatted = format_dataframe_for_display(filtered_df)
    st.dataframe(df_formatted, use_container_width=True)
    
    # Show count
    st.caption(f"Showing {len(filtered_df)} of {len(df)} customers")
else:
    df_formatted = format_dataframe_for_display(df)
    st.dataframe(df_formatted, use_container_width=True)

# Add settings button at bottom of sidebar
# Settings moved to hamburger menu

