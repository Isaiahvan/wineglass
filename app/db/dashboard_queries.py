"""Dynamic query builder for dashboard filters."""

from typing import Dict, Any, List, Optional
from datetime import date
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os


class DashboardQueryBuilder:
    """Builds SQL queries dynamically based on filter selections."""
    
    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
    
    def build_query(
        self,
        filters: Dict[str, Any],
        select_fields: Optional[List[str]] = None,
        aggregate_fields: Optional[Dict[str, str]] = None
    ) -> tuple[str, Dict[str, Any]]:
        """
        Build a SQL query based on filters.
        
        Args:
            filters: Dictionary of filter values
            select_fields: List of fields to select (for non-aggregate queries)
            aggregate_fields: Dictionary of {field: aggregate_function} for aggregate queries
        
        Returns:
            Tuple of (SQL query string, parameters dictionary)
        """
        # Base query structure
        if aggregate_fields:
            # Aggregate query
            agg_selects = [f"{agg_func}({field}) AS {alias}" 
                          for alias, (field, agg_func) in aggregate_fields.items()]
            select_clause = ", ".join(agg_selects)
        elif select_fields:
            select_clause = ", ".join(select_fields)
        else:
            select_clause = "fo.*"
        
        # Build FROM clause
        from_clause = "FROM fact_orders fo"
        
        # Add JOINs if needed
        joins = []
        if self._needs_product_join(filters):
            joins.append("LEFT JOIN fact_order_items foi ON fo.orderNumber = foi.orderNumber")
        if self._needs_customer_join(filters):
            joins.append("LEFT JOIN customers c ON fo.customerNumber = c.customerNumber")
        
        join_clause = " ".join(joins)
        
        # Build WHERE clause
        where_conditions = []
        params = {}
        
        # Date range
        if filters.get("start_date"):
            where_conditions.append("fo.order_date >= :start_date")
            params["start_date"] = filters["start_date"].isoformat() if isinstance(filters["start_date"], date) else filters["start_date"]
        
        if filters.get("end_date"):
            where_conditions.append("fo.order_date <= :end_date")
            params["end_date"] = filters["end_date"].isoformat() if isinstance(filters["end_date"], date) else filters["end_date"]
        
        # Helper function to build IN clause for SQLite
        def build_in_clause(field: str, values: List[str], param_prefix: str) -> tuple[str, Dict[str, Any]]:
            """Build IN clause with individual parameters for SQLite."""
            if not values:
                return "", {}
            placeholders = []
            new_params = {}
            for i, val in enumerate(values):
                param_name = f"{param_prefix}_{i}"
                placeholders.append(f":{param_name}")
                new_params[param_name] = val
            return f"{field} IN ({', '.join(placeholders)})", new_params
        
        # Order filters
        if filters.get("order_source"):
            clause, new_params = build_in_clause("fo.orderSource", filters["order_source"], "order_source")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("original_order_source"):
            clause, new_params = build_in_clause("fo.originalOrderSource", filters["original_order_source"], "original_order_source")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("order_status"):
            clause, new_params = build_in_clause("fo.orderStatus", filters["order_status"], "order_status")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("sales_rep"):
            clause, new_params = build_in_clause("fo.employee", filters["sales_rep"], "sales_rep")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("cashier"):
            clause, new_params = build_in_clause("fo.cashier", filters["cashier"], "cashier")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("location"):
            clause, new_params = build_in_clause("fo.saleLocation", filters["location"], "location")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("customer_class_type"):
            clause, new_params = build_in_clause("fo.customer_type", filters["customer_class_type"], "customer_class_type")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("customer_class"):
            clause, new_params = build_in_clause("customerClass", filters["customer_class"], "customer_class")
            where_conditions.append("fo.customerNumber IN (SELECT customerNumber FROM orders WHERE " + clause + ")")
            params.update(new_params)
        
        if filters.get("delivery_method"):
            clause, new_params = build_in_clause("fo.deliveryMethod", filters["delivery_method"], "delivery_method")
            where_conditions.append(clause)
            params.update(new_params)
        
        # Location filters
        if filters.get("bill_country"):
            clause, new_params = build_in_clause("fo.billCountry", filters["bill_country"], "bill_country")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("bill_state"):
            clause, new_params = build_in_clause("fo.billState", filters["bill_state"], "bill_state")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("ship_country"):
            clause, new_params = build_in_clause("fo.shipCountry", filters["ship_country"], "ship_country")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("ship_state"):
            clause, new_params = build_in_clause("fo.shipState", filters["ship_state"], "ship_state")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("ship_county"):
            clause, new_params = build_in_clause("fo.shipCounty", filters["ship_county"], "ship_county")
            where_conditions.append(clause)
            params.update(new_params)
        
        # Product filters (require JOIN with fact_order_items)
        if filters.get("product_category"):
            clause, new_params = build_in_clause("foi.product_category", filters["product_category"], "product_category")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("product_type"):
            clause, new_params = build_in_clause("foi.product_type", filters["product_type"], "product_type")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("product_brand"):
            clause, new_params = build_in_clause("foi.product_brand", filters["product_brand"], "product_brand")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("product_vintage"):
            clause, new_params = build_in_clause("foi.product_vintage", filters["product_vintage"], "product_vintage")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("product_varietal"):
            clause, new_params = build_in_clause("foi.product_varietal", filters["product_varietal"], "product_varietal")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("product_vendor"):
            clause, new_params = build_in_clause("foi.product_vendor", filters["product_vendor"], "product_vendor")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("alcohol_level"):
            clause, new_params = build_in_clause("foi.alcohol_level", filters["alcohol_level"], "alcohol_level")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("products"):
            clause, new_params = build_in_clause("foi.product_sku", filters["products"], "products")
            where_conditions.append(clause)
            params.update(new_params)
        
        # Product unit price range
        if filters.get("unit_price_min") is not None and filters.get("unit_price_min") > 0:
            where_conditions.append("foi.unit_price >= :unit_price_min")
            params["unit_price_min"] = filters["unit_price_min"]
        
        if filters.get("unit_price_max") is not None and filters.get("unit_price_max") > 0:
            where_conditions.append("foi.unit_price <= :unit_price_max")
            params["unit_price_max"] = filters["unit_price_max"]
        
        # Product checkboxes
        if filters.get("product_sparkling_wine"):
            where_conditions.append("foi.is_sparkling_wine = 1")
        
        if filters.get("product_artificially_carbonated"):
            where_conditions.append("foi.is_artificially_carbonated = 1")
        
        # Order options
        if filters.get("exclude_non_value_orders"):
            where_conditions.append("fo.total > 0")
        
        if filters.get("refund_orders_only"):
            # Assuming refunds have negative total or specific status
            where_conditions.append("(fo.total < 0 OR fo.orderStatus LIKE '%refund%')")
        
        if filters.get("edited_orders_only"):
            # This would need to be tracked - placeholder for now
            # where_conditions.append("fo.isEdited = 1")
            pass
        
        # Additional filters
        if filters.get("coupon_codes"):
            clause, new_params = build_in_clause("fo.couponCode", filters["coupon_codes"], "coupon_codes")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("app_version"):
            clause, new_params = build_in_clause("fo.appVersion", filters["app_version"], "app_version")
            where_conditions.append(clause)
            params.update(new_params)
        
        if filters.get("device_name"):
            clause, new_params = build_in_clause("fo.deviceName", filters["device_name"], "device_name")
            where_conditions.append(clause)
            params.update(new_params)
        
        where_clause = " AND ".join(where_conditions) if where_conditions else "1=1"
        
        # Build GROUP BY clause
        group_by_fields = []
        group_by_mapping = {
            "Order Source": "fo.orderSource",
            "Original Order Source": "fo.originalOrderSource",
            "Order Status": "fo.orderStatus",
            "Sales Rep": "fo.employee",
            "Cashier": "fo.cashier",
            "Customer Class Type": "fo.customer_type",
            "Customer Class": "c.customerClass",  # Would need customer join
            "Location": "fo.saleLocation",
            "Bill Country": "fo.billCountry",
            "Bill State": "fo.billState",
            "Ship Country": "fo.shipCountry",
            "Ship State": "fo.shipState",
            "Ship County": "fo.shipCounty",
            "Product Category": "foi.product_category",
            "Product Type": "foi.product_type",
            "Product Brand": "foi.product_brand",
            "Product Vintage": "foi.product_vintage",
            "Product Varietal": "foi.product_varietal",
            "Product Vendor": "foi.product_vendor",
            "Delivery Method": "fo.deliveryMethod",
            "Date": "DATE(fo.order_date)",
            "Month": "strftime('%Y-%m', fo.order_date)",
            "Year": "strftime('%Y', fo.order_date)",
        }
        
        for i in range(1, 5):
            group_by_key = f"group_by_{i}"
            if filters.get(group_by_key) and filters[group_by_key] != "(None)":
                field = group_by_mapping.get(filters[group_by_key])
                if field and field not in group_by_fields:
                    group_by_fields.append(field)
        
        # Add GROUP BY fields to SELECT if using aggregation
        if group_by_fields and aggregate_fields:
            select_clause = ", ".join(group_by_fields) + ", " + select_clause
        
        group_by_clause = "GROUP BY " + ", ".join(group_by_fields) if group_by_fields else ""
        
        # Build ORDER BY clause
        order_by_clause = ""
        if group_by_fields:
            # Order by first group by field
            order_by_clause = f"ORDER BY {group_by_fields[0]}"
        elif filters.get("start_date"):
            order_by_clause = "ORDER BY fo.order_date DESC"
        
        # Construct final query
        query_parts = [
            f"SELECT {select_clause}",
            from_clause,
            join_clause,
            f"WHERE {where_clause}",
            group_by_clause,
            order_by_clause
        ]
        
        query = " ".join([p for p in query_parts if p])
        
        return query, params
    
    def _needs_product_join(self, filters: Dict[str, Any]) -> bool:
        """Check if product filters require joining fact_order_items."""
        product_filters = [
            "product_category", "product_type", "product_brand", "product_vintage",
            "product_varietal", "product_vendor", "alcohol_level", "products",
            "unit_price_min", "unit_price_max", "product_sparkling_wine",
            "product_artificially_carbonated"
        ]
        return any(filters.get(f) for f in product_filters)
    
    def _needs_customer_join(self, filters: Dict[str, Any]) -> bool:
        """Check if customer filters require joining customers table."""
        return filters.get("customer_class") is not None or \
               any(filters.get(f"group_by_{i}") == "Customer Class" for i in range(1, 5))
    
    def execute_query(self, query: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute a query and return results as list of dictionaries."""
        try:
            with self.engine.begin() as conn:
                result = conn.execute(text(query), params).mappings().all()
                return [dict(row) for row in result]
        except Exception as e:
            raise Exception(f"Query execution error: {str(e)}")

