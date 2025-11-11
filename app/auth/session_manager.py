"""Session management for user authentication."""
import streamlit as st
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import uuid
from sqlalchemy import create_engine, text
from app.db.database import create_db_engine
from app.core.security import generate_session_token
import logging

logger = logging.getLogger(__name__)


class SessionManager:
    """Manages user sessions in the database and Streamlit session state."""
    
    def __init__(self):
        self.engine = create_db_engine()
        self._ensure_sessions_table()
    
    def _ensure_sessions_table(self):
        """Ensure sessions table exists."""
        # Table should be created by schema, but we check anyway
        pass
    
    def create_session(self, user_id: str, expires_hours: int = 24 * 7) -> str:
        """Create a new session for a user."""
        import uuid
        token = generate_session_token()
        session_id = str(uuid.uuid4())
        expires_at = datetime.utcnow() + timedelta(hours=expires_hours)
        
        try:
            with self.engine.begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO sessions (id, user_id, token, expires_at)
                        VALUES (:id, :user_id, :token, :expires_at)
                    """),
                    {
                        "id": session_id,
                        "user_id": user_id,
                        "token": token,
                        "expires_at": expires_at.isoformat(),
                    }
                )
            return token
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            raise
    
    def get_session(self, token: str) -> Optional[Dict[str, Any]]:
        """Get session data by token."""
        try:
            from app.db.database import is_postgresql, get_database_url
            from datetime import datetime
            
            # First, get the session data
            with self.engine.connect() as conn:
                # Use database-agnostic date comparison
                if is_postgresql(get_database_url()):
                    date_compare = "s.expires_at > CURRENT_TIMESTAMP"
                    active_check = "u.is_active = true AND o.is_active = true"
                else:
                    # SQLite uses TEXT for dates, compare as strings
                    date_compare = "datetime(s.expires_at) > datetime('now')"
                    active_check = "u.is_active = 1 AND o.is_active = 1"
                
                result = conn.execute(
                    text(f"""
                        SELECT s.id, s.user_id, s.expires_at, s.last_accessed_at,
                               u.email, u.organization_id, u.role, u.is_active,
                               o.name as organization_name, o.plan_tier
                        FROM sessions s
                        JOIN users u ON s.user_id = u.id
                        JOIN organizations o ON u.organization_id = o.id
                        WHERE s.token = :token
                          AND {date_compare}
                          AND {active_check}
                    """),
                    {"token": token}
                )
                row = result.fetchone()
                
                if row:
                    session_data = {
                        "session_id": str(row[0]),
                        "user_id": str(row[1]),
                        "expires_at": row[2],
                        "last_accessed_at": row[3],
                        "email": row[4],
                        "organization_id": str(row[5]),
                        "role": row[6],
                        "organization_name": row[8],
                        "plan_tier": row[9],
                    }
                    
                    # Update last accessed time in a separate transaction
                    try:
                        if is_postgresql(get_database_url()):
                            update_sql = "UPDATE sessions SET last_accessed_at = CURRENT_TIMESTAMP WHERE token = :token"
                        else:
                            update_sql = "UPDATE sessions SET last_accessed_at = datetime('now') WHERE token = :token"
                        
                        with self.engine.begin() as update_conn:
                            update_conn.execute(
                                text(update_sql),
                                {"token": token}
                            )
                    except Exception as e:
                        logger.warning(f"Could not update last_accessed_at: {e}")
                        # Continue even if update fails
                    
                    return session_data
        except Exception as e:
            logger.error(f"Error getting session: {e}")
            import traceback
            logger.debug(traceback.format_exc())
        
        return None
    
    def delete_session(self, token: str) -> bool:
        """Delete a session by token."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(
                    text("DELETE FROM sessions WHERE token = :token"),
                    {"token": token}
                )
                return result.rowcount > 0
        except Exception as e:
            logger.error(f"Error deleting session: {e}")
            return False
    
    def delete_user_sessions(self, user_id: str) -> int:
        """Delete all sessions for a user."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(
                    text("DELETE FROM sessions WHERE user_id = :user_id"),
                    {"user_id": user_id}
                )
                return result.rowcount
        except Exception as e:
            logger.error(f"Error deleting user sessions: {e}")
            return 0
    
    def cleanup_expired_sessions(self) -> int:
        """Delete expired sessions."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(
                    text("DELETE FROM sessions WHERE expires_at < CURRENT_TIMESTAMP")
                )
                return result.rowcount
        except Exception as e:
            logger.error(f"Error cleaning up expired sessions: {e}")
            return 0


# Global session manager instance
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get the global session manager instance."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def get_current_user() -> Optional[Dict[str, Any]]:
    """Get current user from Streamlit session state."""
    if "user" not in st.session_state:
        return None
    return st.session_state.user


def get_current_organization_id() -> Optional[str]:
    """Get current organization ID from Streamlit session state."""
    user = get_current_user()
    if user:
        return user.get("organization_id")
    return None


def is_authenticated() -> bool:
    """Check if user is authenticated."""
    return "user" in st.session_state and st.session_state.user is not None


def require_auth():
    """Require authentication - redirect to login if not authenticated."""
    if not is_authenticated():
        st.session_state.redirect_to_login = True
        st.rerun()


def login_user(user_data: Dict[str, Any], token: str, expires_hours: int = 24 * 7):
    """Login a user and store session in Streamlit session state."""
    st.session_state.user = user_data
    st.session_state.auth_token = token
    st.session_state.redirect_to_login = False
    
    # Persist token in browser cookie to survive full page reloads
    try:
        st.session_state["_wg_auth_cookie"] = token
    except Exception as e:
        logger.warning(f"Could not persist auth token: {e}")


def logout_user():
    """Logout current user."""
    if "auth_token" in st.session_state:
        session_manager = get_session_manager()
        session_manager.delete_session(st.session_state.auth_token)
    
    # Clear session state
    if "user" in st.session_state:
        del st.session_state.user
    if "auth_token" in st.session_state:
        del st.session_state.auth_token
    
    try:
        if "_wg_auth_cookie" in st.session_state:
            del st.session_state["_wg_auth_cookie"]
    except Exception as e:
        logger.warning(f"Could not clear auth token: {e}")


def verify_user_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify auth token against stored sessions and return user data if valid."""
    if not token:
        return None

    session_manager = get_session_manager()
    session_data = session_manager.get_session(token)

    if not session_data:
        return None

    return session_data


