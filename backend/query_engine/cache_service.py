"""
Redis-based caching service for query results and semantic catalog data.
Implements cache key generation based on logical plans and cache invalidation logic.
"""

import json
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
from dataclasses import asdict

from django.core.cache import cache
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.models import User

from .query_models import LogicalPlan, QueryResult, CacheInfo
from .models import QueryCache, QueryExecution

logger = logging.getLogger(__name__)


class CacheKeyGenerator:
    """Generate consistent cache keys based on logical plans and user permissions."""
    
    @staticmethod
    def generate_logical_plan_hash(logical_plan: LogicalPlan) -> str:
        """Generate a hash from the logical plan structure."""
        # Convert logical plan to a normalized dictionary
        plan_dict = asdict(logical_plan)
        
        # Sort operations and filters for consistent hashing
        if 'operations' in plan_dict:
            plan_dict['operations'] = sorted(
                plan_dict['operations'], 
                key=lambda x: (str(x.get('type', '')), str(x.get('parameters', {})))
            )
        
        if 'filters' in plan_dict:
            plan_dict['filters'] = sorted(
                plan_dict['filters'],
                key=lambda x: (x.get('column', ''), str(x.get('operator', '')), str(x.get('value', '')))
            )
        
        # Create deterministic JSON string
        plan_json = json.dumps(plan_dict, sort_keys=True, default=str)
        
        # Generate SHA-256 hash
        return hashlib.sha256(plan_json.encode('utf-8')).hexdigest()
    
    @staticmethod
    def generate_user_permissions_hash(user: User) -> str:
        """Generate a hash representing user's permissions and roles."""
        # Get user permissions and groups
        permissions = list(user.user_permissions.values_list('codename', flat=True))
        groups = list(user.groups.values_list('name', flat=True))
        
        # Create permissions context
        permissions_context = {
            'user_id': user.id,
            'permissions': sorted(permissions),
            'groups': sorted(groups),
            'is_superuser': user.is_superuser,
            'is_staff': user.is_staff
        }
        
        # Generate hash
        context_json = json.dumps(permissions_context, sort_keys=True)
        return hashlib.sha256(context_json.encode('utf-8')).hexdigest()
    
    @classmethod
    def generate_cache_key(cls, logical_plan: LogicalPlan, user: User, 
                          additional_context: Optional[Dict[str, Any]] = None) -> str:
        """Generate a complete cache key for a query."""
        plan_hash = cls.generate_logical_plan_hash(logical_plan)
        user_hash = cls.generate_user_permissions_hash(user)
        
        # Include additional context if provided
        context_hash = ""
        if additional_context:
            context_json = json.dumps(additional_context, sort_keys=True, default=str)
            context_hash = hashlib.sha256(context_json.encode('utf-8')).hexdigest()[:8]
        
        # Combine hashes to create final cache key
        cache_key_parts = [
            'query_result',
            plan_hash[:16],  # First 16 chars of plan hash
            user_hash[:8],   # First 8 chars of user hash
        ]
        
        if context_hash:
            cache_key_parts.append(context_hash)
        
        return ':'.join(cache_key_parts)


class QueryResultCache:
    """Manages caching of query results with Redis backend."""
    
    def __init__(self):
        self.cache_timeout = getattr(settings, 'QUERY_CACHE_TIMEOUT', 3600)  # 1 hour default
        self.max_cache_size = getattr(settings, 'MAX_QUERY_CACHE_SIZE_MB', 100)  # 100MB default
        self.key_generator = CacheKeyGenerator()
    
    def get_cached_result(self, logical_plan: LogicalPlan, user: User, 
                         additional_context: Optional[Dict[str, Any]] = None) -> Optional[QueryResult]:
        """Retrieve cached query result if available."""
        try:
            cache_key = self.key_generator.generate_cache_key(logical_plan, user, additional_context)
            
            # Try to get from Redis cache first (fastest)
            cached_data = cache.get(cache_key)
            if cached_data:
                logger.info(f"Cache hit (Redis): {cache_key}")
                
                # Update hit count in database
                try:
                    query_cache = QueryCache.objects.get(cache_key=cache_key)
                    query_cache.increment_hit_count()
                except QueryCache.DoesNotExist:
                    pass
                
                return self._deserialize_query_result(cached_data, cache_hit=True)
            
            # Try database cache as fallback
            try:
                query_cache = QueryCache.objects.get(
                    cache_key=cache_key,
                    expires_at__gt=timezone.now()
                )
                
                logger.info(f"Cache hit (Database): {cache_key}")
                query_cache.increment_hit_count()
                
                # Store back in Redis for faster access
                cache.set(cache_key, query_cache.result_data, timeout=self.cache_timeout)
                
                return self._deserialize_query_result(query_cache.result_data, cache_hit=True)
                
            except QueryCache.DoesNotExist:
                logger.debug(f"Cache miss: {cache_key}")
                return None
                
        except Exception as e:
            logger.error(f"Error retrieving cached result: {e}")
            return None
    
    def cache_result(self, logical_plan: LogicalPlan, user: User, query_result: QueryResult,
                    additional_context: Optional[Dict[str, Any]] = None,
                    ttl_seconds: Optional[int] = None) -> str:
        """Cache a query result."""
        try:
            cache_key = self.key_generator.generate_cache_key(logical_plan, user, additional_context)
            ttl = ttl_seconds or self.cache_timeout
            
            # Serialize query result
            serialized_result = self._serialize_query_result(query_result)
            result_size = len(json.dumps(serialized_result).encode('utf-8'))
            
            # Check if result is too large to cache
            if result_size > self.max_cache_size * 1024 * 1024:  # Convert MB to bytes
                logger.warning(f"Query result too large to cache: {result_size} bytes")
                return cache_key
            
            # Store in Redis
            cache.set(cache_key, serialized_result, timeout=ttl)
            
            # Store in database for persistence
            expires_at = timezone.now() + timedelta(seconds=ttl)
            plan_hash = self.key_generator.generate_logical_plan_hash(logical_plan)
            user_hash = self.key_generator.generate_user_permissions_hash(user)
            
            QueryCache.objects.update_or_create(
                cache_key=cache_key,
                defaults={
                    'logical_plan_hash': plan_hash,
                    'user_permissions_hash': user_hash,
                    'result_data': serialized_result,
                    'result_metadata': asdict(query_result.metadata),
                    'expires_at': expires_at,
                    'size_bytes': result_size,
                    'hit_count': 0
                }
            )
            
            logger.info(f"Cached query result: {cache_key} (size: {result_size} bytes)")
            return cache_key
            
        except Exception as e:
            logger.error(f"Error caching query result: {e}")
            return cache_key
    
    def invalidate_cache(self, cache_key: Optional[str] = None, 
                        logical_plan_hash: Optional[str] = None,
                        user: Optional[User] = None) -> int:
        """Invalidate cached results."""
        try:
            invalidated_count = 0
            
            if cache_key:
                # Invalidate specific cache entry
                cache.delete(cache_key)
                deleted_count = QueryCache.objects.filter(cache_key=cache_key).delete()[0]
                invalidated_count += deleted_count
                logger.info(f"Invalidated cache entry: {cache_key}")
                
            elif logical_plan_hash:
                # Invalidate all cache entries for a specific logical plan
                cache_entries = QueryCache.objects.filter(logical_plan_hash=logical_plan_hash)
                for entry in cache_entries:
                    cache.delete(entry.cache_key)
                deleted_count = cache_entries.delete()[0]
                invalidated_count += deleted_count
                logger.info(f"Invalidated {deleted_count} cache entries for plan hash: {logical_plan_hash}")
                
            elif user:
                # Invalidate all cache entries for a specific user
                user_hash = self.key_generator.generate_user_permissions_hash(user)
                cache_entries = QueryCache.objects.filter(user_permissions_hash=user_hash)
                for entry in cache_entries:
                    cache.delete(entry.cache_key)
                deleted_count = cache_entries.delete()[0]
                invalidated_count += deleted_count
                logger.info(f"Invalidated {deleted_count} cache entries for user: {user.username}")
            
            return invalidated_count
            
        except Exception as e:
            logger.error(f"Error invalidating cache: {e}")
            return 0
    
    def clear_expired_cache(self) -> int:
        """Remove expired cache entries."""
        try:
            # Get expired entries
            expired_entries = QueryCache.objects.filter(expires_at__lt=timezone.now())
            
            # Remove from Redis
            for entry in expired_entries:
                cache.delete(entry.cache_key)
            
            # Remove from database
            deleted_count = expired_entries.delete()[0]
            
            logger.info(f"Cleared {deleted_count} expired cache entries")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error clearing expired cache: {e}")
            return 0
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        try:
            total_entries = QueryCache.objects.count()
            total_size = QueryCache.objects.aggregate(
                total_size=django_models.Sum('size_bytes')
            )['total_size'] or 0
            
            # Get hit rate statistics
            hit_stats = QueryCache.objects.aggregate(
                total_hits=django_models.Sum('hit_count'),
                avg_hits=django_models.Avg('hit_count')
            )
            
            # Get cache age statistics
            from django.db import models as django_models
            now = timezone.now()
            age_stats = QueryCache.objects.aggregate(
                oldest=django_models.Min('created_at'),
                newest=django_models.Max('created_at')
            )
            
            return {
                'total_entries': total_entries,
                'total_size_bytes': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'total_hits': hit_stats['total_hits'] or 0,
                'average_hits_per_entry': round(hit_stats['avg_hits'] or 0, 2),
                'oldest_entry': age_stats['oldest'],
                'newest_entry': age_stats['newest'],
                'redis_info': self._get_redis_info()
            }
            
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {}
    
    def _serialize_query_result(self, query_result: QueryResult) -> Dict[str, Any]:
        """Serialize QueryResult for caching."""
        return {
            'data': query_result.data,
            'metadata': asdict(query_result.metadata),
            'execution_stats': asdict(query_result.execution_stats),
            'cache_info': asdict(query_result.cache_info),
            'cached_at': timezone.now().isoformat()
        }
    
    def _deserialize_query_result(self, cached_data: Dict[str, Any], cache_hit: bool = True) -> QueryResult:
        """Deserialize cached data back to QueryResult."""
        from .query_models import ResultMetadata, ExecutionStats, CacheInfo
        
        # Update cache info to reflect cache hit
        cache_info_data = cached_data.get('cache_info', {})
        cache_info_data.update({
            'cached': True,
            'cache_hit': cache_hit
        })
        
        return QueryResult(
            data=cached_data['data'],
            metadata=ResultMetadata(**cached_data['metadata']),
            execution_stats=ExecutionStats(**cached_data['execution_stats']),
            cache_info=CacheInfo(**cache_info_data)
        )
    
    def _get_redis_info(self) -> Dict[str, Any]:
        """Get Redis connection information."""
        try:
            from django_redis import get_redis_connection
            redis_conn = get_redis_connection("default")
            info = redis_conn.info()
            
            return {
                'connected': True,
                'used_memory': info.get('used_memory_human', 'Unknown'),
                'connected_clients': info.get('connected_clients', 0),
                'total_commands_processed': info.get('total_commands_processed', 0)
            }
        except Exception as e:
            logger.error(f"Error getting Redis info: {e}")
            return {'connected': False, 'error': str(e)}


class CatalogCache:
    """Manages caching of semantic catalog metadata."""
    
    def __init__(self):
        self.cache_timeout = getattr(settings, 'CATALOG_CACHE_TIMEOUT', 1800)  # 30 minutes default
    
    def get_cached_catalog(self, catalog_version: str) -> Optional[Dict[str, Any]]:
        """Get cached catalog metadata."""
        cache_key = f"catalog:metadata:{catalog_version}"
        return cache.get(cache_key)
    
    def cache_catalog(self, catalog_version: str, catalog_data: Dict[str, Any]) -> None:
        """Cache catalog metadata."""
        cache_key = f"catalog:metadata:{catalog_version}"
        cache.set(cache_key, catalog_data, timeout=self.cache_timeout)
        logger.info(f"Cached catalog metadata: {catalog_version}")
    
    def invalidate_catalog_cache(self, catalog_version: Optional[str] = None) -> None:
        """Invalidate catalog cache when models change."""
        if catalog_version:
            cache_key = f"catalog:metadata:{catalog_version}"
            cache.delete(cache_key)
            logger.info(f"Invalidated catalog cache: {catalog_version}")
        else:
            # Invalidate all catalog cache entries
            # This is a simplified approach - in production, you might want to use cache versioning
            cache.delete_many([
                key for key in cache._cache.keys() 
                if key.startswith('catalog:metadata:')
            ])
            logger.info("Invalidated all catalog cache entries")


# Global cache instances
query_cache = QueryResultCache()
catalog_cache = CatalogCache()