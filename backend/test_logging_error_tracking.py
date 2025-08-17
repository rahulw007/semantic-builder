"""
Tests for logging and error tracking system.
"""

import pytest
import time
import json
import logging
from unittest.mock import patch, MagicMock
from django.test import TestCase, RequestFactory
from django.http import HttpResponse
from monitoring.logging_config import (
    StructuredFormatter, TraceContextFilter, ErrorAggregator,
    DistributedTracing, log_with_context, log_error_with_context
)
from monitoring.error_tracking import (
    ErrorPattern, ErrorEvent, ErrorPatternDetector, AutomatedAlerting
)
from monitoring.tracing_middleware import (
    TracingMiddleware, RequestCorrelationMiddleware, ErrorLoggingMiddleware
)


class StructuredLoggingTest(TestCase):
    """Test structured logging functionality."""
    
    def setUp(self):
        self.formatter = StructuredFormatter()
        self.filter = TraceContextFilter()
        self.aggregator = ErrorAggregator()
    
    def test_structured_formatter(self):
        """Test JSON log formatting."""
        # Create a log record
        logger = logging.getLogger('test')
        record = logger.makeRecord(
            name='test.module',
            level=logging.INFO,
            fn='test.py',
            lno=10,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        # Format the record
        formatted = self.formatter.format(record)
        
        # Parse JSON and verify structure
        log_data = json.loads(formatted)
        self.assertIn('timestamp', log_data)
        self.assertEqual(log_data['level'], 'INFO')
        self.assertEqual(log_data['message'], 'Test message')
        self.assertIn('service', log_data)
    
    def test_structured_formatter_with_exception(self):
        """Test JSON formatting with exception information."""
        logger = logging.getLogger('test')
        
        try:
            raise ValueError("Test exception")
        except ValueError:
            import sys
            record = logger.makeRecord(
                name='test.module',
                level=logging.ERROR,
                fn='test.py',
                lno=10,
                msg='Error occurred',
                args=(),
                exc_info=sys.exc_info()
            )
        
        formatted = self.formatter.format(record)
        log_data = json.loads(formatted)
        
        self.assertIn('exception', log_data)
        self.assertEqual(log_data['exception']['type'], 'ValueError')
        self.assertEqual(log_data['exception']['message'], 'Test exception')
        self.assertIn('traceback', log_data['exception'])
    
    def test_trace_context_filter(self):
        """Test trace context addition to log records."""
        import threading
        
        # Set trace context on current thread
        threading.current_thread().trace_id = 'test-trace-123'
        threading.current_thread().span_id = 'test-span-456'
        
        # Create log record
        logger = logging.getLogger('test')
        record = logger.makeRecord(
            name='test.module',
            level=logging.INFO,
            fn='test.py',
            lno=10,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        # Apply filter
        self.filter.filter(record)
        
        # Verify trace context was added
        self.assertEqual(record.trace_id, 'test-trace-123')
        self.assertEqual(record.span_id, 'test-span-456')
    
    def test_error_aggregator(self):
        """Test error aggregation functionality."""
        # Record multiple errors
        self.aggregator.record_error('ValueError', 'Test error 1')
        self.aggregator.record_error('ValueError', 'Test error 2')
        self.aggregator.record_error('TypeError', 'Different error')
        
        # Get summary
        summary = self.aggregator.get_error_summary()
        
        self.assertEqual(summary['total_errors'], 3)
        self.assertEqual(summary['error_types'], 2)
        self.assertIn(('ValueError', 2), summary['top_errors'])
        self.assertIn('ValueError', summary['error_samples'])
    
    def test_log_with_context(self):
        """Test contextual logging function."""
        logger = logging.getLogger('test')
        
        with patch.object(logger, 'log') as mock_log:
            log_with_context(
                logger, logging.INFO, 'Test message',
                user_id='123', action='test'
            )
            
            # Verify log was called with extra context
            mock_log.assert_called_once()
            args, kwargs = mock_log.call_args
            self.assertEqual(args[0], logging.INFO)
            self.assertEqual(args[1], 'Test message')
            self.assertIn('extra', kwargs)
            self.assertEqual(kwargs['extra']['extra_user_id'], '123')
            self.assertEqual(kwargs['extra']['extra_action'], 'test')


class DistributedTracingTest(TestCase):
    """Test distributed tracing functionality."""
    
    def test_trace_lifecycle(self):
        """Test complete trace lifecycle."""
        # Start trace
        trace_id = DistributedTracing.start_trace()
        self.assertIsNotNone(trace_id)
        self.assertEqual(DistributedTracing.get_trace_id(), trace_id)
        
        # Start span
        span_id = DistributedTracing.start_span('test_span')
        self.assertIsNotNone(span_id)
        self.assertEqual(DistributedTracing.get_span_id(), span_id)
        
        # Add span tags
        DistributedTracing.add_span_tag('test_key', 'test_value')
        
        # End span
        DistributedTracing.end_span(span_id, 'test_span')
        self.assertIsNone(DistributedTracing.get_span_id())
    
    def test_trace_with_custom_id(self):
        """Test trace with custom trace ID."""
        custom_trace_id = 'custom-trace-123'
        trace_id = DistributedTracing.start_trace(custom_trace_id)
        
        self.assertEqual(trace_id, custom_trace_id)
        self.assertEqual(DistributedTracing.get_trace_id(), custom_trace_id)


class ErrorPatternDetectionTest(TestCase):
    """Test error pattern detection."""
    
    def setUp(self):
        self.detector = ErrorPatternDetector(window_size=60, min_occurrences=3)
    
    def test_error_pattern_detection(self):
        """Test detection of error patterns."""
        current_time = time.time()
        
        # Add multiple similar errors
        for i in range(5):
            event = ErrorEvent(
                timestamp=current_time + i,
                error_type='ValueError',
                message=f'Invalid value: {i}',
                traceback=None,
                endpoint='/api/test/',
                user_id=f'user_{i}',
                trace_id=f'trace_{i}'
            )
            self.detector.add_error_event(event)
        
        # Check for detected patterns
        patterns = self.detector.get_active_patterns()
        self.assertEqual(len(patterns), 1)
        
        pattern = patterns[0]
        self.assertEqual(pattern.error_type, 'ValueError')
        self.assertEqual(pattern.count, 5)
        self.assertIn('/api/test/', pattern.affected_endpoints)
    
    def test_pattern_cleanup(self):
        """Test cleanup of old error events."""
        old_time = time.time() - 120  # 2 minutes ago
        current_time = time.time()
        
        # Add old event
        old_event = ErrorEvent(
            timestamp=old_time,
            error_type='OldError',
            message='Old error',
            traceback=None,
            endpoint='/old/',
            user_id='old_user',
            trace_id='old_trace'
        )
        self.detector.add_error_event(old_event)
        
        # Add recent events
        for i in range(3):
            event = ErrorEvent(
                timestamp=current_time + i,
                error_type='NewError',
                message=f'New error {i}',
                traceback=None,
                endpoint='/new/',
                user_id=f'new_user_{i}',
                trace_id=f'new_trace_{i}'
            )
            self.detector.add_error_event(event)
        
        # Old events should be cleaned up
        patterns = self.detector.get_active_patterns()
        pattern_types = [p.error_type for p in patterns]
        self.assertNotIn('OldError', pattern_types)
        self.assertIn('NewError', pattern_types)


class AutomatedAlertingTest(TestCase):
    """Test automated alerting system."""
    
    def setUp(self):
        self.alerting = AutomatedAlerting()
        self.alerts_received = []
        
        def test_handler(alert_data):
            self.alerts_received.append(alert_data)
        
        self.alerting.add_alert_handler(test_handler)
    
    def test_error_pattern_alerting(self):
        """Test alerting for error patterns."""
        # Create a critical error pattern
        pattern = ErrorPattern(
            error_type='CriticalError',
            message_pattern='critical error occurred',
            count=15,
            first_seen=time.time() - 60,
            last_seen=time.time(),
            severity='critical'
        )
        
        # Check patterns and trigger alerts
        self.alerting.check_error_patterns([pattern])
        
        # Verify alert was sent
        self.assertEqual(len(self.alerts_received), 1)
        alert = self.alerts_received[0]
        self.assertEqual(alert['type'], 'error_pattern')
        self.assertEqual(alert['severity'], 'critical')
        self.assertEqual(alert['error_type'], 'CriticalError')
    
    def test_metric_threshold_alerting(self):
        """Test alerting for metric thresholds."""
        # Simulate high error rate
        metrics = {
            'error_rate': 0.15,  # 15% error rate (above critical threshold)
            'response_time_p95': 3.0,  # Normal response time
        }
        
        self.alerting.check_system_metrics(metrics)
        
        # Verify alert was sent
        self.assertEqual(len(self.alerts_received), 1)
        alert = self.alerts_received[0]
        self.assertEqual(alert['type'], 'metric_threshold')
        self.assertEqual(alert['severity'], 'critical')
        self.assertEqual(alert['metric_name'], 'error_rate')
    
    def test_alert_cooldown(self):
        """Test alert cooldown functionality."""
        pattern = ErrorPattern(
            error_type='TestError',
            message_pattern='test error',
            count=20,
            first_seen=time.time() - 60,
            last_seen=time.time(),
            severity='critical'
        )
        
        # First alert should be sent
        self.alerting.check_error_patterns([pattern])
        self.assertEqual(len(self.alerts_received), 1)
        
        # Second immediate check should not send alert (cooldown)
        self.alerting.check_error_patterns([pattern])
        self.assertEqual(len(self.alerts_received), 1)


class TracingMiddlewareTest(TestCase):
    """Test tracing middleware functionality."""
    
    def setUp(self):
        self.factory = RequestFactory()
        self.tracing_middleware = TracingMiddleware(lambda r: HttpResponse())
        self.correlation_middleware = RequestCorrelationMiddleware(lambda r: HttpResponse())
        self.error_middleware = ErrorLoggingMiddleware(lambda r: HttpResponse())
        
        # Mock user for requests
        from django.contrib.auth.models import AnonymousUser
        self.mock_user = AnonymousUser()
    
    def test_tracing_middleware_request_processing(self):
        """Test tracing middleware request processing."""
        request = self.factory.get('/test/')
        request.user = self.mock_user
        
        # Process request
        self.tracing_middleware.process_request(request)
        
        # Verify trace context was added
        self.assertIsNotNone(getattr(request, '_trace_id', None))
        self.assertIsNotNone(getattr(request, '_span_id', None))
        self.assertIsNotNone(getattr(request, '_trace_start_time', None))
    
    def test_tracing_middleware_response_processing(self):
        """Test tracing middleware response processing."""
        request = self.factory.get('/test/')
        request.user = self.mock_user
        response = HttpResponse('OK')
        
        # Setup request context
        self.tracing_middleware.process_request(request)
        
        # Process response
        processed_response = self.tracing_middleware.process_response(request, response)
        
        # Verify trace ID was added to response headers
        self.assertIn('X-Trace-ID', processed_response)
        self.assertEqual(processed_response['X-Trace-ID'], request._trace_id)
    
    def test_correlation_middleware(self):
        """Test request correlation middleware."""
        request = self.factory.get('/test/')
        response = HttpResponse('OK')
        
        # Process request and response
        self.correlation_middleware.process_request(request)
        processed_response = self.correlation_middleware.process_response(request, response)
        
        # Verify correlation ID was added
        self.assertIsNotNone(getattr(request, 'correlation_id', None))
        self.assertIn('X-Correlation-ID', processed_response)
    
    def test_error_logging_middleware(self):
        """Test error logging middleware."""
        request = self.factory.post('/test/', {'data': 'test'})
        request.user = self.mock_user
        exception = ValueError("Test exception")
        
        with patch('monitoring.logging_config.log_error_with_context') as mock_log:
            self.error_middleware.process_exception(request, exception)
            
            # Verify error was logged with context
            mock_log.assert_called_once()
            args, kwargs = mock_log.call_args
            self.assertIn('method', kwargs)
            self.assertIn('path', kwargs)
            self.assertEqual(kwargs['method'], 'POST')


if __name__ == '__main__':
    pytest.main([__file__])