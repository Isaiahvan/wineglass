"""Security utilities for password hashing, token generation, and encryption."""
import os
import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
from jose import jwt, JWTError
from cryptography.fernet import Fernet
import base64
import logging

logger = logging.getLogger(__name__)

# JWT configuration
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24 * 7  # 7 days

# Encryption key for sensitive data (API keys, etc.)
def get_encryption_key() -> bytes:
    """Get or generate encryption key for Fernet."""
    key = os.getenv("ENCRYPTION_KEY")
    if not key:
        # Generate a key if not set (for development only)
        key_bytes = Fernet.generate_key()
        logger.warning("ENCRYPTION_KEY not set, using generated key. Set this in production!")
        logger.warning(f"Generated ENCRYPTION_KEY (save this): {key_bytes.decode()}")
        return key_bytes
    else:
        # Key should be 44 characters (32 bytes base64-encoded)
        if len(key) == 44:
            return key.encode() if isinstance(key, str) else key
        else:
            # Try to create a valid key from the provided string
            import hashlib
            # Hash the key to get 32 bytes
            key_hash = hashlib.sha256(key.encode()).digest()
            # Encode as base64 URL-safe
            key_bytes = base64.urlsafe_b64encode(key_hash)
            logger.warning(f"ENCRYPTION_KEY was not 44 chars, hashed to create valid key")
            return key_bytes


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against a hash."""
    try:
        return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
    except Exception as e:
        logger.error(f"Error verifying password: {e}")
        return False


def generate_token(user_id: str, organization_id: str, email: str, expires_delta: Optional[timedelta] = None) -> str:
    """Generate a JWT token for a user."""
    if expires_delta is None:
        expires_delta = timedelta(hours=JWT_EXPIRATION_HOURS)
    
    expire = datetime.utcnow() + expires_delta
    
    payload = {
        "user_id": user_id,
        "organization_id": organization_id,
        "email": email,
        "exp": expire,
        "iat": datetime.utcnow(),
    }
    
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token


def verify_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT token."""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        return payload
    except JWTError as e:
        logger.error(f"Token verification failed: {e}")
        return None


def generate_session_token() -> str:
    """Generate a random session token."""
    return secrets.token_urlsafe(32)


def encrypt_secret(secret: str) -> str:
    """Encrypt a secret string (e.g., API key) using Fernet."""
    try:
        key = get_encryption_key()
        f = Fernet(key)
        encrypted = f.encrypt(secret.encode('utf-8'))
        return encrypted.decode('utf-8')
    except Exception as e:
        logger.error(f"Error encrypting secret: {e}")
        raise


def decrypt_secret(encrypted_secret: str) -> str:
    """Decrypt a secret string (e.g., API key) using Fernet."""
    try:
        key = get_encryption_key()
        f = Fernet(key)
        decrypted = f.decrypt(encrypted_secret.encode('utf-8'))
        return decrypted.decode('utf-8')
    except Exception as e:
        logger.error(f"Error decrypting secret: {e}")
        raise


def generate_email_verification_token() -> str:
    """Generate a token for email verification."""
    return secrets.token_urlsafe(32)


def generate_password_reset_token() -> str:
    """Generate a token for password reset."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Hash a token for storage in database."""
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def verify_token_hash(token: str, token_hash: str) -> bool:
    """Verify a token against its hash."""
    return hash_token(token) == token_hash


