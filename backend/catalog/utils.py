"""
Utility functions for catalog operations.
"""

from typing import Dict, List, Any, Optional
from django.contrib.auth.models import User
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import (
    SourceTable, DimensionDefinition, MetricDefinition, 
    Relationship, CatalogVersion, AuditLog
)
from .spec_parser import SpecificationParser


class CatalogImporter:
    """Handles importing catalog specifications into the database."""
    
    def __init__(self, user: User):
        self.user = user
    
    @transaction.atomic
    def import_specification(self, spec_dict: Dict[str, Any], create_version: bool = True) -> Dict[str, Any]:
        """Import a complete catalog specification."""
        
        # Validate specification first
        validation_errors = SpecificationParser.validate_specification(spec_dict)
        if validation_errors:
            return {
                'success': False,
                'errors': validation_errors
            }
        
        try:
            # Clear existing data (for full import)
            self._clear_existing_catalog()
            
            # Import in dependency order
            source_mapping = self._import_sources(spec_dict.get('sources', []))
            dimension_mapping = self._import_dimensions(spec_dict.get('dimensions', []), source_mapping)
            metric_mapping = self._import_metrics(spec_dict.get('metrics', []))
            relationship_mapping = self._import_relationships(spec_dict.get('relationships', []), source_mapping)
            
            # Create version if requested
            version = None
            if create_version:
                version_name = spec_dict.get('version', '1.0.0')
                description = spec_dict.get('metadata', {}).get('description', 'Imported catalog')
                version = self._create_version(version_name, description, spec_dict)
            
            return {
                'success': True,
                'imported': {
                    'sources': len(source_mapping),
                    'dimensions': len(dimension_mapping),
                    'metrics': len(metric_mapping),
                    'relationships': len(relationship_mapping)
                },
                'version': version.version if version else None
            }
            
        except Exception as e:
            return {
                'success': False,
                'errors': [str(e)]
            }
    
    def _clear_existing_catalog(self):
        """Clear existing catalog data."""
        # Delete in reverse dependency order
        MetricDefinition.objects.all().delete()
        DimensionDefinition.objects.all().delete()
        Relationship.objects.all().delete()
        SourceTable.objects.all().delete()
    
    def _import_sources(self, sources: List[Dict[str, Any]]) -> Dict[str, SourceTable]:
        """Import source tables."""
        source_mapping = {}
        
        for source_spec in sources:
            source = SourceTable(
                name=source_spec['name'],
                database=source_spec['database'],
                schema=source_spec['schema'],
                description=source_spec.get('description', ''),
                columns_spec={'columns': source_spec.get('columns', [])},
                created_by=self.user,
                updated_by=self.user
            )
            source.full_clean()
            source.save()
            
            table_ref = f"{source.database}.{source.schema}.{source.name}"
            source_mapping[table_ref] = source
        
        return source_mapping
    
    def _import_dimensions(self, dimensions: List[Dict[str, Any]], source_mapping: Dict[str, SourceTable]) -> Dict[str, DimensionDefinition]:
        """Import dimension definitions."""
        dimension_mapping = {}
        
        for dim_spec in dimensions:
            source_table = source_mapping.get(dim_spec['source_table'])
            if not source_table:
                raise ValidationError(f"Source table not found for dimension: {dim_spec['name']}")
            
            dimension = DimensionDefinition(
                name=dim_spec['name'],
                description=dim_spec['description'],
                data_type=dim_spec['data_type'],
                source_table=source_table,
                source_column=dim_spec['source_column'],
                hierarchy_level=dim_spec.get('hierarchy_level', 0),
                tags=dim_spec.get('tags', []),
                created_by=self.user,
                updated_by=self.user
            )
            dimension.full_clean()
            dimension.save()
            
            dimension_mapping[dimension.name] = dimension
        
        return dimension_mapping
    
    def _import_metrics(self, metrics: List[Dict[str, Any]]) -> Dict[str, MetricDefinition]:
        """Import metric definitions."""
        metric_mapping = {}
        
        for metric_spec in metrics:
            metric = MetricDefinition(
                name=metric_spec['name'],
                description=metric_spec['description'],
                formula=metric_spec['formula'],
                data_type=metric_spec['data_type'],
                owner=metric_spec['owner'],
                dimensions=metric_spec.get('dimensions', []),
                tags=metric_spec.get('tags', []),
                business_context=metric_spec.get('business_context', ''),
                calculation_notes=metric_spec.get('calculation_notes', ''),
                created_by=self.user,
                updated_by=self.user
            )
            metric.full_clean()
            metric.save()
            
            metric_mapping[metric.name] = metric
        
        return metric_mapping
    
    def _import_relationships(self, relationships: List[Dict[str, Any]], source_mapping: Dict[str, SourceTable]) -> Dict[str, Relationship]:
        """Import relationship definitions."""
        relationship_mapping = {}
        
        for rel_spec in relationships:
            source_table = source_mapping.get(rel_spec['source_table'])
            target_table = source_mapping.get(rel_spec['target_table'])
            
            if not source_table or not target_table:
                raise ValidationError(f"Source or target table not found for relationship")
            
            relationship = Relationship(
                type=rel_spec['type'],
                source_table=source_table,
                target_table=target_table,
                join_keys=rel_spec['join_keys'],
                description=rel_spec.get('description', ''),
                created_by=self.user,
                updated_by=self.user
            )
            relationship.full_clean()
            relationship.save()
            
            rel_key = f"{source_table.id}-{target_table.id}"
            relationship_mapping[rel_key] = relationship
        
        return relationship_mapping
    
    def _create_version(self, version_name: str, description: str, spec_dict: Dict[str, Any]) -> CatalogVersion:
        """Create a catalog version."""
        version = CatalogVersion(
            version=version_name,
            description=description,
            specification=spec_dict,
            is_active=True,
            created_by=self.user,
            updated_by=self.user
        )
        version.full_clean()
        version.save()
        
        return version


class CatalogExporter:
    """Handles exporting catalog data to specifications."""
    
    @staticmethod
    def export_current_catalog() -> Dict[str, Any]:
        """Export the current catalog state to a specification dictionary."""
        
        catalog_spec = {
            'version': '1.0.0',
            'metadata': {
                'name': 'Current Catalog',
                'description': 'Current state of the semantic catalog',
                'exported_at': timezone.now().isoformat()
            },
            'sources': [],
            'dimensions': [],
            'metrics': [],
            'relationships': []
        }
        
        # Export source tables
        for source in SourceTable.objects.all():
            catalog_spec['sources'].append({
                'name': source.name,
                'database': source.database,
                'schema': source.schema,
                'description': source.description,
                'columns': source.columns_spec.get('columns', [])
            })
        
        # Export dimensions
        for dimension in DimensionDefinition.objects.all():
            catalog_spec['dimensions'].append({
                'name': dimension.name,
                'description': dimension.description,
                'data_type': dimension.data_type,
                'source_table': str(dimension.source_table),
                'source_column': dimension.source_column,
                'hierarchy_level': dimension.hierarchy_level,
                'tags': dimension.tags
            })
        
        # Export metrics
        for metric in MetricDefinition.objects.all():
            catalog_spec['metrics'].append({
                'name': metric.name,
                'description': metric.description,
                'formula': metric.formula,
                'data_type': metric.data_type,
                'owner': metric.owner,
                'dimensions': metric.dimensions,
                'tags': metric.tags,
                'business_context': metric.business_context,
                'calculation_notes': metric.calculation_notes
            })
        
        # Export relationships
        for relationship in Relationship.objects.all():
            catalog_spec['relationships'].append({
                'type': relationship.type,
                'source_table': str(relationship.source_table),
                'target_table': str(relationship.target_table),
                'join_keys': relationship.join_keys,
                'description': relationship.description
            })
        
        return catalog_spec


class CatalogValidator:
    """Validates catalog consistency and integrity."""
    
    @staticmethod
    def validate_catalog_integrity() -> Dict[str, Any]:
        """Validate the integrity of the current catalog."""
        errors = []
        warnings = []
        
        # Check for orphaned dimensions
        for dimension in DimensionDefinition.objects.all():
            if not dimension.source_table:
                errors.append(f"Dimension '{dimension.name}' has no source table")
        
        # Check for metrics with invalid dimension references
        all_dimension_names = set(DimensionDefinition.objects.values_list('name', flat=True))
        for metric in MetricDefinition.objects.all():
            for dim_name in metric.dimensions:
                if dim_name not in all_dimension_names:
                    errors.append(f"Metric '{metric.name}' references unknown dimension '{dim_name}'")
        
        # Check for relationships with missing tables
        for relationship in Relationship.objects.all():
            if not relationship.source_table or not relationship.target_table:
                errors.append(f"Relationship {relationship.id} has missing table references")
        
        # Check for unused source tables
        used_tables = set()
        for dimension in DimensionDefinition.objects.all():
            used_tables.add(dimension.source_table.id)
        for relationship in Relationship.objects.all():
            used_tables.add(relationship.source_table.id)
            used_tables.add(relationship.target_table.id)
        
        all_tables = set(SourceTable.objects.values_list('id', flat=True))
        unused_tables = all_tables - used_tables
        
        for table_id in unused_tables:
            table = SourceTable.objects.get(id=table_id)
            warnings.append(f"Source table '{table}' is not used by any dimensions or relationships")
        
        return {
            'is_valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'summary': {
                'sources_count': SourceTable.objects.count(),
                'dimensions_count': DimensionDefinition.objects.count(),
                'metrics_count': MetricDefinition.objects.count(),
                'relationships_count': Relationship.objects.count()
            }
        }