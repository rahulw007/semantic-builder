"""
Monitoring and health check views for the AI Semantic Data Platform.
Provides endpoints for metrics collection and system health monitoring.
"""

from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from django.db import connections
from django.conf import settings
import json
import time
import logging
from .metrics import metrics_collector, initialize_system_info

logger = logging.getLogger(__name__)


@require_http_methods(["GET"])
def metrics_view(request):
    """Prometheus metrics endpoint."""
    try:
        metrics_data = metrics_collector.get_metrics()
        return HttpResponse(
            metrics_data,
            content_type='text/plain; version=0.0.4; charset=utf-8'
        )
    except Exception as e:
        logger.error(f"Failed to generate metrics: {e}")
        return HttpResponse(
            "# Failed to generate metrics\n",
            content_type='text/plain',
            status=500
        )


@require_http_methods(["GET"])
def health_view(request):
    """Basic health check endpoint."""
    return JsonResponse({
        'status': 'healthy',
        'timestamp': time.time(),
        'service': 'ai-semantic-data-platform'
    })


@require_http_methods(["GET"])
def readiness_view(request):
    """Readiness probe for Kubernetes deployments."""
    checks = {
        'database': _check_database_connectivity(),
        'cache': _check_cache_connectivity(),
        'ai_service': _check_ai_service_connectivity()
    }
    
    all_healthy = all(checks.values())
    status_code = 200 if all_healthy else 503
    
    return JsonResponse({
        'ready': all_healthy,
        'checks': checks,
        'timestamp': time.time()
    }, status=status_code)


@require_http_methods(["GET"])
def liveness_view(request):
    """Liveness probe for Kubernetes deployments."""
    # Simple liveness check - if we can respond, we're alive
    return JsonResponse({
        'alive': True,
        'timestamp': time.time()
    })


class SystemStatusView(View):
    """Detailed system status and performance information."""
    
    def get(self, request):
        """Get comprehensive system status."""
        try:
            status = {
                'system': self._get_system_info(),
                'database': self._get_database_status(),
                'cache': self._get_cache_status(),
                'performance': self._get_performance_metrics(),
                'timestamp': time.time()
            }
            
            return JsonResponse(status)
        
        except Exception as e:
            logger.error(f"Failed to get system status: {e}")
            return JsonResponse({
                'error': 'Failed to retrieve system status',
                'timestamp': time.time()
            }, status=500)
    
    def _get_system_info(self):
        """Get basic system information."""
        import platform
        import django
        
        return {
            'platform': platform.platform(),
            'python_version': platform.python_version(),
            'django_version': django.get_version(),
            'environment': getattr(settings, 'ENVIRONMENT', 'development')
        }
    
    def _get_database_status(self):
        """Get database connection status."""
        db_status = {}
        
        for alias in connections:
            try:
                connection = connections[alias]
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    cursor.fetchone()
                
                db_status[alias] = {
                    'status': 'connected',
                    'engine': connection.vendor,
                    'queries_count': len(getattr(connection, 'queries', []))
                }
            
            except Exception as e:
                db_status[alias] = {
                    'status': 'error',
                    'error': str(e)
                }
        
        return db_status
    
    def _get_cache_status(self):
        """Get cache system status."""
        try:
            from django.core.cache import cache
            
            # Test cache connectivity
            test_key = 'health_check_test'
            test_value = 'test_value'
            
            cache.set(test_key, test_value, 60)
            retrieved_value = cache.get(test_key)
            cache.delete(test_key)
            
            return {
                'status': 'connected' if retrieved_value == test_value else 'error',
                'backend': cache.__class__.__name__
            }
        
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def _get_performance_metrics(self):
        """Get current performance metrics summary."""
        try:
            import psutil
            
            # CPU and memory info
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            
            return {
                'cpu_percent': cpu_percent,
                'memory_percent': memory.percent,
                'memory_available': memory.available,
                'memory_total': memory.total
            }
        
        except ImportError:
            return {
                'message': 'psutil not available for performance metrics'
            }
        except Exception as e:
            return {
                'error': str(e)
            }


def _check_database_connectivity():
    """Check if database connections are working."""
    try:
        for alias in connections:
            connection = connections[alias]
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        return True
    except Exception:
        return False


def _check_cache_connectivity():
    """Check if cache system is working."""
    try:
        from django.core.cache import cache
        
        test_key = 'readiness_check'
        cache.set(test_key, 'test', 30)
        result = cache.get(test_key)
        cache.delete(test_key)
        
        return result == 'test'
    except Exception:
        return False


def _check_ai_service_connectivity():
    """Check if AI service is accessible."""
    try:
        # Import here to avoid circular imports
        from ai_service.services import AIService
        
        ai_service = AIService()
        # Simple connectivity test - this should be implemented in AIService
        return hasattr(ai_service, 'client') and ai_service.client is not None
    except Exception:
        return False


# Initialize system info on module load
try:
    initialize_system_info()
except Exception as e:
    logger.warning(f"Failed to initialize system info: {e}")