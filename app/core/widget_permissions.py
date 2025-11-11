"""Widget permissions system for role-based access control."""

from typing import Dict, List, Optional, Set
from enum import Enum
from dataclasses import dataclass, field
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os
import json
from datetime import datetime


class UserRole(Enum):
    """User role enumeration."""
    OWNER = "owner"
    ADMIN = "admin"
    FINANCE = "finance"
    OPS = "ops"
    ANALYST = "analyst"
    VIEWER = "viewer"
    
    def __lt__(self, other):
        """Define role hierarchy for comparison."""
        hierarchy = {
            UserRole.VIEWER: 1,
            UserRole.ANALYST: 2,
            UserRole.OPS: 3,
            UserRole.FINANCE: 4,
            UserRole.ADMIN: 5,
            UserRole.OWNER: 6,
        }
        return hierarchy.get(self, 0) < hierarchy.get(other, 0)


@dataclass
class WidgetPermission:
    """Permission definition for a widget."""
    widget_id: str
    allowed_roles: List[UserRole] = field(default_factory=list)
    min_role: Optional[UserRole] = None
    denied_roles: List[UserRole] = field(default_factory=list)
    requires_field_access: List[str] = field(default_factory=list)  # Fields that must be accessible
    
    def is_allowed(self, user_role: UserRole) -> bool:
        """Check if user role is allowed."""
        # Check explicit denial
        if user_role in self.denied_roles:
            return False
        
        # Check explicit allow list
        if self.allowed_roles:
            return user_role in self.allowed_roles
        
        # Check minimum role requirement
        if self.min_role:
            return user_role >= self.min_role
        
        # Default: allow all
        return True


class WidgetPermissionsManager:
    """Manages widget permissions."""
    
    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_permissions_tables()
        self._permissions_cache: Dict[str, WidgetPermission] = {}
    
    def _ensure_permissions_tables(self):
        """Ensure permissions tables exist."""
        with self.engine.begin() as conn:
            # Widget permissions table
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS widget_permissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    widget_id TEXT UNIQUE NOT NULL,
                    allowed_roles TEXT,
                    min_role TEXT,
                    denied_roles TEXT,
                    requires_field_access TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """))
            
            # User roles table (for future use)
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS user_roles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(user_id)
                )
            """))
            
            # Create indexes
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_widget_permissions_widget 
                ON widget_permissions(widget_id)
            """))
    
    def set_permission(self, permission: WidgetPermission):
        """Set permission for a widget."""
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT OR REPLACE INTO widget_permissions
                (widget_id, allowed_roles, min_role, denied_roles, requires_field_access,
                 created_at, updated_at)
                VALUES (:widget_id, :allowed_roles, :min_role, :denied_roles, :requires_fields,
                        :created_at, :updated_at)
            """), {
                "widget_id": permission.widget_id,
                "allowed_roles": json.dumps([r.value for r in permission.allowed_roles]),
                "min_role": permission.min_role.value if permission.min_role else None,
                "denied_roles": json.dumps([r.value for r in permission.denied_roles]),
                "requires_fields": json.dumps(permission.requires_field_access),
                "created_at": now,
                "updated_at": now,
            })
        
        # Update cache
        self._permissions_cache[permission.widget_id] = permission
    
    def get_permission(self, widget_id: str) -> Optional[WidgetPermission]:
        """Get permission for a widget."""
        # Check cache first
        if widget_id in self._permissions_cache:
            return self._permissions_cache[widget_id]
        
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT widget_id, allowed_roles, min_role, denied_roles, requires_field_access
                FROM widget_permissions
                WHERE widget_id = :widget_id
            """), {"widget_id": widget_id})
            
            row = result.fetchone()
            if not row:
                return None
            
            permission = WidgetPermission(
                widget_id=row[0],
                allowed_roles=[UserRole(r) for r in json.loads(row[1])] if row[1] else [],
                min_role=UserRole(row[2]) if row[2] else None,
                denied_roles=[UserRole(r) for r in json.loads(row[3])] if row[3] else [],
                requires_field_access=json.loads(row[4]) if row[4] else [],
            )
            
            # Cache it
            self._permissions_cache[widget_id] = permission
            return permission
    
    def can_access_widget(self, widget_id: str, user_role: UserRole) -> bool:
        """Check if user can access widget."""
        permission = self.get_permission(widget_id)
        if not permission:
            # No permission set = allow by default
            return True
        
        return permission.is_allowed(user_role)
    
    def filter_widgets_by_role(self, widget_ids: List[str], user_role: UserRole) -> List[str]:
        """Filter widget IDs by user role."""
        accessible = []
        for widget_id in widget_ids:
            if self.can_access_widget(widget_id, user_role):
                accessible.append(widget_id)
        return accessible
    
    def set_user_role(self, user_id: str, role: UserRole):
        """Set role for a user."""
        now = datetime.utcnow().isoformat()
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT OR REPLACE INTO user_roles (user_id, role, created_at)
                VALUES (:user_id, :role, :created_at)
            """), {
                "user_id": user_id,
                "role": role.value,
                "created_at": now,
            })
    
    def get_user_role(self, user_id: str) -> Optional[UserRole]:
        """Get role for a user."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT role FROM user_roles WHERE user_id = :user_id
            """), {"user_id": user_id})
            
            row = result.fetchone()
            if not row:
                return None
            
            return UserRole(row[0])
    
    def initialize_default_permissions(self):
        """Initialize default permissions for finance/admin-only widgets."""
        # Finance-only widgets (cost, COGS, margin)
        finance_metrics = [
            "margin",
            "cogs",
            "cost",
        ]
        
        for metric in finance_metrics:
            # Widgets with these metrics should be finance/admin only
            # This is a placeholder - in practice, you'd match widget_ids
            pass
        
        # Admin-only widgets
        admin_widgets = [
            "widget_admin_settings",
            "widget_system_config",
        ]
        
        for widget_id in admin_widgets:
            permission = WidgetPermission(
                widget_id=widget_id,
                min_role=UserRole.ADMIN,
            )
            self.set_permission(permission)


# Global instance
_permissions_manager_instance: Optional[WidgetPermissionsManager] = None


def get_permissions_manager() -> WidgetPermissionsManager:
    """Get the global permissions manager instance."""
    global _permissions_manager_instance
    if _permissions_manager_instance is None:
        _permissions_manager_instance = WidgetPermissionsManager()
        _permissions_manager_instance.initialize_default_permissions()
    return _permissions_manager_instance








