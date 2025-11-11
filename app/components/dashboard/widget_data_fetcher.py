"""Optimized widget data fetcher with QueryEngine integration."""

from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, date, timedelta
from app.core.query_engine import get_query_engine, QueryRequest, QueryFilter
from app.core.metrics import get_metric_registry
from app.core.dimensions import get_dimension_registry


class WidgetDataFetcher:
    """Fetches widget data using the QueryEngine with caching and optimization."""
    
    def __init__(self):
        self.query_engine = get_query_engine()
        self.metric_registry = get_metric_registry()
        self.dimension_registry = get_dimension_registry()
        self._cache_ttl = 300  # 5 minutes default TTL
    
    def fetch_widget_data(
        self,
        widget_id: str,
        data_source: str,
        filters: Dict[str, Any],
        config: Dict[str, Any],
        use_cache: bool = True,
        ttl_seconds: Optional[int] = None
    ) -> Any:
        """
        Fetch data for a widget using QueryEngine or fallback to legacy methods.
        
        Args:
            widget_id: Widget identifier
            data_source: Data source identifier (e.g., "sales_total", "customers_total")
            filters: Filter dictionary with date ranges, etc.
            config: Widget configuration
            use_cache: Whether to use query cache
            ttl_seconds: Cache TTL in seconds (defaults to instance default)
        
        Returns:
            Data in format expected by widget renderer
        """
        ttl = ttl_seconds or self._cache_ttl
        
        # Try to use QueryEngine if data_source matches a registered metric
        if "_" in data_source:
            parts = data_source.split("_", 1)
            if len(parts) == 2:
                category = parts[0]
                metric_type = parts[1]
                
                # Try to build QueryRequest from widget config
                query_request = self._build_query_request(
                    widget_id, category, metric_type, filters, config
                )
                
                if query_request:
                    try:
                        result = self.query_engine.execute_query(
                            query_request,
                            use_cache=use_cache,
                            ttl_seconds=ttl
                        )
                        return self._format_query_result(result, metric_type, config)
                    except Exception as e:
                        # Fall back to legacy fetcher if QueryEngine fails
                        print(f"QueryEngine error for {widget_id}: {e}, falling back to legacy")
        
        # Fallback to None - caller should use legacy data_fetcher
        return None
    
    def _build_query_request(
        self,
        widget_id: str,
        category: str,
        metric_type: str,
        filters: Dict[str, Any],
        config: Dict[str, Any]
    ) -> Optional[QueryRequest]:
        """Build a QueryRequest from widget configuration."""
        try:
            # Determine entity based on category
            entity_map = {
                "sales": "orders",
                "customers": "customers",
                "products": "products",
            }
            
            entity_name = entity_map.get(category)
            if not entity_name:
                return None
            
            # Get metrics from registry or create from metric_type
            metrics = []
            if metric_type == "total":
                if category == "sales":
                    # Try to get total_sales metric
                    metric = self.metric_registry.get("total_sales")
                    if metric:
                        metrics.append("total_sales")
                    else:
                        # Fallback - we'll need to handle this in query building
                        metrics.append(f"{category}_{metric_type}")
            else:
                # For other metric types, try to find registered metric
                metric_name = f"{category}_{metric_type}"
                metric = self.metric_registry.get(metric_name)
                if metric:
                    metrics.append(metric_name)
                else:
                    # Use the metric_type as-is
                    metrics.append(metric_name)
            
            if not metrics:
                return None
            
            # Build filters
            query_filters = []
            
            # Date filters
            start_date = filters.get("start_date")
            end_date = filters.get("end_date")
            
            if start_date:
                if isinstance(start_date, date):
                    start_date_str = start_date.isoformat()
                else:
                    start_date_str = str(start_date)
                query_filters.append(QueryFilter(
                    field="order_date" if category == "sales" else "created_at",
                    operator=">=",
                    value=start_date_str,
                    entity=entity_name
                ))
            
            if end_date:
                if isinstance(end_date, date):
                    end_date_str = end_date.isoformat()
                else:
                    end_date_str = str(end_date)
                query_filters.append(QueryFilter(
                    field="order_date" if category == "sales" else "created_at",
                    operator="<=",
                    value=end_date_str,
                    entity=entity_name
                ))
            
            # Order source filter
            order_source = filters.get("order_source", [])
            if order_source and category == "sales":
                if isinstance(order_source, list) and len(order_source) == 1:
                    query_filters.append(QueryFilter(
                        field="orderSource",
                        operator="=",
                        value=order_source[0],
                        entity=entity_name
                    ))
                elif isinstance(order_source, list) and len(order_source) > 1:
                    query_filters.append(QueryFilter(
                        field="orderSource",
                        operator="IN",
                        value=order_source,
                        entity=entity_name
                    ))
            
            # Determine dimensions/group_by from metric_type
            dimensions = []
            group_by = []
            
            if metric_type == "by_day":
                dim = self.dimension_registry.get("time_day")
                if dim:
                    dimensions.append("time_day")
                    group_by.append("time_day")
            elif metric_type == "by_month":
                dim = self.dimension_registry.get("time_month")
                if dim:
                    dimensions.append("time_month")
                    group_by.append("time_month")
            elif metric_type == "by_channel":
                dim = self.dimension_registry.get("channel")
                if dim:
                    dimensions.append("channel")
                    group_by.append("channel")
            elif metric_type == "by_customer_type":
                dim = self.dimension_registry.get("customer_type")
                if dim:
                    dimensions.append("customer_type")
                    group_by.append("customer_type")
            elif metric_type == "by_associate":
                dim = self.dimension_registry.get("associate")
                if dim:
                    dimensions.append("associate")
                    group_by.append("associate")
            elif metric_type == "by_product":
                dim = self.dimension_registry.get("product")
                if dim:
                    dimensions.append("product")
                    group_by.append("product")
            
            # Build QueryRequest
            request = QueryRequest(
                metrics=metrics,
                dimensions=dimensions,
                filters=query_filters,
                group_by=group_by,
                entity=entity_name,
                limit=config.get("limit")
            )
            
            return request
            
        except Exception as e:
            print(f"Error building QueryRequest: {e}")
            return None
    
    def _format_query_result(
        self,
        result: List[Dict[str, Any]],
        metric_type: str,
        config: Dict[str, Any]
    ) -> Any:
        """Format QueryEngine result for widget consumption."""
        if not result:
            return [] if metric_type != "total" else {}
        
        # For total metrics, extract the value
        if metric_type == "total":
            if isinstance(result, list) and len(result) > 0:
                first_row = result[0]
                # Try common metric value keys
                for key in ["total_sales", "total_revenue", "value", "sum"]:
                    if key in first_row:
                        return {key: first_row[key]}
                # Return first numeric value found
                for key, value in first_row.items():
                    if isinstance(value, (int, float)):
                        return {key: value}
            return {}
        
        # For grouped metrics, return as list
        return result
    
    def invalidate_widget_cache(self, widget_id: str):
        """Invalidate cache for a specific widget."""
        # This would need to track widget-to-query mappings
        # For now, clear all cache
        self.query_engine.clear_cache()
    
    def set_cache_ttl(self, ttl_seconds: int):
        """Set default cache TTL for queries."""
        self._cache_ttl = ttl_seconds


# Global instance
_widget_data_fetcher_instance: Optional[WidgetDataFetcher] = None


def get_widget_data_fetcher() -> WidgetDataFetcher:
    """Get the global widget data fetcher instance."""
    global _widget_data_fetcher_instance
    if _widget_data_fetcher_instance is None:
        _widget_data_fetcher_instance = WidgetDataFetcher()
    return _widget_data_fetcher_instance
