"""
Django admin configuration for query engine models.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
import json

from .models import (
    QueryExecution, QueryCache, EngineConnection,
    QueryTemplate, QueryPerformanceMetric
)


@admin.register(QueryExecution)
class QueryExecutionAdmin(admin.ModelAdmin):
    """Admin interface for query executions."""
    list_display = [
        'id', 'user', 'query_type', 'engine_used', 'status',
        'execution_time_display', 'rows_returned', 'created_at'
    ]
    list_filter = [
        'query_type', 'engine_used', 'status', 'cached_result',
        'created_at'
    ]
    search_fields = ['user__username', 'original_query', 'error_message']
    readonly_fields = [
        'id', 'created_at', 'completed_at', 'duration_seconds',
        'formatted_logical_plan', 'formatted_result_metadata'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'user', 'query_type', 'created_at', 'completed_at')
        }),
        ('Query Details', {
            'fields': ('original_query', 'generated_sql', 'formatted_logical_plan')
        }),
        ('Execution', {
            'fields': (
                'engine_used', 'status', 'execution_time_ms', 'duration_seconds',
                'rows_returned', 'bytes_processed'
            )
        }),
        ('Results & Caching', {
            'fields': (
                'cache_key', 'cached_result', 'formatted_result_metadata'
            )
        }),
        ('Errors', {
            'fields': ('error_message',),
            'classes': ('collapse',)
        })
    )

    def execution_time_display(self, obj):
        """Display execution time in a readable format."""
        if obj.execution_time_ms:
            return f"{obj.execution_time_ms}ms"
        return "-"
    execution_time_display.short_description = "Execution Time"

    def formatted_logical_plan(self, obj):
        """Display formatted logical plan."""
        if obj.logical_plan:
            formatted = json.dumps(obj.logical_plan, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_logical_plan.short_description = "Logical Plan"

    def formatted_result_metadata(self, obj):
        """Display formatted result metadata."""
        if obj.result_metadata:
            formatted = json.dumps(obj.result_metadata, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_result_metadata.short_description = "Result Metadata"


@admin.register(QueryCache)
class QueryCacheAdmin(admin.ModelAdmin):
    """Admin interface for query cache."""
    list_display = [
        'cache_key', 'hit_count', 'size_display', 'created_at',
        'expires_at', 'last_accessed'
    ]
    list_filter = ['created_at', 'expires_at', 'last_accessed']
    search_fields = ['cache_key', 'logical_plan_hash']
    readonly_fields = [
        'cache_key', 'created_at', 'last_accessed', 'hit_count',
        'formatted_result_data', 'formatted_result_metadata'
    ]
    
    fieldsets = (
        ('Cache Information', {
            'fields': (
                'cache_key', 'logical_plan_hash', 'user_permissions_hash',
                'created_at', 'expires_at', 'last_accessed'
            )
        }),
        ('Usage Statistics', {
            'fields': ('hit_count', 'size_bytes')
        }),
        ('Cached Data', {
            'fields': ('formatted_result_data', 'formatted_result_metadata'),
            'classes': ('collapse',)
        })
    )

    def size_display(self, obj):
        """Display cache size in human readable format."""
        if obj.size_bytes < 1024:
            return f"{obj.size_bytes} B"
        elif obj.size_bytes < 1024 * 1024:
            return f"{obj.size_bytes / 1024:.1f} KB"
        else:
            return f"{obj.size_bytes / (1024 * 1024):.1f} MB"
    size_display.short_description = "Size"

    def formatted_result_data(self, obj):
        """Display formatted result data."""
        if obj.result_data:
            # Show only first few rows to avoid overwhelming the admin
            data = obj.result_data
            if isinstance(data, list) and len(data) > 5:
                data = data[:5] + [{"...": f"and {len(obj.result_data) - 5} more rows"}]
            formatted = json.dumps(data, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_result_data.short_description = "Result Data (Preview)"

    def formatted_result_metadata(self, obj):
        """Display formatted result metadata."""
        if obj.result_metadata:
            formatted = json.dumps(obj.result_metadata, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_result_metadata.short_description = "Result Metadata"


@admin.register(EngineConnection)
class EngineConnectionAdmin(admin.ModelAdmin):
    """Admin interface for engine connections."""
    list_display = [
        'name', 'engine_type', 'is_active', 'last_test_result',
        'last_tested', 'average_response_time_display', 'total_queries_executed'
    ]
    list_filter = ['engine_type', 'is_active', 'last_test_result']
    search_fields = ['name']
    readonly_fields = [
        'created_at', 'updated_at', 'total_queries_executed',
        'average_response_time_ms'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'engine_type', 'is_active')
        }),
        ('Connection Configuration', {
            'fields': ('connection_string',),
            'description': 'Connection configuration (sensitive data should be encrypted)'
        }),
        ('Status & Testing', {
            'fields': (
                'last_tested', 'last_test_result', 'last_error'
            )
        }),
        ('Performance Metrics', {
            'fields': (
                'average_response_time_ms', 'total_queries_executed'
            )
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

    def average_response_time_display(self, obj):
        """Display average response time in readable format."""
        if obj.average_response_time_ms:
            return f"{obj.average_response_time_ms:.1f}ms"
        return "-"
    average_response_time_display.short_description = "Avg Response Time"


@admin.register(QueryTemplate)
class QueryTemplateAdmin(admin.ModelAdmin):
    """Admin interface for query templates."""
    list_display = [
        'name', 'category', 'usage_count', 'is_validated',
        'created_by', 'created_at'
    ]
    list_filter = ['category', 'is_validated', 'created_at']
    search_fields = ['name', 'description', 'tags']
    readonly_fields = ['id', 'usage_count', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'description', 'category')
        }),
        ('Template Definition', {
            'fields': ('template_sql', 'parameters')
        }),
        ('Categorization', {
            'fields': ('tags',)
        }),
        ('Validation', {
            'fields': ('is_validated', 'validation_notes')
        }),
        ('Usage & Metadata', {
            'fields': (
                'usage_count', 'created_by', 'created_at', 'updated_at'
            )
        })
    )

    def get_queryset(self, request):
        """Optimize queryset with select_related."""
        return super().get_queryset(request).select_related('created_by')


class QueryPerformanceMetricInline(admin.StackedInline):
    """Inline admin for query performance metrics."""
    model = QueryPerformanceMetric
    readonly_fields = ['total_time_ms', 'cost_accuracy']
    extra = 0


# Update QueryExecutionAdmin to include performance metrics inline
QueryExecutionAdmin.inlines = [QueryPerformanceMetricInline]


@admin.register(QueryPerformanceMetric)
class QueryPerformanceMetricAdmin(admin.ModelAdmin):
    """Admin interface for query performance metrics."""
    list_display = [
        'query_execution', 'total_time_display', 'memory_usage_mb',
        'rows_scanned', 'join_count', 'cost_accuracy_display'
    ]
    list_filter = ['query_execution__engine_used', 'query_execution__status']
    readonly_fields = ['total_time_ms', 'cost_accuracy']
    
    fieldsets = (
        ('Query Reference', {
            'fields': ('query_execution',)
        }),
        ('Timing Breakdown', {
            'fields': (
                'parsing_time_ms', 'planning_time_ms', 'execution_time_ms',
                'result_serialization_time_ms', 'total_time_ms'
            )
        }),
        ('Resource Usage', {
            'fields': ('memory_usage_mb', 'cpu_usage_percent')
        }),
        ('Data Processing', {
            'fields': (
                'rows_scanned', 'rows_filtered', 'bytes_scanned'
            )
        }),
        ('Query Complexity', {
            'fields': ('join_count', 'filter_count', 'aggregation_count')
        }),
        ('Cost Analysis', {
            'fields': ('estimated_cost', 'actual_cost', 'cost_accuracy')
        })
    )

    def total_time_display(self, obj):
        """Display total time in readable format."""
        return f"{obj.total_time_ms:.1f}ms"
    total_time_display.short_description = "Total Time"

    def cost_accuracy_display(self, obj):
        """Display cost accuracy as percentage."""
        accuracy = obj.cost_accuracy
        if accuracy:
            return f"{accuracy * 100:.1f}%"
        return "-"
    cost_accuracy_display.short_description = "Cost Accuracy"