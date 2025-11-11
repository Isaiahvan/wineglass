"""Widget configuration UI for creating and editing generic widgets."""

import streamlit as st
from typing import Dict, Any, Optional
from datetime import date, timedelta
from .widget_registry import WidgetConfig, WidgetType


class WidgetConfigurator:
    """UI for configuring generic widgets."""
    
    # Define available metric types for each widget category
    SALES_METRICS = {
        "total": {"name": "Total Sales", "display_formats": ["kpi", "table"]},
        "by_day": {"name": "Sales by Day", "display_formats": ["bar", "line", "table"]},
        "by_channel": {"name": "Sales by Channel", "display_formats": ["bar", "pie", "table"]},
        "by_customer_type": {"name": "Sales by Customer Type", "display_formats": ["bar", "pie", "table"]},
        "by_associate": {"name": "Sales by Associate", "display_formats": ["bar", "table"]},
        "by_product": {"name": "Sales by Product", "display_formats": ["bar", "table"]},
        "by_month": {"name": "Sales by Month", "display_formats": ["bar", "line", "table"]},
        "aov": {"name": "Average Order Value", "display_formats": ["kpi", "table"]},
    }
    
    CUSTOMER_METRICS = {
        "total": {"name": "Total Customers", "display_formats": ["kpi", "table"]},
        "by_type": {"name": "Customers by Type", "display_formats": ["bar", "pie", "table"]},
        "new_vs_returning": {"name": "New vs Returning", "display_formats": ["bar", "pie", "table"]},
        "top_customers": {"name": "Top Customers", "display_formats": ["table"]},
        "at_risk": {"name": "At Risk Customers", "display_formats": ["table"]},
    }
    
    PRODUCT_METRICS = {
        "top_products": {"name": "Top Products", "display_formats": ["bar", "table"]},
        "by_category": {"name": "Products by Category", "display_formats": ["bar", "pie", "table"]},
        "by_type": {"name": "Products by Type", "display_formats": ["bar", "pie", "table"]},
        "inventory": {"name": "Inventory Report", "display_formats": ["table"]},
        "sales_by_hour": {"name": "Sales by Hour", "display_formats": ["bar", "line", "table"]},
    }
    
    def __init__(self):
        """Initialize the widget configurator."""
        pass
    
    def render_configuration_ui(self, widget_id_prefix: str = "new", compact: bool = False) -> Optional[WidgetConfig]:
        """Render UI for configuring a new widget.
        
        Args:
            widget_id_prefix: Prefix for widget ID keys
            compact: If True, use compact layout (fewer subheaders, more columns)
        
        Returns:
            WidgetConfig if configuration is complete, None otherwise
        """
        if not compact:
            st.subheader("Configure Widget")
        
        # Use compact columns layout
        if compact:
            col1, col2, col3 = st.columns(3)
        else:
            col1, col2, col3 = st.columns(3)
        
        # Step 1: Select widget category
        with col1:
            widget_category = st.selectbox(
                "Widget Type",
                options=["sales", "customers", "products"],
                format_func=lambda x: x.capitalize(),
                key=f"{widget_id_prefix}_category"
            )
        
        # Step 2: Select metric based on category
        if widget_category == "sales":
            metrics = self.SALES_METRICS
        elif widget_category == "customers":
            metrics = self.CUSTOMER_METRICS
        else:  # products
            metrics = self.PRODUCT_METRICS
        
        metric_options = {v["name"]: k for k, v in metrics.items()}
        with col2:
            selected_metric_name = st.selectbox(
                "Metric",
                options=list(metric_options.keys()),
                key=f"{widget_id_prefix}_metric"
            )
        metric_type = metric_options[selected_metric_name]
        metric_info = metrics[metric_type]
        
        # Step 3: Select display format
        # Add new widget types to available formats
        available_formats = metric_info["display_formats"].copy()
        
        # Add advanced widget types if applicable
        if metric_type in ["by_associate", "top_products", "top_customers"]:
            if "leaderboard" not in available_formats:
                available_formats.append("leaderboard")
        
        if metric_type in ["new_vs_returning", "at_risk"]:
            if "cohort" not in available_formats:
                available_formats.append("cohort")
            if "churn" not in available_formats:
                available_formats.append("churn")
        
        # Always allow sparkline for time-series data
        if metric_type in ["by_day", "by_month", "by_hour"]:
            if "sparkline" not in available_formats:
                available_formats.append("sparkline")
        
        with col3:
            display_format = st.selectbox(
                "Display Format",
                options=available_formats,
                format_func=lambda x: {
                    "kpi": "KPI",
                    "bar": "Bar Chart",
                    "line": "Line Chart",
                    "pie": "Pie Chart",
                    "table": "Table",
                    "leaderboard": "🏆 Leaderboard",
                    "cohort": "📊 Cohort Analysis",
                    "churn": "📉 Churn Panel",
                    "sparkline": "📈 Sparkline",
                }.get(x, x.capitalize()),
                key=f"{widget_id_prefix}_display"
            )
        
        # Step 4: Widget name and filters in compact layout
        if compact:
            col_name, col_date = st.columns([1, 2])
        else:
            col_name, col_date = st.columns([1, 2])
        
        with col_name:
            widget_name = st.text_input(
                "Widget Name",
                value=f"{selected_metric_name}",
                key=f"{widget_id_prefix}_name"
            )
        
        with col_date:
            # Date range filter
            date_range_type = st.selectbox(
                "Time Period",
                options=["custom", "ytd", "mtd", "last_30_days", "last_90_days", "all_time"],
                format_func=lambda x: {
                    "custom": "Custom",
                    "ytd": "Year to Date",
                    "mtd": "Month to Date",
                    "last_30_days": "Last 30 Days",
                    "last_90_days": "Last 90 Days",
                    "all_time": "All Time"
                }[x],
                key=f"{widget_id_prefix}_date_range_type"
            )
        
        filters = {}
        
        if date_range_type == "custom":
            col_start, col_end = st.columns(2)
            with col_start:
                filters["start_date"] = st.date_input(
                    "Start Date",
                    value=date.today().replace(month=1, day=1),
                    key=f"{widget_id_prefix}_start_date"
                )
            with col_end:
                filters["end_date"] = st.date_input(
                    "End Date",
                    value=date.today(),
                    key=f"{widget_id_prefix}_end_date"
                )
        elif date_range_type == "ytd":
            filters["start_date"] = date.today().replace(month=1, day=1)
            filters["end_date"] = date.today()
        elif date_range_type == "mtd":
            filters["start_date"] = date.today().replace(day=1)
            filters["end_date"] = date.today()
        elif date_range_type == "last_30_days":
            filters["start_date"] = date.today() - timedelta(days=30)
            filters["end_date"] = date.today()
        elif date_range_type == "last_90_days":
            filters["start_date"] = date.today() - timedelta(days=90)
            filters["end_date"] = date.today()
        else:  # all_time
            filters["start_date"] = None
            filters["end_date"] = None
        
        # Category-specific filters
        if widget_category == "sales":
            # Order source filter
            order_sources = self._get_order_sources()
            if order_sources:
                filters["order_source"] = st.multiselect(
                    "Order Source (optional)",
                    options=order_sources,
                    key=f"{widget_id_prefix}_order_source"
                )
        
        # Step 6: Create widget config
        if st.button("➕ Create Widget", key=f"{widget_id_prefix}_create", use_container_width=True):
            # Generate unique widget ID using timestamp to ensure uniqueness
            import time
            timestamp = int(time.time() * 1000)  # milliseconds for uniqueness
            widget_id = f"{widget_category}_{metric_type}_{display_format}_{timestamp}"
            
            # Map display format to widget type
            display_to_widget_type = {
                "kpi": WidgetType.KPI,
                "bar": WidgetType.CHART,
                "line": WidgetType.CHART,
                "pie": WidgetType.CHART,
                "table": WidgetType.TABLE,
            }
            
            # Create data source identifier
            data_source = f"{widget_category}_{metric_type}"
            
            # Create widget config
            widget = WidgetConfig(
                widget_id=widget_id,
                name=widget_name or selected_metric_name,
                widget_type=display_to_widget_type.get(display_format, WidgetType.CHART),
                data_source=data_source,
                config={
                    "metric_type": metric_type,
                    "display_format": display_format,
                    "chart_type": display_format if display_format in ["bar", "line", "pie"] else "bar",
                    "format": "currency" if metric_type in ["total", "aov"] else "number",  # Auto-set format for sales metrics
                },
                width=6 if display_format == "table" else 4,
                widget_category=widget_category,
                metric_type=metric_type,
                display_format=display_format,
                filters=filters,
            )
            
            return widget
        
        return None
    
    def render_widget_filters(self, widget: WidgetConfig, show_expander: bool = False) -> Dict[str, Any]:
        """Render filter UI for an existing widget and return updated filters.
        
        Args:
            widget: Widget configuration
            show_expander: If True, wrap in expander (for standalone use), otherwise render directly
        """
        # If show_expander is True, wrap in expander (for backward compatibility)
        # Otherwise render directly (for use in widget renderer)
        if show_expander:
            with st.expander(f"🔍 Filters: {widget.name}", expanded=False):
                return self._render_filter_content(widget)
        else:
            return self._render_filter_content(widget)
    
    def _render_filter_content(self, widget: WidgetConfig) -> Dict[str, Any]:
        """Render filter content without expander wrapper."""
        # Get current filter values
        current_start = widget.filters.get("start_date")
        current_end = widget.filters.get("end_date")
        
        # Convert string dates to date objects if needed
        if isinstance(current_start, str):
            try:
                current_start = date.fromisoformat(current_start)
            except:
                current_start = None
        if isinstance(current_end, str):
            try:
                current_end = date.fromisoformat(current_end)
            except:
                current_end = None
        
        # Date range
        if current_start and current_end:
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input(
                    "Start Date",
                    value=current_start if isinstance(current_start, date) else date.today().replace(month=1, day=1),
                    key=f"{widget.widget_id}_start_date"
                )
            with col2:
                end_date = st.date_input(
                    "End Date",
                    value=current_end if isinstance(current_end, date) else date.today(),
                    key=f"{widget.widget_id}_end_date"
                )
        else:
            # Show date range type selector
            date_range_type = st.selectbox(
                "Time Period",
                options=["custom", "ytd", "mtd", "last_30_days", "last_90_days", "all_time"],
                format_func=lambda x: {
                    "custom": "Custom Date Range",
                    "ytd": "Year to Date",
                    "mtd": "Month to Date",
                    "last_30_days": "Last 30 Days",
                    "last_90_days": "Last 90 Days",
                    "all_time": "All Time"
                }[x],
                key=f"{widget.widget_id}_date_range_type"
            )
            
            if date_range_type == "custom":
                col1, col2 = st.columns(2)
                with col1:
                    start_date = st.date_input(
                        "Start Date",
                        value=date.today().replace(month=1, day=1),
                        key=f"{widget.widget_id}_start_date"
                    )
                with col2:
                    end_date = st.date_input(
                        "End Date",
                        value=date.today(),
                        key=f"{widget.widget_id}_end_date"
                    )
            elif date_range_type == "ytd":
                start_date = date.today().replace(month=1, day=1)
                end_date = date.today()
            elif date_range_type == "mtd":
                start_date = date.today().replace(day=1)
                end_date = date.today()
            elif date_range_type == "last_30_days":
                start_date = date.today() - timedelta(days=30)
                end_date = date.today()
            elif date_range_type == "last_90_days":
                start_date = date.today() - timedelta(days=90)
                end_date = date.today()
            else:  # all_time
                start_date = None
                end_date = None
        
        filters = {
            "start_date": start_date,
            "end_date": end_date,
        }
        
        # Category-specific filters
        if widget.widget_category == "sales":
            order_sources = self._get_order_sources()
            if order_sources:
                filters["order_source"] = st.multiselect(
                    "Order Source",
                    options=order_sources,
                    default=widget.filters.get("order_source", []),
                    key=f"{widget.widget_id}_order_source"
                )
        
        return filters
    
    def _get_order_sources(self) -> list:
        """Get list of order sources from database."""
        try:
            from sqlalchemy import create_engine, text
            import os
            db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
            engine = create_engine(db_url, future=True)
            with engine.begin() as conn:
                result = conn.execute(
                    text("SELECT DISTINCT orderSource FROM fact_orders WHERE orderSource IS NOT NULL ORDER BY orderSource")
                ).scalars().all()
                return [str(r) for r in result if str(r).strip()]
        except Exception:
            return []

