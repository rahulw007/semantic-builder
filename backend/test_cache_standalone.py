"""
Standalone test for cache key generation logic.
"""

import json
import hashlib
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from enum import Enum


# Minimal data structures for testing
class OperationType(Enum):
    SELECT = "select"
    FILTER = "filter"
    AGGREGATE = "aggregate"
    JOIN = "join"


class FilterOperator(Enum):
    EQUALS = "="
    GREATER_THAN = ">"
    IN = "in"


@dataclass
class Operation:
    type: OperationType
    parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DataSource:
    name: str
    type: str
    connection: str
    schema: Optional[str] = None
    alias: Optional[str] = None


@dataclass
class Filter:
    column: str
    operator: FilterOperator
    value: Any


@dataclass
class LogicalPlan:
    operations: List[Operation] = field(default_factory=list)
    data_sources: List[DataSource] = field(default_factory=list)
    filters: List[Filter] = field(default_factory=list)


class MockUser:
    """Mock user class for testing."""
    def __init__(self, user_id=1, permissions=None, groups=None):
        self.id = user_id
        self.permissions = permissions or []
        self.groups = groups or []
        self.is_superuser = False
        self.is_staff = False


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
    def generate_user_permissions_hash(user: MockUser) -> str:
        """Generate a hash representing user's permissions and roles."""
        # Create permissions context
        permissions_context = {
            'user_id': user.id,
            'permissions': sorted(user.permissions),
            'groups': sorted(user.groups),
            'is_superuser': user.is_superuser,
            'is_staff': user.is_staff
        }
        
        # Generate hash
        context_json = json.dumps(permissions_context, sort_keys=True)
        return hashlib.sha256(context_json.encode('utf-8')).hexdigest()
    
    @classmethod
    def generate_cache_key(cls, logical_plan: LogicalPlan, user: MockUser, 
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