"""Filter component for dashboard."""

import streamlit as st
from typing import Dict, Any, List, Optional
from datetime import date
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os


class DashboardFilters:
    """Dashboard filter component."""
    
    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
    
    def render_filters(self, in_sidebar: bool = False) -> Dict[str, Any]:
        """Render filter UI and return filter values.
        
        Args:
            in_sidebar: If True, avoid using columns (which aren't allowed in sidebar)
        """
        filters = {}
        
        with st.expander("🔍 Advanced Filters", expanded=False):
            # Order filters
            st.subheader("Order Filters")
            if in_sidebar:
                # Stack all filters vertically in sidebar
                filters["order_source"] = st.multiselect(
                    "Order Source",
                    options=self._get_distinct_values("fact_orders", "orderSource"),
                    key="filter_order_source"
                )
                filters["original_order_source"] = st.multiselect(
                    "Original Order Source",
                    options=self._get_distinct_values("fact_orders", "originalOrderSource"),
                    key="filter_original_order_source"
                )
                filters["order_status"] = st.multiselect(
                    "Order Status",
                    options=self._get_distinct_values("fact_orders", "orderStatus"),
                    key="filter_order_status"
                )
                filters["sales_rep"] = st.multiselect(
                    "Sales Rep",
                    options=self._get_distinct_values("fact_orders", "employee"),
                    key="filter_sales_rep"
                )
                filters["cashier"] = st.multiselect(
                    "Cashier",
                    options=self._get_distinct_values("fact_orders", "cashier"),
                    key="filter_cashier"
                )
                filters["customer_class_type"] = st.multiselect(
                    "Customer Class Type",
                    options=self._get_distinct_values("fact_orders", "customer_type"),
                    key="filter_customer_class_type"
                )
                filters["customer_class"] = st.multiselect(
                    "Customer Class",
                    options=self._get_distinct_values("orders", "customerClass"),
                    key="filter_customer_class"
                )
                filters["location"] = st.multiselect(
                    "Location",
                    options=self._get_distinct_values("fact_orders", "saleLocation"),
                    key="filter_location"
                )
                filters["delivery_method"] = st.multiselect(
                    "Delivery Method",
                    options=self._get_distinct_values("fact_orders", "deliveryMethod"),
                    key="filter_delivery_method"
                )
            else:
                col1, col2, col3 = st.columns(3)
                with col1:
                    filters["order_source"] = st.multiselect(
                        "Order Source",
                        options=self._get_distinct_values("fact_orders", "orderSource"),
                        key="filter_order_source"
                    )
                    filters["original_order_source"] = st.multiselect(
                        "Original Order Source",
                        options=self._get_distinct_values("fact_orders", "originalOrderSource"),
                        key="filter_original_order_source"
                    )
                    filters["order_status"] = st.multiselect(
                        "Order Status",
                        options=self._get_distinct_values("fact_orders", "orderStatus"),
                        key="filter_order_status"
                    )
                with col2:
                    filters["sales_rep"] = st.multiselect(
                        "Sales Rep",
                        options=self._get_distinct_values("fact_orders", "employee"),
                        key="filter_sales_rep"
                    )
                    filters["cashier"] = st.multiselect(
                        "Cashier",
                        options=self._get_distinct_values("fact_orders", "cashier"),
                        key="filter_cashier"
                    )
                    filters["location"] = st.multiselect(
                        "Location",
                        options=self._get_distinct_values("fact_orders", "saleLocation"),
                        key="filter_location"
                    )
                with col3:
                    filters["customer_class_type"] = st.multiselect(
                        "Customer Class Type",
                        options=self._get_distinct_values("fact_orders", "customer_type"),
                        key="filter_customer_class_type"
                    )
                    filters["customer_class"] = st.multiselect(
                        "Customer Class",
                        options=self._get_distinct_values("orders", "customerClass"),
                        key="filter_customer_class"
                    )
                    filters["delivery_method"] = st.multiselect(
                        "Delivery Method",
                        options=self._get_distinct_values("fact_orders", "deliveryMethod"),
                        key="filter_delivery_method"
                    )
            
            st.divider()
            
            # Location filters
            st.subheader("Location Filters")
            if in_sidebar:
                filters["bill_country"] = st.multiselect(
                    "Bill Country",
                    options=self._get_distinct_values("fact_orders", "billCountry"),
                    key="filter_bill_country"
                )
                filters["bill_state"] = st.multiselect(
                    "Bill State",
                    options=self._get_distinct_values("fact_orders", "billState"),
                    key="filter_bill_state"
                )
                filters["ship_country"] = st.multiselect(
                    "Ship Country",
                    options=self._get_distinct_values("fact_orders", "shipCountry"),
                    key="filter_ship_country"
                )
                filters["ship_state"] = st.multiselect(
                    "Ship State",
                    options=self._get_distinct_values("fact_orders", "shipState"),
                    key="filter_ship_state"
                )
                filters["ship_county"] = st.multiselect(
                    "Ship County/Tax Region",
                    options=self._get_distinct_values("fact_orders", "shipCounty"),
                    key="filter_ship_county"
                )
            else:
                col1, col2, col3 = st.columns(3)
                with col1:
                    filters["bill_country"] = st.multiselect(
                        "Bill Country",
                        options=self._get_distinct_values("fact_orders", "billCountry"),
                        key="filter_bill_country"
                    )
                    filters["bill_state"] = st.multiselect(
                        "Bill State",
                        options=self._get_distinct_values("fact_orders", "billState"),
                        key="filter_bill_state"
                    )
                with col2:
                    filters["ship_country"] = st.multiselect(
                        "Ship Country",
                        options=self._get_distinct_values("fact_orders", "shipCountry"),
                        key="filter_ship_country"
                    )
                    filters["ship_state"] = st.multiselect(
                        "Ship State",
                        options=self._get_distinct_values("fact_orders", "shipState"),
                        key="filter_ship_state"
                    )
                with col3:
                    filters["ship_county"] = st.multiselect(
                        "Ship County/Tax Region",
                        options=self._get_distinct_values("fact_orders", "shipCounty"),
                        key="filter_ship_county"
                    )
            
            st.divider()
            
            # Product filters
            st.subheader("Product Filters")
            if in_sidebar:
                filters["product_category"] = st.multiselect(
                    "Product Category",
                    options=self._get_distinct_values("fact_order_items", "product_category"),
                    key="filter_product_category"
                )
                filters["product_type"] = st.multiselect(
                    "Product Type",
                    options=self._get_distinct_values("fact_order_items", "product_type"),
                    key="filter_product_type"
                )
                filters["product_brand"] = st.multiselect(
                    "Product Brand",
                    options=self._get_distinct_values("fact_order_items", "product_brand"),
                    key="filter_product_brand"
                )
                filters["product_vintage"] = st.multiselect(
                    "Product Vintage",
                    options=self._get_distinct_values("fact_order_items", "product_vintage"),
                    key="filter_product_vintage"
                )
                filters["product_varietal"] = st.multiselect(
                    "Product Varietal",
                    options=self._get_distinct_values("fact_order_items", "product_varietal"),
                    key="filter_product_varietal"
                )
                filters["product_vendor"] = st.multiselect(
                    "Product Vendor",
                    options=self._get_distinct_values("fact_order_items", "product_vendor"),
                    key="filter_product_vendor"
                )
                filters["alcohol_level"] = st.multiselect(
                    "Alcohol Level",
                    options=self._get_distinct_values("fact_order_items", "alcohol_level"),
                    key="filter_alcohol_level"
                )
                filters["unit_price_min"] = st.number_input(
                    "Unit Price Min ($)",
                    min_value=0.0,
                    value=0.0,
                    step=1.0,
                    key="filter_unit_price_min"
                )
                filters["unit_price_max"] = st.number_input(
                    "Unit Price Max ($)",
                    min_value=0.0,
                    value=10000.0,
                    step=1.0,
                    key="filter_unit_price_max"
                )
            else:
                col1, col2, col3 = st.columns(3)
                with col1:
                    filters["product_category"] = st.multiselect(
                        "Product Category",
                        options=self._get_distinct_values("fact_order_items", "product_category"),
                        key="filter_product_category"
                    )
                    filters["product_type"] = st.multiselect(
                        "Product Type",
                        options=self._get_distinct_values("fact_order_items", "product_type"),
                        key="filter_product_type"
                    )
                    filters["product_brand"] = st.multiselect(
                        "Product Brand",
                        options=self._get_distinct_values("fact_order_items", "product_brand"),
                        key="filter_product_brand"
                    )
                with col2:
                    filters["product_vintage"] = st.multiselect(
                        "Product Vintage",
                        options=self._get_distinct_values("fact_order_items", "product_vintage"),
                        key="filter_product_vintage"
                    )
                    filters["product_varietal"] = st.multiselect(
                        "Product Varietal",
                        options=self._get_distinct_values("fact_order_items", "product_varietal"),
                        key="filter_product_varietal"
                    )
                    filters["product_vendor"] = st.multiselect(
                        "Product Vendor",
                        options=self._get_distinct_values("fact_order_items", "product_vendor"),
                        key="filter_product_vendor"
                    )
                with col3:
                    filters["alcohol_level"] = st.multiselect(
                        "Alcohol Level",
                        options=self._get_distinct_values("fact_order_items", "alcohol_level"),
                        key="filter_alcohol_level"
                    )
                    price_col1, price_col2 = st.columns(2)
                    with price_col1:
                        filters["unit_price_min"] = st.number_input(
                            "Unit Price Min ($)",
                            min_value=0.0,
                            value=0.0,
                            step=1.0,
                            key="filter_unit_price_min"
                        )
                    with price_col2:
                        filters["unit_price_max"] = st.number_input(
                            "Unit Price Max ($)",
                            min_value=0.0,
                            value=10000.0,
                            step=1.0,
                            key="filter_unit_price_max"
                        )
            
            # Product checkboxes
            if in_sidebar:
                filters["product_sparkling_wine"] = st.checkbox(
                    "Product Sparkling Wine",
                    value=False,
                    key="filter_product_sparkling_wine"
                )
                filters["product_artificially_carbonated"] = st.checkbox(
                    "Product Artificially Carbonated",
                    value=False,
                    key="filter_product_artificially_carbonated"
                )
            else:
                col1, col2 = st.columns(2)
                with col1:
                    filters["product_sparkling_wine"] = st.checkbox(
                        "Product Sparkling Wine",
                        value=False,
                        key="filter_product_sparkling_wine"
                    )
                with col2:
                    filters["product_artificially_carbonated"] = st.checkbox(
                        "Product Artificially Carbonated",
                        value=False,
                        key="filter_product_artificially_carbonated"
                    )
            
            st.divider()
            
            # Order options
            st.subheader("Order Options")
            if in_sidebar:
                filters["exclude_non_value_orders"] = st.checkbox(
                    "Exclude non-value orders/products",
                    value=False,
                    key="filter_exclude_non_value"
                )
                filters["refund_orders_only"] = st.checkbox(
                    "Refund orders only",
                    value=False,
                    key="filter_refund_orders_only"
                )
                filters["exclude_details"] = st.checkbox(
                    "Exclude details",
                    value=False,
                    key="filter_exclude_details"
                )
                filters["edited_orders_only"] = st.checkbox(
                    "Edited orders only",
                    value=False,
                    key="filter_edited_orders_only"
                )
            else:
                col1, col2 = st.columns(2)
                with col1:
                    filters["exclude_non_value_orders"] = st.checkbox(
                        "Exclude non-value orders/products",
                        value=False,
                        key="filter_exclude_non_value"
                    )
                    filters["refund_orders_only"] = st.checkbox(
                        "Refund orders only",
                        value=False,
                        key="filter_refund_orders_only"
                    )
                with col2:
                    filters["exclude_details"] = st.checkbox(
                        "Exclude details",
                        value=False,
                        key="filter_exclude_details"
                    )
                    filters["edited_orders_only"] = st.checkbox(
                        "Edited orders only",
                        value=False,
                        key="filter_edited_orders_only"
                    )
            
            st.divider()
            
            # Additional filters
            st.subheader("Additional Filters")
            if in_sidebar:
                filters["coupon_codes"] = st.multiselect(
                    "Coupon Codes",
                    options=self._get_distinct_values("fact_orders", "couponCode"),
                    key="filter_coupon_codes"
                )
                filters["app_version"] = st.multiselect(
                    "App Version",
                    options=self._get_distinct_values("fact_orders", "appVersion"),
                    key="filter_app_version"
                )
                filters["device_name"] = st.multiselect(
                    "Device Name",
                    options=self._get_distinct_values("fact_orders", "deviceName"),
                    key="filter_device_name"
                )
            else:
                col1, col2 = st.columns(2)
                with col1:
                    filters["coupon_codes"] = st.multiselect(
                        "Coupon Codes",
                        options=self._get_distinct_values("fact_orders", "couponCode"),
                        key="filter_coupon_codes"
                    )
                    filters["app_version"] = st.multiselect(
                        "App Version",
                        options=self._get_distinct_values("fact_orders", "appVersion"),
                        key="filter_app_version"
                    )
                with col2:
                    filters["device_name"] = st.multiselect(
                        "Device Name",
                        options=self._get_distinct_values("fact_orders", "deviceName"),
                        key="filter_device_name"
                    )
            
            # Products multiselect (from catalog)
            filters["products"] = st.multiselect(
                "Products (SKU)",
                options=self._get_distinct_values("fact_order_items", "product_sku"),
                key="filter_products"
            )
            
            st.divider()
            
            # Group By selectors
            st.subheader("Group By")
            group_by_options = [
                "(None)",
                "Order Source",
                "Original Order Source",
                "Order Status",
                "Sales Rep",
                "Cashier",
                "Customer Class Type",
                "Customer Class",
                "Location",
                "Bill Country",
                "Bill State",
                "Ship Country",
                "Ship State",
                "Ship County",
                "Product Category",
                "Product Type",
                "Product Brand",
                "Product Vintage",
                "Product Varietal",
                "Product Vendor",
                "Delivery Method",
                "Date",
                "Month",
                "Year",
            ]
            
            if in_sidebar:
                filters["group_by_1"] = st.selectbox("1st Group By", options=group_by_options, key="filter_group_by_1")
                filters["group_by_2"] = st.selectbox("2nd Group By", options=group_by_options, key="filter_group_by_2")
                filters["group_by_3"] = st.selectbox("3rd Group By", options=group_by_options, key="filter_group_by_3")
                filters["group_by_4"] = st.selectbox("4th Group By", options=group_by_options, key="filter_group_by_4")
            else:
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    filters["group_by_1"] = st.selectbox("1st Group By", options=group_by_options, key="filter_group_by_1")
                with col2:
                    filters["group_by_2"] = st.selectbox("2nd Group By", options=group_by_options, key="filter_group_by_2")
                with col3:
                    filters["group_by_3"] = st.selectbox("3rd Group By", options=group_by_options, key="filter_group_by_3")
                with col4:
                    filters["group_by_4"] = st.selectbox("4th Group By", options=group_by_options, key="filter_group_by_4")
        
        return filters
    
    def _get_distinct_values(self, table: str, column: str) -> List[str]:
        """Get distinct values for a column from a table."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(
                    text(f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL AND {column} != '' ORDER BY {column}")
                ).scalars().all()
                return [str(v) for v in result if v]
        except (OperationalError, Exception):
            return []
