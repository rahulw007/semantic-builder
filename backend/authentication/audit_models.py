"""
Audit logging and governance models.
"""
from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
import uuid
import json

User = get_user_model()


class AuditLog(models.Model):
    """Comprehensive audit log for all user actions."""
    
    ACTION_TYPES = [
        # Authentication actions
        ('login', 'User Login'),
        ('logout', 'User Logout'),
        ('login_failed', 'Login Failed'),
        ('password_changed', 'Password Changed'),
        
        # User management actions
        ('user_created', 'User Created'),
        ('user_updated', 'User Updated'),
        ('user_activated', 'User Activated'),
        ('user_deactivated', 'User Deactivated'),
        ('user_deleted', 'User Deleted'),
        
        # Role management actions
        ('role_assigned', 'Role Assigned'),
        ('role_revoked', 'Role Revoked'),
        ('role_created', 'Role Created'),
        ('role_updated', 'Role Updated'),
        ('role_deleted', 'Role Deleted'),
        
        # Data access policy actions
        ('policy_created', 'Policy Created'),
        ('policy_updated', 'Policy Updated'),
        ('policy_deleted', 'Policy Deleted'),
        ('policy_applied', 'Policy Applied'),
        
        # Catalog actions
        ('metric_created', 'Metric Created'),
        ('metric_updated', 'Metric Updated'),
        ('metric_deleted', 'Metric Deleted'),
        ('dimension_created', 'Dimension Created'),
        ('dimension_updated', 'Dimension Updated'),
        ('dimension_deleted', 'Dimension Deleted'),
        ('table_created', 'Table Created'),
        ('table_updated', 'Table Updated'),
        ('table_deleted', 'Table Deleted'),
        
        # Query actions
        ('query_executed', 'Query Executed'),
        ('query_failed', 'Query Failed'),
        ('query_cached', 'Query Cached'),
        ('cache_invalidated', 'Cache Invalidated'),
        
        # AI service actions
        ('ai_query_processed', 'AI Query Processed'),
        ('ai_suggestion_generated', 'AI Suggestion Generated'),
        ('ai_code_generated', 'AI Code Generated'),
        
        # System actions
        ('system_started', 'System Started'),
        ('system_stopped', 'System Stopped'),
        ('backup_created', 'Backup Created'),
        ('maintenance_started', 'Maintenance Started'),
        ('maintenance_completed', 'Maintenance Completed'),
    ]
    
    SEVERITY_LEVELS = [
        ('info', 'Information'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('critical', 'Critical'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Action details
    action_type = models.CharField(max_length=50, choices=ACTION_TYPES)
    severity = models.CharField(max_length=10, choices=SEVERITY_LEVELS, default='info')
    message = models.TextField()
    
    # User and session information
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='auth_audit_logs')
    session_id = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    
    # Target object (what was acted upon)
    target_content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    target_object_id = models.CharField(max_length=255, blank=True, null=True)
    target_object = GenericForeignKey('target_content_type', 'target_object_id')
    
    # Additional context data
    context_data = models.JSONField(default=dict, blank=True)
    
    # Request details
    request_method = models.CharField(max_length=10, blank=True)
    request_path = models.CharField(max_length=500, blank=True)
    request_params = models.JSONField(default=dict, blank=True)
    
    # Response details
    response_status = models.IntegerField(null=True, blank=True)
    response_time_ms = models.IntegerField(null=True, blank=True)
    
    # Timing
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'auth_audit_log'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['action_type', 'timestamp']),
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['severity', 'timestamp']),
            models.Index(fields=['target_content_type', 'target_object_id']),
        ]
    
    def __str__(self):
        return f"{self.action_type} by {self.user} at {self.timestamp}"


class ApprovalWorkflow(models.Model):
    """Approval workflows for model changes and sensitive operations."""
    
    WORKFLOW_TYPES = [
        ('metric_creation', 'Metric Creation'),
        ('metric_modification', 'Metric Modification'),
        ('metric_deletion', 'Metric Deletion'),
        ('dimension_creation', 'Dimension Creation'),
        ('dimension_modification', 'Dimension Modification'),
        ('dimension_deletion', 'Dimension Deletion'),
        ('table_creation', 'Table Creation'),
        ('table_modification', 'Table Modification'),
        ('table_deletion', 'Table Deletion'),
        ('policy_creation', 'Policy Creation'),
        ('policy_modification', 'Policy Modification'),
        ('policy_deletion', 'Policy Deletion'),
        ('role_assignment', 'Role Assignment'),
        ('user_creation', 'User Creation'),
        ('system_configuration', 'System Configuration'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Workflow details
    workflow_type = models.CharField(max_length=50, choices=WORKFLOW_TYPES)
    title = models.CharField(max_length=200)
    description = models.TextField()
    
    # Requester information
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='requested_workflows')
    requested_at = models.DateTimeField(auto_now_add=True)
    
    # Target object
    target_content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    target_object_id = models.CharField(max_length=255)
    target_object = GenericForeignKey('target_content_type', 'target_object_id')
    
    # Proposed changes
    current_data = models.JSONField(default=dict, blank=True)
    proposed_data = models.JSONField(default=dict)
    change_summary = models.TextField(blank=True)
    
    # Approval status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Reviewer information
    assigned_reviewers = models.ManyToManyField(User, related_name='assigned_reviews', blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='completed_reviews')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_comments = models.TextField(blank=True)
    
    # Timing
    expires_at = models.DateTimeField(null=True, blank=True)
    
    # Implementation
    implemented_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='implemented_workflows')
    implemented_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'auth_approval_workflow'
        ordering = ['-requested_at']
        indexes = [
            models.Index(fields=['workflow_type', 'status']),
            models.Index(fields=['requested_by', 'requested_at']),
            models.Index(fields=['status', 'expires_at']),
        ]
    
    def __str__(self):
        return f"{self.workflow_type}: {self.title} ({self.status})"


class DataLineage(models.Model):
    """Track data lineage and dependencies."""
    
    LINEAGE_TYPES = [
        ('metric_dependency', 'Metric Dependency'),
        ('table_dependency', 'Table Dependency'),
        ('column_dependency', 'Column Dependency'),
        ('query_dependency', 'Query Dependency'),
        ('transformation', 'Data Transformation'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Lineage type
    lineage_type = models.CharField(max_length=30, choices=LINEAGE_TYPES)
    
    # Source object
    source_content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name='lineage_sources')
    source_object_id = models.CharField(max_length=255)
    source_object = GenericForeignKey('source_content_type', 'source_object_id')
    
    # Target object
    target_content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name='lineage_targets')
    target_object_id = models.CharField(max_length=255)
    target_object = GenericForeignKey('target_content_type', 'target_object_id')
    
    # Relationship details
    relationship_type = models.CharField(max_length=50)  # e.g., 'uses', 'derives_from', 'transforms'
    transformation_logic = models.TextField(blank=True)
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'auth_data_lineage'
        unique_together = ['source_content_type', 'source_object_id', 'target_content_type', 'target_object_id', 'relationship_type']
        indexes = [
            models.Index(fields=['lineage_type', 'is_active']),
            models.Index(fields=['source_content_type', 'source_object_id']),
            models.Index(fields=['target_content_type', 'target_object_id']),
        ]
    
    def __str__(self):
        return f"{self.source_object} -> {self.target_object} ({self.relationship_type})"


class ComplianceReport(models.Model):
    """Generate and store compliance reports."""
    
    REPORT_TYPES = [
        ('access_report', 'Data Access Report'),
        ('usage_report', 'System Usage Report'),
        ('security_report', 'Security Audit Report'),
        ('change_report', 'Change Management Report'),
        ('lineage_report', 'Data Lineage Report'),
        ('permission_report', 'Permission Audit Report'),
    ]
    
    STATUS_CHOICES = [
        ('generating', 'Generating'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Report details
    report_type = models.CharField(max_length=30, choices=REPORT_TYPES)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    
    # Time period
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    
    # Generation details
    generated_by = models.ForeignKey(User, on_delete=models.CASCADE)
    generated_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='generating')
    
    # Report data
    report_data = models.JSONField(default=dict)
    summary_statistics = models.JSONField(default=dict)
    
    # File storage
    report_file_path = models.CharField(max_length=500, blank=True)
    file_format = models.CharField(max_length=10, default='json')  # json, csv, pdf
    
    # Metadata
    parameters = models.JSONField(default=dict, blank=True)
    execution_time_seconds = models.FloatField(null=True, blank=True)
    
    class Meta:
        db_table = 'auth_compliance_report'
        ordering = ['-generated_at']
        indexes = [
            models.Index(fields=['report_type', 'generated_at']),
            models.Index(fields=['generated_by', 'generated_at']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"{self.report_type}: {self.title} ({self.generated_at.date()})"


class GovernancePolicy(models.Model):
    """Define governance policies and rules."""
    
    POLICY_CATEGORIES = [
        ('data_access', 'Data Access Governance'),
        ('data_quality', 'Data Quality Standards'),
        ('change_management', 'Change Management'),
        ('retention', 'Data Retention'),
        ('privacy', 'Privacy Protection'),
        ('security', 'Security Requirements'),
        ('compliance', 'Regulatory Compliance'),
    ]
    
    ENFORCEMENT_LEVELS = [
        ('advisory', 'Advisory'),
        ('warning', 'Warning'),
        ('blocking', 'Blocking'),
        ('automatic', 'Automatic Enforcement'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Policy details
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField()
    category = models.CharField(max_length=30, choices=POLICY_CATEGORIES)
    
    # Policy rules
    rules = models.JSONField(default=dict)
    enforcement_level = models.CharField(max_length=20, choices=ENFORCEMENT_LEVELS)
    
    # Scope
    applies_to_roles = models.ManyToManyField('Role', blank=True)
    applies_to_resources = models.JSONField(default=list, blank=True)  # List of resource patterns
    
    # Status
    is_active = models.BooleanField(default=True)
    effective_date = models.DateTimeField()
    expiry_date = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='updated_policies')
    updated_at = models.DateTimeField(auto_now=True)
    
    # Compliance tracking
    last_reviewed_at = models.DateTimeField(null=True, blank=True)
    review_frequency_days = models.IntegerField(default=90)
    
    class Meta:
        db_table = 'auth_governance_policy'
        verbose_name_plural = 'Governance Policies'
        ordering = ['name']
        indexes = [
            models.Index(fields=['category', 'is_active']),
            models.Index(fields=['effective_date', 'expiry_date']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.category})"