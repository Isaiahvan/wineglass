"""Entity registry for managing entity metadata and relationships."""

from typing import Dict, List, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import json
from datetime import datetime

from .entities import Entity, EntityCatalog, get_catalog


class EntityRegistry:
    """Manages entity registry in database and provides discovery APIs."""
    
    def __init__(self):
        self.catalog = get_catalog()
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_registry_tables()
    
    def _ensure_registry_tables(self):
        """Ensure registry tables exist in database."""
        with self.engine.begin() as conn:
            # Entity registry table
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS entity_registry (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_name TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    table_name TEXT NOT NULL,
                    description TEXT,
                    schema_json TEXT,
                    source_connectors TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """))
            
            # Entity field registry
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS entity_fields (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    entity_name TEXT NOT NULL,
                    field_name TEXT NOT NULL,
                    field_type TEXT NOT NULL,
                    display_name TEXT,
                    description TEXT,
                    nullable INTEGER DEFAULT 1,
                    primary_key INTEGER DEFAULT 0,
                    foreign_key TEXT,
                    indexed INTEGER DEFAULT 0,
                    source_field TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(entity_name) REFERENCES entity_registry(entity_name),
                    UNIQUE(entity_name, field_name)
                )
            """))
            
            # Entity relationships
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS entity_relationships (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_entity TEXT NOT NULL,
                    target_entity TEXT NOT NULL,
                    relationship_type TEXT NOT NULL,
                    foreign_key_field TEXT NOT NULL,
                    description TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(source_entity) REFERENCES entity_registry(entity_name),
                    FOREIGN KEY(target_entity) REFERENCES entity_registry(entity_name)
                )
            """))
            
            # Create indexes
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_entity_fields_entity 
                ON entity_fields(entity_name)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_entity_relationships_source 
                ON entity_relationships(source_entity)
            """))
    
    def sync_catalog_to_db(self):
        """Synchronize in-memory catalog to database."""
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            for entity in self.catalog.list_all():
                # Upsert entity
                schema_json = json.dumps({
                    "fields": [
                        {
                            "name": f.name,
                            "type": f.field_type.value,
                            "nullable": f.nullable,
                            "primary_key": f.primary_key,
                            "foreign_key": f.foreign_key,
                            "indexed": f.indexed,
                            "display_name": f.display_name,
                            "source_field": f.source_field,
                        }
                        for f in entity.fields
                    ],
                    "relationships": [
                        {
                            "target_entity": r.target_entity,
                            "relationship_type": r.relationship_type,
                            "foreign_key_field": r.foreign_key_field,
                        }
                        for r in entity.relationships
                    ]
                })
                
                conn.execute(text("""
                    INSERT OR REPLACE INTO entity_registry 
                    (entity_name, display_name, entity_type, table_name, description, 
                     schema_json, source_connectors, created_at, updated_at)
                    VALUES (:name, :display_name, :type, :table_name, :description,
                            :schema_json, :sources, :created_at, :updated_at)
                """), {
                    "name": entity.name,
                    "display_name": entity.display_name,
                    "type": entity.entity_type.value,
                    "table_name": entity.table_name,
                    "description": entity.description or "",
                    "schema_json": schema_json,
                    "sources": json.dumps(entity.source_connectors),
                    "created_at": now,
                    "updated_at": now,
                })
                
                # Upsert fields
                for field in entity.fields:
                    conn.execute(text("""
                        INSERT OR REPLACE INTO entity_fields
                        (entity_name, field_name, field_type, display_name, description,
                         nullable, primary_key, foreign_key, indexed, source_field, created_at)
                        VALUES (:entity_name, :field_name, :field_type, :display_name, :description,
                                :nullable, :primary_key, :foreign_key, :indexed, :source_field, :created_at)
                    """), {
                        "entity_name": entity.name,
                        "field_name": field.name,
                        "field_type": field.field_type.value,
                        "display_name": field.display_name,
                        "description": field.description or "",
                        "nullable": 1 if field.nullable else 0,
                        "primary_key": 1 if field.primary_key else 0,
                        "foreign_key": field.foreign_key or "",
                        "indexed": 1 if field.indexed else 0,
                        "source_field": field.source_field or "",
                        "created_at": now,
                    })
                
                # Upsert relationships
                for rel in entity.relationships:
                    conn.execute(text("""
                        INSERT OR REPLACE INTO entity_relationships
                        (source_entity, target_entity, relationship_type, foreign_key_field, 
                         description, created_at)
                        VALUES (:source, :target, :type, :fk_field, :description, :created_at)
                    """), {
                        "source": entity.name,
                        "target": rel.target_entity,
                        "type": rel.relationship_type,
                        "fk_field": rel.foreign_key_field,
                        "description": rel.description or "",
                        "created_at": now,
                    })
    
    def discover_entities_from_db(self) -> List[Dict]:
        """Discover entities from database schema."""
        entities = []
        
        with self.engine.begin() as conn:
            # Get all tables
            result = conn.execute(text("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """))
            
            for row in result:
                table_name = row[0]
                # Get table schema
                schema_result = conn.execute(text(f"PRAGMA table_info({table_name})"))
                columns = []
                for col in schema_result:
                    columns.append({
                        "name": col[1],
                        "type": col[2],
                        "nullable": not col[3],
                        "primary_key": col[5] == 1,
                    })
                
                entities.append({
                    "table_name": table_name,
                    "columns": columns,
                })
        
        return entities
    
    def get_entity_metadata(self, entity_name: str) -> Optional[Dict]:
        """Get entity metadata from database."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT entity_name, display_name, entity_type, table_name, description,
                       schema_json, source_connectors, updated_at
                FROM entity_registry
                WHERE entity_name = :name
            """), {"name": entity_name})
            
            row = result.fetchone()
            if not row:
                return None
            
            return {
                "entity_name": row[0],
                "display_name": row[1],
                "entity_type": row[2],
                "table_name": row[3],
                "description": row[4],
                "schema": json.loads(row[5]) if row[5] else {},
                "source_connectors": json.loads(row[6]) if row[6] else [],
                "updated_at": row[7],
            }
    
    def list_registered_entities(self) -> List[str]:
        """List all registered entity names."""
        with self.engine.begin() as conn:
            result = conn.execute(text("SELECT entity_name FROM entity_registry ORDER BY entity_name"))
            return [row[0] for row in result]
    
    def validate_entity_exists(self, entity_name: str) -> bool:
        """Check if entity exists in registry."""
        entity = self.catalog.get(entity_name)
        if entity:
            return True
        
        # Check database
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT COUNT(*) FROM entity_registry WHERE entity_name = :name
            """), {"name": entity_name})
            return result.scalar_one() > 0








