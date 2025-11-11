"""Initialize core foundation registries."""

from app.core.entity_registry import EntityRegistry
from app.core.metric_registry import MetricRegistryDB
from app.core.dimension_registry import DimensionRegistryDB


def initialize_core_foundation():
    """Initialize and sync all core foundation registries to database."""
    print("Initializing Entity Catalog...")
    entity_registry = EntityRegistry()
    entity_registry.sync_catalog_to_db()
    print(f"✓ Registered {len(entity_registry.list_registered_entities())} entities")
    
    print("Initializing Metric Registry...")
    metric_registry_db = MetricRegistryDB()
    metric_registry_db.sync_registry_to_db()
    print(f"✓ Registered {len(metric_registry_db.list_registered_metrics())} metrics")
    
    print("Initializing Dimension Registry...")
    dimension_registry_db = DimensionRegistryDB()
    dimension_registry_db.sync_registry_to_db()
    print(f"✓ Registered {len(dimension_registry_db.list_registered_dimensions())} dimensions")
    
    print("\n✅ Core foundation initialized successfully!")


if __name__ == "__main__":
    initialize_core_foundation()








