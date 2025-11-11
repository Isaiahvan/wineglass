"""Stripe webhook handlers."""
import os
import stripe
import logging
from flask import Flask, request, jsonify
from app.billing.subscription_manager import get_subscription_manager
from app.db.database import create_db_engine
from sqlalchemy import text

logger = logging.getLogger(__name__)

# Initialize Stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET")


def handle_stripe_webhook(event_type: str, data: dict) -> bool:
    """Handle Stripe webhook events."""
    subscription_manager = get_subscription_manager()
    
    try:
        if event_type == "customer.subscription.created":
            # New subscription created
            subscription = data["object"]
            organization_id = subscription.get("metadata", {}).get("organization_id")
            if organization_id:
                subscription_manager.update_subscription_from_stripe(subscription["id"])
                logger.info(f"Subscription created for organization: {organization_id}")
        
        elif event_type == "customer.subscription.updated":
            # Subscription updated
            subscription = data["object"]
            subscription_manager.update_subscription_from_stripe(subscription["id"])
            logger.info(f"Subscription updated: {subscription['id']}")
        
        elif event_type == "customer.subscription.deleted":
            # Subscription canceled
            subscription = data["object"]
            subscription_manager.update_subscription_from_stripe(subscription["id"])
            logger.info(f"Subscription deleted: {subscription['id']}")
        
        elif event_type == "invoice.payment_succeeded":
            # Payment succeeded
            invoice = data["object"]
            subscription_id = invoice.get("subscription")
            if subscription_id:
                # Update subscription status
                subscription_manager.update_subscription_from_stripe(subscription_id)
                
                # Record payment in database
                engine = create_db_engine()
                with engine.begin() as conn:
                    # Get organization_id from subscription
                    result = conn.execute(
                        text("SELECT organization_id FROM subscriptions WHERE stripe_subscription_id = :sub_id"),
                        {"sub_id": subscription_id}
                    )
                    row = result.fetchone()
                    if row:
                        organization_id = str(row[0])
                        
                        # Insert payment record
                        conn.execute(
                            text("""
                                INSERT INTO payment_history (
                                    organization_id, stripe_payment_intent_id, stripe_invoice_id,
                                    amount, currency, status, description
                                )
                                VALUES (
                                    :org_id, :payment_intent_id, :invoice_id,
                                    :amount, :currency, :status, :description
                                )
                            """),
                            {
                                "org_id": organization_id,
                                "payment_intent_id": invoice.get("payment_intent"),
                                "invoice_id": invoice.get("id"),
                                "amount": invoice.get("amount_paid", 0) / 100,  # Convert from cents
                                "currency": invoice.get("currency", "usd"),
                                "status": "succeeded",
                                "description": invoice.get("description", "Subscription payment"),
                            }
                        )
                logger.info(f"Payment succeeded for subscription: {subscription_id}")
        
        elif event_type == "invoice.payment_failed":
            # Payment failed
            invoice = data["object"]
            subscription_id = invoice.get("subscription")
            if subscription_id:
                # Record failed payment
                engine = create_db_engine()
                with engine.begin() as conn:
                    result = conn.execute(
                        text("SELECT organization_id FROM subscriptions WHERE stripe_subscription_id = :sub_id"),
                        {"sub_id": subscription_id}
                    )
                    row = result.fetchone()
                    if row:
                        organization_id = str(row[0])
                        
                        conn.execute(
                            text("""
                                INSERT INTO payment_history (
                                    organization_id, stripe_payment_intent_id, stripe_invoice_id,
                                    amount, currency, status, description
                                )
                                VALUES (
                                    :org_id, :payment_intent_id, :invoice_id,
                                    :amount, :currency, :status, :description
                                )
                            """),
                            {
                                "org_id": organization_id,
                                "payment_intent_id": invoice.get("payment_intent"),
                                "invoice_id": invoice.get("id"),
                                "amount": invoice.get("amount_due", 0) / 100,
                                "currency": invoice.get("currency", "usd"),
                                "status": "failed",
                                "description": invoice.get("description", "Subscription payment failed"),
                            }
                        )
                logger.warning(f"Payment failed for subscription: {subscription_id}")
        
        return True
    
    except Exception as e:
        logger.error(f"Error handling Stripe webhook event {event_type}: {e}")
        return False


def create_webhook_app():
    """Create Flask app for handling Stripe webhooks."""
    app = Flask(__name__)
    
    @app.route("/webhooks/stripe", methods=["POST"])
    def stripe_webhook():
        """Handle Stripe webhook events."""
        payload = request.get_data(as_text=True)
        sig_header = request.headers.get("Stripe-Signature")
        
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, webhook_secret
            )
        except ValueError as e:
            logger.error(f"Invalid payload: {e}")
            return jsonify({"error": "Invalid payload"}), 400
        except stripe.error.SignatureVerificationError as e:
            logger.error(f"Invalid signature: {e}")
            return jsonify({"error": "Invalid signature"}), 400
        
        # Handle the event
        event_type = event["type"]
        data = event["data"]
        
        success = handle_stripe_webhook(event_type, data)
        
        if success:
            return jsonify({"status": "success"}), 200
        else:
            return jsonify({"error": "Webhook handling failed"}), 500
    
    return app

