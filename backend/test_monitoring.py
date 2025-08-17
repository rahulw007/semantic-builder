"""
Tests for the monitoring and observability system.
"""

import pytest
import time
import json
from unittest.mock import patch, MagicMock
from django.test import TestCase, Client
from django.urls import reverse
from monitoring.metrics import metrics_collector, track_query_performance, track_ai_performance
from monitoring.alerting import AlertManager, AlertRule, AlertSeverity, Alert
from monitoring.views import _check_database_connectivity, _check_cache_connectivity


class MetricsCollectorTest(TestCase):
    """Test the metrics collection system."""
    
    def setUp(self):
        self.collector = metrics_collector
    
    def test_query_execution_metrics(self):
        """Test query execution metrics recording."""
        # Record a query execution
        self.collector.record_query_execution(
            engine='sqlite',
            query_type='select',
            duration=1.5,
            result_rows=100,
            status='success'
        )
        
        # Verify metrics were recorded
        metrics_output = self.collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_queries_total', metrics_output)
        self.assertIn('semantic_platform_query_duration_seconds', metrics_output)
        self.assertIn('semantic_platform_query_result_rows', metrics_output)
    
    def test_cache_operation_metrics(self):
        """Test cache operation metrics recording."""
        # Record cache operations
        self.collector.record_cache_operation('get', 'hit')
        self.collector.record_cache_operation('get', 'miss')
        self.collector.record_cache_operation('set', 'success')
        
        # Verify metrics were recorded
        metrics_output = self.collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_cache_operations_total', metrics_output)
        self.assertIn('semantic_platform_cache_hit_ratio', metrics_output)
    
    def test_ai_request_metrics(self):
        """Test AI service request metrics recording."""
        # Record AI requests
        self.collector.record_ai_request('query_interpretation', 2.3, 'success')
        self.collector.record_ai_request('code_generation', 1.8, 'error')
        
        # Verify metrics were recorded
        metrics_output = self.collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_ai_requests_total', metrics_output)
        self.assertIn('semantic_platform_ai_response_seconds', metrics_output)
    
    def test_error_recording(self):
        """Test error metrics recording."""
        # Record errors
        self.collector.record_error('query_engine', 'ConnectionError')
        self.collector.record_error('ai_service', 'TimeoutError')
        
        # Verify metrics were recorded
        metrics_output = self.collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_errors_total', metrics_output)
    
    def test_api_request_metrics(self):
        """Test API request metrics recording."""
        # Record API requests
        self.collector.record_api_request('GET', '/api/v1/catalog/', 200, 0.15)
        self.collector.record_api_request('POST', '/api/v1/query/', 500, 2.5)
        
        # Verify metrics were recorded
        metrics_output = self.collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_api_requests_total', metrics_output)
        self.assertIn('semantic_platform_api_response_seconds', metrics_output)


class PerformanceTrackingTest(TestCase):
    """Test performance tracking decorators."""
    
    def test_query_performance_decorator(self):
        """Test query performance tracking decorator."""
        @track_query_performance('sqlite', 'select')
        def mock_query():
            time.sleep(0.1)  # Simulate query execution
            return [{'id': 1}, {'id': 2}]
        
        # Execute decorated function
        result = mock_query()
        
        # Verify result and metrics
        self.assertEqual(len(result), 2)
        metrics_output = metrics_collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_queries_total', metrics_output)
    
    def test_ai_performance_decorator(self):
        """Test AI performance tracking decorator."""
        @track_ai_performance('query_interpretation')
        def mock_ai_request():
            time.sleep(0.05)  # Simulate AI processing
            return {'intent': 'select', 'entities': ['sales']}
        
        # Execute decorated function
        result = mock_ai_request()
        
        # Verify result and metrics
        self.assertIn('intent', result)
        metrics_output = metrics_collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_ai_requests_total', metrics_output)
    
    def test_error_handling_in_decorators(self):
        """Test error handling in performance decorators."""
        @track_query_performance('sqlite', 'select')
        def failing_query():
            raise ValueError("Query failed")
        
        # Execute failing function
        with self.assertRaises(ValueError):
            failing_query()
        
        # Verify error was recorded
        metrics_output = metrics_collector.get_metrics().decode('utf-8')
        self.assertIn('semantic_platform_errors_total', metrics_output)


class AlertingSystemTest(TestCase):
    """Test the alerting system."""
    
    def setUp(self):
        self.alert_manager = AlertManager()
        # Clear existing rules for clean testing
        self.alert_manager.rules.clear()
        self.alert_manager.active_alerts.clear()
    
    def test_alert_rule_creation(self):
        """Test creating alert rules."""
        rule = AlertRule(
            name='test_rule',
            description='Test alert rule',
            metric_name='test_metric',
            threshold=10.0,
            comparison='gt',
            severity=AlertSeverity.WARNING
        )
        
        self.alert_manager.add_rule(rule)
        self.assertIn('test_rule', self.alert_manager.rules)
    
    def test_alert_triggering(self):
        """Test alert triggering logic."""
        # Add a test rule
        rule = AlertRule(
            name='high_value_alert',
            description='Value is too high',
            metric_name='test_metric',
            threshold=5.0,
            comparison='gt',
            severity=AlertSeverity.CRITICAL
        )
        self.alert_manager.add_rule(rule)
        
        # Trigger alert with high value
        self.alert_manager.check_metric('test_metric', 10.0)
        
        # Verify alert was created
        self.assertIn('high_value_alert', self.alert_manager.active_alerts)
        alert = self.alert_manager.active_alerts['high_value_alert']
        self.assertEqual(alert.value, 10.0)
        self.assertEqual(alert.severity, AlertSeverity.CRITICAL)
    
    def test_alert_resolution(self):
        """Test alert resolution logic."""
        # Add rule and trigger alert
        rule = AlertRule(
            name='test_alert',
            description='Test alert',
            metric_name='test_metric',
            threshold=5.0,
            comparison='gt',
            severity=AlertSeverity.WARNING
        )
        self.alert_manager.add_rule(rule)
        self.alert_manager.check_metric('test_metric', 10.0)
        
        # Verify alert is active
        self.assertIn('test_alert', self.alert_manager.active_alerts)
        
        # Resolve alert with low value
        self.alert_manager.check_metric('test_metric', 2.0)
        
        # Verify alert is resolved
        self.assertNotIn('test_alert', self.alert_manager.active_alerts)
    
    def test_notification_handlers(self):
        """Test alert notification handlers."""
        notifications_received = []
        
        def test_handler(alert: Alert):
            notifications_received.append(alert)
        
        # Add handler and rule
        self.alert_manager.add_notification_handler(test_handler)
        rule = AlertRule(
            name='notification_test',
            description='Test notifications',
            metric_name='test_metric',
            threshold=5.0,
            comparison='gt',
            severity=AlertSeverity.INFO
        )
        self.alert_manager.add_rule(rule)
        
        # Trigger alert
        self.alert_manager.check_metric('test_metric', 10.0)
        
        # Verify notification was sent
        self.assertEqual(len(notifications_received), 1)
        self.assertEqual(notifications_received[0].rule_name, 'notification_test')


class MonitoringViewsTest(TestCase):
    """Test monitoring HTTP endpoints."""
    
    def setUp(self):
        self.client = Client()
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = self.client.get('/monitoring/health/')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.content)
        self.assertEqual(data['status'], 'healthy')
        self.assertIn('timestamp', data)
    
    def test_metrics_endpoint(self):
        """Test Prometheus metrics endpoint."""
        response = self.client.get('/monitoring/metrics/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/plain; version=0.0.4; charset=utf-8')
    
    def test_readiness_endpoint(self):
        """Test readiness probe endpoint."""
        response = self.client.get('/monitoring/ready/')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.content)
        self.assertIn('ready', data)
        self.assertIn('checks', data)
    
    def test_liveness_endpoint(self):
        """Test liveness probe endpoint."""
        response = self.client.get('/monitoring/alive/')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.content)
        self.assertEqual(data['alive'], True)
    
    def test_system_status_endpoint(self):
        """Test system status endpoint."""
        response = self.client.get('/monitoring/status/')
        self.assertEqual(response.status_code, 200)
        
        data = json.loads(response.content)
        self.assertIn('system', data)
        self.assertIn('database', data)
        self.assertIn('cache', data)


class HealthCheckTest(TestCase):
    """Test health check functions."""
    
    def test_database_connectivity_check(self):
        """Test database connectivity check."""
        # This should pass with default Django test database
        result = _check_database_connectivity()
        self.assertTrue(result)
    
    @patch('django.core.cache.cache')
    def test_cache_connectivity_check(self, mock_cache):
        """Test cache connectivity check."""
        # Mock successful cache operations
        mock_cache.set.return_value = True
        mock_cache.get.return_value = 'test'
        mock_cache.delete.return_value = True
        
        result = _check_cache_connectivity()
        self.assertTrue(result)
        
        # Test cache failure
        mock_cache.get.return_value = None
        result = _check_cache_connectivity()
        self.assertFalse(result)


if __name__ == '__main__':
    pytest.main([__file__])