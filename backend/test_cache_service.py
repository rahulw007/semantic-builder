"""
Test script for Redis caching functionality.
"""

import os
import sys
import django
from datetime import datetime

# Add the backend directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'semantic_platform.settings')
django.setup()

from django.contrib.auth.models import User
from query_engine.cache_service import query_cache, CacheKeyGenerator
from query_engine.query_models import (
    LogicalPlan, QueryResult, ResultMetadata, ExecutionStats, CacheInfo,
    Operation, OperationType, DataSource, Filter, FilterOperator
)


def test_cache_key_generation():
    """Test cache key generation functionality."""
    print("Testing cache key generation...")
    
    # Create test user
    user, created = User.objects.get_or_create(
        username='test_user',
        defaults={'email': 'test@example.com'}
    )
    
    # Create test logical plan
    logical_plan = LogicalPlan(
        operations=[
            Operation(type=OperationType.SELECT, parameters={'columns': ['sales', 'date']}),
            Operation(type=OperationType.FILTER, parameters={'column': 'date', 'value': '2024'})
        ],
        data_sources=[
            DataSource(name='sales_fact', type='table', connection='snowflake')
        ],
        filters=[
            Filter(column='date', operator=FilterOperator.GREATER_THAN, value='2024-01-01')
        ]
    )
    
    # Generate cache key
    key_generator = CacheKeyGenerator()
    cache_key = key_generator.generate_cache_key(logical_plan, user)
    
    print(f"Generated cache key: {cache_key}")
    
    # Test that same plan generates same key
    cache_key2 = key_generator.generate_cache_key(logical_plan, user)
    assert cache_key == cache_key2, "Same logical plan should generate same cache key"
    
    print("✓ Cache key generation test passed")


def test_query_result_caching():
    """Test query result caching and retrieval."""
    print("\nTesting query result caching...")
    
    # Create test user
    user, created = User.objects.get_or_create(
        username='test_user',
        defaults={'email': 'test@example.com'}
    )
    
    # Create test logical plan
    logical_plan = LogicalPlan(
        operations=[
            Operation(type=OperationType.SELECT, parameters={'columns': ['total_sales']})
        ],
        data_sources=[
            DataSource(name='sales_summary', type='table', connection='snowflake')
        ]
    )
    
    # Create test query result
    query_result = QueryResult(
        data=[
            {'total_sales': 150000, 'period': '2024-01'},
            {'total_sales': 175000, 'period': '2024-02'}
        ],
        metadata=ResultMetadata(
            columns=[],
            row_count=2,
            execution_time=0.245,
            engine='snowflake'
        ),
        execution_stats=ExecutionStats(
            query_time=0.245,
            planning_time=0.045,
            execution_time=0.200,
            rows_processed=2,
            bytes_processed=1024
        ),
        cache_info=CacheInfo(
            cached=False,
            cache_key=None,
            cache_hit=False
        )
    )
    
    # Cache the result
    cache_key = query_cache.cache_result(logical_plan, user, query_result, ttl_seconds=300)
    print(f"Cached result with key: {cache_key}")
    
    # Retrieve cached result
    cached_result = query_cache.get_cached_result(logical_plan, user)
    
    if cached_result:
        print("✓ Successfully retrieved cached result")
        print(f"  Data rows: {len(cached_result.data)}")
        print(f"  Cache hit: {cached_result.cache_info.cache_hit}")
        print(f"  Original execution time: {query_result.execution_stats.execution_time}")
    else:
        print("✗ Failed to retrieve cached result")
        return False
    
    return True


def test_cache_invalidation():
    """Test cache invalidation functionality."""
    print("\nTesting cache invalidation...")
    
    # Create test user
    user, created = User.objects.get_or_create(
        username='test_user',
        defaults={'email': 'test@example.com'}
    )
    
    # Create and cache a result
    logical_plan = LogicalPlan(
        operations=[
            Operation(type=OperationType.SELECT, parameters={'columns': ['revenue']})
        ]
    )
    
    query_result = QueryResult(
        data=[{'revenue': 100000}],
        metadata=ResultMetadata(columns=[], row_count=1, execution_time=0.1, engine='duckdb'),
        execution_stats=ExecutionStats(
            query_time=0.1, planning_time=0.01, execution_time=0.09,
            rows_processed=1, bytes_processed=512
        ),
        cache_info=CacheInfo(cached=False)
    )
    
    cache_key = query_cache.cache_result(logical_plan, user, query_result)
    
    # Verify it's cached
    cached_result = query_cache.get_cached_result(logical_plan, user)
    if not cached_result:
        print("✗ Failed to cache result for invalidation test")
        return False
    
    # Invalidate the cache
    invalidated_count = query_cache.invalidate_cache(cache_key=cache_key)
    print(f"Invalidated {invalidated_count} cache entries")
    
    # Verify it's no longer cached
    cached_result_after = query_cache.get_cached_result(logical_plan, user)
    if cached_result_after:
        print("✗ Cache entry still exists after invalidation")
        return False
    
    print("✓ Cache invalidation test passed")
    return True


def test_cache_stats():
    """Test cache statistics functionality."""
    print("\nTesting cache statistics...")
    
    stats = query_cache.get_cache_stats()
    
    print("Cache Statistics:")
    print(f"  Total entries: {stats.get('total_entries', 0)}")
    print(f"  Total size: {stats.get('total_size_mb', 0)} MB")
    print(f"  Total hits: {stats.get('total_hits', 0)}")
    print(f"  Average hits per entry: {stats.get('average_hits_per_entry', 0)}")
    
    redis_info = stats.get('redis_info', {})
    if redis_info.get('connected'):
        print(f"  Redis connected: ✓")
        print(f"  Redis memory usage: {redis_info.get('used_memory', 'Unknown')}")
    else:
        print(f"  Redis connected: ✗ ({redis_info.get('error', 'Unknown error')})")
    
    print("✓ Cache statistics test completed")


def main():
    """Run all cache tests."""
    print("Starting Redis Cache Service Tests")
    print("=" * 50)
    
    try:
        # Test cache key generation
        test_cache_key_generation()
        
        # Test query result caching
        if not test_query_result_caching():
            return
        
        # Test cache invalidation
        if not test_cache_invalidation():
            return
        
        # Test cache statistics
        test_cache_stats()
        
        print("\n" + "=" * 50)
        print("All cache tests completed successfully! ✓")
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()