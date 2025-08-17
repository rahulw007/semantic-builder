"""
Prometheus metrics collection for the AI Semantic Data Platform.
Provides comprehensive performance monitoring and system health metrics.
"""

from prometheus_client import Counter, Histogram, Gauge, Info, CollectorRegistry, generate_latest
from prometheus_client.multiprocess import MultiProcessCollector
from django.conf import settings
import time
import functools
import logging
from typing import Dict, Any, Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Create a custom registry for our metrics
REGISTRY = CollectorRegistry()

# Query Performance Metrics
QUERY_COUNTER = Counter(
    'semantic_platform_queries_total',
    'Total number of queries executed',
    ['engine', 'query_type', 'status'],
    registry=REGISTRY
)

QUERY_DURATION = Histogram(
    'semantic_platform_query_duration_seconds',
    'Time spent executing queries',
    ['engine', 'query_type'],
    buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0],
    registry=REGISTRY
)

QUERY_RESULT_SIZE = Histogram(
    'semantic_platform_query_result_rows',
    'Number of rows returned by queries',
    ['engine', 'query_type'],
    buckets=[1, 10, 100, 1000, 10000, 100000, 1000000],
    registry=REGISTRY
)

# Cache Performance Metrics
CACHE_OPERATIONS = Counter(
    'semantic_platform_cache_operations_total',
    'Total cache operations',
    ['operation', 'status'],
    registry=REGISTRY
)

CACHE_HIT_RATIO = Gauge(
    'semantic_platform_cache_hit_ratio',
    'Cache hit ratio percentage',
    registry=REGISTRY
)

# AI Service Metrics
AI_REQUESTS = Counter(
    'semantic_platform_ai_requests_total',
    'Total AI service requests',
    ['service_type', 'status'],
    registry=REGISTRY
)

AI_RESPONSE_TIME = Histogram(
    'semantic_platform_ai_response_seconds',
    'AI service response time',
    ['service_type'],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 30.0],
    registry=REGISTRY
)

# System Health Metrics
ACTIVE_CONNECTIONS = Gauge(
    'semantic_platform_active_connections',
    'Number of active database connections',
    ['engine'],
    registry=REGISTRY
)

MEMORY_USAGE = Gauge(
    'semantic_platform_memory_usage_bytes',
    'Memory usage in bytes',
    ['component'],
    registry=REGISTRY
)

ERROR_COUNTER = Counter(
    'semantic_platform_errors_total',
    'Total number of errors',
    ['component', 'error_type'],
    registry=REGISTRY
)

# API Metrics
API_REQUESTS = Counter(
    'semantic_platform_api_requests_total',
    'Total API requests',
    ['method', 'endpoint', 'status_code'],
    registry=REGISTRY
)

API_RESPONSE_TIME = Histogram(
    'semantic_platform_api_response_seconds',
    'API response time',
    ['method', 'endpoint'],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    registry=REGISTRY
)

# System Information
SYSTEM_INFO = Info(
    'semantic_platform_system_info',
    'System information',
    registry=REGISTRY
)


class MetricsCollector:
    """Central metrics collection and management."""
    
    def __init__(self):
        self.registry = REGISTRY
        self._cache_stats = {'hits': 0, 'misses': 0}
    
    def record_query_execution(self, engine: str, query_type: str, 
                             duration: float, result_rows: int, 
                             status: str = 'success'):
        """Record query execution metrics."""
        QUERY_COUNTER.labels(
            engine=engine, 
            query_type=query_type, 
            status=status
        ).inc()
        
        QUERY_DURATION.labels(
            engine=engine, 
            query_type=query_type
        ).observe(duration)
        
        QUERY_RESULT_SIZE.labels(
            engine=engine, 
            query_type=query_type
        ).observe(result_rows)
    
    def record_cache_operation(self, operation: str, status: str = 'success'):
        """Record cache operation metrics."""
        CACHE_OPERATIONS.labels(
            operation=operation, 
            status=status
        ).inc()
        
        if operation == 'get':
            if status == 'hit':
                self._cache_stats['hits'] += 1
            else:
                self._cache_stats['misses'] += 1
            
            # Update cache hit ratio
            total = self._cache_stats['hits'] + self._cache_stats['misses']
            if total > 0:
                ratio = (self._cache_stats['hits'] / total) * 100
                CACHE_HIT_RATIO.set(ratio)
    
    def record_ai_request(self, service_type: str, duration: float, 
                         status: str = 'success'):
        """Record AI service request metrics."""
        AI_REQUESTS.labels(
            service_type=service_type, 
            status=status
        ).inc()
        
        AI_RESPONSE_TIME.labels(
            service_type=service_type
        ).observe(duration)
    
    def record_error(self, component: str, error_type: str):
        """Record error occurrence."""
        ERROR_COUNTER.labels(
            component=component, 
            error_type=error_type
        ).inc()
    
    def update_active_connections(self, engine: str, count: int):
        """Update active connection count."""
        ACTIVE_CONNECTIONS.labels(engine=engine).set(count)
    
    def update_memory_usage(self, component: str, bytes_used: int):
        """Update memory usage metrics."""
        MEMORY_USAGE.labels(component=component).set(bytes_used)
    
    def record_api_request(self, method: str, endpoint: str, 
                          status_code: int, duration: float):
        """Record API request metrics."""
        API_REQUESTS.labels(
            method=method, 
            endpoint=endpoint, 
            status_code=str(status_code)
        ).inc()
        
        API_RESPONSE_TIME.labels(
            method=method, 
            endpoint=endpoint
        ).observe(duration)
    
    def get_metrics(self) -> str:
        """Get all metrics in Prometheus format."""
        return generate_latest(self.registry)


# Global metrics collector instance
metrics_collector = MetricsCollector()


def track_query_performance(engine: str, query_type: str):
    """Decorator to track query performance."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'success'
            result_rows = 0
            
            try:
                result = func(*args, **kwargs)
                if hasattr(result, '__len__'):
                    result_rows = len(result)
                elif hasattr(result, 'count'):
                    result_rows = result.count()
                return result
            except Exception as e:
                status = 'error'
                metrics_collector.record_error('query_engine', type(e).__name__)
                raise
            finally:
                duration = time.time() - start_time
                metrics_collector.record_query_execution(
                    engine, query_type, duration, result_rows, status
                )
        
        return wrapper
    return decorator


def track_ai_performance(service_type: str):
    """Decorator to track AI service performance."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            status = 'success'
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                status = 'error'
                metrics_collector.record_error('ai_service', type(e).__name__)
                raise
            finally:
                duration = time.time() - start_time
                metrics_collector.record_ai_request(service_type, duration, status)
        
        return wrapper
    return decorator


@contextmanager
def track_cache_operation(operation: str):
    """Context manager to track cache operations."""
    try:
        yield
        metrics_collector.record_cache_operation(operation, 'success')
    except Exception as e:
        metrics_collector.record_cache_operation(operation, 'error')
        metrics_collector.record_error('cache', type(e).__name__)
        raise


def initialize_system_info():
    """Initialize system information metrics."""
    import platform
    import django
    
    SYSTEM_INFO.info({
        'platform': platform.platform(),
        'python_version': platform.python_version(),
        'django_version': django.get_version(),
        'environment': getattr(settings, 'ENVIRONMENT', 'development')
    })