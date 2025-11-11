import sys
from pathlib import Path
from datetime import date, timedelta
import streamlit as st
import yaml
import os

# Ensure project root for imports
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.middleware import require_authentication
from app.core.tenant_context import TenantContext
from app.services.sync import sync_all, sync_catalog, sync_customers, sync_customers_bulk, sync_reservations, sync_wine_clubs, sync_wine_club_member_monthly
from app.services.background_sync import get_sync_manager
from app.db.repo import initialize_database, list_sync_errors, count_sync_errors
from app.components.ui import render_dashboard_page, render_sidebar_settings, format_dataframe_for_display
from app.core.security import encrypt_secret, decrypt_secret
from app.db.database import get_cached_engine
from sqlalchemy import text
import pandas as pd
from sqlalchemy.exc import OperationalError

st.set_page_config(page_title="Settings • WineGlasses", layout="wide")

# Require authentication
require_authentication()

# Get organization context
organization_id = TenantContext.require_organization()

render_dashboard_page(
    "⚙️ Settings",
    "Configure your OrderPort API credentials, Client Id, theme, and manage data synchronization.",
)

initialize_database()

def _load_config() -> dict:
    """Load configuration from config.yaml."""
    cfg_path = ROOT_DIR / "config.yaml"
    if not cfg_path.exists():
        return {}
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

# Theme Configuration Section
with st.container(border=True):
    st.subheader("🎨 Theme")
    
    # Load current theme preference
    if 'theme' not in st.session_state:
        # Try to load from config
        cfg_temp = _load_config()
        st.session_state.theme = cfg_temp.get('theme', 'light')
    
    # Theme selector
    theme_options = {
        'Light': 'light',
        'Dark': 'dark'
    }
    
    current_theme = st.session_state.get('theme', 'light')
    selected_theme_label = 'Light' if current_theme == 'light' else 'Dark'
    
    col_theme1, col_theme2 = st.columns([2, 1])
    with col_theme1:
        theme_choice = st.selectbox(
            "Color Theme",
            options=list(theme_options.keys()),
            index=0 if current_theme == 'light' else 1,
            key="theme_selector",
            help="Choose between light and dark mode"
        )
    
    with col_theme2:
        if st.button("Apply Theme", key="apply_theme_btn"):
            selected_theme = theme_options[theme_choice]
            st.session_state.theme = selected_theme
            
            # Save to config.yaml
            cfg = _load_config()
            cfg['theme'] = selected_theme
            cfg_path = ROOT_DIR / "config.yaml"
            with open(cfg_path, "w", encoding="utf-8") as f:
                yaml.dump(cfg, f, default_flow_style=False, sort_keys=False)
            
            # Create/update .streamlit/config.toml for theme
            streamlit_dir = ROOT_DIR / ".streamlit"
            streamlit_dir.mkdir(exist_ok=True)
            config_toml_path = streamlit_dir / "config.toml"
            
            if selected_theme == 'dark':
                config_toml_content = """[theme]
base = "dark"
primaryColor = "#FF4B4B"
backgroundColor = "#0E1117"
secondaryBackgroundColor = "#262730"
textColor = "#FAFAFA"
font = "sans serif"
"""
            else:
                config_toml_content = """[theme]
base = "light"
primaryColor = "#FF4B4B"
backgroundColor = "#FFFFFF"
secondaryBackgroundColor = "#F0F2F6"
textColor = "#262730"
font = "sans serif"
"""
            
            with open(config_toml_path, "w", encoding="utf-8") as f:
                f.write(config_toml_content)
            
            # Inject theme CSS variable
            theme_css = f"""
            <script>
            document.documentElement.setAttribute('data-theme', '{selected_theme}');
            </script>
            """
            st.markdown(theme_css, unsafe_allow_html=True)
            
            st.success(f"✅ Theme set to **{theme_choice}** mode!")
            st.info("🔄 **Please restart the Streamlit app** for the theme change to take effect. Stop the server (Ctrl+C) and run `streamlit run app/main.py` again.")
    
    st.caption("💡 **Note**: Theme changes require restarting the Streamlit app to take full effect.")

st.divider()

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
    # Preserve other sections
    if "defaults" not in cfg:
        cfg["defaults"] = {}
    if "sync" not in cfg:
        cfg["sync"] = {}
    with open(cfg_path, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, default_flow_style=False, sort_keys=False)
    st.success("Config saved! Restart the app for changes to take effect.")


def _save_env_file(api_key: str) -> None:
    env_path = ROOT_DIR / ".env"
    env_vars = _load_env_file()
    env_vars["ORDERPORT_API_KEY"] = api_key
    with open(env_path, "w", encoding="utf-8") as f:
        f.write("# OrderPort API Configuration\n")
        f.write("# This file is managed by the Settings page\n\n")
        f.write(f'ORDERPORT_API_KEY="{api_key}"\n')
        f.write('ORDERPORT_API_BASE=https://integrations-api.orderport.net/api/Integrations\n')
        f.write('DATABASE_URL=sqlite:///orderport.db\n')
    st.success(".env file saved! Restart the app for changes to take effect.")


# Load config once for use throughout the page
cfg = _load_config()

# Load organization settings from database
engine = get_cached_engine()
current_client_id = ""
current_api_key = ""

try:
    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT orderport_client_id, orderport_api_key_encrypted
                FROM organizations
                WHERE id = :org_id
            """),
            {"org_id": organization_id}
        )
        row = result.fetchone()
        if row:
            current_client_id = str(row[0]) if row[0] else ""
            if row[1]:  # api_key_encrypted
                try:
                    current_api_key = decrypt_secret(row[1])
                except Exception:
                    current_api_key = ""
except Exception as e:
    st.warning(f"Could not load organization settings: {e}")
    # Fallback to config file
    cfg = _load_config()
    env_vars = _load_env_file()
    current_client_id = cfg.get("clientId", "")
    current_api_key = os.getenv("ORDERPORT_API_KEY") or env_vars.get("ORDERPORT_API_KEY", "")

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
        )
    
    with col2:
        st.write("")  # Spacer
    
    api_key = st.text_input(
        "API Key",
        value=current_api_key or "4191d26e-1a7f-41eb-a8d9-00ad023e87e7",
        type="default",
        help="Your OrderPort API Key (set as x-api-key header)",
    )
    
    # Test Client ID button
    col_test1, col_test2 = st.columns([1, 3])
    with col_test1:
        if st.button("🔍 Test Client ID", help="Test if your API key works with the current Client ID", use_container_width=True):
            from app.services.api_client import OrderPortClient
            from app.services.orderport_fetchers import get_customers_bulk
            test_client_id = cfg.get("clientId") or client_id
            if not test_client_id:
                st.error("No Client ID set")
            else:
                with st.spinner(f"Testing Client ID {test_client_id}..."):
                    try:
                        test_client = OrderPortClient()
                        test_result = get_customers_bulk(test_client, int(test_client_id))
                        st.success(f"✅ Success! Your API key works with Client ID {test_client_id}")
                        st.info(f"Found {len(test_result)} customers")
                    except Exception as e:
                        error_str = str(e)
                        if "401" in error_str:
                            st.error(f"❌ Client ID {test_client_id} not authorized")
                            st.warning("""
                            **Your API credentials are not authorized for this Client ID.**
                            
                            **Next Steps:**
                            1. **Contact OrderPort Support** with:
                               - API Key: (check your Settings above)
                               - Ask: "Which Client ID is this API key authorized for?"
                            
                            2. **Check your OrderPort account** - The Client ID should be visible in your dashboard
                            
                            3. **Verify API key activation** - Some demo/test keys need to be activated for specific Client IDs
                            
                            Once you have the correct Client ID, update it in Settings above.
                            """)
                        else:
                            st.error(f"Test failed: {e}")
    with col_test2:
        st.write("")
    
    st.divider()
    
    if st.button("💾 Save All Settings", type="primary", use_container_width=True):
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
                # Save to database (organization-scoped)
                engine = get_cached_engine()
                with engine.begin() as conn:
                    # Encrypt API credentials
                    api_key_encrypted = encrypt_secret(api_key)
                    api_token_encrypted = None  # API token is optional (can be added later)
                    
                    # Update organization with API credentials
                    conn.execute(
                        text("""
                            UPDATE organizations
                            SET orderport_client_id = :client_id,
                                orderport_api_key_encrypted = :api_key_encrypted,
                                orderport_api_token_encrypted = :api_token_encrypted,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE id = :org_id
                        """),
                        {
                            "org_id": organization_id,
                            "client_id": int(client_id),
                            "api_key_encrypted": api_key_encrypted,
                            "api_token_encrypted": api_token_encrypted,
                        }
                    )
                
                st.success("✅ Settings saved successfully!")
                cfg["clientId"] = int(client_id)
                st.rerun()
            except Exception as e:
                st.error(f"Error saving settings: {e}")
                # Fallback to file-based storage for backward compatibility
                try:
                    _save_config(client_id)
                    _save_env_file(api_key)
                    st.info("Settings saved to file (database save failed)")
                except Exception as e2:
                    st.error(f"Error saving to file: {e2}")
    
    st.divider()

# Data Sync Section
st.divider()
with st.container(border=True):
    # Sync All section
    st.subheader("🔄 Sync All Data")
    st.write("**Sync all data types at once using defaults from config.yaml**")
    
    # Check for background sync status
    sync_manager = get_sync_manager()
    sync_all_state = sync_manager.get_state("sync_all")
    
    # Show sync all status with progress bar
    if sync_all_state.get("is_running") or sync_all_state.get("progress", 0) > 0:
        progress_val = sync_all_state.get("progress", 0.0)
        st.progress(progress_val)
        current_status = sync_all_state.get("current_status", "")
        current_item = sync_all_state.get("current_item", 0)
        total_items = sync_all_state.get("total_items", 7)
        
        if sync_all_state.get("is_running"):
            st.caption(f"{current_status} ({current_item}/{total_items} operations, {progress_val*100:.1f}%)")
            if st.button("🔄 Check Status", key="check_sync_all_status"):
                st.rerun()
        elif progress_val >= 1.0:
            st.success(f"✅ {current_status}")
            
            # Show result summary if available
            if sync_all_state.get("result"):
                result = sync_all_state.get("result")
                st.json(result, expanded=False)
            
            if st.button("🔄 Clear Status", key="clear_sync_all"):
                sync_all_state["progress"] = 0.0
                sync_all_state.pop("result", None)
                sync_manager._sync_states["sync_all"] = sync_all_state
                sync_manager._save_state()
                st.rerun()
        
        if sync_all_state.get("error"):
            error_msg = sync_all_state.get("error")
            st.error(f"❌ Sync error: {error_msg}")
            
            # Show detailed error message for 401
            if "401" in error_msg or "Unauthorized" in error_msg:
                client_id = cfg.get("clientId", "N/A")
                st.error(f"**401 Unauthorized Error**")
                st.error(f"Your API credentials are not authorized for Client Id **{client_id}**")
                st.warning("""
                **What this means:**
                Your API Key and Token are valid, but they're not authorized to access data for Client Id **{client_id}**.
                
                **How to fix:**
                1. **Verify with OrderPort** which Client ID your API key is authorized for
                2. **Update the Client Id** in Settings above to match the authorized Client ID
                3. Try syncing again
                
                **Common issues:**
                - API key might be for Client Id 88881111, 88881112, or a different ID
                - Each API key is typically authorized for one specific Client ID
                - Check your OrderPort account or contact support to confirm
                """.format(client_id=client_id))
    
    do_sync = st.button("🔄 Sync All", type="primary", use_container_width=True)
    
    if do_sync:
        current_cfg = cfg or _load_config()
        # Require clientId in config before sync
        if not current_cfg.get("clientId"):
            st.error("Set clientId in config.yaml before syncing")
        else:
            if sync_manager.start_sync_all(current_cfg):
                st.success("🚀 Background sync started! You can navigate to other pages - sync will continue.")
                st.info("💡 Return to this page to see progress updates.")
                import time
                time.sleep(1)
                st.rerun()
            else:
                st.warning("⚠️ Sync All is already running. Please wait for it to complete.")

# Sync Errors Section
st.divider()
with st.container(border=True):
    err_cnt = count_sync_errors()
    with st.expander(f"🔍 Sync Errors ({err_cnt})", expanded=False):
        st.caption("Endpoints that failed during the last sync attempts.")
        
        try:
            rows = list_sync_errors(limit=500)
            if not rows:
                st.success("✅ No errors recorded. All sync operations succeeded!")
            else:
                df = pd.DataFrame(rows)
                st.metric("Total Errors", len(df))
                
                # Simple filters
                col1, col2 = st.columns(2)
                with col1:
                    endpoints = sorted(df["endpoint"].unique().tolist())
                    ep = st.selectbox("Filter by Endpoint", options=["(All)"] + endpoints, key="error_filter_endpoint")
                with col2:
                    status_codes = sorted(df["statusCode"].dropna().unique().tolist())
                    code = st.selectbox("Filter by Status Code", options=["(All)"] + [str(x) for x in status_codes], key="error_filter_status")
                
                filtered = df.copy()
                if ep and ep != "(All)":
                    filtered = filtered[filtered["endpoint"] == ep]
                if code and code != "(All)":
                    filtered = filtered[filtered["statusCode"].astype(str) == code]
                
                filtered_display = filtered[["endpoint", "statusCode", "error", "occurredAt"]].copy()
                filtered_display_formatted = format_dataframe_for_display(filtered_display)
                st.dataframe(
                    filtered_display_formatted,
                    use_container_width=True,
                    height=400
                )
                
                # Show details when rows are available
                if len(filtered) > 0:
                    st.divider()
                    # Create dropdown for error details
                    error_options = [f"Error #{i+1}: {row['endpoint']} ({row['occurredAt']})" for i, (idx, row) in enumerate(filtered.iterrows())]
                    error_options.insert(0, "(Select an error to view details)")
                    
                    selected_error = st.selectbox(
                        "Error Details",
                        options=error_options,
                        key="error_details_select"
                    )
                    
                    if selected_error and selected_error != "(Select an error to view details)":
                        # Extract error index from selection
                        error_idx = error_options.index(selected_error) - 1
                        selected_row = filtered.iloc[error_idx]
                        
                        with st.container(border=True):
                            st.markdown("### Error Details")
                            st.text(f"**Endpoint:** {selected_row['endpoint']}")
                            if pd.notna(selected_row.get('params')):
                                st.text(f"**Params:** {selected_row['params']}")
                            else:
                                st.text("**Params:** N/A")
                            st.text(f"**Status Code:** {selected_row.get('statusCode', 'N/A')}")
                            st.text(f"**Error:** {selected_row['error']}")
                            st.text(f"**Occurred At:** {selected_row['occurredAt']}")
        
        except OperationalError as e:
            st.warning("Error queue table not initialized yet. Run a sync first.")
        except Exception as e:
            st.error(f"Error loading sync errors: {e}")

# Add settings button at bottom of sidebar
render_sidebar_settings()

