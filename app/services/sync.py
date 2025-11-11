from __future__ import annotations

import os
from pathlib import Path
from datetime import datetime
from typing import Optional
from dotenv import load_dotenv

from .api_client import OrderPortClient
from .orderport_fetchers import (
    get_catalog,
    get_customers,
    get_customers_bulk,
    get_order_data,
    get_reservations,
    get_wine_club_member_by_month_report,
    get_wine_clubs_and_members,
    normalize_catalog,
    normalize_customers,
    normalize_orders_and_items,
    normalize_reservations,
    normalize_wine_clubs_and_members,
)
from app.db import repo
from app.services.transformations import transform_orders_to_facts
import json


def _ensure_client() -> OrderPortClient:
    # Ensure .env is loaded (in case it was updated)
    root_dir = Path(__file__).resolve().parents[2]
    env_path = root_dir / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=True)
    return OrderPortClient()


def sync_customers(client_id: int, updated_after: Optional[str] = None, updated_before: Optional[str] = None) -> int:
    client = _ensure_client()
    data = get_customers(client, client_id, updated_after, updated_before)
    rows = normalize_customers(data)
    return repo.upsert_customers(rows)


def sync_customers_bulk(client_id: int) -> int:
    """Sync ALL customers using bulk endpoint - recommended for complete data sync."""
    client = _ensure_client()
    data = get_customers_bulk(client, client_id)
    rows = normalize_customers(data)
    return repo.upsert_customers(rows)


def sync_catalog(client_id: int, updated_after: Optional[str] = None, updated_before: Optional[str] = None) -> int:
    client = _ensure_client()
    data = get_catalog(client, client_id, updated_after, updated_before)
    rows = normalize_catalog(data)
    return repo.upsert_catalog(rows)


def sync_reservations(client_id: int, start_date: Optional[str], end_date: Optional[str]) -> int:
    client = _ensure_client()
    data = get_reservations(client, client_id, start_date, end_date)
    rows = normalize_reservations(data)
    return repo.upsert_reservations(rows)


def sync_orders_for_date(client_id: int, date_mm_dd_yyyy: str) -> tuple[int, int]:
    client = _ensure_client()
    data = get_order_data(client, client_id, date_mm_dd_yyyy)
    orders, items = normalize_orders_and_items(data)
    return repo.upsert_orders(orders, items)


def sync_orders_for_date_range(client_id: int, start_date: str, end_date: str, progress_callback=None) -> tuple[int, int]:
    """Sync orders for a date range. start_date and end_date should be in YYYY-MM-DD format.
    
    Args:
        client_id: OrderPort client ID
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        progress_callback: Optional callback function(current_day, total_days, date_str) for progress updates
    
    Returns: (total_orders_count, total_items_count)
    """
    from datetime import datetime, timedelta
    
    # Parse dates
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    
    total_orders = 0
    total_items = 0
    current = start
    
    # Calculate total days for progress
    total_days = (end - start).days + 1
    current_day = 0
    
    # Iterate through each day
    while current <= end:
        current_day += 1
        date_str = current.strftime("%m/%d/%Y")  # API expects MM/DD/YYYY format
        
        # Call progress callback if provided
        if progress_callback:
            progress_callback(current_day, total_days, date_str)
        
        try:
            orders, items = sync_orders_for_date(client_id, date_str)
            total_orders += orders
            total_items += items
        except Exception as ex:
            # Log error but continue with other dates
            repo.log_sync_error(
                "GetOrderData",
                json.dumps({"clientId": client_id, "Date": date_str}, default=str),
                getattr(getattr(ex, "response", None), "status_code", None),
                str(ex),
                datetime.utcnow().isoformat() + "Z",
            )
        
        current += timedelta(days=1)
    
    return total_orders, total_items


def sync_wine_clubs(client_id: int) -> tuple[int, int]:
    client = _ensure_client()
    data = get_wine_clubs_and_members(client, client_id)
    clubs, members = normalize_wine_clubs_and_members(data)
    return repo.upsert_wine_clubs(clubs, members)


def sync_wine_club_member_monthly(client_id: int, year: int) -> int:
    client = _ensure_client()
    data = get_wine_club_member_by_month_report(client, client_id, year)
    # Data is already flat; upsert as-is
    return repo.upsert_member_monthly(data)


def sync_all(cfg: dict) -> dict:
    """Run a single sync pass for key datasets based on config defaults.

    Returns a summary dict of counts.
    """
    client_id_value = cfg.get("clientId")
    if client_id_value in (None, ""):
        raise ValueError("Missing clientId in config.yaml")
    client_id = int(client_id_value)
    defaults = (cfg.get("defaults") or {})

    customers_cfg = defaults.get("customers") or {}
    reservations_cfg = defaults.get("reservations") or {}
    orders_cfg = defaults.get("orders") or {}

    summary = {"errors": []}

    # Customers: use updatedAfter/Before if provided
    try:
        summary["customers"] = sync_customers(
            client_id,
            customers_cfg.get("updatedAfter"),
            customers_cfg.get("updatedBefore"),
        )
    except Exception as ex:
        repo.log_sync_error(
            "GetCustomers",
            json.dumps({"clientId": client_id, **customers_cfg}, default=str),
            getattr(getattr(ex, "response", None), "status_code", None),
            str(ex),
            datetime.utcnow().isoformat() + "Z",
        )
        summary["errors"].append({"endpoint": "GetCustomers", "error": str(ex)})

    # Catalog: full for now (updatedAfter could be used similarly)
    try:
        summary["catalog"] = sync_catalog(client_id)
    except Exception as ex:
        repo.log_sync_error(
            "GetCatalog",
            json.dumps({"clientId": client_id}, default=str),
            getattr(getattr(ex, "response", None), "status_code", None),
            str(ex),
            datetime.utcnow().isoformat() + "Z",
        )
        summary["errors"].append({"endpoint": "GetCatalog", "error": str(ex)})

    # Reservations by range
    try:
        summary["reservations"] = sync_reservations(
            client_id,
            reservations_cfg.get("startDate"),
            reservations_cfg.get("endDate"),
        )
    except Exception as ex:
        repo.log_sync_error(
            "GetReservations",
            json.dumps({"clientId": client_id, **reservations_cfg}, default=str),
            getattr(getattr(ex, "response", None), "status_code", None),
            str(ex),
            datetime.utcnow().isoformat() + "Z",
        )
        summary["errors"].append({"endpoint": "GetReservations", "error": str(ex)})

    # Orders: support single date or date range
    orders_cfg = defaults.get("orders") or {}
    if orders_cfg.get("dateRange"):
        # Date range sync
        start_date = orders_cfg.get("dateRange", {}).get("start")
        end_date = orders_cfg.get("dateRange", {}).get("end")
        if start_date and end_date:
            try:
                summary["orders"], summary["order_items"] = sync_orders_for_date_range(
                    client_id, start_date, end_date
                )
            except Exception as ex:
                summary["errors"].append({"endpoint": "GetOrderData (range)", "error": str(ex)})
                summary["orders"], summary["order_items"] = (0, 0)
        else:
            summary["orders"], summary["order_items"] = (0, 0)
    elif orders_cfg.get("date"):
        # Single date sync
        day = orders_cfg.get("date")
        try:
            summary["orders"], summary["order_items"] = sync_orders_for_date(client_id, day)
        except Exception as ex:
            repo.log_sync_error(
                "GetOrderData",
                json.dumps({"clientId": client_id, "Date": day}, default=str),
                getattr(getattr(ex, "response", None), "status_code", None),
                str(ex),
                datetime.utcnow().isoformat() + "Z",
            )
            summary["errors"].append({"endpoint": "GetOrderData", "error": str(ex)})
            summary["orders"], summary["order_items"] = (0, 0)
    else:
        summary["orders"], summary["order_items"] = (0, 0)

    # Wine clubs and monthly report
    try:
        clubs_count, members_count = sync_wine_clubs(client_id)
        summary["clubs"] = clubs_count
        summary["club_members"] = members_count
    except Exception as ex:
        repo.log_sync_error(
            "GetWineClubsAndMembers",
            json.dumps({"clientId": client_id}, default=str),
            getattr(getattr(ex, "response", None), "status_code", None),
            str(ex),
            datetime.utcnow().isoformat() + "Z",
        )
        summary["errors"].append({"endpoint": "GetWineClubsAndMembers", "error": str(ex)})
        summary["clubs"], summary["club_members"] = (0, 0)

    # Monthly member report year: try current year
    year = int(datetime.utcnow().strftime("%Y"))
    try:
        summary["club_member_monthly"] = sync_wine_club_member_monthly(client_id, year)
    except Exception as ex:
        repo.log_sync_error(
            "GetWineClubMemberByMonthReport",
            json.dumps({"clientId": client_id, "year": year}, default=str),
            getattr(getattr(ex, "response", None), "status_code", None),
            str(ex),
            datetime.utcnow().isoformat() + "Z",
        )
        summary["errors"].append({"endpoint": "GetWineClubMemberByMonthReport", "error": str(ex)})
        summary["club_member_monthly"] = 0

    # Transform orders into fact tables for reporting
    try:
        fact_orders, fact_items = transform_orders_to_facts()
        summary["fact_orders"] = fact_orders
        summary["fact_items"] = fact_items
    except Exception as ex:
        summary["errors"].append({"endpoint": "TransformToFacts", "error": str(ex)})
    
    # Record sync timestamp
    repo.set_meta("last_sync", datetime.utcnow().isoformat() + "Z")

    return summary


