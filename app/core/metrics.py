"""Metric and measure definitions for the WineGlasses reporting system."""

from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from dataclasses import dataclass, field


class AggregationType(Enum):
    """Aggregation type for metrics."""
    SUM = "sum"
    AVG = "avg"
    COUNT = "count"
    COUNT_DISTINCT = "count_distinct"
    MIN = "min"
    MAX = "max"
    MEDIAN = "median"
    PERCENTILE = "percentile"


class MetricFormat(Enum):
    """Display format for metrics."""
    NUMBER = "number"
    CURRENCY = "currency"
    PERCENTAGE = "percentage"
    DECIMAL = "decimal"
    INTEGER = "integer"


class MetricCategory(Enum):
    """Category of metric."""
    SALES = "sales"
    FINANCIAL = "financial"
    OPERATIONAL = "operational"
    CUSTOMER = "customer"
    PRODUCT = "product"
    MARKETING = "marketing"


@dataclass
class MetricDefinition:
    """Definition of a metric/measure."""
    name: str
    display_name: str
    description: Optional[str] = None
    entity: str = "orders"  # Which entity this metric is based on
    field: Optional[str] = None  # Source field name
    aggregation: AggregationType = AggregationType.SUM
    format: MetricFormat = MetricFormat.NUMBER
    category: MetricCategory = MetricCategory.SALES
    unit: Optional[str] = None  # Unit of measure (e.g., "$", "%")
    formula: Optional[str] = None  # Formula for derived metrics (e.g., "revenue - cost")
    depends_on: List[str] = field(default_factory=list)  # Other metrics this depends on
    is_derived: bool = False  # Whether this is calculated from other metrics
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "entity": self.entity,
            "field": self.field,
            "aggregation": self.aggregation.value,
            "format": self.format.value,
            "category": self.category.value,
            "unit": self.unit,
            "formula": self.formula,
            "depends_on": self.depends_on,
            "is_derived": self.is_derived,
            "metadata": self.metadata,
        }


class MetricRegistry:
    """Central registry of all metrics/measures."""
    
    def __init__(self):
        self._metrics: Dict[str, MetricDefinition] = {}
        self._initialize_core_metrics()
    
    def _initialize_core_metrics(self):
        """Initialize core metrics."""
        
        # Sales Metrics
        self.register(MetricDefinition(
            name="total_sales",
            display_name="Total Sales",
            description="Sum of all order totals",
            entity="orders",
            field="total",
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.SALES,
            unit="$",
        ))
        
        self.register(MetricDefinition(
            name="revenue",
            display_name="Revenue",
            description="Total revenue (subtotal + tax)",
            entity="orders",
            field="subTotal",
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.SALES,
            unit="$",
        ))
        
        self.register(MetricDefinition(
            name="total_revenue",
            display_name="Total Revenue",
            description="Total revenue including tax",
            entity="orders",
            formula="subTotal + tax",
            is_derived=True,
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.SALES,
            unit="$",
            depends_on=["subTotal", "tax"],
        ))
        
        self.register(MetricDefinition(
            name="net_revenue",
            display_name="Net Revenue",
            description="Revenue after discounts",
            entity="order_items",
            field="net_revenue",
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.SALES,
            unit="$",
        ))
        
        # Financial Metrics
        self.register(MetricDefinition(
            name="aov",
            display_name="Average Order Value",
            description="Average order total",
            entity="orders",
            field="total",
            aggregation=AggregationType.AVG,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.FINANCIAL,
            unit="$",
        ))
        
        self.register(MetricDefinition(
            name="margin",
            display_name="Margin",
            description="Revenue minus cost",
            entity="orders",
            formula="total - totalCost",
            is_derived=True,
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.FINANCIAL,
            unit="$",
            depends_on=["total", "totalCost"],
        ))
        
        self.register(MetricDefinition(
            name="tax",
            display_name="Tax",
            description="Total tax collected",
            entity="orders",
            field="tax",
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.FINANCIAL,
            unit="$",
        ))
        
        # Operational Metrics
        self.register(MetricDefinition(
            name="order_count",
            display_name="Order Count",
            description="Number of orders",
            entity="orders",
            field="orderNumber",
            aggregation=AggregationType.COUNT_DISTINCT,
            format=MetricFormat.INTEGER,
            category=MetricCategory.OPERATIONAL,
        ))
        
        self.register(MetricDefinition(
            name="total_orders",
            display_name="Total Orders",
            description="Total number of orders",
            entity="orders",
            field="orderNumber",
            aggregation=AggregationType.COUNT_DISTINCT,
            format=MetricFormat.INTEGER,
            category=MetricCategory.OPERATIONAL,
        ))
        
        self.register(MetricDefinition(
            name="refund_rate",
            display_name="Refund Rate",
            description="Percentage of orders refunded",
            entity="orders",
            formula="COUNT(IF(orderStatus = 'refunded')) / COUNT(*) * 100",
            is_derived=True,
            aggregation=AggregationType.SUM,
            format=MetricFormat.PERCENTAGE,
            category=MetricCategory.OPERATIONAL,
            unit="%",
        ))
        
        self.register(MetricDefinition(
            name="discount_percentage",
            display_name="Discount Percentage",
            description="Average discount percentage",
            entity="order_items",
            formula="AVG(totalDiscount / unitPrice) * 100",
            is_derived=True,
            aggregation=AggregationType.AVG,
            format=MetricFormat.PERCENTAGE,
            category=MetricCategory.OPERATIONAL,
            unit="%",
        ))
        
        # Customer Metrics
        self.register(MetricDefinition(
            name="total_customers",
            display_name="Total Customers",
            description="Number of unique customers",
            entity="customers",
            field="customerNumber",
            aggregation=AggregationType.COUNT_DISTINCT,
            format=MetricFormat.INTEGER,
            category=MetricCategory.CUSTOMER,
        ))
        
        self.register(MetricDefinition(
            name="ltv",
            display_name="Customer Lifetime Value",
            description="Average customer lifetime value",
            entity="orders",
            formula="SUM(total) / COUNT(DISTINCT customerNumber)",
            is_derived=True,
            aggregation=AggregationType.SUM,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.CUSTOMER,
            unit="$",
        ))
        
        # Product Metrics
        self.register(MetricDefinition(
            name="units_sold",
            display_name="Units Sold",
            description="Total quantity of items sold",
            entity="order_items",
            field="qty",
            aggregation=AggregationType.SUM,
            format=MetricFormat.INTEGER,
            category=MetricCategory.PRODUCT,
        ))
        
        self.register(MetricDefinition(
            name="avg_selling_price",
            display_name="Average Selling Price",
            description="Average unit price",
            entity="order_items",
            field="unit_price",
            aggregation=AggregationType.AVG,
            format=MetricFormat.CURRENCY,
            category=MetricCategory.PRODUCT,
            unit="$",
        ))
        
        # Wine Club Metrics
        self.register(MetricDefinition(
            name="club_signups",
            display_name="Club Signups",
            description="Number of wine club signups",
            entity="wine_club_members",
            field="id",
            aggregation=AggregationType.COUNT,
            format=MetricFormat.INTEGER,
            category=MetricCategory.CUSTOMER,
        ))
        
        self.register(MetricDefinition(
            name="club_active_members",
            display_name="Active Club Members",
            description="Number of active wine club members",
            entity="wine_club_members",
            formula="COUNT(IF(cancelDate IS NULL))",
            is_derived=True,
            aggregation=AggregationType.COUNT,
            format=MetricFormat.INTEGER,
            category=MetricCategory.CUSTOMER,
        ))
    
    def register(self, metric: MetricDefinition):
        """Register a metric."""
        self._metrics[metric.name] = metric
    
    def get(self, metric_name: str) -> Optional[MetricDefinition]:
        """Get a metric by name."""
        return self._metrics.get(metric_name)
    
    def list_all(self) -> List[MetricDefinition]:
        """List all registered metrics."""
        return list(self._metrics.values())
    
    def list_by_category(self, category: MetricCategory) -> List[MetricDefinition]:
        """List metrics by category."""
        return [m for m in self._metrics.values() if m.category == category]
    
    def get_derived_metrics(self) -> List[MetricDefinition]:
        """Get all derived metrics."""
        return [m for m in self._metrics.values() if m.is_derived]
    
    def validate_metric(self, metric_name: str) -> bool:
        """Validate that a metric exists."""
        return metric_name in self._metrics
    
    def get_metric_dependencies(self, metric_name: str) -> List[str]:
        """Get all dependencies for a metric (recursive)."""
        metric = self.get(metric_name)
        if not metric:
            return []
        
        dependencies = set(metric.depends_on)
        for dep in metric.depends_on:
            dependencies.update(self.get_metric_dependencies(dep))
        
        return list(dependencies)


# Global instance
_metric_registry_instance: Optional[MetricRegistry] = None


def get_metric_registry() -> MetricRegistry:
    """Get the global metric registry instance."""
    global _metric_registry_instance
    if _metric_registry_instance is None:
        _metric_registry_instance = MetricRegistry()
    return _metric_registry_instance








