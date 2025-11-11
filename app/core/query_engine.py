"""Enhanced query engine with lazy evaluation, pushdown optimization, and caching."""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import hashlib
import json
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
import os

from .entities import get_catalog, Entity
from .metrics import get_metric_registry, MetricDefinition, AggregationType
from .dimensions import get_dimension_registry, DimensionDefinition


@dataclass
class QueryFilter:
    """Filter condition for queries."""
    field: str
    operator: str  # "=", "!=", ">", "<", ">=", "<=", "IN", "NOT IN", "LIKE", "BETWEEN"
    value: Any
    entity: Optional[str] = None


@dataclass
class QueryRequest:
    """Query request definition."""
    metrics: List[str]  # Metric names
    dimensions: List[str] = field(default_factory=list)  # Dimension names
    filters: List[QueryFilter] = field(default_factory=list)
    group_by: List[str] = field(default_factory=list)
    order_by: List[str] = field(default_factory=list)
    limit: Optional[int] = None
    entity: Optional[str] = None  # Primary entity
    
    def to_cache_key(self) -> str:
        """Generate cache key for this query."""
        key_data = {
            "metrics": sorted(self.metrics),
            "dimensions": sorted(self.dimensions),
            "filters": [
                {
                    "field": f.field,
                    "operator": f.operator,
                    "value": str(f.value),
                }
                for f in sorted(self.filters, key=lambda x: x.field)
            ],
            "group_by": sorted(self.group_by),
            "order_by": sorted(self.order_by),
            "limit": self.limit,
            "entity": self.entity,
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "metrics": self.metrics,
            "dimensions": self.dimensions,
            "filters": [
                {
                    "field": f.field,
                    "operator": f.operator,
                    "value": f.value,
                    "entity": f.entity,
                }
                for f in self.filters
            ],
            "group_by": self.group_by,
            "order_by": self.order_by,
            "limit": self.limit,
            "entity": self.entity,
        }


class QueryEngine:
    """Enhanced query engine with lazy evaluation and optimization."""
    
    def __init__(self):
        self.catalog = get_catalog()
        self.metric_registry = get_metric_registry()
        self.dimension_registry = get_dimension_registry()
        self.db_url = os.getenv("DATABASE_URL", "sqlite:///orderport.db")
        self.engine = create_engine(self.db_url, future=True)
        self._ensure_cache_tables()
    
    def _ensure_cache_tables(self):
        """Ensure query cache tables exist."""
        with self.engine.begin() as conn:
            # Query cache table
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS query_cache (
                    cache_key TEXT PRIMARY KEY,
                    query_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    ttl_seconds INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
            """))
            
            # Create indexes
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_query_cache_expires 
                ON query_cache(expires_at)
            """))
    
    def build_query(self, request: QueryRequest) -> tuple[str, Dict[str, Any]]:
        """Build SQL query from request (lazy evaluation - returns query object)."""
        # Determine primary entity
        entity_name = request.entity
        if not entity_name:
            # Infer from first metric
            if request.metrics:
                first_metric = self.metric_registry.get(request.metrics[0])
                if first_metric:
                    entity_name = first_metric.entity
        
        if not entity_name:
            raise ValueError("Cannot determine entity for query")
        
        entity = self.catalog.get(entity_name)
        if not entity:
            raise ValueError(f"Entity '{entity_name}' not found")
        
        # Build SELECT clause
        select_parts = []
        metric_definitions = []
        
        for metric_name in request.metrics:
            metric = self.metric_registry.get(metric_name)
            if not metric:
                raise ValueError(f"Metric '{metric_name}' not found")
            
            metric_definitions.append(metric)
            
            if metric.is_derived and metric.formula:
                # Derived metric - use formula
                select_parts.append(f"({metric.formula}) AS {metric_name}")
            else:
                # Direct metric - use aggregation
                field_name = metric.field or metric.name
                table_alias = self._get_table_alias(entity_name)
                
                if metric.aggregation == AggregationType.COUNT_DISTINCT:
                    select_parts.append(f"COUNT(DISTINCT {table_alias}.{field_name}) AS {metric_name}")
                elif metric.aggregation == AggregationType.COUNT:
                    select_parts.append(f"COUNT({table_alias}.{field_name}) AS {metric_name}")
                elif metric.aggregation == AggregationType.SUM:
                    select_parts.append(f"SUM({table_alias}.{field_name}) AS {metric_name}")
                elif metric.aggregation == AggregationType.AVG:
                    select_parts.append(f"AVG({table_alias}.{field_name}) AS {metric_name}")
                elif metric.aggregation == AggregationType.MIN:
                    select_parts.append(f"MIN({table_alias}.{field_name}) AS {metric_name}")
                elif metric.aggregation == AggregationType.MAX:
                    select_parts.append(f"MAX({table_alias}.{field_name}) AS {metric_name}")
                else:
                    select_parts.append(f"{metric.aggregation.value.upper()}({table_alias}.{field_name}) AS {metric_name}")
        
        # Add dimensions to SELECT
        group_by_fields = []
        for dim_name in request.dimensions:
            dimension = self.dimension_registry.get(dim_name)
            if not dimension:
                raise ValueError(f"Dimension '{dim_name}' not found")
            
            table_alias = self._get_table_alias(dimension.entity)
            select_parts.append(f"{table_alias}.{dimension.field} AS {dim_name}")
            group_by_fields.append(f"{table_alias}.{dimension.field}")
        
        select_clause = ", ".join(select_parts)
        
        # Build FROM clause
        from_clause = f"FROM {entity.table_name} AS {self._get_table_alias(entity_name)}"
        
        # Build JOINs for dimensions from different entities
        joins = []
        join_params = {}
        for dim_name in request.dimensions:
            dimension = self.dimension_registry.get(dim_name)
            if dimension.entity != entity_name:
                # Need to join
                join_entity = self.catalog.get(dimension.entity)
                if join_entity:
                    # Find relationship
                    relationship = self._find_relationship(entity_name, dimension.entity)
                    if relationship:
                        join_alias = self._get_table_alias(dimension.entity)
                        join_type = "LEFT JOIN"
                        join_clause = f"{join_type} {join_entity.table_name} AS {join_alias} ON {self._get_table_alias(entity_name)}.{relationship.foreign_key_field} = {join_alias}.{join_entity.get_primary_key_field().name}"
                        if join_clause not in joins:
                            joins.append(join_clause)
        
        join_clause = " ".join(joins) if joins else ""
        
        # Build WHERE clause (pushdown filters)
        where_conditions = []
        where_params = {}
        param_counter = 0
        
        for filter_obj in request.filters:
            table_alias = self._get_table_alias(filter_obj.entity or entity_name)
            param_name = f"param_{param_counter}"
            param_counter += 1
            
            if filter_obj.operator == "=":
                where_conditions.append(f"{table_alias}.{filter_obj.field} = :{param_name}")
                where_params[param_name] = filter_obj.value
            elif filter_obj.operator == "!=":
                where_conditions.append(f"{table_alias}.{filter_obj.field} != :{param_name}")
                where_params[param_name] = filter_obj.value
            elif filter_obj.operator == "IN":
                placeholders = ",".join([f":{param_name}_{i}" for i in range(len(filter_obj.value))])
                where_conditions.append(f"{table_alias}.{filter_obj.field} IN ({placeholders})")
                for i, val in enumerate(filter_obj.value):
                    where_params[f"{param_name}_{i}"] = val
            elif filter_obj.operator == "BETWEEN":
                where_conditions.append(f"{table_alias}.{filter_obj.field} BETWEEN :{param_name}_start AND :{param_name}_end")
                where_params[f"{param_name}_start"] = filter_obj.value[0]
                where_params[f"{param_name}_end"] = filter_obj.value[1]
            else:
                where_conditions.append(f"{table_alias}.{filter_obj.field} {filter_obj.operator} :{param_name}")
                where_params[param_name] = filter_obj.value
        
        where_clause = " AND ".join(where_conditions) if where_conditions else "1=1"
        
        # Build GROUP BY clause
        group_by_clause = f"GROUP BY {', '.join(group_by_fields)}" if group_by_fields else ""
        
        # Build ORDER BY clause
        order_by_clause = ""
        if request.order_by:
            order_fields = []
            for order_field in request.order_by:
                if order_field.startswith("-"):
                    order_fields.append(f"{order_field[1:]} DESC")
                else:
                    order_fields.append(f"{order_field} ASC")
            order_by_clause = f"ORDER BY {', '.join(order_fields)}"
        
        # Build LIMIT clause
        limit_clause = f"LIMIT {request.limit}" if request.limit else ""
        
        # Construct final query
        query_parts = [
            f"SELECT {select_clause}",
            from_clause,
            join_clause,
            f"WHERE {where_clause}",
            group_by_clause,
            order_by_clause,
            limit_clause,
        ]
        
        query = " ".join([p for p in query_parts if p])
        
        return query, where_params
    
    def _get_table_alias(self, entity_name: str) -> str:
        """Get table alias for entity."""
        return entity_name[0]  # Use first letter as alias
    
    def _find_relationship(self, source_entity: str, target_entity: str):
        """Find relationship between entities."""
        source = self.catalog.get(source_entity)
        if not source:
            return None
        
        for rel in source.relationships:
            if rel.target_entity == target_entity:
                return rel
        return None
    
    def execute_query(self, request: QueryRequest, use_cache: bool = True, ttl_seconds: int = 300) -> List[Dict[str, Any]]:
        """Execute query with optional caching."""
        cache_key = request.to_cache_key()
        
        # Check cache
        if use_cache:
            cached_result = self._get_from_cache(cache_key)
            if cached_result is not None:
                return cached_result
        
        # Build and execute query
        query, params = self.build_query(request)
        
        with self.engine.begin() as conn:
            result = conn.execute(text(query), params).mappings().all()
            data = [dict(row) for row in result]
        
        # Cache result
        if use_cache:
            self._save_to_cache(cache_key, request, data, ttl_seconds)
        
        return data
    
    def _get_from_cache(self, cache_key: str) -> Optional[List[Dict[str, Any]]]:
        """Get result from cache."""
        with self.engine.begin() as conn:
            result = conn.execute(text("""
                SELECT result_json, expires_at FROM query_cache
                WHERE cache_key = :key AND expires_at > datetime('now')
            """), {"key": cache_key})
            
            row = result.fetchone()
            if row:
                return json.loads(row[0])
        
        return None
    
    def _save_to_cache(self, cache_key: str, request: QueryRequest, result: List[Dict[str, Any]], ttl_seconds: int):
        """Save result to cache."""
        now = datetime.utcnow()
        expires_at = now + timedelta(seconds=ttl_seconds)
        
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT OR REPLACE INTO query_cache
                (cache_key, query_json, result_json, ttl_seconds, created_at, expires_at)
                VALUES (:key, :query_json, :result_json, :ttl, :created_at, :expires_at)
            """), {
                "key": cache_key,
                "query_json": json.dumps(request.to_dict() if hasattr(request, 'to_dict') else {}),
                "result_json": json.dumps(result),
                "ttl": ttl_seconds,
                "created_at": now.isoformat(),
                "expires_at": expires_at.isoformat(),
            })
    
    def clear_cache(self, older_than: Optional[datetime] = None):
        """Clear query cache."""
        try:
            if not self.engine:
                return
            
            with self.engine.begin() as conn:
                if older_than:
                    conn.execute(text("""
                        DELETE FROM query_cache WHERE expires_at < :time
                    """), {"time": older_than.isoformat()})
                else:
                    conn.execute(text("DELETE FROM query_cache"))
        except Exception as e:
            # Log error but don't raise - cache clearing is not critical
            print(f"Error clearing query cache: {e}")
    
    def invalidate_cache_for_entity(self, entity_name: str):
        """Invalidate cache entries related to an entity."""
        # This would require tracking which queries use which entities
        # For now, clear all cache
        self.clear_cache()


# Global instance
_query_engine_instance: Optional[QueryEngine] = None


def get_query_engine() -> QueryEngine:
    """Get the global query engine instance."""
    global _query_engine_instance
    if _query_engine_instance is None:
        _query_engine_instance = QueryEngine()
    return _query_engine_instance

