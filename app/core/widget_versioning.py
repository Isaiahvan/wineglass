"""Widget versioning system for managing widget schema evolution."""

from typing import Dict, List, Any, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import json
from datetime import datetime

from app.core.widget_schema import WidgetSchemaVersion


class WidgetVersion:
    """Widget version information."""
    
    def __init__(
        self,
        widget_id: str,
        version: str,
        schema_version: str,
        definition: Dict[str, Any],
        created_at: str,
        migrated_from: Optional[str] = None,
    ):
        self.widget_id = widget_id
        self.version = version
        self.schema_version = schema_version
        self.definition = definition
        self.created_at = created_at
        self.migrated_from = migrated_from


class WidgetVersionManager:
    """Manages widget versions and migrations."""
    
    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_version_tables()
    
    def _ensure_version_tables(self):
        """Ensure version tables exist."""
        with self.engine.begin() as conn:
            # Widget versions table
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS widget_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    widget_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    schema_version TEXT NOT NULL,
                    definition_json TEXT NOT NULL,
                    migrated_from TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(widget_id, version)
                )
            """))
            
            # Widget version history
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS widget_version_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    widget_id TEXT NOT NULL,
                    from_version TEXT,
                    to_version TEXT,
                    migration_sql TEXT,
                    created_at TEXT NOT NULL
                )
            """))
            
            # Create indexes
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_widget_versions_widget 
                ON widget_versions(widget_id)
            """))
    
    def create_version(
        self,
        widget_id: str,
        definition: Dict[str, Any],
        version: Optional[str] = None,
        schema_version: Optional[str] = None,
    ) -> WidgetVersion:
        """Create a new version of a widget."""
        if version is None:
            # Auto-increment version
            existing_versions = self.get_versions(widget_id)
            if existing_versions:
                latest = max(existing_versions, key=lambda v: v.version)
                # Simple increment - in production, use semantic versioning
                version = str(float(latest.version) + 0.1)
            else:
                version = "1.0"
        
        if schema_version is None:
            schema_version = WidgetSchemaVersion.V2.value
        
        now = datetime.utcnow().isoformat()
        
        widget_version = WidgetVersion(
            widget_id=widget_id,
            version=version,
            schema_version=schema_version,
            definition=definition,
            created_at=now,
        )
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO widget_versions
                (widget_id, version, schema_version, definition_json, created_at)
                VALUES (:widget_id, :version, :schema_version, :definition, :created_at)
            """), {
                "widget_id": widget_id,
                "version": version,
                "schema_version": schema_version,
                "definition": json.dumps(definition),
                "created_at": now,
            })
        
        return widget_version
    
    def get_versions(self, widget_id: str) -> List[WidgetVersion]:
        """Get all versions for a widget."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT widget_id, version, schema_version, definition_json, 
                       migrated_from, created_at
                FROM widget_versions
                WHERE widget_id = :widget_id
                ORDER BY version DESC
            """), {"widget_id": widget_id})
            
            versions = []
            for row in result:
                versions.append(WidgetVersion(
                    widget_id=row[0],
                    version=row[1],
                    schema_version=row[2],
                    definition=json.loads(row[3]),
                    created_at=row[5],
                    migrated_from=row[4],
                ))
            
            return versions
    
    def get_latest_version(self, widget_id: str) -> Optional[WidgetVersion]:
        """Get the latest version of a widget."""
        versions = self.get_versions(widget_id)
        if not versions:
            return None
        return versions[0]  # Already sorted DESC
    
    def migrate_widget(
        self,
        widget_id: str,
        from_version: str,
        to_version: str,
        migration_script: Optional[str] = None,
    ):
        """Record a widget migration."""
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO widget_version_history
                (widget_id, from_version, to_version, migration_sql, created_at)
                VALUES (:widget_id, :from_version, :to_version, :migration, :created_at)
            """), {
                "widget_id": widget_id,
                "from_version": from_version,
                "to_version": to_version,
                "migration": migration_script or "",
                "created_at": now,
            })
    
    def get_migration_history(self, widget_id: str) -> List[Dict[str, Any]]:
        """Get migration history for a widget."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT from_version, to_version, migration_sql, created_at
                FROM widget_version_history
                WHERE widget_id = :widget_id
                ORDER BY created_at DESC
            """), {"widget_id": widget_id})
            
            history = []
            for row in result:
                history.append({
                    "from_version": row[0],
                    "to_version": row[1],
                    "migration_sql": row[2],
                    "created_at": row[3],
                })
            
            return history
    
    def migrate_definition_to_schema(
        self,
        definition: Dict[str, Any],
        target_schema_version: str,
    ) -> Dict[str, Any]:
        """Migrate widget definition to target schema version."""
        current_version = definition.get("version", WidgetSchemaVersion.V1.value)
        
        if current_version == target_schema_version:
            return definition
        
        migrated = definition.copy()
        
        # Migration from V1 to V2
        if current_version == WidgetSchemaVersion.V1.value and target_schema_version == WidgetSchemaVersion.V2.value:
            # V2 adds metrics/dimensions support
            if "data_source" in migrated:
                # Check if data_source is a metric name
                # In V2, metrics should be in config.metrics
                if migrated["data_source"] not in ["kpis_summary", "wine_aov"]:
                    # Assume it's a metric name
                    if "config" not in migrated:
                        migrated["config"] = {}
                    if "metrics" not in migrated["config"]:
                        migrated["config"]["metrics"] = [migrated["data_source"]]
            
            migrated["version"] = WidgetSchemaVersion.V2.value
        
        return migrated


# Global instance
_version_manager_instance: Optional[WidgetVersionManager] = None


def get_version_manager() -> WidgetVersionManager:
    """Get the global version manager instance."""
    global _version_manager_instance
    if _version_manager_instance is None:
        _version_manager_instance = WidgetVersionManager()
    return _version_manager_instance








