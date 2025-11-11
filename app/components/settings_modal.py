"""Settings modal component for the OrderPort dashboard."""
import sys
from pathlib import Path
from datetime import date
import streamlit as st
import streamlit.components.v1 as components
import yaml
import os

# Ensure project root for imports
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.services.sync import sync_all
from app.db.repo import initialize_database


def open_settings_modal():
    """Open the settings modal."""
    st.session_state.show_settings_modal = True
    st.rerun()


def close_settings_modal():
    """Close the settings modal."""
    st.session_state.show_settings_modal = False
    st.rerun()


def render_settings_modal():
    """Render a modal dialog with all settings options."""
    
    # Initialize session state for modal
    if 'show_settings_modal' not in st.session_state:
        st.session_state.show_settings_modal = False
    
    # Render modal if open
    if st.session_state.show_settings_modal:
        # Use Streamlit's dialog if available (Streamlit 1.29+)
        if hasattr(st, 'dialog'):
            with st.dialog("⚙️ Settings", width="large"):
                _render_settings_content()
                col1, col2 = st.columns([4, 1])
                with col2:
                    if st.button("Close", use_container_width=True, key="close_dialog_btn"):
                        close_settings_modal()
        else:
            # Use a container with custom styling to create modal-like appearance
            # Inject CSS for modal styling
            st.markdown("""
            <style>
            /* Hide main content when modal is open */
            .main .block-container {
                filter: blur(3px);
                pointer-events: none;
            }
            
            /* Modal container */
            .settings-modal-container {
                position: fixed !important;
                top: 50% !important;
                left: 50% !important;
                transform: translate(-50%, -50%) !important;
                background: white !important;
                border-radius: 0.75rem !important;
                box-shadow: 0 20px 60px rgba(0, 0, 0, 0.4) !important;
                max-width: 850px !important;
                width: 90vw !important;
                max-height: 90vh !important;
                overflow-y: auto !important;
                z-index: 999999 !important;
                padding: 2rem !important;
            }
            
            /* Overlay */
            .settings-modal-overlay {
                position: fixed !important;
                top: 0 !important;
                left: 0 !important;
                width: 100% !important;
                height: 100% !important;
                background-color: rgba(0, 0, 0, 0.6) !important;
                z-index: 999998 !important;
                backdrop-filter: blur(3px) !important;
            }
            </style>
            """, unsafe_allow_html=True)
            
            # Create overlay
            st.markdown('<div class="settings-modal-overlay"></div>', unsafe_allow_html=True)
            
            # Render modal content in a container
            with st.container():
                st.markdown('<div class="settings-modal-container">', unsafe_allow_html=True)
                
                # Header with close button
                col_header1, col_header2 = st.columns([10, 1])
                with col_header1:
                    st.markdown("### ⚙️ Settings")
                with col_header2:
                    if st.button("×", key="close_modal_x", help="Close"):
                        close_settings_modal()
                
                # Render settings content
                _render_settings_content()
                
                # Close button at bottom
                st.divider()
                if st.button("Close", use_container_width=True, key="close_modal_btn"):
                    close_settings_modal()
                
                st.markdown('</div>', unsafe_allow_html=True)


def _render_settings_content():
    """Render the actual settings content."""
    ROOT_DIR = Path(__file__).resolve().parents[2]
    
    def _load_config() -> dict:
        cfg_path = ROOT_DIR / "config.yaml"
        if not cfg_path.exists():
            return {}
        with open(cfg_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def _load_env_file() -> dict:
        env_path = ROOT_DIR / ".env"
        env_vars = {}
        if env_path.exists():
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, value = line.split("=", 1)
                        env_vars[key.strip()] = value.strip().strip('"').strip("'")
        return env_vars

    def _save_config(client_id: int) -> None:
        cfg_path = ROOT_DIR / "config.yaml"
        cfg = _load_config()
        cfg["clientId"] = client_id
        if "defaults" not in cfg:
            cfg["defaults"] = {}
        if "sync" not in cfg:
            cfg["sync"] = {}
        with open(cfg_path, "w", encoding="utf-8") as f:
            yaml.dump(cfg, f, default_flow_style=False, sort_keys=False)

    def _save_env_file(api_key: str, api_token: str) -> None:
        env_path = ROOT_DIR / ".env"
        api_key_clean = api_key.strip().strip('"').strip("'")
        api_token_clean = api_token.strip().strip('"').strip("'") if api_token else ""
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("# OrderPort API Configuration\n")
            f.write(f"ORDERPORT_API_KEY={api_key_clean}\n")
            if api_token_clean:
                f.write(f"ORDERPORT_API_TOKEN={api_token_clean}\n")
            f.write("ORDERPORT_API_BASE=https://integrations-api.orderport.net/api/Integrations\n")
            f.write("DATABASE_URL=sqlite:///orderport.db\n")
    
    initialize_database()
    cfg = _load_config()
    env_vars = _load_env_file()
    
    current_client_id = cfg.get("clientId", "")
    current_api_key = os.getenv("ORDERPORT_API_KEY") or env_vars.get("ORDERPORT_API_KEY", "")
    current_api_token = os.getenv("ORDERPORT_API_TOKEN") or env_vars.get("ORDERPORT_API_TOKEN", "")
    
    st.caption("Configure your OrderPort API credentials, Client Id, and manage data synchronization.")
    
    # API Configuration
    with st.container(border=True):
        st.subheader("API Configuration")
        
        col1, col2 = st.columns(2)
        with col1:
            client_id = st.number_input(
                "Client Id",
                min_value=0,
                value=int(current_client_id) if current_client_id else 88881111,
                step=1,
                help="Your OrderPort Client Id (e.g., 88881111)",
                key="modal_client_id"
            )
        with col2:
            st.write("")
        
        api_key = st.text_input(
            "API Key",
            value=current_api_key or "",
            type="default",
            help="Your OrderPort API Key (set as x-api-key header)",
            key="modal_api_key"
        )
        
        api_token = st.text_input(
            "API Token (Optional)",
            value=current_api_token or "",
            type="default",
            help="Your OrderPort API Token if required by your tenant",
            key="modal_api_token"
        )
        
        st.divider()
        
        if st.button("💾 Save All Settings", type="primary", use_container_width=True, key="modal_save_settings"):
            errors = []
            if not client_id:
                errors.append("Client Id is required")
            if not api_key:
                errors.append("API Key is required")
            
            if errors:
                for err in errors:
                    st.error(err)
            else:
                try:
                    _save_config(client_id)
                    _save_env_file(api_key, api_token)
                    st.success("✅ All settings saved! **Please restart the Streamlit app** for the changes to take effect.")
                except Exception as e:
                    st.error(f"Error saving settings: {e}")
        
        st.caption("💡 **Note**: After saving, restart the Streamlit app for environment variable changes to take effect.")
    
    st.divider()
    
    # Data Sync Section
    with st.container(border=True):
        st.subheader("Data Sync")
        
        with st.expander("📅 Sync Orders by Date Range", expanded=False):
            st.write("**Sync orders for a specific date range** (e.g., all of 2025)")
            col_ord1, col_ord2, col_ord3 = st.columns([1, 1, 1])
            with col_ord1:
                order_start_date = st.date_input("Start Date", value=date(2025, 1, 1), key="modal_order_sync_start")
            with col_ord2:
                order_end_date = st.date_input("End Date", value=date.today(), key="modal_order_sync_end")
            with col_ord3:
                st.write("")
                sync_orders_range = st.button("🔄 Sync Orders Range", type="primary", use_container_width=True, key="modal_sync_orders_range")
            
            if sync_orders_range:
                from app.services.background_sync import get_sync_manager
                sync_manager = get_sync_manager()
                sync_state = sync_manager.get_state()
                
                if sync_state.get("is_running") or sync_state.get("progress", 0) > 0:
                    st.info("🔄 **Background sync in progress**")
                    progress_val = sync_state.get("progress", 0.0)
                    st.progress(progress_val)
                    current_day = sync_state.get("current_day", 0)
                    total_days = sync_state.get("total_days", 0)
                    current_date = sync_state.get("current_date", "")
                    if sync_state.get("is_running"):
                        st.caption(f"Syncing day {current_day} of {total_days}: {current_date} ({progress_val*100:.1f}%)")
                else:
                    if not cfg.get("clientId"):
                        st.error("Set Client ID in API Configuration above first")
                    else:
                        if sync_manager.start_sync(
                            int(cfg.get("clientId")),
                            order_start_date.isoformat(),
                            order_end_date.isoformat()
                        ):
                            st.success("🚀 Background sync started!")
                            st.rerun()
                        else:
                            st.warning("⚠️ A sync is already running.")
        
        col_a, col_b, col_c = st.columns([1, 2, 1])
        with col_a:
            do_sync = st.button("Refresh now", type="primary", key="modal_refresh_now")
        with col_b:
            st.write("Uses defaults from config.yaml")
        with col_c:
            if st.button("🔍 Test Client ID", help="Test if your API key works", key="modal_test_client_id"):
                from app.services.api_client import OrderPortClient
                from app.services.orderport_fetchers import get_customers_bulk
                test_client_id = cfg.get("clientId")
                if not test_client_id:
                    st.error("No Client ID set in config")
                else:
                    with st.spinner(f"Testing Client ID {test_client_id}..."):
                        try:
                            client = OrderPortClient()
                            result = get_customers_bulk(client, int(test_client_id))
                            st.success(f"✅ Success! API key works with Client ID {test_client_id}")
                            st.info(f"Found {len(result)} customers")
                        except Exception as e:
                            error_str = str(e)
                            if "401" in error_str:
                                st.error(f"❌ Client ID {test_client_id} not authorized")
                            else:
                                st.error(f"Test failed: {e}")
        
        if do_sync:
            with st.spinner("Syncing data from OrderPort..."):
                try:
                    if not cfg.get("clientId"):
                        raise ValueError("Set clientId in config.yaml before syncing")
                    result = sync_all(cfg)
                    st.success("Sync completed")
                    st.json(result, expanded=False)
                except Exception as ex:
                    st.error(f"Sync failed: {ex}")
