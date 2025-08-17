"""
Test script for cache logic without database dependencies.
"""

import json
import hashlib
from dataclasses import asdict
from query_engine.cache_service import CacheKeyGenerator
from query_engine.query_models import (
    LogicalPlan, Operation, OperationType, DataSource, Filter, FilterOperator
)


class MockUser:
    """Mock user class for testing."""
    def __init__(self, user_id=1, permissions=None, groups=None):
        self.id = user_id
        self.permissions = permissions or []
        self.groups = groups or []
        self.is_superuser = False
        self.is_staff = False
        
    def user_permissions(self):
        return MockQuerySet(self.permissions)
    
    def groups(self):
        return MockQuerySet(self.groups)


class MockQuerySet:
    """Mock QuerySet for testing."""
    def __init__(self, items):
        self.items = items
    
    def values_list(self, field, flat=False):
        return self.items


def test_cache_key_generation():
    """Test cache key generation functionality."""
    print("Testing cache key generation...")
    
    # Create test user
    user = MockUser(user_id=1, permissions=['view_data'], groups=['analysts'])
    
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
    
    # Test logical plan hash generation
    plan_hash = key_generator.generate_logical_plan_hash(logical_plan)
    print(f"Generated logical plan hash: {plan_hash}")
    
    # Test that same plan generates same hash
    plan_hash2 = key_generator.generate_logical_plan_hash(logical_plan)
    assert plan_hash == plan_hash2, "Same logical plan should generate same hash"
    
    # Test user permissions hash generation
    user_hash = key_generator.generate_user_permissions_hash(user)
    print(f"Generated user permissions hash: {user_hash}")
    
    # Test complete cache key generation
    cache_key = key_generator.generate_cache_key(logical_plan, user)
    print(f"Generated cache key: {cache_key}")
    
    # Test that same inputs generate same key
    cache_key2 = key_generator.generate_cache_key(logical_plan, user)
    assert cache_key == cache_key2, "Same inputs should generate same cache key"
    
    # Test with additional context
    context = {'engine': 'snowflake', 'timeout': 30}
    cache_key_with_context = key_generator.generate_cache_key(logical_plan, user, context)
    print(f"Generated cache key with context: {cache_key_with_context}")
    
    # Keys should be different with and without context
    assert cache_key != cache_key_with_context, "Cache keys should differ with additional context"
    
    print("✓ Cache key generation test passed")


def test_logical_plan_normalization():
    """Test that logical plan normalization produces consistent hashes."""
    print("\nTesting logical plan normalization...")
    
    # Create two identical plans with different operation order
    plan1 = LogicalPlan(
        operations=[
            Operation(type=OperationType.SELECT, parameters={'columns': ['sales']}),
            Operation(type=OperationType.FILTER, parameters={'column': 'date', 'value': '2024'})
        ],
        filters=[
            Filter(column='date', operator=FilterOperator.EQUALS, value='2024-01-01'),
            Filter(column='region', operator=FilterOperator.IN, value=['US', 'CA'])
        ]
    )
    
    plan2 = LogicalPlan(
        operations=[
            Operation(type=OperationType.FILTER, parameters={'column': 'date', 'value': '2024'}),
            Operation(type=OperationType.SELECT, parameters={'columns': ['sales']})
        ],
        filters=[
            Filter(column='region', operator=FilterOperator.IN, value=['US', 'CA']),
            Filter(column='date', operator=FilterOperator.EQUALS, value='2024-01-01')
        ]
    )
    
    key_generator = CacheKeyGenerator()
    hash1 = key_generator.generate_logical_plan_hash(plan1)
    hash2 = key_generator.generate_logical_plan_hash(plan2)
    
    print(f"Plan 1 hash: {hash1}")
    print(f"Plan 2 hash: {hash2}")
    
    # Hashes should be the same due to normalization
    assert hash1 == hash2, "Normalized plans should generate same hash"
    
    print("✓ Logical plan normalization test passed")


def test_user_permissions_hash():
    """Test user permissions hash generation."""
    print("\nTesting user permissions hash...")
    
    # Create users with same permissions but different order
    user1 = MockUser(user_id=1, permissions=['view_data', 'edit_models'], groups=['analysts', 'developers'])
    user2 = MockUser(user_id=1, permissions=['edit_models', 'view_data'], groups=['developers', 'analysts'])
    
    key_generator = CacheKeyGenerator()
    hash1 = key_generator.generate_user_permissions_hash(user1)
    hash2 = key_generator.generate_user_permissions_hash(user2)
    
    print(f"User 1 hash: {hash1}")
    print(f"User 2 hash: {hash2}")
    
    # Hashes should be the same due to sorting
    assert hash1 == hash2, "Users with same permissions should generate same hash"
    
    # Test different users
    user3 = MockUser(user_id=2, permissions=['view_data'], groups=['analysts'])
    hash3 = key_generator.generate_user_permissions_hash(user3)
    
    print(f"User 3 hash: {hash3}")
    
    # Hash should be different for different user
    assert hash1 != hash3, "Different users should generate different hashes"
    
    print("✓ User permissions hash test passed")


def test_cache_key_components():
    """Test cache key component structure."""
    print("\nTesting cache key components...")
    
    user = MockUser(user_id=1, permissions=['view_data'], groups=['analysts'])
    logical_plan = LogicalPlan(
        operations=[Operation(type=OperationType.SELECT, parameters={'columns': ['revenue']})]
    )
    
    key_generator = CacheKeyGenerator()
    cache_key = key_generator.generate_cache_key(logical_plan, user)
    
    # Cache key should have expected format: query_result:plan_hash:user_hash
    parts = cache_key.split(':')
    assert len(parts) >= 3, "Cache key should have at least 3 parts"
    assert parts[0] == 'query_result', "First part should be 'query_result'"
    
    print(f"Cache key parts: {parts}")
    print("✓ Cache key components test passed")


def main():
    """Run all cache logic tests."""
    print("Starting Cache Logic Tests")
    print("=" * 50)
    
    try:
        # Test cache key generation
        test_cache_key_generation()
        
        # Test logical plan normalization
        test_logical_plan_normalization()
        
        # Test user permissions hash
        test_user_permissions_hash()
        
        # Test cache key components
        test_cache_key_components()
        
        print("\n" + "=" * 50)
        print("All cache logic tests completed successfully! ✓")
        
    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()