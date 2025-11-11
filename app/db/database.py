"""Database connection and utility functions for multi-tenant SaaS."""
import os
from typing import Optional
from sqlalchemy import create_engine, text, Engine
from sqlalchemy.pool import NullPool
from sqlalchemy.exc import OperationalError
import logging

logger = logging.getLogger(__name__)


def get_database_url() -> str:
    """Get database URL from environment variable."""
    return os.getenv("DATABASE_URL", "sqlite:///orderport.db")


def is_postgresql(url: str) -> bool:
    """Check if database URL is PostgreSQL."""
    return url.startswith("postgresql://") or url.startswith("postgres://")


def create_db_engine(url: Optional[str] = None, **kwargs) -> Engine:
    """Create database engine with appropriate configuration."""
    if url is None:
        url = get_database_url()
    
    # PostgreSQL-specific configuration
    if is_postgresql(url):
        engine_kwargs = {
            "pool_pre_ping": True,  # Verify connections before using
            "pool_size": 5,
            "max_overflow": 10,
            "pool_recycle": 3600,  # Recycle connections after 1 hour
            **kwargs
        }
    else:
        # SQLite configuration
        engine_kwargs = {
            "poolclass": NullPool,  # SQLite doesn't support connection pooling
            "connect_args": {"check_same_thread": False},
            **kwargs
        }
    
    return create_engine(url, **engine_kwargs)


try:
    import streamlit as st
except Exception:  # pragma: no cover - streamlit not available outside app runtime
    st = None


if st:
    @st.cache_resource(show_spinner=False)
    def get_cached_engine(url: Optional[str] = None) -> Engine:
        """Cached engine for Streamlit runtime."""
        return create_db_engine(url)
else:
    def get_cached_engine(url: Optional[str] = None) -> Engine:
        """Fallback cached engine when Streamlit isn't available."""
        return create_db_engine(url)


def get_schema_file() -> str:
    """Get the appropriate schema file based on database type."""
    db_url = get_database_url()
    if is_postgresql(db_url):
        return "schema_postgresql.sql"
    else:
        return "schema.sql"


def initialize_database(engine: Optional[Engine] = None) -> None:
    """Initialize database with schema."""
    from pathlib import Path
    
    if engine is None:
        engine = create_db_engine()
    
    schema_file = get_schema_file()
    schema_path = Path(__file__).resolve().parent / schema_file
    
    if not schema_path.exists():
        logger.warning(f"Schema file not found: {schema_path}")
        return
    
    raw_sql = schema_path.read_text(encoding="utf-8")
    
    # For PostgreSQL, we can execute the entire script
    # For SQLite, we need to split by semicolons
    if is_postgresql(get_database_url()):
        # PostgreSQL can handle multiple statements in one execution
        try:
            with engine.begin() as conn:
                # Execute the entire script
                conn.execute(text(raw_sql))
            logger.info(f"Database initialized with schema: {schema_file}")
        except Exception as e:
            logger.warning(f"Error executing PostgreSQL schema (some tables may already exist): {e}")
    else:
        # SQLite: Use executescript for better multi-statement support
        try:
            # Get the raw SQLite connection
            raw_conn = engine.raw_connection()
            try:
                cursor = raw_conn.cursor()
                # Execute the script (SQLite's executescript handles multiple statements)
                cursor.executescript(raw_sql)
                raw_conn.commit()
                logger.info(f"Database initialized with schema: {schema_file}")
            except Exception as e:
                raw_conn.rollback()
                logger.warning(f"Error with executescript: {e}")
                # Fallback: try executing statements one by one
                _execute_sqlite_statements_fallback(engine, raw_sql, schema_file)
            finally:
                raw_conn.close()
        except Exception as e:
            logger.warning(f"Could not use raw connection: {e}")
            # Fallback: execute statements individually using SQLAlchemy
            _execute_sqlite_statements_fallback(engine, raw_sql, schema_file)


def _execute_sqlite_statements_fallback(engine, raw_sql: str, schema_file: str):
    """Fallback method to execute SQLite statements one by one."""
    # Simple approach: split by semicolons and execute each statement
    # This is not perfect but should work for most cases
    statements = []
    current = ""
    
    lines = raw_sql.splitlines()
    for line in lines:
        stripped = line.strip()
        # Skip empty lines and full-line comments
        if not stripped or stripped.startswith("--"):
            continue
        
        # Remove inline comments (simple - may not handle all cases)
        if "--" in line:
            comment_pos = line.find("--")
            # Keep the line if comment might be in a string (has quotes before comment)
            before_comment = line[:comment_pos]
            if '"' not in before_comment and "'" not in before_comment:
                line = before_comment.rstrip()
        
        current += line + "\n"
        
        # If line ends with semicolon, it's likely the end of a statement
        if stripped.endswith(";"):
            stmt = current.strip()
            if stmt and len(stmt) > 1:  # More than just a semicolon
                statements.append(stmt)
            current = ""
    
    # Add any remaining statement
    if current.strip():
        stmt = current.strip()
        if not stmt.endswith(";"):
            stmt += ";"
        statements.append(stmt)
    
    # Execute each statement
    executed = 0
    errors = 0
    with engine.begin() as conn:
        for statement in statements:
            try:
                if statement.strip() and len(statement.strip()) > 1:
                    conn.execute(text(statement))
                    executed += 1
            except OperationalError as e:
                error_msg = str(e).lower()
                if "already exists" in error_msg or "duplicate" in error_msg:
                    # Table/index already exists - this is fine
                    executed += 1
                else:
                    errors += 1
                    logger.debug(f"SQLite statement error: {e}")
                    logger.debug(f"Statement: {statement[:100]}...")
    
    logger.info(f"Database initialization: {executed} statements executed, {errors} errors (schema: {schema_file})")


def check_database_connection() -> bool:
    """Check if database connection is working."""
    try:
        engine = create_db_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False


