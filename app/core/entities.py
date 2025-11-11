"""Entity definitions for the WineGlasses data model."""

from typing import Dict, List, Optional, Any
from enum import Enum
from dataclasses import dataclass, field


class EntityType(Enum):
    """Entity type enumeration."""
    FACT = "fact"  # Fact table (measures/metrics)
    DIMENSION = "dimension"  # Dimension table (descriptive attributes)
    BRIDGE = "bridge"  # Bridge table (many-to-many relationships)


class FieldType(Enum):
    """Field data type enumeration."""
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    DATE = "date"
    DATETIME = "datetime"
    BOOLEAN = "boolean"


@dataclass
class EntityField:
    """Definition of a field within an entity."""
    name: str
    field_type: FieldType
    description: Optional[str] = None
    nullable: bool = True
    primary_key: bool = False
    foreign_key: Optional[str] = None  # Reference to other entity.field
    indexed: bool = False
    display_name: Optional[str] = None
    source_field: Optional[str] = None  # Source-specific field name for mapping


@dataclass
class EntityRelationship:
    """Relationship between entities."""
    target_entity: str
    relationship_type: str  # "one_to_one", "one_to_many", "many_to_many"
    foreign_key_field: str
    description: Optional[str] = None


@dataclass
class Entity:
    """Definition of a data entity."""
    name: str
    display_name: str
    entity_type: EntityType
    table_name: str  # Database table name
    description: Optional[str] = None
    fields: List[EntityField] = field(default_factory=list)
    relationships: List[EntityRelationship] = field(default_factory=list)
    source_connectors: List[str] = field(default_factory=list)  # Which data sources populate this
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def get_field(self, field_name: str) -> Optional[EntityField]:
        """Get a field by name."""
        for field in self.fields:
            if field.name == field_name:
                return field
        return None
    
    def get_primary_key_field(self) -> Optional[EntityField]:
        """Get the primary key field."""
        for field in self.fields:
            if field.primary_key:
                return field
        return None


class EntityCatalog:
    """Central registry of all entities in the system."""
    
    def __init__(self):
        self._entities: Dict[str, Entity] = {}
        self._initialize_core_entities()
    
    def _initialize_core_entities(self):
        """Initialize core entities based on existing schema."""
        
        # Customers Entity
        customers = Entity(
            name="customers",
            display_name="Customers",
            entity_type=EntityType.DIMENSION,
            table_name="customers",
            description="Customer master data",
            fields=[
                EntityField("customerNumber", FieldType.INTEGER, primary_key=True, nullable=False),
                EntityField("clientId", FieldType.INTEGER),
                EntityField("firstName", FieldType.STRING, display_name="First Name"),
                EntityField("lastName", FieldType.STRING, display_name="Last Name"),
                EntityField("email", FieldType.STRING, indexed=True),
                EntityField("phone", FieldType.STRING),
                EntityField("company", FieldType.STRING),
                EntityField("address", FieldType.STRING),
                EntityField("city", FieldType.STRING),
                EntityField("state", FieldType.STRING, indexed=True),
                EntityField("zipCode", FieldType.STRING),
                EntityField("country", FieldType.STRING),
                EntityField("lastUpdatedDateTime", FieldType.DATETIME),
            ],
            source_connectors=["orderport"]
        )
        self.register(customers)
        
        # Orders Entity
        orders = Entity(
            name="orders",
            display_name="Orders",
            entity_type=EntityType.FACT,
            table_name="fact_orders",
            description="Order transactions (fact table)",
            fields=[
                EntityField("order_id", FieldType.INTEGER, primary_key=True, nullable=False),
                EntityField("orderNumber", FieldType.INTEGER, indexed=True, display_name="Order Number"),
                EntityField("order_date", FieldType.DATE, indexed=True, nullable=False, display_name="Order Date"),
                EntityField("customerNumber", FieldType.INTEGER, foreign_key="customers.customerNumber"),
                EntityField("total", FieldType.DECIMAL, display_name="Total"),
                EntityField("subTotal", FieldType.DECIMAL, display_name="Subtotal"),
                EntityField("tax", FieldType.DECIMAL, display_name="Tax"),
                EntityField("tips", FieldType.DECIMAL, display_name="Tips"),
                EntityField("orderSource", FieldType.STRING, indexed=True, display_name="Order Source"),
                EntityField("orderStatus", FieldType.STRING, indexed=True, display_name="Order Status"),
                EntityField("channel", FieldType.STRING, indexed=True, display_name="Channel"),
                EntityField("customer_type", FieldType.STRING, indexed=True, display_name="Customer Type"),
                EntityField("employee", FieldType.STRING, indexed=True, display_name="Employee"),
                EntityField("deliveryMethod", FieldType.STRING, display_name="Delivery Method"),
                EntityField("billState", FieldType.STRING, display_name="Bill State"),
                EntityField("shipState", FieldType.STRING, display_name="Ship State"),
                EntityField("couponCode", FieldType.STRING, display_name="Coupon Code"),
            ],
            relationships=[
                EntityRelationship("customers", "many_to_one", "customerNumber"),
            ],
            source_connectors=["orderport"]
        )
        self.register(orders)
        
        # Order Items Entity
        order_items = Entity(
            name="order_items",
            display_name="Order Items",
            entity_type=EntityType.FACT,
            table_name="fact_order_items",
            description="Order line items (fact table)",
            fields=[
                EntityField("id", FieldType.INTEGER, primary_key=True, nullable=False),
                EntityField("orderNumber", FieldType.INTEGER, foreign_key="orders.orderNumber", indexed=True),
                EntityField("product_sku", FieldType.STRING, indexed=True, display_name="Product SKU"),
                EntityField("product_title", FieldType.STRING, display_name="Product Title"),
                EntityField("product_type", FieldType.STRING, indexed=True, display_name="Product Type"),
                EntityField("product_category", FieldType.STRING, display_name="Product Category"),
                EntityField("qty", FieldType.INTEGER, display_name="Quantity"),
                EntityField("unit_price", FieldType.DECIMAL, display_name="Unit Price"),
                EntityField("revenue", FieldType.DECIMAL, display_name="Revenue"),
                EntityField("net_revenue", FieldType.DECIMAL, display_name="Net Revenue"),
                EntityField("product_brand", FieldType.STRING, display_name="Brand"),
                EntityField("product_vintage", FieldType.STRING, display_name="Vintage"),
                EntityField("product_varietal", FieldType.STRING, display_name="Varietal"),
                EntityField("product_vendor", FieldType.STRING, display_name="Vendor"),
            ],
            relationships=[
                EntityRelationship("orders", "many_to_one", "orderNumber"),
            ],
            source_connectors=["orderport"]
        )
        self.register(order_items)
        
        # Products Entity
        products = Entity(
            name="products",
            display_name="Products",
            entity_type=EntityType.DIMENSION,
            table_name="catalog",
            description="Product catalog/master data",
            fields=[
                EntityField("opsku", FieldType.STRING, primary_key=True, nullable=False, display_name="SKU"),
                EntityField("title", FieldType.STRING, display_name="Title"),
                EntityField("productType", FieldType.STRING, indexed=True, display_name="Product Type"),
                EntityField("productSubType", FieldType.STRING, display_name="Product Subtype"),
                EntityField("retailPrice", FieldType.DECIMAL, display_name="Retail Price"),
                EntityField("status", FieldType.STRING, display_name="Status"),
            ],
            source_connectors=["orderport"]
        )
        self.register(products)
        
        # Wine Clubs Entity
        wine_clubs = Entity(
            name="wine_clubs",
            display_name="Wine Clubs",
            entity_type=EntityType.DIMENSION,
            table_name="wine_clubs",
            description="Wine club definitions",
            fields=[
                EntityField("id", FieldType.INTEGER, primary_key=True, nullable=False),
                EntityField("clubName", FieldType.STRING, display_name="Club Name"),
                EntityField("buildShipmentMode", FieldType.STRING, display_name="Shipment Mode"),
                EntityField("description", FieldType.STRING, display_name="Description"),
            ],
            source_connectors=["orderport"]
        )
        self.register(wine_clubs)
        
        # Wine Club Members Entity
        wine_club_members = Entity(
            name="wine_club_members",
            display_name="Wine Club Members",
            entity_type=EntityType.DIMENSION,
            table_name="wine_club_members",
            description="Wine club membership data",
            fields=[
                EntityField("id", FieldType.INTEGER, primary_key=True, nullable=False),
                EntityField("clubId", FieldType.INTEGER, foreign_key="wine_clubs.id", indexed=True),
                EntityField("customerNumber", FieldType.INTEGER, foreign_key="customers.customerNumber"),
                EntityField("signUpDate", FieldType.DATE, display_name="Sign Up Date"),
                EntityField("cancelDate", FieldType.DATE, display_name="Cancel Date"),
                EntityField("preference", FieldType.STRING, display_name="Preference"),
            ],
            relationships=[
                EntityRelationship("wine_clubs", "many_to_one", "clubId"),
                EntityRelationship("customers", "many_to_one", "customerNumber"),
            ],
            source_connectors=["orderport"]
        )
        self.register(wine_club_members)
        
        # Reservations Entity
        reservations = Entity(
            name="reservations",
            display_name="Reservations",
            entity_type=EntityType.FACT,
            table_name="reservations",
            description="Tasting room reservations",
            fields=[
                EntityField("id", FieldType.INTEGER, primary_key=True, nullable=False),
                EntityField("customerNumber", FieldType.INTEGER, foreign_key="customers.customerNumber"),
                EntityField("start", FieldType.DATETIME, indexed=True, display_name="Start Time"),
                EntityField("end", FieldType.DATETIME, display_name="End Time"),
                EntityField("occupants", FieldType.INTEGER, display_name="Occupants"),
                EntityField("status", FieldType.STRING, display_name="Status"),
                EntityField("tastingRoomName", FieldType.STRING, display_name="Tasting Room"),
            ],
            relationships=[
                EntityRelationship("customers", "many_to_one", "customerNumber"),
            ],
            source_connectors=["orderport"]
        )
        self.register(reservations)
    
    def register(self, entity: Entity):
        """Register an entity in the catalog."""
        self._entities[entity.name] = entity
    
    def get(self, entity_name: str) -> Optional[Entity]:
        """Get an entity by name."""
        return self._entities.get(entity_name)
    
    def list_all(self) -> List[Entity]:
        """List all registered entities."""
        return list(self._entities.values())
    
    def list_by_type(self, entity_type: EntityType) -> List[Entity]:
        """List entities by type."""
        return [e for e in self._entities.values() if e.entity_type == entity_type]
    
    def get_fact_entities(self) -> List[Entity]:
        """Get all fact entities."""
        return self.list_by_type(EntityType.FACT)
    
    def get_dimension_entities(self) -> List[Entity]:
        """Get all dimension entities."""
        return self.list_by_type(EntityType.DIMENSION)
    
    def validate_field_access(self, entity_name: str, field_name: str) -> bool:
        """Validate that a field exists on an entity."""
        entity = self.get(entity_name)
        if not entity:
            return False
        return entity.get_field(field_name) is not None


# Global instance
_catalog_instance: Optional[EntityCatalog] = None


def get_catalog() -> EntityCatalog:
    """Get the global entity catalog instance."""
    global _catalog_instance
    if _catalog_instance is None:
        _catalog_instance = EntityCatalog()
    return _catalog_instance








