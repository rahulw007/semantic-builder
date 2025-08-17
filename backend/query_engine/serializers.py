"""
Django REST Framework serializers for the query engine API.
"""

from rest_framework import serializers


class QueryRequestSerializer(serializers.Serializer):
    """Serializer for query execution requests."""
    query_type = serializers.ChoiceField(
        choices=['natural_language', 'structured', 'sql'],
        default='natural_language'
    )
    content = serializers.CharField()
    engine = serializers.ChoiceField(
        choices=['snowflake', 'duckdb', 'bigquery'],
        required=False
    )
    context = serializers.DictField(required=False, default=dict)
    cache = serializers.BooleanField(default=True)


class LogicalPlanSerializer(serializers.Serializer):
    """Serializer for logical query plans."""
    operations = serializers.ListField(child=serializers.DictField())
    data_sources = serializers.ListField(child=serializers.CharField())
    filters = serializers.ListField(child=serializers.DictField(), required=False)
    aggregations = serializers.ListField(child=serializers.DictField(), required=False)
    joins = serializers.ListField(child=serializers.DictField(), required=False)
    estimated_cost = serializers.FloatField(required=False)


class QueryResultSerializer(serializers.Serializer):
    """Serializer for query execution results."""
    data = serializers.ListField(child=serializers.DictField())
    metadata = serializers.DictField()
    execution_stats = serializers.DictField()
    cache_info = serializers.DictField(required=False)
    sql_query = serializers.CharField(required=False)


class ExecutionStatsSerializer(serializers.Serializer):
    """Serializer for query execution statistics."""
    execution_time_ms = serializers.IntegerField()
    rows_returned = serializers.IntegerField()
    bytes_processed = serializers.IntegerField(required=False)
    engine_used = serializers.CharField()
    cached = serializers.BooleanField(default=False)


class EngineInfoSerializer(serializers.Serializer):
    """Serializer for database engine information."""
    name = serializers.CharField()
    type = serializers.CharField()
    version = serializers.CharField(required=False)
    capabilities = serializers.ListField(child=serializers.CharField())
    connection_status = serializers.CharField()
    last_tested = serializers.DateTimeField(required=False)


class QueryPlanRequestSerializer(serializers.Serializer):
    """Serializer for query planning requests."""
    metrics = serializers.ListField(child=serializers.CharField())
    dimensions = serializers.ListField(child=serializers.CharField(), required=False)
    filters = serializers.ListField(child=serializers.DictField(), required=False)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=10000)
    engine_preference = serializers.CharField(required=False)


class QueryValidationSerializer(serializers.Serializer):
    """Serializer for query validation results."""
    valid = serializers.BooleanField()
    errors = serializers.ListField(child=serializers.CharField(), required=False)
    warnings = serializers.ListField(child=serializers.CharField(), required=False)
    suggestions = serializers.ListField(child=serializers.CharField(), required=False)


class CacheInfoSerializer(serializers.Serializer):
    """Serializer for cache information."""
    cache_key = serializers.CharField()
    cached_at = serializers.DateTimeField()
    expires_at = serializers.DateTimeField()
    hit_count = serializers.IntegerField(default=0)
    size_bytes = serializers.IntegerField(required=False)