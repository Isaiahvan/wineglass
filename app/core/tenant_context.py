"""Tenant context management for multi-tenancy."""
import streamlit as st
from typing import Optional
from app.auth.session_manager import get_current_user, get_current_organization_id

class TenantContext:
    """Manages the current tenant (organization) context."""
    
    @staticmethod
    def get_current_organization_id() -> Optional[str]:
        """Get the current organization ID from session."""
        user = get_current_user()
        if user:
            return user.get("organization_id")
        return None
    
    @staticmethod
    def get_current_user_id() -> Optional[str]:
        """Get the current user ID from session."""
        user = get_current_user()
        if user:
            return user.get("user_id")
        return None
    
    @staticmethod
    def get_current_user_role() -> Optional[str]:
        """Get the current user's role."""
        user = get_current_user()
        if user:
            return user.get("role")
        return None
    
    @staticmethod
    def get_current_plan_tier() -> Optional[str]:
        """Get the current organization's plan tier."""
        user = get_current_user()
        if user:
            return user.get("plan_tier")
        return None
    
    @staticmethod
    def require_organization() -> str:
        """Require an organization ID, raise error if not found."""
        org_id = TenantContext.get_current_organization_id()
        if not org_id:
            raise ValueError("No organization context found. User must be authenticated.")
        return org_id
    
    @staticmethod
    def require_role(min_role: str) -> bool:
        """Check if user has required role."""
        user_role = TenantContext.get_current_user_role()
        if not user_role:
            return False
        
        # Role hierarchy (higher number = more permissions)
        role_hierarchy = {
            "viewer": 1,
            "analyst": 2,
            "ops": 3,
            "finance": 4,
            "admin": 5,
            "owner": 6,
        }
        
        user_level = role_hierarchy.get(user_role.lower(), 0)
        min_level = role_hierarchy.get(min_role.lower(), 0)
        
        return user_level >= min_level


