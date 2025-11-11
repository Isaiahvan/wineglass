"""Widget renderer for dashboard widgets."""

import streamlit as st
import pandas as pd
import altair as alt
from typing import Dict, Any, Optional
from .widget_registry import WidgetConfig, WidgetType
from app.utils.dataframe import ensure_pandas_df


class WidgetRenderer:
    """Renders dashboard widgets based on configuration."""
    
    def __init__(self):
        self._data_cache: Dict[str, Any] = {}
    
    def clear_cache(self):
        """Clear the widget renderer's session-level data cache."""
        self._data_cache.clear()
    
    def render(self, widget: WidgetConfig, global_filters: Dict[str, Any] = None, data_fetcher: callable = None):
        """Render a widget based on its configuration.
        
        Args:
            widget: Widget configuration
            global_filters: Deprecated - kept for backward compatibility
            data_fetcher: Function to fetch data for the widget
        """
        if not widget.visible:
            return
        
        # Initialize selected widget in session state
        if "selected_widget_id" not in st.session_state:
            st.session_state.selected_widget_id = None
        
        # Check if this widget is selected
        is_selected = st.session_state.selected_widget_id == widget.widget_id
        
        # Wrap widget in a clickable container with drag handle
        # Add wrapper div with data attribute for grid styling - wrap entire widget
        widget_container = st.container()
        with widget_container:
            # Add wrapper div start (will be closed at end of render)
            st.markdown(f'<div data-widget-container="{widget.widget_id}" class="widget-container-wrapper">', unsafe_allow_html=True)
            # Add CSS for drag handle styling
            st.markdown(f"""
            <style>
            .widget-drag-handle-{widget.widget_id} {{
                cursor: move !important;
                color: #888 !important;
                font-size: 16px !important;
                user-select: none !important;
                display: inline-block !important;
                margin-right: 4px !important;
                vertical-align: middle !important;
            }}
            .widget-drag-handle-{widget.widget_id}:hover {{
                color: #ff4b4b !important;
            }}
            </style>
            """, unsafe_allow_html=True)
            
            # Create a row with drag handle, title, and settings button
            col_drag, col_title, col_button = st.columns([0.03, 0.94, 0.03])
            
            with col_drag:
                # Drag handle icon - indicates widget can be moved
                st.markdown('<div class="widget-drag-handle-' + widget.widget_id + '">☰</div>', unsafe_allow_html=True)
            
            with col_title:
                # Show widget name/title inline with button
                if is_selected:
                    st.markdown(f"**{widget.name}**")
                else:
                    st.markdown(f"*{widget.name}*")
            
            with col_button:
                # Very small icon button - positioned right next to title
                button_icon = "✓" if is_selected else "⚙️"
                button_type = "primary" if is_selected else "secondary"
                if st.button(button_icon, key=f"filter_edit_{widget.widget_id}", help=f"Filters & Edit: {widget.name}", type=button_type):
                    # Toggle widget selection when clicked
                    if is_selected:
                        st.session_state.selected_widget_id = None
                    else:
                        st.session_state.selected_widget_id = widget.widget_id
                    st.rerun()
            
            # Show filter/edit panel if widget is selected
            if is_selected:
                with st.expander("🔍 Filters & Settings", expanded=True):
                    # Render filters
                    if widget.widget_category:
                        from .widget_configurator import WidgetConfigurator
                        configurator = WidgetConfigurator()
                        updated_filters = configurator.render_widget_filters(widget)
                        if updated_filters != widget.filters:
                            widget.filters = updated_filters
                            # Update widget in session state
                            current_layout = st.session_state.get("dashboard_layout", [])
                            for i, w in enumerate(current_layout):
                                if w.get("widget_id") == widget.widget_id:
                                    current_layout[i] = widget.to_dict()
                                    st.session_state.dashboard_layout = current_layout
                                    break
                    
                    st.divider()
                    st.markdown("**Widget Settings**")
                    
                    # Get layout manager from session state
                    from .layout_manager import LayoutManager
                    layout_manager = LayoutManager()
                    
                    # Get current layout for widget settings
                    current_layout = st.session_state.get("dashboard_layout", [])
                    widget_idx = next((i for i, w in enumerate(current_layout) if w.get("widget_id") == widget.widget_id), 0)
                    
                    # Compact widget settings
                    from app.pages.Dashboard import _render_widget_settings
                    _render_widget_settings(
                        widget.to_dict(),
                        widget.widget_id,
                        current_layout,
                        layout_manager,
                        widget_idx,
                        compact=True
                    )
            
            # Add CSS for selected widget styling
            if is_selected:
                st.markdown(
                    f"""
                    <style>
                    div[data-testid*="{widget.widget_id}"] {{
                        border: 2px solid #ff4b4b !important;
                        box-shadow: 0 0 10px rgba(255, 75, 75, 0.3) !important;
                        padding: 0.5rem;
                        border-radius: 0.5rem;
                    }}
                    </style>
                    """,
                    unsafe_allow_html=True
                )
            
            # Check permissions
            try:
                from app.core.widget_permissions import get_permissions_manager, UserRole
                permissions_manager = get_permissions_manager()
                # Get user role from session state (default to VIEWER if not set)
                user_role = st.session_state.get("user_role", UserRole.VIEWER)
                if isinstance(user_role, str):
                    user_role = UserRole(user_role)
                
                if not permissions_manager.can_access_widget(widget.widget_id, user_role):
                    st.warning(f"🔒 You don't have permission to view '{widget.name}'")
                    return
            except Exception:
                # If permissions system not available, allow by default
                pass
            
            try:
                # Use widget-specific filters if available, otherwise fall back to global filters
                widget_filters = widget.filters if widget.filters else (global_filters or {})
                
                # Get data for this widget (filters are rendered in layout_manager)
                data = self._get_data(widget, widget_filters, data_fetcher)
                
                # Check for custom widget renderers first (leaderboard, cohort, churn, sparkline)
                display_format = widget.display_format
                if display_format:
                    try:
                        from app.components.widgets import get_widget_renderer
                        custom_renderer = get_widget_renderer(display_format)
                        if custom_renderer:
                            custom_renderer(widget, data)
                            return  # Custom renderer handles rendering
                    except ImportError:
                        pass  # Custom widgets not available
                
                # Render the widget content
                if widget.widget_type == WidgetType.KPI:
                    self._render_kpi(widget, data)
                elif widget.widget_type == WidgetType.CHART:
                    self._render_chart(widget, data)
                elif widget.widget_type == WidgetType.TABLE:
                    self._render_table(widget, data)
                elif widget.widget_type == WidgetType.METRIC:
                    self._render_metric(widget, data)
            except Exception as e:
                # Check if it's a SessionInfo error - if so, silently skip rendering
                error_msg = str(e)
                if "SessionInfo" in error_msg or "session" in error_msg.lower():
                    # Don't show error for SessionInfo issues - they're temporary
                    return
                st.error(f"Error rendering widget '{widget.name}': {error_msg}")
    
    def _get_data(self, widget: WidgetConfig, filters: Dict[str, Any], data_fetcher: callable) -> Any:
        """Get data for a widget using optimized fetcher with fallback."""
        # Try optimized QueryEngine-based fetcher first
        try:
            from .widget_data_fetcher import get_widget_data_fetcher
            optimized_fetcher = get_widget_data_fetcher()
            
            data = optimized_fetcher.fetch_widget_data(
                widget.widget_id,
                widget.data_source,
                filters,
                widget.config,
                use_cache=True
            )
            
            # If optimized fetcher returned data, use it
            if data is not None:
                return data
        except Exception as e:
            # If optimized fetcher fails, fall back to legacy
            print(f"Optimized fetcher failed for {widget.widget_id}: {e}, using legacy")
        
        # Fallback to legacy data fetcher
        if not data_fetcher:
            return []
        
        cache_key = f"{widget.widget_id}_{hash(str(filters))}"
        
        # Check session-level cache
        if cache_key in self._data_cache:
            return self._data_cache[cache_key]
        
        # Call legacy data fetcher with widget data source and filters
        data = data_fetcher(widget.data_source, filters, widget.config)
        
        # Cache the result (session-level cache, not persistent)
        self._data_cache[cache_key] = data
        return data
    
    def _render_kpi(self, widget: WidgetConfig, data: Any):
        """Render a KPI metric widget."""
        if isinstance(data, dict):
            # Check if it has change information
            if "value" in data and "change" in data:
                metric_value = data.get("value", 0)
                change = data.get("change", 0)
                previous = data.get("previous", 0)
                
                format_type = widget.config.get("format", "number")
                
                if format_type == "currency":
                    display_value = f"${metric_value:,.2f}"
                    change_value = f"${change:,.2f}"
                    if previous > 0:
                        pct = (change / previous * 100) if previous > 0 else 0
                        change_value += f" ({pct:.0f}%)"
                elif format_type == "percentage":
                    display_value = f"{metric_value:.1f}%"
                    change_value = f"{change:.1f}%"
                else:
                    display_value = f"{metric_value:,}"
                    change_value = f"{change:,}"
                
                st.metric(widget.name, display_value, change_value)
            else:
                # Try to get metric value from various possible keys
                metric_key = widget.config.get("metric", "value")
                metric_type = widget.config.get("metric_type")
                
                # Determine expected key based on metric type
                if metric_type == "total":
                    possible_keys = ["total_sales", "total_revenue", "sales", "revenue", metric_key, "value"]
                elif metric_type == "aov":
                    possible_keys = ["aov", "avg_order_value", "average_order_value", metric_key, "value"]
                else:
                    possible_keys = [metric_key, "total_sales", "total_revenue", "sales", "revenue", "total_customers", "customers", "value"]
                
                metric_value = 0
                for key in possible_keys:
                    if key in data:
                        metric_value = data[key]
                        break
                
                # Auto-detect format based on metric type
                format_type = widget.config.get("format")
                if not format_type:
                    if metric_type in ["total", "aov"] or any(k in ["sales", "revenue", "aov"] for k in possible_keys if k in data):
                        format_type = "currency"
                    else:
                        format_type = "number"
                
                if format_type == "currency":
                    display_value = f"${metric_value:,.2f}"
                elif format_type == "percentage":
                    display_value = f"{metric_value:.1f}%"
                else:
                    display_value = f"{metric_value:,}"
                
                st.metric(widget.name, display_value)
        elif isinstance(data, (int, float)):
            format_type = widget.config.get("format", "number")
            if format_type == "currency":
                display_value = f"${data:,.2f}"
            elif format_type == "percentage":
                display_value = f"{data:.1f}%"
            else:
                display_value = f"{data:,}"
            st.metric(widget.name, display_value)
    
    def _render_metric(self, widget: WidgetConfig, data: Any):
        """Render a metric widget."""
        self._render_kpi(widget, data)
    
    def _render_chart(self, widget: WidgetConfig, data: Any):
        """Render a chart widget."""
        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No data available for {widget.name}")
            return
        
        config = widget.config
        chart_type = config.get("chart_type", "bar")
        
        # Convert to DataFrame if needed
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            df = pd.DataFrame([data])
        else:
            df = data
        
        # Convert Narwhals DataFrame to native Pandas DataFrame if needed
        if hasattr(df, 'to_native'):
            df = df.to_native()
        elif hasattr(df, 'to_pandas'):
            df = df.to_pandas()
        elif not isinstance(df, pd.DataFrame):
            # If it's some other DataFrame type, convert to pandas
            df = pd.DataFrame(df)
        
        if df.empty:
            st.info(f"No data available for {widget.name}")
            return
        
        # Auto-detect x/y fields based on metric type if not explicitly set
        metric_type = config.get("metric_type")
        x_field = config.get("x")
        y_field = config.get("y")
        value_field = config.get("value")
        label_field = config.get("label")
        
        # Auto-configure x/y fields based on metric type
        if not x_field or not y_field:
            if metric_type == "by_day":
                x_field = "day" if "day" in df.columns else "date"
                y_field = "sales" if "sales" in df.columns else "total_sales"
            elif metric_type == "by_month":
                x_field = "month"
                y_field = "sales" if "sales" in df.columns else "total_sales"
            elif metric_type == "by_channel":
                x_field = "channel"
                y_field = "sales" if "sales" in df.columns else "total_sales"
            elif metric_type == "by_customer_type":
                x_field = "customer_type"
                y_field = "sales" if "sales" in df.columns else "total_sales"
            elif metric_type == "by_associate":
                x_field = "associate"
                y_field = "sales" if "sales" in df.columns else "total_sales"
            elif metric_type == "by_product":
                x_field = "product"
                y_field = "sales" if "sales" in df.columns else "total_revenue"
        
        # Handle column name variations (e.g., "sales" vs "total_sales")
        def find_column(df, possible_names):
            """Find column by trying multiple possible names."""
            if isinstance(possible_names, str):
                possible_names = [possible_names]
            for name in possible_names:
                if name in df.columns:
                    return name
            return possible_names[0] if possible_names else None
        
        if chart_type == "bar":
            if x_field and y_field:
                # Find actual column names
                x_col = find_column(df, [x_field, f"{x_field}_N", x_field.replace("_", "")])
                y_col = find_column(df, [y_field, f"total_{y_field}", y_field.replace("_", "")])
                
                if x_col not in df.columns or y_col not in df.columns:
                    st.warning(f"Missing columns for {widget.name}: x={x_col}, y={y_col}. Available: {list(df.columns)}")
                    return
                
                # Handle date fields
                if x_field in ["date", "sale_date"]:
                    # Try to parse date if it's a string
                    if df[x_col].dtype == 'object':
                        df[x_col] = pd.to_datetime(df[x_col], errors='coerce')
                    x_encoding = alt.X(f"{x_col}:T", title=x_field.replace("_", " ").title())
                else:
                    # For text/categorical fields (like employee, product_title), use N (nominal)
                    # Ensure the column exists and convert to string if needed
                    if df[x_col].dtype not in ['object', 'string']:
                        df[x_col] = df[x_col].astype(str)
                    x_encoding = alt.X(f"{x_col}:N", title=x_field.replace("_", " ").title(), sort='-y')
                
                # Ensure y column is numeric
                if y_col in df.columns:
                    df[y_col] = pd.to_numeric(df[y_col], errors='coerce').fillna(0)
                
                chart = alt.Chart(ensure_pandas_df(df)).mark_bar().encode(
                    x=x_encoding,
                    y=alt.Y(f"{y_col}:Q", title=y_field.replace("_", " ").title()),
                    tooltip=[x_col, y_col]
                ).properties(width=600, height=300)
                st.altair_chart(chart, use_container_width=True)
        
        elif chart_type == "pie":
            if value_field and label_field:
                # Find actual column names
                value_col = find_column(df, [value_field, f"total_{value_field}", "sales", "total_sales"])
                label_col = find_column(df, [label_field, label_field.replace("_", "")])
                
                # Ensure value is numeric
                if value_col in df.columns:
                    df[value_col] = pd.to_numeric(df[value_col], errors='coerce').fillna(0)
                
                # Create pie chart using Altair
                chart = alt.Chart(ensure_pandas_df(df)).mark_arc(innerRadius=50).encode(
                    theta=alt.Theta(f"{value_col}:Q", stack=True),
                    color=alt.Color(f"{label_col}:N", legend=alt.Legend(title=label_field.replace("_", " ").title())),
                    tooltip=[label_col, value_col]
                ).properties(width=400, height=400)
                st.altair_chart(chart, use_container_width=True)
        
        elif chart_type == "line":
            if x_field and y_field:
                x_col = find_column(df, [x_field, "month", "day", "date"])
                y_col = find_column(df, [y_field, f"total_{y_field}", "sales", "total_sales", "revenue"])
                
                # Ensure y is numeric
                if y_col in df.columns:
                    df[y_col] = pd.to_numeric(df[y_col], errors='coerce').fillna(0)
                
                # Handle x axis type
                if x_col == "month":
                    x_encoding = alt.X(f"{x_col}:O", title=x_field.replace("_", " ").title(),
                                     sort=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
                elif df[x_col].dtype == 'object':
                    # Try to parse as date
                    try:
                        df[x_col] = pd.to_datetime(df[x_col], errors='coerce')
                        x_encoding = alt.X(f"{x_col}:T", title=x_field.replace("_", " ").title())
                    except:
                        x_encoding = alt.X(f"{x_col}:N", title=x_field.replace("_", " ").title())
                else:
                    x_encoding = alt.X(f"{x_col}:T", title=x_field.replace("_", " ").title())
                
                chart = alt.Chart(ensure_pandas_df(df)).mark_line().encode(
                    x=x_encoding,
                    y=alt.Y(f"{y_col}:Q", title=y_field.replace("_", " ").title()),
                    tooltip=[x_col, y_col]
                ).properties(width=600, height=300)
                st.altair_chart(chart, use_container_width=True)
        
        else:
            st.warning(f"Unsupported chart type: {chart_type}")
    
    def _render_table(self, widget: WidgetConfig, data: Any):
        """Render a table widget."""
        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No data available for {widget.name}")
            return
        
        # Convert to DataFrame if needed
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            df = pd.DataFrame([data])
        else:
            df = data
        
        # Convert Narwhals DataFrame to native Pandas DataFrame if needed
        if hasattr(df, 'to_native'):
            df = df.to_native()
        elif hasattr(df, 'to_pandas'):
            df = df.to_pandas()
        elif not isinstance(df, pd.DataFrame):
            # If it's some other DataFrame type, convert to pandas
            df = pd.DataFrame(df)
        
        if df.empty:
            st.info(f"No data available for {widget.name}")
            return
        
        # Filter columns if specified
        config = widget.config
        if "columns" in config:
            available_cols = [c for c in config["columns"] if c in df.columns]
            if available_cols:
                df = df[available_cols]
        
        st.dataframe(df, use_container_width=True, hide_index=True)

