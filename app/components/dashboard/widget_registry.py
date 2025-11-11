"""Widget registry for dashboard widgets."""

from typing import Dict, List, Any, Optional
from enum import Enum


class WidgetType(Enum):
    """Widget type enumeration."""
    METRIC = "metric"
    CHART = "chart"
    TABLE = "table"
    KPI = "kpi"


class WidgetConfig:
    """Configuration for a dashboard widget."""
    
    def __init__(
        self,
        widget_id: str,
        name: str,
        widget_type: WidgetType,
        data_source: str,
        config: Dict[str, Any],
        width: int = 1,
        height: int = 1,
        visible: bool = True,
        position: Optional[Dict[str, int]] = None,
        widget_category: Optional[str] = None,  # "sales", "customers", "products"
        metric_type: Optional[str] = None,  # "total", "by_day", "by_channel", etc.
        display_format: Optional[str] = None,  # "kpi", "bar", "line", "table"
        filters: Optional[Dict[str, Any]] = None,  # Widget-specific filters
        flex_grow: Optional[int] = None,  # Flexbox grow factor
        flex_shrink: Optional[int] = None,  # Flexbox shrink factor
        min_width: Optional[int] = None,  # Minimum width in columns (1-12)
    ):
        self.widget_id = widget_id
        self.name = name
        self.widget_type = widget_type
        self.data_source = data_source
        self.config = config
        self.width = width  # Column width (1-12)
        self.height = height  # Row height multiplier
        self.visible = visible
        self.position = position or {"row": 0, "col": 0}
        self.widget_category = widget_category  # sales, customers, products
        self.metric_type = metric_type  # total, by_day, by_channel, etc.
        self.display_format = display_format  # kpi, bar, line, table
        self.filters = filters or {}  # Widget-specific filters
        
        # Flexbox properties with defaults based on widget type
        if flex_grow is None:
            # KPIs and metrics: smaller flex grow, charts and tables: larger
            if widget_type in [WidgetType.KPI, WidgetType.METRIC]:
                self.flex_grow = 1
            elif widget_type == WidgetType.CHART:
                self.flex_grow = 2
            else:  # TABLE
                self.flex_grow = 3
        else:
            self.flex_grow = flex_grow
        
        self.flex_shrink = flex_shrink if flex_shrink is not None else 1
        
        if min_width is None:
            # Set sensible defaults based on widget type
            if widget_type in [WidgetType.KPI, WidgetType.METRIC]:
                self.min_width = 2  # KPIs should be at least 2 columns wide
            elif widget_type == WidgetType.CHART:
                self.min_width = 4  # Charts need more space
            else:  # TABLE
                self.min_width = 6  # Tables need even more space
        else:
            self.min_width = min_width
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert widget config to dictionary."""
        return {
            "widget_id": self.widget_id,
            "name": self.name,
            "widget_type": self.widget_type.value,
            "data_source": self.data_source,
            "config": self.config,
            "width": self.width,
            "height": self.height,
            "visible": self.visible,
            "position": self.position,
            "widget_category": self.widget_category,
            "metric_type": self.metric_type,
            "display_format": self.display_format,
            "filters": self.filters,
            "flex_grow": self.flex_grow,
            "flex_shrink": self.flex_shrink,
            "min_width": self.min_width,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WidgetConfig":
        """Create widget config from dictionary."""
        widget_type = WidgetType(data["widget_type"])
        return cls(
            widget_id=data["widget_id"],
            name=data["name"],
            widget_type=widget_type,
            data_source=data["data_source"],
            config=data["config"],
            width=data.get("width", 1),
            height=data.get("height", 1),
            visible=data.get("visible", True),
            position=data.get("position", {"row": 0, "col": 0}),
            widget_category=data.get("widget_category"),
            metric_type=data.get("metric_type"),
            display_format=data.get("display_format"),
            filters=data.get("filters", {}),
            flex_grow=data.get("flex_grow"),
            flex_shrink=data.get("flex_shrink"),
            min_width=data.get("min_width"),
        )


class WidgetRegistry:
    """Registry of available dashboard widgets."""
    
    def __init__(self):
        self._widgets: Dict[str, WidgetConfig] = {}
        self._register_new_report_widgets()  # Register new reports first
        self._register_default_widgets()
    
    def _register_default_widgets(self):
        """Register default widget types from all report pages."""
        # === Main Overview KPIs ===
        self.register(WidgetConfig(
            widget_id="kpi_total_customers",
            name="Total Customers",
            widget_type=WidgetType.KPI,
            data_source="kpis_summary",
            config={"metric": "total_customers"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_total_orders",
            name="Total Orders",
            widget_type=WidgetType.KPI,
            data_source="kpis_summary",
            config={"metric": "total_orders"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_total_revenue",
            name="Total Revenue",
            widget_type=WidgetType.KPI,
            data_source="kpis_summary",
            config={"metric": "total_revenue", "format": "currency"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_wine_aov",
            name="Wine AOV",
            widget_type=WidgetType.KPI,
            data_source="wine_aov",
            config={"format": "currency"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_wc_conversion_rate",
            name="WC Conversion Rate",
            widget_type=WidgetType.KPI,
            data_source="wine_club_conversion_rate",
            config={"format": "percentage"},
            width=2,
        ))
        
        # === DTC Monthly KPIs ===
        self.register(WidgetConfig(
            widget_id="kpi_dtc_sales_mtd",
            name="DTC Sales MTD",
            widget_type=WidgetType.KPI,
            data_source="dtc_sales_summary",
            config={"metric": "sales", "format": "currency", "show_change": True},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_dtc_customers_mtd",
            name="DTC Customers MTD",
            widget_type=WidgetType.KPI,
            data_source="dtc_sales_summary",
            config={"metric": "customers"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_dtc_orders_mtd",
            name="DTC Orders MTD",
            widget_type=WidgetType.KPI,
            data_source="dtc_sales_summary",
            config={"metric": "orders"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_dtc_aov",
            name="DTC Avg Order Value",
            widget_type=WidgetType.KPI,
            data_source="dtc_sales_summary",
            config={"metric": "avg_order_value", "format": "currency"},
            width=2,
        ))
        
        # === Tasting Room Monthly KPIs ===
        self.register(WidgetConfig(
            widget_id="kpi_tr_sales_mtd",
            name="TR Sales MTD",
            widget_type=WidgetType.KPI,
            data_source="tr_sales_summary",
            config={"metric": "sales", "format": "currency", "show_change": True},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_tr_customers_mtd",
            name="TR Customers MTD",
            widget_type=WidgetType.KPI,
            data_source="tr_sales_summary",
            config={"metric": "customers"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_tr_wine_aov_mtd",
            name="TR Wine AOV MTD",
            widget_type=WidgetType.KPI,
            data_source="tr_sales_summary",
            config={"metric": "avg_order_value", "format": "currency"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_tr_bottles_mtd",
            name="TR Bottles MTD",
            widget_type=WidgetType.KPI,
            data_source="tr_sales_summary",
            config={"metric": "bottles"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_tr_sales_ytd",
            name="TR Sales YTD",
            widget_type=WidgetType.KPI,
            data_source="tr_sales_ytd",
            config={"format": "currency"},
            width=2,
        ))
        
        # === Wine Club Yearly KPIs ===
        self.register(WidgetConfig(
            widget_id="kpi_wc_sales_ytd",
            name="WC Sales YTD",
            widget_type=WidgetType.KPI,
            data_source="wc_sales_ytd",
            config={"format": "currency"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_wc_active_members",
            name="WC Active Members",
            widget_type=WidgetType.KPI,
            data_source="wc_metrics",
            config={"metric": "active_members"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_wc_signups_ytd",
            name="WC Signups YTD",
            widget_type=WidgetType.KPI,
            data_source="wc_metrics",
            config={"metric": "signups_ytd"},
            width=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="kpi_wc_wine_aov",
            name="WC Wine AOV",
            widget_type=WidgetType.KPI,
            data_source="wc_sales_ytd",
            config={"metric": "aov", "format": "currency"},
            width=2,
        ))
        
        # === Charts ===
        self.register(WidgetConfig(
            widget_id="chart_sales_by_day",
            name="Sales by Day",
            widget_type=WidgetType.CHART,
            data_source="sales_by_day",
            config={"chart_type": "bar", "x": "date", "y": "sales"},
            width=6,
            height=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="chart_sales_by_channel",
            name="Sales by Channel",
            widget_type=WidgetType.CHART,
            data_source="sales_by_channel",
            config={"chart_type": "pie", "value": "sales", "label": "channel"},
            width=6,
            height=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="chart_sales_by_customer_type",
            name="Sales by Customer Type",
            widget_type=WidgetType.CHART,
            data_source="sales_by_customer_type",
            config={"chart_type": "bar", "x": "customer_type", "y": "sales"},
            width=6,
            height=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="chart_sales_by_associate",
            name="Sales by Associate",
            widget_type=WidgetType.CHART,
            data_source="sales_by_associate",
            config={"chart_type": "bar", "x": "associate", "y": "total_sales"},
            width=6,
            height=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="chart_sales_by_product",
            name="Top Products",
            widget_type=WidgetType.CHART,
            data_source="sales_by_product",
            config={"chart_type": "bar", "x": "product", "y": "sales", "limit": 10},
            width=6,
            height=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="chart_wc_sales_by_month",
            name="WC Sales by Month",
            widget_type=WidgetType.CHART,
            data_source="wc_sales_by_month",
            config={"chart_type": "bar", "x": "month", "y": "sales"},
            width=12,
            height=2,
        ))
        
        # === Tables ===
        self.register(WidgetConfig(
            widget_id="table_associate_report",
            name="Associate Report",
            widget_type=WidgetType.TABLE,
            data_source="associate_reporting",
            config={"columns": ["employee", "total_sales", "order_count", "total_tips"]},
            width=12,
            height=3,
        ))
        
        self.register(WidgetConfig(
            widget_id="table_product_report",
            name="Product Report",
            widget_type=WidgetType.TABLE,
            data_source="product_reporting",
            config={"columns": ["product_sku", "product_title", "total_qty", "total_revenue"]},
            width=12,
            height=3,
        ))
        
        self.register(WidgetConfig(
            widget_id="table_top_clubs",
            name="Top Clubs by Sales",
            widget_type=WidgetType.TABLE,
            data_source="top_clubs",
            config={"columns": ["clubName", "active_members"]},
            width=6,
            height=2,
        ))
    
    def register(self, widget: WidgetConfig):
        """Register a widget."""
        self._widgets[widget.widget_id] = widget
    
    def get(self, widget_id: str) -> Optional[WidgetConfig]:
        """Get a widget by ID."""
        return self._widgets.get(widget_id)
    
    def list_all(self) -> List[WidgetConfig]:
        """List all registered widgets."""
        return list(self._widgets.values())
    
    def list_by_type(self, widget_type: WidgetType) -> List[WidgetConfig]:
        """List widgets by type."""
        return [w for w in self._widgets.values() if w.widget_type == widget_type]
    
    def get_available_widgets(self) -> Dict[str, List[Dict[str, Any]]]:
        """Get available widgets grouped by type."""
        result = {}
        for widget_type in WidgetType:
            widgets = self.list_by_type(widget_type)
            result[widget_type.value] = [w.to_dict() for w in widgets]
        return result
    
    def _register_new_report_widgets(self):
        """Register widgets for new report types (Phase 7)."""
        # Customer Free Tastings
        self.register(WidgetConfig(
            widget_id="table_customer_free_tastings",
            name="Customer Free Tastings",
            widget_type=WidgetType.TABLE,
            data_source="customer_free_tastings",
            config={"columns": ["customer_name", "email", "tasting_count", "total_occupants", "tastingRoomName"]},
            width=12,
            height=3,
        ))
        
        # Fulfillment Report
        self.register(WidgetConfig(
            widget_id="chart_fulfillment",
            name="Fulfillment by Method",
            widget_type=WidgetType.CHART,
            data_source="fulfillment_report",
            config={"chart_type": "bar", "x": "delivery_method", "y": "total_sales"},
            width=6,
            height=2,
        ))
        
        self.register(WidgetConfig(
            widget_id="table_fulfillment",
            name="Fulfillment Details",
            widget_type=WidgetType.TABLE,
            data_source="fulfillment_report",
            config={"columns": ["delivery_method", "order_count", "customer_count", "total_sales", "total_items", "avg_order_value"]},
            width=6,
            height=2,
        ))
        
        # Guest Conversion
        self.register(WidgetConfig(
            widget_id="table_guest_conversion",
            name="Guest Conversion",
            widget_type=WidgetType.TABLE,
            data_source="guest_conversion_report",
            config={"columns": ["customer_name", "email", "reservation_count", "order_count", "total_spent", "conversion_status"]},
            width=12,
            height=3,
        ))
        
        # Inventory Report
        self.register(WidgetConfig(
            widget_id="table_inventory",
            name="Inventory Report",
            widget_type=WidgetType.TABLE,
            data_source="inventory_report",
            config={"columns": ["product_name", "productType", "units_sold", "revenue", "order_count", "avg_selling_price", "retailPrice"]},
            width=12,
            height=3,
        ))
        
        # Sales by Hour
        self.register(WidgetConfig(
            widget_id="chart_sales_by_hour",
            name="Sales by Hour",
            widget_type=WidgetType.CHART,
            data_source="sales_by_hour",
            config={"chart_type": "bar", "x": "hour", "y": "total_sales"},
            width=12,
            height=2,
        ))

