"""
Django middleware for automatic metrics collection.
Tracks API requests, response times, and system performance.
"""

import time
import logging
from django.utils.deprecation import MiddlewareMixin
from django.http import HttpResponse
from .metrics import metrics_collector

logger = logging.getLogger(__name__)


class MetricsMiddleware(MiddlewareMixin):
    """Middleware to collect API request metrics."""
    
    def process_request(self, request):
        """Start timing the request."""
        request._metrics_start_time = time.time()
        return None
    
    def process_response(self, request, response):
        """Record request metrics."""
        if hasattr(request, '_metrics_start_time'):
            duration = time.time() - request._metrics_start_time
            
            # Extract endpoint pattern from resolver match
            endpoint = self._get_endpoint_pattern(request)
            
            metrics_collector.record_api_request(
                method=request.method,
                endpoint=endpoint,
                status_code=response.status_code,
                duration=duration
            )
        
        return response
    
    def process_exception(self, request, exception):
        """Record exception metrics."""
        if hasattr(request, '_metrics_start_time'):
            duration = time.time() - request._metrics_start_time
            endpoint = self._get_endpoint_pattern(request)
            
            metrics_collector.record_api_request(
                method=request.method,
                endpoint=endpoint,
                status_code=500,
                duration=duration
            )
            
            metrics_collector.record_error('api', type(exception).__name__)
        
        return None
    
    def _get_endpoint_pattern(self, request):
        """Extract endpoint pattern from request."""
        try:
            if hasattr(request, 'resolver_match') and request.resolver_match:
                return request.resolver_match.route or request.path
            return request.path
        except Exception:
            return 'unknown'


class HealthCheckMiddleware(MiddlewareMixin):
    """Middleware to handle health check requests efficiently."""
    
    def process_request(self, request):
        """Handle health check requests without full processing."""
        if request.path in ['/health/', '/metrics/', '/ready/']:
            # Skip authentication and other middleware for health checks
            request._skip_middleware = True
        return None


class SystemMetricsMiddleware(MiddlewareMixin):
    """Middleware to collect system-level metrics periodically."""
    
    def __init__(self, get_response):
        super().__init__(get_response)
        self._request_count = 0
        self._metrics_interval = 100  # Update system metrics every 100 requests
    
    def process_request(self, request):
        """Periodically collect system metrics."""
        self._request_count += 1
        
        if self._request_count % self._metrics_interval == 0:
            self._collect_system_metrics()
        
        return None
    
    def _collect_system_metrics(self):
        """Collect system-level performance metrics."""
        try:
            import psutil
            import gc
            from django.db import connections
            
            # Memory usage
            process = psutil.Process()
            memory_info = process.memory_info()
            metrics_collector.update_memory_usage('rss', memory_info.rss)
            metrics_collector.update_memory_usage('vms', memory_info.vms)
            
            # Database connections
            for alias, connection in connections.all():
                if hasattr(connection, 'queries_logged'):
                    metrics_collector.update_active_connections(
                        alias, len(connection.queries_logged)
                    )
            
            # Garbage collection stats
            gc_stats = gc.get_stats()
            if gc_stats:
                metrics_collector.update_memory_usage(
                    'gc_objects', sum(stat['collections'] for stat in gc_stats)
                )
        
        except ImportError:
            # psutil not available, skip system metrics
            pass
        except Exception as e:
            logger.warning(f"Failed to collect system metrics: {e}")