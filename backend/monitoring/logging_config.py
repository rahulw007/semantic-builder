"""
Advanced logging configuration for structured logging and error tracking.
Provides JSON logging, distributed tracing, and error aggregation.
"""

import logging
import json
import time
import uuid
import threading
from typing import Dict, Any, Optional
from datetime import datetime
from django.conf import settings
from django.http import HttpRequest
import traceback


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hostname = self._get_hostname()
        self.service_name = getattr(settings, 'SERVICE_NAME', 'semantic-platform')
    
    def format(self, record):
        """Format log record as structured JSON."""
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'service': self.service_name,
            'hostname': self.hostname,
        }
        
        # Add exception information if present
        if record.exc_info and record.exc_info != (None, None, None):
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': self.formatException(record.exc_info)
            }
        
        # Add extra fields from the log record
        extra_fields = {}
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 
                          'pathname', 'filename', 'module', 'lineno', 
                          'funcName', 'created', 'msecs', 'relativeCreated',
                          'thread', 'threadName', 'processName', 'process',
                          'getMessage', 'exc_info', 'exc_text', 'stack_info']:
                extra_fields[key] = value
        
        if extra_fields:
            log_entry['extra'] = extra_fields
        
        # Add trace information if available
        trace_id = getattr(threading.current_thread(), 'trace_id', None)
        if trace_id:
            log_entry['trace_id'] = trace_id
        
        span_id = getattr(threading.current_thread(), 'span_id', None)
        if span_id:
            log_entry['span_id'] = span_id
        
        return json.dumps(log_entry, default=str)
    
    def _get_hostname(self):
        """Get the hostname for logging."""
        try:
            import socket
            return socket.gethostname()
        except Exception:
            return 'unknown'


class TraceContextFilter(logging.Filter):
    """Filter to add trace context to log records."""
    
    def filter(self, record):
        """Add trace context to the log record."""
        # Get trace context from thread local storage
        trace_id = getattr(threading.current_thread(), 'trace_id', None)
        span_id = getattr(threading.current_thread(), 'span_id', None)
        
        if trace_id:
            record.trace_id = trace_id
        if span_id:
            record.span_id = span_id
        
        return True


class ErrorAggregator:
    """Aggregates and tracks error patterns for alerting."""
    
    def __init__(self):
        self.error_counts = {}
        self.error_samples = {}
        self.lock = threading.Lock()
    
    def record_error(self, error_type: str, message: str, 
                    traceback_str: str = None, extra: Dict[str, Any] = None):
        """Record an error occurrence."""
        with self.lock:
            # Increment error count
            if error_type not in self.error_counts:
                self.error_counts[error_type] = 0
            self.error_counts[error_type] += 1
            
            # Store error sample
            if error_type not in self.error_samples:
                self.error_samples[error_type] = {
                    'message': message,
                    'traceback': traceback_str,
                    'first_seen': time.time(),
                    'last_seen': time.time(),
                    'count': 1,
                    'extra': extra or {}
                }
            else:
                self.error_samples[error_type]['last_seen'] = time.time()
                self.error_samples[error_type]['count'] = self.error_counts[error_type]
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of error patterns."""
        with self.lock:
            return {
                'total_errors': sum(self.error_counts.values()),
                'error_types': len(self.error_counts),
                'top_errors': sorted(
                    self.error_counts.items(), 
                    key=lambda x: x[1], 
                    reverse=True
                )[:10],
                'error_samples': dict(self.error_samples)
            }
    
    def reset_counters(self):
        """Reset error counters (useful for periodic reporting)."""
        with self.lock:
            self.error_counts.clear()
            self.error_samples.clear()


class ErrorTrackingHandler(logging.Handler):
    """Custom logging handler for error tracking and alerting."""
    
    def __init__(self, aggregator: ErrorAggregator):
        super().__init__()
        self.aggregator = aggregator
    
    def emit(self, record):
        """Process log record for error tracking."""
        if record.levelno >= logging.ERROR:
            error_type = getattr(record, 'exc_info', [None])[0]
            if error_type:
                error_type = error_type.__name__
            else:
                error_type = f"{record.name}.{record.levelname}"
            
            message = record.getMessage()
            traceback_str = None
            
            if record.exc_info:
                traceback_str = self.format(record)
            
            extra = {}
            for key, value in record.__dict__.items():
                if key.startswith('extra_'):
                    extra[key[6:]] = value  # Remove 'extra_' prefix
            
            self.aggregator.record_error(error_type, message, traceback_str, extra)


# Global error aggregator instance
error_aggregator = ErrorAggregator()


class DistributedTracing:
    """Simple distributed tracing implementation."""
    
    @staticmethod
    def start_trace(trace_id: str = None) -> str:
        """Start a new trace."""
        if not trace_id:
            trace_id = str(uuid.uuid4())
        
        threading.current_thread().trace_id = trace_id
        return trace_id
    
    @staticmethod
    def start_span(span_name: str, parent_span_id: str = None) -> str:
        """Start a new span within the current trace."""
        span_id = str(uuid.uuid4())
        threading.current_thread().span_id = span_id
        
        # Log span start
        logger = logging.getLogger('tracing')
        logger.info(f"Span started: {span_name}", extra={
            'span_name': span_name,
            'parent_span_id': parent_span_id,
            'event_type': 'span_start'
        })
        
        return span_id
    
    @staticmethod
    def end_span(span_id: str, span_name: str = None):
        """End the current span."""
        logger = logging.getLogger('tracing')
        logger.info(f"Span ended: {span_name or 'unknown'}", extra={
            'span_name': span_name,
            'event_type': 'span_end'
        })
        
        # Clear span from thread
        if hasattr(threading.current_thread(), 'span_id'):
            delattr(threading.current_thread(), 'span_id')
    
    @staticmethod
    def add_span_tag(key: str, value: Any):
        """Add a tag to the current span."""
        logger = logging.getLogger('tracing')
        logger.debug(f"Span tag: {key}={value}", extra={
            'tag_key': key,
            'tag_value': value,
            'event_type': 'span_tag'
        })
    
    @staticmethod
    def get_trace_id() -> Optional[str]:
        """Get the current trace ID."""
        return getattr(threading.current_thread(), 'trace_id', None)
    
    @staticmethod
    def get_span_id() -> Optional[str]:
        """Get the current span ID."""
        return getattr(threading.current_thread(), 'span_id', None)


def setup_logging():
    """Setup structured logging configuration."""
    
    # Create structured formatter
    structured_formatter = StructuredFormatter()
    
    # Create trace context filter
    trace_filter = TraceContextFilter()
    
    # Create error tracking handler
    error_handler = ErrorTrackingHandler(error_aggregator)
    error_handler.setLevel(logging.ERROR)
    
    # Configure root logger
    root_logger = logging.getLogger()
    
    # Add structured logging to existing handlers
    for handler in root_logger.handlers:
        if isinstance(handler, logging.StreamHandler):
            handler.setFormatter(structured_formatter)
            handler.addFilter(trace_filter)
    
    # Add error tracking handler
    root_logger.addHandler(error_handler)
    
    # Configure specific loggers
    loggers_config = {
        'django.request': logging.INFO,
        'django.db.backends': logging.WARNING,
        'query_engine': logging.INFO,
        'ai_service': logging.INFO,
        'monitoring': logging.INFO,
        'tracing': logging.INFO,
    }
    
    for logger_name, level in loggers_config.items():
        logger = logging.getLogger(logger_name)
        logger.setLevel(level)
        logger.addFilter(trace_filter)


def log_with_context(logger: logging.Logger, level: int, message: str, 
                    **kwargs):
    """Log a message with additional context."""
    extra = {}
    for key, value in kwargs.items():
        extra[f'extra_{key}'] = value
    
    logger.log(level, message, extra=extra)


def log_error_with_context(logger: logging.Logger, message: str, 
                          exception: Exception = None, **kwargs):
    """Log an error with full context and exception information."""
    extra = {}
    for key, value in kwargs.items():
        extra[f'extra_{key}'] = value
    
    if exception:
        logger.error(message, exc_info=True, extra=extra)
    else:
        logger.error(message, extra=extra)


def trace_function(func_name: str = None):
    """Decorator to automatically trace function execution."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            name = func_name or f"{func.__module__}.{func.__name__}"
            span_id = DistributedTracing.start_span(name)
            
            try:
                result = func(*args, **kwargs)
                DistributedTracing.add_span_tag('status', 'success')
                return result
            except Exception as e:
                DistributedTracing.add_span_tag('status', 'error')
                DistributedTracing.add_span_tag('error_type', type(e).__name__)
                raise
            finally:
                DistributedTracing.end_span(span_id, name)
        
        return wrapper
    return decorator