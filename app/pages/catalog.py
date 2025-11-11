import streamlit as st
import pandas as pd
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from typing import Dict, Tuple
from app.middleware import require_authentication
from app.core.tenant_context import TenantContext
from app.components.ui import render_dashboard_page, format_dataframe_for_display
from app.db.database import get_cached_engine

st.set_page_config(page_title="Catalog • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get organization context
organization_id = TenantContext.require_organization()

# Shared layout
render_dashboard_page(
    "Catalog",
    "Search products from your organization's catalog. Use Settings to sync data.",
)


@st.cache_data(show_spinner=False, ttl=60)
def load_catalog_snapshot(org_id: str | None) -> Tuple[pd.DataFrame, Dict[str, str]]:
    engine = get_cached_engine()
    try:
        with engine.begin() as conn:
            try:
                df = pd.read_sql_query(
                    text("SELECT * FROM catalog WHERE organization_id = :org_id ORDER BY title"),
                    conn,
                    params={"org_id": org_id},
                )
            except OperationalError:
                df = pd.read_sql_query(
                    text("SELECT * FROM catalog ORDER BY title"),
                    conn,
                )
            
            category_map: Dict[str, str] = {}
            try:
                category_df = pd.read_sql_query(
                    """
                    SELECT oli.oPSKU, oli.productCategory, o.saleDate
                    FROM order_line_items oli
                    JOIN orders o ON oli.orderNumber = o.orderNumber
                    WHERE oli.productCategory IS NOT NULL AND oli.productCategory != ''
                    ORDER BY o.saleDate DESC, oli.oPSKU
                    """,
                    conn,
                )
                for _, row in category_df.iterrows():
                    opsku = row.get("oPSKU")
                    category = row.get("productCategory")
                    if opsku and category and opsku not in category_map:
                        category_map[opsku] = category
            except OperationalError:
                pass
            
            return df, category_map
    except OperationalError:
        return pd.DataFrame(), {}


df, category_map = load_catalog_snapshot(organization_id)

if df.empty:
    st.info("No catalog data available. Go to Settings and sync your data.")
    st.stop()

if category_map:
    df["productCategory"] = df["opsku"].map(category_map)

# Filters section (multiselect dropdowns)
st.subheader("Filters")
col1, col2, col3 = st.columns(3)

with col1:
    if "status" in df.columns:
        status_options = sorted(df["status"].dropna().unique().tolist())
        selected_status = st.multiselect("Filter by Status", options=status_options)
    else:
        selected_status = []

with col2:
    if "productType" in df.columns:
        type_options = sorted(df["productType"].dropna().unique().tolist())
        default_type = []
        if 'search' in st.query_params and 'search_type' in st.query_params:
            if st.query_params.search_type == "type" and st.query_params.search in type_options:
                default_type = [st.query_params.search]
        elif 'catalog_search' in st.session_state and 'catalog_search_type' in st.session_state:
            if st.session_state.catalog_search_type == "type" and st.session_state.catalog_search in type_options:
                default_type = [st.session_state.catalog_search]
        selected_type = st.multiselect("Filter by Type", options=type_options, default=default_type)
    else:
        selected_type = []

with col3:
    if "productCategory" in df.columns:
        category_options = sorted(df["productCategory"].dropna().unique().tolist())
        selected_category = st.multiselect("Filter by Product Category", options=category_options)
    else:
        selected_category = []

st.subheader("Search")
col1, col2, col3 = st.columns(3)

with col1:
    default_part_no = ""
    if 'search' in st.query_params and 'search_type' in st.query_params:
        if st.query_params.search_type == "opsku":
            default_part_no = st.query_params.search
    elif 'catalog_search' in st.session_state and 'catalog_search_type' in st.session_state:
        if st.session_state.catalog_search_type == "opsku":
            default_part_no = st.session_state.catalog_search
    search_part_no = st.text_input("Search by Part No.", value=default_part_no, placeholder="Enter part number...")

with col2:
    search_upc = st.text_input("Search by UPC", placeholder="Enter UPC...")

with col3:
    default_title = ""
    if 'search' in st.query_params and 'search_type' in st.query_params:
        if st.query_params.search_type == "title":
            default_title = st.query_params.search
    elif 'catalog_search' in st.session_state and 'catalog_search_type' in st.session_state:
        if st.session_state.catalog_search_type == "title":
            default_title = st.session_state.catalog_search
    search_title = st.text_input("Search by Title", value=default_title, placeholder="Enter title...")

filtered_df = df.copy()

if selected_status and "status" in filtered_df.columns:
    filtered_df = filtered_df[filtered_df["status"].isin(selected_status)]

if selected_type and "productType" in filtered_df.columns:
    filtered_df = filtered_df[filtered_df["productType"].isin(selected_type)]

if selected_category and "productCategory" in filtered_df.columns:
    filtered_df = filtered_df[filtered_df["productCategory"].isin(selected_category)]

if search_part_no:
    search_part_lower = search_part_no.lower()
    part_no_matches = pd.DataFrame()
    opsku_matches = pd.DataFrame()
    if "partNo" in filtered_df.columns:
        part_no_matches = filtered_df[
            filtered_df.apply(lambda r: search_part_lower in str(r.get("partNo", "")).lower(), axis=1)
        ]
    if "opsku" in filtered_df.columns:
        opsku_matches = filtered_df[
            filtered_df.apply(lambda r: search_part_lower in str(r.get("opsku", "")).lower(), axis=1)
        ]
    if not part_no_matches.empty or not opsku_matches.empty:
        filtered_df = pd.concat([part_no_matches, opsku_matches]).drop_duplicates()

if search_upc and "upc" in filtered_df.columns:
    search_upc_lower = search_upc.lower()
    filtered_df = filtered_df[
        filtered_df.apply(lambda r: search_upc_lower in str(r.get("upc", "")).lower(), axis=1)
    ]

if search_title and "title" in filtered_df.columns:
    search_title_lower = search_title.lower()
    filtered_df = filtered_df[
        filtered_df.apply(lambda r: search_title_lower in str(r.get("title", "")).lower(), axis=1)
    ]

st.dataframe(format_dataframe_for_display(filtered_df), use_container_width=True)
st.caption(f"Showing {len(filtered_df)} of {len(df)} product(s)")

# Add settings button at bottom of sidebar
# Settings moved to hamburger menu

