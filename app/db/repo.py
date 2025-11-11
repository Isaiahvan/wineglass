from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

# New Report Types (Phase 7)
from app.db.new_reports import (
    get_customer_free_tastings,
    get_fulfillment_report,
    get_guest_conversion_report,
    get_inventory_report,
    get_sales_by_hour,
)

# New database utilities
from app.db.database import create_db_engine, get_database_url, is_postgresql
from app.core.tenant_context import TenantContext


def _database_url() -> str:
    return get_database_url()


def _get_organization_id() -> Optional[str]:
    """Get current organization ID from tenant context."""
    try:
        return TenantContext.get_current_organization_id()
    except Exception:
        return None


def _add_organization_filter(query: str, org_id: Optional[str] = None, table_alias: str = "") -> tuple[str, dict]:
    """Add organization_id filter to a query if org_id is provided."""
    if not org_id:
        org_id = _get_organization_id()
    
    if not org_id:
        # If no org_id, return query as-is (for backward compatibility during migration)
        return query, {}
    
    # Add WHERE clause with organization_id filter
    # This is a simple implementation - for complex queries, this may need refinement
    org_table = table_alias if table_alias else "organization_id"
    
    # Check if query already has WHERE clause
    query_upper = query.upper()
    if "WHERE" in query_upper:
        # Add AND organization_id = :org_id
        # Find the WHERE clause and add to it
        where_pos = query_upper.find("WHERE")
        # Simple approach: add before the WHERE if it's a join, or add AND if WHERE exists
        if "organization_id" not in query_upper:
            # Insert organization_id filter
            # This is a simplified approach - may need refinement for complex queries
            query = query.replace("WHERE", f"WHERE {org_table}.organization_id = :org_id AND", 1)
    else:
        # Add WHERE organization_id = :org_id
        query = query + f" WHERE {org_table}.organization_id = :org_id"
    
    return query, {"org_id": org_id}


def initialize_database() -> None:
    """Initialize database with appropriate schema."""
    from app.db.database import initialize_database as init_db
    init_db()
    # Run migrations for existing databases
    migrate_database_schema()


def migrate_database_schema() -> None:
    """Migrate existing database schemas to add new columns."""
    engine = create_db_engine()
    db_url = get_database_url()
    
    # Skip migration for PostgreSQL as schema is handled by schema_postgresql.sql
    if is_postgresql(db_url):
        return
    
    with engine.begin() as conn:
        # Migrate orders table
        order_columns = [
            ("orderStatus", "TEXT"),
            ("originalOrderSource", "TEXT"),
            ("cashier", "TEXT"),
            ("deliveryMethod", "TEXT"),
            ("billCountry", "TEXT"),
            ("billState", "TEXT"),
            ("shipCountry", "TEXT"),
            ("shipState", "TEXT"),
            ("shipCounty", "TEXT"),
            ("couponCode", "TEXT"),
            ("appVersion", "TEXT"),
            ("deviceName", "TEXT"),
        ]
        for col_name, col_type in order_columns:
            try:
                conn.execute(text(f"ALTER TABLE orders ADD COLUMN {col_name} {col_type}"))
            except OperationalError:
                pass  # Column already exists

        # Migrate order_line_items table
        line_item_columns = [
            ("productBrand", "TEXT"),
            ("productVintage", "TEXT"),
            ("productVarietal", "TEXT"),
            ("productVendor", "TEXT"),
            ("alcoholLevel", "TEXT"),
            ("isSparklingWine", "INTEGER DEFAULT 0"),
            ("isArtificiallyCarbonated", "INTEGER DEFAULT 0"),
        ]
        for col_name, col_type in line_item_columns:
            try:
                conn.execute(text(f"ALTER TABLE order_line_items ADD COLUMN {col_name} {col_type}"))
            except OperationalError:
                pass  # Column already exists

        # Migrate fact_orders table
        fact_order_columns = [
            ("orderStatus", "TEXT"),
            ("originalOrderSource", "TEXT"),
            ("cashier", "TEXT"),
            ("deliveryMethod", "TEXT"),
            ("billCountry", "TEXT"),
            ("billState", "TEXT"),
            ("shipCountry", "TEXT"),
            ("shipState", "TEXT"),
            ("shipCounty", "TEXT"),
            ("couponCode", "TEXT"),
            ("appVersion", "TEXT"),
            ("deviceName", "TEXT"),
        ]
        for col_name, col_type in fact_order_columns:
            try:
                conn.execute(text(f"ALTER TABLE fact_orders ADD COLUMN {col_name} {col_type}"))
            except OperationalError:
                pass  # Column already exists

        # Migrate fact_order_items table
        fact_item_columns = [
            ("product_brand", "TEXT"),
            ("product_vintage", "TEXT"),
            ("product_varietal", "TEXT"),
            ("product_vendor", "TEXT"),
            ("alcohol_level", "TEXT"),
            ("is_sparkling_wine", "INTEGER DEFAULT 0"),
            ("is_artificially_carbonated", "INTEGER DEFAULT 0"),
        ]
        for col_name, col_type in fact_item_columns:
            try:
                conn.execute(text(f"ALTER TABLE fact_order_items ADD COLUMN {col_name} {col_type}"))
            except OperationalError:
                pass  # Column already exists


def log_sync_error(endpoint: str, params_json: str, status_code: int | None, error: str, occurred_at_iso: str, organization_id: Optional[str] = None) -> None:
    engine = create_db_engine()
    org_id = organization_id or _get_organization_id()
    
    with engine.begin() as conn:
        # Check if organization_id column exists (for backward compatibility)
        try:
            if org_id:
                conn.execute(
                    text(
                        """
                        INSERT INTO sync_errors(organization_id, endpoint, params, statusCode, error, occurredAt)
                        VALUES(:org_id, :endpoint, :params, :statusCode, :error, :occurredAt)
                        """
                    ),
                    {
                        "org_id": org_id,
                        "endpoint": endpoint,
                        "params": params_json,
                        "statusCode": status_code,
                        "error": error,
                        "occurredAt": occurred_at_iso,
                    },
                )
            else:
                # Fallback for old schema without organization_id
                conn.execute(
                    text(
                        """
                        INSERT INTO sync_errors(endpoint, params, statusCode, error, occurredAt)
                        VALUES(:endpoint, :params, :statusCode, :error, :occurredAt)
                        """
                    ),
                    {
                        "endpoint": endpoint,
                        "params": params_json,
                        "statusCode": status_code,
                        "error": error,
                        "occurredAt": occurred_at_iso,
                    },
                )
        except OperationalError:
            # Table might not have organization_id column yet
            conn.execute(
                text(
                    """
                    INSERT INTO sync_errors(endpoint, params, statusCode, error, occurredAt)
                    VALUES(:endpoint, :params, :statusCode, :error, :occurredAt)
                    """
                ),
                {
                    "endpoint": endpoint,
                    "params": params_json,
                    "statusCode": status_code,
                    "error": error,
                    "occurredAt": occurred_at_iso,
                },
            )


def list_sync_errors(limit: int = 200, organization_id: Optional[str] = None) -> list[dict]:
    engine = create_db_engine()
    org_id = organization_id or _get_organization_id()
    
    try:
        with engine.begin() as conn:
            if org_id:
                # Try with organization_id filter
                try:
                    rows = conn.execute(
                        text(
                            "SELECT id, endpoint, params, statusCode, error, occurredAt FROM sync_errors WHERE organization_id = :org_id ORDER BY occurredAt DESC LIMIT :lim"
                        ),
                        {"org_id": org_id, "lim": limit},
                    ).mappings().all()
                    return [dict(r) for r in rows]
                except OperationalError:
                    # Fallback if organization_id column doesn't exist
                    pass
            
            # Fallback to old query
            rows = conn.execute(
                text(
                    "SELECT id, endpoint, params, statusCode, error, occurredAt FROM sync_errors ORDER BY occurredAt DESC LIMIT :lim"
                ),
                {"lim": limit},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def count_sync_errors(organization_id: Optional[str] = None) -> int:
    engine = create_db_engine()
    org_id = organization_id or _get_organization_id()
    
    try:
        with engine.begin() as conn:
            if org_id:
                try:
                    return int(conn.execute(text("SELECT COUNT(1) FROM sync_errors WHERE organization_id = :org_id"), {"org_id": org_id}).scalar_one() or 0)
                except OperationalError:
                    pass
            return int(conn.execute(text("SELECT COUNT(1) FROM sync_errors")).scalar_one() or 0)
    except OperationalError:
        return 0


# Meta helpers
def get_meta(key: str) -> str | None:
    engine = create_engine(_database_url(), future=True)
    with engine.begin() as conn:
        row = conn.execute(text("SELECT value FROM meta WHERE key = :k"), {"k": key}).fetchone()
        return row[0] if row else None


def set_meta(key: str, value: str) -> None:
    engine = create_engine(_database_url(), future=True)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO meta(key, value) VALUES(:k, :v)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """
            ),
            {"k": key, "v": value},
        )


# Upserts
def upsert_customers(rows: list[dict], organization_id: Optional[str] = None) -> int:
    """Upsert customers with dynamic schema - adds columns automatically for new fields."""
    if not rows:
        return 0
    engine = create_db_engine()
    org_id = organization_id or _get_organization_id()
    
    # Add organization_id to each row if not present
    if org_id:
        for row in rows:
            if "organization_id" not in row:
                row["organization_id"] = org_id
    
    # Collect all unique column names from all rows
    all_columns = set()
    for row in rows:
        all_columns.update(row.keys())
    
    # Standard columns that should always exist
    standard_columns = {
        "customerNumber", "clientId", "firstName", "lastName", "email", "phone",
        "company", "address", "city", "state", "zipCode", "country", "lastUpdatedDateTime"
    }
    
    with engine.begin() as conn:
        # Get existing columns in the table
        existing_columns_result = conn.execute(text(
            "PRAGMA table_info(customers)"
        ))
        existing_columns = {row[1] for row in existing_columns_result}
        
        # Add any missing columns dynamically
        for col in all_columns:
            if col not in existing_columns:
                # Determine column type based on sample data
                sample_value = next((row.get(col) for row in rows if row.get(col) is not None), None)
                if sample_value is not None:
                    if isinstance(sample_value, (int, float)):
                        col_type = "REAL"
                    elif isinstance(sample_value, bool):
                        col_type = "INTEGER"
                    else:
                        col_type = "TEXT"
                else:
                    # If all values are None, default to TEXT (can hold any type)
                    col_type = "TEXT"
                
                try:
                    conn.execute(text(f"ALTER TABLE customers ADD COLUMN {col} {col_type}"))
                except Exception:
                    # Column might already exist or invalid name, skip
                    pass
        
        # Build dynamic INSERT/UPDATE statement with all columns
        # Start with standard columns (in specific order for compatibility)
        insert_columns = [
            "customerNumber", "clientId", "firstName", "lastName", "email", "phone",
            "company", "address", "city", "state", "zipCode", "country", "lastUpdatedDateTime"
        ]
        
        # Add any additional columns (sorted for consistency)
        additional_columns = sorted([c for c in all_columns if c not in standard_columns])
        insert_columns.extend(additional_columns)
        
        # Build the column lists and placeholders
        columns_str = ", ".join(insert_columns)
        placeholders_str = ", ".join([f":{col}" for col in insert_columns])
        update_str = ", ".join([f"{col}=excluded.{col}" for col in insert_columns if col != "customerNumber"])
        
        query = f"""
            INSERT INTO customers({columns_str})
            VALUES({placeholders_str})
            ON CONFLICT(customerNumber) DO UPDATE SET
            {update_str}
        """
        
        conn.execute(text(query), rows)
        
        # Create indexes on commonly queried fields (if they exist)
        index_columns = ["email", "state", "city", "customerClass", "customerType", "customerStatus"]
        for col in index_columns:
            if col in all_columns:
                try:
                    conn.execute(text(
                        f"CREATE INDEX IF NOT EXISTS idx_customers_{col} ON customers({col})"
                    ))
                except Exception:
                    pass
    
    return len(rows)


def upsert_catalog(rows: list[dict]) -> int:
    """Upsert catalog with dynamic schema - adds columns automatically for new fields."""
    if not rows:
        return 0
    engine = create_engine(_database_url(), future=True)
    
    # Collect all unique column names from all rows
    all_columns = set()
    for row in rows:
        all_columns.update(row.keys())
    
    # Standard columns that should always exist
    standard_columns = {
        "opsku", "title", "partNo", "productType", "productSubType", "status", "retailPrice",
        "overview", "imageThumb", "imageLarge", "imageOriginal", "lastUpdatedDateTime"
    }
    
    with engine.begin() as conn:
        # Get existing columns in the table
        existing_columns_result = conn.execute(text(
            "PRAGMA table_info(catalog)"
        ))
        existing_columns = {row[1] for row in existing_columns_result}
        
        # Add any missing columns dynamically
        for col in all_columns:
            if col not in existing_columns:
                sample_value = next((row.get(col) for row in rows if row.get(col) is not None), None)
                if sample_value is not None:
                    if isinstance(sample_value, (int, float)):
                        col_type = "REAL"
                    elif isinstance(sample_value, bool):
                        col_type = "INTEGER"
                    else:
                        col_type = "TEXT"
                else:
                    # If all values are None, default to TEXT (can hold any type)
                    col_type = "TEXT"
                
                try:
                    conn.execute(text(f"ALTER TABLE catalog ADD COLUMN {col} {col_type}"))
                except Exception:
                    pass
        
        # Build dynamic INSERT/UPDATE statement
        insert_columns = list(standard_columns)
        additional_columns = sorted([c for c in all_columns if c not in standard_columns])
        insert_columns.extend(additional_columns)
        
        columns_str = ", ".join(insert_columns)
        placeholders_str = ", ".join([f":{col}" for col in insert_columns])
        update_str = ", ".join([f"{col}=excluded.{col}" for col in insert_columns if col != "opsku"])
        
        query = f"""
            INSERT INTO catalog({columns_str})
            VALUES({placeholders_str})
            ON CONFLICT(opsku) DO UPDATE SET
            {update_str}
        """
        
        # Normalize rows to ensure all columns are present
        normalized_rows = []
        for row in rows:
            normalized_row = {}
            for col in insert_columns:
                normalized_row[col] = row.get(col, None)
            normalized_rows.append(normalized_row)
        
        conn.execute(text(query), normalized_rows)
        
        # Create indexes on commonly queried fields
        index_columns = ["productType", "status", "productSubType"]
        for col in index_columns:
            if col in all_columns:
                try:
                    conn.execute(text(
                        f"CREATE INDEX IF NOT EXISTS idx_catalog_{col} ON catalog({col})"
                    ))
                except Exception:
                    pass
    
    return len(rows)


def upsert_orders(orders: list[dict], items: list[dict]) -> tuple[int, int]:
    """Upsert orders with dynamic schema - adds columns automatically for new fields."""
    engine = create_engine(_database_url(), future=True)
    with engine.begin() as conn:
        if orders:
            # Collect all unique column names from all order rows
            all_columns = set()
            for row in orders:
                all_columns.update(row.keys())
            
            # Standard columns that should always exist
            standard_columns = {
                "orderNumber", "clientId", "customerNumber", "saleDate", "saleLocation", "orderSource",
                "customerClass", "totalTax", "subTotal", "totalCost", "totalTips", "saleRep",
                "orderStatus", "originalOrderSource", "cashier", "deliveryMethod",
                "billCountry", "billState", "shipCountry", "shipState", "shipCounty",
                "couponCode", "appVersion", "deviceName",
                "paymentMethod", "paymentType", "paymentAmount", "paymentAccount", "paymentsField"
            }
            
            # Get existing columns in the table
            existing_columns_result = conn.execute(text(
                "PRAGMA table_info(orders)"
            ))
            existing_columns = {row[1] for row in existing_columns_result}
            
            # Add any missing columns dynamically
            for col in all_columns:
                if col not in existing_columns:
                    # Determine column type based on sample data
                    sample_value = next((row.get(col) for row in orders if row.get(col) is not None), None)
                    if sample_value is not None:
                        if isinstance(sample_value, (int, float)):
                            col_type = "REAL"
                        elif isinstance(sample_value, bool):
                            col_type = "INTEGER"
                        else:
                            col_type = "TEXT"
                    else:
                        # If all values are None, default to TEXT (can hold any type)
                        col_type = "TEXT"
                    
                    try:
                        conn.execute(text(f"ALTER TABLE orders ADD COLUMN {col} {col_type}"))
                    except Exception:
                        # Column might already exist or invalid name, skip
                        pass
            
            # Build dynamic INSERT/UPDATE statement with all columns
            # Start with standard columns (in specific order for compatibility)
            insert_columns = [
                "orderNumber", "clientId", "customerNumber", "saleDate", "saleLocation", "orderSource",
                "customerClass", "totalTax", "subTotal", "totalCost", "totalTips", "saleRep",
                "orderStatus", "originalOrderSource", "cashier", "deliveryMethod",
                "billCountry", "billState", "shipCountry", "shipState", "shipCounty",
                "couponCode", "appVersion", "deviceName",
                "paymentMethod", "paymentType", "paymentAmount", "paymentAccount", "paymentsField"
            ]
            
            # Add any additional columns (sorted for consistency)
            additional_columns = sorted([c for c in all_columns if c not in standard_columns])
            insert_columns.extend(additional_columns)
            
            # Filter to only include columns that exist in the table (now that we've added them)
            insert_columns = [c for c in insert_columns if c in all_columns]
            
            # Build the column lists and placeholders
            columns_str = ", ".join(insert_columns)
            placeholders_str = ", ".join([f":{col}" for col in insert_columns])
            update_str = ", ".join([f"{col}=excluded.{col}" for col in insert_columns if col != "orderNumber"])
            
            query = f"""
                INSERT INTO orders({columns_str})
                VALUES({placeholders_str})
                ON CONFLICT(orderNumber) DO UPDATE SET
                {update_str}
            """
            
            conn.execute(text(query), orders)
            
            # Create indexes on commonly queried fields (if they exist)
            index_columns = ["saleDate", "orderSource", "customerClass", "customerNumber", "saleLocation"]
            for col in index_columns:
                if col in all_columns:
                    try:
                        conn.execute(text(
                            f"CREATE INDEX IF NOT EXISTS idx_orders_{col} ON orders({col})"
                        ))
                    except Exception:
                        pass
        if items:
            # Collect all unique column names from all line item rows
            all_item_columns = set()
            for row in items:
                all_item_columns.update(row.keys())
            
            # Standard columns
            standard_item_columns = {
                "orderNumber", "productType", "productCategory", "productTitle", "oPSKU", "qty", "unitPrice",
                "totalDiscount", "taxableAmount", "salesTaxRate", "productSalesTax", "revenue", "netRevenue",
                "productBrand", "productVintage", "productVarietal", "productVendor", "alcoholLevel",
                "isSparklingWine", "isArtificiallyCarbonated"
            }
            
            # Get existing columns
            existing_columns_result = conn.execute(text("PRAGMA table_info(order_line_items)"))
            existing_columns = {row[1] for row in existing_columns_result}
            
            # Add any missing columns dynamically
            for col in all_item_columns:
                if col not in existing_columns:
                    sample_value = next((row.get(col) for row in items if row.get(col) is not None), None)
                    if sample_value is not None:
                        if isinstance(sample_value, (int, float)):
                            col_type = "REAL"
                        elif isinstance(sample_value, bool):
                            col_type = "INTEGER"
                        else:
                            col_type = "TEXT"
                        
                        try:
                            conn.execute(text(f"ALTER TABLE order_line_items ADD COLUMN {col} {col_type}"))
                        except Exception:
                            pass
            
            # For simplicity, delete and re-insert line items per order batch
            order_numbers = list({i["orderNumber"] for i in items})
            if order_numbers:
                # Delete existing line items for these orders (batch delete)
                delete_params = [{"on": onum} for onum in order_numbers]
                conn.execute(
                    text("DELETE FROM order_line_items WHERE orderNumber = :on"),
                    delete_params,
                )
            
            # Build dynamic INSERT statement
            insert_columns = list(standard_item_columns)
            additional_columns = sorted([c for c in all_item_columns if c not in standard_item_columns])
            insert_columns.extend(additional_columns)
            
            columns_str = ", ".join(insert_columns)
            placeholders_str = ", ".join([f":{col}" for col in insert_columns])
            
            query = f"""
                INSERT INTO order_line_items({columns_str})
                VALUES({placeholders_str})
            """
            
            conn.execute(text(query), items)
    return len(orders), len(items)


def upsert_reservations(rows: list[dict]) -> int:
    """Upsert reservations with dynamic schema - adds columns automatically for new fields."""
    if not rows:
        return 0
    engine = create_engine(_database_url(), future=True)
    
    # Collect all unique column names from all rows
    all_columns = set()
    for row in rows:
        all_columns.update(row.keys())
    
    # Standard columns that should always exist
    standard_columns = {
        "id", "clientId", "start", "end", "email", "customerNumber", "firstName", "lastName",
        "occupants", "status", "phone", "locationUuid", "tastingRoomName", "areaId", "areaName"
    }
    
    with engine.begin() as conn:
        # Get existing columns in the table
        existing_columns_result = conn.execute(text(
            "PRAGMA table_info(reservations)"
        ))
        existing_columns = {row[1] for row in existing_columns_result}
        
        # Add any missing columns dynamically
        for col in all_columns:
            if col not in existing_columns:
                sample_value = next((row.get(col) for row in rows if row.get(col) is not None), None)
                if sample_value is not None:
                    if isinstance(sample_value, (int, float)):
                        col_type = "REAL"
                    elif isinstance(sample_value, bool):
                        col_type = "INTEGER"
                    else:
                        col_type = "TEXT"
                else:
                    # If all values are None, default to TEXT (can hold any type)
                    col_type = "TEXT"
                
                try:
                    conn.execute(text(f"ALTER TABLE reservations ADD COLUMN {col} {col_type}"))
                except Exception:
                    pass
        
        # Build dynamic INSERT/UPDATE statement
        insert_columns = list(standard_columns)
        additional_columns = sorted([c for c in all_columns if c not in standard_columns])
        insert_columns.extend(additional_columns)
        
        columns_str = ", ".join(insert_columns)
        placeholders_str = ", ".join([f":{col}" for col in insert_columns])
        update_str = ", ".join([f"{col}=excluded.{col}" for col in insert_columns if col != "id"])
        
        query = f"""
            INSERT INTO reservations({columns_str})
            VALUES({placeholders_str})
            ON CONFLICT(id) DO UPDATE SET
            {update_str}
        """
        
        conn.execute(text(query), rows)
        
        # Create indexes on commonly queried fields
        index_columns = ["customerNumber", "status", "start", "locationUuid"]
        for col in index_columns:
            if col in all_columns:
                try:
                    conn.execute(text(
                        f"CREATE INDEX IF NOT EXISTS idx_reservations_{col} ON reservations({col})"
                    ))
                except Exception:
                    pass
    
    return len(rows)


def upsert_wine_clubs(clubs: list[dict], members: list[dict]) -> tuple[int, int]:
    """Upsert wine clubs and members with dynamic schema - adds columns automatically for new fields."""
    engine = create_engine(_database_url(), future=True)
    with engine.begin() as conn:
        if clubs:
            # Collect all unique column names from all club rows
            all_club_columns = set()
            for row in clubs:
                all_club_columns.update(row.keys())
            
            # Standard columns
            standard_club_columns = {"id", "clubName", "buildShipmentMode", "description"}
            
            # Get existing columns
            existing_columns_result = conn.execute(text("PRAGMA table_info(wine_clubs)"))
            existing_columns = {row[1] for row in existing_columns_result}
            
            # Add any missing columns dynamically
            for col in all_club_columns:
                if col not in existing_columns:
                    sample_value = next((row.get(col) for row in clubs if row.get(col) is not None), None)
                    if sample_value is not None:
                        if isinstance(sample_value, (int, float)):
                            col_type = "REAL"
                        elif isinstance(sample_value, bool):
                            col_type = "INTEGER"
                        else:
                            col_type = "TEXT"
                        
                        try:
                            conn.execute(text(f"ALTER TABLE wine_clubs ADD COLUMN {col} {col_type}"))
                        except Exception:
                            pass
            
            # Build dynamic INSERT/UPDATE statement
            insert_columns = list(standard_club_columns)
            additional_columns = sorted([c for c in all_club_columns if c not in standard_club_columns])
            insert_columns.extend(additional_columns)
            
            columns_str = ", ".join(insert_columns)
            placeholders_str = ", ".join([f":{col}" for col in insert_columns])
            update_str = ", ".join([f"{col}=excluded.{col}" for col in insert_columns if col != "id"])
            
            query = f"""
                INSERT INTO wine_clubs({columns_str})
                VALUES({placeholders_str})
                ON CONFLICT(id) DO UPDATE SET
                {update_str}
            """
            
            conn.execute(text(query), clubs)
        
        if members:
            # Collect all unique column names from all member rows
            all_member_columns = set()
            for row in members:
                all_member_columns.update(row.keys())
            
            # Standard columns
            standard_member_columns = {
                "id", "clubId", "preference", "signUpDate", "cancelDate", "pickup", "customerNumber",
                "firstName", "lastName", "email", "city", "state", "zip", "phone"
            }
            
            # Get existing columns
            existing_columns_result = conn.execute(text("PRAGMA table_info(wine_club_members)"))
            existing_columns = {row[1] for row in existing_columns_result}
            
            # Add any missing columns dynamically
            for col in all_member_columns:
                if col not in existing_columns:
                    sample_value = next((row.get(col) for row in members if row.get(col) is not None), None)
                    if sample_value is not None:
                        if isinstance(sample_value, (int, float)):
                            col_type = "REAL"
                        elif isinstance(sample_value, bool):
                            col_type = "INTEGER"
                        else:
                            col_type = "TEXT"
                        
                        try:
                            conn.execute(text(f"ALTER TABLE wine_club_members ADD COLUMN {col} {col_type}"))
                        except Exception:
                            pass
            
            # Build dynamic INSERT/UPDATE statement
            insert_columns = list(standard_member_columns)
            additional_columns = sorted([c for c in all_member_columns if c not in standard_member_columns])
            insert_columns.extend(additional_columns)
            
            columns_str = ", ".join(insert_columns)
            placeholders_str = ", ".join([f":{col}" for col in insert_columns])
            update_str = ", ".join([f"{col}=excluded.{col}" for col in insert_columns if col != "id"])
            
            query = f"""
                INSERT INTO wine_club_members({columns_str})
                VALUES({placeholders_str})
                ON CONFLICT(id) DO UPDATE SET
                {update_str}
            """
            
            conn.execute(text(query), members)
            
            # Create indexes on commonly queried fields
            index_columns = ["clubId", "customerNumber", "signUpDate"]
            for col in index_columns:
                if col in all_member_columns:
                    try:
                        conn.execute(text(
                            f"CREATE INDEX IF NOT EXISTS idx_members_{col} ON wine_club_members({col})"
                        ))
                    except Exception:
                        pass
    
    return len(clubs), len(members)


def upsert_member_monthly(rows: list[dict]) -> int:
    if not rows:
        return 0
    engine = create_engine(_database_url(), future=True)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO club_member_monthly(
                  clubName, clientId, year, month, begining, ending, new, switchFrom, swithchTo,
                  canceled, releases, processedOrders, shipped, pickup
                ) VALUES(
                  :clubName, :clientId, :year, :month, :begining, :ending, :new, :switchFrom, :swithchTo,
                  :canceled, :releases, :processedOrders, :shipped, :pickup
                )
                ON CONFLICT(clubName, year, month) DO UPDATE SET
                  begining=excluded.begining,
                  ending=excluded.ending,
                  new=excluded.new,
                  switchFrom=excluded.switchFrom,
                  swithchTo=excluded.swithchTo,
                  canceled=excluded.canceled,
                  releases=excluded.releases,
                  processedOrders=excluded.processedOrders,
                  shipped=excluded.shipped,
                  pickup=excluded.pickup
                """
            ),
            rows,
        )
    return len(rows)


# Simple KPI queries
def kpis_summary() -> dict:
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            total_customers = conn.execute(text("SELECT COUNT(1) FROM customers")).scalar_one()
            total_orders = conn.execute(text("SELECT COUNT(1) FROM orders")).scalar_one()
            total_revenue = conn.execute(text("SELECT COALESCE(SUM(revenue),0) FROM order_line_items")).scalar_one()
            avg_order_value = 0.0
            if total_orders:
                # Using netRevenue sum as proxy for order total if available
                net_rev_sum = conn.execute(text("SELECT COALESCE(SUM(netRevenue),0) FROM order_line_items")).scalar_one()
                avg_order_value = float(net_rev_sum) / float(total_orders)
    except OperationalError:
        return {
            "total_customers": 0,
            "total_orders": 0,
            "total_revenue": 0.0,
            "avg_order_value": 0.0,
        }
    return {
        "total_customers": int(total_customers or 0),
        "total_orders": int(total_orders or 0),
        "total_revenue": float(total_revenue or 0.0),
        "avg_order_value": float(avg_order_value or 0.0),
    }


# Report queries
def get_sales_by_date_range(start_date: str, end_date: str) -> list[dict]:
    """Get sales aggregated by date."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Query from fact_orders for reporting data
            rows = conn.execute(
                text("""
                    SELECT 
                        fo.order_date as sale_date,
                        COUNT(DISTINCT fo.orderNumber) as order_count,
                        SUM(fo.total) as total_sales,
                        SUM(foi.revenue) as total_revenue
                    FROM fact_orders fo
                    LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    GROUP BY fo.order_date
                    ORDER BY sale_date
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_channel(start_date: str, end_date: str) -> list[dict]:
    """Get sales aggregated by order source/channel."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        COALESCE(o.orderSource, 'Unknown') as channel,
                        COUNT(DISTINCT o.orderNumber) as order_count,
                        SUM(o.totalCost) as total_sales,
                        SUM(li.revenue) as total_revenue
                    FROM orders o
                    LEFT JOIN order_line_items li ON o.orderNumber = li.orderNumber
                    WHERE DATE(o.saleDate) BETWEEN :start AND :end
                    GROUP BY o.orderSource
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_associate(start_date: str, end_date: str) -> list[dict]:
    """Get sales aggregated by sales rep/associate."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Query from fact_orders which has employee data
            rows = conn.execute(
                text("""
                    SELECT 
                        COALESCE(fo.employee, 'Unknown') as associate,
                        COUNT(DISTINCT fo.orderNumber) as order_count,
                        SUM(fo.total) as total_sales,
                        COALESCE(SUM(fo.tips), 0) as total_tips,
                        COALESCE(SUM(foi.qty), 0) as total_bottles,
                        AVG(fo.total) as avg_order_value
                    FROM fact_orders fo
                    LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    GROUP BY fo.employee
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_product(start_date: str, end_date: str, limit: int = 10) -> list[dict]:
    """Get top products by sales."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Query from fact tables for reporting data
            rows = conn.execute(
                text("""
                    SELECT 
                        foi.product_title as product,
                        SUM(foi.revenue) as sales,
                        SUM(foi.qty) as quantity
                    FROM fact_orders fo
                    JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    GROUP BY foi.product_title
                    ORDER BY sales DESC
                    LIMIT :limit
                """),
                {"start": start_date, "end": end_date, "limit": limit},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_customer_type(start_date: str, end_date: str) -> list[dict]:
    """Get sales aggregated by customer class/type."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        COALESCE(o.customerClass, 'Other') as customer_type,
                        COUNT(DISTINCT o.orderNumber) as order_count,
                        SUM(o.totalCost) as total_sales
                    FROM orders o
                    WHERE DATE(o.saleDate) BETWEEN :start AND :end
                    GROUP BY o.customerClass
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_summary(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get summary KPIs with optional comparison to previous period."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Query from fact_orders for reporting data
            current = conn.execute(
                text("""
                    SELECT 
                        COUNT(DISTINCT fo.orderNumber) as orders,
                        COUNT(DISTINCT fo.customerNumber) as customers,
                        COALESCE(SUM(fo.total), 0) as sales,
                        COALESCE(SUM(fo.tips), 0) as tips,
                        COALESCE(SUM(foi.qty), 0) as bottles,
                        COALESCE(AVG(fo.total), 0) as avg_order_value
                    FROM fact_orders fo
                    LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                """),
                {"start": start_date, "end": end_date},
            ).mappings().first()
            
            previous = None
            if prev_start and prev_end:
                previous = conn.execute(
                    text("""
                        SELECT 
                            COUNT(DISTINCT fo.orderNumber) as orders,
                            COALESCE(SUM(fo.total), 0) as sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                    """),
                    {"start": prev_start, "end": prev_end},
                ).mappings().first()
            
            current_dict = dict(current) if current else {}
            prev_dict = dict(previous) if previous else {}
            
            return {
                "current": current_dict,
                "previous": prev_dict,
            }
    except OperationalError:
        return {"current": {}, "previous": {}}


def get_wine_club_metrics(year: int) -> dict:
    """Get wine club summary metrics for a year."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            members = conn.execute(
                text("SELECT COUNT(*) as active FROM wine_club_members WHERE cancelDate IS NULL")
            ).scalar_one()
            
            signups = conn.execute(
                text("""
                    SELECT COUNT(*) as signups 
                    FROM wine_club_members 
                    WHERE strftime('%Y', signUpDate) = :year
                """),
                {"year": str(year)},
            ).scalar_one()
            
            return {
                "active_members": int(members or 0),
                "signups_ytd": int(signups or 0),
            }
    except OperationalError:
        return {"active_members": 0, "signups_ytd": 0}


def get_mtd_ytd_sales(year: int, month: int) -> dict:
    """Get MTD and YTD sales with prior year comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Current month
            mtd_start = f"{year}-{month:02d}-01"
            mtd_end = f"{year}-{month:02d}-31"
            
            # YTD start
            ytd_start = f"{year}-01-01"
            ytd_end = f"{year}-12-31"
            
            # Previous year same month
            prev_mtd_start = f"{year-1}-{month:02d}-01"
            prev_mtd_end = f"{year-1}-{month:02d}-31"
            
            # Previous year YTD
            prev_ytd_start = f"{year-1}-01-01"
            prev_ytd_end = f"{year-1}-12-31"
            
            current_mtd = conn.execute(
                text("""
                    SELECT 
                        SUM(total) as sales,
                        COUNT(DISTINCT customerNumber) as tasters
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                """),
                {"start": mtd_start, "end": mtd_end},
            ).mappings().first()
            
            current_ytd = conn.execute(
                text("""
                    SELECT 
                        SUM(total) as sales,
                        COUNT(DISTINCT customerNumber) as tasters
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                """),
                {"start": ytd_start, "end": ytd_end},
            ).mappings().first()
            
            prev_mtd = conn.execute(
                text("""
                    SELECT 
                        SUM(total) as sales,
                        COUNT(DISTINCT customerNumber) as tasters
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                """),
                {"start": prev_mtd_start, "end": prev_mtd_end},
            ).mappings().first()
            
            prev_ytd = conn.execute(
                text("""
                    SELECT 
                        SUM(total) as sales,
                        COUNT(DISTINCT customerNumber) as tasters
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                """),
                {"start": prev_ytd_start, "end": prev_ytd_end},
            ).mappings().first()
            
            return {
                "mtd": {
                    "current": dict(current_mtd) if current_mtd else {"sales": 0, "tasters": 0},
                    "previous": dict(prev_mtd) if prev_mtd else {"sales": 0, "tasters": 0},
                },
                "ytd": {
                    "current": dict(current_ytd) if current_ytd else {"sales": 0, "tasters": 0},
                    "previous": dict(prev_ytd) if prev_ytd else {"sales": 0, "tasters": 0},
                },
            }
    except OperationalError:
        return {"mtd": {"current": {"sales": 0, "tasters": 0}, "previous": {"sales": 0, "tasters": 0}},
                "ytd": {"current": {"sales": 0, "tasters": 0}, "previous": {"sales": 0, "tasters": 0}}}


def get_wine_club_conversion_rate(start_date: str, end_date: str) -> dict:
    """Calculate WC conversion rate (signups / tasters)."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Count tasters (customers who visited tasting room)
            tasters = conn.execute(
                text("""
                    SELECT COUNT(DISTINCT customerNumber) as count
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                    AND channel = 'TR'
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            
            # Count WC signups in same period
            signups = conn.execute(
                text("""
                    SELECT COUNT(*) as count
                    FROM wine_club_members
                    WHERE DATE(signUpDate) BETWEEN :start AND :end
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            
            conversion_rate = (signups / tasters * 100) if tasters > 0 else 0
            
            return {
                "tasters": int(tasters or 0),
                "signups": int(signups or 0),
                "conversion_rate": float(conversion_rate),
            }
    except OperationalError:
        return {"tasters": 0, "signups": 0, "conversion_rate": 0.0}


def get_wine_aov(start_date: str, end_date: str) -> float:
    """Calculate Wine AOV (Average Order Value) for orders containing wine products."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            result = conn.execute(
                text("""
                    SELECT AVG(fo.total) as aov
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND EXISTS (
                        SELECT 1 
                        FROM fact_order_items foi 
                        WHERE foi.orderNumber = fo.orderNumber
                        AND (foi.product_type LIKE '%wine%' 
                             OR foi.product_type LIKE '%Wine%'
                             OR foi.product_category LIKE '%wine%'
                             OR foi.product_category LIKE '%Wine%')
                    )
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            return float(result or 0.0)
    except OperationalError:
        return 0.0


def get_associate_reporting(start_date: str, end_date: str) -> list[dict]:
    """Get comprehensive associate/employee reporting."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        employee,
                        SUM(total) as total_sales,
                        SUM(tips) as total_tips,
                        COUNT(DISTINCT orderNumber) as order_count,
                        SUM(
                            (SELECT SUM(qty) FROM fact_order_items WHERE fact_order_items.orderNumber = fact_orders.orderNumber)
                        ) as bottles_sold,
                        COUNT(DISTINCT CASE WHEN customer_type = 'Club Member' THEN customerNumber END) as wc_signups
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                    AND employee IS NOT NULL
                    GROUP BY employee
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            
            # Simplify bottles calculation
            result = []
            for row in rows:
                emp = dict(row)
                # Get bottles for this employee's orders
                bottles = conn.execute(
                    text("""
                        SELECT COALESCE(SUM(qty), 0) as bottles
                        FROM fact_order_items foi
                        JOIN fact_orders fo ON foi.orderNumber = fo.orderNumber
                        WHERE fo.employee = :emp
                        AND fo.order_date BETWEEN :start AND :end
                    """),
                    {"emp": emp["employee"], "start": start_date, "end": end_date},
                ).scalar_one()
                emp["bottles_sold"] = int(bottles or 0)
                emp["avg_order_value"] = float(emp["total_sales"] or 0) / max(1, int(emp["order_count"] or 1))
                result.append(emp)
            
            return result
    except OperationalError:
        return []


def get_product_reporting(start_date: str, end_date: str, limit: int = 20) -> list[dict]:
    """Get product/SKU reporting with sales and rankings."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        foi.product_sku,
                        foi.product_title,
                        SUM(foi.qty) as total_qty,
                        SUM(foi.revenue) as total_revenue,
                        AVG(foi.unit_price) as avg_price
                    FROM fact_order_items foi
                    JOIN fact_orders fo ON foi.orderNumber = fo.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    GROUP BY foi.product_sku, foi.product_title
                    ORDER BY total_revenue DESC
                    LIMIT :limit
                """),
                {"start": start_date, "end": end_date, "limit": limit},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_day(start_date: str, end_date: str) -> list[dict]:
    """Get daily sales for bar chart."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        DATE(order_date) as date,
                        SUM(total) as sales,
                        COUNT(DISTINCT orderNumber) as order_count
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                    GROUP BY DATE(order_date)
                    ORDER BY date
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_channel(start_date: str, end_date: str) -> list[dict]:
    """Get sales by channel for pie chart."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        channel,
                        SUM(total) as sales,
                        COUNT(DISTINCT orderNumber) as order_count
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                    GROUP BY channel
                    ORDER BY sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_customer_type(start_date: str, end_date: str) -> list[dict]:
    """Get sales by customer type for pie chart."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        customer_type,
                        SUM(total) as sales,
                        COUNT(DISTINCT orderNumber) as order_count
                    FROM fact_orders
                    WHERE order_date BETWEEN :start AND :end
                    GROUP BY customer_type
                    ORDER BY sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


# ============================================================================
# Comprehensive Report Query Functions for Yearly/Monthly/Daily Reports
# ============================================================================

def _is_tasting_room_order() -> str:
    """Helper SQL condition to identify Tasting Room orders."""
    return """(fo.channel = 'Tasting Room' OR fo.orderSource LIKE '%Tasting Room%' 
               OR fo.orderSource LIKE '%Point of Sale%' OR fo.saleLocation LIKE '%Tasting%'
               OR fo.saleLocation LIKE '%TR%')"""


def _is_wine_club_order() -> str:
    """Helper SQL condition to identify Wine Club orders."""
    return """(fo.channel = 'Wine Club' OR fo.orderSource LIKE '%Wine Club%' 
               OR fo.orderSource LIKE '%Club%' OR fo.customer_type = 'Club Member')"""


def get_tr_sales_mtd(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get Tasting Room Sales MTD with comparison to prior period."""
    engine = create_engine(_database_url(), future=True)
    tr_condition = _is_tasting_room_order()
    try:
        with engine.begin() as conn:
            current = conn.execute(
                text(f"""
                    SELECT COALESCE(SUM(fo.total), 0) as sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {tr_condition}
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            
            previous = 0
            if prev_start and prev_end:
                previous = conn.execute(
                    text(f"""
                        SELECT COALESCE(SUM(fo.total), 0) as sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND {tr_condition}
                    """),
                    {"start": prev_start, "end": prev_end},
                ).scalar_one() or 0
            
            return {
                "current": float(current or 0),
                "previous": float(previous),
                "delta": float(current or 0) - float(previous),
                "delta_pct": ((float(current or 0) - float(previous)) / float(previous) * 100) if previous > 0 else 0
            }
    except OperationalError:
        return {"current": 0.0, "previous": 0.0, "delta": 0.0, "delta_pct": 0.0}


def get_tasters_count(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get tasters count (distinct customers with TR orders) with comparison."""
    engine = create_engine(_database_url(), future=True)
    tr_condition = _is_tasting_room_order()
    try:
        with engine.begin() as conn:
            # Count distinct customers with TR orders (tasters)
            current = conn.execute(
                text(f"""
                    SELECT COUNT(DISTINCT fo.customerNumber) as count
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {tr_condition}
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            
            previous = 0
            if prev_start and prev_end:
                previous = conn.execute(
                    text(f"""
                        SELECT COUNT(DISTINCT fo.customerNumber) as count
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND {tr_condition}
                    """),
                    {"start": prev_start, "end": prev_end},
                ).scalar_one() or 0
            
            return {
                "current": int(current or 0),
                "previous": int(previous),
                "delta": int(current or 0) - int(previous),
                "delta_pct": ((int(current or 0) - int(previous)) / int(previous) * 100) if previous > 0 else 0
            }
    except OperationalError:
        return {"current": 0, "previous": 0, "delta": 0, "delta_pct": 0}


def get_wc_signups_tr(start_date: str, end_date: str) -> int:
    """Get Wine Club signups from Tasting Room channel."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Count signups where signUpDate is in range
            count = conn.execute(
                text("""
                    SELECT COUNT(*) as count
                    FROM wine_club_members wcm
                    WHERE DATE(wcm.signUpDate) BETWEEN :start AND :end
                    AND EXISTS (
                        SELECT 1 FROM fact_orders fo
                        WHERE fo.customerNumber = wcm.customerNumber
                        AND fo.order_date BETWEEN :start AND :end
                        AND (fo.channel = 'Tasting Room' OR fo.orderSource LIKE '%Tasting Room%'
                             OR fo.orderSource LIKE '%Point of Sale%')
                    )
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            return int(count or 0)
    except OperationalError:
        return 0


def get_wine_aov_tr(start_date: str, end_date: str) -> float:
    """Get Wine AOV for Tasting Room (total sales / tasters)."""
    sales_data = get_tr_sales_mtd(start_date, end_date)
    tasters_data = get_tasters_count(start_date, end_date)
    
    sales = sales_data.get("current", 0)
    tasters = tasters_data.get("current", 0)
    
    return float(sales / tasters) if tasters > 0 else 0.0


def get_wine_order_conversion_rate(start_date: str, end_date: str) -> float:
    """Get Wine Order Conversion Rate (transactions with sales / tasters)."""
    engine = create_engine(_database_url(), future=True)
    tr_condition = _is_tasting_room_order()
    try:
        with engine.begin() as conn:
            # Count transactions with sales (orders with total > 0)
            transactions_with_sales = conn.execute(
                text(f"""
                    SELECT COUNT(DISTINCT fo.orderNumber) as count
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {tr_condition}
                    AND fo.total > 0
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one() or 0
            
            # Count tasters
            tasters_data = get_tasters_count(start_date, end_date)
            tasters = tasters_data.get("current", 0)
            
            return (float(transactions_with_sales) / float(tasters) * 100) if tasters > 0 else 0.0
    except OperationalError:
        return 0.0


def get_sales_by_day_tr(start_date: str, end_date: str) -> list[dict]:
    """Get daily sales for Tasting Room."""
    engine = create_engine(_database_url(), future=True)
    tr_condition = _is_tasting_room_order()
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text(f"""
                    SELECT 
                        fo.order_date as sale_date,
                        SUM(fo.total) as daily_sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {tr_condition}
                    GROUP BY fo.order_date
                    ORDER BY sale_date
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_associate_tr(start_date: str, end_date: str) -> list[dict]:
    """Get sales by associate for Tasting Room with tips, bottles, AOV, WC signups."""
    engine = create_engine(_database_url(), future=True)
    tr_condition = _is_tasting_room_order()
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text(f"""
                    SELECT 
                        COALESCE(fo.employee, 'Unknown') as associate,
                        COUNT(DISTINCT fo.orderNumber) as order_count,
                        SUM(fo.total) as total_sales,
                        COALESCE(SUM(fo.tips), 0) as total_tips,
                        AVG(fo.total) as avg_order_value
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {tr_condition}
                    AND fo.employee IS NOT NULL
                    GROUP BY fo.employee
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            
            result = []
            for row in rows:
                emp = dict(row)
                associate_name = emp["associate"]
                
                # Get bottles sold for this associate
                bottles = conn.execute(
                    text(f"""
                        SELECT COALESCE(SUM(foi.qty), 0) as bottles
                        FROM fact_order_items foi
                        JOIN fact_orders fo ON foi.orderNumber = fo.orderNumber
                        WHERE fo.employee = :emp
                        AND fo.order_date BETWEEN :start AND :end
                        AND {tr_condition}
                    """),
                    {"emp": associate_name, "start": start_date, "end": end_date},
                ).scalar_one() or 0
                
                # Get WC signups for this associate (customers who signed up during period)
                wc_signups = conn.execute(
                    text("""
                        SELECT COUNT(DISTINCT wcm.customerNumber) as count
                        FROM wine_club_members wcm
                        WHERE DATE(wcm.signUpDate) BETWEEN :start AND :end
                        AND EXISTS (
                            SELECT 1 FROM fact_orders fo
                            WHERE fo.customerNumber = wcm.customerNumber
                            AND fo.employee = :emp
                            AND fo.order_date BETWEEN :start AND :end
                        )
                    """),
                    {"emp": associate_name, "start": start_date, "end": end_date},
                ).scalar_one() or 0
                
                emp["bottles_sold"] = int(bottles)
                emp["wc_signups"] = int(wc_signups)
                result.append(emp)
            
            return result
    except OperationalError:
        return []


def get_sales_by_customer_type_tr(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get sales by customer type for Tasting Room with performance comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            current = conn.execute(
                text(f"""
                    SELECT 
                        COALESCE(fo.customer_type, 'Other') as customer_type,
                        SUM(fo.total) as total_sales,
                        COUNT(DISTINCT fo.orderNumber) as order_count
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_tasting_room_order()}
                    GROUP BY fo.customer_type
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            
            previous = []
            if prev_start and prev_end:
                previous = conn.execute(
                    text(f"""
                        SELECT 
                            COALESCE(fo.customer_type, 'Other') as customer_type,
                            SUM(fo.total) as total_sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND {_is_tasting_room_order()}
                        GROUP BY fo.customer_type
                    """),
                    {"start": prev_start, "end": prev_end},
                ).mappings().all()
            
            current_dict = {row["customer_type"]: dict(row) for row in current}
            prev_dict = {row["customer_type"]: dict(row) for row in previous}
            
            return {
                "current": current_dict,
                "previous": prev_dict,
                "combined": [
                    {
                        "customer_type": ct,
                        "current_sales": float(current_dict.get(ct, {}).get("total_sales", 0)),
                        "previous_sales": float(prev_dict.get(ct, {}).get("total_sales", 0)),
                        "delta": float(current_dict.get(ct, {}).get("total_sales", 0)) - float(prev_dict.get(ct, {}).get("total_sales", 0)),
                        "delta_pct": (
                            ((float(current_dict.get(ct, {}).get("total_sales", 0)) - float(prev_dict.get(ct, {}).get("total_sales", 0))) 
                             / float(prev_dict.get(ct, {}).get("total_sales", 1)) * 100) 
                            if prev_dict.get(ct, {}).get("total_sales", 0) > 0 else 0
                        )
                    }
                    for ct in set(list(current_dict.keys()) + list(prev_dict.keys()))
                ]
            }
    except OperationalError:
        return {"current": {}, "previous": {}, "combined": []}


def get_sales_by_order_type_tr(start_date: str, end_date: str) -> list[dict]:
    """Get sales by order type (Bottle, Food, Tastings) for Tasting Room."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Map product types/categories to order types
            rows = conn.execute(
                text(f"""
                    SELECT 
                        CASE 
                            WHEN foi.product_type LIKE '%wine%' OR foi.product_type LIKE '%Wine%' 
                                 OR foi.product_category LIKE '%wine%' OR foi.product_category LIKE '%Wine%'
                                 OR foi.product_category LIKE '%Bottle%'
                            THEN 'Bottle'
                            WHEN foi.product_type LIKE '%tasting%' OR foi.product_type LIKE '%Tasting%'
                                 OR foi.product_category LIKE '%tasting%' OR foi.product_category LIKE '%Tasting%'
                            THEN 'Tastings'
                            WHEN foi.product_type LIKE '%food%' OR foi.product_type LIKE '%Food%'
                                 OR foi.product_category LIKE '%food%' OR foi.product_category LIKE '%Food%'
                                 OR foi.product_category LIKE '%Charcuterie%'
                            THEN 'Food'
                            ELSE 'Other'
                        END as order_type,
                        SUM(foi.revenue) as total_sales
                    FROM fact_orders fo
                    JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_tasting_room_order()}
                    GROUP BY order_type
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_product_tr(start_date: str, end_date: str, limit: int = 10) -> list[dict]:
    """Get top products for Tasting Room."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text(f"""
                    SELECT 
                        foi.product_title as product,
                        SUM(foi.revenue) as sales,
                        SUM(foi.qty) as qty
                    FROM fact_orders fo
                    JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_tasting_room_order()}
                    GROUP BY foi.product_title
                    ORDER BY sales DESC
                    LIMIT :limit
                """),
                {"start": start_date, "end": end_date, "limit": limit},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_department_tr(start_date: str, end_date: str) -> list[dict]:
    """Get sales by department for Tasting Room."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Use product_category as department proxy
            rows = conn.execute(
                text(f"""
                    SELECT 
                        COALESCE(foi.product_category, 'Other') as department,
                        SUM(foi.revenue) as total_sales,
                        SUM(foi.qty) as quantity
                    FROM fact_orders fo
                    JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_tasting_room_order()}
                    GROUP BY foi.product_category
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_wc_sales_ytd(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get Wine Club Sales YTD with comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            current = conn.execute(
                text(f"""
                    SELECT COALESCE(SUM(fo.total), 0) as sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_wine_club_order()}
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            
            previous = 0
            if prev_start and prev_end:
                previous = conn.execute(
                    text(f"""
                        SELECT COALESCE(SUM(fo.total), 0) as sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND {_is_wine_club_order()}
                    """),
                    {"start": prev_start, "end": prev_end},
                ).scalar_one() or 0
            
            return {
                "current": float(current or 0),
                "previous": float(previous),
                "delta": float(current or 0) - float(previous),
                "delta_pct": ((float(current or 0) - float(previous)) / float(previous) * 100) if previous > 0 else 0
            }
    except OperationalError:
        return {"current": 0.0, "previous": 0.0, "delta": 0.0, "delta_pct": 0.0}


def get_wc_active_members_ytd(end_date: str, prev_end_date: str = None) -> dict:
    """Get Wine Club Active Members YTD (snapshot at end_date)."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            current = conn.execute(
                text("""
                    SELECT COUNT(*) as count
                    FROM wine_club_members
                    WHERE (cancelDate IS NULL OR cancelDate = '')
                    AND (signUpDate IS NULL OR DATE(signUpDate) <= :end_date)
                """),
                {"end_date": end_date},
            ).scalar_one() or 0
            
            previous = 0
            if prev_end_date:
                previous = conn.execute(
                    text("""
                        SELECT COUNT(*) as count
                        FROM wine_club_members
                        WHERE (cancelDate IS NULL OR cancelDate = '')
                        AND (signUpDate IS NULL OR DATE(signUpDate) <= :end_date)
                    """),
                    {"end_date": prev_end_date},
                ).scalar_one() or 0
            
            return {
                "current": int(current),
                "previous": int(previous),
                "delta": int(current) - int(previous),
                "delta_pct": ((int(current) - int(previous)) / int(previous) * 100) if previous > 0 else 0
            }
    except OperationalError:
        return {"current": 0, "previous": 0, "delta": 0, "delta_pct": 0}


def get_wc_signups_ytd(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get Wine Club Signups YTD with comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            current = conn.execute(
                text("""
                    SELECT COUNT(*) as count
                    FROM wine_club_members
                    WHERE DATE(signUpDate) BETWEEN :start AND :end
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one() or 0
            
            previous = 0
            if prev_start and prev_end:
                previous = conn.execute(
                    text("""
                        SELECT COUNT(*) as count
                        FROM wine_club_members
                        WHERE DATE(signUpDate) BETWEEN :start AND :end
                    """),
                    {"start": prev_start, "end": prev_end},
                ).scalar_one() or 0
            
            return {
                "current": int(current),
                "previous": int(previous),
                "delta": int(current) - int(previous),
                "delta_pct": ((int(current) - int(previous)) / int(previous) * 100) if previous > 0 else 0
            }
    except OperationalError:
        return {"current": 0, "previous": 0, "delta": 0, "delta_pct": 0}


def get_wc_added_cancelled_on_hold_ytd(start_date: str, end_date: str) -> dict:
    """Get Wine Club Added, Cancelled, and On Hold counts for YTD."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # Added (signups in period)
            added = conn.execute(
                text("""
                    SELECT COUNT(*) as count
                    FROM wine_club_members
                    WHERE DATE(signUpDate) BETWEEN :start AND :end
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one() or 0
            
            # Cancelled (cancellations in period)
            cancelled = conn.execute(
                text("""
                    SELECT COUNT(*) as count
                    FROM wine_club_members
                    WHERE DATE(cancelDate) BETWEEN :start AND :end
                    AND cancelDate IS NOT NULL AND cancelDate != ''
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one() or 0
            
            # On Hold - placeholder (needs proper status field)
            on_hold = 0
            
            return {
                "added": int(added),
                "cancelled": int(cancelled),
                "on_hold": int(on_hold)
            }
    except OperationalError:
        return {"added": 0, "cancelled": 0, "on_hold": 0}


def get_wc_avg_metrics(year: int) -> dict:
    """Get Wine Club average metrics: AOV, Avg Tenure, Lifetime Value, Conversion Rate."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            year_start = f"{year}-01-01"
            year_end = f"{year}-12-31"
            
            # Wine AOV (average order value for WC orders)
            wc_aov = conn.execute(
                text(f"""
                    SELECT AVG(fo.total) as aov
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_wine_club_order()}
                """),
                {"start": year_start, "end": year_end},
            ).scalar_one() or 0
            
            # Avg Tenure (average months since signup for active members)
            avg_tenure = conn.execute(
                text("""
                    SELECT AVG(
                        (julianday('now') - julianday(signUpDate)) / 30.0
                    ) as tenure
                    FROM wine_club_members
                    WHERE cancelDate IS NULL OR cancelDate = ''
                    AND signUpDate IS NOT NULL
                """),
            ).scalar_one() or 0
            
            # Avg Lifetime Value (average total revenue per member)
            avg_ltv = conn.execute(
                text(f"""
                    SELECT AVG(member_sales.total_sales) as avg_ltv
                    FROM (
                        SELECT 
                            fo.customerNumber,
                            SUM(fo.total) as total_sales
                        FROM fact_orders fo
                        WHERE {_is_wine_club_order()}
                        GROUP BY fo.customerNumber
                    ) member_sales
                """),
            ).scalar_one() or 0
            
            # Conversion Rate (signups / tasters)
            conversion_data = get_wine_club_conversion_rate(year_start, year_end)
            
            return {
                "wine_aov": float(wc_aov),
                "avg_tenure_months": float(avg_tenure),
                "avg_lifetime_value": float(avg_ltv),
                "conversion_rate": conversion_data.get("conversion_rate", 0.0)
            }
    except OperationalError:
        return {"wine_aov": 0.0, "avg_tenure_months": 0.0, "avg_lifetime_value": 0.0, "conversion_rate": 0.0}


def get_wc_sales_by_month(year: int, prev_year: int = None) -> dict:
    """Get Wine Club sales by month for a year with prior year comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            year_start = f"{year}-01-01"
            year_end = f"{year}-12-31"
            
            current = conn.execute(
                text(f"""
                    SELECT 
                        strftime('%Y-%m', fo.order_date) as month,
                        SUM(fo.total) as monthly_sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_wine_club_order()}
                    GROUP BY month
                    ORDER BY month
                """),
                {"start": year_start, "end": year_end},
            ).mappings().all()
            
            previous = []
            if prev_year:
                prev_year_start = f"{prev_year}-01-01"
                prev_year_end = f"{prev_year}-12-31"
                previous = conn.execute(
                    text(f"""
                        SELECT 
                            strftime('%Y-%m', fo.order_date) as month,
                            SUM(fo.total) as monthly_sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND {_is_wine_club_order()}
                        GROUP BY month
                        ORDER BY month
                    """),
                    {"start": prev_year_start, "end": prev_year_end},
                ).mappings().all()
            
            return {
                "current": [dict(r) for r in current],
                "previous": [dict(r) for r in previous]
            }
    except OperationalError:
        return {"current": [], "previous": []}


def get_wc_active_members_trend(year: int) -> list[dict]:
    """Get Wine Club active members monthly snapshot trend."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            year_start = f"{year}-01-01"
            year_end = f"{year}-12-31"
            
            # Get monthly snapshots - simplified approach
            rows = conn.execute(
                text("""
                    SELECT 
                        strftime('%Y-%m', DATE(wcm.signUpDate)) as month,
                        COUNT(DISTINCT wcm.id) as active_members
                    FROM wine_club_members wcm
                    WHERE DATE(wcm.signUpDate) BETWEEN :start AND :end
                    AND (wcm.cancelDate IS NULL OR wcm.cancelDate = '')
                    GROUP BY month
                    ORDER BY month
                """),
                {"start": year_start, "end": year_end},
            ).mappings().all()
            
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_wc_conversion_rate_trend(year: int, prev_year: int = None) -> dict:
    """Get TR/WC conversion rate monthly trend."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            year_start = f"{year}-01-01"
            year_end = f"{year}-12-31"
            
            # Get monthly tasters and signups
            current = conn.execute(
                text(f"""
                    SELECT 
                        strftime('%Y-%m', fo.order_date) as month,
                        COUNT(DISTINCT fo.customerNumber) as tasters
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND {_is_tasting_room_order()}
                    GROUP BY month
                    ORDER BY month
                """),
                {"start": year_start, "end": year_end},
            ).mappings().all()
            
            signups = conn.execute(
                text("""
                    SELECT 
                        strftime('%Y-%m', wcm.signUpDate) as month,
                        COUNT(*) as signups
                    FROM wine_club_members wcm
                    WHERE DATE(wcm.signUpDate) BETWEEN :start AND :end
                    GROUP BY month
                    ORDER BY month
                """),
                {"start": year_start, "end": year_end},
            ).mappings().all()
            
            # Combine and calculate conversion rates
            tasters_dict = {row["month"]: row["tasters"] for row in current}
            signups_dict = {row["month"]: row["signups"] for row in signups}
            
            months = sorted(set(list(tasters_dict.keys()) + list(signups_dict.keys())))
            current_rates = [
                {
                    "month": month,
                    "tasters": tasters_dict.get(month, 0),
                    "signups": signups_dict.get(month, 0),
                    "conversion_rate": (signups_dict.get(month, 0) / tasters_dict.get(month, 1) * 100) if tasters_dict.get(month, 0) > 0 else 0
                }
                for month in months
            ]
            
            previous_rates = []
            if prev_year:
                prev_year_start = f"{prev_year}-01-01"
                prev_year_end = f"{prev_year}-12-31"
                
                prev_tasters = conn.execute(
                    text(f"""
                        SELECT 
                            strftime('%Y-%m', fo.order_date) as month,
                            COUNT(DISTINCT fo.customerNumber) as tasters
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND {_is_tasting_room_order()}
                        GROUP BY month
                        ORDER BY month
                    """),
                    {"start": prev_year_start, "end": prev_year_end},
                ).mappings().all()
                
                prev_signups = conn.execute(
                    text("""
                        SELECT 
                            strftime('%Y-%m', wcm.signUpDate) as month,
                            COUNT(*) as signups
                        FROM wine_club_members wcm
                        WHERE DATE(wcm.signUpDate) BETWEEN :start AND :end
                        GROUP BY month
                        ORDER BY month
                    """),
                    {"start": prev_year_start, "end": prev_year_end},
                ).mappings().all()
                
                prev_tasters_dict = {row["month"]: row["tasters"] for row in prev_tasters}
                prev_signups_dict = {row["month"]: row["signups"] for row in prev_signups}
                
                prev_months = sorted(set(list(prev_tasters_dict.keys()) + list(prev_signups_dict.keys())))
                previous_rates = [
                    {
                        "month": month,
                        "tasters": prev_tasters_dict.get(month, 0),
                        "signups": prev_signups_dict.get(month, 0),
                        "conversion_rate": (prev_signups_dict.get(month, 0) / prev_tasters_dict.get(month, 1) * 100) if prev_tasters_dict.get(month, 0) > 0 else 0
                    }
                    for month in prev_months
                ]
            
            return {
                "current": current_rates,
                "previous": previous_rates
            }
    except OperationalError:
        return {"current": [], "previous": []}


def get_top_clubs_by_sales(year: int, limit: int = 10) -> list[dict]:
    """Get top 10 clubs by YTD sales with all metrics."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            year_start = f"{year}-01-01"
            year_end = f"{year}-12-31"
            
            # Get clubs with sales
            rows = conn.execute(
                text(f"""
                    SELECT 
                        wc.clubName as club,
                        COALESCE(SUM(fo.total), 0) as ytd_sales,
                        COUNT(DISTINCT wcm.id) as active_members,
                        COUNT(DISTINCT CASE WHEN wcm.cancelDate IS NULL OR wcm.cancelDate = '' THEN wcm.id END) as on_hold_members,
                        COUNT(DISTINCT CASE WHEN DATE(wcm.signUpDate) BETWEEN :start AND :end THEN wcm.id END) as added_members,
                        COUNT(DISTINCT CASE WHEN DATE(wcm.cancelDate) BETWEEN :start AND :end THEN wcm.id END) as cancelled_members
                    FROM wine_clubs wc
                    LEFT JOIN wine_club_members wcm ON wc.id = wcm.clubId
                    LEFT JOIN fact_orders fo ON fo.customerNumber = wcm.customerNumber
                        AND fo.order_date BETWEEN :start AND :end
                        AND {_is_wine_club_order()}
                    GROUP BY wc.clubName
                    ORDER BY ytd_sales DESC
                    LIMIT :limit
                """),
                {"start": year_start, "end": year_end, "limit": limit},
            ).mappings().all()
            
            result = []
            for row in rows:
                club = dict(row)
                
                # Calculate average tenure for this club
                avg_tenure = conn.execute(
                    text("""
                        SELECT AVG(
                            (julianday('now') - julianday(wcm.signUpDate)) / 30.0
                        ) as tenure
                        FROM wine_club_members wcm
                        JOIN wine_clubs wc ON wcm.clubId = wc.id
                        WHERE wc.clubName = :club
                        AND wcm.signUpDate IS NOT NULL
                    """),
                    {"club": club["club"]},
                ).scalar_one() or 0
                
                club["avg_tenure_months"] = float(avg_tenure)
                result.append(club)
            
            return result
    except OperationalError:
        return []


def get_dtc_sales_mtd(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get All DTC Sales MTD (all channels combined) with comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            # DTC = all sales except wholesale
            current = conn.execute(
                text("""
                    SELECT COALESCE(SUM(fo.total), 0) as sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND (fo.customer_type != 'Wholesale' OR fo.customer_type IS NULL)
                """),
                {"start": start_date, "end": end_date},
            ).scalar_one()
            
            previous = 0
            if prev_start and prev_end:
                previous = conn.execute(
                    text("""
                        SELECT COALESCE(SUM(fo.total), 0) as sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND (fo.customer_type != 'Wholesale' OR fo.customer_type IS NULL)
                    """),
                    {"start": prev_start, "end": prev_end},
                ).scalar_one() or 0
            
            return {
                "current": float(current or 0),
                "previous": float(previous),
                "delta": float(current or 0) - float(previous),
                "delta_pct": ((float(current or 0) - float(previous)) / float(previous) * 100) if previous > 0 else 0
            }
    except OperationalError:
        return {"current": 0.0, "previous": 0.0, "delta": 0.0, "delta_pct": 0.0}


def get_dtc_sales_by_channel(start_date: str, end_date: str, prev_start: str = None, prev_end: str = None) -> dict:
    """Get DTC sales by channel with performance comparison."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            current = conn.execute(
                text("""
                    SELECT 
                        COALESCE(fo.channel, fo.orderSource, 'Other') as channel,
                        SUM(fo.total) as total_sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND (fo.customer_type != 'Wholesale' OR fo.customer_type IS NULL)
                    GROUP BY channel
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            
            previous = []
            if prev_start and prev_end:
                previous = conn.execute(
                    text("""
                        SELECT 
                            COALESCE(fo.channel, fo.orderSource, 'Other') as channel,
                            SUM(fo.total) as total_sales
                        FROM fact_orders fo
                        WHERE fo.order_date BETWEEN :start AND :end
                        AND (fo.customer_type != 'Wholesale' OR fo.customer_type IS NULL)
                        GROUP BY channel
                    """),
                    {"start": prev_start, "end": prev_end},
                ).mappings().all()
            
            current_dict = {row["channel"]: dict(row) for row in current}
            prev_dict = {row["channel"]: dict(row) for row in previous}
            
            return {
                "current": current_dict,
                "previous": prev_dict,
                "combined": [
                    {
                        "channel": ch,
                        "current_sales": float(current_dict.get(ch, {}).get("total_sales", 0)),
                        "previous_sales": float(prev_dict.get(ch, {}).get("total_sales", 0)),
                        "delta": float(current_dict.get(ch, {}).get("total_sales", 0)) - float(prev_dict.get(ch, {}).get("total_sales", 0)),
                        "delta_pct": (
                            ((float(current_dict.get(ch, {}).get("total_sales", 0)) - float(prev_dict.get(ch, {}).get("total_sales", 0))) 
                             / float(prev_dict.get(ch, {}).get("total_sales", 1)) * 100) 
                            if prev_dict.get(ch, {}).get("total_sales", 0) > 0 else 0
                        )
                    }
                    for ch in set(list(current_dict.keys()) + list(prev_dict.keys()))
                ]
            }
    except OperationalError:
        return {"current": {}, "previous": {}, "combined": []}


def get_dtc_sales_by_day(start_date: str, end_date: str) -> list[dict]:
    """Get daily sales for All DTC."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        fo.order_date as sale_date,
                        SUM(fo.total) as daily_sales
                    FROM fact_orders fo
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND (fo.customer_type != 'Wholesale' OR fo.customer_type IS NULL)
                    GROUP BY fo.order_date
                    ORDER BY sale_date
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []



