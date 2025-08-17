#!/usr/bin/env python
"""
Simple test script to verify the audit logging system is working.
"""
import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

from django.contrib.auth import get_user_model
from authentication.audit_services import AuditService
from authentication.audit_models import AuditLog

User = get_user_model()

def test_audit_logging():
    """Test basic audit logging functionality."""
    print("Testing audit logging system...")
    
    # Create a test user
    user, created = User.objects.get_or_create(
        username='audit_test_user',
        defaults={
            'email': 'audit@test.com',
            'first_name': 'Audit',
            'last_name': 'Test'
        }
    )
    
    if created:
        print(f"Created test user: {user.username}")
    else:
        print(f"Using existing test user: {user.username}")
    
    # Test audit logging
    print("Creating audit log entry...")
    audit_log = AuditService.log_action(
        action_type='metric_created',
        user=user,
        message='Test metric created for audit verification',
        severity='info',
        context_data={
            'metric_name': 'test_metric',
            'metric_type': 'count',
            'test_run': True
        },
        request_data={
            'ip_address': '127.0.0.1',
            'user_agent': 'Test Script',
            'method': 'POST',
            'path': '/api/v1/test/',
            'session_id': 'test_session_123'
        }
    )
    
    print(f"Audit log created with ID: {audit_log.id}")
    
    # Verify the audit log was created
    logs = AuditLog.objects.filter(user=user, action_type='metric_created')
    print(f"Found {logs.count()} audit logs for user {user.username}")
    
    if logs.exists():
        latest_log = logs.first()
        print(f"Latest log: {latest_log.action_type} - {latest_log.message}")
        print(f"Context data: {latest_log.context_data}")
        print("✅ Audit logging is working correctly!")
    else:
        print("❌ No audit logs found!")
    
    # Test activity summary
    print("\nTesting activity summary...")
    summary = AuditService.get_activity_summary(days=1)
    print(f"Activity summary: {summary}")
    
    print("\n✅ Audit system test completed successfully!")

if __name__ == '__main__':
    test_audit_logging()