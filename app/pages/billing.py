"""Billing and subscription management page."""
import streamlit as st
from app.middleware import require_authentication
from app.billing.subscription_manager import get_subscription_manager, PLAN_LIMITS
from app.billing.stripe_client import get_stripe_client
from app.core.tenant_context import TenantContext
from app.components.ui import render_dashboard_page
from app.auth.session_manager import get_current_user
import os

st.set_page_config(page_title="Billing • WineGlasses", layout="wide")

# Require authentication
require_authentication()

user = get_current_user()
organization_id = TenantContext.get_current_organization_id()

stripe_secret = os.getenv("STRIPE_SECRET_KEY")
stripe_configured = bool(stripe_secret)
subscription_manager = None
stripe_client = None

if stripe_configured:
    try:
        subscription_manager = get_subscription_manager()
        stripe_client = get_stripe_client()
    except ValueError:
        stripe_configured = False

# Shared navigation / styling
render_dashboard_page(
    "Billing & Subscription",
    "Review plan details and manage your WineGlasses subscription.",
    icon="💳",
)

if not organization_id:
    st.error("Organization not found. Please contact support.")
    st.stop()

# Get current subscription
subscription = subscription_manager.get_organization_subscription(organization_id) if subscription_manager else None
plan_tier = user.get("plan_tier", "free") if user else "free"
plan_limits = PLAN_LIMITS.get(plan_tier.lower(), PLAN_LIMITS["free"])

# Display current plan
st.subheader("Current Plan")
col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Plan Tier", plan_tier.title())
with col2:
    if subscription:
        st.metric("Status", subscription.get("status", "active").title())
    else:
        st.metric("Status", "Free")
with col3:
    if subscription and subscription.get("current_period_end"):
        from datetime import datetime
        end_date = subscription["current_period_end"]
        if isinstance(end_date, str):
            end_date = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
        st.metric("Renewal Date", end_date.strftime("%Y-%m-%d") if end_date else "N/A")

# Plan limits
st.subheader("Plan Limits")
limits_col1, limits_col2, limits_col3, limits_col4 = st.columns(4)

with limits_col1:
    max_users = plan_limits.get("max_users", 1)
    st.metric("Max Users", "Unlimited" if max_users == -1 else str(max_users))
with limits_col2:
    api_calls = plan_limits.get("api_calls_per_month", 1000)
    st.metric("API Calls/Month", "Unlimited" if api_calls == -1 else f"{api_calls:,}")
with limits_col3:
    retention = plan_limits.get("data_retention_days", 30)
    st.metric("Data Retention", "Unlimited" if retention == -1 else f"{retention} days")
with limits_col4:
    features = plan_limits.get("features", [])
    st.metric("Features", len(features))

# Features
st.subheader("Features")
feature_list = plan_limits.get("features", [])
for feature in feature_list:
    st.markdown(f"- ✅ {feature.replace('_', ' ').title()}")

# Upgrade/Manage subscription
st.divider()
st.subheader("Manage Subscription")

if not stripe_configured:
    st.info("Stripe billing keys are not configured. Subscription upgrades and billing management are disabled.")

if plan_tier == "free":
    st.info("Upgrade to a paid plan to unlock more features and higher limits.")
    
    # Display pricing plans
    st.markdown("### Available Plans")
    
    plans = [
        {"name": "Starter", "price": "$29/month", "tier": "starter", "features": ["5 users", "10K API calls/month", "90 days retention"]},
        {"name": "Professional", "price": "$99/month", "tier": "professional", "features": ["20 users", "100K API calls/month", "1 year retention"]},
        {"name": "Enterprise", "price": "Custom", "tier": "enterprise", "features": ["Unlimited users", "Unlimited API calls", "Unlimited retention"]},
    ]
    
    for plan in plans:
        with st.expander(f"{plan['name']} - {plan['price']}"):
            st.markdown(f"**Features:**")
            for feature in plan['features']:
                st.markdown(f"- {feature}")
            
            if plan['tier'] != "enterprise":
                if st.button(f"Upgrade to {plan['name']}", key=f"upgrade_{plan['tier']}"):
                    if stripe_configured and subscription_manager and stripe_client:
                        st.info("💳 Payment integration coming soon! Contact us to upgrade.")
                    else:
                        st.info("Billing integration is not configured. Please contact support to upgrade.")
            else:
                if st.button(f"Contact Sales for {plan['name']}", key=f"contact_{plan['tier']}"):
                    st.info("📧 Please contact sales@wineglasses.com for Enterprise pricing.")
else:
    if not stripe_configured or not subscription_manager or not stripe_client:
        st.warning("Billing management is currently disabled because Stripe keys are missing.")
    elif subscription:
        if subscription.get("cancel_at_period_end"):
            st.warning("Your subscription will be canceled at the end of the current billing period.")
            if st.button("Reactivate Subscription"):
                try:
                    stripe_client.update_subscription(
                        subscription["stripe_subscription_id"],
                        cancel_at_period_end=False,
                    )
                    subscription_manager.update_subscription_from_stripe(subscription["stripe_subscription_id"])
                    st.success("Subscription reactivated!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error reactivating subscription: {e}")
        else:
            if st.button("Cancel Subscription"):
                if st.session_state.get("confirm_cancel"):
                    try:
                        subscription_manager.cancel_subscription(organization_id, immediately=False)
                        st.success("Subscription will be canceled at the end of the billing period.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error canceling subscription: {e}")
                else:
                    st.session_state.confirm_cancel = True
                    st.warning("Are you sure you want to cancel? Click again to confirm.")
    
    stripe_publishable_key = os.getenv("STRIPE_PUBLISHABLE_KEY")
    if (
        stripe_configured
        and subscription_manager
        and stripe_client
        and stripe_publishable_key
        and subscription
        and subscription.get("stripe_subscription_id")
    ):
        st.markdown("### Manage Payment Method")
        st.info("Use Stripe Customer Portal to update your payment method, view invoices, and manage billing.")
        
        # Note: In production, you would create a portal session and redirect
        # For now, we'll just show a message
        st.caption("Stripe Customer Portal integration coming soon.")

# Payment history
st.divider()
st.subheader("Payment History")

# TODO: Implement payment history display
st.info("Payment history will be displayed here once payments are processed.")

