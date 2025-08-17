"""
Django admin configuration for AI service models.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
import json

from .models import (
    ConversationSession, ConversationMessage, AIModelUsage,
    EntityRecognitionResult, JoinSuggestionHistory,
    MetricGenerationHistory, AIServiceHealth, LearningFeedback
)


class ConversationMessageInline(admin.TabularInline):
    """Inline admin for conversation messages."""
    model = ConversationMessage
    readonly_fields = ['created_at', 'processing_time_ms']
    extra = 0
    fields = ['role', 'content', 'interpretation_confidence', 'created_at']


@admin.register(ConversationSession)
class ConversationSessionAdmin(admin.ModelAdmin):
    """Admin interface for conversation sessions."""
    list_display = [
        'id', 'user', 'session_name', 'is_active',
        'message_count', 'created_at', 'last_interaction'
    ]
    list_filter = ['is_active', 'created_at', 'last_interaction']
    search_fields = ['user__username', 'session_name', 'context_summary']
    readonly_fields = ['id', 'created_at', 'updated_at', 'message_count']
    inlines = [ConversationMessageInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'user', 'session_name', 'is_active')
        }),
        ('Context', {
            'fields': ('context_summary',)
        }),
        ('Statistics', {
            'fields': ('message_count',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'last_interaction')
        })
    )

    def message_count(self, obj):
        """Count messages in this session."""
        return obj.messages.count()
    message_count.short_description = "Messages"

    def get_queryset(self, request):
        """Optimize queryset with select_related."""
        return super().get_queryset(request).select_related('user')


class EntityRecognitionResultInline(admin.TabularInline):
    """Inline admin for entity recognition results."""
    model = EntityRecognitionResult
    readonly_fields = ['confidence_score', 'catalog_match']
    extra = 0


@admin.register(ConversationMessage)
class ConversationMessageAdmin(admin.ModelAdmin):
    """Admin interface for conversation messages."""
    list_display = [
        'id', 'session', 'role', 'content_preview',
        'interpretation_confidence', 'created_at'
    ]
    list_filter = ['role', 'created_at', 'model_used']
    search_fields = ['content', 'generated_sql']
    readonly_fields = [
        'id', 'created_at', 'processing_time_ms',
        'formatted_entities', 'formatted_sql'
    ]
    inlines = [EntityRecognitionResultInline]
    
    fieldsets = (
        ('Message Details', {
            'fields': ('id', 'session', 'role', 'content', 'created_at')
        }),
        ('AI Processing', {
            'fields': (
                'interpretation_confidence', 'formatted_entities',
                'formatted_sql', 'processing_time_ms', 'model_used'
            )
        })
    )

    def content_preview(self, obj):
        """Show preview of message content."""
        return obj.content[:100] + "..." if len(obj.content) > 100 else obj.content
    content_preview.short_description = "Content"

    def formatted_entities(self, obj):
        """Display formatted recognized entities."""
        if obj.recognized_entities:
            formatted = json.dumps(obj.recognized_entities, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_entities.short_description = "Recognized Entities"

    def formatted_sql(self, obj):
        """Display formatted generated SQL."""
        if obj.generated_sql:
            return format_html('<pre><code>{}</code></pre>', obj.generated_sql)
        return "-"
    formatted_sql.short_description = "Generated SQL"


@admin.register(AIModelUsage)
class AIModelUsageAdmin(admin.ModelAdmin):
    """Admin interface for AI model usage tracking."""
    list_display = [
        'id', 'user', 'model_name', 'operation_type',
        'total_tokens', 'processing_time_ms', 'estimated_cost',
        'confidence_score', 'user_feedback', 'created_at'
    ]
    list_filter = [
        'model_name', 'operation_type', 'user_feedback', 'created_at'
    ]
    search_fields = ['user__username', 'model_name']
    readonly_fields = ['id', 'total_tokens', 'created_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'user', 'model_name', 'operation_type', 'created_at')
        }),
        ('Usage Metrics', {
            'fields': (
                'input_tokens', 'output_tokens', 'total_tokens',
                'processing_time_ms', 'estimated_cost'
            )
        }),
        ('Quality & Feedback', {
            'fields': ('confidence_score', 'user_feedback')
        })
    )

    def get_queryset(self, request):
        """Optimize queryset with select_related."""
        return super().get_queryset(request).select_related('user')


@admin.register(EntityRecognitionResult)
class EntityRecognitionResultAdmin(admin.ModelAdmin):
    """Admin interface for entity recognition results."""
    list_display = [
        'entity_text', 'entity_type', 'confidence_score',
        'catalog_match', 'user_confirmed', 'message'
    ]
    list_filter = [
        'entity_type', 'catalog_match', 'user_confirmed'
    ]
    search_fields = ['entity_text', 'resolved_reference']
    readonly_fields = ['message']
    
    fieldsets = (
        ('Entity Information', {
            'fields': (
                'message', 'entity_text', 'entity_type',
                'start_position', 'end_position'
            )
        }),
        ('Recognition Results', {
            'fields': (
                'confidence_score', 'resolved_reference', 'catalog_match'
            )
        }),
        ('User Validation', {
            'fields': ('user_confirmed', 'correction_provided')
        })
    )


@admin.register(JoinSuggestionHistory)
class JoinSuggestionHistoryAdmin(admin.ModelAdmin):
    """Admin interface for join suggestion history."""
    list_display = [
        'id', 'user', 'source_table', 'target_table',
        'join_type', 'confidence_score', 'user_accepted', 'created_at'
    ]
    list_filter = ['join_type', 'user_accepted', 'created_at']
    search_fields = ['source_table', 'target_table', 'reasoning']
    readonly_fields = [
        'id', 'created_at', 'formatted_join_keys',
        'formatted_modifications'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': (
                'id', 'user', 'source_table', 'target_table', 'created_at'
            )
        }),
        ('Suggestion Details', {
            'fields': (
                'formatted_join_keys', 'join_type', 'confidence_score', 'reasoning'
            )
        }),
        ('User Feedback', {
            'fields': (
                'user_accepted', 'formatted_modifications', 'feedback_notes'
            )
        })
    )

    def formatted_join_keys(self, obj):
        """Display formatted join keys."""
        if obj.suggested_join_keys:
            formatted = json.dumps(obj.suggested_join_keys, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_join_keys.short_description = "Suggested Join Keys"

    def formatted_modifications(self, obj):
        """Display formatted user modifications."""
        if obj.user_modifications:
            formatted = json.dumps(obj.user_modifications, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_modifications.short_description = "User Modifications"


@admin.register(MetricGenerationHistory)
class MetricGenerationHistoryAdmin(admin.ModelAdmin):
    """Admin interface for metric generation history."""
    list_display = [
        'id', 'user', 'generated_name', 'confidence_score',
        'user_accepted', 'final_metric_id', 'created_at'
    ]
    list_filter = ['user_accepted', 'generated_data_type', 'created_at']
    search_fields = [
        'user_description', 'generated_name', 'generated_description'
    ]
    readonly_fields = [
        'id', 'created_at', 'formatted_dimensions',
        'formatted_modifications', 'formatted_validation_errors'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'user', 'created_at')
        }),
        ('User Input', {
            'fields': ('user_description', 'business_context')
        }),
        ('Generated Output', {
            'fields': (
                'generated_name', 'generated_description', 'generated_formula',
                'generated_data_type', 'formatted_dimensions'
            )
        }),
        ('AI Metadata', {
            'fields': ('confidence_score', 'model_used')
        }),
        ('User Feedback', {
            'fields': (
                'user_accepted', 'final_metric_id', 'formatted_modifications',
                'formatted_validation_errors'
            )
        })
    )

    def formatted_dimensions(self, obj):
        """Display formatted suggested dimensions."""
        if obj.suggested_dimensions:
            formatted = json.dumps(obj.suggested_dimensions, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_dimensions.short_description = "Suggested Dimensions"

    def formatted_modifications(self, obj):
        """Display formatted user modifications."""
        if obj.user_modifications:
            formatted = json.dumps(obj.user_modifications, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_modifications.short_description = "User Modifications"

    def formatted_validation_errors(self, obj):
        """Display formatted validation errors."""
        if obj.validation_errors:
            formatted = json.dumps(obj.validation_errors, indent=2)
            return format_html('<pre>{}</pre>', formatted)
        return "-"
    formatted_validation_errors.short_description = "Validation Errors"


@admin.register(AIServiceHealth)
class AIServiceHealthAdmin(admin.ModelAdmin):
    """Admin interface for AI service health monitoring."""
    list_display = [
        'timestamp', 'service_available', 'model_name',
        'average_response_time_ms', 'error_rate_display',
        'average_confidence_score'
    ]
    list_filter = ['service_available', 'model_name', 'timestamp']
    readonly_fields = ['timestamp']
    
    fieldsets = (
        ('Service Status', {
            'fields': ('timestamp', 'service_available', 'model_name')
        }),
        ('Performance Metrics', {
            'fields': (
                'average_response_time_ms', 'requests_per_minute', 'error_rate'
            )
        }),
        ('Resource Usage', {
            'fields': ('memory_usage_mb', 'cpu_usage_percent')
        }),
        ('Quality Metrics', {
            'fields': ('average_confidence_score', 'user_satisfaction_rate')
        })
    )

    def error_rate_display(self, obj):
        """Display error rate as percentage."""
        return f"{obj.error_rate * 100:.2f}%"
    error_rate_display.short_description = "Error Rate"


@admin.register(LearningFeedback)
class LearningFeedbackAdmin(admin.ModelAdmin):
    """Admin interface for learning feedback."""
    list_display = [
        'id', 'user', 'operation_type', 'rating',
        'feedback_category', 'processed', 'created_at'
    ]
    list_filter = [
        'operation_type', 'rating', 'feedback_category', 'processed', 'created_at'
    ]
    search_fields = [
        'user__username', 'feedback_text', 'suggested_improvement'
    ]
    readonly_fields = ['id', 'created_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'user', 'operation_type', 'created_at')
        }),
        ('Context', {
            'fields': ('original_input', 'ai_output')
        }),
        ('Feedback', {
            'fields': (
                'rating', 'feedback_text', 'suggested_improvement',
                'feedback_category'
            )
        }),
        ('Processing', {
            'fields': ('processed', 'processing_notes')
        })
    )

    def get_queryset(self, request):
        """Optimize queryset with select_related."""
        return super().get_queryset(request).select_related('user')