"""
Django REST Framework views for the catalog API.
"""

from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Count
from django.utils import timezone

from .models import (
    SourceTable, DimensionDefinition, MetricDefinition, 
    Relationship, CatalogVersion, AuditLog
)


class SourceTableViewSet(viewsets.ModelViewSet):
    """ViewSet for managing source tables."""
    queryset = SourceTable.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['database', 'schema']
    search_fields = ['name', 'description', 'database', 'schema']
    ordering_fields = ['name', 'created_at', 'updated_at']
    ordering = ['database', 'schema', 'name']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class DimensionDefinitionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing dimension definitions."""
    queryset = DimensionDefinition.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['data_type', 'source_table', 'hierarchy_level']
    search_fields = ['name', 'description', 'tags']
    ordering_fields = ['name', 'created_at', 'updated_at', 'hierarchy_level']
    ordering = ['name']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)

    @action(detail=False, methods=['get'])
    def by_source_table(self, request):
        """Get dimensions grouped by source table."""
        source_table_id = request.query_params.get('source_table_id')
        
        if source_table_id:
            dimensions = DimensionDefinition.objects.filter(source_table_id=source_table_id)
        else:
            dimensions = DimensionDefinition.objects.all()
        
        # Group by source table
        from collections import defaultdict
        grouped = defaultdict(list)
        
        for dimension in dimensions:
            from .serializers import DimensionDefinitionSerializer
            serializer = DimensionDefinitionSerializer(dimension)
            grouped[str(dimension.source_table)].append(serializer.data)
        
        return Response(dict(grouped))

    @action(detail=True, methods=['get'])
    def usage(self, request, pk=None):
        """Get metrics that use this dimension."""
        dimension = self.get_object()
        
        # Find metrics that reference this dimension
        metrics_using = MetricDefinition.objects.filter(
            dimensions__contains=[dimension.name]
        )
        
        usage_info = []
        for metric in metrics_using:
            usage_info.append({
                'id': str(metric.id),
                'name': metric.name,
                'description': metric.description,
                'owner': metric.owner
            })
        
        return Response({
            'dimension': dimension.name,
            'used_by_metrics': usage_info,
            'usage_count': len(usage_info)
        })


class MetricDefinitionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing metric definitions."""
    queryset = MetricDefinition.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['data_type', 'owner']
    search_fields = ['name', 'description', 'owner', 'tags', 'business_context']
    ordering_fields = ['name', 'created_at', 'updated_at']
    ordering = ['name']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)

    @action(detail=False, methods=['get'])
    def by_owner(self, request):
        """Get metrics grouped by owner."""
        from django.db.models import Count
        
        owners = MetricDefinition.objects.values('owner').annotate(
            count=Count('id')
        ).order_by('-count')
        
        result = {}
        for owner_data in owners:
            owner = owner_data['owner']
            metrics = MetricDefinition.objects.filter(owner=owner)
            from .serializers import MetricDefinitionSerializer
            serializer = MetricDefinitionSerializer(metrics, many=True)
            result[owner] = {
                'count': owner_data['count'],
                'metrics': serializer.data
            }
        
        return Response(result)

    @action(detail=False, methods=['get'])
    def by_tags(self, request):
        """Get metrics grouped by tags."""
        tag = request.query_params.get('tag')
        if tag:
            metrics = MetricDefinition.objects.filter(tags__contains=[tag])
        else:
            metrics = MetricDefinition.objects.all()
        
        from .serializers import MetricDefinitionSerializer
        serializer = MetricDefinitionSerializer(metrics, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def dependencies(self, request, pk=None):
        """Get metric dependencies (dimensions it uses)."""
        metric = self.get_object()
        dependencies = []
        
        for dim_name in metric.dimensions:
            try:
                dimension = DimensionDefinition.objects.get(name=dim_name)
                dependencies.append({
                    'type': 'dimension',
                    'id': str(dimension.id),
                    'name': dimension.name,
                    'description': dimension.description,
                    'source_table': str(dimension.source_table)
                })
            except DimensionDefinition.DoesNotExist:
                dependencies.append({
                    'type': 'dimension',
                    'name': dim_name,
                    'status': 'missing'
                })
        
        return Response({
            'metric': metric.name,
            'dependencies': dependencies
        })


class RelationshipViewSet(viewsets.ModelViewSet):
    """ViewSet for managing table relationships."""
    queryset = Relationship.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['type', 'source_table', 'target_table']
    search_fields = ['description']
    ordering_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class CatalogVersionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing catalog versions."""
    queryset = CatalogVersion.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['is_active']
    ordering_fields = ['version', 'created_at']
    ordering = ['-created_at']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user, updated_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for viewing audit logs (read-only)."""
    queryset = AuditLog.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['action', 'resource_type', 'user']
    ordering_fields = ['timestamp']
    ordering = ['-timestamp']


class SpecificationViewSet(viewsets.ViewSet):
    """ViewSet for specification parsing and validation operations."""
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'])
    def validate(self, request):
        """Validate a catalog specification."""
        from .spec_parser import SpecificationParser
        
        content = request.data.get('content', '')
        format_type = request.data.get('format', 'yaml')
        
        try:
            spec_dict = SpecificationParser.parse_and_validate(content, format_type)
            return Response({
                'valid': True,
                'message': 'Specification is valid',
                'parsed_spec': spec_dict
            })
        except Exception as e:
            return Response({
                'valid': False,
                'errors': [str(e)]
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def import_spec(self, request):
        """Import a catalog specification and create/update models."""
        from .spec_parser import SpecificationParser
        from .signals import CatalogVersionManager
        
        content = request.data.get('content', '')
        format_type = request.data.get('format', 'yaml')
        version_name = request.data.get('version', f'import_{timezone.now().strftime("%Y%m%d_%H%M%S")}')
        
        try:
            spec_dict = SpecificationParser.parse_and_validate(content, format_type)
            
            # Create a new catalog version
            version = CatalogVersionManager.create_version_from_current_state(
                version_name=version_name,
                description=f'Imported from {format_type} specification',
                user=request.user
            )
            
            return Response({
                'success': True,
                'message': f'Specification imported as version {version_name}',
                'version_id': str(version.id)
            })
        except Exception as e:
            return Response({
                'success': False,
                'errors': [str(e)]
            }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def export_current(self, request):
        """Export current catalog state as specification."""
        from .spec_parser import SpecificationParser
        from .signals import CatalogVersionManager
        
        format_type = request.query_params.get('format', 'yaml')
        
        try:
            # Create a temporary version to get current state
            temp_version = CatalogVersionManager.create_version_from_current_state(
                version_name='temp_export',
                description='Temporary export version',
                user=request.user
            )
            
            # Export in requested format
            if format_type.lower() == 'yaml':
                content = SpecificationParser.export_to_yaml(temp_version.specification)
            else:
                content = SpecificationParser.export_to_json(temp_version.specification)
            
            # Delete temporary version
            temp_version.delete()
            
            return Response({
                'content': content,
                'format': format_type
            })
        except Exception as e:
            return Response({
                'success': False,
                'errors': [str(e)]
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CatalogDiscoveryViewSet(viewsets.ViewSet):
    """ViewSet for catalog discovery and search operations."""
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Get catalog summary statistics."""
        summary_data = {
            'metrics_count': MetricDefinition.objects.count(),
            'dimensions_count': DimensionDefinition.objects.count(),
            'sources_count': SourceTable.objects.count(),
            'relationships_count': Relationship.objects.count(),
            'last_updated': timezone.now()
        }
        
        # Get the most recent update time
        latest_updates = []
        for model in [MetricDefinition, DimensionDefinition, SourceTable, Relationship]:
            latest = model.objects.order_by('-updated_at').first()
            if latest:
                latest_updates.append(latest.updated_at)
        
        if latest_updates:
            summary_data['last_updated'] = max(latest_updates)
        
        from .serializers import CatalogSummarySerializer
        serializer = CatalogSummarySerializer(summary_data)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def search(self, request):
        """Advanced search across all catalog resources."""
        from .serializers import SearchRequestSerializer
        
        serializer = SearchRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        query = serializer.validated_data['query']
        resource_types = serializer.validated_data['resource_types']
        tags = serializer.validated_data.get('tags', [])
        limit = serializer.validated_data['limit']
        
        results = []
        
        # Search metrics
        if 'metric' in resource_types:
            metrics_q = Q(name__icontains=query) | Q(description__icontains=query) | Q(business_context__icontains=query)
            if tags:
                metrics_q &= Q(tags__overlap=tags)
            
            metrics = MetricDefinition.objects.filter(metrics_q)[:limit//len(resource_types)]
            for metric in metrics:
                results.append({
                    'type': 'metric',
                    'id': str(metric.id),
                    'name': metric.name,
                    'description': metric.description,
                    'tags': metric.tags,
                    'owner': metric.owner,
                    'data_type': metric.data_type,
                    'created_at': metric.created_at,
                    'updated_at': metric.updated_at
                })
        
        # Search dimensions
        if 'dimension' in resource_types:
            dimensions_q = Q(name__icontains=query) | Q(description__icontains=query)
            if tags:
                dimensions_q &= Q(tags__overlap=tags)
            
            dimensions = DimensionDefinition.objects.filter(dimensions_q)[:limit//len(resource_types)]
            for dimension in dimensions:
                results.append({
                    'type': 'dimension',
                    'id': str(dimension.id),
                    'name': dimension.name,
                    'description': dimension.description,
                    'tags': dimension.tags,
                    'data_type': dimension.data_type,
                    'source_table': str(dimension.source_table),
                    'created_at': dimension.created_at,
                    'updated_at': dimension.updated_at
                })
        
        # Search sources
        if 'source' in resource_types:
            sources_q = Q(name__icontains=query) | Q(description__icontains=query) | Q(database__icontains=query) | Q(schema__icontains=query)
            
            sources = SourceTable.objects.filter(sources_q)[:limit//len(resource_types)]
            for source in sources:
                results.append({
                    'type': 'source',
                    'id': str(source.id),
                    'name': source.name,
                    'description': source.description,
                    'full_name': f"{source.database}.{source.schema}.{source.name}",
                    'database': source.database,
                    'schema': source.schema,
                    'created_at': source.created_at,
                    'updated_at': source.updated_at
                })
        
        return Response({
            'query': query,
            'results': results[:limit],
            'total_found': len(results)
        })

    @action(detail=False, methods=['get'])
    def lineage(self, request):
        """Get data lineage for a specific metric or dimension."""
        resource_type = request.query_params.get('type')
        resource_id = request.query_params.get('id')
        
        if not resource_type or not resource_id:
            return Response({
                'error': 'Both type and id parameters are required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        lineage = []
        
        try:
            if resource_type == 'metric':
                metric = MetricDefinition.objects.get(id=resource_id)
                lineage.append({
                    'type': 'metric',
                    'name': metric.name,
                    'description': metric.description,
                    'formula': metric.formula
                })
                
                # Add dimensions used by this metric
                for dim_name in metric.dimensions:
                    try:
                        dimension = DimensionDefinition.objects.get(name=dim_name)
                        lineage.append({
                            'type': 'dimension',
                            'name': dimension.name,
                            'description': dimension.description,
                            'source_table': str(dimension.source_table),
                            'source_column': dimension.source_column
                        })
                    except DimensionDefinition.DoesNotExist:
                        pass
            
            elif resource_type == 'dimension':
                dimension = DimensionDefinition.objects.get(id=resource_id)
                lineage.append({
                    'type': 'dimension',
                    'name': dimension.name,
                    'description': dimension.description,
                    'source_table': str(dimension.source_table),
                    'source_column': dimension.source_column
                })
                
                # Add source table
                lineage.append({
                    'type': 'source',
                    'name': dimension.source_table.name,
                    'description': dimension.source_table.description,
                    'full_name': str(dimension.source_table)
                })
            
            return Response({
                'lineage': lineage
            })
            
        except (MetricDefinition.DoesNotExist, DimensionDefinition.DoesNotExist):
            return Response({
                'error': 'Resource not found'
            }, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['get'])
    def relationships_graph(self, request):
        """Get relationship graph for visualization."""
        nodes = []
        edges = []
        
        # Add source tables as nodes
        for source in SourceTable.objects.all():
            nodes.append({
                'id': str(source.id),
                'type': 'source',
                'name': source.name,
                'full_name': str(source),
                'description': source.description
            })
        
        # Add relationships as edges
        for relationship in Relationship.objects.all():
            edges.append({
                'id': str(relationship.id),
                'source': str(relationship.source_table.id),
                'target': str(relationship.target_table.id),
                'type': relationship.type,
                'description': relationship.description,
                'join_keys': relationship.join_keys
            })
        
        return Response({
            'nodes': nodes,
            'edges': edges
        })


class ValidationViewSet(viewsets.ViewSet):
    """ViewSet for validation operations."""
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['post'])
    def validate_metric(self, request):
        """Validate a metric definition."""
        from .serializers import MetricValidationSerializer
        
        serializer = MetricValidationSerializer(data=request.data)
        if serializer.is_valid():
            # Additional validation logic can be added here
            # For example, checking if referenced dimensions exist
            dimensions = serializer.validated_data.get('dimensions', [])
            missing_dimensions = []
            
            for dim_name in dimensions:
                if not DimensionDefinition.objects.filter(name=dim_name).exists():
                    missing_dimensions.append(dim_name)
            
            if missing_dimensions:
                return Response({
                    'valid': False,
                    'errors': [f'Referenced dimensions do not exist: {", ".join(missing_dimensions)}']
                }, status=status.HTTP_400_BAD_REQUEST)
            
            return Response({
                'valid': True,
                'message': 'Metric definition is valid'
            })
        
        return Response({
            'valid': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def validate_dimension(self, request):
        """Validate a dimension definition."""
        from .serializers import DimensionValidationSerializer
        
        serializer = DimensionValidationSerializer(data=request.data)
        if serializer.is_valid():
            # Check if source table exists
            source_table_name = serializer.validated_data['source_table']
            if not SourceTable.objects.filter(name__icontains=source_table_name).exists():
                return Response({
                    'valid': False,
                    'errors': [f'Source table "{source_table_name}" does not exist']
                }, status=status.HTTP_400_BAD_REQUEST)
            
            return Response({
                'valid': True,
                'message': 'Dimension definition is valid'
            })
        
        return Response({
            'valid': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def validate_relationship(self, request):
        """Validate a relationship definition."""
        from .serializers import RelationshipValidationSerializer
        
        serializer = RelationshipValidationSerializer(data=request.data)
        if serializer.is_valid():
            # Check if source and target tables exist
            source_table = serializer.validated_data['source_table']
            target_table = serializer.validated_data['target_table']
            
            errors = []
            if not SourceTable.objects.filter(name__icontains=source_table).exists():
                errors.append(f'Source table "{source_table}" does not exist')
            
            if not SourceTable.objects.filter(name__icontains=target_table).exists():
                errors.append(f'Target table "{target_table}" does not exist')
            
            if errors:
                return Response({
                    'valid': False,
                    'errors': errors
                }, status=status.HTTP_400_BAD_REQUEST)
            
            return Response({
                'valid': True,
                'message': 'Relationship definition is valid'
            })
        
        return Response({
            'valid': False,
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def bulk_validate(self, request):
        """Validate multiple definitions at once."""
        items = request.data.get('items', [])
        results = []
        
        for item in items:
            item_type = item.get('type')
            item_data = item.get('data', {})
            
            if item_type == 'metric':
                from .serializers import MetricValidationSerializer
                serializer = MetricValidationSerializer(data=item_data)
            elif item_type == 'dimension':
                from .serializers import DimensionValidationSerializer
                serializer = DimensionValidationSerializer(data=item_data)
            elif item_type == 'relationship':
                from .serializers import RelationshipValidationSerializer
                serializer = RelationshipValidationSerializer(data=item_data)
            else:
                results.append({
                    'valid': False,
                    'errors': [f'Unknown item type: {item_type}']
                })
                continue
            
            if serializer.is_valid():
                results.append({
                    'valid': True,
                    'message': f'{item_type.title()} definition is valid'
                })
            else:
                results.append({
                    'valid': False,
                    'errors': serializer.errors
                })
        
        return Response({
            'results': results,
            'total_items': len(items),
            'valid_items': sum(1 for r in results if r['valid']),
            'invalid_items': sum(1 for r in results if not r['valid'])
        })