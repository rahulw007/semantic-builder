"""
Django management command to set up monitoring and alerting.
"""

from django.core.management.base import BaseCommand
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Set up monitoring, metrics collection, and alerting'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--enable-alerts',
            action='store_true',
            help='Enable alerting system with default rules'
        )
        parser.add_argument(
            '--webhook-url',
            type=str,
            help='Webhook URL for alert notifications'
        )
        parser.add_argument(
            '--email-config',
            type=str,
            help='JSON string with email configuration for alerts'
        )
    
    def handle(self, *args, **options):
        self.stdout.write("Setting up monitoring system...")
        
        # Initialize metrics system
        self._setup_metrics()
        
        # Setup alerting if requested
        if options['enable_alerts']:
            self._setup_alerting(options)
        
        # Verify monitoring endpoints
        self._verify_endpoints()
        
        self.stdout.write(
            self.style.SUCCESS('Monitoring system setup completed successfully!')
        )
    
    def _setup_metrics(self):
        """Initialize the metrics collection system."""
        try:
            from monitoring.metrics import initialize_system_info, metrics_collector
            
            # Initialize system information
            initialize_system_info()
            
            self.stdout.write("✓ Metrics collection system initialized")
            
            # Test metrics collection
            metrics_collector.record_query_execution(
                engine='test',
                query_type='setup',
                duration=0.1,
                result_rows=1,
                status='success'
            )
            
            self.stdout.write("✓ Metrics collection test completed")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Failed to setup metrics: {e}')
            )
            raise
    
    def _setup_alerting(self, options):
        """Setup the alerting system."""
        try:
            from monitoring.alerting import alert_manager, webhook_alert_handler, email_alert_handler
            import json
            
            self.stdout.write("Setting up alerting system...")
            
            # Add webhook handler if URL provided
            if options['webhook_url']:
                handler = webhook_alert_handler(options['webhook_url'])
                alert_manager.add_notification_handler(handler)
                self.stdout.write(f"✓ Webhook alerts configured: {options['webhook_url']}")
            
            # Add email handler if config provided
            if options['email_config']:
                try:
                    email_config = json.loads(options['email_config'])
                    handler = email_alert_handler(email_config)
                    alert_manager.add_notification_handler(handler)
                    self.stdout.write("✓ Email alerts configured")
                except json.JSONDecodeError as e:
                    self.stdout.write(
                        self.style.ERROR(f'Invalid email config JSON: {e}')
                    )
            
            # Test alerting system
            alert_manager.check_metric('test_metric', 100.0, {'source': 'setup'})
            
            self.stdout.write("✓ Alerting system initialized")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Failed to setup alerting: {e}')
            )
            raise
    
    def _verify_endpoints(self):
        """Verify that monitoring endpoints are accessible."""
        try:
            from django.test import Client
            from django.urls import reverse
            
            client = Client()
            
            # Test health endpoint
            try:
                response = client.get('/monitoring/health/')
                if response.status_code == 200:
                    self.stdout.write("✓ Health endpoint accessible")
                else:
                    self.stdout.write(
                        self.style.WARNING(f'Health endpoint returned {response.status_code}')
                    )
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'Health endpoint test failed: {e}')
                )
            
            # Test metrics endpoint
            try:
                response = client.get('/monitoring/metrics/')
                if response.status_code == 200:
                    self.stdout.write("✓ Metrics endpoint accessible")
                else:
                    self.stdout.write(
                        self.style.WARNING(f'Metrics endpoint returned {response.status_code}')
                    )
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'Metrics endpoint test failed: {e}')
                )
            
        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f'Endpoint verification failed: {e}')
            )