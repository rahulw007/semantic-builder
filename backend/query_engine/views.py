"""
Django REST Framework views for the query engine API.
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone

from .serializers import (
    QueryRequestSerializer, LogicalPlanSerializer, QueryResultSerializer,
    ExecutionStatsSerializer, EngineInfoSerializer, QueryPlanRequestSerializer,
    QueryValidationSerializer, CacheInfoSerializer
)
from .cache_service import query_cache, catalog_cache
from .cache_signals import cache_invalidation_requested
from .result_delivery import result_delivery_service
from .api_generator import api_generator, DynamicModelViewSet


class QueryEngineViewSet(viewsets.ViewSet):
    """ViewSet for query engine operations."""
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'])
    def execute(self, request):
        """Execute a query against the semantic layer."""
        serializer = QueryRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        query_data = serializer.validated_data
        
        # Get output format and delivery options
        format_type = request.data.get('format', 'json')
        page = request.data.get('page')
        page_size = request.data.get('page_size')
        stream = request.data.get('stream', False)
        
        # Mock query result - in real implementation, this would use the query engine
        from .query_models import QueryResult, ResultMetadata, ExecutionStats, CacheInfo
        
        mock_query_result = QueryResult(
            data=[
                {'metric_name': 'total_sales', 'value': 150000, 'period': '2024-01'},
                {'metric_name': 'total_sales', 'value': 175000, 'period': '2024-02'},
                {'metric_name': 'total_sales', 'value': 200000, 'period': '2024-03'}
            ],
            metadata=ResultMetadata(
                columns=[],
                row_count=3,
                execution_time=0.245,
                engine=query_data.get('engine', 'snowflake')
            ),
            execution_stats=ExecutionStats(
                query_time=0.245,
                planning_time=0.045,
                execution_time=0.200,
                rows_processed=3,
                bytes_processed=1024
            ),
            cache_info=CacheInfo(
                cached=False,
                cache_key=None,
                cache_hit=False
            )
        )
        
        # Use result delivery service
        return result_delivery_service.deliver_result(
            mock_query_result,
            format_type=format_type,
            page=page,
            page_size=page_size,
            stream=stream
        )

    @action(detail=False, methods=['post'])
    def plan(self, request):
        """Generate a logical query plan."""
        serializer = QueryPlanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Placeholder implementation - will be completed in later tasks
        plan_data = serializer.validated_data
        
        # Mock logical plan response
        logical_plan = {
            'operations': [
                {'type': 'scan', 'table': 'sales_fact'},
                {'type': 'join', 'table': 'date_dim', 'on': 'date_key'},
                {'type': 'aggregate', 'function': 'sum', 'column': 'amount'}
            ],
            'data_sources': ['sales_fact', 'date_dim'],
            'filters': plan_data.get('filters', []),
            'aggregations': [
                {'function': 'sum', 'column': 'amount', 'alias': 'total_sales'}
            ],
            'joins': [
                {'type': 'inner', 'left': 'sales_fact', 'right': 'date_dim', 'on': 'date_key'}
            ],
            'estimated_cost': 1250.5
        }
        
        plan_serializer = LogicalPlanSerializer(logical_plan)
        return Response(plan_serializer.data)

    @action(detail=False, methods=['get'])
    def engines(self, request):
        """List available database engines."""
        engines_info = [
            {
                'name': 'snowflake',
                'type': 'cloud_warehouse',
                'version': '8.0',
                'capabilities': ['sql', 'analytics', 'streaming'],
                'connection_status': 'connected',
                'last_tested': timezone.now()
            },
            {
                'name': 'duckdb',
                'type': 'embedded_analytics',
                'version': '0.9.2',
                'capabilities': ['sql', 'analytics', 'parquet'],
                'connection_status': 'available',
                'last_tested': timezone.now()
            },
            {
                'name': 'bigquery',
                'type': 'cloud_warehouse',
                'version': 'latest',
                'capabilities': ['sql', 'analytics', 'ml'],
                'connection_status': 'configured',
                'last_tested': None
            }
        ]
        
        serializer = EngineInfoSerializer(engines_info, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def validate(self, request):
        """Validate a query before execution."""
        serializer = QueryRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Placeholder validation logic
        query_data = serializer.validated_data
        
        # Mock validation response
        validation_result = {
            'valid': True,
            'errors': [],
            'warnings': ['Query may return large result set'],
            'suggestions': ['Consider adding a LIMIT clause']
        }
        
        validation_serializer = QueryValidationSerializer(validation_result)
        return Response(validation_serializer.data)

    @action(detail=False, methods=['get'])
    def cache_stats(self, request):
        """Get cache statistics."""
        try:
            stats = query_cache.get_cache_stats()
            return Response({
                'success': True,
                'stats': stats
            })
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['delete'])
    def clear_cache(self, request):
        """Clear query result cache."""
        try:
            cache_key = request.query_params.get('cache_key')
            cache_type = request.query_params.get('type', 'query')
            
            if cache_key:
                # Clear specific cache entry
                invalidated_count = query_cache.invalidate_cache(cache_key=cache_key)
                return Response({
                    'message': f'Cache entry {cache_key} cleared',
                    'success': True,
                    'invalidated_count': invalidated_count
                })
            elif cache_type == 'catalog':
                # Clear catalog cache
                catalog_cache.invalidate_catalog_cache()
                return Response({
                    'message': 'Catalog cache cleared',
                    'success': True
                })
            elif cache_type == 'all':
                # Clear all cache using signal
                cache_invalidation_requested.send(
                    sender=self.__class__,
                    cache_type='all'
                )
                return Response({
                    'message': 'All cache entries cleared',
                    'success': True
                })
            else:
                # Clear expired cache entries
                cleared_count = query_cache.clear_expired_cache()
                return Response({
                    'message': f'Cleared {cleared_count} expired cache entries',
                    'success': True,
                    'cleared_count': cleared_count
                })
                
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def invalidate_cache(self, request):
        """Manually invalidate cache entries."""
        try:
            cache_type = request.data.get('type', 'query')
            cache_key = request.data.get('cache_key')
            
            # Send cache invalidation signal
            cache_invalidation_requested.send(
                sender=self.__class__,
                cache_type=cache_type,
                cache_key=cache_key
            )
            
            return Response({
                'message': f'Cache invalidation requested for type: {cache_type}',
                'success': True
            })
            
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['get'])
    def export_formats(self, request):
        """Get supported export formats."""
        try:
            formats = result_delivery_service.get_supported_formats()
            return Response({
                'supported_formats': formats,
                'format_descriptions': {
                    'json': 'JavaScript Object Notation - structured data format',
                    'csv': 'Comma Separated Values - spreadsheet compatible',
                    'excel': 'Microsoft Excel format (.xlsx)',
                    'parquet': 'Apache Parquet - columnar storage format'
                }
            })
        except Exception as e:
            return Response({
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def register_model_api(self, request):
        """Register a semantic model for automatic API generation."""
        try:
            model_name = request.data.get('model_name')
            model_definition = request.data.get('model_definition')
            
            if not model_name or not model_definition:
                return Response({
                    'error': 'model_name and model_definition are required'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Register the model with API generator
            api_generator.register_model(model_name, model_definition)
            
            # Get generated endpoints
            endpoints = api_generator.get_model_endpoints(model_name)
            
            return Response({
                'message': f'Model API registered: {model_name}',
                'endpoints': [
                    {
                        'name': ep.name,
                        'path': ep.path,
                        'methods': ep.methods,
                        'description': ep.description
                    }
                    for ep in endpoints
                ]
            })
            
        except Exception as e:
            return Response({
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def model_apis(self, request):
        """List all registered model APIs."""
        try:
            all_endpoints = api_generator.get_all_endpoints()
            
            return Response({
                'registered_models': list(all_endpoints.keys()),
                'total_endpoints': sum(len(endpoints) for endpoints in all_endpoints.values()),
                'endpoints_by_model': {
                    model: [
                        {
                            'name': ep.name,
                            'path': ep.path,
                            'methods': ep.methods,
                            'description': ep.description
                        }
                        for ep in endpoints
                    ]
                    for model, endpoints in all_endpoints.items()
                }
            })
            
        except Exception as e:
            return Response({
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def openapi_spec(self, request):
        """Generate OpenAPI specification for all model APIs."""
        try:
            spec = api_generator.generate_openapi_spec()
            return Response(spec)
            
        except Exception as e:
            return Response({
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)