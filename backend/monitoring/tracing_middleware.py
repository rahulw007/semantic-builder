"""
Middleware for distributed tracing and request correlation.
Automatically traces HTTP requests and adds correlation IDs.
"""

import uuid
import time
import logging
from django.utils.deprecation import MiddlewareMixin
from django.http import HttpRequest, HttpResponse
from .logging_config import DistributedTracing, log_with_context
from .metrics import metrics_collector

logger = logging.getLogger(__name__)


class TracingMiddleware(MiddlewareMixin):
    """Middleware to add distributed tracing to HTTP requests."""
    
    def process_request(self, request: HttpRequest):
        """Start tracing for incoming request."""
        # Extract or generate trace ID
        trace_id = request.META.get('HTTP_X_TRACE_ID')
        if not trace_id:
            trace_id = str(uuid.uuid4())
        
        # Start trace
        DistributedTracing.start_trace(trace_id)
        
        # Start request span
        span_name = f"{request.method} {request.path}"
        span_id = DistributedTracing.start_span(span_name)
        
        # Store request start time and span info
        request._trace_start_time = time.time()
        request._trace_id = trace_id
        request._span_id = span_id
        
        # Add request metadata to span
        DistributedTracing.add_span_tag('http.method', request.method)
        DistributedTracing.add_span_tag('http.url', request.get_full_path())
        DistributedTracing.add_span_tag('http.user_agent', 
                                       request.META.get('HTTP_USER_AGENT', ''))
        
        if hasattr(request, 'user') and request.user and hasattr(request.user, 'id'):
            DistributedTracing.add_span_tag('user.id', request.user.id)
        
        # Log request start
        log_with_context(
            logger, logging.INFO,
            f"Request started: {request.method} {request.path}",
            trace_id=trace_id,
            span_id=span_id,
            method=request.method,
            path=request.path,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            remote_addr=self._get_client_ip(request)
        )
        
        return None
    
    def process_response(self, request: HttpRequest, response: HttpResponse):
        """Complete tracing for request."""
        if hasattr(request, '_trace_start_time'):
            duration = time.time() - request._trace_start_time
            
            # Add response metadata to span
            DistributedTracing.add_span_tag('http.status_code', response.status_code)
            DistributedTracing.add_span_tag('http.response_size', 
                                           len(response.content) if hasattr(response, 'content') else 0)
            
            # Determine if request was successful
            status = 'success' if response.status_code < 400 else 'error'
            DistributedTracing.add_span_tag('status', status)
            
            # Log request completion
            log_with_context(
                logger, logging.INFO,
                f"Request completed: {request.method} {request.path}",
                trace_id=getattr(request, '_trace_id', ''),
                span_id=getattr(request, '_span_id', ''),
                method=request.method,
                path=request.path,
                status_code=response.status_code,
                duration=duration,
                response_size=len(response.content) if hasattr(response, 'content') else 0
            )
            
            # Record metrics
            endpoint = self._get_endpoint_pattern(request)
            metrics_collector.record_api_request(
                method=request.method,
                endpoint=endpoint,
                status_code=response.status_code,
                duration=duration
            )
            
            # End span
            DistributedTracing.end_span(
                getattr(request, '_span_id', ''),
                f"{request.method} {request.path}"
            )
        
        # Add trace ID to response headers
        if hasattr(request, '_trace_id'):
            response['X-Trace-ID'] = request._trace_id
        
        return response
    
    def process_exception(self, request: HttpRequest, exception: Exception):
        """Handle exceptions in traced requests."""
        if hasattr(request, '_trace_start_time'):
            duration = time.time() - request._trace_start_time
            
            # Add exception metadata to span
            DistributedTracing.add_span_tag('status', 'error')
            DistributedTracing.add_span_tag('error.type', type(exception).__name__)
            DistributedTracing.add_span_tag('error.message', str(exception))
            
            # Log exception
            log_with_context(
                logger, logging.ERROR,
                f"Request failed: {request.method} {request.path}",
                trace_id=getattr(request, '_trace_id', ''),
                span_id=getattr(request, '_span_id', ''),
                method=request.method,
                path=request.path,
                duration=duration,
                error_type=type(exception).__name__,
                error_message=str(exception)
            )
            
            # Record error metrics
            endpoint = self._get_endpoint_pattern(request)
            metrics_collector.record_api_request(
                method=request.method,
                endpoint=endpoint,
                status_code=500,
                duration=duration
            )
            
            metrics_collector.record_error('api', type(exception).__name__)
            
            # End span
            DistributedTracing.end_span(
                getattr(request, '_span_id', ''),
                f"{request.method} {request.path}"
            )
        
        return None
    
    def _get_client_ip(self, request: HttpRequest) -> str:
        """Get the client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip or 'unknown'
    
    def _get_endpoint_pattern(self, request: HttpRequest) -> str:
        """Extract endpoint pattern from request."""
        try:
            if hasattr(request, 'resolver_match') and request.resolver_match:
                return request.resolver_match.route or request.path
            return request.path
        except Exception:
            return 'unknown'


class RequestCorrelationMiddleware(MiddlewareMixin):
    """Middleware to add correlation IDs to requests."""
    
    def process_request(self, request: HttpRequest):
        """Add correlation ID to request."""
        correlation_id = request.META.get('HTTP_X_CORRELATION_ID')
        if not correlation_id:
            correlation_id = str(uuid.uuid4())
        
        request.correlation_id = correlation_id
        return None
    
    def process_response(self, request: HttpRequest, response: HttpResponse):
        """Add correlation ID to response headers."""
        if hasattr(request, 'correlation_id'):
            response['X-Correlation-ID'] = request.correlation_id
        return response


class ErrorLoggingMiddleware(MiddlewareMixin):
    """Middleware for comprehensive error logging."""
    
    def process_exception(self, request: HttpRequest, exception: Exception):
        """Log detailed exception information."""
        from .logging_config import log_error_with_context
        
        # Gather request context
        context = {
            'method': request.method,
            'path': request.path,
            'query_params': dict(request.GET),
            'user_agent': request.META.get('HTTP_USER_AGENT', ''),
            'remote_addr': self._get_client_ip(request),
            'correlation_id': getattr(request, 'correlation_id', ''),
            'trace_id': getattr(request, '_trace_id', ''),
        }
        
        # Add user information if available
        if hasattr(request, 'user') and request.user and hasattr(request.user, 'id'):
            context['user_id'] = request.user.id
            context['username'] = getattr(request.user, 'username', '')
        
        # Add POST data for non-sensitive endpoints
        if request.method == 'POST' and not self._is_sensitive_endpoint(request.path):
            try:
                context['post_data'] = dict(request.POST)
            except Exception:
                context['post_data'] = 'Unable to parse POST data'
        
        # Log the error with full context
        log_error_with_context(
            logger,
            f"Unhandled exception in {request.method} {request.path}",
            exception=exception,
            **context
        )
        
        return None
    
    def _get_client_ip(self, request: HttpRequest) -> str:
        """Get the client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip or 'unknown'
    
    def _is_sensitive_endpoint(self, path: str) -> bool:
        """Check if endpoint handles sensitive data."""
        sensitive_patterns = [
            '/auth/', '/login/', '/password/', '/api/v1/auth/'
        ]
        return any(pattern in path.lower() for pattern in sensitive_patterns)