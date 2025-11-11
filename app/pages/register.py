"""Registration page for new organizations and users."""
import streamlit as st
from app.auth.registration import register_organization
from app.auth.session_manager import login_user
from app.db.database import initialize_database
from app.middleware import redirect_authenticated_user
import logging

logger = logging.getLogger(__name__)

st.set_page_config(page_title="Register • WineGlasses", layout="centered", page_icon="📝")

# Initialize database on first load
try:
    initialize_database()
except Exception as e:
    logger.warning(f"Database initialization warning: {e}")

# Redirect authenticated users back to the main dashboard
redirect_authenticated_user()

st.title("📝 Create Your Account")
st.caption("Start your free trial - no credit card required")

# Registration form
with st.form("register_form"):
    st.subheader("Organization Information")
    org_name = st.text_input("Organization Name", placeholder="Your Winery Name")
    
    st.subheader("Account Information")
    col1, col2 = st.columns(2)
    with col1:
        first_name = st.text_input("First Name", placeholder="John")
    with col2:
        last_name = st.text_input("Last Name", placeholder="Doe")
    
    email = st.text_input("Email", placeholder="your@email.com")
    password = st.text_input("Password", type="password", placeholder="Create a password")
    password_confirm = st.text_input("Confirm Password", type="password", placeholder="Confirm your password")
    
    # Terms and conditions
    agree_terms = st.checkbox("I agree to the Terms of Service and Privacy Policy")
    
    submitted = st.form_submit_button("Create Account", type="primary")
    
    if submitted:
        # Validation
        errors = []
        
        if not org_name:
            errors.append("Organization name is required.")
        if not email:
            errors.append("Email is required.")
        if not password:
            errors.append("Password is required.")
        if password != password_confirm:
            errors.append("Passwords do not match.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if not agree_terms:
            errors.append("You must agree to the Terms of Service.")
        
        if errors:
            for error in errors:
                st.error(error)
        else:
            with st.spinner("Creating your account..."):
                user_data = register_organization(
                    name=org_name,
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    plan_tier="free",
                )
                
                if user_data:
                    # Registration successful
                    login_user(user_data, user_data["token"])
                    st.success("Account created successfully! Welcome to WineGlasses!")
                    st.balloons()
                    st.rerun()
                else:
                    st.error("Registration failed. Email may already be in use. Please try again.")

# Login link
st.markdown("---")
st.markdown("Already have an account? [Login here](login)")


