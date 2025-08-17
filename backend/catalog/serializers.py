"""
Django REST Framework serializers for the catalog API.
"""

from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    SourceTable, DimensionDefinition, MetricDefinition, 
    Relationship, CatalogVersion, AuditLog
)


class UserSerializer(serializers.ModelSerializer):
    """Serializer for user information."""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        read_only_fields = ['id']


class SourceTableSerializer(serializers.ModelSerializer):
    """Serializer for source table definitions."""
    created_by = UserSerializer(read_only=True)
    updated_by = UserSerializer(read_only=True)

    class Meta:
        model = SourceTable
        fields = [
            'id', 'name', 'schema', 'database', 'description', 
            'columns_spec', 'created_at', 'updated_at',
            'created_by', 'updated_by'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']


class DimensionDefinitionSerializer(serializers.ModelSerializer):
    """Serializer for dimension definitions."""
    created_by = UserSerializer(read_only=True)
    updated_by = UserSerializer(read_only=True)

    class Meta:
        model = DimensionDefinition
        fields = [
            'id', 'name', 'description', 'data_type', 'source_table', 
            'source_column', 'hierarchy_level', 'tags', 
            'created_at', 'updated_at', 'created_by', 'updated_by'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']


class MetricDefinitionSerializer(serializers.ModelSerializer):
    """Serializer for metric definitions."""
    created_by = UserSerializer(read_only=True)
    updated_by = UserSerializer(read_only=True)

    class Meta:
        model = MetricDefinition
        fields = [
            'id', 'name', 'description', 'formula', 'data_type', 'owner',
            'dimensions', 'tags', 'business_context', 'calculation_notes',
            'created_at', 'updated_at', 'created_by', 'updated_by'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']


class RelationshipSerializer(serializers.ModelSerializer):
    """Serializer for table relationships."""
    created_by = UserSerializer(read_only=True)
    updated_by = UserSerializer(read_only=True)

    class Meta:
        model = Relationship
        fields = [
            'id', 'type', 'source_table', 'target_table', 
            'join_keys', 'description', 'created_at', 
            'updated_at', 'created_by', 'updated_by'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']


class CatalogVersionSerializer(serializers.ModelSerializer):
    """Serializer for catalog versions."""
    created_by = UserSerializer(read_only=True)
    updated_by = UserSerializer(read_only=True)

    class Meta:
        model = CatalogVersion
        fields = [
            'id', 'version', 'description', 'specification', 'is_active',
            'created_at', 'updated_at', 'created_by', 'updated_by'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by', 'updated_by']


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit logs."""
    user = UserSerializer(read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            'id', 'timestamp', 'user', 'action', 'resource_type', 
            'resource_id', 'resource_name', 'changes', 'ip_address'
        ]
        read_only_fields = ['id', 'timestamp']


# Enhanced serializers for search and discovery
class CatalogSummarySerializer(serializers.Serializer):
    """Serializer for catalog summary information."""
    metrics_count = serializers.IntegerField()
    dimensions_count = serializers.IntegerField()
    sources_count = serializers.IntegerField()
    relationships_count = serializers.IntegerField()
    last_updated = serializers.DateTimeField()


class SearchRequestSerializer(serializers.Serializer):
    """Serializer for search requests."""
    query = serializers.CharField(max_length=500)
    resource_types = serializers.ListField(
        child=serializers.ChoiceField(choices=['metric', 'dimension', 'source']),
        required=False,
        default=['metric', 'dimension', 'source']
    )
    tags = serializers.ListField(child=serializers.CharField(), required=False)
    limit = serializers.IntegerField(min_value=1, max_value=100, default=20)


class MetricValidationSerializer(serializers.Serializer):
    """Serializer for metric validation requests."""
    name = serializers.CharField(max_length=255)
    formula = serializers.CharField()
    dimensions = serializers.ListField(child=serializers.CharField())
    data_type = serializers.ChoiceField(choices=['string', 'integer', 'float', 'boolean', 'date', 'datetime', 'timestamp'])
    
    def validate_formula(self, value):
        """Validate SQL formula syntax."""
        if not value.strip():
            raise serializers.ValidationError("Formula cannot be empty")
        
        # Basic SQL injection prevention
        dangerous_keywords = ['DROP', 'DELETE', 'TRUNCATE', 'ALTER', 'CREATE', 'INSERT', 'UPDATE']
        upper_formula = value.upper()
        for keyword in dangerous_keywords:
            if keyword in upper_formula:
                raise serializers.ValidationError(f"Formula cannot contain '{keyword}' statement")
        
        return value


class DimensionValidationSerializer(serializers.Serializer):
    """Serializer for dimension validation requests."""
    name = serializers.CharField(max_length=255)
    source_table = serializers.CharField()
    source_column = serializers.CharField()
    data_type = serializers.ChoiceField(choices=['string', 'integer', 'float', 'boolean', 'date', 'datetime', 'timestamp'])


class RelationshipValidationSerializer(serializers.Serializer):
    """Serializer for relationship validation requests."""
    source_table = serializers.CharField()
    target_table = serializers.CharField()
    join_keys = serializers.ListField(
        child=serializers.DictField(child=serializers.CharField())
    )
    type = serializers.ChoiceField(choices=['one_to_one', 'one_to_many', 'many_to_many'])


class BulkOperationSerializer(serializers.Serializer):
    """Serializer for bulk operations."""
    operation = serializers.ChoiceField(choices=['create', 'update', 'delete'])
    resource_type = serializers.ChoiceField(choices=['metric', 'dimension', 'source', 'relationship'])
    items = serializers.ListField(child=serializers.DictField())


class ModelDiscoverySerializer(serializers.Serializer):
    """Serializer for model discovery responses."""
    id = serializers.UUIDField()
    name = serializers.CharField()
    type = serializers.CharField()
    description = serializers.CharField()
    tags = serializers.ListField(child=serializers.CharField())
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    created_by = UserSerializer()
    relationships = serializers.ListField(child=serializers.DictField(), required=False)