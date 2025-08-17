"""
Django models for the AI service.
These models provide database persistence for AI interactions and learning.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid
import json

User = get_user_model()


class ConversationSession(models.Model):
    """Track conversation sessions for context management."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_conversations')
    
    # Session details
    session_name = models.CharField(max_length=255, blank=True)
    context_summary = models.TextField(blank=True)
    
    # Status
    is_active = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_interaction = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-last_interaction']
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['last_interaction']),
        ]

    def __str__(self):
        return f"Conversation {self.id} - {self.user.username}"


class ConversationMessage(models.Model):
    """Individual messages within a conversation session."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        ConversationSession,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    
    # Message details
    role = models.CharField(
        max_length=20,
        choices=[
            ('user', 'User'),
            ('assistant', 'Assistant'),
            ('system', 'System')
        ]
    )
    content = models.TextField()
    
    # AI processing results
    interpretation_confidence = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    recognized_entities = models.JSONField(default=list, blank=True)
    generated_sql = models.TextField(blank=True)
    
    # Metadata
    processing_time_ms = models.IntegerField(null=True, blank=True)
    model_used = models.CharField(max_length=100, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['session', 'created_at']),
            models.Index(fields=['role']),
        ]

    def __str__(self):
        return f"{self.role}: {self.content[:50]}..."


class AIModelUsage(models.Model):
    """Track AI model usage for monitoring and billing."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_usage')
    
    # Model details
    model_name = models.CharField(max_length=100)
    operation_type = models.CharField(
        max_length=50,
        choices=[
            ('query_interpretation', 'Query Interpretation'),
            ('join_suggestion', 'Join Suggestion'),
            ('metric_generation', 'Metric Generation'),
            ('code_generation', 'Code Generation'),
            ('result_explanation', 'Result Explanation')
        ]
    )
    
    # Usage metrics
    input_tokens = models.IntegerField(validators=[MinValueValidator(0)])
    output_tokens = models.IntegerField(validators=[MinValueValidator(0)])
    processing_time_ms = models.IntegerField(validators=[MinValueValidator(0)])
    
    # Cost tracking
    estimated_cost = models.DecimalField(
        max_digits=10, decimal_places=6,
        null=True, blank=True
    )
    
    # Quality metrics
    confidence_score = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    user_feedback = models.CharField(
        max_length=20,
        choices=[
            ('helpful', 'Helpful'),
            ('partially_helpful', 'Partially Helpful'),
            ('not_helpful', 'Not Helpful')
        ],
        blank=True
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['model_name', 'operation_type']),
        ]

    def __str__(self):
        return f"{self.operation_type} - {self.model_name} ({self.created_at})"

    @property
    def total_tokens(self):
        """Calculate total tokens used."""
        return self.input_tokens + self.output_tokens


class EntityRecognitionResult(models.Model):
    """Store entity recognition results for learning and improvement."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    message = models.ForeignKey(
        ConversationMessage,
        on_delete=models.CASCADE,
        related_name='entity_recognitions'
    )
    
    # Entity details
    entity_text = models.CharField(max_length=255)
    entity_type = models.CharField(
        max_length=50,
        choices=[
            ('metric', 'Metric'),
            ('dimension', 'Dimension'),
            ('table', 'Table'),
            ('filter', 'Filter'),
            ('aggregation', 'Aggregation'),
            ('time_period', 'Time Period')
        ]
    )
    
    # Recognition details
    start_position = models.IntegerField(validators=[MinValueValidator(0)])
    end_position = models.IntegerField(validators=[MinValueValidator(0)])
    confidence_score = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    
    # Resolution
    resolved_reference = models.CharField(max_length=255, blank=True)
    catalog_match = models.BooleanField(default=False)
    
    # Validation
    user_confirmed = models.BooleanField(null=True, blank=True)
    correction_provided = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['start_position']
        indexes = [
            models.Index(fields=['entity_type', 'confidence_score']),
            models.Index(fields=['catalog_match']),
        ]

    def __str__(self):
        return f"{self.entity_type}: {self.entity_text}"


class JoinSuggestionHistory(models.Model):
    """Track join suggestions for learning and improvement."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='join_suggestions')
    
    # Tables involved
    source_table = models.CharField(max_length=255)
    target_table = models.CharField(max_length=255)
    
    # Suggestion details
    suggested_join_keys = models.JSONField(help_text="Suggested join key pairs")
    join_type = models.CharField(
        max_length=20,
        choices=[
            ('inner', 'Inner'),
            ('left', 'Left'),
            ('right', 'Right'),
            ('full', 'Full')
        ]
    )
    confidence_score = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    reasoning = models.TextField()
    
    # User feedback
    user_accepted = models.BooleanField(null=True, blank=True)
    user_modifications = models.JSONField(default=dict, blank=True)
    feedback_notes = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['source_table', 'target_table']),
            models.Index(fields=['user_accepted']),
        ]

    def __str__(self):
        return f"Join: {self.source_table} -> {self.target_table}"


class MetricGenerationHistory(models.Model):
    """Track AI-generated metrics for learning and validation."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='generated_metrics')
    
    # Input
    user_description = models.TextField()
    business_context = models.TextField(blank=True)
    
    # Generated output
    generated_name = models.CharField(max_length=255)
    generated_description = models.TextField()
    generated_formula = models.TextField()
    generated_data_type = models.CharField(max_length=50)
    suggested_dimensions = models.JSONField(default=list)
    
    # AI metadata
    confidence_score = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    model_used = models.CharField(max_length=100)
    
    # User feedback and validation
    user_accepted = models.BooleanField(null=True, blank=True)
    final_metric_id = models.UUIDField(null=True, blank=True)  # Reference to actual metric if created
    user_modifications = models.JSONField(default=dict, blank=True)
    validation_errors = models.JSONField(default=list, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'user_accepted']),
            models.Index(fields=['confidence_score']),
        ]

    def __str__(self):
        return f"Generated metric: {self.generated_name}"


class AIServiceHealth(models.Model):
    """Monitor AI service health and performance."""
    timestamp = models.DateTimeField(auto_now_add=True)
    
    # Service status
    service_available = models.BooleanField(default=True)
    model_name = models.CharField(max_length=100)
    
    # Performance metrics
    average_response_time_ms = models.FloatField(validators=[MinValueValidator(0)])
    requests_per_minute = models.FloatField(validators=[MinValueValidator(0)])
    error_rate = models.FloatField(
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    
    # Resource usage
    memory_usage_mb = models.FloatField(null=True, blank=True)
    cpu_usage_percent = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    
    # Quality metrics
    average_confidence_score = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )
    user_satisfaction_rate = models.FloatField(
        null=True, blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)]
    )

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['timestamp']),
            models.Index(fields=['service_available']),
        ]

    def __str__(self):
        return f"AI Health {self.timestamp} - {self.model_name}"


class LearningFeedback(models.Model):
    """Collect user feedback for AI model improvement."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ai_feedback')
    
    # Context
    operation_type = models.CharField(max_length=50)
    original_input = models.TextField()
    ai_output = models.TextField()
    
    # Feedback
    rating = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="1=Poor, 5=Excellent"
    )
    feedback_text = models.TextField(blank=True)
    suggested_improvement = models.TextField(blank=True)
    
    # Classification
    feedback_category = models.CharField(
        max_length=50,
        choices=[
            ('accuracy', 'Accuracy'),
            ('relevance', 'Relevance'),
            ('completeness', 'Completeness'),
            ('clarity', 'Clarity'),
            ('performance', 'Performance')
        ],
        blank=True
    )
    
    # Processing
    processed = models.BooleanField(default=False)
    processing_notes = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['operation_type', 'rating']),
            models.Index(fields=['processed']),
        ]

    def __str__(self):
        return f"Feedback: {self.operation_type} - Rating {self.rating}"