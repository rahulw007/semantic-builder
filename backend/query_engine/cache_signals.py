"""
Django signals for automatic cache invalidation when catalog changes occur.
"""

import logging
from django.db.models.signals import post_save, post_delete, m2m_changed
from django.dispatch import receiver
from django.contrib.auth.models import User

from catalog.models import MetricDefinition, DimensionDefinition, SourceTable
from .cache_service import query_cache, catalog_cache

logger = logging.getLogger(__name__)


@receiver(post_save, sender=MetricDefinition)
@receiver(post_delete, sender=MetricDefinition)
def invalidate_cache_on_metric_change(sender, instance, **kwargs):
    """Invalidate cache when metric definitions change."""
    try:
        # Invalidate all query cache since metrics affect query results
        logger.info(f"Metric {instance.name} changed, invalidating related cache entries")
        
        # For now, we'll invalidate all cache entries
        # In a more sophisticated implementation, we could track which queries use which metrics
        from django.core.cache import cache
        cache.clear()
        
        # Also clear database cache entries
        from .models import QueryCache
        QueryCache.objects.all().delete()
        
        # Invalidate catalog cache
        catalog_cache.invalidate_catalog_cache()
        
        logger.info("Cache invalidated due to metric definition change")
        
    except Exception as e:
        logger.error(f"Error invalidating cache on metric change: {e}")


@receiver(post_save, sender=DimensionDefinition)
@receiver(post_delete, sender=DimensionDefinition)
def invalidate_cache_on_dimension_change(sender, instance, **kwargs):
    """Invalidate cache when dimension definitions change."""
    try:
        logger.info(f"Dimension {instance.name} changed, invalidating related cache entries")
        
        # Invalidate all cache entries
        from django.core.cache import cache
        cache.clear()
        
        from .models import QueryCache
        QueryCache.objects.all().delete()
        
        # Invalidate catalog cache
        catalog_cache.invalidate_catalog_cache()
        
        logger.info("Cache invalidated due to dimension definition change")
        
    except Exception as e:
        logger.error(f"Error invalidating cache on dimension change: {e}")


@receiver(post_save, sender=SourceTable)
@receiver(post_delete, sender=SourceTable)
def invalidate_cache_on_source_table_change(sender, instance, **kwargs):
    """Invalidate cache when source table definitions change."""
    try:
        logger.info(f"Source table {instance.name} changed, invalidating related cache entries")
        
        # Invalidate all cache entries
        from django.core.cache import cache
        cache.clear()
        
        from .models import QueryCache
        QueryCache.objects.all().delete()
        
        # Invalidate catalog cache
        catalog_cache.invalidate_catalog_cache()
        
        logger.info("Cache invalidated due to source table change")
        
    except Exception as e:
        logger.error(f"Error invalidating cache on source table change: {e}")


@receiver(post_save, sender=User)
def invalidate_user_cache_on_permission_change(sender, instance, **kwargs):
    """Invalidate user-specific cache when user permissions change."""
    try:
        # Only invalidate if this is an update (not creation)
        if not kwargs.get('created', False):
            logger.info(f"User {instance.username} permissions may have changed, invalidating user cache")
            
            # Invalidate cache entries for this specific user
            invalidated_count = query_cache.invalidate_cache(user=instance)
            
            logger.info(f"Invalidated {invalidated_count} cache entries for user {instance.username}")
            
    except Exception as e:
        logger.error(f"Error invalidating user cache on permission change: {e}")


@receiver(m2m_changed, sender=User.groups.through)
def invalidate_user_cache_on_group_change(sender, instance, action, pk_set, **kwargs):
    """Invalidate user cache when user group membership changes."""
    try:
        if action in ['post_add', 'post_remove', 'post_clear']:
            logger.info(f"User {instance.username} group membership changed, invalidating user cache")
            
            # Invalidate cache entries for this specific user
            invalidated_count = query_cache.invalidate_cache(user=instance)
            
            logger.info(f"Invalidated {invalidated_count} cache entries for user {instance.username}")
            
    except Exception as e:
        logger.error(f"Error invalidating user cache on group change: {e}")


@receiver(m2m_changed, sender=User.user_permissions.through)
def invalidate_user_cache_on_permission_change(sender, instance, action, pk_set, **kwargs):
    """Invalidate user cache when user permissions change."""
    try:
        if action in ['post_add', 'post_remove', 'post_clear']:
            logger.info(f"User {instance.username} permissions changed, invalidating user cache")
            
            # Invalidate cache entries for this specific user
            invalidated_count = query_cache.invalidate_cache(user=instance)
            
            logger.info(f"Invalidated {invalidated_count} cache entries for user {instance.username}")
            
    except Exception as e:
        logger.error(f"Error invalidating user cache on permission change: {e}")


# Custom signal for manual cache invalidation
from django.dispatch import Signal

cache_invalidation_requested = Signal()


@receiver(cache_invalidation_requested)
def handle_manual_cache_invalidation(sender, cache_type=None, cache_key=None, **kwargs):
    """Handle manual cache invalidation requests."""
    try:
        if cache_type == 'query' and cache_key:
            query_cache.invalidate_cache(cache_key=cache_key)
            logger.info(f"Manually invalidated query cache: {cache_key}")
            
        elif cache_type == 'catalog':
            catalog_cache.invalidate_catalog_cache()
            logger.info("Manually invalidated catalog cache")
            
        elif cache_type == 'all':
            from django.core.cache import cache
            cache.clear()
            from .models import QueryCache
            QueryCache.objects.all().delete()
            catalog_cache.invalidate_catalog_cache()
            logger.info("Manually invalidated all cache")
            
    except Exception as e:
        logger.error(f"Error in manual cache invalidation: {e}")