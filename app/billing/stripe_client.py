"""Stripe API client wrapper."""
import os
import stripe
from typing import Optional, Dict, Any, List
import logging

logger = logging.getLogger(__name__)

# Initialize Stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")


class StripeClient:
    """Wrapper for Stripe API operations."""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize Stripe client."""
        self.api_key = api_key or stripe.api_key
        if not self.api_key:
            raise ValueError("STRIPE_SECRET_KEY must be set in environment variables")
        stripe.api_key = self.api_key
    
    def create_customer(
        self,
        email: str,
        name: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Create a Stripe customer."""
        try:
            customer = stripe.Customer.create(
                email=email,
                name=name,
                metadata=metadata or {},
            )
            return customer
        except stripe.error.StripeError as e:
            logger.error(f"Error creating Stripe customer: {e}")
            raise
    
    def get_customer(self, customer_id: str) -> Optional[Dict[str, Any]]:
        """Get a Stripe customer by ID."""
        try:
            customer = stripe.Customer.retrieve(customer_id)
            return customer
        except stripe.error.StripeError as e:
            logger.error(f"Error retrieving Stripe customer: {e}")
            return None
    
    def create_subscription(
        self,
        customer_id: str,
        price_id: str,
        metadata: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Create a Stripe subscription."""
        try:
            subscription = stripe.Subscription.create(
                customer=customer_id,
                items=[{"price": price_id}],
                metadata=metadata or {},
            )
            return subscription
        except stripe.error.StripeError as e:
            logger.error(f"Error creating Stripe subscription: {e}")
            raise
    
    def get_subscription(self, subscription_id: str) -> Optional[Dict[str, Any]]:
        """Get a Stripe subscription by ID."""
        try:
            subscription = stripe.Subscription.retrieve(subscription_id)
            return subscription
        except stripe.error.StripeError as e:
            logger.error(f"Error retrieving Stripe subscription: {e}")
            return None
    
    def update_subscription(
        self,
        subscription_id: str,
        price_id: Optional[str] = None,
        cancel_at_period_end: Optional[bool] = None,
        metadata: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Update a Stripe subscription."""
        try:
            subscription = stripe.Subscription.retrieve(subscription_id)
            
            update_params = {}
            if price_id:
                # Update subscription item price
                subscription_item_id = subscription["items"]["data"][0]["id"]
                update_params["items"] = [{
                    "id": subscription_item_id,
                    "price": price_id,
                }]
            if cancel_at_period_end is not None:
                update_params["cancel_at_period_end"] = cancel_at_period_end
            if metadata:
                update_params["metadata"] = {**subscription.get("metadata", {}), **metadata}
            
            updated_subscription = stripe.Subscription.modify(subscription_id, **update_params)
            return updated_subscription
        except stripe.error.StripeError as e:
            logger.error(f"Error updating Stripe subscription: {e}")
            raise
    
    def cancel_subscription(self, subscription_id: str, immediately: bool = False) -> Dict[str, Any]:
        """Cancel a Stripe subscription."""
        try:
            if immediately:
                subscription = stripe.Subscription.delete(subscription_id)
            else:
                subscription = stripe.Subscription.modify(
                    subscription_id,
                    cancel_at_period_end=True,
                )
            return subscription
        except stripe.error.StripeError as e:
            logger.error(f"Error canceling Stripe subscription: {e}")
            raise
    
    def list_prices(self, active: bool = True) -> List[Dict[str, Any]]:
        """List Stripe prices (subscription plans)."""
        try:
            prices = stripe.Price.list(active=active, type="recurring")
            return prices.data
        except stripe.error.StripeError as e:
            logger.error(f"Error listing Stripe prices: {e}")
            return []
    
    def create_checkout_session(
        self,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
        metadata: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Create a Stripe Checkout session."""
        try:
            session = stripe.checkout.Session.create(
                customer=customer_id,
                payment_method_types=["card"],
                line_items=[{
                    "price": price_id,
                    "quantity": 1,
                }],
                mode="subscription",
                success_url=success_url,
                cancel_url=cancel_url,
                metadata=metadata or {},
            )
            return session
        except stripe.error.StripeError as e:
            logger.error(f"Error creating Stripe Checkout session: {e}")
            raise
    
    def create_portal_session(
        self,
        customer_id: str,
        return_url: str,
    ) -> Dict[str, Any]:
        """Create a Stripe Customer Portal session."""
        try:
            session = stripe.billing_portal.Session.create(
                customer=customer_id,
                return_url=return_url,
            )
            return session
        except stripe.error.StripeError as e:
            logger.error(f"Error creating Stripe Portal session: {e}")
            raise


# Global Stripe client instance
_stripe_client: Optional[StripeClient] = None


def get_stripe_client() -> StripeClient:
    """Get the global Stripe client instance."""
    global _stripe_client
    if _stripe_client is None:
        _stripe_client = StripeClient()
    return _stripe_client

