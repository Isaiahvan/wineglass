from __future__ import annotations

"""Utility script to backfill `organization_id` columns into existing SQLite tables.

This helps upgrade databases that were created before multi-tenant support.
"""

from pathlib import Path
import sqlite3


TABLES_WITH_ORG_COLUMN = [
    "organizations",
    "users",
    "sessions",
    "subscriptions",
    "payment_history",
    "customers",
    "catalog",
    "orders",
    "order_line_items",
    "reservations",
    "wine_clubs",
    "wine_club_members",
    "club_member_monthly",
    "sync_errors",
    "fact_orders",
    "fact_order_items",
    "dashboard_views",
    "widget_permissions",
    "user_roles",
    "query_cache",
]

DEFAULT_ORG_ID = "default_org"


def ensure_organization_id_columns(db_path: Path) -> None:
    if not db_path.exists():
        raise SystemExit(f"Database not found at {db_path}")

    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        conn.execute("PRAGMA foreign_keys=OFF")

        for table in TABLES_WITH_ORG_COLUMN:
            try:
                columns = [row[1] for row in cursor.execute(f"PRAGMA table_info({table})")]
            except sqlite3.OperationalError as exc:
                print(f"Skipping {table}: {exc}")
                continue

            if "organization_id" in columns:
                continue

            print(f"Adding organization_id column to {table}")
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN organization_id TEXT")
            cursor.execute(
                f"UPDATE {table} SET organization_id = ? WHERE organization_id IS NULL",
                (DEFAULT_ORG_ID,),
            )

        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    db_path = Path(__file__).resolve().parent.parent / "orderport.db"
    print(f"Updating database: {db_path}")
    ensure_organization_id_columns(db_path)
    print("Done.")

