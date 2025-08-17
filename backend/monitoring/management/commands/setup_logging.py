"""
Django management command to set up structured logging and error tracking.
"""

from django.core.management.base import BaseCommand
from django.conf import settings
import logging
import json

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Set up structured logging, distributed tracing, and error tracking'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--enable-tracing',
            action='store_true',
            help='Enable distributed tracing'
        )
        parser.add_argument(
            '--enable-error-tracking',
            action='store_true',
            help='Enable advanced error tracking and pattern detection'
        )
        parser.add_argument(
            '--slack-webhook',
            type=str,
            help='Slack webhook URL for alerts'
        )
        parser.add_argument(
            '--webhook-url',
            type=str,
            help='Generic webhook URL for alerts'
        )
        parser.add_argument(
            '--test-logging',
            action='store_true',
            help='Test logging configuration with sample messages'
        )
    
    def handle(self, *args, **options):
        self.stdout.write("Setting up logging and error tracking...")
        
        # Setup structured logging
        self._setup_structured_logging()
        
        # Setup distributed tracing if requested
        if options['enable_tracing']:
            self._setup_distributed_tracing()
        
        # Setup error tracking if requested
        if options['enable_error_tracking']:
            self._setup_error_tracking(options)
        
        # Test logging if requested
        if options['test_logging']:
            self._test_logging_configuration()
        
        self.stdout.write(
            self.style.SUCCESS('Logging and error tracking setup completed!')
        )
    
    def _setup_structured_logging(self):
        """Setup structured JSON logging."""
        try:
            from monitoring.logging_config import setup_logging
            
            # Initialize structured logging
            setup_logging()
            
            self.stdout.write("✓ Structured logging configured")
            
            # Test structured logging
            test_logger = logging.getLogger('monitoring.setup')
            test_logger.info("Structured logging test message", extra={
                'extra_component': 'setup',
                'extra_test': True
            })
            
            self.stdout.write("✓ Structured logging test completed")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Failed to setup structured logging: {e}')
            )
            raise
    
    def _setup_distributed_tracing(self):
        """Setup distributed tracing system."""
        try:
            from monitoring.logging_config import DistributedTracing
            
            # Test tracing functionality
            trace_id = DistributedTracing.start_trace()
            span_id = DistributedTracing.start_span('setup_test')
            
            DistributedTracing.add_span_tag('component', 'setup')
            DistributedTracing.add_span_tag('test', True)
            
            DistributedTracing.end_span(span_id, 'setup_test')
            
            self.stdout.write("✓ Distributed tracing configured")
            self.stdout.write(f"  Test trace ID: {trace_id}")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Failed to setup distributed tracing: {e}')
            )
            raise
    
    def _setup_error_tracking(self, options):
        """Setup error tracking and alerting."""
        try:
            from monitoring.error_tracking import (
                error_pattern_detector, 
                automated_alerting,
                slack_alert_handler,
                webhook_alert_handler
            )
            
            # Configure alert handlers
            if options['slack_webhook']:
                handler = slack_alert_handler(options['slack_webhook'])
                automated_alerting.add_alert_handler(handler)
                self.stdout.write(f"✓ Slack alerts configured: {options['slack_webhook']}")
            
            if options['webhook_url']:
                handler = webhook_alert_handler(options['webhook_url'])
                automated_alerting.add_alert_handler(handler)
                self.stdout.write(f"✓ Webhook alerts configured: {options['webhook_url']}")
            
            # Test error tracking
            from monitoring.error_tracking import ErrorEvent
            import time
            
            test_event = ErrorEvent(
                timestamp=time.time(),
                error_type='TestError',
                message='This is a test error for setup verification',
                traceback=None,
                endpoint='/test/',
                user_id='test_user',
                trace_id='test_trace_123'
            )
            
            error_pattern_detector.add_error_event(test_event)
            
            self.stdout.write("✓ Error tracking configured")
            self.stdout.write("✓ Error pattern detection test completed")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Failed to setup error tracking: {e}')
            )
            raise
    
    def _test_logging_configuration(self):
        """Test the logging configuration with various log levels and scenarios."""
        try:
            from monitoring.logging_config import (
                log_with_context, 
                log_error_with_context,
                trace_function,
                DistributedTracing
            )
            
            self.stdout.write("Testing logging configuration...")
            
            # Test different log levels
            test_logger = logging.getLogger('monitoring.test')
            
            # Test basic logging
            test_logger.debug("Debug message for testing")
            test_logger.info("Info message for testing")
            test_logger.warning("Warning message for testing")
            test_logger.error("Error message for testing")
            
            # Test structured logging with context
            log_with_context(
                test_logger, logging.INFO,
                "Structured log message with context",
                user_id='test_user_123',
                action='test_action',
                component='logging_setup'
            )
            
            # Test error logging with context
            try:
                raise ValueError("Test exception for logging verification")
            except ValueError as e:
                log_error_with_context(
                    test_logger,
                    "Test error with full context",
                    exception=e,
                    test_data='sample_value',
                    error_source='setup_test'
                )
            
            # Test tracing decorator
            @trace_function('test_function')
            def test_traced_function():
                test_logger.info("Inside traced function")
                return "success"
            
            # Start a trace context
            trace_id = DistributedTracing.start_trace()
            result = test_traced_function()
            
            self.stdout.write("✓ All logging tests completed successfully")
            self.stdout.write(f"  Trace ID: {trace_id}")
            self.stdout.write(f"  Function result: {result}")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Logging test failed: {e}')
            )
            raise
    
    def _verify_middleware_configuration(self):
        """Verify that required middleware is configured."""
        middleware_classes = getattr(settings, 'MIDDLEWARE', [])
        
        required_middleware = [
            'monitoring.tracing_middleware.TracingMiddleware',
            'monitoring.tracing_middleware.RequestCorrelationMiddleware',
            'monitoring.tracing_middleware.ErrorLoggingMiddleware'
        ]
        
        missing_middleware = []
        for middleware in required_middleware:
            if middleware not in middleware_classes:
                missing_middleware.append(middleware)
        
        if missing_middleware:
            self.stdout.write(
                self.style.WARNING(
                    f'Missing middleware: {", ".join(missing_middleware)}'
                )
            )
            self.stdout.write(
                "Add the following to your MIDDLEWARE setting:"
            )
            for middleware in missing_middleware:
                self.stdout.write(f"  '{middleware}',")
        else:
            self.stdout.write("✓ All required middleware is configured")