"""Widget JSON schema definitions and validation."""

from typing import Dict, List, Any, Optional
import json
from enum import Enum
from dataclasses import dataclass, asdict

from app.components.dashboard.widget_registry import WidgetType


class WidgetSchemaVersion(Enum):
    """Widget schema version."""
    V1 = "1.0"
    V2 = "2.0"  # Enhanced schema with metrics/dimensions


@dataclass
class WidgetSchema:
    """JSON schema definition for widgets."""
    
    version: str = "2.0"
    schema: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.schema is None:
            self.schema = self._build_schema()
    
    def _build_schema(self) -> Dict[str, Any]:
        """Build JSON schema for widget definitions."""
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "required": ["widget_id", "name", "widget_type", "data_source"],
            "properties": {
                "widget_id": {
                    "type": "string",
                    "description": "Unique identifier for the widget",
                    "pattern": "^[a-z0-9_]+$"
                },
                "name": {
                    "type": "string",
                    "description": "Display name for the widget",
                    "minLength": 1,
                    "maxLength": 100
                },
                "widget_type": {
                    "type": "string",
                    "enum": [wt.value for wt in WidgetType],
                    "description": "Type of widget"
                },
                "data_source": {
                    "type": "string",
                    "description": "Data source identifier or metric name"
                },
                "config": {
                    "type": "object",
                    "description": "Widget-specific configuration",
                    "properties": {
                        "metric": {
                            "type": "string",
                            "description": "Metric name from metric registry"
                        },
                        "dimensions": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Dimension names from dimension registry"
                        },
                        "chart_type": {
                            "type": "string",
                            "enum": ["bar", "line", "pie", "area", "scatter"],
                            "description": "Chart type (for chart widgets)"
                        },
                        "x": {
                            "type": "string",
                            "description": "X-axis field or dimension"
                        },
                        "y": {
                            "type": "string",
                            "description": "Y-axis field or metric"
                        },
                        "columns": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Columns to display (for table widgets)"
                        },
                        "format": {
                            "type": "string",
                            "enum": ["number", "currency", "percentage", "decimal", "integer"],
                            "description": "Number format"
                        },
                        "limit": {
                            "type": "integer",
                            "minimum": 1,
                            "description": "Limit number of results"
                        },
                        "sort_by": {
                            "type": "string",
                            "description": "Field to sort by"
                        },
                        "sort_order": {
                            "type": "string",
                            "enum": ["asc", "desc"],
                            "description": "Sort order"
                        },
                    },
                    "additionalProperties": True
                },
                "width": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 12,
                    "default": 1,
                    "description": "Widget width in columns (1-12)"
                },
                "height": {
                    "type": "integer",
                    "minimum": 1,
                    "default": 1,
                    "description": "Widget height multiplier"
                },
                "visible": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether widget is visible"
                },
                "position": {
                    "type": "object",
                    "properties": {
                        "row": {"type": "integer", "minimum": 0},
                        "col": {"type": "integer", "minimum": 0}
                    },
                    "description": "Widget position"
                },
                "widget_category": {
                    "type": "string",
                    "enum": ["sales", "customers", "products", "financial", "operational"],
                    "description": "Widget category"
                },
                "metric_type": {
                    "type": "string",
                    "description": "Legacy metric type (for backward compatibility)"
                },
                "display_format": {
                    "type": "string",
                    "enum": ["kpi", "bar", "line", "pie", "table", "leaderboard", "cohort", "churn"],
                    "description": "Display format"
                },
                "filters": {
                    "type": "object",
                    "description": "Widget-specific filters",
                    "additionalProperties": True
                },
                "flex_grow": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Flexbox grow factor"
                },
                "flex_shrink": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Flexbox shrink factor"
                },
                "min_width": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 12,
                    "description": "Minimum width in columns"
                },
                "permissions": {
                    "type": "object",
                    "properties": {
                        "roles": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Roles that can access this widget"
                        },
                        "min_role": {
                            "type": "string",
                            "description": "Minimum role required"
                        }
                    },
                    "description": "Widget permissions"
                },
                "version": {
                    "type": "string",
                    "description": "Widget schema version"
                },
                "metadata": {
                    "type": "object",
                    "description": "Additional metadata",
                    "additionalProperties": True
                }
            },
            "additionalProperties": False
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert schema to dictionary."""
        return self.schema
    
    def validate(self, widget_data: Dict[str, Any]) -> tuple[bool, List[str]]:
        """Validate widget data against schema.
        
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []
        
        # Basic validation
        required_fields = ["widget_id", "name", "widget_type", "data_source"]
        for field in required_fields:
            if field not in widget_data:
                errors.append(f"Missing required field: {field}")
        
        # Type validation
        if "widget_type" in widget_data:
            valid_types = [wt.value for wt in WidgetType]
            if widget_data["widget_type"] not in valid_types:
                errors.append(f"Invalid widget_type: {widget_data['widget_type']}. Must be one of {valid_types}")
        
        # Width validation
        if "width" in widget_data:
            width = widget_data["width"]
            if not isinstance(width, int) or width < 1 or width > 12:
                errors.append(f"Invalid width: {width}. Must be integer between 1 and 12")
        
        # Height validation
        if "height" in widget_data:
            height = widget_data["height"]
            if not isinstance(height, int) or height < 1:
                errors.append(f"Invalid height: {height}. Must be integer >= 1")
        
        # Config validation
        if "config" in widget_data:
            config = widget_data["config"]
            if not isinstance(config, dict):
                errors.append("config must be a dictionary")
            else:
                # Validate chart_type
                if "chart_type" in config:
                    valid_chart_types = ["bar", "line", "pie", "area", "scatter"]
                    if config["chart_type"] not in valid_chart_types:
                        errors.append(f"Invalid chart_type: {config['chart_type']}")
                
                # Validate format
                if "format" in config:
                    valid_formats = ["number", "currency", "percentage", "decimal", "integer"]
                    if config["format"] not in valid_formats:
                        errors.append(f"Invalid format: {config['format']}")
        
        # Position validation
        if "position" in widget_data:
            position = widget_data["position"]
            if not isinstance(position, dict):
                errors.append("position must be a dictionary")
            else:
                if "row" in position and (not isinstance(position["row"], int) or position["row"] < 0):
                    errors.append("position.row must be non-negative integer")
                if "col" in position and (not isinstance(position["col"], int) or position["col"] < 0):
                    errors.append("position.col must be non-negative integer")
        
        return len(errors) == 0, errors


class WidgetValidator:
    """Validates widget definitions against schema."""
    
    def __init__(self, schema_version: WidgetSchemaVersion = WidgetSchemaVersion.V2):
        self.schema = WidgetSchema(version=schema_version.value)
    
    def validate(self, widget_data: Dict[str, Any]) -> tuple[bool, List[str]]:
        """Validate widget data.
        
        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        return self.schema.validate(widget_data)
    
    def validate_widget_config(self, widget_config: Any) -> tuple[bool, List[str]]:
        """Validate WidgetConfig object."""
        if hasattr(widget_config, 'to_dict'):
            widget_data = widget_config.to_dict()
        else:
            widget_data = widget_config
        
        return self.validate(widget_data)
    
    def get_schema(self) -> Dict[str, Any]:
        """Get the JSON schema."""
        return self.schema.to_dict()


# Global validator instance
_validator_instance: Optional[WidgetValidator] = None


def get_widget_validator() -> WidgetValidator:
    """Get the global widget validator instance."""
    global _validator_instance
    if _validator_instance is None:
        _validator_instance = WidgetValidator()
    return _validator_instance








