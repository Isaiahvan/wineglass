"""Enhanced widget library with additional widget types."""

from typing import Dict, List, Any, Optional
import streamlit as st
import pandas as pd
import altair as alt
from app.components.dashboard.widget_registry import WidgetConfig, WidgetType
from app.utils.dataframe import ensure_pandas_df


class LeaderboardWidget:
    """Leaderboard widget for ranking data."""
    
    @staticmethod
    def render(widget: WidgetConfig, data: Any):
        """Render a leaderboard widget."""
        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No data available for {widget.name}")
            return
        
        # Convert to DataFrame
        if isinstance(data, list):
            df = pd.DataFrame(data)
        elif isinstance(data, dict):
            df = pd.DataFrame([data])
        else:
            df = data
        
        if df.empty:
            st.info(f"No data available for {widget.name}")
            return
        
        # Get configuration
        config = widget.config
        value_field = config.get("value_field", "value")
        label_field = config.get("label_field", "label")
        limit = config.get("limit", 10)
        sort_desc = config.get("sort_desc", True)
        
        # Find actual columns
        value_col = value_field if value_field in df.columns else df.columns[1] if len(df.columns) > 1 else df.columns[0]
        label_col = label_field if label_field in df.columns else df.columns[0]
        
        # Sort and limit
        df = df.sort_values(by=value_col, ascending=not sort_desc).head(limit)
        
        # Display as numbered list
        st.subheader(widget.name)
        for idx, row in df.iterrows():
            rank = df.index.get_loc(idx) + 1
            label = str(row[label_col])
            value = row[value_col]
            
            # Format value
            format_type = config.get("format", "number")
            if format_type == "currency":
                value_str = f"${value:,.2f}"
            elif format_type == "percentage":
                value_str = f"{value:.1f}%"
            else:
                value_str = f"{value:,}"
            
            # Display with rank
            col1, col2 = st.columns([1, 3])
            with col1:
                st.markdown(f"**#{rank}**")
            with col2:
                st.markdown(f"**{label}**: {value_str}")


class CohortWidget:
    """Cohort analysis widget."""
    
    @staticmethod
    def render(widget: WidgetConfig, data: Any):
        """Render a cohort widget."""
        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No data available for {widget.name}")
            return
        
        # Convert to DataFrame
        if isinstance(data, list):
            df = pd.DataFrame(data)
        else:
            df = data
        
        if df.empty:
            st.info(f"No data available for {widget.name}")
            return
        
        config = widget.config
        cohort_field = config.get("cohort_field", "cohort")
        period_field = config.get("period_field", "period")
        value_field = config.get("value_field", "value")
        
        # Create pivot table
        if cohort_field in df.columns and period_field in df.columns and value_field in df.columns:
            pivot = df.pivot_table(
                index=cohort_field,
                columns=period_field,
                values=value_field,
                aggfunc='sum',
                fill_value=0
            )
            
            st.subheader(widget.name)
            st.dataframe(pivot, use_container_width=True)
        else:
            st.warning(f"Missing required fields for cohort analysis. Found: {list(df.columns)}")


class ChurnPanelWidget:
    """Churn analysis panel widget."""
    
    @staticmethod
    def render(widget: WidgetConfig, data: Any):
        """Render a churn panel widget."""
        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No data available for {widget.name}")
            return
        
        # Convert to DataFrame
        if isinstance(data, list):
            df = pd.DataFrame(data)
        else:
            df = data
        
        if df.empty:
            st.info(f"No data available for {widget.name}")
            return
        
        config = widget.config
        
        # Calculate churn metrics
        if "active" in df.columns and "churned" in df.columns:
            total_active = df["active"].sum() if "active" in df.columns else 0
            total_churned = df["churned"].sum() if "churned" in df.columns else 0
            total_customers = total_active + total_churned
            
            churn_rate = (total_churned / total_customers * 100) if total_customers > 0 else 0
            
            # Display metrics
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Customers", f"{total_customers:,}")
            with col2:
                st.metric("Active", f"{total_active:,}")
            with col3:
                st.metric("Churned", f"{total_churned:,}")
            with col4:
                st.metric("Churn Rate", f"{churn_rate:.1f}%")
            
            # Display detailed table
            st.subheader("Churn Details")
            st.dataframe(df, use_container_width=True)
        else:
            st.warning(f"Missing required fields for churn analysis. Found: {list(df.columns)}")


class SparklineWidget:
    """Sparkline mini-chart widget."""
    
    @staticmethod
    def render(widget: WidgetConfig, data: Any):
        """Render a sparkline widget."""
        if not data or (isinstance(data, list) and len(data) == 0):
            st.info(f"No data available for {widget.name}")
            return
        
        # Convert to DataFrame
        if isinstance(data, list):
            df = pd.DataFrame(data)
        else:
            df = data
        
        if df.empty:
            st.info(f"No data available for {widget.name}")
            return
        
        config = widget.config
        x_field = config.get("x", df.columns[0])
        y_field = config.get("y", df.columns[1] if len(df.columns) > 1 else df.columns[0])
        
        if x_field not in df.columns or y_field not in df.columns:
            st.warning(f"Missing fields for sparkline. Found: {list(df.columns)}")
            return
        
        # Create mini chart
        chart = alt.Chart(ensure_pandas_df(df)).mark_line(
            point=True,
            strokeWidth=2
        ).encode(
            x=alt.X(f"{x_field}:T" if df[x_field].dtype == 'object' else f"{x_field}:Q", title=""),
            y=alt.Y(f"{y_field}:Q", title=""),
        ).properties(
            width=300,
            height=100
        )
        
        st.altair_chart(chart, use_container_width=True)


# Widget type registry
WIDGET_RENDERERS = {
    "leaderboard": LeaderboardWidget.render,
    "cohort": CohortWidget.render,
    "churn": ChurnPanelWidget.render,
    "sparkline": SparklineWidget.render,
}


def get_widget_renderer(display_format: str):
    """Get renderer for widget display format."""
    return WIDGET_RENDERERS.get(display_format)








