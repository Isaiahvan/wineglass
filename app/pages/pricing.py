"""Pricing page for subscription plans."""
import streamlit as st
from app.middleware import redirect_authenticated_user

st.set_page_config(page_title="Pricing • WineGlasses", layout="wide")

# Authenticated users should view billing rather than public pricing
redirect_authenticated_user("pages/billing.py")

st.title("💰 Pricing Plans")

st.markdown("Choose the plan that's right for your winery.")

# Pricing plans
plans = [
    {
        "name": "Free",
        "price": "$0",
        "period": "forever",
        "tier": "free",
        "features": [
            "1 user",
            "1,000 API calls/month",
            "30 days data retention",
            "Basic reports",
            "Email support",
        ],
        "button_text": "Get Started",
        "button_type": "primary",
    },
    {
        "name": "Starter",
        "price": "$29",
        "period": "per month",
        "tier": "starter",
        "features": [
            "5 users",
            "10,000 API calls/month",
            "90 days data retention",
            "Basic & advanced reports",
            "Dashboard customization",
            "Email support",
        ],
        "button_text": "Start Free Trial",
        "button_type": "primary",
        "popular": True,
    },
    {
        "name": "Professional",
        "price": "$99",
        "period": "per month",
        "tier": "professional",
        "features": [
            "20 users",
            "100,000 API calls/month",
            "1 year data retention",
            "All reports & custom reports",
            "Full dashboard customization",
            "API access",
            "Priority email support",
        ],
        "button_text": "Start Free Trial",
        "button_type": "primary",
    },
    {
        "name": "Enterprise",
        "price": "Custom",
        "period": "contact us",
        "tier": "enterprise",
        "features": [
            "Unlimited users",
            "Unlimited API calls",
            "Unlimited data retention",
            "All features",
            "Custom integrations",
            "Dedicated support",
            "SLA guarantee",
        ],
        "button_text": "Contact Sales",
        "button_type": "secondary",
    },
]

# Display plans in columns
cols = st.columns(4)

for i, plan in enumerate(plans):
    with cols[i]:
        container = st.container(border=True)
        with container:
            if plan.get("popular"):
                st.markdown("**⭐ Most Popular**")
            
            st.subheader(plan["name"])
            st.markdown(f"### {plan['price']}")
            st.caption(plan["period"])
            
            st.markdown("---")
            
            for feature in plan["features"]:
                st.markdown(f"✅ {feature}")
            
            st.markdown("---")
            
            if st.button(plan["button_text"], key=f"plan_{plan['tier']}", use_container_width=True, type=plan["button_type"]):
                if plan["tier"] == "free":
                    st.switch_page("pages/register.py")
                elif plan["tier"] == "enterprise":
                    st.info("📧 Please contact sales@wineglasses.com for Enterprise pricing.")
                else:
                    # Redirect to registration with plan selection
                    st.info("💳 Payment integration coming soon! Sign up to get started.")
                    st.switch_page("pages/register.py")

st.markdown("---")
st.markdown("### Frequently Asked Questions")

with st.expander("Can I change plans later?"):
    st.write("Yes! You can upgrade or downgrade your plan at any time from the Billing page.")

with st.expander("Do you offer discounts for annual plans?"):
    st.write("Yes! Contact us for annual pricing which includes a 20% discount.")

with st.expander("What happens if I exceed my plan limits?"):
    st.write("We'll notify you before you reach your limits. You can upgrade your plan or purchase additional capacity.")

with st.expander("Is there a free trial?"):
    st.write("Yes! All paid plans include a 14-day free trial. No credit card required.")

