"""User authentication functions."""
from typing import Optional, Dict, Any
from sqlalchemy import create_engine, text
from app.db.database import create_db_engine
from app.core.security import verify_password
from app.auth.session_manager import SessionManager, get_session_manager, login_user
import logging

logger = logging.getLogger(__name__)


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate a user by email and password."""
    engine = create_db_engine()
    
    try:
        with engine.connect() as conn:
            # Get user with organization info
            result = conn.execute(
                text("""
                    SELECT u.id, u.email, u.password_hash, u.organization_id, u.role,
                           u.is_active, u.is_email_verified, o.name as organization_name,
                           o.plan_tier, o.is_active as org_is_active
                    FROM users u
                    JOIN organizations o ON u.organization_id = o.id
                    WHERE u.email = :email
                """),
                {"email": email.lower().strip()}
            )
            row = result.fetchone()
            
            if not row:
                logger.warning(f"Authentication failed: user not found - {email}")
                return None
            
            user_id, db_email, password_hash, org_id, role, is_active, is_email_verified, org_name, plan_tier, org_is_active = row
            
            # Check if user is active (handle both boolean and integer)
            is_active_bool = bool(is_active) if isinstance(is_active, (bool, int)) else (is_active == 1 or str(is_active).lower() == 'true')
            if not is_active_bool:
                logger.warning(f"Authentication failed: user inactive - {email}")
                return None
            
            # Check if organization is active (handle both boolean and integer)
            org_is_active_bool = bool(org_is_active) if isinstance(org_is_active, (bool, int)) else (org_is_active == 1 or str(org_is_active).lower() == 'true')
            if not org_is_active_bool:
                logger.warning(f"Authentication failed: organization inactive - {email}")
                return None
            
            # Verify password
            if not verify_password(password, password_hash):
                logger.warning(f"Authentication failed: invalid password - {email}")
                return None
            
            # Check email verification (optional - can be made mandatory)
            # if not is_email_verified:
            #     logger.warning(f"Authentication failed: email not verified - {email}")
            #     return None
            
            # Update last login time
            from app.db.database import is_postgresql, get_database_url
            if is_postgresql(get_database_url()):
                update_sql = "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE id = :user_id"
            else:
                update_sql = "UPDATE users SET last_login_at = datetime('now') WHERE id = :user_id"
            
            conn.execute(
                text(update_sql),
                {"user_id": user_id}
            )
            conn.commit()
            
            # Create session
            session_manager = get_session_manager()
            token = session_manager.create_session(str(user_id))
            
            return {
                "user_id": str(user_id),
                "email": db_email,
                "organization_id": str(org_id),
                "organization_name": org_name,
                "role": role,
                "plan_tier": plan_tier,
                "token": token,
            }
    
    except Exception as e:
        logger.error(f"Error authenticating user: {e}")
        return None


def logout_user(token: str) -> bool:
    """Logout a user by invalidating their session token."""
    session_manager = get_session_manager()
    return session_manager.delete_session(token)


def verify_user_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify a user token and return user data."""
    session_manager = get_session_manager()
    return session_manager.get_session(token)


