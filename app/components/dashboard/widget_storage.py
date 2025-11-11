"""Widget storage for persistent widget configuration."""

from typing import List, Dict, Any, Optional
from datetime import datetime
import json
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
from .widget_registry import WidgetConfig, WidgetType


class WidgetStorage:
    """Manages persistent storage of widgets in the database."""
    
    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_table_exists()
    
    def _ensure_table_exists(self):
        """Ensure widgets table exists."""
        try:
            with self.engine.begin() as conn:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS widgets (
                        widget_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        widget_type TEXT NOT NULL,
                        data_source TEXT NOT NULL,
                        config_json TEXT NOT NULL,
                        width INTEGER DEFAULT 1,
                        height INTEGER DEFAULT 1,
                        visible INTEGER DEFAULT 1,
                        position_json TEXT,
                        widget_category TEXT,
                        metric_type TEXT,
                        display_format TEXT,
                        filters_json TEXT,
                        flex_grow INTEGER,
                        flex_shrink INTEGER,
                        min_width INTEGER,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                """))
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_widgets_name 
                    ON widgets(name)
                """))
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_widgets_category 
                    ON widgets(widget_category)
                """))
        except OperationalError:
            pass  # Table already exists
    
    def save_widget(self, widget: WidgetConfig) -> bool:
        """Save a widget to the database."""
        now = datetime.now().isoformat()
        
        widget_dict = widget.to_dict()
        
        try:
            with self.engine.begin() as conn:
                conn.execute(text("""
                    INSERT OR REPLACE INTO widgets (
                        widget_id, name, widget_type, data_source, config_json,
                        width, height, visible, position_json,
                        widget_category, metric_type, display_format, filters_json,
                        flex_grow, flex_shrink, min_width,
                        created_at, updated_at
                    ) VALUES (
                        :widget_id, :name, :widget_type, :data_source, :config_json,
                        :width, :height, :visible, :position_json,
                        :widget_category, :metric_type, :display_format, :filters_json,
                        :flex_grow, :flex_shrink, :min_width,
                        :created_at, :updated_at
                    )
                """), {
                    "widget_id": widget.widget_id,
                    "name": widget.name,
                    "widget_type": widget.widget_type.value,
                    "data_source": widget.data_source,
                    "config_json": json.dumps(widget.config),
                    "width": widget.width,
                    "height": widget.height,
                    "visible": 1 if widget.visible else 0,
                    "position_json": json.dumps(widget.position) if widget.position else None,
                    "widget_category": widget.widget_category,
                    "metric_type": widget.metric_type,
                    "display_format": widget.display_format,
                    "filters_json": json.dumps(widget.filters) if widget.filters else None,
                    "flex_grow": widget.flex_grow,
                    "flex_shrink": widget.flex_shrink,
                    "min_width": widget.min_width,
                    "created_at": now,
                    "updated_at": now,
                })
            return True
        except Exception as e:
            print(f"Error saving widget: {e}")
            return False
    
    def get_widget(self, widget_id: str) -> Optional[WidgetConfig]:
        """Get a widget from the database."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(
                    text("""
                        SELECT widget_id, name, widget_type, data_source, config_json,
                               width, height, visible, position_json,
                               widget_category, metric_type, display_format, filters_json,
                               flex_grow, flex_shrink, min_width
                        FROM widgets
                        WHERE widget_id = :widget_id
                    """),
                    {"widget_id": widget_id}
                )
                
                row = result.fetchone()
                if not row:
                    return None
                
                return self._row_to_widget_config(row)
        except Exception as e:
            print(f"Error getting widget: {e}")
            return None
    
    def list_widgets(self, category: Optional[str] = None) -> List[WidgetConfig]:
        """List all widgets, optionally filtered by category."""
        try:
            with self.engine.begin() as conn:
                if category:
                    result = conn.execute(
                        text("""
                            SELECT widget_id, name, widget_type, data_source, config_json,
                                   width, height, visible, position_json,
                                   widget_category, metric_type, display_format, filters_json,
                                   flex_grow, flex_shrink, min_width
                            FROM widgets
                            WHERE widget_category = :category
                            ORDER BY name
                        """),
                        {"category": category}
                    )
                else:
                    result = conn.execute(text("""
                        SELECT widget_id, name, widget_type, data_source, config_json,
                               width, height, visible, position_json,
                               widget_category, metric_type, display_format, filters_json,
                               flex_grow, flex_shrink, min_width
                        FROM widgets
                        ORDER BY name
                    """))
                
                widgets = []
                for row in result:
                    widget = self._row_to_widget_config(row)
                    if widget:
                        widgets.append(widget)
                
                return widgets
        except Exception as e:
            print(f"Error listing widgets: {e}")
            return []
    
    def delete_widget(self, widget_id: str) -> bool:
        """Delete a widget from the database."""
        try:
            with self.engine.begin() as conn:
                conn.execute(
                    text("DELETE FROM widgets WHERE widget_id = :widget_id"),
                    {"widget_id": widget_id}
                )
            return True
        except Exception as e:
            print(f"Error deleting widget: {e}")
            return False
    
    def _row_to_widget_config(self, row) -> Optional[WidgetConfig]:
        """Convert database row to WidgetConfig."""
        try:
            widget_dict = {
                "widget_id": row[0],
                "name": row[1],
                "widget_type": row[2],
                "data_source": row[3],
                "config": json.loads(row[4]) if row[4] else {},
                "width": row[5] or 1,
                "height": row[6] or 1,
                "visible": bool(row[7]) if row[7] is not None else True,
                "position": json.loads(row[8]) if row[8] else {"row": 0, "col": 0},
                "widget_category": row[9],
                "metric_type": row[10],
                "display_format": row[11],
                "filters": json.loads(row[12]) if row[12] else {},
                "flex_grow": row[13],
                "flex_shrink": row[14],
                "min_width": row[15],
            }
            
            return WidgetConfig.from_dict(widget_dict)
        except Exception as e:
            print(f"Error converting row to widget config: {e}")
            return None


# Global instance
_widget_storage_instance = None


def get_widget_storage() -> WidgetStorage:
    """Get the global widget storage instance."""
    global _widget_storage_instance
    if _widget_storage_instance is None:
        _widget_storage_instance = WidgetStorage()
    return _widget_storage_instance
