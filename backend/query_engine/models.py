"""
Django models for the query engine.
These models provide database persistence for query execution history and caching.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid
import json

User = get_user_model()


class QueryExecution(models.Model):
    """Track query execution history for analytics and debugging."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='query_executions')
    
    # Query details
    query_type = models.CharField(
        max_length=20,
        choices=[
            ('natural_language', 'Natural Language'),
            ('structured', 'Structured'),
            ('sql', 'SQL'),
            ('api', 'API')
        ]
    )
    original_query = models.TextField()
    generated_sql = models.TextField(blank=True)
    
    # Execution details
    engine_used = models.CharField(
        max_length=50,
        choices=[
            ('snowflake', 'Snowflake'),
            ('duckdb', 'DuckDB'),
            ('bigquery', 'BigQuery')
        ]
    )
    execution_time_ms = models.IntegerField(validators=[MinValueValidator(0)])
    rows_returned = models.IntegerField(validators=[MinValueValidator(0)])
    bytes_processed = models.BigIntegerField(null=True, blank=True)
    
    # Status and results
    status = models.CharField(
        max_length=20,
        choices=[
            ('success', 'Success'),
            ('error', 'Error'),
            ('timeout', 'Timeout'),
            ('cancelled', 'Cancelled')
        ]
    )
    error_message = models.TextField(blank=True)
    
    # Metadata
    logical_plan = models.JSONField(default=dict, help_text="Logical query plan as JSON")
    result_metadata = models.JSONField(default=dict, help_text="Result metadata as JSON")
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Caching
    cache_key = models.CharField(max_length=255, blank=True, db_index=True)
    cached_result = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['engine_used', 'status']),
            models.Index(fields=['cache_key']),
        ]

    def __str__(self):
        return f"Query {self.id} by {self.user.username} ({self.status})"

    @property
    def duration_seconds(self):
        """Get execution duration in seconds."""
        return self.execution_time_ms / 1000.0 if self.execution_time_ms else 0


class QueryCache(models.Model):
    """Cache query results for performance optimization."""
    cache_key = models.CharField(max_length=255, unique=True, db_index=True)
    
    # Query information
    logical_plan_hash = models.CharField(max_length=64, db_index=True)
    user_permissions_hash = models.CharField(max_length=64)
    
    # Cached data
    result_data = models.JSONField(help_text="Cached query results as JSON")
    result_metadata = models.JSONField(default=dict)
    
    # Cache management
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    hit_count = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    last_accessed = models.DateTimeField(auto_now=True)
    
    # Size tracking
    size_bytes = models.IntegerField(validators=[MinValueValidator(0)])

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['expires_at']),
            models.Index(fields=['logical_plan_hash']),
            models.Index(fields=['last_accessed']),
        ]

    def __str__(self):
        return f"Cache {self.cache_key} (hits: {self.hit_count})"

    def increment_hit_count(self):
        """Increment the cache hit counter."""
        self.hit_count += 1
        self.save(update_fields=['hit_count', 'last_accessed'])


class EngineConnection(models.Model):
    """Track database engine connection status and configuration."""
    name = models.CharField(max_length=50, unique=True)
    engine_type = models.CharField(
        max_length=50,
        choices=[
            ('snowflake', 'Snowflake'),
            ('duckdb', 'DuckDB'),
            ('bigquery', 'BigQuery')
        ]
    )
    
    # Connection details (encrypted in production)
    connection_string = models.TextField(help_text="Connection configuration as JSON")
    
    # Status tracking
    is_active = models.BooleanField(default=True)
    last_tested = models.DateTimeField(null=True, blank=True)
    last_test_result = models.CharField(
        max_length=20,
        choices=[
            ('success', 'Success'),
            ('failed', 'Failed'),
            ('timeout', 'Timeout')
        ],
        blank=True
    )
    last_error = models.TextField(blank=True)
    
    # Performance metrics
    average_response_time_ms = models.FloatField(null=True, blank=True)
    total_queries_executed = models.IntegerField(default=0)
    
    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.engine_type})"

    def update_performance_stats(self, response_time_ms):
        """Update performance statistics after query execution."""
        if self.average_response_time_ms is None:
            self.average_response_time_ms = response_time_ms
        else:
            # Simple moving average
            self.average_response_time_ms = (
                (self.average_response_time_ms * self.total_queries_executed + response_time_ms) /
                (self.total_queries_executed + 1)
            )
        
        self.total_queries_executed += 1
        self.save(update_fields=['average_response_time_ms', 'total_queries_executed'])


class QueryTemplate(models.Model):
    """Store reusable query templates for common patterns."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField()
    
    # Template definition
    template_sql = models.TextField(help_text="SQL template with parameter placeholders")
    parameters = models.JSONField(
        default=list,
        help_text="List of parameter definitions with types and defaults"
    )
    
    # Categorization
    category = models.CharField(max_length=100, blank=True)
    tags = models.JSONField(default=list, blank=True)
    
    # Usage tracking
    usage_count = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='query_templates')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Validation
    is_validated = models.BooleanField(default=False)
    validation_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def increment_usage(self):
        """Increment the usage counter."""
        self.usage_count += 1
        self.save(update_fields=['usage_count'])


class QueryPerformanceMetric(models.Model):
    """Track query performance metrics for optimization."""
    query_execution = models.OneToOneField(
        QueryExecution,
        on_delete=models.CASCADE,
        related_name='performance_metrics'
    )
    
    # Detailed timing
    parsing_time_ms = models.FloatField(null=True, blank=True)
    planning_time_ms = models.FloatField(null=True, blank=True)
    execution_time_ms = models.FloatField(null=True, blank=True)
    result_serialization_time_ms = models.FloatField(null=True, blank=True)
    
    # Resource usage
    memory_usage_mb = models.FloatField(null=True, blank=True)
    cpu_usage_percent = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    
    # Data processing
    rows_scanned = models.BigIntegerField(null=True, blank=True)
    rows_filtered = models.BigIntegerField(null=True, blank=True)
    bytes_scanned = models.BigIntegerField(null=True, blank=True)
    
    # Query complexity
    join_count = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    filter_count = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    aggregation_count = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    
    # Cost estimation vs actual
    estimated_cost = models.FloatField(null=True, blank=True)
    actual_cost = models.FloatField(null=True, blank=True)

    def __str__(self):
        return f"Performance metrics for {self.query_execution.id}"

    @property
    def total_time_ms(self):
        """Calculate total query time from components."""
        components = [
            self.parsing_time_ms or 0,
            self.planning_time_ms or 0,
            self.execution_time_ms or 0,
            self.result_serialization_time_ms or 0
        ]
        return sum(components)

    @property
    def cost_accuracy(self):
        """Calculate cost estimation accuracy."""
        if self.estimated_cost and self.actual_cost and self.estimated_cost > 0:
            return min(self.actual_cost / self.estimated_cost, self.estimated_cost / self.actual_cost)
        return None