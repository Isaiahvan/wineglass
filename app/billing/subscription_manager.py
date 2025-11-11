"""Subscription management for organizations."""
from typing import Optional, Dict, Any
from datetime import datetime
from sqlalchemy import create_engine, text
from app.db.database import create_db_engine
from app.billing.stripe_client import StripeClient, get_stripe_client
from app.core.tenant_context import TenantContext
import logging

logger = logging.getLogger(__name__)

PLAN_LIMITS: Dict[str, Dict[str, Any]] = {
    "free": {
        "max_users": 1,
        "max_organizations": 1,
        "api_calls_per_month": 1000,
        "data_retention_days": 30,
        "features": ["basic_reports", "email_support"],
    },
    "starter": {
        "max_users": 5,
        "max_organizations": 1,
        "api_calls_per_month": 10000,
        "data_retention_days": 90,
        "features": ["basic_reports", "advanced_reports", "email_support", "dashboard_customization"],
    },
    "professional": {
        "max_users": 20,
        "max_organizations": 1,
        "api_calls_per_month": 100000,
        "data_retention_days": 365,
        "features": [
            "basic_reports",
            "advanced_reports",
            "custom_reports",
            "email_support",
            "priority_support",
            "dashboard_customization",
            "api_access",
        ],
    },
    "enterprise": {
        "max_users": -1,
        "max_organizations": -1,
        "api_calls_per_month": -1,
        "data_retention_days": -1,
        "features": ["all_features", "dedicated_support", "custom_integrations", "sla"],
    },
}


class SubscriptionManager:
    """Manages subscriptions for organizations."""
    
    def __init__(self):
        self.engine = create_db_engine()
        self.stripe_client = get_stripe_client()
    
    def get_organization_subscription(self, organization_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get subscription for an organization."""
        org_id = organization_id or TenantContext.get_current_organization_id()
        if not org_id:
            return None
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT id, organization_id, stripe_subscription_id, plan_tier, status,
                               current_period_start, current_period_end, cancel_at_period_end, canceled_at
                        FROM subscriptions
                        WHERE organization_id = :org_id
                        ORDER BY created_at DESC
                        LIMIT 1
                    """),
                    {"org_id": org_id}
                )
                row = result.fetchone()
                
                if row:
                    return {
                        "id": str(row[0]),
                        "organization_id": str(row[1]),
                        "stripe_subscription_id": row[2],
                        "plan_tier": row[3],
                        "status": row[4],
                        "current_period_start": row[5],
                        "current_period_end": row[6],
                        "cancel_at_period_end": row[7],
                        "canceled_at": row[8],
                    }
        except Exception as e:
            logger.error(f"Error getting organization subscription: {e}")
        
        return None
    
    def create_subscription(
        self,
        organization_id: str,
        customer_id: str,
        price_id: str,
        plan_tier: str,
    ) -> Optional[Dict[str, Any]]:
        """Create a new subscription for an organization."""
        try:
            # Create subscription in Stripe
            stripe_subscription = self.stripe_client.create_subscription(
                customer_id=customer_id,
                price_id=price_id,
                metadata={"organization_id": organization_id, "plan_tier": plan_tier},
            )
            
            # Save to database
            with self.engine.begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO subscriptions (
                            organization_id, stripe_subscription_id, plan_tier, status,
                            current_period_start, current_period_end, cancel_at_period_end
                        )
                        VALUES (
                            :org_id, :stripe_sub_id, :plan_tier, :status,
                            :period_start, :period_end, :cancel_at_period_end
                        )
                    """),
                    {
                        "org_id": organization_id,
                        "stripe_sub_id": stripe_subscription.id,
                        "plan_tier": plan_tier,
                        "status": stripe_subscription.status,
                        "period_start": datetime.fromtimestamp(stripe_subscription.current_period_start),
                        "period_end": datetime.fromtimestamp(stripe_subscription.current_period_end),
                        "cancel_at_period_end": stripe_subscription.cancel_at_period_end or False,
                    }
                )
                
                # Update organization with subscription info
                conn.execute(
                    text("""
                        UPDATE organizations
                        SET stripe_subscription_id = :stripe_sub_id, plan_tier = :plan_tier
                        WHERE id = :org_id
                    """),
                    {
                        "stripe_sub_id": stripe_subscription.id,
                        "plan_tier": plan_tier,
                        "org_id": organization_id,
                    }
                )
            
            return self.get_organization_subscription(organization_id)
        
        except Exception as e:
            logger.error(f"Error creating subscription: {e}")
            return None
    
    def update_subscription_from_stripe(self, stripe_subscription_id: str) -> bool:
        """Update subscription in database from Stripe."""
        try:
            # Get subscription from Stripe
            stripe_subscription = self.stripe_client.get_subscription(stripe_subscription_id)
            if not stripe_subscription:
                return False
            
            # Update in database
            with self.engine.begin() as conn:
                conn.execute(
                    text("""
                        UPDATE subscriptions
                        SET status = :status,
                            current_period_start = :period_start,
                            current_period_end = :period_end,
                            cancel_at_period_end = :cancel_at_period_end,
                            canceled_at = :canceled_at,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE stripe_subscription_id = :stripe_sub_id
                    """),
                    {
                        "stripe_sub_id": stripe_subscription_id,
                        "status": stripe_subscription.status,
                        "period_start": datetime.fromtimestamp(stripe_subscription.current_period_start),
                        "period_end": datetime.fromtimestamp(stripe_subscription.current_period_end),
                        "cancel_at_period_end": stripe_subscription.cancel_at_period_end or False,
                        "canceled_at": datetime.fromtimestamp(stripe_subscription.canceled_at) if stripe_subscription.canceled_at else None,
                    }
                )
                
                # Update organization plan tier
                conn.execute(
                    text("""
                        UPDATE organizations
                        SET plan_tier = :plan_tier
                        WHERE stripe_subscription_id = :stripe_sub_id
                    """),
                    {
                        "plan_tier": stripe_subscription.metadata.get("plan_tier", "free"),
                        "stripe_sub_id": stripe_subscription_id,
                    }
                )
            
            return True
        
        except Exception as e:
            logger.error(f"Error updating subscription from Stripe: {e}")
            return False
    
    def cancel_subscription(self, organization_id: str, immediately: bool = False) -> bool:
        """Cancel a subscription."""
        subscription = self.get_organization_subscription(organization_id)
        if not subscription or not subscription.get("stripe_subscription_id"):
            return False
        
        try:
            # Cancel in Stripe
            self.stripe_client.cancel_subscription(
                subscription["stripe_subscription_id"],
                immediately=immediately,
            )
            
            # Update in database
            self.update_subscription_from_stripe(subscription["stripe_subscription_id"])
            
            return True
        
        except Exception as e:
            logger.error(f"Error canceling subscription: {e}")
            return False
    
    def get_plan_limits(self, plan_tier: str) -> Dict[str, Any]:
        """Get plan limits for a plan tier."""
        return PLAN_LIMITS.get(plan_tier.lower(), PLAN_LIMITS["free"])


# Global subscription manager instance
_subscription_manager: Optional[SubscriptionManager] = None


def get_subscription_manager() -> SubscriptionManager:
    """Get the global subscription manager instance."""
    global _subscription_manager
    if _subscription_manager is None:
        _subscription_manager = SubscriptionManager()
    return _subscription_manager

