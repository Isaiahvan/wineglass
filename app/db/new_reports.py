"""New report types for Phase 7."""

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os


def _database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///orderport.db")


def get_customer_free_tastings(start_date: str, end_date: str) -> list[dict]:
    """Get customer free tastings report - reservations with customer info."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        r.customerNumber,
                        r.firstName || ' ' || r.lastName as customer_name,
                        r.email,
                        COUNT(DISTINCT r.id) as tasting_count,
                        SUM(r.occupants) as total_occupants,
                        r.tastingRoomName,
                        r.areaName,
                        MIN(r.start) as first_tasting,
                        MAX(r.start) as last_tasting
                    FROM reservations r
                    WHERE DATE(r.start) BETWEEN :start AND :end
                    AND r.status != 'Cancelled'
                    GROUP BY r.customerNumber, r.firstName, r.lastName, r.email, r.tastingRoomName, r.areaName
                    ORDER BY tasting_count DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_fulfillment_report(start_date: str, end_date: str) -> list[dict]:
    """Get fulfillment report - orders by delivery method."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        COALESCE(fo.deliveryMethod, 'Unknown') as delivery_method,
                        COUNT(DISTINCT fo.orderNumber) as order_count,
                        COUNT(DISTINCT fo.customerNumber) as customer_count,
                        SUM(fo.total) as total_sales,
                        SUM(foi.qty) as total_items,
                        AVG(fo.total) as avg_order_value
                    FROM fact_orders fo
                    LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    GROUP BY fo.deliveryMethod
                    ORDER BY total_sales DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_guest_conversion_report(start_date: str, end_date: str) -> list[dict]:
    """Get guest conversion report - customers who had reservations and then purchased."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        r.customerNumber,
                        r.firstName || ' ' || r.lastName as customer_name,
                        r.email,
                        COUNT(DISTINCT r.id) as reservation_count,
                        MIN(r.start) as first_reservation,
                        MAX(r.start) as last_reservation,
                        COUNT(DISTINCT fo.orderNumber) as order_count,
                        SUM(fo.total) as total_spent,
                        MIN(fo.order_date) as first_purchase_date,
                        CASE 
                            WHEN COUNT(DISTINCT fo.orderNumber) > 0 THEN 'Converted'
                            ELSE 'Not Converted'
                        END as conversion_status
                    FROM reservations r
                    LEFT JOIN fact_orders fo ON r.customerNumber = fo.customerNumber
                        AND DATE(fo.order_date) >= DATE(r.start)
                    WHERE DATE(r.start) BETWEEN :start AND :end
                    AND r.status != 'Cancelled'
                    GROUP BY r.customerNumber, r.firstName, r.lastName, r.email
                    ORDER BY total_spent DESC, reservation_count DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_inventory_report(start_date: str, end_date: str) -> list[dict]:
    """Get inventory report - product sales and stock insights."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        c.opsku,
                        c.title as product_name,
                        c.productType,
                        c.productSubType,
                        c.status as catalog_status,
                        c.retailPrice,
                        COALESCE(SUM(foi.qty), 0) as units_sold,
                        COALESCE(SUM(foi.revenue), 0) as revenue,
                        COALESCE(COUNT(DISTINCT foi.orderNumber), 0) as order_count,
                        COALESCE(AVG(foi.unit_price), 0) as avg_selling_price,
                        COALESCE(c.retailPrice, 0) - COALESCE(AVG(foi.unit_price), 0) as price_difference
                    FROM catalog c
                    LEFT JOIN fact_order_items foi ON c.opsku = foi.product_sku
                    LEFT JOIN fact_orders fo ON foi.orderNumber = fo.orderNumber
                        AND fo.order_date BETWEEN :start AND :end
                    GROUP BY c.opsku, c.title, c.productType, c.productSubType, c.status, c.retailPrice
                    HAVING units_sold > 0 OR catalog_status = 'Active'
                    ORDER BY revenue DESC, units_sold DESC
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            return [dict(r) for r in rows]
    except OperationalError:
        return []


def get_sales_by_hour(start_date: str, end_date: str) -> list[dict]:
    """Get sales by hour of day for analyzing peak sales times."""
    engine = create_engine(_database_url(), future=True)
    try:
        with engine.begin() as conn:
            rows = conn.execute(
                text("""
                    SELECT 
                        CAST(strftime('%H', o.saleDate) AS INTEGER) as hour,
                        COUNT(DISTINCT fo.orderNumber) as order_count,
                        SUM(fo.total) as total_sales,
                        AVG(fo.total) as avg_order_value,
                        SUM(foi.qty) as total_items
                    FROM fact_orders fo
                    JOIN orders o ON fo.orderNumber = o.orderNumber
                    LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber
                    WHERE fo.order_date BETWEEN :start AND :end
                    AND o.saleDate IS NOT NULL
                    GROUP BY hour
                    ORDER BY hour
                """),
                {"start": start_date, "end": end_date},
            ).mappings().all()
            # Format hour as string for chart display (e.g., "9 AM", "2 PM")
            result = []
            for r in rows:
                row_dict = dict(r)
                hour = int(row_dict.get("hour", 0))
                if hour == 0:
                    hour_str = "12 AM"
                elif hour < 12:
                    hour_str = f"{hour} AM"
                elif hour == 12:
                    hour_str = "12 PM"
                else:
                    hour_str = f"{hour - 12} PM"
                row_dict["hour"] = hour_str
                result.append(row_dict)
            return result
    except OperationalError:
        return []

