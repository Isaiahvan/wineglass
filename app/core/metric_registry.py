"""Metric registry database persistence and management."""

from typing import Dict, List, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import json
from datetime import datetime

from .metrics import MetricRegistry, MetricDefinition, get_metric_registry, AggregationType, MetricFormat, MetricCategory


class MetricRegistryDB:
    """Manages metric registry in database."""
    
    def __init__(self):
        self.registry = get_metric_registry()
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_registry_tables()
    
    def _ensure_registry_tables(self):
        """Ensure metric registry tables exist."""
        with self.engine.begin() as conn:
            # Metric registry table
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS metric_registry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    metric_name TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    description TEXT,
                    entity TEXT NOT NULL,
                    field_name TEXT,
                    aggregation_type TEXT NOT NULL,
                    format_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    unit TEXT,
                    formula TEXT,
                    depends_on TEXT,
                    is_derived INTEGER DEFAULT 0,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """))
            
            # Create indexes
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_metric_registry_entity 
                ON metric_registry(entity)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_metric_registry_category 
                ON metric_registry(category)
            """))
    
    def sync_registry_to_db(self):
        """Synchronize in-memory registry to database."""
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            for metric in self.registry.list_all():
                conn.execute(text("""
                    INSERT OR REPLACE INTO metric_registry
                    (metric_name, display_name, description, entity, field_name,
                     aggregation_type, format_type, category, unit, formula,
                     depends_on, is_derived, metadata_json, created_at, updated_at)
                    VALUES (:name, :display_name, :description, :entity, :field_name,
                            :aggregation, :format, :category, :unit, :formula,
                            :depends_on, :is_derived, :metadata, :created_at, :updated_at)
                """), {
                    "name": metric.name,
                    "display_name": metric.display_name,
                    "description": metric.description or "",
                    "entity": metric.entity,
                    "field_name": metric.field or "",
                    "aggregation": metric.aggregation.value,
                    "format": metric.format.value,
                    "category": metric.category.value,
                    "unit": metric.unit or "",
                    "formula": metric.formula or "",
                    "depends_on": json.dumps(metric.depends_on),
                    "is_derived": 1 if metric.is_derived else 0,
                    "metadata": json.dumps(metric.metadata),
                    "created_at": now,
                    "updated_at": now,
                })
    
    def load_from_db(self):
        """Load metrics from database into registry."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT metric_name, display_name, description, entity, field_name,
                       aggregation_type, format_type, category, unit, formula,
                       depends_on, is_derived, metadata_json
                FROM metric_registry
            """))
            
            for row in result:
                metric = MetricDefinition(
                    name=row[0],
                    display_name=row[1],
                    description=row[2] or None,
                    entity=row[3],
                    field=row[4] or None,
                    aggregation=AggregationType(row[5]),
                    format=MetricFormat(row[6]),
                    category=MetricCategory(row[7]),
                    unit=row[8] or None,
                    formula=row[9] or None,
                    depends_on=json.loads(row[10]) if row[10] else [],
                    is_derived=bool(row[11]),
                    metadata=json.loads(row[12]) if row[12] else {},
                )
                self.registry.register(metric)
    
    def get_metric_metadata(self, metric_name: str) -> Optional[Dict]:
        """Get metric metadata from database."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT metric_name, display_name, description, entity, field_name,
                       aggregation_type, format_type, category, unit, formula,
                       depends_on, is_derived, metadata_json, updated_at
                FROM metric_registry
                WHERE metric_name = :name
            """), {"name": metric_name})
            
            row = result.fetchone()
            if not row:
                return None
            
            return {
                "metric_name": row[0],
                "display_name": row[1],
                "description": row[2],
                "entity": row[3],
                "field_name": row[4],
                "aggregation_type": row[5],
                "format_type": row[6],
                "category": row[7],
                "unit": row[8],
                "formula": row[9],
                "depends_on": json.loads(row[10]) if row[10] else [],
                "is_derived": bool(row[11]),
                "metadata": json.loads(row[12]) if row[12] else {},
                "updated_at": row[13],
            }
    
    def list_registered_metrics(self) -> List[str]:
        """List all registered metric names."""
        with self.engine.begin() as conn:
            result = conn.execute(text("SELECT metric_name FROM metric_registry ORDER BY metric_name"))
            return [row[0] for row in result]
    
    def register_custom_metric(self, metric: MetricDefinition):
        """Register a custom metric (both in memory and database)."""
        self.registry.register(metric)
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT OR REPLACE INTO metric_registry
                (metric_name, display_name, description, entity, field_name,
                 aggregation_type, format_type, category, unit, formula,
                 depends_on, is_derived, metadata_json, created_at, updated_at)
                VALUES (:name, :display_name, :description, :entity, :field_name,
                        :aggregation, :format, :category, :unit, :formula,
                        :depends_on, :is_derived, :metadata, :created_at, :updated_at)
            """), {
                "name": metric.name,
                "display_name": metric.display_name,
                "description": metric.description or "",
                "entity": metric.entity,
                "field_name": metric.field or "",
                "aggregation": metric.aggregation.value,
                "format": metric.format.value,
                "category": metric.category.value,
                "unit": metric.unit or "",
                "formula": metric.formula or "",
                "depends_on": json.dumps(metric.depends_on),
                "is_derived": 1 if metric.is_derived else 0,
                "metadata": json.dumps(metric.metadata),
                "created_at": now,
                "updated_at": now,
            })








