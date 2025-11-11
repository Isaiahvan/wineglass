"""Views manager for dashboard configurations."""

import streamlit as st
from typing import List, Dict, Any, Optional
from datetime import datetime
import json
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os


class DashboardViewsManager:
    """Manages saved dashboard views."""
    
    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_table_exists()
    
    def _ensure_table_exists(self):
        """Ensure dashboard_views table exists."""
        try:
            with self.engine.begin() as conn:
                conn.execute(text("""
                    CREATE TABLE IF NOT EXISTS dashboard_views (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        description TEXT,
                        layout_json TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                """))
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_dashboard_views_name 
                    ON dashboard_views(name)
                """))
        except OperationalError:
            pass  # Table already exists
    
    def save_view(self, name: str, layout: List[Dict[str, Any]], description: str = "") -> int:
        """Save a dashboard view."""
        now = datetime.now().isoformat()
        layout_json = json.dumps(layout)
        
        with self.engine.begin() as conn:
            # Check if view with this name already exists
            existing = conn.execute(
                text("SELECT id FROM dashboard_views WHERE name = :name"),
                {"name": name}
            ).scalar_one_or_none()
            
            if existing:
                # Update existing view
                conn.execute(
                    text("""
                        UPDATE dashboard_views
                        SET description = :description,
                            layout_json = :layout_json,
                            updated_at = :updated_at
                        WHERE id = :id
                    """),
                    {
                        "id": existing,
                        "description": description,
                        "layout_json": layout_json,
                        "updated_at": now
                    }
                )
                return existing
            else:
                # Create new view
                result = conn.execute(
                    text("""
                        INSERT INTO dashboard_views (name, description, layout_json, created_at, updated_at)
                        VALUES (:name, :description, :layout_json, :created_at, :updated_at)
                    """),
                    {
                        "name": name,
                        "description": description,
                        "layout_json": layout_json,
                        "created_at": now,
                        "updated_at": now
                    }
                )
                return result.lastrowid
    
    def load_view(self, view_id: int) -> Optional[Dict[str, Any]]:
        """Load a dashboard view by ID."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(
                    text("SELECT * FROM dashboard_views WHERE id = :id"),
                    {"id": view_id}
                ).mappings().first()
                
                if result:
                    view = dict(result)
                    view["layout"] = json.loads(view["layout_json"])
                    del view["layout_json"]
                    return view
                return None
        except Exception:
            return None
    
    def list_views(self) -> List[Dict[str, Any]]:
        """List all saved views."""
        try:
            with self.engine.begin() as conn:
                results = conn.execute(
                    text("""
                        SELECT id, name, description, created_at, updated_at
                        FROM dashboard_views
                        ORDER BY updated_at DESC
                    """)
                ).mappings().all()
                
                return [dict(r) for r in results]
        except OperationalError:
            return []
    
    def delete_view(self, view_id: int) -> bool:
        """Delete a dashboard view."""
        try:
            with self.engine.begin() as conn:
                conn.execute(
                    text("DELETE FROM dashboard_views WHERE id = :id"),
                    {"id": view_id}
                )
                return True
        except Exception:
            return False
    
    def get_prebuilt_templates(self) -> Dict[str, List[Dict[str, Any]]]:
        """Get pre-built dashboard templates."""
        templates = {
            "Sales Dashboard": [
                {"widget_id": "kpi_total_revenue", "width": 3, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "kpi_total_orders", "width": 3, "position": {"row": 0, "col": 3}, "visible": True},
                {"widget_id": "kpi_total_customers", "width": 3, "position": {"row": 0, "col": 6}, "visible": True},
                {"widget_id": "kpi_wine_aov", "width": 3, "position": {"row": 0, "col": 9}, "visible": True},
                {"widget_id": "chart_sales_by_day", "width": 6, "position": {"row": 1, "col": 0}, "visible": True},
                {"widget_id": "chart_sales_by_channel", "width": 6, "position": {"row": 1, "col": 6}, "visible": True},
                {"widget_id": "chart_sales_by_customer_type", "width": 12, "position": {"row": 2, "col": 0}, "visible": True},
            ],
            "Product Dashboard": [
                {"widget_id": "chart_sales_by_product", "width": 6, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "table_product_report", "width": 6, "position": {"row": 0, "col": 6}, "visible": True},
            ],
            "Customer Dashboard": [
                {"widget_id": "kpi_total_customers", "width": 4, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "kpi_wc_active_members", "width": 4, "position": {"row": 0, "col": 4}, "visible": True},
                {"widget_id": "kpi_wc_conversion_rate", "width": 4, "position": {"row": 0, "col": 8}, "visible": True},
                {"widget_id": "chart_sales_by_customer_type", "width": 12, "position": {"row": 1, "col": 0}, "visible": True},
            ],
            "Associate Dashboard": [
                {"widget_id": "chart_sales_by_associate", "width": 6, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "table_associate_report", "width": 6, "position": {"row": 0, "col": 6}, "visible": True},
            ],
            "Wine Club Dashboard": [
                {"widget_id": "kpi_wc_sales_ytd", "width": 3, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "kpi_wc_active_members", "width": 3, "position": {"row": 0, "col": 3}, "visible": True},
                {"widget_id": "kpi_wc_signups_ytd", "width": 3, "position": {"row": 0, "col": 6}, "visible": True},
                {"widget_id": "kpi_wc_wine_aov", "width": 3, "position": {"row": 0, "col": 9}, "visible": True},
                {"widget_id": "chart_wc_sales_by_month", "width": 12, "position": {"row": 1, "col": 0}, "visible": True},
                {"widget_id": "table_top_clubs", "width": 6, "position": {"row": 2, "col": 0}, "visible": True},
            ],
            "Tasting Room Dashboard": [
                {"widget_id": "kpi_tr_sales_mtd", "width": 2, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "kpi_tr_customers_mtd", "width": 2, "position": {"row": 0, "col": 2}, "visible": True},
                {"widget_id": "kpi_tr_wine_aov_mtd", "width": 2, "position": {"row": 0, "col": 4}, "visible": True},
                {"widget_id": "kpi_tr_bottles_mtd", "width": 2, "position": {"row": 0, "col": 6}, "visible": True},
                {"widget_id": "kpi_tr_sales_ytd", "width": 2, "position": {"row": 0, "col": 8}, "visible": True},
                {"widget_id": "chart_sales_by_day", "width": 12, "position": {"row": 1, "col": 0}, "visible": True},
            ],
            "DTC Dashboard": [
                {"widget_id": "kpi_dtc_sales_mtd", "width": 3, "position": {"row": 0, "col": 0}, "visible": True},
                {"widget_id": "kpi_dtc_customers_mtd", "width": 3, "position": {"row": 0, "col": 3}, "visible": True},
                {"widget_id": "kpi_dtc_orders_mtd", "width": 3, "position": {"row": 0, "col": 6}, "visible": True},
                {"widget_id": "kpi_dtc_aov", "width": 3, "position": {"row": 0, "col": 9}, "visible": True},
                {"widget_id": "chart_sales_by_channel", "width": 6, "position": {"row": 1, "col": 0}, "visible": True},
                {"widget_id": "chart_sales_by_day", "width": 6, "position": {"row": 1, "col": 6}, "visible": True},
            ],
        }
        
        return templates
    
    def get_template_names(self) -> List[str]:
        """Get list of available template names."""
        return list(self.get_prebuilt_templates().keys())
    
    def load_template(self, template_name: str) -> Optional[List[Dict[str, Any]]]:
        """Load a pre-built template."""
        templates = self.get_prebuilt_templates()
        return templates.get(template_name)

