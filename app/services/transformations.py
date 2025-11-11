from __future__ import annotations

from datetime import datetime
from typing import Dict, Any

from app.db import repo


def classify_channel(order_source: str | None, sale_location: str | None) -> str:
    """Classify sales channel from orderSource and saleLocation."""
    if not order_source:
        return "Unknown"
    
    source_lower = order_source.lower()
    location_lower = (sale_location or "").lower()
    
    # Wine Club shipments
    if "wine club" in source_lower or "club" in source_lower:
        return "WC"
    
    # E-commerce
    if "ecomm" in source_lower or "online" in source_lower or "web" in source_lower:
        return "EComm"
    
    # Tasting Room
    if "point of sale" in source_lower or "pos" in source_lower or "tasting" in location_lower:
        return "TR"
    
    # Inbound phone orders
    if "phone" in source_lower or "inbound" in source_lower:
        return "Inbound"
    
    # Retail / Wholesale
    if "retail" in source_lower or "wholesale" in source_lower:
        return "Retail/Wholesale"
    
    return "Other"


def classify_customer_type(customer_class: str | None, order_history_count: int) -> str:
    """Classify customer type based on customerClass and order history."""
    if not customer_class:
        return "Other"
    
    class_lower = customer_class.lower()
    
    # Check for club member indicators
    if "club" in class_lower or "member" in class_lower:
        return "Club Member"
    
    # First time vs repeat based on order count
    if order_history_count == 1:
        return "1st Time Customer"
    elif order_history_count > 1:
        return "Repeat Customer"
    
    return "Other"


def transform_orders_to_facts() -> tuple[int, int]:
    """Transform raw orders into fact_orders and fact_order_items tables.
    
    Returns: (number of orders transformed, number of items transformed)
    """
    from sqlalchemy import create_engine, text
    import os
    
    db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
    engine = create_engine(db_url, future=True)
    
    with engine.begin() as conn:
        # Get existing columns in the orders table
        columns_result = conn.execute(text("PRAGMA table_info(orders)"))
        existing_columns = {row[1] for row in columns_result}
        
        # Define desired columns and use COALESCE for optional ones
        desired_columns = {
            "orderNumber", "saleDate", "orderSource", "saleLocation",
            "customerClass", "customerNumber",
            "totalCost", "totalTax", "subTotal", "saleRep",
            "orderStatus", "originalOrderSource", "cashier", "deliveryMethod",
            "billCountry", "billState", "shipCountry", "shipState", "shipCounty",
            "couponCode", "appVersion", "deviceName"
        }
        
        # Build SELECT clause - use COALESCE for optional columns that might not exist
        select_parts = []
        for col in sorted(desired_columns):
            if col in existing_columns:
                select_parts.append(f"o.{col}")
            else:
                # Column doesn't exist, use NULL
                select_parts.append(f"NULL as {col}")
        
        # Handle totalTips separately (it's optional)
        if "totalTips" in existing_columns:
            select_parts.append("o.totalTips")
        else:
            select_parts.append("NULL as totalTips")
        
        # Get all orders with their details (including new fields)
        query = f"""
            SELECT 
                {', '.join(select_parts)}
            FROM orders o
            ORDER BY o.saleDate
        """
        orders_data = conn.execute(text(query)).mappings().all()
        
        orders_transformed = 0
        items_transformed = 0
        
        for order in orders_data:
            order_num = order["orderNumber"]
            sale_date = order["saleDate"]
            if sale_date:
                # Parse date
                try:
                    if isinstance(sale_date, str):
                        order_date = datetime.fromisoformat(sale_date.replace("Z", "+00:00")).date()
                    else:
                        order_date = sale_date
                except:
                    continue
            else:
                continue
            
            # Classify channel
            channel = classify_channel(order["orderSource"], order["saleLocation"])
            
            # Get order history count for customer type classification
            order_count = conn.execute(
                text("SELECT COUNT(*) FROM orders WHERE customerNumber = :cn"),
                {"cn": order["customerNumber"]}
            ).scalar_one()
            customer_type = classify_customer_type(order["customerClass"], order_count)
            
            # Determine order type (could be enhanced)
            order_type = "Sale"  # Default
            
            # Upsert fact_orders (SQLite compatible) - including all new fields
            conn.execute(
                text("""
                    INSERT OR REPLACE INTO fact_orders(
                        orderNumber, order_date, order_type, channel, customer_type,
                        employee, customerNumber, total, tips, tax, subTotal,
                        orderSource, saleLocation, orderStatus, originalOrderSource,
                        cashier, deliveryMethod, billCountry, billState, shipCountry,
                        shipState, shipCounty, couponCode, appVersion, deviceName
                    ) VALUES(
                        :orderNumber, :order_date, :order_type, :channel, :customer_type,
                        :employee, :customerNumber, :total, :tips, :tax, :subTotal,
                        :orderSource, :saleLocation, :orderStatus, :originalOrderSource,
                        :cashier, :deliveryMethod, :billCountry, :billState, :shipCountry,
                        :shipState, :shipCounty, :couponCode, :appVersion, :deviceName
                    )
                """),
                {
                    "orderNumber": order_num,
                    "order_date": order_date.isoformat(),
                    "order_type": order_type,
                    "channel": channel,
                    "customer_type": customer_type,
                    "employee": order.get("saleRep"),  # Use saleRep from orders table
                    "customerNumber": order["customerNumber"],
                    "total": float(order["totalCost"] or 0),
                    "tips": float(order.get("totalTips") or 0),
                    "tax": float(order["totalTax"] or 0),
                    "subTotal": float(order["subTotal"] or 0),
                    "orderSource": order["orderSource"],
                    "saleLocation": order["saleLocation"],
                    "orderStatus": order.get("orderStatus"),
                    "originalOrderSource": order.get("originalOrderSource"),
                    "cashier": order.get("cashier"),
                    "deliveryMethod": order.get("deliveryMethod"),
                    "billCountry": order.get("billCountry"),
                    "billState": order.get("billState"),
                    "shipCountry": order.get("shipCountry"),
                    "shipState": order.get("shipState"),
                    "shipCounty": order.get("shipCounty"),
                    "couponCode": order.get("couponCode"),
                    "appVersion": order.get("appVersion"),
                    "deviceName": order.get("deviceName"),
                }
            )
            orders_transformed += 1
            
            # Get line items for this order (including new fields)
            items = conn.execute(
                text("""
                    SELECT oPSKU, productTitle, productType, productCategory,
                           qty, unitPrice, revenue, netRevenue,
                           productBrand, productVintage, productVarietal, productVendor,
                           alcoholLevel, isSparklingWine, isArtificiallyCarbonated
                    FROM order_line_items
                    WHERE orderNumber = :on
                """),
                {"on": order_num}
            ).mappings().all()
            
            # Delete existing fact items for this order
            conn.execute(
                text("DELETE FROM fact_order_items WHERE orderNumber = :on"),
                {"on": order_num}
            )
            
            # Insert fact items (including all new product fields)
            for item in items:
                extended_price = float(item.get("unitPrice", 0) or 0) * int(item.get("qty", 0) or 0)
                conn.execute(
                    text("""
                        INSERT INTO fact_order_items(
                            orderNumber, product_sku, product_title, product_type,
                            product_category, qty, unit_price, extended_price,
                            revenue, net_revenue, product_brand, product_vintage,
                            product_varietal, product_vendor, alcohol_level,
                            is_sparkling_wine, is_artificially_carbonated
                        ) VALUES(
                            :orderNumber, :product_sku, :product_title, :product_type,
                            :product_category, :qty, :unit_price, :extended_price,
                            :revenue, :net_revenue, :product_brand, :product_vintage,
                            :product_varietal, :product_vendor, :alcohol_level,
                            :is_sparkling_wine, :is_artificially_carbonated
                        )
                    """),
                    {
                        "orderNumber": order_num,
                        "product_sku": item.get("oPSKU"),
                        "product_title": item.get("productTitle"),
                        "product_type": item.get("productType"),
                        "product_category": item.get("productCategory"),
                        "qty": int(item.get("qty", 0) or 0),
                        "unit_price": float(item.get("unitPrice", 0) or 0),
                        "extended_price": extended_price,
                        "revenue": float(item.get("revenue", 0) or 0),
                        "net_revenue": float(item.get("netRevenue", 0) or 0),
                        "product_brand": item.get("productBrand"),
                        "product_vintage": item.get("productVintage"),
                        "product_varietal": item.get("productVarietal"),
                        "product_vendor": item.get("productVendor"),
                        "alcohol_level": item.get("alcoholLevel"),
                        "is_sparkling_wine": int(item.get("isSparklingWine") or 0),
                        "is_artificially_carbonated": int(item.get("isArtificiallyCarbonated") or 0),
                    }
                )
                items_transformed += 1
    
    return orders_transformed, items_transformed

