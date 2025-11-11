"""Dimension registry database persistence and management."""

from typing import Dict, List, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import json
from datetime import datetime

from .dimensions import (
    DimensionRegistry, DimensionDefinition, get_dimension_registry,
    DimensionType, DimensionLevel
)


class DimensionRegistryDB:
    """Manages dimension registry in database."""
    
    def __init__(self):
        self.registry = get_dimension_registry()
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_registry_tables()
    
    def _ensure_registry_tables(self):
        """Ensure dimension registry tables exist."""
        with self.engine.begin() as conn:
            # Dimension registry table
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS dimension_registry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dimension_name TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    description TEXT,
                    dimension_type TEXT NOT NULL,
                    entity TEXT NOT NULL,
                    field_name TEXT NOT NULL,
                    levels_json TEXT,
                    cardinality INTEGER,
                    format TEXT,
                    metadata_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """))
            
            # Create indexes
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_dimension_registry_entity 
                ON dimension_registry(entity)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_dimension_registry_type 
                ON dimension_registry(dimension_type)
            """))
    
    def sync_registry_to_db(self):
        """Synchronize in-memory registry to database."""
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            for dimension in self.registry.list_all():
                levels_json = json.dumps([
                    {
                        "name": l.name,
                        "display_name": l.display_name,
                        "level": l.level,
                        "parent_level": l.parent_level,
                        "format": l.format,
                    }
                    for l in dimension.levels
                ])
                
                conn.execute(text("""
                    INSERT OR REPLACE INTO dimension_registry
                    (dimension_name, display_name, description, dimension_type, entity,
                     field_name, levels_json, cardinality, format, metadata_json,
                     created_at, updated_at)
                    VALUES (:name, :display_name, :description, :type, :entity,
                            :field, :levels, :cardinality, :format, :metadata,
                            :created_at, :updated_at)
                """), {
                    "name": dimension.name,
                    "display_name": dimension.display_name,
                    "description": dimension.description or "",
                    "type": dimension.dimension_type.value,
                    "entity": dimension.entity,
                    "field": dimension.field,
                    "levels": levels_json,
                    "cardinality": dimension.cardinality,
                    "format": dimension.format or "",
                    "metadata": json.dumps(dimension.metadata),
                    "created_at": now,
                    "updated_at": now,
                })
    
    def load_from_db(self):
        """Load dimensions from database into registry."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT dimension_name, display_name, description, dimension_type, entity,
                       field_name, levels_json, cardinality, format, metadata_json
                FROM dimension_registry
            """))
            
            for row in result:
                levels_data = json.loads(row[6]) if row[6] else []
                levels = [
                    DimensionLevel(
                        name=l["name"],
                        display_name=l["display_name"],
                        level=l["level"],
                        parent_level=l.get("parent_level"),
                        format=l.get("format"),
                    )
                    for l in levels_data
                ]
                
                dimension = DimensionDefinition(
                    name=row[0],
                    display_name=row[1],
                    description=row[2] or None,
                    dimension_type=DimensionType(row[3]),
                    entity=row[4],
                    field=row[5],
                    levels=levels,
                    cardinality=row[7],
                    format=row[8] or None,
                    metadata=json.loads(row[9]) if row[9] else {},
                )
                self.registry.register(dimension)
    
    def get_dimension_metadata(self, dimension_name: str) -> Optional[Dict]:
        """Get dimension metadata from database."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT dimension_name, display_name, description, dimension_type, entity,
                       field_name, levels_json, cardinality, format, metadata_json, updated_at
                FROM dimension_registry
                WHERE dimension_name = :name
            """), {"name": dimension_name})
            
            row = result.fetchone()
            if not row:
                return None
            
            return {
                "dimension_name": row[0],
                "display_name": row[1],
                "description": row[2],
                "dimension_type": row[3],
                "entity": row[4],
                "field_name": row[5],
                "levels": json.loads(row[6]) if row[6] else [],
                "cardinality": row[7],
                "format": row[8],
                "metadata": json.loads(row[9]) if row[9] else {},
                "updated_at": row[10],
            }
    
    def list_registered_dimensions(self) -> List[str]:
        """List all registered dimension names."""
        with self.engine.begin() as conn:
            result = conn.execute(text("SELECT dimension_name FROM dimension_registry ORDER BY dimension_name"))
            return [row[0] for row in result]
    
    def register_custom_dimension(self, dimension: DimensionDefinition):
        """Register a custom dimension (both in memory and database)."""
        self.registry.register(dimension)
        now = datetime.utcnow().isoformat()
        
        levels_json = json.dumps([
            {
                "name": l.name,
                "display_name": l.display_name,
                "level": l.level,
                "parent_level": l.parent_level,
                "format": l.format,
            }
            for l in dimension.levels
        ])
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT OR REPLACE INTO dimension_registry
                (dimension_name, display_name, description, dimension_type, entity,
                 field_name, levels_json, cardinality, format, metadata_json,
                 created_at, updated_at)
                VALUES (:name, :display_name, :description, :type, :entity,
                        :field, :levels, :cardinality, :format, :metadata,
                        :created_at, :updated_at)
            """), {
                "name": dimension.name,
                "display_name": dimension.display_name,
                "description": dimension.description or "",
                "type": dimension.dimension_type.value,
                "entity": dimension.entity,
                "field": dimension.field,
                "levels": levels_json,
                "cardinality": dimension.cardinality,
                "format": dimension.format or "",
                "metadata": json.dumps(dimension.metadata),
                "created_at": now,
                "updated_at": now,
            })








