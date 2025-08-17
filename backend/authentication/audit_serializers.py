"""
Serializers for audit logging and governance.
"""
from rest_framework import serializers
from django.contrib.auth import get_user_model
from .audit_models import AuditLog, ApprovalWorkflow, DataLineage, ComplianceReport, GovernancePolicy
from .serializers import UserSerializer

User = get_user_model()


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit log entries."""
    
    user_details = UserSerializer(source='user', read_only=True)
    target_object_type = serializers.CharField(source='target_content_type.model', read_only=True)
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'action_type', 'severity', 'message', 'user', 'user_details',
            'session_id', 'ip_address', 'user_agent', 'target_content_type',
            'target_object_id', 'target_object_type', 'context_data',
            'request_method', 'request_path', 'request_params',
            'response_status', 'response_time_ms', 'timestamp'
        ]
        read_only_fields = ['id', 'timestamp']


class ApprovalWorkflowSerializer(serializers.ModelSerializer):
    """Serializer for approval workflows."""
    
    requested_by_details = UserSerializer(source='requested_by', read_only=True)
    reviewed_by_details = UserSerializer(source='reviewed_by', read_only=True)
    implemented_by_details = UserSerializer(source='implemented_by', read_only=True)
    assigned_reviewers_details = UserSerializer(source='assigned_reviewers', many=True, read_only=True)
    target_object_type = serializers.CharField(source='target_content_type.model', read_only=True)
    
    class Meta:
        model = ApprovalWorkflow
        fields = [
            'id', 'workflow_type', 'title', 'description', 'requested_by',
            'requested_by_details', 'requested_at', 'target_content_type',
            'target_object_id', 'target_object_type', 'current_data',
            'proposed_data', 'change_summary', 'status', 'assigned_reviewers',
            'assigned_reviewers_details', 'reviewed_by', 'reviewed_by_details',
            'reviewed_at', 'review_comments', 'expires_at', 'implemented_by',
            'implemented_by_details', 'implemented_at'
        ]
        read_only_fields = ['id', 'requested_at', 'reviewed_at', 'implemented_at']


class ApprovalWorkflowCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating approval workflows."""
    
    class Meta:
        model = ApprovalWorkflow
        fields = [
            'workflow_type', 'title', 'description', 'target_content_type',
            'target_object_id', 'current_data', 'proposed_data',
            'change_summary', 'assigned_reviewers', 'expires_at'
        ]


class ApprovalWorkflowActionSerializer(serializers.Serializer):
    """Serializer for workflow actions (approve/reject)."""
    
    action = serializers.ChoiceField(choices=['approve', 'reject'])
    comments = serializers.CharField(required=False, allow_blank=True)


class DataLineageSerializer(serializers.ModelSerializer):
    """Serializer for data lineage."""
    
    source_object_type = serializers.CharField(source='source_content_type.model', read_only=True)
    target_object_type = serializers.CharField(source='target_content_type.model', read_only=True)
    created_by_details = UserSerializer(source='created_by', read_only=True)
    
    class Meta:
        model = DataLineage
        fields = [
            'id', 'lineage_type', 'source_content_type', 'source_object_id',
            'source_object_type', 'target_content_type', 'target_object_id',
            'target_object_type', 'relationship_type', 'transformation_logic',
            'created_by', 'created_by_details', 'created_at', 'is_active'
        ]
        read_only_fields = ['id', 'created_at']


class ComplianceReportSerializer(serializers.ModelSerializer):
    """Serializer for compliance reports."""
    
    generated_by_details = UserSerializer(source='generated_by', read_only=True)
    
    class Meta:
        model = ComplianceReport
        fields = [
            'id', 'report_type', 'title', 'description', 'start_date',
            'end_date', 'generated_by', 'generated_by_details', 'generated_at',
            'status', 'report_data', 'summary_statistics', 'report_file_path',
            'file_format', 'parameters', 'execution_time_seconds'
        ]
        read_only_fields = ['id', 'generated_at', 'status', 'report_data', 'summary_statistics']


class ComplianceReportCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating compliance reports."""
    
    class Meta:
        model = ComplianceReport
        fields = [
            'report_type', 'title', 'description', 'start_date',
            'end_date', 'file_format', 'parameters'
        ]


class GovernancePolicySerializer(serializers.ModelSerializer):
    """Serializer for governance policies."""
    
    created_by_details = UserSerializer(source='created_by', read_only=True)
    updated_by_details = UserSerializer(source='updated_by', read_only=True)
    applies_to_roles_details = serializers.SerializerMethodField()
    
    class Meta:
        model = GovernancePolicy
        fields = [
            'id', 'name', 'description', 'category', 'rules',
            'enforcement_level', 'applies_to_roles', 'applies_to_roles_details',
            'applies_to_resources', 'is_active', 'effective_date', 'expiry_date',
            'created_by', 'created_by_details', 'created_at', 'updated_by',
            'updated_by_details', 'updated_at', 'last_reviewed_at',
            'review_frequency_days'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_applies_to_roles_details(self, obj):
        """Get role details for policies."""
        from .serializers import RoleSerializer
        return RoleSerializer(obj.applies_to_roles.all(), many=True).data


class ActivitySummarySerializer(serializers.Serializer):
    """Serializer for activity summary data."""
    
    total_actions = serializers.IntegerField()
    unique_users = serializers.IntegerField()
    actions_by_type = serializers.DictField()
    actions_by_severity = serializers.DictField()
    daily_activity = serializers.ListField()


class LineageGraphSerializer(serializers.Serializer):
    """Serializer for lineage graph data."""
    
    upstream = serializers.ListField()
    downstream = serializers.ListField()


class ComplianceCheckSerializer(serializers.Serializer):
    """Serializer for compliance check requests."""
    
    action = serializers.CharField()
    context = serializers.DictField()


class ComplianceResultSerializer(serializers.Serializer):
    """Serializer for compliance check results."""
    
    policy_id = serializers.CharField()
    policy_name = serializers.CharField()
    compliant = serializers.BooleanField()
    violations = serializers.ListField()
    warnings = serializers.ListField()
    recommendations = serializers.ListField()