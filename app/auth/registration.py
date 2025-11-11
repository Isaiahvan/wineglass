"""User and organization registration functions."""
from typing import Optional, Dict, Any
from sqlalchemy import create_engine, text
from app.db.database import create_db_engine
from app.core.security import hash_password, generate_email_verification_token
from app.auth.session_manager import SessionManager, get_session_manager
import uuid
import logging

logger = logging.getLogger(__name__)


def register_organization(
    name: str,
    email: str,
    password: str,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    plan_tier: str = "free",
    stripe_customer_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Register a new organization and create the first user (owner)."""
    engine = create_db_engine()
    
    try:
        with engine.begin() as conn:
            # Check if email already exists
            existing_user = conn.execute(
                text("SELECT id FROM users WHERE email = :email"),
                {"email": email.lower().strip()}
            ).fetchone()
            
            if existing_user:
                logger.warning(f"Registration failed: email already exists - {email}")
                return None
            
            # Create organization
            org_id = str(uuid.uuid4())
            conn.execute(
                text("""
                    INSERT INTO organizations (id, name, plan_tier, stripe_customer_id)
                    VALUES (:id, :name, :plan_tier, :stripe_customer_id)
                """),
                {
                    "id": org_id,
                    "name": name,
                    "plan_tier": plan_tier,
                    "stripe_customer_id": stripe_customer_id,
                }
            )
            
            # Create user (owner)
            user_id = str(uuid.uuid4())
            password_hash = hash_password(password)
            email_verification_token = generate_email_verification_token()
            
            conn.execute(
                text("""
                    INSERT INTO users (
                        id, email, password_hash, organization_id, role,
                        first_name, last_name, email_verification_token
                    )
                    VALUES (
                        :id, :email, :password_hash, :organization_id, :role,
                        :first_name, :last_name, :email_verification_token
                    )
                """),
                {
                    "id": user_id,
                    "email": email.lower().strip(),
                    "password_hash": password_hash,
                    "organization_id": org_id,
                    "role": "owner",
                    "first_name": first_name,
                    "last_name": last_name,
                    "email_verification_token": email_verification_token,
                }
            )
            
            # Create session
            session_manager = get_session_manager()
            token = session_manager.create_session(str(user_id))
            
            return {
                "organization_id": str(org_id),
                "organization_name": name,
                "user_id": str(user_id),
                "email": email.lower().strip(),
                "role": "owner",
                "plan_tier": plan_tier,
                "token": token,
                "email_verification_token": email_verification_token,
            }
    
    except Exception as e:
        logger.error(f"Error registering organization: {e}")
        return None


def register_user(
    email: str,
    password: str,
    organization_id: str,
    role: str = "viewer",
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    invited_by_user_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Register a new user in an existing organization."""
    engine = create_db_engine()
    
    try:
        with engine.begin() as conn:
            # Check if email already exists
            existing_user = conn.execute(
                text("SELECT id FROM users WHERE email = :email"),
                {"email": email.lower().strip()}
            ).fetchone()
            
            if existing_user:
                logger.warning(f"Registration failed: email already exists - {email}")
                return None
            
            # Verify organization exists and is active
            org = conn.execute(
                text("SELECT id, name, is_active FROM organizations WHERE id = :org_id"),
                {"org_id": organization_id}
            ).fetchone()
            
            if not org:
                logger.warning(f"Registration failed: organization not found - {organization_id}")
                return None
            
            if not org[2]:  # is_active
                logger.warning(f"Registration failed: organization inactive - {organization_id}")
                return None
            
            # Create user
            user_id = str(uuid.uuid4())
            password_hash = hash_password(password)
            email_verification_token = generate_email_verification_token()
            
            conn.execute(
                text("""
                    INSERT INTO users (
                        id, email, password_hash, organization_id, role,
                        first_name, last_name, email_verification_token
                    )
                    VALUES (
                        :id, :email, :password_hash, :organization_id, :role,
                        :first_name, :last_name, :email_verification_token
                    )
                """),
                {
                    "id": user_id,
                    "email": email.lower().strip(),
                    "password_hash": password_hash,
                    "organization_id": organization_id,
                    "role": role,
                    "first_name": first_name,
                    "last_name": last_name,
                    "email_verification_token": email_verification_token,
                }
            )
            
            return {
                "user_id": str(user_id),
                "email": email.lower().strip(),
                "organization_id": organization_id,
                "organization_name": org[1],
                "role": role,
                "email_verification_token": email_verification_token,
            }
    
    except Exception as e:
        logger.error(f"Error registering user: {e}")
        return None


def verify_email(token: str) -> bool:
    """Verify a user's email using the verification token."""
    engine = create_db_engine()
    
    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("""
                    UPDATE users
                    SET is_email_verified = true, email_verification_token = NULL
                    WHERE email_verification_token = :token
                """),
                {"token": token}
            )
            return result.rowcount > 0
    except Exception as e:
        logger.error(f"Error verifying email: {e}")
        return False


