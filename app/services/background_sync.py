"""Background sync manager for all OrderPort data syncs."""
import threading
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable, Dict, Any
from enum import Enum

SYNC_STATE_FILE = Path(__file__).resolve().parents[2] / ".sync_state.json"


class SyncType(Enum):
    """Types of sync operations."""
    ORDERS = "orders"
    CUSTOMERS = "customers"
    CUSTOMERS_BULK = "customers_bulk"
    CATALOG = "catalog"
    RESERVATIONS = "reservations"
    WINE_CLUBS = "wine_clubs"
    WINE_CLUB_MONTHLY = "wine_club_monthly"
    SYNC_ALL = "sync_all"


class BackgroundSyncManager:
    """Manages background sync operations for all data types."""
    
    def __init__(self):
        self._sync_threads: Dict[str, threading.Thread] = {}
        self._sync_states = self._load_state()
    
    def _load_state(self) -> dict:
        """Load sync state from file."""
        if SYNC_STATE_FILE.exists():
            try:
                with open(SYNC_STATE_FILE, "r") as f:
                    data = json.load(f)
                    # Ensure all sync types have state
                    return self._initialize_states(data)
            except:
                pass
        return self._initialize_states({})
    
    def _initialize_states(self, existing_data: dict) -> dict:
        """Initialize state structure for all sync types."""
        states = {}
        for sync_type in SyncType:
            sync_key = sync_type.value
            states[sync_key] = existing_data.get(sync_key, {
                "is_running": False,
                "progress": 0.0,
                "current_item": 0,
                "total_items": 0,
                "current_status": "",
                "start_time": None,
                "count": 0,
                "error": None,
                "sync_type": sync_key
            })
        return states
    
    def _save_state(self):
        """Save sync state to file."""
        try:
            with open(SYNC_STATE_FILE, "w") as f:
                json.dump(self._sync_states, f, indent=2, default=str)
        except TypeError as e:
            # If there's a serialization error, try to identify the problematic field
            print(f"Error saving sync state: {e}")
            # Remove non-serializable fields and try again
            sanitized_states = {}
            for key, state in self._sync_states.items():
                sanitized_state = {}
                for k, v in state.items():
                    try:
                        json.dumps(v)
                        sanitized_state[k] = v
                    except TypeError:
                        sanitized_state[k] = str(v) if v is not None else None
                sanitized_states[key] = sanitized_state
            with open(SYNC_STATE_FILE, "w") as f:
                json.dump(sanitized_states, f, indent=2)
    
    def start_orders_sync(self, client_id: int, start_date: str, end_date: str) -> bool:
        """Start a background orders sync operation."""
        sync_key = SyncType.ORDERS.value
        if self.is_running(sync_key):
            return False
        
        # Reset state
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 0,
            "current_status": f"Starting sync from {start_date} to {end_date}",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id,
            "start_date": start_date,
            "end_date": end_date
        }
        self._save_state()
        
        # Start thread
        thread = threading.Thread(
            target=self._run_orders_sync,
            args=(client_id, start_date, end_date),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def start_customers_sync(self, client_id: int, updated_after: Optional[str] = None, updated_before: Optional[str] = None) -> bool:
        """Start a background customers sync operation."""
        sync_key = SyncType.CUSTOMERS.value
        if self.is_running(sync_key):
            return False
        
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 1,
            "current_status": "Fetching customers from API...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id,
            "updated_after": updated_after,
            "updated_before": updated_before
        }
        self._save_state()
        
        thread = threading.Thread(
            target=self._run_customers_sync,
            args=(client_id, updated_after, updated_before),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def start_customers_bulk_sync(self, client_id: int) -> bool:
        """Start a background bulk customers sync operation."""
        sync_key = SyncType.CUSTOMERS_BULK.value
        if self.is_running(sync_key):
            return False
        
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 1,
            "current_status": "Fetching all customers from API...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id
        }
        self._save_state()
        
        thread = threading.Thread(
            target=self._run_customers_bulk_sync,
            args=(client_id,),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def start_catalog_sync(self, client_id: int, updated_after: Optional[str] = None, updated_before: Optional[str] = None) -> bool:
        """Start a background catalog sync operation."""
        sync_key = SyncType.CATALOG.value
        if self.is_running(sync_key):
            return False
        
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 1,
            "current_status": "Fetching catalog from API...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id,
            "updated_after": updated_after,
            "updated_before": updated_before
        }
        self._save_state()
        
        thread = threading.Thread(
            target=self._run_catalog_sync,
            args=(client_id, updated_after, updated_before),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def start_reservations_sync(self, client_id: int, start_date: str, end_date: str) -> bool:
        """Start a background reservations sync operation."""
        sync_key = SyncType.RESERVATIONS.value
        if self.is_running(sync_key):
            return False
        
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 1,
            "current_status": f"Fetching reservations from {start_date} to {end_date}...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id,
            "start_date": start_date,
            "end_date": end_date
        }
        self._save_state()
        
        thread = threading.Thread(
            target=self._run_reservations_sync,
            args=(client_id, start_date, end_date),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def start_wine_clubs_sync(self, client_id: int) -> bool:
        """Start a background wine clubs sync operation."""
        sync_key = SyncType.WINE_CLUBS.value
        if self.is_running(sync_key):
            return False
        
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 1,
            "current_status": "Fetching wine clubs and members...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id
        }
        self._save_state()
        
        thread = threading.Thread(
            target=self._run_wine_clubs_sync,
            args=(client_id,),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def start_wine_club_monthly_sync(self, client_id: int, year: int) -> bool:
        """Start a background wine club monthly report sync operation."""
        sync_key = SyncType.WINE_CLUB_MONTHLY.value
        if self.is_running(sync_key):
            return False
        
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 1,
            "current_status": f"Fetching monthly report for {year}...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key,
            "client_id": client_id,
            "year": year
        }
        self._save_state()
        
        thread = threading.Thread(
            target=self._run_wine_club_monthly_sync,
            args=(client_id, year),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def _run_orders_sync(self, client_id: int, start_date: str, end_date: str):
        """Run the orders sync operation in background thread."""
        sync_key = SyncType.ORDERS.value
        try:
            from app.services.sync import sync_orders_for_date_range
            
            def progress_callback(current_day, total_days, date_str):
                """Update progress in state."""
                self._sync_states[sync_key]["current_item"] = current_day
                self._sync_states[sync_key]["total_items"] = total_days
                self._sync_states[sync_key]["current_status"] = f"Syncing day {current_day} of {total_days}: {date_str}"
                self._sync_states[sync_key]["progress"] = current_day / total_days if total_days > 0 else 0.0
                self._save_state()
            
            # Run sync
            orders_count, items_count = sync_orders_for_date_range(
                client_id,
                start_date,
                end_date,
                progress_callback=progress_callback
            )
            
            # Transform to fact tables
            from app.services.transformations import transform_orders_to_facts
            transform_orders_to_facts()
            
            # Update final state
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = orders_count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {orders_count} orders and {items_count} items"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def _run_customers_sync(self, client_id: int, updated_after: Optional[str], updated_before: Optional[str]):
        """Run the customers sync operation in background thread."""
        sync_key = SyncType.CUSTOMERS.value
        try:
            from app.services.sync import sync_customers
            
            self._sync_states[sync_key]["progress"] = 0.5
            self._sync_states[sync_key]["current_status"] = "Processing customers data..."
            self._save_state()
            
            count = sync_customers(client_id, updated_after, updated_before)
            
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {count} customers"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def _run_customers_bulk_sync(self, client_id: int):
        """Run the bulk customers sync operation in background thread."""
        sync_key = SyncType.CUSTOMERS_BULK.value
        try:
            from app.services.sync import sync_customers_bulk
            
            self._sync_states[sync_key]["progress"] = 0.3
            self._sync_states[sync_key]["current_status"] = "Fetching all customers..."
            self._save_state()
            
            self._sync_states[sync_key]["progress"] = 0.6
            self._sync_states[sync_key]["current_status"] = "Processing customer data..."
            self._save_state()
            
            count = sync_customers_bulk(client_id)
            
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {count} customers with all available fields"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def _run_catalog_sync(self, client_id: int, updated_after: Optional[str], updated_before: Optional[str]):
        """Run the catalog sync operation in background thread."""
        sync_key = SyncType.CATALOG.value
        try:
            from app.services.sync import sync_catalog
            
            self._sync_states[sync_key]["progress"] = 0.5
            self._sync_states[sync_key]["current_status"] = "Processing catalog data..."
            self._save_state()
            
            count = sync_catalog(client_id, updated_after, updated_before)
            
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {count} products"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def _run_reservations_sync(self, client_id: int, start_date: str, end_date: str):
        """Run the reservations sync operation in background thread."""
        sync_key = SyncType.RESERVATIONS.value
        try:
            from app.services.sync import sync_reservations
            
            self._sync_states[sync_key]["progress"] = 0.5
            self._sync_states[sync_key]["current_status"] = "Processing reservations data..."
            self._save_state()
            
            count = sync_reservations(client_id, start_date, end_date)
            
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {count} reservations"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def _run_wine_clubs_sync(self, client_id: int):
        """Run the wine clubs sync operation in background thread."""
        sync_key = SyncType.WINE_CLUBS.value
        try:
            from app.services.sync import sync_wine_clubs
            
            self._sync_states[sync_key]["progress"] = 0.5
            self._sync_states[sync_key]["current_status"] = "Processing wine clubs and members..."
            self._save_state()
            
            clubs_count, members_count = sync_wine_clubs(client_id)
            
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = clubs_count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {clubs_count} clubs and {members_count} members"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def _run_wine_club_monthly_sync(self, client_id: int, year: int):
        """Run the wine club monthly report sync operation in background thread."""
        sync_key = SyncType.WINE_CLUB_MONTHLY.value
        try:
            from app.services.sync import sync_wine_club_member_monthly
            
            self._sync_states[sync_key]["progress"] = 0.5
            self._sync_states[sync_key]["current_status"] = "Processing monthly report data..."
            self._save_state()
            
            count = sync_wine_club_member_monthly(client_id, year)
            
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["count"] = count
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced {count} monthly records"
            self._sync_states[sync_key]["error"] = None
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def is_running(self, sync_type: str = None) -> bool:
        """Check if a specific sync type is currently running, or any sync if sync_type is None."""
        self._sync_states = self._load_state()
        
        if sync_type:
            state = self._sync_states.get(sync_type, {})
            if state.get("is_running"):
                # Check if thread is still alive
                thread = self._sync_threads.get(sync_type)
                if thread and thread.is_alive():
                    return True
                else:
                    # Thread died but state says running - mark as stopped
                    state["is_running"] = False
                    self._save_state()
            return False
        else:
            # Check if any sync is running
            for sync_key, state in self._sync_states.items():
                if state.get("is_running"):
                    thread = self._sync_threads.get(sync_key)
                    if thread and thread.is_alive():
                        return True
            return False
    
    def start_sync_all(self, cfg: dict) -> bool:
        """Start a background 'sync all' operation that runs all syncs sequentially."""
        sync_key = SyncType.SYNC_ALL.value
        if self.is_running(sync_key):
            return False
        
        # Reset state (don't store cfg as it may contain non-serializable objects)
        self._sync_states[sync_key] = {
            "is_running": True,
            "progress": 0.0,
            "current_item": 0,
            "total_items": 7,  # 7 sync operations total
            "current_status": "Starting sync all operations...",
            "start_time": datetime.utcnow().isoformat(),
            "count": 0,
            "error": None,
            "sync_type": sync_key
        }
        self._save_state()
        
        # Start thread
        thread = threading.Thread(
            target=self._run_sync_all,
            args=(cfg,),
            daemon=True
        )
        self._sync_threads[sync_key] = thread
        thread.start()
        return True
    
    def _run_sync_all(self, cfg: dict):
        """Run all sync operations sequentially with progress tracking."""
        sync_key = SyncType.SYNC_ALL.value
        try:
            from app.services.sync import (
                sync_customers,
                sync_catalog,
                sync_reservations,
                sync_orders_for_date_range,
                sync_orders_for_date,
                sync_wine_clubs,
                sync_wine_club_member_monthly,
            )
            from app.services.transformations import transform_orders_to_facts
            from app.db import repo
            from datetime import datetime
            import json
            
            # Total operations: 7
            total_ops = 7
            current_op = 0
            
            # Update progress at start
            self._sync_states[sync_key]["progress"] = 0.0
            self._sync_states[sync_key]["current_item"] = 0
            self._sync_states[sync_key]["total_items"] = total_ops
            self._sync_states[sync_key]["current_status"] = "Initializing sync all..."
            self._save_state()
            
            client_id_value = cfg.get("clientId")
            if client_id_value in (None, ""):
                raise ValueError("Missing clientId in config.yaml")
            client_id = int(client_id_value)
            defaults = (cfg.get("defaults") or {})
            
            summary = {"errors": []}
            
            # Operation 1: Customers
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            customers_cfg = defaults.get("customers") or {}
            self._sync_states[sync_key]["current_status"] = f"Syncing customers ({current_op}/{total_ops})..."
            self._save_state()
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
            
            # Operation 2: Catalog
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            self._sync_states[sync_key]["current_status"] = f"Syncing catalog ({current_op}/{total_ops})..."
            self._save_state()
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
            
            # Operation 3: Reservations
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            reservations_cfg = defaults.get("reservations") or {}
            self._sync_states[sync_key]["current_status"] = f"Syncing reservations ({current_op}/{total_ops})..."
            self._save_state()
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
            
            # Operation 4: Orders
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            orders_cfg = defaults.get("orders") or {}
            self._sync_states[sync_key]["current_status"] = f"Syncing orders ({current_op}/{total_ops})..."
            self._save_state()
            if orders_cfg.get("dateRange"):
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
            
            # Operation 5: Wine clubs
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            self._sync_states[sync_key]["current_status"] = f"Syncing wine clubs ({current_op}/{total_ops})..."
            self._save_state()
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
            
            # Operation 6: Wine club monthly
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            year = int(datetime.utcnow().strftime("%Y"))
            self._sync_states[sync_key]["current_status"] = f"Syncing wine club monthly report ({current_op}/{total_ops})..."
            self._save_state()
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
            
            # Operation 7: Transform to facts
            current_op += 1
            self._sync_states[sync_key]["current_item"] = current_op
            self._sync_states[sync_key]["progress"] = current_op / total_ops
            self._sync_states[sync_key]["current_status"] = f"Transforming orders to facts ({current_op}/{total_ops})..."
            self._save_state()
            try:
                fact_orders, fact_items = transform_orders_to_facts()
                summary["fact_orders"] = fact_orders
                summary["fact_items"] = fact_items
            except Exception as ex:
                summary["errors"].append({"endpoint": "TransformToFacts", "error": str(ex)})
            
            # Record sync timestamp
            repo.set_meta("last_sync", datetime.utcnow().isoformat() + "Z")
            
            # Update final state
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["progress"] = 1.0
            self._sync_states[sync_key]["current_item"] = total_ops
            self._sync_states[sync_key]["current_status"] = f"✅ Completed! Synced all data. Check results below."
            self._sync_states[sync_key]["error"] = None
            self._sync_states[sync_key]["result"] = summary
            self._save_state()
            
        except Exception as e:
            self._sync_states[sync_key]["is_running"] = False
            self._sync_states[sync_key]["error"] = str(e)
            self._sync_states[sync_key]["current_status"] = f"❌ Error: {str(e)}"
            self._save_state()
    
    def get_state(self, sync_type: str = None) -> dict:
        """Get current sync state for a specific type, or all states if sync_type is None."""
        self._sync_states = self._load_state()
        if sync_type:
            return self._sync_states.get(sync_type, {}).copy()
        return self._sync_states.copy()
    
    def stop_sync(self, sync_type: str):
        """Stop a specific sync (not implemented - would need thread cancellation)."""
        # Thread cancellation is complex, so we just mark as stopped
        if sync_type in self._sync_states:
            self._sync_states[sync_type]["is_running"] = False
            self._save_state()


# Global instance
_sync_manager = None

def get_sync_manager() -> BackgroundSyncManager:
    """Get the global sync manager instance."""
    global _sync_manager
    if _sync_manager is None:
        _sync_manager = BackgroundSyncManager()
    return _sync_manager

