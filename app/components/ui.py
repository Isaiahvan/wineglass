"""Shared UI components for the OrderPort dashboard."""
import streamlit as st
import re
import pandas as pd
from typing import Dict, Any

from app.services.background_sync import get_sync_manager


def inject_custom_css():
    """Inject custom CSS for UI improvements."""
    css = """
    <style>
    /* Capitalize sidebar page names */
    [data-testid="stSidebarNav"] a,
    [data-testid="stSidebarNav"] span,
    .css-1d391kg a,
    .css-1d391kg span,
    nav a,
    nav span {
        text-transform: capitalize !important;
    }
    
    /* Hide default Streamlit menu (three dots) */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    .stDeployButton {display: none;}
    
    /* Hide the default sidebar toggle button */
    [data-testid="stSidebarToggleButton"] {
        display: none !important;
    }
    
    /* Custom hamburger menu button */
    .hamburger-menu {
        position: fixed;
        top: 1rem;
        left: 1rem;
        z-index: 999;
        width: 40px;
        height: 40px;
        background: rgba(255, 255, 255, 0.95);
        border: 1px solid rgba(49, 51, 63, 0.2);
        border-radius: 0.25rem;
        cursor: pointer;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        padding: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        transition: all 0.3s ease;
    }
    
    .hamburger-menu:hover {
        background: rgba(255, 255, 255, 1);
        box-shadow: 0 4px 8px rgba(0,0,0,0.15);
        transform: scale(1.05);
    }
    
    .hamburger-menu span {
        display: block;
        width: 20px;
        height: 2px;
        background-color: rgb(49, 51, 63);
        margin: 3px 0;
        transition: all 0.3s ease;
        border-radius: 1px;
    }
    
    /* Sidebar hover and click behavior */
    [data-testid="stSidebar"] {
        transition: transform 0.3s ease !important;
    }
    
    /* Settings button in sidebar */
    .sidebar-settings {
        position: absolute;
        bottom: 1rem;
        left: 1rem;
        right: 1rem;
        padding-top: 1rem;
        border-top: 1px solid rgba(250, 250, 250, 0.2);
    }
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def render_hamburger_menu():
    """Render hamburger menu button with hover and click behavior."""
    js = """
    <script>
    (function() {
        // Wait for DOM to be ready
        function initHamburger() {
            // Check if hamburger already exists
            if (document.getElementById('custom-hamburger')) {
                return;
            }
            
            // Create hamburger menu button
            const hamburger = document.createElement('div');
            hamburger.className = 'hamburger-menu';
            hamburger.id = 'custom-hamburger';
            hamburger.innerHTML = '<span></span><span></span><span></span>';
            
            // Insert into the app
            const app = document.querySelector('[data-testid="stApp"]');
            if (app) {
                app.insertBefore(hamburger, app.firstChild);
            } else {
                document.body.appendChild(hamburger);
            }
            
            // Get sidebar
            const sidebar = document.querySelector('[data-testid="stSidebar"]');
            if (!sidebar) {
                // Retry after a short delay if sidebar not found
                setTimeout(initHamburger, 100);
                return;
            }
            
            // Get the sidebar content area
            const sidebarContent = sidebar.querySelector('[data-testid="stSidebarContent"]');
            
            // Initialize sidebar state
            let sidebarLocked = sessionStorage.getItem('sidebarLocked') === 'true';
            let hoverTimeout = null;
            
            // Function to show sidebar
            function showSidebar() {
                if (sidebarContent) {
                    sidebarContent.style.transform = 'translateX(0)';
                }
                sidebar.style.transform = 'translateX(0)';
                sidebar.style.visibility = 'visible';
            }
            
            // Function to hide sidebar
            function hideSidebar() {
                if (!sidebarLocked) {
                    if (sidebarContent) {
                        sidebarContent.style.transform = 'translateX(-100%)';
                    }
                    sidebar.style.transform = 'translateX(-100%)';
                }
            }
            
            // Restore locked state
            if (sidebarLocked) {
                showSidebar();
            }
            
            // Hover behavior - open sidebar temporarily
            hamburger.addEventListener('mouseenter', function() {
                showSidebar();
                if (hoverTimeout) {
                    clearTimeout(hoverTimeout);
                }
            });
            
            // Hide sidebar when mouse leaves (unless locked)
            hamburger.addEventListener('mouseleave', function() {
                if (!sidebarLocked) {
                    hoverTimeout = setTimeout(hideSidebar, 300);
                }
            });
            
            // Also handle sidebar hover
            if (sidebar) {
                sidebar.addEventListener('mouseenter', function() {
                    showSidebar();
                    if (hoverTimeout) {
                        clearTimeout(hoverTimeout);
                    }
                });
                
                sidebar.addEventListener('mouseleave', function() {
                    if (!sidebarLocked) {
                        hoverTimeout = setTimeout(hideSidebar, 300);
                    }
                });
            }
            
            // Click behavior - toggle lock
            hamburger.addEventListener('click', function(e) {
                e.stopPropagation();
                sidebarLocked = !sidebarLocked;
                sessionStorage.setItem('sidebarLocked', sidebarLocked.toString());
                
                if (sidebarLocked) {
                    showSidebar();
                } else {
                    hideSidebar();
                }
            });
        }
        
        // Initialize when DOM is ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', initHamburger);
        } else {
            initHamburger();
        }
        
        // Also try after a short delay to catch dynamically loaded content
        setTimeout(initHamburger, 500);
    })();
    </script>
    """
    st.components.v1.html(js, height=0)


def render_sidebar_settings():
    """Render settings link at bottom of sidebar that matches other navigation tabs."""
    # Settings button removed per user request
    pass


def _hide_public_nav_links():
    """Hide login/register/pricing entries from sidebar when authenticated."""
    if st.session_state.get("user"):
        script = """
        <script>
        (function() {
            const pagesToHide = ["Login", "Register", "Pricing"];
            const maxAttempts = 25;
            let attempts = 0;

            function hideLinks() {
                const sidebar = window.parent.document.querySelector('[data-testid="stSidebarNav"]');
                if (!sidebar) {
                    return false;
                }

                const links = sidebar.querySelectorAll('a');
                let hiddenCount = 0;
                links.forEach(link => {
                    const text = link.textContent.trim();
                    if (pagesToHide.includes(text)) {
                        const parent = link.closest('li') || link.parentElement;
                        if (parent) {
                            parent.style.display = 'none';
                        } else {
                            link.style.display = 'none';
                        }
                        hiddenCount += 1;
                    }
                });

                return hiddenCount === pagesToHide.length;
            }

            const timer = setInterval(() => {
                attempts += 1;
                if (hideLinks() || attempts >= maxAttempts) {
                    clearInterval(timer);
                }
            }, 200);
        })();
        </script>
        """
        st.markdown(script, unsafe_allow_html=True)


def render_user_menu():
    """Render user menu in the sidebar with logout option."""
    from app.auth.session_manager import get_current_user, logout_user
    
    user = get_current_user()
    if user:
        with st.sidebar:
            st.divider()
            render_sync_progress_badge()
            st.markdown(f"**{user.get('email', 'User')}**")
            st.caption(f"Organization: {user.get('organization_name', 'N/A')}")
            st.caption(f"Plan: {user.get('plan_tier', 'free').title()}")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("⚙️ Settings", use_container_width=True):
                    st.switch_page("pages/settings.py")
            with col2:
                if st.button("💳 Billing", use_container_width=True):
                    st.switch_page("pages/billing.py")
            
            if st.button("🚪 Logout", use_container_width=True, type="secondary"):
                logout_user()
                st.rerun()

        _hide_public_nav_links()


def render_sync_progress_badge():
    """Render sync progress summary indicator in the sidebar."""
    try:
        sync_manager = get_sync_manager()
        states: Dict[str, Any] = sync_manager._sync_states
    except Exception:
        return

    active_states = [
        state for state in states.values()
        if state.get("is_running") or state.get("progress", 0.0) not in (0, 1)
    ]

    if not active_states:
        return

    active_state = max(active_states, key=lambda s: s.get("start_time") or "")
    progress = float(active_state.get("progress", 0.0))
    percent = min(max(progress * 100, 0), 100)
    current_status = active_state.get("current_status", "Sync in progress")
    current = active_state.get("current_item", 0)
    total = active_state.get("total_items", 0)

    st.markdown("### 🔄 Sync Status")
    st.progress(progress)
    st.caption(f"{current_status} ({current}/{total} operations, {percent:.1f}%)")


def format_column_name(col_name: str) -> str:
    """Convert column name from camelCase/snake_case to normal English with spaces.
    
    Examples:
        orderNumber -> Order Number
        customerClass -> Customer Class
        totalCost -> Total Cost
        billFirstName -> Bill First Name
    """
    if not col_name:
        return col_name
    
    # Insert space before capital letters (camelCase)
    col_name = re.sub(r'(?<!^)(?=[A-Z])', ' ', col_name)
    
    # Replace underscores with spaces (snake_case)
    col_name = col_name.replace('_', ' ')
    
    # Capitalize first letter of each word
    words = col_name.split()
    formatted_words = [word.capitalize() for word in words]
    
    return ' '.join(formatted_words)


def format_dataframe_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Format DataFrame column names for display in normal English."""
    if df.empty:
        return df
    
    # Create a copy to avoid modifying original
    df_formatted = df.copy()
    
    # Format column names
    new_columns = {}
    for col in df_formatted.columns:
        new_columns[col] = format_column_name(str(col))
    
    # Rename columns
    df_formatted = df_formatted.rename(columns=new_columns)
    
    return df_formatted


def render_dashboard_page(
    title: str,
    caption: str | None = None,
    *,
    icon: str | None = None,
) -> None:
    """Standardized layout scaffold for authenticated dashboard pages."""
    inject_custom_css()
    render_hamburger_menu()
    render_user_menu()

    heading = f"{icon} {title}" if icon else title
    st.title(heading)
    if caption:
        st.caption(caption)

