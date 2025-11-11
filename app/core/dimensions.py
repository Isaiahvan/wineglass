"""Dimension definitions for the WineGlasses reporting system."""

from typing import Dict, List, Optional, Any
from enum import Enum
from dataclasses import dataclass, field


class DimensionType(Enum):
    """Type of dimension."""
    TIME = "time"
    GEOGRAPHY = "geography"
    CATEGORICAL = "categorical"
    HIERARCHICAL = "hierarchical"
    NUMERIC = "numeric"


@dataclass
class DimensionLevel:
    """Level in a dimension hierarchy."""
    name: str
    display_name: str
    level: int  # 0 = root, 1 = child, etc.
    parent_level: Optional[str] = None
    format: Optional[str] = None  # Format string for display


@dataclass
class DimensionDefinition:
    """Definition of a dimension."""
    name: str
    display_name: str
    description: Optional[str] = None
    dimension_type: DimensionType = DimensionType.CATEGORICAL
    entity: str = "orders"  # Which entity this dimension comes from
    field: str  # Source field name
    levels: List[DimensionLevel] = field(default_factory=list)  # Hierarchy levels
    cardinality: Optional[int] = None  # Number of distinct values
    format: Optional[str] = None  # Display format
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "dimension_type": self.dimension_type.value,
            "entity": self.entity,
            "field": self.field,
            "levels": [
                {
                    "name": l.name,
                    "display_name": l.display_name,
                    "level": l.level,
                    "parent_level": l.parent_level,
                    "format": l.format,
                }
                for l in self.levels
            ],
            "cardinality": self.cardinality,
            "format": self.format,
            "metadata": self.metadata,
        }


class DimensionRegistry:
    """Central registry of all dimensions."""
    
    def __init__(self):
        self._dimensions: Dict[str, DimensionDefinition] = {}
        self._initialize_core_dimensions()
    
    def _initialize_core_dimensions(self):
        """Initialize core dimensions."""
        
        # Time Dimension (hierarchical)
        time_dim = DimensionDefinition(
            name="time",
            display_name="Time",
            description="Time dimension with multiple granularities",
            dimension_type=DimensionType.TIME,
            entity="orders",
            field="order_date",
            levels=[
                DimensionLevel("year", "Year", 0),
                DimensionLevel("quarter", "Quarter", 1, "year"),
                DimensionLevel("month", "Month", 2, "quarter"),
                DimensionLevel("week", "Week", 2, "quarter"),
                DimensionLevel("day", "Day", 3, "month"),
                DimensionLevel("hour", "Hour", 4, "day"),
            ],
        )
        self.register(time_dim)
        
        # Geography Dimension
        geography_dim = DimensionDefinition(
            name="geography",
            display_name="Geography",
            description="Geographic dimension",
            dimension_type=DimensionType.GEOGRAPHY,
            entity="orders",
            field="shipState",
            levels=[
                DimensionLevel("country", "Country", 0),
                DimensionLevel("state", "State", 1, "country"),
                DimensionLevel("county", "County", 2, "state"),
                DimensionLevel("city", "City", 3, "county"),
            ],
        )
        self.register(geography_dim)
        
        # Channel Dimension
        channel_dim = DimensionDefinition(
            name="channel",
            display_name="Channel",
            description="Sales channel",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="orderSource",
        )
        self.register(channel_dim)
        
        # Customer Type Dimension
        customer_type_dim = DimensionDefinition(
            name="customer_type",
            display_name="Customer Type",
            description="Customer classification",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="customer_type",
        )
        self.register(customer_type_dim)
        
        # Product SKU Dimension
        sku_dim = DimensionDefinition(
            name="sku",
            display_name="SKU",
            description="Product SKU",
            dimension_type=DimensionType.CATEGORICAL,
            entity="order_items",
            field="product_sku",
        )
        self.register(sku_dim)
        
        # Product Type Dimension
        product_type_dim = DimensionDefinition(
            name="product_type",
            display_name="Product Type",
            description="Product type/category",
            dimension_type=DimensionType.CATEGORICAL,
            entity="order_items",
            field="product_type",
        )
        self.register(product_type_dim)
        
        # Varietal Dimension
        varietal_dim = DimensionDefinition(
            name="varietal",
            display_name="Varietal",
            description="Wine varietal",
            dimension_type=DimensionType.CATEGORICAL,
            entity="order_items",
            field="product_varietal",
        )
        self.register(varietal_dim)
        
        # Brand Dimension
        brand_dim = DimensionDefinition(
            name="brand",
            display_name="Brand",
            description="Product brand",
            dimension_type=DimensionType.CATEGORICAL,
            entity="order_items",
            field="product_brand",
        )
        self.register(brand_dim)
        
        # Vintage Dimension
        vintage_dim = DimensionDefinition(
            name="vintage",
            display_name="Vintage",
            description="Wine vintage year",
            dimension_type=DimensionType.CATEGORICAL,
            entity="order_items",
            field="product_vintage",
        )
        self.register(vintage_dim)
        
        # Wine Club Dimension
        club_dim = DimensionDefinition(
            name="club",
            display_name="Wine Club",
            description="Wine club",
            dimension_type=DimensionType.CATEGORICAL,
            entity="wine_club_members",
            field="clubId",
        )
        self.register(club_dim)
        
        # Associate/Employee Dimension
        associate_dim = DimensionDefinition(
            name="associate",
            display_name="Associate",
            description="Sales associate/employee",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="employee",
        )
        self.register(associate_dim)
        
        # Device Dimension
        device_dim = DimensionDefinition(
            name="device",
            display_name="Device",
            description="Device used for order",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="deviceName",
        )
        self.register(device_dim)
        
        # Campaign Dimension (via coupon code)
        campaign_dim = DimensionDefinition(
            name="campaign",
            display_name="Campaign",
            description="Marketing campaign (via coupon code)",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="couponCode",
        )
        self.register(campaign_dim)
        
        # Delivery Method Dimension
        delivery_method_dim = DimensionDefinition(
            name="delivery_method",
            display_name="Delivery Method",
            description="Order delivery method",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="deliveryMethod",
        )
        self.register(delivery_method_dim)
        
        # Order Status Dimension
        order_status_dim = DimensionDefinition(
            name="order_status",
            display_name="Order Status",
            description="Order status",
            dimension_type=DimensionType.CATEGORICAL,
            entity="orders",
            field="orderStatus",
        )
        self.register(order_status_dim)
    
    def register(self, dimension: DimensionDefinition):
        """Register a dimension."""
        self._dimensions[dimension.name] = dimension
    
    def get(self, dimension_name: str) -> Optional[DimensionDefinition]:
        """Get a dimension by name."""
        return self._dimensions.get(dimension_name)
    
    def list_all(self) -> List[DimensionDefinition]:
        """List all registered dimensions."""
        return list(self._dimensions.values())
    
    def list_by_type(self, dimension_type: DimensionType) -> List[DimensionDefinition]:
        """List dimensions by type."""
        return [d for d in self._dimensions.values() if d.dimension_type == dimension_type]
    
    def get_time_dimensions(self) -> List[DimensionDefinition]:
        """Get all time dimensions."""
        return self.list_by_type(DimensionType.TIME)
    
    def get_geography_dimensions(self) -> List[DimensionDefinition]:
        """Get all geography dimensions."""
        return self.list_by_type(DimensionType.GEOGRAPHY)
    
    def validate_dimension(self, dimension_name: str) -> bool:
        """Validate that a dimension exists."""
        return dimension_name in self._dimensions
    
    def get_dimension_levels(self, dimension_name: str) -> List[str]:
        """Get all levels for a hierarchical dimension."""
        dimension = self.get(dimension_name)
        if not dimension:
            return []
        return [level.name for level in dimension.levels]


# Global instance
_dimension_registry_instance: Optional[DimensionRegistry] = None


def get_dimension_registry() -> DimensionRegistry:
    """Get the global dimension registry instance."""
    global _dimension_registry_instance
    if _dimension_registry_instance is None:
        _dimension_registry_instance = DimensionRegistry()
    return _dimension_registry_instance








