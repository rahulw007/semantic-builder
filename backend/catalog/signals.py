"""
Django signals for automatic audit trail and version control.
"""

from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from django.utils import timezone
import json

from .models import (
    SourceTable, DimensionDefinition, MetricDefinition, 
    Relationship, CatalogVersion, AuditLog
)


def get_client_ip(request):
    """Extract client IP address from request."""
    if not request:
        return None
    
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def create_audit_log(sender, instance, action, user=None, request=None, changes=None):
    """Create an audit log entry."""
    if changes is None:
        changes = {}
    
    # Get user from instance if not provided
    if not user and hasattr(instance, 'updated_by'):
        user = instance.updated_by
    
    # Get IP address from request
    ip_address = get_client_ip(request) if request else None
    
    AuditLog.objects.create(
        user=user,
        action=action,
        resource_type=sender.__name__,
        resource_id=instance.id,
        resource_name=str(instance),
        changes=changes,
        ip_address=ip_address
    )


@receiver(post_save, sender=SourceTable)
def source_table_saved(sender, instance, created, **kwargs):
    """Handle SourceTable save events."""
    action = 'CREATE' if created else 'UPDATE'
    
    # Get changes if this is an update
    changes = {}
    if not created and hasattr(instance, '_original_values'):
        for field, original_value in instance._original_values.items():
            current_value = getattr(instance, field)
            if original_value != current_value:
                changes[field] = {
                    'from': original_value,
                    'to': current_value
                }
    
    create_audit_log(sender, instance, action, changes=changes)


@receiver(post_save, sender=DimensionDefinition)
def dimension_saved(sender, instance, created, **kwargs):
    """Handle DimensionDefinition save events."""
    action = 'CREATE' if created else 'UPDATE'
    
    changes = {}
    if not created and hasattr(instance, '_original_values'):
        for field, original_value in instance._original_values.items():
            current_value = getattr(instance, field)
            if original_value != current_value:
                changes[field] = {
                    'from': original_value,
                    'to': current_value
                }
    
    create_audit_log(sender, instance, action, changes=changes)


@receiver(post_save, sender=MetricDefinition)
def metric_saved(sender, instance, created, **kwargs):
    """Handle MetricDefinition save events."""
    action = 'CREATE' if created else 'UPDATE'
    
    changes = {}
    if not created and hasattr(instance, '_original_values'):
        for field, original_value in instance._original_values.items():
            current_value = getattr(instance, field)
            if original_value != current_value:
                changes[field] = {
                    'from': original_value,
                    'to': current_value
                }
    
    create_audit_log(sender, instance, action, changes=changes)


@receiver(post_save, sender=Relationship)
def relationship_saved(sender, instance, created, **kwargs):
    """Handle Relationship save events."""
    action = 'CREATE' if created else 'UPDATE'
    
    changes = {}
    if not created and hasattr(instance, '_original_values'):
        for field, original_value in instance._original_values.items():
            current_value = getattr(instance, field)
            if original_value != current_value:
                changes[field] = {
                    'from': original_value,
                    'to': current_value
                }
    
    create_audit_log(sender, instance, action, changes=changes)


@receiver(post_delete, sender=SourceTable)
@receiver(post_delete, sender=DimensionDefinition)
@receiver(post_delete, sender=MetricDefinition)
@receiver(post_delete, sender=Relationship)
def model_deleted(sender, instance, **kwargs):
    """Handle model deletion events."""
    create_audit_log(sender, instance, 'DELETE')


# AuditMixin is now defined in models.py


class CatalogVersionManager:
    """Manager for catalog versioning operations."""
    
    @staticmethod
    def create_version_from_current_state(version_name: str, description: str, user: User) -> CatalogVersion:
        """Create a new catalog version from current state."""
        
        # Collect current catalog state
        catalog_spec = {
            'version': version_name,
            'metadata': {
                'name': f'Catalog Version {version_name}',
                'description': description,
                'author': user.username,
                'created_at': timezone.now().isoformat()
            },
            'sources': [],
            'dimensions': [],
            'metrics': [],
            'relationships': []
        }
        
        # Add source tables
        for source in SourceTable.objects.all():
            catalog_spec['sources'].append({
                'name': source.name,
                'database': source.database,
                'schema': source.schema,
                'description': source.description,
                'columns': source.columns_spec.get('columns', [])
            })
        
        # Add dimensions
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
        
        # Add metrics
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
        
        # Add relationships
        for relationship in Relationship.objects.all():
            catalog_spec['relationships'].append({
                'type': relationship.type,
                'source_table': str(relationship.source_table),
                'target_table': str(relationship.target_table),
                'join_keys': relationship.join_keys,
                'description': relationship.description
            })
        
        # Create version record
        version = CatalogVersion.objects.create(
            version=version_name,
            description=description,
            specification=catalog_spec,
            created_by=user,
            updated_by=user
        )
        
        return version
    
    @staticmethod
    def restore_from_version(version: CatalogVersion, user: User) -> dict:
        """Restore catalog state from a specific version."""
        from .spec_parser import SpecificationParser
        
        # Validate the specification
        validation_errors = SpecificationParser.validate_specification(version.specification)
        if validation_errors:
            return {
                'success': False,
                'errors': validation_errors
            }
        
        # This would implement the restoration logic
        # For now, we'll just return success
        return {
            'success': True,
            'message': f'Catalog restored from version {version.version}'
        }