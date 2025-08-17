"""
Query executor that uses the engine adapter framework.
Provides high-level query execution with caching, monitoring, and error handling.
"""

import logging
import hashlib
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from django.core.cache import cache
from django.conf import settings

from ..query_models import LogicalPlan, SQLQuery, QueryResult as SharedQueryResult
from .base import EngineAdapter, QueryResult
from .factory import factory
from .exceptions import EngineAdapterError, QueryExecutionError
from ..models import QueryExecution, QueryCache, QueryPerformanceMetric


logger = logging.getLogger(__name__)


class QueryExecutor:
    """High-level query executor using the engine adapter framework.
    
    Provides query execution with caching, performance monitoring,
    error handling, and result standardization across different engines.
    """
    
    def __init__(self):
        self.cache_ttl = getattr(settings, 'QUERY_CACHE_TTL', 3600)  # 1 hour default
        self.enable_caching = getattr(settings, 'ENABLE_QUERY_CACHING', True)
        self.max_result_size = getattr(settings, 'MAX_QUERY_RESULT_SIZE', 10000)
    
    def execute_logical_plan(self, 
                           logical_plan: LogicalPlan,
                           engine_name: str,
                           user_id: Optional[str] = None,
                           use_cache: bool = True) -> SharedQueryResult:
        """Execute a logical plan on the specified engine.
        
        Args:
            logical_plan: The logical query plan to execute
            engine_name: Name of the database engine to use
            user_id: Optional user ID for tracking
            use_cache: Whether to use query result caching
            
        Returns:
            SharedQueryResult: Standardized query results
            
        Raises:
            QueryExecutionError: If execution fails
        """
        execution_start = datetime.now()
        query_execution = None
        
        try:
            # Create query execution record
            query_execution = QueryExecution.objects.create(
                user_id=user_id,
                query_type='structured',
                original_query=json.dumps(logical_plan.__dict__, default=str),
                engine_used=engine_name,
                logical_plan=logical_plan.__dict__,
                status='running'
            )
            
            # Check cache if enabled
            if use_cache and self.enable_caching:
                cached_result = self._get_cached_result(logical_plan, user_id)
                if cached_result:
                    query_execution.cached_result = True
                    query_execution.status = 'success'
                    query_execution.completed_at = datetime.now()
                    query_execution.save()
                    
                    return cached_result
            
            # Get engine adapter
            adapter = factory.create_adapter(engine_name)
            
            # Compile logical plan to SQL
            compilation_start = datetime.now()
            sql_query = adapter.compile_sql(logical_plan)
            compilation_time = (datetime.now() - compilation_start).total_seconds() * 1000
            
            # Update query execution with generated SQL
            query_execution.generated_sql = sql_query.sql
            query_execution.save()
            
            # Execute query
            execution_start_time = datetime.now()
            result = adapter.execute_query(sql_query)
            execution_time = (datetime.now() - execution_start_time).total_seconds() * 1000
            
            # Convert to shared result format
            shared_result = self._convert_to_shared_result(result, logical_plan)
            
            # Update query execution record
            query_execution.status = 'success'
            query_execution.execution_time_ms = int(execution_time)
            query_execution.rows_returned = result.row_count
            query_execution.bytes_processed = result.bytes_processed
            query_execution.completed_at = datetime.now()
            query_execution.result_metadata = shared_result.metadata.__dict__
            query_execution.save()
            
            # Create performance metrics
            QueryPerformanceMetric.objects.create(
                query_execution=query_execution,
                parsing_time_ms=0,  # Not applicable for logical plans
                planning_time_ms=compilation_time,
                execution_time_ms=execution_time,
                result_serialization_time_ms=0,  # Minimal for in-memory results
                rows_scanned=result.row_count,  # Approximation
                join_count=len(logical_plan.joins),
                filter_count=len(logical_plan.filters),
                aggregation_count=len(logical_plan.aggregations)
            )
            
            # Cache result if enabled and result is not too large
            if (use_cache and self.enable_caching and 
                result.row_count <= self.max_result_size):
                self._cache_result(logical_plan, shared_result, user_id)
            
            return shared_result
            
        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            
            # Update query execution record with error
            if query_execution:
                query_execution.status = 'error'
                query_execution.error_message = str(e)
                query_execution.completed_at = datetime.now()
                query_execution.save()
            
            raise QueryExecutionError(
                f"Query execution failed: {str(e)}",
                engine=engine_name,
                original_error=e
            )
    
    def execute_sql(self,
                   sql: str,
                   engine_name: str,
                   parameters: Optional[Dict[str, Any]] = None,
                   user_id: Optional[str] = None) -> SharedQueryResult:
        """Execute raw SQL on the specified engine.
        
        Args:
            sql: SQL query to execute
            engine_name: Name of the database engine to use
            parameters: Optional query parameters
            user_id: Optional user ID for tracking
            
        Returns:
            SharedQueryResult: Standardized query results
        """
        execution_start = datetime.now()
        query_execution = None
        
        try:
            # Create query execution record
            query_execution = QueryExecution.objects.create(
                user_id=user_id,
                query_type='sql',
                original_query=sql,
                generated_sql=sql,
                engine_used=engine_name,
                status='running'
            )
            
            # Get engine adapter
            adapter = factory.create_adapter(engine_name)
            
            # Create SQL query object
            sql_query = SQLQuery(
                sql=sql,
                parameters=parameters or {},
                engine=engine_name
            )
            
            # Execute query
            result = adapter.execute_query(sql_query)
            
            # Convert to shared result format
            shared_result = self._convert_to_shared_result(result)
            
            # Update query execution record
            execution_time = (datetime.now() - execution_start).total_seconds() * 1000
            query_execution.status = 'success'
            query_execution.execution_time_ms = int(execution_time)
            query_execution.rows_returned = result.row_count
            query_execution.bytes_processed = result.bytes_processed
            query_execution.completed_at = datetime.now()
            query_execution.result_metadata = shared_result.metadata.__dict__
            query_execution.save()
            
            return shared_result
            
        except Exception as e:
            logger.error(f"SQL execution failed: {e}")
            
            # Update query execution record with error
            if query_execution:
                query_execution.status = 'error'
                query_execution.error_message = str(e)
                query_execution.completed_at = datetime.now()
                query_execution.save()
            
            raise QueryExecutionError(
                f"SQL execution failed: {str(e)}",
                engine=engine_name,
                sql=sql,
                original_error=e
            )
    
    def _get_cached_result(self, 
                          logical_plan: LogicalPlan, 
                          user_id: Optional[str]) -> Optional[SharedQueryResult]:
        """Get cached result for a logical plan.
        
        Args:
            logical_plan: The logical query plan
            user_id: Optional user ID for permission-based caching
            
        Returns:
            Cached result or None if not found
        """
        try:
            cache_key = self._generate_cache_key(logical_plan, user_id)
            
            # Check Django cache first (fast)
            cached_data = cache.get(cache_key)
            if cached_data:
                return SharedQueryResult(**cached_data)
            
            # Check database cache (persistent)
            try:
                query_cache = QueryCache.objects.get(
                    cache_key=cache_key,
                    expires_at__gt=datetime.now()
                )
                query_cache.increment_hit_count()
                
                # Convert back to SharedQueryResult
                result_data = query_cache.result_data
                return SharedQueryResult(**result_data)
                
            except QueryCache.DoesNotExist:
                return None
                
        except Exception as e:
            logger.warning(f"Cache lookup failed: {e}")
            return None
    
    def _cache_result(self, 
                     logical_plan: LogicalPlan,
                     result: SharedQueryResult,
                     user_id: Optional[str]):
        """Cache query result.
        
        Args:
            logical_plan: The logical query plan
            result: Query result to cache
            user_id: Optional user ID for permission-based caching
        """
        try:
            cache_key = self._generate_cache_key(logical_plan, user_id)
            result_data = result.__dict__
            
            # Cache in Django cache (fast access)
            cache.set(cache_key, result_data, self.cache_ttl)
            
            # Cache in database (persistent)
            expires_at = datetime.now() + timedelta(seconds=self.cache_ttl)
            
            QueryCache.objects.update_or_create(
                cache_key=cache_key,
                defaults={
                    'logical_plan_hash': self._hash_logical_plan(logical_plan),
                    'user_permissions_hash': self._hash_user_permissions(user_id),
                    'result_data': result_data,
                    'result_metadata': result.metadata.__dict__,
                    'expires_at': expires_at,
                    'size_bytes': len(json.dumps(result_data))
                }
            )
            
        except Exception as e:
            logger.warning(f"Failed to cache result: {e}")
    
    def _generate_cache_key(self, 
                           logical_plan: LogicalPlan, 
                           user_id: Optional[str]) -> str:
        """Generate cache key for a logical plan.
        
        Args:
            logical_plan: The logical query plan
            user_id: Optional user ID
            
        Returns:
            Cache key string
        """
        plan_hash = self._hash_logical_plan(logical_plan)
        user_hash = self._hash_user_permissions(user_id)
        return f"query_cache:{plan_hash}:{user_hash}"
    
    def _hash_logical_plan(self, logical_plan: LogicalPlan) -> str:
        """Generate hash for a logical plan."""
        plan_str = json.dumps(logical_plan.__dict__, sort_keys=True, default=str)
        return hashlib.sha256(plan_str.encode()).hexdigest()[:16]
    
    def _hash_user_permissions(self, user_id: Optional[str]) -> str:
        """Generate hash for user permissions."""
        # Simplified - in production, this should include actual user permissions
        user_str = user_id or "anonymous"
        return hashlib.sha256(user_str.encode()).hexdigest()[:16]
    
    def _convert_to_shared_result(self, 
                                 result: QueryResult,
                                 logical_plan: Optional[LogicalPlan] = None) -> SharedQueryResult:
        """Convert engine-specific result to shared result format.
        
        Args:
            result: Engine-specific query result
            logical_plan: Optional logical plan for additional metadata
            
        Returns:
            SharedQueryResult: Standardized result format
        """
        from ..query_models import (
            ResultMetadata, ExecutionStats, CacheInfo, ColumnMetadata
        )
        
        # Convert column metadata
        columns = []
        for col in result.columns:
            columns.append(ColumnMetadata(
                name=col.get('name', ''),
                data_type=col.get('type', 'unknown'),
                nullable=col.get('nullable', True)
            ))
        
        # Create metadata
        metadata = ResultMetadata(
            columns=columns,
            row_count=result.row_count,
            execution_time=result.execution_time_ms / 1000.0,
            engine=result.engine
        )
        
        # Create execution stats
        execution_stats = ExecutionStats(
            query_time=result.execution_time_ms / 1000.0,
            planning_time=(result.compilation_time_ms or 0) / 1000.0,
            execution_time=result.execution_time_ms / 1000.0,
            rows_processed=result.row_count,
            bytes_processed=result.bytes_processed or 0
        )
        
        # Create cache info
        cache_info = CacheInfo(
            cached=False,  # This will be updated if result comes from cache
            cache_key=None,
            cache_hit=False,
            ttl=self.cache_ttl
        )
        
        return SharedQueryResult(
            data=result.data,
            metadata=metadata,
            execution_stats=execution_stats,
            cache_info=cache_info
        )
    
    def get_execution_history(self, 
                            user_id: Optional[str] = None,
                            engine_name: Optional[str] = None,
                            limit: int = 100) -> List[Dict[str, Any]]:
        """Get query execution history.
        
        Args:
            user_id: Optional user ID filter
            engine_name: Optional engine name filter
            limit: Maximum number of results
            
        Returns:
            List of execution history records
        """
        queryset = QueryExecution.objects.all()
        
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        if engine_name:
            queryset = queryset.filter(engine_used=engine_name)
        
        queryset = queryset.order_by('-created_at')[:limit]
        
        return [
            {
                'id': str(execution.id),
                'query_type': execution.query_type,
                'engine': execution.engine_used,
                'status': execution.status,
                'execution_time_ms': execution.execution_time_ms,
                'rows_returned': execution.rows_returned,
                'created_at': execution.created_at.isoformat(),
                'error_message': execution.error_message
            }
            for execution in queryset
        ]


# Global executor instance
executor = QueryExecutor()