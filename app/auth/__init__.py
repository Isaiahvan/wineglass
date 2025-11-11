"""Authentication and authorization module for multi-tenant SaaS."""
from .authentication import authenticate_user, logout_user
from .registration import register_user, register_organization
from .session_manager import SessionManager, get_session_manager, require_auth
from .security import (
    hash_password,
    verify_password,
    generate_token,
    verify_token,
    encrypt_secret,
    decrypt_secret,
)

__all__ = [
    "authenticate_user",
    "logout_user",
    "verify_password",
    "hash_password",
    "register_user",
    "register_organization",
    "SessionManager",
    "get_session_manager",
    "require_auth",
    "generate_token",
    "verify_token",
    "encrypt_secret",
    "decrypt_secret",
]


