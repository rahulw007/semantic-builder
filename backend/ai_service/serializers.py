"""
Django REST Framework serializers for the AI service API.
"""

from rest_framework import serializers


class NaturalLanguageQuerySerializer(serializers.Serializer):
    """Serializer for natural language query interpretation requests."""
    query = serializers.CharField(max_length=1000)
    context = serializers.DictField(required=False, default=dict)
    conversation_history = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        default=list
    )


class QueryInterpretationSerializer(serializers.Serializer):
    """Serializer for query interpretation results."""
    interpreted_query = serializers.CharField()
    confidence_score = serializers.FloatField(min_value=0.0, max_value=1.0)
    recognized_entities = serializers.ListField(child=serializers.DictField())
    suggested_metrics = serializers.ListField(child=serializers.CharField())
    suggested_dimensions = serializers.ListField(child=serializers.CharField())
    sql_preview = serializers.CharField(required=False)
    clarification_needed = serializers.BooleanField(default=False)
    clarification_questions = serializers.ListField(
        child=serializers.CharField(),
        required=False
    )


class JoinSuggestionRequestSerializer(serializers.Serializer):
    """Serializer for join suggestion requests."""
    tables = serializers.ListField(child=serializers.CharField(), min_length=2)
    context = serializers.DictField(required=False, default=dict)


class JoinSuggestionSerializer(serializers.Serializer):
    """Serializer for join suggestions."""
    source_table = serializers.CharField()
    target_table = serializers.CharField()
    suggested_joins = serializers.ListField(child=serializers.DictField())
    confidence_score = serializers.FloatField(min_value=0.0, max_value=1.0)
    reasoning = serializers.CharField()


class MetricGenerationRequestSerializer(serializers.Serializer):
    """Serializer for metric generation requests."""
    description = serializers.CharField(max_length=1000)
    business_context = serializers.CharField(required=False)
    data_sources = serializers.ListField(child=serializers.CharField(), required=False)
    expected_data_type = serializers.ChoiceField(
        choices=['string', 'integer', 'float', 'boolean', 'date', 'datetime', 'timestamp'],
        required=False
    )


class GeneratedMetricSerializer(serializers.Serializer):
    """Serializer for AI-generated metric definitions."""
    name = serializers.CharField()
    description = serializers.CharField()
    formula = serializers.CharField()
    data_type = serializers.CharField()
    suggested_dimensions = serializers.ListField(child=serializers.CharField())
    business_context = serializers.CharField(required=False)
    confidence_score = serializers.FloatField(min_value=0.0, max_value=1.0)
    yaml_specification = serializers.CharField()


class ResultExplanationRequestSerializer(serializers.Serializer):
    """Serializer for result explanation requests."""
    query_results = serializers.ListField(child=serializers.DictField())
    query_context = serializers.DictField()
    explanation_type = serializers.ChoiceField(
        choices=['summary', 'detailed', 'insights'],
        default='summary'
    )


class ResultExplanationSerializer(serializers.Serializer):
    """Serializer for query result explanations."""
    explanation = serializers.CharField()
    key_insights = serializers.ListField(child=serializers.CharField())
    data_quality_notes = serializers.ListField(child=serializers.CharField(), required=False)
    suggested_follow_ups = serializers.ListField(child=serializers.CharField(), required=False)


class CodeGenerationRequestSerializer(serializers.Serializer):
    """Serializer for code generation requests."""
    description = serializers.CharField(max_length=1000)
    code_type = serializers.ChoiceField(
        choices=['sql', 'dbt_model', 'python_transformation'],
        default='sql'
    )
    target_engine = serializers.ChoiceField(
        choices=['snowflake', 'duckdb', 'bigquery'],
        required=False
    )
    context = serializers.DictField(required=False, default=dict)


class GeneratedCodeSerializer(serializers.Serializer):
    """Serializer for AI-generated code."""
    code = serializers.CharField()
    code_type = serializers.CharField()
    explanation = serializers.CharField()
    dependencies = serializers.ListField(child=serializers.CharField(), required=False)
    test_cases = serializers.ListField(child=serializers.DictField(), required=False)
    confidence_score = serializers.FloatField(min_value=0.0, max_value=1.0)


class AIServiceHealthSerializer(serializers.Serializer):
    """Serializer for AI service health status."""
    service_status = serializers.CharField()
    model_name = serializers.CharField()
    last_request_time = serializers.DateTimeField(required=False)
    average_response_time_ms = serializers.FloatField(required=False)
    requests_today = serializers.IntegerField(default=0)
    error_rate = serializers.FloatField(default=0.0)


class ConversationContextSerializer(serializers.Serializer):
    """Serializer for conversation context management."""
    session_id = serializers.CharField()
    messages = serializers.ListField(child=serializers.DictField())
    context_summary = serializers.CharField(required=False)
    active_entities = serializers.ListField(child=serializers.DictField(), required=False)


class EntityRecognitionSerializer(serializers.Serializer):
    """Serializer for recognized entities in natural language queries."""
    entity_type = serializers.ChoiceField(
        choices=['metric', 'dimension', 'table', 'filter', 'aggregation', 'time_period']
    )
    entity_name = serializers.CharField()
    confidence_score = serializers.FloatField(min_value=0.0, max_value=1.0)
    start_position = serializers.IntegerField()
    end_position = serializers.IntegerField()
    resolved_reference = serializers.CharField(required=False)


class RelationshipAnalysisRequestSerializer(serializers.Serializer):
    """Serializer for relationship analysis requests."""
    tables = serializers.ListField(child=serializers.CharField(), min_length=2)


class JoinAnalysisSerializer(serializers.Serializer):
    """Serializer for detailed join analysis results."""
    source_table = serializers.CharField()
    target_table = serializers.CharField()
    join_keys = serializers.ListField(child=serializers.DictField())
    join_type = serializers.CharField()
    confidence = serializers.FloatField(min_value=0.0, max_value=1.0)
    reasoning = serializers.CharField()
    sql_example = serializers.CharField()


class SQLGenerationRequestSerializer(serializers.Serializer):
    """Serializer for SQL generation requests."""
    description = serializers.CharField(max_length=1000)
    target_engine = serializers.ChoiceField(
        choices=['postgresql', 'snowflake', 'duckdb', 'bigquery'],
        default='postgresql'
    )
    context = serializers.DictField(required=False, default=dict)


class DBTModelGenerationRequestSerializer(serializers.Serializer):
    """Serializer for dbt model generation requests."""
    description = serializers.CharField(max_length=1000)
    source_tables = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list
    )


class GeneratedCodeResponseSerializer(serializers.Serializer):
    """Serializer for generated code responses."""
    code = serializers.CharField()
    code_type = serializers.CharField()
    explanation = serializers.CharField()
    dependencies = serializers.ListField(child=serializers.CharField())
    test_cases = serializers.ListField(child=serializers.DictField())
    confidence = serializers.FloatField(min_value=0.0, max_value=1.0)
    best_practices = serializers.ListField(child=serializers.CharField())


class MetricImprovementRequestSerializer(serializers.Serializer):
    """Serializer for metric improvement requests."""
    metric_name = serializers.CharField(max_length=255)


class MetricImprovementResponseSerializer(serializers.Serializer):
    """Serializer for metric improvement responses."""
    metric_name = serializers.CharField()
    suggestions = serializers.ListField(child=serializers.CharField())


class ComprehensiveMetricRequestSerializer(serializers.Serializer):
    """Serializer for comprehensive metric generation requests."""
    description = serializers.CharField(max_length=1000)
    business_context = serializers.CharField(required=False, default='')
    requirements = serializers.DictField(required=False, default=dict)


class ComprehensiveMetricResponseSerializer(serializers.Serializer):
    """Serializer for comprehensive metric generation responses."""
    name = serializers.CharField()
    description = serializers.CharField()
    formula = serializers.CharField()
    data_type = serializers.CharField()
    dimensions = serializers.ListField(child=serializers.CharField())
    business_context = serializers.CharField()
    yaml_specification = serializers.CharField()
    validation_notes = serializers.ListField(child=serializers.CharField())
    confidence = serializers.FloatField(min_value=0.0, max_value=1.0)