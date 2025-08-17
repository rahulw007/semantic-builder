"""
Django models for the semantic catalog.
These models provide database persistence for the semantic layer definitions.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import RegexValidator
from django.core.exceptions import ValidationError
import uuid
import json
import re

User = get_user_model()


class DataType(models.TextChoices):
    STRING = "string", "String"
    INTEGER = "integer", "Integer"
    FLOAT = "float", "Float"
    BOOLEAN = "boolean", "Boolean"
    DATE = "date", "Date"
    DATETIME = "datetime", "DateTime"
    TIMESTAMP = "timestamp", "Timestamp"


class RelationshipType(models.TextChoices):
    ONE_TO_ONE = "one_to_one", "One to One"
    ONE_TO_MANY = "one_to_many", "One to Many"
    MANY_TO_MANY = "many_to_many", "Many to Many"


class AuditMixin:
    """Mixin to track field changes for audit logging."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._original_values = {}
        if self.pk:
            self._store_original_values()
    
    def _store_original_values(self):
        """Store original field values for change tracking."""
        for field in self._meta.fields:
            if field.name not in ['created_at', 'updated_at']:
                self._original_values[field.name] = getattr(self, field.name)
    
    def save(self, *args, **kwargs):
        """Override save to track changes."""
        if self.pk and not hasattr(self, '_original_values'):
            self._store_original_values()
        
        super().save(*args, **kwargs)
        
        # Update original values after save
        if self.pk:
            self._store_original_values()


class BaseModel(AuditMixin, models.Model):
    """Base model with common fields for all catalog entities."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    updated_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    class Meta:
        abstract = True


class SourceTable(BaseModel):
    """Represents a source table in the data warehouse."""
    name = models.CharField(
        max_length=255,
        validators=[RegexValidator(
            regex=r'^[a-zA-Z][a-zA-Z0-9_]*$',
            message='Name must start with a letter and contain only letters, numbers, and underscores'
        )]
    )
    schema = models.CharField(max_length=255)
    database = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    
    # Store column definitions as JSON
    columns_spec = models.JSONField(default=dict, help_text="Column definitions in JSON format")
    
    class Meta:
        unique_together = ['database', 'schema', 'name']
        ordering = ['database', 'schema', 'name']

    def clean(self):
        """Validate the source table specification."""
        super().clean()
        
        # Validate columns specification structure
        if self.columns_spec:
            if not isinstance(self.columns_spec, dict):
                raise ValidationError("columns_spec must be a dictionary")
            
            columns = self.columns_spec.get('columns', [])
            if not isinstance(columns, list):
                raise ValidationError("columns_spec.columns must be a list")
            
            # Validate each column definition
            column_names = set()
            for i, column in enumerate(columns):
                if not isinstance(column, dict):
                    raise ValidationError(f"Column {i} must be a dictionary")
                
                # Check required fields
                required_fields = ['name', 'data_type', 'nullable']
                for field in required_fields:
                    if field not in column:
                        raise ValidationError(f"Column {i} missing required field: {field}")
                
                # Check for duplicate column names
                col_name = column['name']
                if col_name in column_names:
                    raise ValidationError(f"Duplicate column name: {col_name}")
                column_names.add(col_name)
                
                # Validate column name format
                if not re.match(r'^[a-zA-Z][a-zA-Z0-9_]*$', col_name):
                    raise ValidationError(f"Invalid column name format: {col_name}")
                
                # Validate data type
                valid_types = [choice[0] for choice in DataType.choices]
                if column['data_type'] not in valid_types:
                    raise ValidationError(f"Invalid data type for column {col_name}: {column['data_type']}")

    def get_column_names(self):
        """Get list of column names."""
        columns = self.columns_spec.get('columns', [])
        return [col['name'] for col in columns]

    def get_column_by_name(self, name):
        """Get column definition by name."""
        columns = self.columns_spec.get('columns', [])
        for col in columns:
            if col['name'] == name:
                return col
        return None

    def __str__(self):
        return f"{self.database}.{self.schema}.{self.name}"


class DimensionDefinition(BaseModel):
    """Represents a dimension in the semantic layer."""
    name = models.CharField(
        max_length=255, 
        unique=True,
        validators=[RegexValidator(
            regex=r'^[a-zA-Z][a-zA-Z0-9_]*$',
            message='Name must start with a letter and contain only letters, numbers, and underscores'
        )]
    )
    description = models.TextField()
    data_type = models.CharField(max_length=20, choices=DataType.choices)
    
    # Source column reference
    source_table = models.ForeignKey(SourceTable, on_delete=models.CASCADE, related_name='dimensions')
    source_column = models.CharField(max_length=255)
    
    hierarchy_level = models.IntegerField(default=0)
    tags = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ['name']
        unique_together = ['source_table', 'source_column']

    def clean(self):
        """Validate the dimension definition."""
        super().clean()
        
        # Validate that source column exists in the source table
        if self.source_table and self.source_column:
            column_names = self.source_table.get_column_names()
            if self.source_column not in column_names:
                raise ValidationError(
                    f"Column '{self.source_column}' does not exist in table '{self.source_table}'"
                )
            
            # Validate data type compatibility
            source_column_def = self.source_table.get_column_by_name(self.source_column)
            if source_column_def and source_column_def['data_type'] != self.data_type:
                raise ValidationError(
                    f"Data type mismatch: dimension type '{self.data_type}' "
                    f"does not match source column type '{source_column_def['data_type']}'"
                )
        
        # Validate tags format
        if self.tags and not isinstance(self.tags, list):
            raise ValidationError("Tags must be a list")
        
        if self.tags:
            for tag in self.tags:
                if not isinstance(tag, str):
                    raise ValidationError("All tags must be strings")

    def get_full_column_reference(self):
        """Get the full column reference string."""
        return f"{self.source_table}.{self.source_column}"

    def __str__(self):
        return self.name


class MetricDefinition(BaseModel):
    """Represents a metric in the semantic layer."""
    name = models.CharField(
        max_length=255, 
        unique=True,
        validators=[RegexValidator(
            regex=r'^[a-zA-Z][a-zA-Z0-9_]*$',
            message='Name must start with a letter and contain only letters, numbers, and underscores'
        )]
    )
    description = models.TextField()
    formula = models.TextField(help_text="SQL formula for calculating the metric")
    data_type = models.CharField(max_length=20, choices=DataType.choices)
    owner = models.CharField(max_length=255)
    
    # Store dimensions as a list of dimension names
    dimensions = models.JSONField(default=list, help_text="List of dimension names")
    tags = models.JSONField(default=list, blank=True)
    
    # Metadata
    business_context = models.TextField(blank=True)
    calculation_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['name']

    def clean(self):
        """Validate the metric definition."""
        super().clean()
        
        # Validate dimensions format
        if self.dimensions and not isinstance(self.dimensions, list):
            raise ValidationError("Dimensions must be a list")
        
        # Validate that referenced dimensions exist
        if self.dimensions:
            existing_dimensions = set(
                DimensionDefinition.objects.values_list('name', flat=True)
            )
            for dim_name in self.dimensions:
                if not isinstance(dim_name, str):
                    raise ValidationError("All dimension names must be strings")
                if dim_name not in existing_dimensions:
                    raise ValidationError(f"Referenced dimension '{dim_name}' does not exist")
        
        # Validate tags format
        if self.tags and not isinstance(self.tags, list):
            raise ValidationError("Tags must be a list")
        
        if self.tags:
            for tag in self.tags:
                if not isinstance(tag, str):
                    raise ValidationError("All tags must be strings")
        
        # Basic SQL formula validation
        if self.formula:
            # Check for basic SQL injection patterns
            dangerous_patterns = [
                r';\s*drop\s+table',
                r';\s*delete\s+from',
                r';\s*update\s+.*\s+set',
                r';\s*insert\s+into'
            ]
            formula_lower = self.formula.lower()
            for pattern in dangerous_patterns:
                if re.search(pattern, formula_lower):
                    raise ValidationError("Formula contains potentially dangerous SQL patterns")

    def get_referenced_tables(self):
        """Extract table references from the formula."""
        # Simple regex to find table references in SQL
        # This is a basic implementation and could be enhanced
        table_pattern = r'\b([a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_]*)\b'
        matches = re.findall(table_pattern, self.formula)
        return list(set(matches))

    def __str__(self):
        return self.name


class Relationship(BaseModel):
    """Represents relationships between source tables."""
    type = models.CharField(max_length=20, choices=RelationshipType.choices)
    source_table = models.ForeignKey(
        SourceTable, 
        on_delete=models.CASCADE, 
        related_name='source_relationships'
    )
    target_table = models.ForeignKey(
        SourceTable, 
        on_delete=models.CASCADE, 
        related_name='target_relationships'
    )
    
    # Store join keys as JSON
    join_keys = models.JSONField(
        default=list, 
        help_text="List of join key pairs: [{'source_column': 'id', 'target_column': 'user_id'}]"
    )
    
    description = models.TextField(blank=True)

    class Meta:
        unique_together = ['source_table', 'target_table']

    def clean(self):
        """Validate the relationship definition."""
        super().clean()
        
        # Prevent self-referential relationships (for now)
        if self.source_table == self.target_table:
            raise ValidationError("Self-referential relationships are not currently supported")
        
        # Validate join keys format
        if not isinstance(self.join_keys, list):
            raise ValidationError("Join keys must be a list")
        
        if not self.join_keys:
            raise ValidationError("At least one join key pair is required")
        
        source_columns = self.source_table.get_column_names() if self.source_table else []
        target_columns = self.target_table.get_column_names() if self.target_table else []
        
        for i, join_key in enumerate(self.join_keys):
            if not isinstance(join_key, dict):
                raise ValidationError(f"Join key {i} must be a dictionary")
            
            # Check required fields
            if 'source_column' not in join_key or 'target_column' not in join_key:
                raise ValidationError(f"Join key {i} must have 'source_column' and 'target_column'")
            
            source_col = join_key['source_column']
            target_col = join_key['target_column']
            
            # Validate that columns exist in their respective tables
            if source_col not in source_columns:
                raise ValidationError(
                    f"Source column '{source_col}' does not exist in table '{self.source_table}'"
                )
            
            if target_col not in target_columns:
                raise ValidationError(
                    f"Target column '{target_col}' does not exist in table '{self.target_table}'"
                )
            
            # Validate data type compatibility
            source_col_def = self.source_table.get_column_by_name(source_col)
            target_col_def = self.target_table.get_column_by_name(target_col)
            
            if (source_col_def and target_col_def and 
                source_col_def['data_type'] != target_col_def['data_type']):
                raise ValidationError(
                    f"Data type mismatch in join key {i}: "
                    f"source column '{source_col}' ({source_col_def['data_type']}) "
                    f"vs target column '{target_col}' ({target_col_def['data_type']})"
                )

    def get_join_condition_sql(self):
        """Generate SQL join condition from join keys."""
        conditions = []
        for join_key in self.join_keys:
            source_col = join_key['source_column']
            target_col = join_key['target_column']
            conditions.append(f"{self.source_table}.{source_col} = {self.target_table}.{target_col}")
        return " AND ".join(conditions)

    def __str__(self):
        return f"{self.source_table} -> {self.target_table} ({self.type})"


class CatalogVersion(BaseModel):
    """Tracks versions of the semantic catalog for audit and rollback purposes."""
    version = models.CharField(
        max_length=50, 
        unique=True,
        validators=[RegexValidator(
            regex=r'^[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9]+)?$',
            message='Version must follow semantic versioning format (e.g., 1.0.0 or 1.0.0-beta)'
        )]
    )
    description = models.TextField(blank=True)
    
    # Store the complete catalog specification as JSON
    specification = models.JSONField(help_text="Complete catalog specification in JSON format")
    
    is_active = models.BooleanField(default=False)
    
    class Meta:
        ordering = ['-created_at']

    def clean(self):
        """Validate the catalog version."""
        super().clean()
        
        # Validate specification structure
        if self.specification:
            from .spec_parser import SpecificationParser
            try:
                validation_errors = SpecificationParser.validate_specification(self.specification)
                if validation_errors:
                    raise ValidationError(f"Invalid specification: {'; '.join(validation_errors)}")
            except Exception as e:
                raise ValidationError(f"Specification validation failed: {str(e)}")

    def save(self, *args, **kwargs):
        # Ensure only one active version
        if self.is_active:
            CatalogVersion.objects.filter(is_active=True).update(is_active=False)
        super().save(*args, **kwargs)

    def export_yaml(self):
        """Export specification as YAML."""
        from .spec_parser import SpecificationParser
        return SpecificationParser.export_to_yaml(self.specification)

    def export_json(self):
        """Export specification as JSON."""
        from .spec_parser import SpecificationParser
        return SpecificationParser.export_to_json(self.specification)

    def get_summary(self):
        """Get a summary of the catalog version contents."""
        spec = self.specification
        return {
            'sources_count': len(spec.get('sources', [])),
            'dimensions_count': len(spec.get('dimensions', [])),
            'metrics_count': len(spec.get('metrics', [])),
            'relationships_count': len(spec.get('relationships', [])),
            'version': self.version,
            'is_active': self.is_active
        }

    def __str__(self):
        return f"Catalog v{self.version}"


class AuditLog(models.Model):
    """Audit trail for all catalog changes."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    action = models.CharField(max_length=50)  # CREATE, UPDATE, DELETE
    resource_type = models.CharField(max_length=50)  # MetricDefinition, DimensionDefinition, etc.
    resource_id = models.UUIDField()
    resource_name = models.CharField(max_length=255)
    
    # Store the changes as JSON
    changes = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['resource_type', 'resource_id']),
            models.Index(fields=['user', 'timestamp']),
        ]

    def __str__(self):
        return f"{self.action} {self.resource_type} {self.resource_name} by {self.user.username}"