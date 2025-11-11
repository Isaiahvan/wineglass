"""Login page for user authentication."""
import streamlit as st
from app.auth.authentication import authenticate_user
from app.auth.session_manager import login_user
from app.db.database import initialize_database
from app.middleware import redirect_authenticated_user
import logging

logger = logging.getLogger(__name__)

st.set_page_config(page_title="Login • WineGlasses", layout="centered", page_icon="🔐")

# Initialize database on first load
try:
    initialize_database()
except Exception as e:
    logger.warning(f"Database initialization warning: {e}")

# Redirect authenticated users back to the main dashboard
redirect_authenticated_user()

st.title("🔐 Login to WineGlasses")
st.caption("Sign in to access your OrderPort dashboard")

# Login form
with st.form("login_form"):
    email = st.text_input("Email", placeholder="your@email.com")
    password = st.text_input("Password", type="password", placeholder="Enter your password")
    remember_me = st.checkbox("Remember me")
    
    submitted = st.form_submit_button("Login", type="primary")
    
    if submitted:
        if not email or not password:
            st.error("Please enter both email and password.")
        else:
            with st.spinner("Authenticating..."):
                user_data = authenticate_user(email, password)
                
                if user_data:
                    # Login successful
                    login_user(user_data, user_data["token"])
                    st.success(f"Welcome back, {user_data.get('email', 'User')}!")
                    st.rerun()
                else:
                    st.error("Invalid email or password. Please try again.")

# Registration link
st.markdown("---")
st.markdown("Don't have an account? [Register here](register)")

# Forgot password link (to be implemented)
st.markdown("[Forgot password?](#)")


