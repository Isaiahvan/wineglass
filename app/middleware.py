"""Middleware for authentication and tenant context."""
import streamlit as st
from app.auth.session_manager import (
    is_authenticated,
    require_auth,
    get_current_user,
    verify_user_token,
)
from app.core.tenant_context import TenantContext
import logging

logger = logging.getLogger(__name__)


def setup_auth_middleware():
    """Setup authentication middleware - check session and validate token."""
    # Allow access to public pages without authentication
    current_path = str(st.query_params.get("page", "")).lower()
    if any(public in current_path for public in ("login", "register", "pricing")):
        return
    
    # Check if we're on a login/register page by checking the page path
    try:
        # In Streamlit, we can check the page by looking at the session state
        if hasattr(st, '_session_state'):
            # This is a workaround - in production, you'd check the actual page route
            pass
    except:
        pass
    
    if "auth_token" not in st.session_state or not st.session_state.auth_token:
        try:
            cookie_token = st.session_state.get("_wg_auth_cookie")
        except Exception:
            cookie_token = None
        if cookie_token:
            st.session_state.auth_token = cookie_token

    # Check if user has a token in session state
    if "auth_token" in st.session_state and st.session_state.auth_token:
        # Verify token is still valid
        session_data = verify_user_token(st.session_state.auth_token)
        if session_data:
            # Update user data in session state
            st.session_state.user = {
                "user_id": session_data["user_id"],
                "email": session_data["email"],
                "organization_id": session_data["organization_id"],
                "organization_name": session_data.get("organization_name", ""),
                "role": session_data["role"],
                "plan_tier": session_data.get("plan_tier", "free"),
            }
            return
        else:
            # Token is invalid, clear session
            logger.warning("Invalid or expired token, clearing session")
            if "user" in st.session_state:
                del st.session_state.user
            if "auth_token" in st.session_state:
                del st.session_state.auth_token
            try:
                st.experimental_delete_cookie("wg_auth_token")
            except Exception as e:
                logger.warning(f"Could not delete auth cookie: {e}")
    
    # If not authenticated, require auth (will redirect to login)
    if not is_authenticated():
        require_auth()
        # Redirect to login page
        st.switch_page("pages/login.py")


def redirect_authenticated_user(destination: str = "main.py") -> None:
    """Redirect authenticated users away from public-only pages."""
    if is_authenticated():
        st.switch_page(destination)
        st.stop()


def require_authentication():
    """Decorator/function to require authentication on a page."""
    setup_auth_middleware()
    
    if not is_authenticated():
        st.error("Please log in to access this page.")
        if st.button("Go to Login"):
            st.switch_page("pages/login.py")
        st.stop()

